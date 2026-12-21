"""Project-specific chart snapshots in the warehouse backup."""

import base64
import hashlib
import json
import math
import re


def validate_chart(chart):
    if not isinstance(chart, dict):
        raise ValueError("图表数据格式错误")
    labels = chart.get("labels")
    series = chart.get("series")
    pct = chart.get("percent")
    if not (
        isinstance(labels, list)
        and 1 <= len(labels) <= 80
        and all(isinstance(x, str) for x in labels)
        and isinstance(series, list)
        and 1 <= len(series) <= 8
        and isinstance(pct, list)
        and all(type(x) is bool for x in pct)
    ):
        raise ValueError("图表轴格式错误")
    for s in series:
        if not (
            isinstance(s, dict)
            and s.get("type") in ("bar", "line", "area")
            and isinstance(s.get("name"), str)
            and isinstance(s.get("values"), list)
            and len(s["values"]) == len(labels)
            and all(
                v is None
                or (type(v) in (int, float) and abs(v) < 1e100 and math.isfinite(v))
                for v in s["values"]
            )
        ):
            raise ValueError("图表序列格式错误")


def _number(value, limit=1e100):
    return type(value) in (int, float) and abs(value) < limit


def _paint(style):
    if not isinstance(style, dict) or set(style) - {"color", "transparency"}:
        return False
    color = style.get("color", "000000")
    alpha = style.get("transparency")
    return (
        isinstance(color, str)
        and re.fullmatch("[0-9A-Fa-f]{6}", color)
        and _number(alpha)
        and 0 <= alpha <= 100
    )


def validate_art(slide):
    if "underlay" in slide and not (
        isinstance(slide["underlay"], str)
        and slide["underlay"].startswith("data:image/png;base64,")
    ):
        raise ValueError("词云底图错误")
    if slide.get("matrix"):
        table = slide.get("table")
        if not (
            isinstance(table, dict)
            and isinstance(table.get("columns"), list)
            and len(table["columns"]) == 6
            and all(isinstance(x, str) for x in table["columns"])
            and isinstance(table.get("rows"), list)
            and len(table["rows"]) == 5
            and all(
                isinstance(r, list)
                and len(r) == 6
                and isinstance(r[0], str)
                and all(v is None or _number(v) for v in r[1:])
                for r in table["rows"]
            )
        ):
            raise ValueError("敏感性矩阵格式错误")
    xy = slide.get("xy")
    if xy is not None:
        if not (
            isinstance(xy, dict)
            and type(xy.get("bubble")) is bool
            and isinstance(xy.get("axes"), list)
            and len(xy["axes"]) == 2
            and all(isinstance(a, str) for a in xy["axes"])
            and isinstance(xy.get("points"), list)
            and 1 <= len(xy["points"]) <= 500
            and isinstance(xy.get("names"), list)
            and len(xy["names"]) == len(xy["points"])
            and all(isinstance(n, str) for n in xy["names"])
            and all(
                isinstance(p, list)
                and len(p) == 2 + xy["bubble"]
                and all(map(_number, p))
                and (not xy["bubble"] or p[2] >= 0)
                for p in xy["points"]
            )
        ):
            raise ValueError("坐标图格式错误")
    shapes = slide.get("graphics")
    if shapes is None:
        return
    if not isinstance(shapes, list) or not 1 <= len(shapes) <= 1200:
        raise ValueError("图形数量异常")
    remaining = 24000
    for item in shapes:
        if not isinstance(item, dict) or not _paint(item.get("fill")):
            raise ValueError("填色格式错误")
        if "text" in item:
            f = item.get("frame")
            if f is not None and not (
                isinstance(f, dict)
                and _paint(dict(color=f.get("color"), transparency=0))
                and _number(f.get("width"), 100)
                and type(f.get("dash")) is bool
            ):
                raise ValueError("词云边框格式错误")
            if not (
                isinstance(item["text"], str)
                and type(item.get("bold")) is bool
                and all(
                    _number(item.get(k), 1000)
                    for k in ("x", "y", "w", "h", "size", "rotate")
                )
            ):
                raise ValueError("文本图形错误")
            continue
        path = item.get("path")
        if not (
            _paint(item.get("line"))
            and _number(item.get("width"), 11)
            and isinstance(path, list)
            and 2 <= len(path) <= remaining
        ):
            raise ValueError("图形路径错误")
        remaining -= len(path)
        for step in path:
            if not (
                isinstance(step, list)
                and step
                and isinstance(step[0], str)
                and len(step) == {"M": 3, "L": 3, "C": 7, "Q": 5, "Z": 1}.get(step[0])
                and all(_number(v, 1000) for v in step[1:])
            ):
                raise ValueError("图形指令错误")
        if path[0][0] != "M":
            raise ValueError("缺少图形起点")


