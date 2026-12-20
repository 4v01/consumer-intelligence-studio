"""Local rule library and append-only decisions scoped to an exact snapshot."""

import hashlib
import json
from collections import Counter

from .report_data import Audit, STATUS

# Public row addresses are one-based Excel lines. Persist only zero-based data offsets.
FIRST_DETAIL = 5


def detail_index(line, count):
    if isinstance(line, str) and line.isascii() and line.isdecimal():
        line = int(line)
    if type(line) is not int or not FIRST_DETAIL <= line < FIRST_DETAIL + count:
        raise ValueError("无效明细行")
    return line - FIRST_DETAIL


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS excel_template(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, rules TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS excel_decision(
        id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL, line INTEGER NOT NULL,
        original TEXT NOT NULL, choice TEXT NOT NULL, reason TEXT NOT NULL,
        created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE INDEX IF NOT EXISTS excel_lookup ON excel_decision(scope,line,id);
    """)


def templates(db, req, data=None):
    if req["mode"] == "store":
        name = str(req.get("name", "")).strip()
        audit = Audit(data, req["rules"])
        if not audit.rules or not 1 <= len(name) <= 48:
            raise ValueError("请填写模板名并设置判断列")
        # Never serialize the request, chart, or row-level corrections into templates.
        rules = [
            dict(name=n, field=data.columns[i], op=o, value=str(v))
            for n, i, o, v in audit.rules
        ]
        with db:
            if not db.execute(
                "INSERT OR IGNORE INTO excel_template(name,rules) VALUES(?,?)",
                (name, json.dumps(rules)),
            ).rowcount:
                raise ValueError("模板名已存在，请换一个名称")
    elif req["mode"] == "remove":
        with db:
            db.execute("DELETE FROM excel_template WHERE id=?", (int(req["id"]),))
    return [
        dict(id=i, name=name, rules=json.loads(rules))
        for i, name, rules in db.execute(
            "SELECT id,name,rules FROM excel_template ORDER BY id DESC"
        )
    ]


class Review:
    def __init__(self, db, req, data, audit):
        self.audit = audit
        self.edits = {}
        self.scope = hashlib.sha256(
            json.dumps(
                [
                    req.get("project"),
                    req.get("source"),
                    req.get("fingerprint"),
                    [(n, data.columns[i], o, v) for n, i, o, v in audit.rules],
                ]
            ).encode()
        ).hexdigest()
        if db is not None and audit.rules:
            for line, revision, choice, reason in db.execute(
                "SELECT line,id,choice,reason FROM excel_decision WHERE scope=? ORDER BY id",
                (self.scope,),
            ):
                self.edits[line] = dict(revision=revision, choice=choice, reason=reason)
        self.final = [
            self.edits.get(i, {}).get("choice") or row[-1]
            for i, row in enumerate(audit.rows)
        ]
        self.pending = [
            i for i, value in enumerate(self.final) if value not in audit.names
        ]

    def edit(self, db, req):
        i = detail_index(req["line"], len(self.final))
        choice = req["choice"]
        reason = str(req["reason"]).strip()
        if choice not in [*self.audit.names, ""] or not 1 <= len(reason) <= 240:
            raise ValueError("请选择已有类别并填写理由（最多 240 字）")
        if req["scope"] != self.scope:
            raise ValueError("规则或样本已变化，请重新打开复核")
        with db:
            db.execute("BEGIN IMMEDIATE")
            rev = db.execute(
                "SELECT coalesce(max(id),0) FROM excel_decision WHERE scope=? AND line=?",
                (self.scope, i),
            ).fetchone()[0]
            if rev != req["revision"]:
                raise ValueError("该行已被修改，请重新预览")
            db.execute(
                "INSERT INTO excel_decision(scope,line,original,choice,reason) VALUES(?,?,?,?,?)",
                (self.scope, i, self.audit.rows[i][-1], choice, reason),
            )
        return {"ok": True}

    def preview(self, req, data):
        a = self.audit
        ids = self.pending if req.get("issues") and a.rows else range(len(data.rows))
        branch = req.get("branch")
        if branch and a.rules:
            ids = [i for i in ids if self.final[i] == branch]
        start = max(0, int(req.get("offset", 0)))
        if start >= len(ids):
            start = max(0, (len(ids) - 1) // 12 * 12)
        page = ids[start : start + 12]
        linked = req.get("layout") == "report"
        totals = Counter(self.final)
        return dict(
            scope=self.scope,
            offset=start,
            total=len(ids),
            pending=len(self.pending),
            counts=Counter(r[-2] for r in a.rows),
            branches=(
                [
                    dict(name=n, count=totals[n])
                    for n in [*a.names, STATUS[0], STATUS[2], STATUS[3]]
                ]
                if a.rules
                else []
            ),
            edits=[self.edits.get(i, {}) for i in page],
            corrected=sum(bool(e["choice"]) for e in self.edits.values()),
            rows=[
                [
                    i + (FIRST_DETAIL if linked else 1),
                    *data.rows[i],
                    *([*a.rows[i], self.final[i]] if a.rules else []),
                ]
                for i in page
            ],
            columns=[
                "明细行" if linked else "序号",
                *data.columns,
                *(
                    [*a.names, "命中数", "异常数", "原判状态", "原判", "最终归类"]
                    if a.rules
                    else []
                ),
            ],
        )
