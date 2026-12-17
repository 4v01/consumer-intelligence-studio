"""Opt-in inbound jobs. Network destinations and credentials are never set by the web client."""

from contextlib import closing
import hashlib, json, os, threading
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from . import feeds

MAX = 16_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(job):
    url = job["url"]
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("HTTPS required")
    headers = {"Accept": "application/json"}
    if job.get("token_env"):
        headers["Authorization"] = "Bearer " + os.environ[job["token_env"]]
    with build_opener(NoRedirect).open(
        Request(url, headers=headers), timeout=20
    ) as response:
        return response.read(MAX + 1)


def failure_hint(exc):
    """Never include response bodies, addresses, tokens or row content in the UI."""
    if isinstance(exc, HTTPError):
        return f"HTTP {exc.code} · 检查接口授权、限额及服务状态"
    if isinstance(exc, (URLError, TimeoutError)):
        return "连接失败或超时，请检查网络与服务地址"
    if isinstance(exc, UnicodeError):
        return "文件编码错误，请使用 UTF-8"
    if isinstance(exc, json.JSONDecodeError):
        return f"JSON 格式错误 · 第 {exc.lineno} 行第 {exc.colno} 列"
    if isinstance(exc, KeyError):
        return "缺少配置项或令牌环境变量"
    if isinstance(exc, OSError):
        return "文件读取失败，请检查路径与权限"
    if str(exc) == "oversize":
        return "文件超过 16 MB，请拆分后重试"
    if str(exc) == "HTTPS required":
        return "请使用不含账号密码的 HTTPS 地址"
    return "检查文件格式、字段映射、编号冲突及日期"


def scan(db, folder, errors=None):
    inbox = folder / "inbox"
    inbox.mkdir(exist_ok=True)
    db.execute(
        "CREATE TABLE IF NOT EXISTS monitor_seen (fingerprint TEXT PRIMARY KEY,sample_id INTEGER REFERENCES sample)"
    )
    counts = [0, 0, 0]

    def failed(name, exc):
        db.rollback()
        counts[2] += 1
        if errors is not None and len(errors) < 50:
            errors.append([name, failure_hint(exc)])

    def process(job, raw, fmt):
        if len(raw) > MAX:
            raise ValueError("oversize")
        fingerprint = hashlib.sha256(
            raw
            + json.dumps(
                [job["project"], job.get("mapping"), fmt], sort_keys=True
            ).encode()
        ).hexdigest()
        if db.execute(
            "SELECT 1 FROM monitor_seen WHERE fingerprint=?", (fingerprint,)
        ).fetchone():
            counts[1] += 1
            return
        rows = feeds.parse(raw, {"format": fmt})
        mapping = job.get("mapping") or {
            k: k for k in feeds.FIELDS if any(k in r for r in rows)
        }
        sid = feeds.ingest_rows(db, job["project"], rows, mapping)
        with db:
            db.execute("INSERT INTO monitor_seen VALUES(?,?)", (fingerprint, sid))
        counts[0] += 1

    for path in sorted(inbox.iterdir()):
        if (
            path.is_symlink()
            or not path.is_file()
            or path.suffix.lower() not in (".csv", ".json", ".jsonl", ".xlsx")
        ):
            continue
        try:
            with path.open("rb") as stream:
                process(
                    {"project": path.stem.split("__")[0]},
                    stream.read(MAX + 1),
                    path.suffix.lower()[1:],
                )
        except Exception as exc:
            failed(path.name, exc)
    config = folder / "sources.json"
    if config.exists():
        try:
            jobs = json.loads(config.read_text(encoding="utf8"))
            if not isinstance(jobs, list):
                raise ValueError("Invalid config")
        except Exception as exc:
            failed("sources.json", exc)
            jobs = []
        for index, job in enumerate(jobs, 1):
            try:
                process(job, fetch(job), "json")
            except Exception as exc:
                failed(f"sources.json · 接口 {index}", exc)
    return "新增 %d · 重复 %d · 失败 %d" % tuple(counts)


class Monitor:
    def __init__(self, folder, open_db):
        self.folder = folder
        (folder / "inbox").mkdir(exist_ok=True)
        self.open_db = open_db
        self.flag = folder / "monitor.enabled"
        self.last = "尚未运行"
        self.recent = []
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def control(self, action):
        if action == "enable":
            self.flag.touch()
        if action == "disable":
            self.flag.unlink(missing_ok=True)
        if action in ("enable", "run"):
            self.wake.set()
        return dict(
            enabled=self.flag.exists(),
            running=self.lock.locked() or self.wake.is_set(),
            last=self.last,
            recent=self.recent,
            inbox=str(self.folder / "inbox"),
        )

    def loop(self):
        while not self.stop.is_set():
            if self.flag.exists() or self.wake.is_set():
                with self.lock:
                    self.wake.clear()
                    errors = []
                    try:
                        with closing(self.open_db(self.folder)) as db:
                            result = scan(db, self.folder, errors)
                    except Exception:
                        result = "扫描失败，请核对目录和 sources.json"
                    self.last = datetime.now().strftime("%m-%d %H:%M") + " · " + result
                    self.recent = [
                        dict(summary=self.last, errors=errors),
                        *self.recent[:9],
                    ]
            self.wake.wait(900)
