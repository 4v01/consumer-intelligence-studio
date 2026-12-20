"""Validated inference, durable cache, explicit provider identity; no default network calls."""

import hashlib, json, sqlite3, time, uuid
from dataclasses import dataclass


def digest(obj):
    return hashlib.sha256(
        json.dumps(
            obj,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    revision: str
    generate: object
    parameters: dict


class Runner:
    def __init__(self, path, provider):
        if not all((provider.name, provider.model, provider.revision)):
            raise ValueError("Explicit provider/model/revision required")
        self.provider = provider
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, envelope TEXT NOT NULL)"
        )

    def close(self):
        self.db.close()

    def run(self, spec, task, retries=2, *, fresh=False, run_id=None):
        p = self.provider
        key = digest([spec.sha256, task, p.name, p.model, p.revision, p.parameters])
        row = self.db.execute(
            "SELECT envelope FROM cache WHERE key=?", (key,)
        ).fetchone()
        if row and not fresh:
            env = json.loads(row[0])
            spec.validate(task, env["result"])
            return {**env, "cache_hit": True}
        for attempt in range(retries + 1):
            try:
                result = p.generate(spec, task)
                env = spec.envelope(
                    task,
                    result,
                    model=p.model,
                    source=p.name,
                    parameters=p.parameters,
                    model_revision=p.revision,
                )
                env.update(cache_hit=False, run_id=run_id or str(uuid.uuid4()))
                if not fresh:
                    self.db.execute(
                        "INSERT OR REPLACE INTO cache VALUES (?,?)",
                        (key, json.dumps(env, ensure_ascii=False)),
                    )
                    self.db.commit()
                return env
            except Exception:
                if attempt == retries:
                    raise
                time.sleep(min(2**attempt, 8))

    def batch(self, spec, tasks, *, fresh=False, run_id=None):
        run_id = run_id or str(uuid.uuid4())
        for task in tasks:
            try:
                yield {
                    "status": "ok",
                    "envelope": self.run(spec, task, fresh=fresh, run_id=run_id),
                }
            except Exception as e:
                yield {
                    "status": "error",
                    "input_sha256": digest(task),
                    "error_type": type(e).__name__,
                }


def openai_provider(model, revision, *, local=False, base_url=None):
    if local:
        return compatible_provider(
            base_url or "http://127.0.0.1:11434/v1", model, revision
        )
    from openai import OpenAI

    if base_url:
        import httpx, os
        from urllib.parse import urlsplit

        u = urlsplit(base_url)
        if u.scheme != "https" or not u.hostname or u.username or u.query or u.fragment:
            raise ValueError("远程自定义地址请用 HTTPS，本机请加 --local")
        key = os.environ.get("STUDIO_COMPATIBLE_API_KEY")
        if not key:
            raise ValueError("请为自定义服务单独设置 STUDIO_COMPATIBLE_API_KEY")

        client = OpenAI(
            base_url=base_url,
            api_key=key,
            http_client=httpx.Client(trust_env=False, follow_redirects=False),
        )
    else:
        client = OpenAI()

    def generate(spec, task):
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": spec.document["system"]
                    + "\nReturn only JSON conforming to this schema: "
                    + json.dumps(spec.document["output_schema"], ensure_ascii=False),
                },
                {"role": "user", "content": json.dumps(task, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
        )
        return json.loads(response.choices[0].message.content)

    return Provider(
        "compatible_api" if base_url else "openai_api",
        model,
        revision,
        generate,
        {
            "response_format": "json_object",
            "endpoint_hash": digest(str(client.base_url)),
        },
    )


LOCAL_ENDPOINTS = {
    "Ollama": "http://127.0.0.1:11434/v1",
    "MLX": "http://127.0.0.1:8080/v1",
    "LM Studio": "http://127.0.0.1:1234/v1",
}


def local_url(base):
    import re

    if not re.fullmatch(r"http://(?:localhost|127\.0\.0\.1):[0-9]{1,5}/v1/?", base):
        raise ValueError("本机地址格式为 http://127.0.0.1:端口/v1")
    from urllib.parse import urlsplit

    port = urlsplit(base).port
    if not port:
        raise ValueError("无效端口")
    return f"http://127.0.0.1:{port}/v1"


def local_json(base, path, body=None):
    from http.client import HTTPConnection
    from urllib.parse import urlsplit

    conn = HTTPConnection(
        "127.0.0.1", urlsplit(local_url(base)).port, timeout=90 if body else 2
    )
    try:
        conn.request(
            "POST" if body else "GET",
            "/v1/" + path,
            json.dumps(body).encode() if body else None,
            {"Content-Type": "application/json"},
        )
        r = conn.getresponse()
        if r.status != 200:
            raise ValueError("模型接口未就绪")
        return json.loads(r.read(2000000))
    finally:
        conn.close()


def local_models(base):
    try:
        return [
            r["id"]
            for r in local_json(base, "models")["data"]
            if isinstance(r.get("id"), str) and r["id"]
        ]
    except (KeyError, TypeError, AttributeError, OSError, ValueError):
        return []


def compatible_provider(base, model, revision):
    base = local_url(base)

    def generate(spec, task):
        prompt = (
            spec.document["system"]
            + "\n只返回符合以下结构的 JSON，原样复制 post_id 与 fingerprint。"
            + json.dumps(spec.document["output_schema"], ensure_ascii=False)
        )
        body = dict(
            model=model,
            messages=[
                dict(role="system", content=prompt),
                dict(role="user", content=json.dumps(task, ensure_ascii=False)),
            ],
            temperature=0,
        )
        result = local_json(base, "chat/completions", body)
        return json.loads(result["choices"][0]["message"]["content"])

    name = next(
        (k.lower() for k, v in LOCAL_ENDPOINTS.items() if base == v), "local-compatible"
    )
    return Provider(
        name, model, revision, generate, dict(endpoint_hash=digest(base), temperature=0)
    )