PNG = "data:image/png;base64,"
IMAGE_KEYS = ("img", "underlay")


class Conflict(ValueError):
    def __init__(self, latest):
        self.latest = latest
        super().__init__(f"其他窗口已更新至 v{latest}，本次未覆盖。请先导出备份。")


def _schema(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS deck_draft (project INTEGER PRIMARY KEY, version INTEGER, body TEXT)"
    )
    db.execute("""CREATE TABLE IF NOT EXISTS deck_image (
        project INTEGER, id TEXT, png BLOB NOT NULL, staged INTEGER,
        PRIMARY KEY (project, id))""")
    db.execute(
        "CREATE TABLE IF NOT EXISTS deck_workspace (id INTEGER PRIMARY KEY, token TEXT)"
    )
    if not db.execute("SELECT 1 FROM deck_workspace WHERE id=1").fetchone():
        with db:
            db.execute(
                "INSERT OR IGNORE INTO deck_workspace VALUES (1,lower(hex(randomblob(16))))"
            )


def _project(db, req):
    _schema(db)
    pid = int(req["project"])
    if pid and not db.execute("SELECT 1 FROM project WHERE id=?", (pid,)).fetchone():
        raise ValueError("项目不存在")
    return pid


def _png(data):
    if not isinstance(data, str) or not data.startswith(PNG):
        raise ValueError("需要 PNG 快照")
    raw = base64.b64decode(data[len(PNG) :], validate=True)
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("无效 PNG")
    return "png:" + hashlib.sha256(raw).hexdigest(), raw


def _latest(db, pid):
    row = db.execute(
        "SELECT version FROM deck_draft WHERE project=?", (pid,)
    ).fetchone()
    return row[0] if row else 0


def upload(db, req):
    """Stage immutable images. A failed or stale save cannot remove live references."""
    pid = _project(db, req)
    key, raw = _png(req["data"])
    if key != req["id"]:
        raise ValueError("图像校验失败")
    with db:
        db.execute("BEGIN IMMEDIATE")
        latest = _latest(db, pid)
        if latest != int(req["version"]):
            raise Conflict(latest)
        db.execute("DELETE FROM deck_image WHERE staged < strftime('%s','now') - 86400")
        db.execute(
            """INSERT INTO deck_image VALUES(?,?,?,strftime('%s','now'))
          ON CONFLICT(project,id) DO UPDATE SET staged=excluded.staged
          WHERE deck_image.staged IS NOT NULL""",
            (pid, key, raw),
        )
    return dict(id=key)


def _expand(db, pid, body):
    # Read body and blobs in the same snapshot, even during concurrent deletion.
    images = {}
    for page in body["pages"]:
        for field in IMAGE_KEYS:
            key = page.get(field)
            if not isinstance(key, str) or not key.startswith("png:"):
                continue
            if key not in images:
                row = db.execute(
                    "SELECT png FROM deck_image WHERE project=? AND id=?", (pid, key)
                ).fetchone()
                if row is None:
                    raise ValueError("快照资源缺失，请检查工作区备份")
                images[key] = PNG + base64.b64encode(row[0]).decode("ascii")
            page[field] = images[key]
    return list(images)


