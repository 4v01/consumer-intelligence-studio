"""Bounded, file-backed staging. No user-supplied paths in the HTTP interface."""

from contextlib import contextmanager, closing
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, hashlib, json, sqlite3, zipfile

import pandas as pd
from . import feeds, warehouse as wh, monitor

CHUNK = 5000
MAX_BYTES = 2 * 1024**3
FORMATS = {".jsonl", ".ndjson", ".csv", ".xlsx", ".xls"}


def schema(db):
    db.execute(
        """CREATE TABLE IF NOT EXISTS volume_row(sample_id INTEGER REFERENCES sample,
        sheet TEXT,line INTEGER,raw TEXT,PRIMARY KEY(sample_id,sheet,line))"""
    )
    db.execute("""CREATE TABLE IF NOT EXISTS volume_import(project TEXT,file_hash TEXT,
        choices TEXT,sample_id INTEGER REFERENCES sample,total INTEGER,
        PRIMARY KEY(project,file_hash,choices))""")


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def cell(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return feeds.value(v)


def head(values, sheet):
    cols = [cell(v).strip() for v in values]
    while cols and not cols[-1]:
        cols.pop()
    if not all(cols) or len(set(cols)) != len(cols) or len(cols) > 512:
        raise ValueError(f"{sheet} 第 1 行存在空列名、重名或超过 512 列")
    return cols


@contextmanager
def sheets(path):
    ext = path.suffix.lower()
    if ext not in FORMATS or path.stat().st_size > MAX_BYTES:
        raise ValueError("请使用 2 GiB 以内的 XLSX、XLS、CSV 或 JSONL")
    if ext in (".csv", ".jsonl", ".ndjson"):
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield [("数据", False, None, lambda: csv.reader(f) if ext == ".csv" else f)]
        return
    if ext == ".xlsx":
        with zipfile.ZipFile(path) as archive:
            if sum(i.file_size for i in archive.infolist()) > 8 * 1024**3:
                raise ValueError("工作簿解压后超过 8 GiB，请分文件")
    try:
        from python_calamine import CalamineWorkbook
    except ImportError:
        CalamineWorkbook = None
    if CalamineWorkbook and (ext == ".xls" or path.stat().st_size < 64 * 1024**2):
        try:
            book = CalamineWorkbook.from_path(str(path))
        except Exception as exc:
            raise ValueError("工作簿无法打开，请取消加密并另存为 XLSX") from exc
        with book:
            yield [
                (
                    m.name,
                    str(m.visible) != "SheetVisibleEnum.Visible",
                    lambda name=m.name: book.get_sheet_by_name(name).height,
                    lambda name=m.name: book.get_sheet_by_name(name).iter_rows(),
                )
                for m in book.sheets_metadata
                if str(m.typ) == "SheetTypeEnum.WorkSheet"
            ]
    else:
        if ext == ".xls":
            raise ValueError("请另存为 XLSX，或安装 python-calamine")
        from openpyxl import load_workbook

        with closing(
            load_workbook(path, read_only=True, data_only=True, keep_links=False)
        ) as book:
            yield [
                (s.title, s.sheet_state != "visible", s.max_row, lambda s=s: s.values)
                for s in book
            ]


def records(path, sheet, reader):
    cols = None
    for n, values in enumerate(reader(), 1):
        if path.suffix.lower() in (".jsonl", ".ndjson"):
            if not values.strip():
                continue
            try:
                row = json.loads(values)
            except ValueError as exc:
                raise ValueError(f"{sheet} 第 {n} 行不是有效 JSON") from exc
            if not isinstance(row, dict) or not row or any(not k.strip() for k in row):
                raise ValueError(f"{sheet} 第 {n} 行需要带字段名的 JSON 对象")
            yield n, row
        else:
            if not any(v is not None and v != "" for v in values):
                continue
            if cols is None:
                cols = head(values, sheet)
                continue
            if any(cell(v) for v in values[len(cols) :]):
                raise ValueError(f"{sheet} 第 {n} 行超出表头")
            yield n, {
                c: cell(values[i]) if i < len(values) else ""
                for i, c in enumerate(cols)
            }


def inspect(path):
    out = []
    with sheets(path) as entries:
        for sheet, hidden, size, reader in entries:
            info = dict(name=sheet, hidden=hidden, estimate=None, columns=[], rows=[])
            out.append(info)
            if hidden:
                continue
            try:
                if callable(size):
                    size = size()
                rows = []
                for n, r in records(path, sheet, reader):
                    rows.append(r)
                    if len(rows) == 5:
                        break
                if len({k for row in rows for k in row}) > 512:
                    raise ValueError("预览超过 512 列，请拆表")
                if not rows:
                    continue
                if size:
                    info["estimate"] = max(0, size - 1)
                info["columns"] = list(dict.fromkeys(k for r in rows for k in r))
                info["rows"] = [
                    [cell(r.get(k))[:120] for k in info["columns"]] for r in rows
                ]
            except ValueError as e:
                info["error"] = str(e)
    return out


@lru_cache(4096)
def date_of(value):
    t = pd.Timestamp(value)
    if pd.isna(t):
        raise ValueError("无效日期")
    return t.isoformat()


def pack(row, mapping, name, location):
    selected = {k: v for k, v in mapping.items() if v in row}
    data, meta = feeds.normalize(row, selected, name, "volume-1", location)
    source, ext = data["source"], data["external_id"]
    title, body = data.get("headline", ""), data.get("content", "")
    label = data.get("sentiment_c", "")
    if not (title or body) or label not in ("", "-1", "0", "1"):
        raise ValueError("缺少文字或标签不是 -1 / 0 / 1")
    root = meta.get("root_id", ext)
    cid = meta.get("comment_id", "")
    parent = meta.get("parent_id", "")
    key = monitor.digest([name, source, root, cid])
    signature = monitor.digest(
        [
            {k: v for k, v in selected.items() if k != "captured_at"},
            {k: v for k, v in row.items() if k != mapping.get("captured_at")},
        ]
    )
    pub = data.get("pub_time", "")
    return (
        source,
        ext,
        date_of(pub) if pub else "",
        title,
        body,
        data.get("url", ""),
        label,
        wh.fingerprint(title, body),
        json.dumps(meta, ensure_ascii=False),
        key,
        signature,
        monitor.digest([name, source, root, parent]) if parent else None,
        int(bool(cid)),
    )


def stage(tmp, path, name, choices):
    tmp.execute(
        """CREATE TABLE payload("""
        + wh.BATCH_COLUMNS
        + """,k TEXT PRIMARY KEY,sig TEXT,
      parent TEXT,cid INTEGER,sheet TEXT,line INTEGER,raw TEXT)"""
    )
    tmp.execute("""CREATE TRIGGER conflict BEFORE INSERT ON payload
        WHEN EXISTS(SELECT 1 FROM payload WHERE k=new.k AND (sig<>new.sig OR meta<>new.meta))
        BEGIN SELECT RAISE(ABORT,'conflict'); END""")
    total = 0

    def flush(batch):
        with tmp:
            try:
                tmp.executemany(
                    "INSERT OR IGNORE INTO payload VALUES(" + ",".join("?" * 16) + ")",
                    batch,
                )
            except sqlite3.IntegrityError as e:
                for r in batch:
                    old = tmp.execute(
                        "SELECT sheet,line FROM payload WHERE k=? AND (sig<>? OR meta<>?)",
                        (r[9], r[10], r[8]),
                    ).fetchone()
                    if old:
                        raise ValueError(
                            f"{r[13]} 第 {r[14]} 行与 {old[0]} 第 {old[1]} 行同一编号冲突"
                        ) from e
                raise

    batch = []
    with sheets(path) as entries:
        visible = {s for s, h, _, _ in entries if not h}
        if choices is not None and (not choices or not set(choices) <= visible):
            raise ValueError("请选择有效且可见的工作表")
        for sheet, hidden, _, reader in entries:
            if hidden or (choices is not None and sheet not in choices):
                continue
            mapping = None
            for n, row in records(path, sheet, reader):
                if mapping is None:
                    mapping = (
                        {k: v for k, v in choices[sheet].items() if v}
                        if choices is not None
                        else {k: k for k in feeds.FIELDS}
                    )
                    if (
                        not set(mapping) <= feeds.FIELDS
                        or (
                            choices is not None
                            and path.suffix.lower() not in (".jsonl", ".ndjson")
                            and not set(mapping.values()) <= set(row)
                        )
                        or len(set(mapping.values())) != len(mapping)
                        or not {"source", "external_id"} <= set(mapping)
                        or not {"content", "headline"} & set(mapping)
                    ):
                        raise ValueError(
                            f"{sheet} 表头请匹配平台、原帖 ID、正文或标题，不能重复选列"
                        )
                try:
                    packed = pack(row, mapping, name, f"{sheet} {n}")
                    raw = json.dumps(row, ensure_ascii=False, allow_nan=False)
                except (KeyError, TypeError, ValueError, OverflowError) as e:
                    raise ValueError(
                        f"{sheet} 第 {n} 行请核对字段、编号与日期。{str(e)[:100]}"
                    ) from e
                batch.append((*packed, sheet, n, raw))
                total += 1
                if len(batch) >= CHUNK:
                    flush(batch)
                    batch.clear()
        if batch:
            flush(batch)
    if not total:
        raise ValueError("没有可用数据行")
    if tmp.execute("SELECT 1 FROM payload WHERE parent IS NOT NULL LIMIT 1").fetchone():
        tmp.execute("CREATE INDEX parents ON payload(parent)")
        cycle = tmp.execute(
            """WITH RECURSIVE ok(k) AS (
            SELECT k FROM payload a WHERE parent IS NULL OR NOT EXISTS(SELECT 1 FROM payload b WHERE b.k=a.parent)
            UNION ALL SELECT a.k FROM payload a JOIN ok ON a.parent=ok.k)
            SELECT sheet,line FROM payload WHERE k NOT IN (SELECT k FROM ok) LIMIT 1"""
        ).fetchone()
        if cycle:
            raise ValueError(f"{cycle[0]} 第 {cycle[1]} 行回复关系存在循环")
    return total


def ingest(db, path, name, choices=None):
    name = name.strip()
    if not name:
        raise ValueError("请输入项目名称")
    schema(db)
    monitor.schema(db)
    digest = checksum(path)
    inputs = (name, digest, json.dumps(choices, sort_keys=True))

    def replay():
        old = db.execute(
            "SELECT sample_id,total FROM volume_import WHERE project=? AND file_hash=? AND choices=?",
            inputs,
        ).fetchone()
        if old:
            return dict(
                sid=old[0],
                total=old[1],
                added=0,
                posts=0,
                replies=0,
                changed=0,
                undated=0,
            )

    if hit := replay():
        return hit
    with TemporaryDirectory() as folder:
        store = Path(folder) / "stage.sqlite"
        with closing(sqlite3.connect(store)) as tmp:
            total = stage(tmp, path, name, choices)
        if checksum(path) != digest:
            raise ValueError("读取期间文件发生变化，请等待保存结束后重试")
        db.execute("ATTACH DATABASE ? AS incoming", (str(store),))
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                if hit := replay():
                    return hit
                db.execute(
                    """DELETE FROM incoming.payload WHERE EXISTS
                    (SELECT 1 FROM task_record WHERE key=payload.k AND digest=payload.sig)"""
                )
                added, changed, replies, undated = db.execute(
                    """SELECT count(*),count(t.key),count(*) FILTER(WHERE t.key IS NULL AND cid=1),
                   count(*) FILTER(WHERE published='') FROM incoming.payload b LEFT JOIN task_record t ON b.k=t.key"""
                ).fetchone()
                sid = None
                if added:
                    project = wh.key(db, "project", name=name)
                    sid = wh.key(
                        db,
                        "sample",
                        project_id=project,
                        checksum=monitor.digest(["volume", *inputs]),
                    )
                    wh.publish(db, sid, staged=True)
                    db.execute(
                        "INSERT INTO volume_row SELECT ?,sheet,line,raw FROM incoming.payload",
                        (sid,),
                    )
                    db.execute(
                        "INSERT OR REPLACE INTO task_record SELECT k,sig FROM incoming.payload"
                    )
                db.execute(
                    "INSERT INTO volume_import VALUES(?,?,?,?,?)", (*inputs, sid, total)
                )
                return dict(
                    sid=sid,
                    total=total,
                    added=added,
                    posts=added - changed - replies,
                    replies=replies,
                    changed=changed,
                    undated=undated,
                )
        finally:
            db.execute("DETACH DATABASE incoming")


def overview(db, sid, offset):
    rows = db.execute(
        """SELECT p.name,substr(o.published,1,7),count(*),sum(o.original=1),sum(o.original=0),sum(o.original=-1),sum(o.original IS NULL)
    FROM observation o JOIN revision r ON r.id=o.revision_id JOIN item i ON i.id=r.item_id
    JOIN platform p ON p.id=i.platform_id WHERE o.sample_id=? GROUP BY 1,2 ORDER BY 2 DESC,1 LIMIT 101 OFFSET ?""",
        (sid, max(offset, 0)),
    ).fetchall()
    return dict(
        rows=rows[:100],
        more=len(rows) > 100,
        raw=bool(
            db.execute(
                "SELECT 1 FROM volume_row WHERE sample_id=? LIMIT 1", (sid,)
            ).fetchone()
        ),
    )


def subset(db, sid, size, term):
    """Materialize membership once, preserving original revisions and provenance."""
    if not 1 <= size <= 5000:
        raise ValueError("请选择 1 至 5000 条")
    term = term.strip()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """CREATE TABLE IF NOT EXISTS sample_origin(sample_id INTEGER PRIMARY KEY REFERENCES sample,source_id INTEGER REFERENCES sample,term TEXT,requested INTEGER)"""
        )
        source = db.execute(
            "SELECT p.name FROM sample s JOIN project p ON p.id=s.project_id WHERE s.id=?",
            (sid,),
        ).fetchone()
        if not source:
            raise ValueError("批次不存在")
        project = wh.key(
            db,
            "project",
            name=source[0]
            + " · 抽样 #"
            + str(sid)
            + "-"
            + str(db.execute("SELECT max(id)+1 FROM sample").fetchone()[0]),
        )
        child = wh.key(
            db,
            "sample",
            project_id=project,
            checksum=monitor.digest(["subset", project, sid, size, term]),
        )
        db.execute(
            """INSERT INTO observation SELECT ?,o.revision_id,o.published,o.url,o.original
        FROM observation o JOIN revision r ON r.id=o.revision_id WHERE sample_id=? AND
        (?='' OR instr(lower(r.headline),lower(?)) OR instr(lower(r.content),lower(?))) ORDER BY random() LIMIT ?""",
            (child, sid, term, term, term, size),
        )
        if not db.execute(
            "SELECT 1 FROM observation WHERE sample_id=?", (child,)
        ).fetchone():
            raise ValueError("没有匹配行，请修改关键词")
        db.execute(
            """INSERT INTO note_detail SELECT ?,n.revision_id,n.metadata FROM observation o JOIN note_detail n ON n.revision_id=o.revision_id AND n.sample_id=? WHERE o.sample_id=?""",
            (child, sid, child),
        )
        db.execute(
            "INSERT INTO sample_origin VALUES(?,?,?,?)", (child, sid, term, size)
        )
        return child
