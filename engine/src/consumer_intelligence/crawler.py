"""Normalize authorized Crawler responses. No account management or credential access."""

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from html import unescape
from . import intake

PLATFORMS = {
    "xhs": "小红书",
    "douyin": "抖音",
    "weibo": "微博",
    "bilibili": "B站",
    "kuaishou": "快手",
}
LINKS = {
    "weibo": (
        "weibo.com",
        r"/(?:detail|[0-9]+)/([0-9]{5,24})/?",
        "https://weibo.com/detail/",
    ),
    "bilibili": (
        "www.bilibili.com",
        r"/video/(BV[A-Za-z0-9]{10})/?",
        "https://www.bilibili.com/video/",
    ),
    "kuaishou": (
        "www.kuaishou.com",
        r"/short-video/([A-Za-z0-9_-]{6,64})/?",
        "https://www.kuaishou.com/short-video/",
    ),
}


def identity(url):
    u = urlsplit(url)
    for site, (host, pattern, base) in LINKS.items():
        m = re.fullmatch(pattern, u.path)
        if u.scheme == "https" and u.netloc == host and m:
            return PLATFORMS[site], "post:" + m[1], base + m[1]
    return intake.identity(url)


def job(name, url, kind, port=18392):
    source, key, post = identity(url)
    if not 1 <= len(name.strip()) <= 120 or kind not in ("detail", "comments"):
        raise ValueError("请填写项目与采集类型")
    site = next(s for s, v in PLATFORMS.items() if v == source)
    return dict(
        project=name.strip(),
        post_url=post,
        adapter=site + "-" + kind,
        url=f"http://127.0.0.1:{port}/{site}/{kind}?id={key[5:]}",
    )


def stamp(v):
    if v in (None, "", 0):
        return ""
    if str(v).isdecimal():
        n = int(v)
        t = datetime.fromtimestamp(n / 1000 if n >= 10**11 else n, timezone.utc)
    else:
        try:
            t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        except ValueError:
            t = parsedate_to_datetime(v)
        if t.tzinfo is None:
            raise ValueError("ambiguous date")
    return t.isoformat()


def text(v):
    return unescape(re.sub(r"<[^>]*>", "", v)).strip() if isinstance(v, str) else ""


def detail(site, d, source, key, url):
    if site == "xhs":
        d = d.get("note", d)
    if site == "kuaishou":
        d = d.get("visionVideoDetail", d).get("photo", d)
    idcol, title, body, date = {
        "xhs": ("noteId", "title", "desc", "time"),
        "douyin": ("aweme_id", "title", "desc", "create_time"),
        "weibo": ("id", "title", "text", "created_at"),
        "bilibili": ("bvid", "title", "desc", "pubdate"),
        "kuaishou": ("id", "title", "caption", "timestamp"),
    }[site]
    if str(d.get(idcol) or d.get("idstr") or d.get("note_id")) != key[5:]:
        raise ValueError("wrong post")
    headline, content = text(d.get(title)), text(d.get(body))
    if not headline and not content:
        raise ValueError("missing text")
    return [
        dict(
            source=source,
            external_id=key,
            url=url,
            headline=headline,
            content=content,
            pub_time=stamp(d.get(date)),
            collection_method="指定页面",
        )
    ]


