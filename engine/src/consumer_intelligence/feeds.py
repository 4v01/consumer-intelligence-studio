"""Local import adapters. Only named canonical fields enter analysis."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import io
import json
import sqlite3
import zipfile

import pandas as pd

from . import intake, warehouse as wh
from .model_runner import digest

FIELDS = set(
    "source external_id headline content pub_time sentiment_c url author_id campaign engagement comment_id parent_id captured_at collection_method account_type ocr_type".split()
)
LIMIT = 100000


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS input_archive(
       sample_id INTEGER PRIMARY KEY REFERENCES sample, mapping TEXT NOT NULL,
       payload TEXT NOT NULL)""")


def cursor_rows(cursor):
    """Consume a caller-executed DB-API SELECT; connection and credentials stay with caller."""
    names = [col[0] for col in cursor.description]
    if len(set(names)) != len(names):
        raise ValueError("结果集列名重复，请在查询中设置别名")
    rows = cursor.fetchmany(LIMIT + 1)
    if len(rows) > LIMIT:
        raise ValueError("单次最多 10 万行，请分批导入")
    return [dict(zip(names, r)) for r in rows]


def parse(raw, request):
    fmt = request.get("format", "")
    if request.get("xlsx") or fmt == "xlsx":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 64000000:
                raise ValueError("表格解压后过大")
        rows = pd.read_excel(
            io.BytesIO(raw), engine="openpyxl", dtype=str, keep_default_na=False
        ).to_dict("records")
    elif fmt in ("json", "jsonl", "ndjson"):
        text = raw.decode("utf-8-sig")
        if fmt == "json":
            doc = json.loads(text)
            rows = doc.get("rows", doc.get("data")) if isinstance(doc, dict) else doc
        else:
            rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    elif fmt in ("sqlite", "sqlite3", "db"):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "snapshot.sqlite"
            path.write_bytes(raw)
            with closing(
                sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
            ) as conn:
                conn.execute("PRAGMA trusted_schema=OFF")
                conn.execute("PRAGMA query_only=ON")
                tables = [
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND upper(sql) NOT LIKE 'CREATE VIRTUAL%' ORDER BY name"
                    )
                ]
                if not tables:
                    raise ValueError("快照没有可用数据表")
                table = request.get("table")
                if table is None:
                    return dict(tables=tables)
                if table not in tables:
                    raise ValueError("数据表不存在")
                rows = cursor_rows(
                    conn.execute('SELECT * FROM "' + table.replace('"', '""') + '"')
                )
    else:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
        if reader.fieldnames and len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("文件列名重复")
        rows = list(reader)
    return validate_rows(rows)


def validate_rows(rows):
    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= LIMIT
        or not all(
            isinstance(r, dict) and all(isinstance(k, str) and k.strip() for k in r)
            for r in rows
        )
    ):
        raise ValueError("需要 1 至 10 万行带列名的对象记录")
    return rows


def value(v):
    if v is None:
        return ""
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v).strip()


def preview(rows):
    names = list(dict.fromkeys(k for r in rows for k in r))
    return dict(
        columns=names,
        count=len(rows),
        rows=[[value(r.get(k))[:250] for k in names] for r in rows[:3]],
    )


def normalize(row, selected, name, payload_id, n, parents=None):
    data = {k: value(row.get(col)) for k, col in selected.items()}
    root = data["external_id"]
    source = data["source"]
    if not root or not source:
        raise ValueError(f"第 {n} 行缺少平台或原帖编号")
    cid = data.pop("comment_id", "")
    parent = data.pop("parent_id", "")
    if parent == "0":
        parent = ""
    if parent and (parent == cid or not cid):
        raise ValueError(f"第 {n} 行回复关系错误")
    meta = {"input_digest": payload_id, "record_kind": "评论" if cid else "主帖"}
    for field in ("collection_method", "account_type", "ocr_type"):
        if detail := data.pop(field, ""):
            meta[field] = detail[:80]
    if cid:
        if parents is not None:
            parents[(source, root, cid)] = (source, root, parent)
        data["external_id"] = "comment:" + digest([root, cid])
        meta.update(root_id=root, comment_id=cid, parent_id=parent)
    author = data.pop("author_id", "")
    if author:
        meta["author_key"] = digest([name.strip(), source, author])[:32]
    if campaign := data.pop("campaign", ""):
        meta["campaign"] = campaign
    if stamp := data.pop("captured_at", ""):
        try:
            captured = pd.Timestamp(stamp)
            if pd.isna(captured):
                raise ValueError
            meta["observed_at"] = captured.isoformat()
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"第 {n} 行采集时间无效，请填写日期时间或留空") from exc
    if count := data.pop("engagement", ""):
        if not count.isdecimal():
            raise ValueError(f"第 {n} 行互动量应为非负整数")
        meta["engagement"] = int(count)
    return data, meta


