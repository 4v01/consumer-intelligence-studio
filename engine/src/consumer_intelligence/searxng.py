"""Read-only SearXNG discovery. No browser session or destination fetch."""

import hashlib
import json
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import build_opener, HTTPRedirectHandler

from . import crawler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def endpoint(value):
    u = urlsplit(value.strip())
    if (
        u.scheme not in ("http", "https")
        or not u.hostname
        or u.username is not None
        or u.query
        or u.fragment
        or u.port == 0
    ):
        raise ValueError("请输入实例根地址，不含账号、参数或片段")
    return value.strip().rstrip("/").removesuffix("/search") + "/search"


def normalize(row):
    url = row.get("url")
    if (
        not isinstance(url, str)
        or len(url) > 4096
        or "\\" in url
        or any(c.isspace() for c in url)
    ):
        return
    u = urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname or u.username is not None:
        return
    host = u.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    port = u.port
    if port and port != (443 if u.scheme == "https" else 80):
        host += f":{port}"
    params = sorted(
        (k, v)
        for k, v in parse_qsl(u.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
        and k.lower()
        not in {
            "fbclid",
            "gclid",
            "xsec_token",
            "xsec_source",
            "token",
            "sessionid",
            "access_token",
            "signature",
        }
    )
    clean = urlunsplit((u.scheme, host, u.path or "/", urlencode(params), ""))
    try:
        source, key, clean = crawler.identity(
            urlunsplit(("https", host, u.path, "", ""))
        )
    except ValueError:
        source = "网页线索"
        key = "web:" + hashlib.sha256(clean.encode()).hexdigest()
    return dict(
        source=source,
        external_id=key,
        url=clean,
        headline=str(row.get("title") or row.get("headline") or host)[:250],
        content=str(row.get("content") or "")[:1000],
        collection_method="SearXNG",
    )


def search(base, query, category="general", *, diagnostics=False):
    if not 1 <= len(query.strip()) <= 200 or category not in ("general", "news"):
        raise ValueError("请输入 1–200 字关键词，选择网页或新闻")
    url = (
        endpoint(base)
        + "?"
        + urlencode(dict(q=query.strip(), categories=category, format="json"))
    )
    try:
        with build_opener(NoRedirect()).open(url, timeout=7) as res:
            raw = res.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError
        payload = json.loads(raw)
        rows = payload["results"]
        unavailable = len(payload.get("unresponsive_engines") or [])
        if not isinstance(rows, list):
            raise ValueError
    except HTTPError as exc:
        raise ValueError(
            f"SearXNG HTTP {exc.code}，请检查实例地址、限流与 JSON 格式权限"
        ) from None
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("实例未返回有效结果，请检查网络和 JSON 搜索设置") from None
    unique = {}
    for r in rows[:100]:
        if not isinstance(r, dict):
            continue
        try:
            hit = normalize(r)
        except ValueError:
            continue
        if hit:
            unique.setdefault((hit["source"], hit["external_id"]), hit)
    hits = list(unique.values())[:30]
    if diagnostics:
        return dict(results=hits, unavailable=unavailable)
    return hits
