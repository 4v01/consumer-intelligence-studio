"""Opt-in inbound jobs. Network destinations and credentials are never set by the web client."""

from contextlib import closing
from collections import Counter
from functools import partial
import sqlite3
import hashlib, json, os, threading
from datetime import datetime, timezone, timedelta
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.parse import urlsplit
from . import feeds, crawler, fieldwork, warehouse

MAX = 16_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(job):
    url = job["url"]
    u = urlsplit(url)
    if job.get("adapter") and u.scheme == "http":
        import re
        from urllib.parse import parse_qs

        q = parse_qs(u.query, keep_blank_values=True, strict_parsing=True)
        site, _, kind = job["adapter"].partition("-")
        source, root, _ = crawler.identity(job["post_url"])
        if not (
            re.fullmatch(r"127[.]0[.]0[.]1:[0-9]{1,5}", u.netloc)
            and u.port
            and u.path == f"/{site}/{kind}"
            and kind in ("detail", "comments", "replys")
            and not u.fragment
            and not job.get("token_env")
            and source == crawler.PLATFORMS.get(site)
            and q.get("id") == [root[5:]]
            and set(q)
            <= (
                {"id"}
                if kind == "detail"
                else {"id", "limit", "offset"}
                | ({"comment_id"} if kind == "replys" else set())
            )
            and (
                kind != "replys"
                or (
                    len(q.get("comment_id", [])) == 1
                    and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", q["comment_id"][0])
                )
            )
            and len(q.get("offset", ["0"])) == 1
            and 0 <= int(q.get("offset", ["0"])[0]) <= 2000
            and len(q.get("limit", ["20"])) == 1
            and 1 <= int(q.get("limit", ["20"])[0]) <= 100
        ):
            raise ValueError("local source")
        with build_opener(ProxyHandler({}), NoRedirect).open(
            url, timeout=20
        ) as response:
            return response.read(MAX + 1)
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
    if isinstance(exc, sqlite3.Error):
        code = getattr(exc, "sqlite_errorname", "SQLITE_ERROR")
        if (
            code.startswith(("SQLITE_BUSY", "SQLITE_LOCKED"))
            or "locked" in str(exc).lower()
        ):
            return "数据库正忙，请稍后重试，检查是否同时运行多个工作台"
        return f"数据库异常（{code}），请检查磁盘空间、数据库路径和完整性"
    if isinstance(exc, PermissionError):
        return "无法访问目录或文件，请检查读写权限"
    if isinstance(exc, (FileNotFoundError, NotADirectoryError)):
        return "目录或文件不存在，请检查收件箱与工作目录"
    if str(exc) == "snapshot-limit":
        return "超过 500 条，整轮未写入。请减少页数或回复楼层"
    if str(exc) == "crawler-empty":
        return "接口未返回评论，未生成快照"
    if str(exc) == "crawler-no-account":
        return "Crawler 未配置可用账号（业务码 3），未取得数据"
    if str(exc) == "local source":
        return "核对本机 Crawler 地址、作品编号与条数"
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


def schema(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS crawler_plan(project TEXT,post TEXT,start INTEGER,pages INTEGER,threads INTEGER,reply_pages INTEGER,PRIMARY KEY(project,post,start))"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS crawler_job(project TEXT,post TEXT,kind TEXT,PRIMARY KEY(project,post,kind))"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS task (id TEXT PRIMARY KEY, name TEXT, paused INTEGER DEFAULT 0)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS task_run (id INTEGER PRIMARY KEY, task_id TEXT, stamp TEXT DEFAULT (datetime('now','+8 hours')), status TEXT, total INTEGER, posts INTEGER, replies INTEGER, changed INTEGER, skipped INTEGER, undated INTEGER)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS task_record (key TEXT PRIMARY KEY, digest TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS task_last (id TEXT PRIMARY KEY, digest TEXT)"
    )


def dashboard(db, req):
    schema(db)
    if req.get("action") == "register":
        with db:
            for kind in (
                ["detail", "comments"] if req.get("kind") == "both" else [req["kind"]]
            ):
                job = crawler.job(req["project"], req["post"], kind)
                start = 0
                if kind == "comments":
                    start, pages, threads, reply_pages = [
                        int(req.get(k, d))
                        for k, d in (
                            ("start", 0),
                            ("pages", 1),
                            ("threads", 3),
                            ("reply_pages", 0),
                        )
                    ]
                    if not (
                        0 <= start <= 90
                        and 1 <= pages <= 5
                        and 1 <= threads <= 5
                        and 0 <= reply_pages <= 3
                    ):
                        raise ValueError("请核对评论起始页、页数和楼层数")
                    db.execute(
                        "INSERT OR REPLACE INTO crawler_plan VALUES(?,?,?,?,?,?)",
                        (
                            job["project"],
                            job["post_url"],
                            start,
                            pages,
                            threads,
                            reply_pages,
                        ),
                    )
                    job.update(
                        start=start,
                        pages=pages,
                        threads=threads,
                        reply_pages=reply_pages,
                    )
                if not start:
                    db.execute(
                        "INSERT OR IGNORE INTO crawler_job VALUES(?,?,?)",
                        (job["project"], job["post_url"], kind),
                    )
                tid = digest(task_key(job))
                db.execute(
                    "INSERT INTO task(id,name) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                    (tid, job_name(job)),
                )
                if start:
                    db.execute("UPDATE task SET paused=0 WHERE id=?", (tid,))
    if req.get("action") in ("pause", "resume"):
        with db:
            updated = db.execute(
                "UPDATE task SET paused=? WHERE id=?",
                (int(req["action"] == "pause"), req["task"]),
            )
            if not updated.rowcount:
                raise ValueError("任务不存在，请刷新任务列表")
    return dict(
        tasks=list(db.execute("SELECT id,name,paused FROM task ORDER BY name")),
        history=list(
            db.execute(
                """SELECT r.stamp,t.name,r.status,total,posts,replies,changed,skipped,undated
       FROM task_run r JOIN task t ON t.id=r.task_id ORDER BY r.id DESC LIMIT 80"""
            )
        ),
    )


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, default=str).encode()
    ).hexdigest()


