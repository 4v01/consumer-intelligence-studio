"""Project-scoped tabular sources, projection and independently auditable tests."""

from dataclasses import dataclass
import numpy as np
import csv, hashlib, io, json, math, re
from . import research, campaign


def scalar(value):
    """Convert NumPy numbers before JSON fingerprinting, rule evaluation and export."""
    if isinstance(value, np.integer) and not isinstance(value, np.timedelta64):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


@dataclass
class Table:
    columns: list
    rows: list
    scope: str

    def __post_init__(self):
        self.rows = [[scalar(v) for v in row] for row in self.rows]

    def project(self, names):
        if (
            not isinstance(names, list)
            or not names
            or not all(isinstance(x, str) and x in self.columns for x in names)
            or len(set(names)) != len(names)
        ):
            raise ValueError("请选择不重复的有效列")
        idx = [self.columns.index(x) for x in names]
        return Table(names, [[r[i] for i in idx] for r in self.rows], self.scope)

    def describe(self):
        info = []
        for i, name in enumerate(self.columns):
            values = [r[i] for r in self.rows if r[i] not in (None, "")]
            info.append(
                dict(
                    name=name,
                    numeric=bool(values)
                    and all(type(v) in (int, float) for v in values),
                    missing=len(self.rows) - len(values),
                    distinct=len(set(values)),
                    sensitive=bool(
                        re.search(
                            "正文|标题|原文|链接|作者|账号|编号|ID|评论内容|片段|证据",
                            name,
                            re.I,
                        )
                    ),
                )
            )
        return dict(
            columns=info,
            count=len(self.rows),
            scope=self.scope,
            fingerprint=hashlib.sha256(
                json.dumps(
                    [self.columns, self.rows], ensure_ascii=False, allow_nan=False
                ).encode()
            ).hexdigest(),
        )


def clean(v):
    v = scalar(v)
    if v is None or v == "":
        return None
    if type(v) in (float, int) and abs(v) < 1e15 and math.isfinite(v):
        return v
    if type(v) not in (str, int, bool, float):
        raise ValueError("表格仅支持单值单元格")
    s = str(v)
    if len(s) > 32767:
        raise ValueError("单元格超过 Excel 的 32767 字符限制，请先拆分")
    return s


def source(db, req, download):
    key = req["source"]
    if key == "chart":
        data = req["table"]
        cols = data["columns"]
        rows = data["rows"]
        if (
            not isinstance(cols, list)
            or not all(isinstance(c, str) and 0 < len(c.strip()) <= 120 for c in cols)
            or len({c.strip().casefold() for c in cols}) != len(cols)
        ):
            raise ValueError("请检查图表列名是否为空或重复")
        scope = "图页快照"
    else:
        pid = int(req["project"])
        row = db.execute("SELECT name FROM project WHERE id=?", (pid,)).fetchone()
        if not row:
            raise ValueError("请先选择研究项目或图页")
        if key == "snapshots":
            scope = "评论观测 · 一条评论在一个采集时点计一次，不含深页补采"
            cols = [
                "平台",
                "采集月份",
                "情感",
                "点赞数",
                "采集时间",
                "发布时间",
                "评论内容",
                "主帖编号",
                "评论编号",
                "父评论编号",
            ]
            rows = [
                [
                    platform,
                    t[:7],
                    sentiment(score),
                    likes,
                    t,
                    pub,
                    text,
                    root,
                    cid,
                    parent,
                ]
                for platform, t, score, likes, pub, text, root, cid, parent in db.execute(
                    """
            SELECT p.name,m.captured,coalesce(m.verdict,s.sentiment),m.likes,c.published,s.content,i.external_id,c.external_id,c.parent
            FROM pulse_member m JOIN comment c ON c.id=m.comment_id JOIN item i ON i.id=c.item_id
            JOIN platform p ON p.id=i.platform_id JOIN comment_snapshot s ON s.comment_id=c.id AND s.captured=m.captured
            WHERE m.project=? AND coalesce(m.origin,'') NOT LIKE '补采窗口 · %' ORDER BY m.captured,c.id""",
                    (row[0],),
                )
            ]
        elif key in ("posts", "comments"):
            sid = db.execute(
                "SELECT max(id) FROM sample WHERE project_id=?", (pid,)
            ).fetchone()[0]
            if not sid:
                raise ValueError("项目没有导入批次，可切换到评论观测")
            _, latest = research.project_rows(db, sid, download)
            comments = key == "comments"
            scope = (
                "导入评论 · 每个评论编号取最近版本"
                if comments
                else "去重主帖 · 最近版本，含缺日期记录，排除公众号事件锚点"
            )
            cols = [
                "平台",
                "发布月份",
                "情感",
                "互动量",
                "活动",
                "发布时间",
                "标题",
                "正文",
                "账号类型",
                "采集方式",
                "主帖编号",
                "链接",
            ]
            if comments:
                cols += ["评论编号", "父评论编号"]
            rows = []
            for r in latest.values():
                if (
                    (r.get("record_kind") == "评论") != comments
                    or not comments
                    and r["source"] in campaign.OFFICIAL
                ):
                    continue
                t = r.get("pub_time")
                when = campaign.local(t).strftime("%Y-%m") if t else None
                v = r.get("engagement")
                values = [
                    r["source"],
                    when,
                    sentiment(r.get("verdict")),
                    int(v) if v not in (None, "") else None,
                    r.get("campaign"),
                    t,
                    r.get("headline"),
                    r.get("content"),
                    r.get("account_type"),
                    r.get("collection_method"),
                    r.get("root_id") if comments else r["external_id"],
                    r.get("url"),
                ]
                if comments:
                    values.extend([r.get("comment_id"), r.get("parent_id")])
                rows.append(values)
        else:
            raise ValueError("未知来源")
    if not isinstance(rows, list) or not rows:
        raise ValueError("当前来源没有数据，请切换来源")
    if len(cols) > 80 or len(rows) > 50000 or len(cols) * len(rows) > 800000:
        raise ValueError("单次最多 80 列、5 万行和 80 万个单元格，请分批导出")
    if any(not isinstance(r, (tuple, list)) or len(r) != len(cols) for r in rows):
        raise ValueError("明细列数不一致")
    return Table(cols, [[clean(v) for v in r] for r in rows], scope)


