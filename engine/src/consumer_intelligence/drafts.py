"""Project-specific chart snapshots in the warehouse backup."""

import json
import math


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
            and s.get("type") in ("bar", "line")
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


def handle(db, req):
    db.execute(
        "CREATE TABLE IF NOT EXISTS deck_draft (project INTEGER PRIMARY KEY, version INTEGER, body TEXT)"
    )
    pid = int(req["project"])
    if pid and not db.execute("SELECT 1 FROM project WHERE id=?", (pid,)).fetchone():
        raise ValueError("项目不存在")
    if "body" not in req:
        row = db.execute(
            "SELECT version,body FROM deck_draft WHERE project=?", (pid,)
        ).fetchone()
        return (
            dict(version=row[0], body=json.loads(row[1]))
            if row
            else dict(version=0, body=None)
        )
    body = req["body"]
    if (
        not isinstance(body, dict)
        or not isinstance(body.get("pages"), list)
        or len(body["pages"]) > 32
    ):
        raise ValueError("每份 Deck 最多 32 页")
    for slide in body["pages"]:
        if (
            not isinstance(slide, dict)
            or not all(
                isinstance(slide.get(k), str)
                for k in ("title", "caption", "source", "notes", "img")
            )
            or not slide["img"].startswith("data:image/png;base64,")
        ):
            raise ValueError("图表快照格式错误")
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
    version = int(req["version"])
    raw = json.dumps(body, ensure_ascii=False, allow_nan=False)
    with db:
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
            raise ValueError("其他窗口已更新，请先导出本页再刷新")
    return dict(version=version + 1)