def task_key(job):
    # crawler.job embeds platform, adapter and canonical post ID in the URL.
    # Changing traversal depth must preserve pause state and run history.
    return ["api", job["url"], job["project"]] + (
        [job["start"]] if job.get("start") else []
    )


def job_name(job):
    source, key, _ = crawler.identity(job["post_url"])
    if "pages" in job:
        start = job["start"]
        mode = f"补采第 {start+1} 页起" if start else "评论"
        extra = (
            f" · 前 {job['threads']} 楼各 {job['reply_pages']} 页"
            if job["reply_pages"]
            else ""
        )
        return (
            f"{job['project']} · {source} {key[5:]} · {mode} {job['pages']} 页{extra}"
        )
    return f"{job['project']} · {source} {key[5:]} · " + (
        "评论" if job["adapter"].endswith("comments") else "详情"
    )


def scan(db, folder, errors=None, *, breakdown=None):
    schema(db)
    inbox = folder / "inbox"
    inbox.mkdir(exist_ok=True)
    counts = Counter()
    legacy = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='monitor_seen'"
    ).fetchone()

    def process(name, job, reader, fmt, identity, normalized=False, file_path=None):
        tid = digest(identity)
        with db:
            db.execute(
                "INSERT INTO task(id,name) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                (tid, name),
            )
        if db.execute("SELECT paused FROM task WHERE id=?", (tid,)).fetchone()[0]:
            return

        def log(status, stats=(None,) * 6):
            db.execute(
                "INSERT INTO task_run(task_id,status,total,posts,replies,changed,skipped,undated) VALUES(?,?,?,?,?,?,?,?)",
                (tid, status, *stats),
            )

        try:
            raw = None
            if file_path and (
                fmt in ("xlsx", "xls")
                or (
                    fmt in ("csv", "jsonl", "ndjson")
                    and (
                        file_path.stat().st_size > MAX
                        or (raw := reader()).count(b"\n") >= feeds.LIMIT
                    )
                )
            ):
                from . import volume

                r = volume.ingest(db, file_path, job["project"])
                counts["new_batches" if r["added"] else "unchanged_inputs"] += 1
                if not r["added"]:
                    return
                with db:
                    log(
                        "入库 #" + str(r["sid"]),
                        (
                            r["total"],
                            r["posts"],
                            r["replies"],
                            r["changed"],
                            r["total"] - r["added"],
                            r["undated"],
                        ),
                    )
                return
            if raw is None:
                raw = reader()
            if len(raw) > MAX:
                raise ValueError("oversize")
            project = job["project"].strip()
            if not project:
                raise ValueError("project")
            if fmt == "json":
                payload = json.loads(raw.decode("utf-8-sig"))
                obj = payload if normalized else crawler.convert(job, payload)
                if job.get("adapter", "").endswith("-detail"):
                    raw = json.dumps(obj, ensure_ascii=False).encode()
                if isinstance(obj, dict) and obj.get("schema") in (
                    "studio.comments.1",
                    "studio.history.1",
                ):
                    post_url = obj["url"]
                    snapshots = [obj]
                    if obj["schema"] == "studio.history.1":
                        snapshots = obj["snapshots"]
                        if (
                            not isinstance(snapshots, list)
                            or not 1 <= len(snapshots) <= 100
                        ):
                            raise ValueError("history")
                        snapshots = sorted(
                            snapshots, key=lambda o: fieldwork.stamp(o["captured_at"])
                        )
                    added = 0
                    platform, external, _ = fieldwork.identity(obj["url"])
                    with db:
                        db.execute("BEGIN IMMEDIATE")
                        pid = warehouse.key(db, "platform", name=platform)
                        item = warehouse.key(
                            db, "item", platform_id=pid, external_id=external
                        )
                        warehouse.key(db, "project", name=project)
                        for snapshot in snapshots:
                            obj = dict(snapshot, url=post_url)
                            stamp = fieldwork.stamp(obj["captured_at"])
                            previous = dict(
                                db.execute(
                                    """SELECT c.external_id,min(m.captured) FROM pulse_member m JOIN comment c ON c.id=m.comment_id
                            WHERE c.item_id=? AND project=? GROUP BY c.external_id""",
                                    (item, project),
                                )
                            )
                            before = db.execute(
                                "SELECT count(*) FROM pulse_member WHERE project=? AND captured=? AND comment_id IN (SELECT id FROM comment WHERE item_id=?)",
                                (project, stamp, item),
                            ).fetchone()[0]
                            fieldwork.comments(
                                db,
                                obj,
                                bulk=True,
                                project=project,
                                origin=(
                                    "补采窗口 · " + name
                                    if normalized and job.get("start")
                                    else name
                                ),
                            )
                            after = db.execute(
                                "SELECT count(*) FROM pulse_member WHERE project=? AND captured=? AND comment_id IN (SELECT id FROM comment WHERE item_id=?)",
                                (project, stamp, item),
                            ).fetchone()[0]
                            if after > before:
                                n = len(obj["rows"])
                                fresh = len(
                                    {r["comment_id"] for r in obj["rows"]}
                                    - previous.keys()
                                )
                                log(
                                    (
                                        job["scan_info"]
                                        if normalized
                                        else "评论快照 · 复见计入变更"
                                    ),
                                    (
                                        n,
                                        0,
                                        fresh,
                                        after - before - fresh,
                                        n - after + before,
                                        sum(
                                            not r.get("published") for r in obj["rows"]
                                        ),
                                    ),
                                )
                            added += int(after > before)
                        if normalized and job.get("start"):
                            db.execute("UPDATE task SET paused=1 WHERE id=?", (tid,))
                    counts["new_snapshots"] += added
                    counts["duplicate_snapshots"] += len(snapshots) - added
                    return
            fingerprint = digest(
                [hashlib.sha256(raw).hexdigest(), project, job.get("mapping"), fmt]
            )
            if db.execute(
                "SELECT 1 FROM task_last WHERE id=? AND digest=?", (tid, fingerprint)
            ).fetchone():
                counts["unchanged_inputs"] += 1
                return
            rows = feeds.parse(raw, {"format": fmt})
            mapping = job.get("mapping") or {
                k: k for k in feeds.FIELDS if any(k in r for r in rows)
            }
            if not set(filter(None, mapping.values())) <= {k for r in rows for k in r}:
                raise ValueError("mapping")
            updates = {}
            delta = []
            posts = replies = changed = undated = 0
            for row in rows:

                def field(k):
                    return feeds.value(row.get(mapping.get(k)))

                cid = field("comment_id")
                key = digest([project, field("source"), field("external_id"), cid])
                checksum = digest(
                    [
                        {
                            k: v
                            for k, v in mapping.items()
                            if v in row and k != "captured_at"
                        },
                        {
                            k: v
                            for k, v in row.items()
                            if k != mapping.get("captured_at")
                        },
                    ]
                )
                undated += not field("pub_time")
                if key in updates:
                    if updates[key] != checksum:
                        raise ValueError("conflict")
                    continue
                updates[key] = checksum
                prev = db.execute(
                    "SELECT digest FROM task_record WHERE key=?", (key,)
                ).fetchone()
                if prev and prev[0] == checksum:
                    continue
                if prev:
                    changed += 1
                elif cid:
                    replies += 1
                else:
                    posts += 1
                delta.append(row)

            def commit(sid):
                db.executemany(
                    "INSERT OR REPLACE INTO task_record VALUES(?,?)", updates.items()
                )
                db.execute(
                    "INSERT OR REPLACE INTO task_last VALUES(?,?)", (tid, fingerprint)
                )
                log(
                    "入库 #" + str(sid) if sid else "无变化",
                    (
                        len(rows),
                        posts,
                        replies,
                        changed,
                        len(rows) - len(delta),
                        undated,
                    ),
                )

            # On upgrade, seed row fingerprints from already imported unchanged files.
            if (
                legacy
                and not db.execute(
                    "SELECT 1 FROM task_last WHERE id=?", (tid,)
                ).fetchone()
            ):
                old = hashlib.sha256(
                    raw
                    + json.dumps(
                        [job["project"], job.get("mapping"), fmt], sort_keys=True
                    ).encode()
                ).hexdigest()
                if db.execute(
                    "SELECT 1 FROM monitor_seen WHERE fingerprint=?", (old,)
                ).fetchone():
                    with db:
                        db.executemany(
                            "INSERT OR IGNORE INTO task_record VALUES(?,?)",
                            updates.items(),
                        )
                        db.execute(
                            "INSERT INTO task_last VALUES(?,?)", (tid, fingerprint)
                        )
                        log("旧批次已导入", (len(rows), 0, 0, 0, len(rows), undated))
                    counts["legacy_inputs"] += 1
                    return
            if delta:
                for col in filter(None, mapping.values()):
                    if not any(col in row for row in delta):
                        delta[0][col] = None
                feeds.ingest_rows(db, project, delta, mapping, on_ingest=commit)
                counts["new_batches"] += 1
            else:
                with db:
                    commit(None)
                counts["unchanged_rows"] += 1
        except Exception as exc:
            db.rollback()
            counts["failed"] += 1
            with db:
                log(failure_hint(exc))
            if errors is not None and len(errors) < 50:
                errors.append([name, failure_hint(exc)])

    for path in sorted(inbox.iterdir()):
        if (
            path.is_symlink()
            or not path.is_file()
            or path.suffix.lower()
            not in (".csv", ".json", ".jsonl", ".xlsx", ".xls", ".ndjson")
        ):
            continue

        def read(path=path):
            with path.open("rb") as f:
                return f.read(MAX + 1)

        process(
            path.name,
            {"project": path.stem.split("__")[0]},
            read,
            path.suffix.lower()[1:],
            ["file", path.name],
            file_path=path,
        )
    tasks = list(
        db.execute(
            """SELECT j.project,j.post,j.kind,p.start,p.pages,p.threads,p.reply_pages
        FROM crawler_job j LEFT JOIN crawler_plan p ON j.project=p.project AND j.post=p.post AND p.start=0 AND j.kind='comments'
        UNION ALL SELECT project,post,'comments',start,pages,threads,reply_pages FROM crawler_plan WHERE start>0
        ORDER BY 3 DESC"""
        )
    )
    for project, post, kind, start, pages, threads, reply_pages in tasks:
        job = crawler.job(project, post, kind)
        if pages:
            job.update(
                start=start, pages=pages, threads=threads, reply_pages=reply_pages
            )
        process(
            job_name(job),
            job,
            (
                partial(crawler.traverse, job, fetch, MAX)
                if pages
                else partial(fetch, job)
            ),
            "json",
            task_key(job),
            normalized=bool(pages),
        )
    config = folder / "sources.json"
    if config.exists():
        try:
            jobs = json.loads(config.read_text(encoding="utf8"))
            if not isinstance(jobs, list):
                raise ValueError("Invalid config")
        except Exception as exc:

            def invalid(exc=exc):
                raise exc

            process("sources.json", {}, invalid, "json", "config")
            jobs = []
        for index, job in enumerate(jobs, 1):
            ref = job if isinstance(job, dict) else {}
            process(
                f"sources.json · 接口 {index}",
                job,
                partial(fetch, job),
                "json",
                ["api", ref.get("url"), ref.get("project")],
            )
    if breakdown is not None:
        breakdown.update(counts)
    added = counts["new_snapshots"] + counts["new_batches"]
    unchanged = sum(
        counts[k]
        for k in (
            "duplicate_snapshots",
            "unchanged_inputs",
            "legacy_inputs",
            "unchanged_rows",
        )
    )
    return "新增 %d · 重复 %d · 失败 %d" % (added, unchanged, counts["failed"])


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

    def run_once(self):
        errors, breakdown = [], {}
        try:
            with closing(self.open_db(self.folder)) as db:
                result = scan(db, self.folder, errors, breakdown=breakdown)
        except Exception as exc:
            hint = failure_hint(exc)
            result = f"扫描失败 · {type(exc).__name__} · {hint}"
            errors = [["工作台", hint], *errors[:49]]
        stamp = datetime.now(timezone(timedelta(hours=8))).strftime("%m-%d %H:%M")
        self.last = stamp + " · " + result
        self.recent = [
            dict(summary=self.last, errors=errors, breakdown=breakdown),
            *self.recent[:9],
        ]

    def loop(self):
        while not self.stop.is_set():
            if self.flag.exists() or self.wake.is_set():
                with self.lock:
                    self.wake.clear()
                    self.run_once()
            self.wake.wait(900)