def sentiment(v):
    return {"1": "正面", "0": "中性", "-1": "负面", "exclude": "排除"}.get(
        str(v), "待判"
    )


def flat_csv(table):
    out = io.StringIO(newline="")
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    for row in [table.columns, *table.rows]:
        writer.writerow(
            [
                (
                    "'" + v
                    if isinstance(v, str)
                    and re.match(r"^[\s\x00-\x1f\ufeff]*[=+@-]", v)
                    else v
                )
                for v in row
            ]
        )
    return out.getvalue().encode("utf-8-sig")


STATUS = ["未命中", "单一命中", "多重命中", "缺值或类型错误"]
OPS = {
    ">=": lambda a, b: a >= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    "=": lambda a, b: a == b,
    "包含": lambda a, b: b in a,
}


class Audit:
    def __init__(self, table, spec):
        if not isinstance(spec, list) or len(spec) > 8:
            raise ValueError("最多配置八个判断列")
        self.rules = []
        reserved = {x.lower() for x in STATUS}
        for r in spec:
            name = str(r["name"]).strip()
            op = r["op"]
            if (
                r["field"] not in table.columns
                or op not in (*OPS, "为空")
                or not 1 <= len(name) <= 28
                or name.lower() in reserved
            ):
                raise ValueError("规则名需唯一且不能与状态同名，输入列必须已勾选")
            reserved.add(name.lower())
            value = str(r.get("value", "")).strip()
            if op == "为空":
                value = ""
            elif not value or len(value) > 100:
                raise ValueError("请填写规则比较值，最多 100 字符")
            elif op not in ("=", "包含") or (
                op == "="
                and all(
                    row[table.columns.index(r["field"])] is None
                    or type(row[table.columns.index(r["field"])]) in (int, float)
                    for row in table.rows
                )
            ):
                try:
                    value = float(value)
                except ValueError:
                    raise ValueError("数值条件需要数字阈值") from None
                if not math.isfinite(value) or abs(value) >= 1e15:
                    raise ValueError("请核对数值阈值")
            self.rules.append((name, table.columns.index(r["field"]), op, value))
        self.names = [r[0] for r in self.rules]
        self.rows = [self.evaluate(r) for r in table.rows] if self.rules else []

    def evaluate(self, row):
        cells = []
        for name, index, op, value in self.rules:
            x = row[index]
            if op == "为空":
                v = int(x is None)
            elif x is None:
                v = -1
            elif isinstance(value, str):
                v = int(OPS[op](str(x).lower(), value.lower()))
            elif type(x) not in (int, float):
                v = -1
            else:
                v = int(OPS[op](x, value))
            cells.append(v)
        count = cells.count(1)
        errors = cells.count(-1)
        status = STATUS[3 if errors else min(count, 2)]
        result = self.names[cells.index(1)] if status == STATUS[1] else status
        return [*cells, count, errors, status, result]
