"""Local capture audits, comment history and bounded analytical reads."""

from contextlib import closing, nullcontext
from datetime import datetime, timedelta, timezone
import json
import re
import sqlite3
import time

from .crawler import identity
from . import pulse
from .model_runner import digest

CHINA = timezone(timedelta(hours=8))


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS capture_history(
        item_id INTEGER REFERENCES item, captured TEXT NOT NULL, project TEXT NOT NULL,
        date_raw TEXT, missing_text INTEGER, PRIMARY KEY(item_id,captured,project));
    CREATE TABLE IF NOT EXISTS comment_date_raw(
        comment_id INTEGER REFERENCES comment, captured TEXT, date_raw TEXT,
        PRIMARY KEY(comment_id,captured));
    CREATE TABLE IF NOT EXISTS field_test(
        key TEXT PRIMARY KEY, platform TEXT NOT NULL, keyword TEXT NOT NULL,
        captured_at TEXT NOT NULL, exported INTEGER NOT NULL, truncated INTEGER NOT NULL,
        counts TEXT NOT NULL, checked_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS comment(
        id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES item,
        external_id TEXT NOT NULL, parent TEXT, published TEXT NOT NULL,
        UNIQUE(item_id,external_id));
    CREATE TABLE IF NOT EXISTS comment_snapshot(
        comment_id INTEGER NOT NULL REFERENCES comment, captured TEXT NOT NULL,
        content TEXT NOT NULL, sentiment INTEGER CHECK(sentiment IN (-1,0,1)),
        PRIMARY KEY(comment_id,captured));
    CREATE TABLE IF NOT EXISTS pulse_review(id INTEGER PRIMARY KEY,project TEXT,platform TEXT,root TEXT,cid TEXT,captured TEXT,label TEXT,reviewed TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS pulse_member(
        project TEXT NOT NULL, comment_id INTEGER, captured TEXT, likes INTEGER, origin TEXT, verdict INTEGER,
        PRIMARY KEY(project,comment_id,captured),
        FOREIGN KEY(comment_id,captured) REFERENCES comment_snapshot(comment_id,captured));
    CREATE INDEX IF NOT EXISTS idx_comment_time ON comment(published);
    CREATE INDEX IF NOT EXISTS idx_item_time ON comment(item_id,published);
    CREATE INDEX IF NOT EXISTS idx_snapshot_time ON comment_snapshot(captured);
    CREATE INDEX IF NOT EXISTS idx_project_time ON capture_history(project,captured);
    CREATE TABLE IF NOT EXISTS comment_latest(comment_id INTEGER PRIMARY KEY,captured TEXT NOT NULL,
        FOREIGN KEY(comment_id,captured) REFERENCES comment_snapshot(comment_id,captured));
    CREATE TRIGGER IF NOT EXISTS update_latest AFTER INSERT ON comment_snapshot BEGIN
        INSERT INTO comment_latest VALUES(new.comment_id,new.captured)
        ON CONFLICT(comment_id) DO UPDATE SET captured=excluded.captured
        WHERE excluded.captured>comment_latest.captured;
    END;
    CREATE INDEX IF NOT EXISTS pulse_lookup ON pulse_member(comment_id,captured);
    """)
    if (
        not db.execute("SELECT 1 FROM comment_latest LIMIT 1").fetchone()
        and db.execute("SELECT 1 FROM comment_snapshot LIMIT 1").fetchone()
    ):
        with db:
            db.execute(
                "INSERT OR IGNORE INTO comment_latest SELECT comment_id,max(captured) FROM comment_snapshot GROUP BY comment_id"
            )


def stamp(value):
    if not isinstance(value, str) or not re.match(
        r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", value
    ):
        raise ValueError("需要完整日期及时间，不能用采集时间补发帖时间")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not t.tzinfo:
        t = t.replace(tzinfo=CHINA)
    return t.astimezone(CHINA).isoformat(timespec="microseconds")


def record_test(db, report):
    if report.get("schema") not in (
        "studio.quality.1",
        "studio.quality.2",
    ) or report.get("platform") not in (
        "小红书",
        "抖音",
    ):
        raise ValueError("请选择试采核对表生成的报告")
    n = report["exported"]
    keyword = report["keyword"].strip()
    if (
        type(n) != int
        or not 0 <= n <= 100
        or not 1 <= len(keyword) <= 60
        or len(report["checks"]) != n
    ):
        raise ValueError("试采记录数量或检索词无效")
    counts = {}

    def check(name, a=None, b=None):
        pair = report["counts"][name]
        hit, total = pair["numerator"], pair["denominator"]
        if (
            type(hit) != int
            or type(total) != int
            or not 0 <= hit <= total <= 100000
            or (a is not None and hit != a)
            or (b is not None and total != b)
        ):
            raise ValueError("计数不一致 " + name)
        counts[name] = [hit, total]

    for name in ("id", "content", "relevance", "pub_time"):
        values = [r[name] for r in report["checks"]]
        if any(
            v not in ("", "yes", "no", "unknown")
            and not (
                v == "missing"
                and (
                    name == "pub_time"
                    or (name == "content" and report["schema"] == "studio.quality.2")
                )
            )
            for v in values
        ):
            raise ValueError("无效核对标记")
        check(name, values.count("yes"), values.count("yes") + values.count("no"))
        if name == "pub_time":
            check("date_missing", values.count("missing"), n)
    check("recall")
    if counts["recall"][0] > n:
        raise ValueError("找回量超过样本量")
    if report["schema"] == "studio.quality.2":
        check(
            "text_missing", sum(r["content"] == "missing" for r in report["checks"]), n
        )
    else:
        check("text_missing")
    if (
        report["schema"] == "studio.quality.1"
        and counts["text_missing"][1] - counts["text_missing"][0] != n
    ):
        raise ValueError("缺文案计数冲突")
    record = (
        report["platform"],
        keyword,
        stamp(report["captured_at"]),
        n,
        int(report["truncated"] is True),
        json.dumps(counts),
    )
    with db:
        db.execute(
            "INSERT OR IGNORE INTO field_test(key,platform,keyword,captured_at,exported,truncated,counts) VALUES(?,?,?,?,?,?,?)",
            (digest(record), *record),
        )
    return counts


def comments(db, req, *, bulk=False, project="", origin="手动"):
    project = project or (req.get("project", "").strip() if not bulk else "")
    source, external, _ = identity(req["url"])
    item = db.execute(
        "SELECT i.id FROM item i JOIN platform p ON p.id=i.platform_id WHERE p.name=? AND i.external_id=?",
        (source, external),
    ).fetchone()
    if not item:
        raise ValueError("请先入库同一平台的原帖")
    captured = stamp(req["captured_at"])
    if not 1 <= len(req["rows"]) <= 2_000_000:
        raise ValueError("单次需要 1 至 200 万条评论")
    inserted = 0
    with nullcontext() if bulk else db:
        if not bulk:
            db.execute("BEGIN IMMEDIATE")
        db.execute(
            """CREATE TEMP TABLE IF NOT EXISTS new_comments(
            key TEXT PRIMARY KEY,parent TEXT,published TEXT,body TEXT,label INTEGER,raw TEXT,likes INTEGER)"""
        )
        db.execute(
            """CREATE TEMP TRIGGER IF NOT EXISTS check_comment BEFORE INSERT ON new_comments
        WHEN EXISTS(SELECT 1 FROM new_comments WHERE key=new.key AND
          (body<>new.body OR label IS NOT new.label OR likes IS NOT new.likes OR parent IS NOT new.parent OR published<>new.published))
        BEGIN SELECT RAISE(ABORT,'conflict'); END"""
        )

        def flush(batch):
            db.execute("DELETE FROM new_comments")
            try:
                db.executemany(
                    "INSERT OR IGNORE INTO new_comments VALUES(?,?,?,?,?,?,?)", batch
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("同一时间的评论快照冲突") from exc
            db.execute(
                "INSERT OR IGNORE INTO comment(item_id,external_id,parent,published) SELECT ?,key,parent,published FROM new_comments",
                item,
            )
            join = " FROM new_comments n JOIN comment c ON c.external_id=n.key AND c.item_id=? "
            if db.execute(
                "SELECT 1"
                + join
                + "WHERE c.parent IS NOT n.parent OR (c.published<>'' AND n.published<>'' AND c.published<>n.published) LIMIT 1",
                item,
            ).fetchone():
                raise ValueError("历史评论发布时间或父级不一致")
            if db.execute(
                "SELECT 1"
                + join
                + "JOIN comment_snapshot s ON s.comment_id=c.id WHERE c.published='' AND n.published>s.captured LIMIT 1",
                item,
            ).fetchone():
                raise ValueError("发布时间晚于首次采集")
            db.execute(
                """UPDATE comment AS c SET published=n.published FROM new_comments n
                WHERE c.item_id=? AND c.external_id=n.key AND c.published='' AND n.published<>''""",
                item,
            )
            db.execute(
                "INSERT OR IGNORE INTO comment_date_raw SELECT c.id,?,n.raw"
                + join
                + "WHERE n.raw<>''",
                (captured, *item),
            )
            if db.execute(
                "SELECT 1"
                + join
                + """JOIN comment_snapshot s ON s.comment_id=c.id AND s.captured=?
                WHERE s.content<>n.body OR s.sentiment IS NOT n.label LIMIT 1""",
                (*item, captured),
            ).fetchone():
                raise ValueError("同一时间的评论快照冲突")
            count = db.execute(
                "INSERT OR IGNORE INTO comment_snapshot SELECT c.id,?,n.body,n.label"
                + join,
                (captured, *item),
            ).rowcount
            if db.execute(
                "SELECT 1"
                + join
                + """JOIN pulse_member m ON m.comment_id=c.id AND m.project=? AND m.captured=?
                WHERE m.likes IS NOT n.likes LIMIT 1""",
                (*item, project, captured),
            ).fetchone():
                raise ValueError("同一采集时点点赞数冲突")
            db.execute(
                "INSERT OR IGNORE INTO pulse_member(project,comment_id,captured,likes,origin) SELECT ?,c.id,?,n.likes,?"
                + join,
                (project, captured, origin, *item),
            )
            db.execute("DELETE FROM new_comments")
            return count

        batch = []
        for row in req["rows"]:
            key = row["comment_id"]
            parent = row.get("parent") or None
            published = (
                "" if bulk and row.get("published") == "" else stamp(row["published"])
            )
            content = row["content"].strip()
            label = str(row.get("sentiment", ""))
            if (
                any(
                    not isinstance(v, str)
                    or not re.fullmatch("[a-zA-Z0-9_-]{1,100}", v)
                    for v in (key, parent)
                    if v is not None
                )
                or not key
                or key == parent
                or not 1 <= len(content) <= 5000
                or published > captured
                or label not in ("", "-1", "0", "1")
            ):
                raise ValueError("请核对评论编号、回复关系、时间与标签")
            likes = row.get("likes")
            if likes is not None and (
                type(likes) != int or not 0 <= likes <= 9007199254740991
            ):
                raise ValueError("点赞数须为非负整数或 null")
            batch.append(
                (
                    key,
                    parent,
                    published,
                    content,
                    int(label) if label else None,
                    (row.get("date_raw") or "")[:90],
                    likes,
                )
            )
            if len(batch) == 5000:
                inserted += flush(batch)
                batch.clear()
        if batch:
            inserted += flush(batch)
        parents = dict(
            db.execute(
                "SELECT external_id,parent FROM comment WHERE item_id=?", (item[0],)
            )
        )
        for key in list(parents):
            seen = set()
            while key in parents:
                if key in seen:
                    raise ValueError("回复关系形成循环")
                seen.add(key)
                key = parents.get(key)
            for node in seen:
                parents.pop(node, None)
    return {"inserted": inserted, "duplicates": len(req["rows"]) - inserted}


def timeline(db, req):
    source, external, _ = identity(req["url"])
    event = stamp(req["event"])
    days = int(req["days"])
    if not 1 <= days <= 90:
        raise ValueError("窗口应为 1 至 90 天")
    cutoff = (
        stamp(req["asof"])
        if req.get("asof")
        else datetime.now(CHINA).isoformat(timespec="microseconds")
    )
    mid = datetime.fromisoformat(event)
    start = (mid - timedelta(days=days)).isoformat(timespec="microseconds")
    end = (mid + timedelta(days=days)).isoformat(timespec="microseconds")
    result = []
    for a, b in ((start, event), (event, end)):
        total, pos, neg, neutral, replies = db.execute(
            """
          WITH eligible AS (
            SELECT c.id,c.parent FROM platform p JOIN item i ON p.id=i.platform_id JOIN comment c ON i.id=c.item_id
            WHERE p.name=? AND i.external_id=? AND c.published>=? AND c.published<?),
          point AS (
            SELECT e.id,l.captured FROM eligible e JOIN comment_latest l ON l.comment_id=e.id WHERE l.captured<=?
            UNION ALL
            SELECT e.id,max(s.captured) FROM eligible e JOIN comment_latest l ON l.comment_id=e.id
              JOIN comment_snapshot s ON s.comment_id=e.id WHERE l.captured>? AND s.captured<=? GROUP BY e.id)
          SELECT count(*),count(*) FILTER(WHERE s.sentiment=1),count(*) FILTER(WHERE s.sentiment=-1),
                 count(*) FILTER(WHERE s.sentiment=0),count(c.parent)
          FROM point x JOIN eligible c ON x.id=c.id JOIN comment_snapshot s ON s.comment_id=x.id AND s.captured=x.captured
        """,
            (source, external, a, b, cutoff, cutoff, cutoff),
        ).fetchone()
        scored = pos + neg + neutral
        result.append(
            dict(
                start=a,
                end=b,
                total=total,
                positive=pos,
                negative=neg,
                neutral=neutral,
                unlabeled=total - scored,
                replies=replies,
                positive_rate=pos / scored if scored else None,
                partial=cutoff < b,
            )
        )
    return result


TABLES = set(
    "platform project item revision sample observation capture external_review human_review analysis comment pulse_member pulse_review comment_snapshot comment_latest signal_snapshot board_card volume_import sample_origin note_detail field_test capture_history comment_date_raw lens_run lens_input lens_cell".split()
)
FUNCTIONS = set(
    "count sum avg min max total round abs nullif coalesce length lower upper substr date strftime json_extract row_number lag lead".split()
)


def authorize(action, arg1, arg2, dbname, source):
    if (
        action == sqlite3.SQLITE_SELECT
        or (action == sqlite3.SQLITE_READ and arg1 in TABLES)
        or (action == sqlite3.SQLITE_FUNCTION and arg2 in FUNCTIONS)
    ):
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def query(path, sql):
    if (
        not isinstance(sql, str)
        or len(sql) > 4000
        or not re.match(r"^\s*(select|with)\b", sql, re.I)
    ):
        raise ValueError("仅允许短 SELECT 或 WITH 查询")
    with closing(
        sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
    ) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        if hasattr(db, "setlimit"):
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2_000_000)
            db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 40)
            db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
        db.set_authorizer(authorize)
        until = time.monotonic() + 1
        db.set_progress_handler(lambda: time.monotonic() > until, 1000)
        try:
            cur = db.execute(sql)
            if cur.description is None:
                raise ValueError("需要返回结果的查询")
            rows = []
            for row in cur:
                if len(rows) == 200:
                    return dict(
                        columns=[c[0] for c in cur.description],
                        rows=rows,
                        truncated=True,
                    )
                rows.append([str(v)[:300] if v is not None else None for v in row])
            return dict(
                columns=[c[0] for c in cur.description], rows=rows, truncated=False
            )
        except sqlite3.Error as exc:
            raise ValueError("查询被拒绝、超时或语法错误 · " + str(exc)) from exc


def history(db, req):
    """Commit one archive file atomically. Reuse item IDs across independent files."""
    from . import intake, warehouse

    data = req["file"]
    name = req["name"].strip()
    if not name or len(name) > 200:
        raise ValueError("请输入研究项目名称")
    if data["schema"] in ("studio.capture.1", "studio.capture.2"):
        rows, threads = data["rows"], data.get("threads", [])
    elif data["schema"] == "studio.comments.1":
        rows, threads = [], [data]
    else:
        raise ValueError("请选择 Studio 作品或评论 JSON")
    if (
        not isinstance(rows, list)
        or not isinstance(threads, list)
        or len(rows) > 500
        or len(threads) > 500
        or not (rows or threads)
    ):
        raise ValueError("每份文件最多 500 篇作品和 500 组评论")
    result = dict(works=0, empty=0, comments=0, undated=0, duplicates=0)

    def item(url):
        platform, external, _ = identity(url)
        pid = warehouse.key(db, "platform", name=platform)
        return warehouse.key(db, "item", platform_id=pid, external_id=external)

    with db:
        db.execute("BEGIN IMMEDIATE")
        valid = []
        for row in rows:
            missing = not row["content"].strip()
            db.execute(
                """INSERT INTO capture_history VALUES(?,?,?,?,?)
                ON CONFLICT(item_id,captured,project) DO UPDATE SET missing_text=min(missing_text,excluded.missing_text)""",
                (
                    item(row["url"]),
                    stamp(data["captured_at"]),
                    name,
                    row.get("date_raw", "")[:90],
                    int(missing),
                ),
            )
            if missing:
                result["empty"] += 1
            else:
                valid.append(row)
        if valid:
            batch = intake.collect(
                db,
                dict(
                    mode="browser",
                    name=name,
                    keyword=data.get("keyword") or req.get("keyword", ""),
                    rows=valid,
                    allow_undated=True,
                ),
                None,
                atomic_group=True,
            )
            result["works"] = batch["count"]
            result["sample"] = batch["id"]
        for thread in threads:
            if thread["schema"] != "studio.comments.1":
                raise ValueError("评论文件版本不支持")
            item(thread["url"])
            stats = comments(db, thread, bulk=True, project=name, origin="归档")
            result["comments"] += stats["inserted"]
            result["duplicates"] += stats["duplicates"]
            result["undated"] += sum(not c.get("published") for c in thread["rows"])
    return result