def convert(config, obj):
    adapter = config.get("adapter", "")
    if not adapter:
        return obj
    site, _, kind = adapter.partition("-")
    source, key, url = identity(config["post_url"])
    if obj.get("code") == 3:
        raise ValueError("crawler-no-account")
    if PLATFORMS.get(site) != source or obj.get("code") != 0:
        raise ValueError("response")
    data = obj["data"]
    if kind == "detail":
        return detail(site, data, source, key, url)
    if kind != "comments":
        raise ValueError("adapter")
    if "comments" not in data and "data" in data:
        data = data["data"]
    idcol, body, likes, date, children, ref = {
        "xhs": (
            "id",
            "content",
            "like_count",
            "create_time",
            "sub_comments",
            "note_id",
        ),
        "douyin": (
            "cid",
            "text",
            "digg_count",
            "create_time",
            "reply_comment",
            "aweme_id",
        ),
        "weibo": ("id", "text", "like_counts", "created_at", "comments", "mid"),
        "bilibili": ("rpid", "content", "like", "ctime", "replies", "bvid"),
        "kuaishou": (
            "commentId",
            "content",
            "likedCount",
            "timestamp",
            "subComments",
            "photoId",
        ),
    }[site]
    rows = []

    def append(c, parent=""):
        post = c.get(ref)
        if site == "weibo":
            post = (c.get("status") or {}).get("id")
        if (site == "xhs" or post is not None) and str(post) != key[5:]:
            raise ValueError("wrong post")
        cid = c.get(idcol)
        if cid in (None, "", 0):
            raise ValueError("missing id")
        v = c.get(likes, c.get("likeCount"))
        message = c[body]
        if site == "bilibili":
            message = message["message"]
        rows.append(
            dict(
                comment_id=str(cid),
                content=text(message),
                parent=parent,
                published=stamp(c.get(date)),
                likes=int(v) if str(v).isascii() and str(v).isdecimal() else None,
            )
        )
        if not parent:
            for sub in c.get(children) or []:
                append(sub, str(cid))

    for c in data["comments"]:
        append(c)
    if not rows:
        raise ValueError("crawler-empty")
    return dict(
        schema="studio.comments.1",
        url=url,
        captured_at=datetime.now(timezone.utc).isoformat(),
        rows=rows,
    )


def traverse(job, fetch, max_bytes):
    """Collect one bounded observation. No partial commit on an upstream failure."""
    import json
    from urllib.parse import urlencode

    site = job["adapter"].split("-")[0]
    page_size = 10 if site == "bilibili" else 20
    rows = {}
    roots = []
    used = requests = 0
    stops = set()

    def walk(parent="", start=0):
        nonlocal used, requests
        size = 10 if parent else page_size
        limit = job["reply_pages"] if parent else job["pages"]
        for page in range(limit):
            params = dict(offset=(page + start) * size, limit=size)
            endpoint = job["url"]
            if parent:
                params["comment_id"] = parent
                endpoint = endpoint.replace("/comments?", "/replys?")
            url = endpoint + "&" + urlencode(params)
            raw = fetch(
                dict(
                    job, url=url, adapter=site + "-replys" if parent else job["adapter"]
                )
            )
            requests += 1
            used += len(raw)
            if used > max_bytes:
                raise ValueError("oversize")
            obj = json.loads(raw.decode("utf-8-sig"))
            try:
                result = convert(job, obj)
            except ValueError as exc:
                if str(exc) == "crawler-empty":
                    return
                raise
            count = 0
            for r in result["rows"]:
                if parent and r["parent"]:
                    continue
                if parent:
                    r["parent"] = parent
                key = r["comment_id"]
                if key in rows:
                    if rows[key]["parent"] != r["parent"]:
                        raise ValueError("parent mismatch")
                    continue
                if not r["parent"]:
                    roots.append(key)
                rows[key] = r
                count += 1
                if len(rows) > 500:
                    raise ValueError("snapshot-limit")
            if not count:
                stops.add("重复页")
                return
            if len(obj["data"]["comments"]) < size:
                return
        stops.add("达到页数上限")

    walk(start=job["start"])
    if not rows:
        raise ValueError("crawler-empty")
    if job["reply_pages"]:
        for key in roots[: job["threads"]]:
            walk(key)
        if len(roots) > job["threads"]:
            stops.add("仅部分楼层")
    job["scan_info"] = f"请求 {requests} 次 · " + (
        " / ".join(sorted(stops)) or "已到返回末页"
    )
    return json.dumps(
        dict(
            schema="studio.comments.1",
            url=job["post_url"],
            captured_at=datetime.now(timezone.utc).isoformat(),
            rows=list(rows.values()),
        ),
        ensure_ascii=False,
    ).encode()