def ingest_rows(db, name, rows, mapping, *, on_ingest=None):
    """Import a JSON-compatible list, including optional comment and parent keys."""
    schema(db)
    intake.schema(db)
    validate_rows(rows)
    selected = {k: v for k, v in mapping.items() if v}
    if len(set(selected.values())) != len(selected):
        raise ValueError("同一列不能映射到多个字段")
    if (
        not set(selected) <= FIELDS
        or not {"source", "external_id"} <= set(selected)
        or not set(selected) & {"headline", "content"}
    ):
        raise ValueError("请匹配平台、原帖编号、标题或正文")
    if not set(selected.values()) <= {k for row in rows for k in row}:
        raise ValueError("映射列不在文件中")
    raw = json.dumps(rows, ensure_ascii=False, default=str, allow_nan=False)
    payload_id = digest([raw, selected])
    parents = {}
    normalized = []
    details = {}
    for n, row in enumerate(rows, 1):
        data, meta = normalize(row, selected, name, payload_id, n, parents)
        source = data["source"]
        key = (source, data["external_id"])
        encoded = json.dumps(meta, ensure_ascii=False, sort_keys=True)
        if details.setdefault(key, encoded) != encoded:
            raise ValueError(f"第 {n} 行编号重复且字段冲突")
        normalized.append(data)
    done = set()
    for start in parents:
        key = start
        path = set()
        while key in parents and key not in done:
            if key in path:
                raise ValueError("评论回复关系存在循环")
            path.add(key)
            key = parents[key]
        done.update(path)
    with db:
        path = pd.DataFrame(normalized)
        sid = wh.ingest(
            db, name, path, details=details, allow_undated=True, atomic_group=True
        )
        db.execute(
            "INSERT OR IGNORE INTO input_archive VALUES(?,?,?)",
            (sid, json.dumps(selected, ensure_ascii=False), raw),
        )
        if on_ingest:
            on_ingest(sid)
    return sid


def ingest_cursor(db, name, cursor, mapping):
    return ingest_rows(db, name, cursor_rows(cursor), mapping)


def pivot(db, request):
    """Group original columns locally without interpreting them as SQL or GPT inputs."""
    import math

    record = db.execute(
        "SELECT payload FROM input_archive WHERE sample_id=?", (int(request["sid"]),)
    ).fetchone()
    if not record:
        raise ValueError("此批次没有外部字段")
    rows = json.loads(record[0])
    fields = list(dict.fromkeys(k for r in rows for k in r))
    if "dimension" not in request:
        return {"fields": fields}
    dim = request["dimension"]
    metric = request.get("metric", "")
    if dim not in fields or (metric and metric not in fields):
        raise ValueError("请从已有字段中选择")
    groups = {}
    for row in rows:
        label = value(row.get(dim)) or "（空）"
        group = groups.setdefault(label, [0, 0, 0])
        group[0] += 1
        if not metric:
            continue
        try:
            x = float(value(row.get(metric)))
        except ValueError:
            continue
        if math.isfinite(x):
            group[1] += 1
            group[2] += x
    data = []
    for label, (n, k, total) in sorted(groups.items(), key=lambda p: -p[1][0])[:200]:
        if not math.isfinite(total):
            raise ValueError("数值合计过大")
        data.append(
            [label, n, k, total if k else None, round(total / k, 4) if k else None]
        )
    return dict(count=len(rows), groups=len(groups), data=data)