def handle(db, req):
    pid = _project(db, req)
    if "body" not in req:
        with db:
            if not db.in_transaction:
                db.execute("BEGIN")
            row = db.execute(
                "SELECT version,body FROM deck_draft WHERE project=?", (pid,)
            ).fetchone()
            body = json.loads(row[1]) if row else None
            known = _expand(db, pid, body) if row else []
            result = dict(version=row[0] if row else 0, body=body)
            if req.get("resources"):
                result.update(
                    known=known,
                    workspace=db.execute(
                        "SELECT token FROM deck_workspace WHERE id=1"
                    ).fetchone()[0],
                )
            return result
    body = req["body"]
    version = int(req["version"])
    with db:
        db.execute("BEGIN IMMEDIATE")
        latest = _latest(db, pid)
        if version != latest:
            raise Conflict(latest)
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("pages"), list)
            or len(body["pages"]) > 32
        ):
            raise ValueError("每份 Deck 最多 32 页")
        compact = dict(body, pages=[])
        used = set()
        for page in body["pages"]:
            if not isinstance(page, dict):
                raise ValueError("无效快照")
            slide = page.copy()
            for field in IMAGE_KEYS:
                if field not in slide:
                    continue
                key = slide[field]
                if isinstance(key, str) and key.startswith(PNG):
                    key, raw = _png(key)
                    db.execute(
                        "INSERT OR IGNORE INTO deck_image VALUES(?,?,?,NULL)",
                        (pid, key, raw),
                    )
                    slide[field] = key
                if not isinstance(key, str) or not re.fullmatch(
                    "png:[0-9a-f]{64}", key
                ):
                    raise ValueError("图表快照格式错误")
                used.add(key)
            compact["pages"].append(slide)
        _validate(compact)
        raw = json.dumps(compact, ensure_ascii=False, allow_nan=False)
        existing = {
            key
            for (key,) in db.execute(
                "SELECT id FROM deck_image WHERE project=?", (pid,)
            )
        }
        if not used <= existing:
            raise ValueError("图片尚未上传或已过期，请重新保存")
        db.executemany(
            "DELETE FROM deck_image WHERE project=? AND id=?",
            [(pid, key) for key in existing - used],
        )
        db.execute(
            "UPDATE deck_image SET staged=NULL WHERE project=? AND staged IS NOT NULL",
            (pid,),
        )
        if version == 0:
            result = db.execute(
                "INSERT OR IGNORE INTO deck_draft VALUES(?,1,?)", (pid, raw)
            )
        else:
            result = db.execute(
                "UPDATE deck_draft SET version=version+1,body=? WHERE project=? AND version=?",
                (raw, pid, version),
            )
        if not result.rowcount:
            raise Conflict(_latest(db, pid))
    return dict(version=version + 1)


def _validate(body):
    for slide in body["pages"]:
        if not isinstance(slide, dict) or not all(
            isinstance(slide.get(k), str)
            for k in ("title", "caption", "source", "notes", "img")
        ):
            raise ValueError("图表快照格式错误")
        validate_art({k: v for k, v in slide.items() if k != "underlay"})
        if slide.get("native") is not None:
            validate_chart(slide["native"])
        if (
            slide.get("theme", "studio") not in ("studio", "rose", "jade")
            or not isinstance(slide.get("links", []), list)
            or not all(isinstance(k, str) for k in slide.get("links", []))
        ):
            raise ValueError("报告样式或页间引用错误")
        if "kind" in slide:
            size = {
                "summary": 3,
                "bridge": 1,
                "compare": 2,
                "evidence": 3,
                "action": 3,
            }.get(slide["kind"])
            fields = slide.get("fields")
            if (
                not isinstance(fields, list)
                or len(fields) != size
                or not all(isinstance(v, str) for v in fields)
            ):
                raise ValueError("页面母版字段错误")
    params = body.get("inputs")
    if (
        not isinstance(params, list)
        or len(params) != 7
        or not all(
            type(x) in (int, float) and abs(x) < 1e100 and math.isfinite(x)
            for x in params
        )
    ):
        raise ValueError("试算参数错误")
