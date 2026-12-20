import csv
import io
import zipfile
import pytest
from openpyxl import load_workbook
from consumer_intelligence.workbook import render, workbook
from consumer_intelligence.report_data import Table, Audit, STATUS, source


def run(**opts):
    return render(None, opts, None)


def test_isolated_projection():
    req = dict(
        source="chart",
        table=dict(
            columns=["原文", "数量", "账号"],
            rows=[
                ["=1+1", 0, "Private123"],
                ["https://example.org", None, "Private123"],
            ],
        ),
    )
    meta = run(mode="schema", **req)
    assert meta["columns"][1]["missing"] == 1
    req.update(fingerprint=meta["fingerprint"], columns=["数量", "原文"])
    flat = io.BytesIO(run(mode="flat", **req)[0])
    with zipfile.ZipFile(flat) as z:
        assert not any(b"Private123" in z.read(n) for n in z.namelist())
    b = load_workbook(flat)
    assert b.sheetnames == ["Data"]
    assert list(b.active.values) == [
        ("数量", "原文"),
        (0, "=1+1"),
        (None, "https://example.org"),
    ]
    assert b.active["B2"].data_type == "s" and not b.active["B3"].hyperlink
    assert list(csv.reader(io.StringIO(run(mode="csv", **req)[0].decode("utf-8-sig"))))[
        1
    ] == ["0", "'=1+1"]
    req["table"]["rows"][0][1] = 5
    with pytest.raises(ValueError, match="刷新"):
        run(mode="flat", **req)


def test_classification():
    t = Table(
        ["互动", "平台"],
        [[0, "甲"], [10, "乙"], [11, "乙"], [None, "甲"], ["缺少", "丙"]],
        "",
    )
    rules = [
        dict(field="互动", op=op, value=10, name=name)
        for op, name in [(">=", "高"), ("<=", "低")]
    ]
    a = Audit(t, rules)
    assert [r[-1] for r in a.rows] == ["低", STATUS[2], "高", STATUS[3], STATUS[3]]
    assert a.rows[-1][:4] == [-1, -1, 0, 2]
    assert Audit(t, rules[:1]).rows[0][-1] == STATUS[0]
    for bad in [
        rules * 2,
        [dict(rules[0], field="不存在")],
        [dict(rules[0], value="nan")],
    ]:
        with pytest.raises(ValueError):
            Audit(t, bad)
    for names in [[], ["平台", "平台"], ["无"]]:
        with pytest.raises(ValueError):
            t.project(names)
    req = dict(
        source="chart",
        table=dict(columns=t.columns, rows=t.rows),
        columns=t.columns,
        fingerprint=t.describe()["fingerprint"],
        rules=rules,
        issues=True,
        layout="report",
    )
    p = run(mode="preview", **req)
    assert [r[0] for r in p["rows"]] == [6, 8, 9]
    assert p["counts"][STATUS[1]] == 2


def test_linked_formulas():
    t = Table(["类别", "金额"], [["a", 0], ["a", 10], [None, None]], "测试")
    rule = dict(field="金额", op="=", name="零值", value="0.0")
    blob = workbook(t, dict(metric="金额", split="类别", target=0, rules=[rule]))
    b = load_workbook(io.BytesIO(blob))
    assert len(b.sheetnames) == 7 and len(b["总览"]._charts) == 1
    assert "'规则'!$D$5" in b["逐行复核"]["B5"].value
    assert "'逐行复核'" in b["交叉分析"]["B5"].value
    assert "'交叉分析'" in b["分类汇总"]["B5"].value
    b = load_workbook(io.BytesIO(blob), data_only=True)
    assert b["总览"]["C5"].value == 10 and b["总览"]["G8"].value is None
    assert b["逐行复核"]["B5"].value == 1 and b["逐行复核"]["B7"].value == -1
    assert b["核对"]["B10"].value == 2
    assert b["分类汇总"]["E8"].value is None
    assert len(load_workbook(io.BytesIO(workbook(t, dict(by="类别")))).sheetnames) == 5


def test_snapshot_scope():
    import sqlite3
    from consumer_intelligence import fieldwork, warehouse

    db = sqlite3.connect(":memory:")
    db.executescript(warehouse.SCHEMA)
    fieldwork.schema(db)
    db.executescript("""
    INSERT INTO platform VALUES(1,'小红书');
    INSERT INTO project VALUES(1,'项目');
    INSERT INTO item VALUES(1,1,'x');
    INSERT INTO comment VALUES(1,1,'r',null,'');
    INSERT INTO comment_snapshot VALUES(1,'2025-03-02','更新',1);
    INSERT INTO pulse_member(project,comment_id,captured,likes) VALUES('项目',1,'2025-03-02',0),('其他',1,'2025-03-02',20);
    """)
    assert source(db, dict(source="snapshots", project=1), None).rows == [
        ["小红书", "2025-03", "正面", 0, "2025-03-02", None, "更新", "x", "r", None]
    ]
    db.close()


def test_local_rules_and_review_history(tmp_path):
    from consumer_intelligence import excel_review
    import sqlite3

    db = sqlite3.connect(tmp_path / "local.db")
    excel_review.schema(db)
    req = dict(
        source="chart",
        project=3,
        table=dict(columns=["组", "互动"], rows=[["甲", 10], ["乙", 20]]),
        columns=["组", "互动"],
        metric="互动",
        split="组",
        layout="report",
        rules=[
            dict(field="互动", op=op, value="10", name=n)
            for op, n in [(">=", "高"), ("<=", "低")]
        ],
    )

    def do(mode, **kwargs):
        return render(db, {**req, **kwargs, "mode": mode}, None)

    req["fingerprint"] = do("schema")["fingerprint"]
    template = do("store", name="阈值")[0]
    assert set(template) == {"id", "name", "rules"}
    with pytest.raises(ValueError):
        do("store", name="阈值")
    before = do("preview")
    assert before["pending"] == 1
    edit = dict(line=5, scope=before["scope"], revision=0, choice="低", reason="=1+2")
    for bad in [dict(reason=" "), dict(choice="新"), dict(project=2), dict(line=7)]:
        with pytest.raises(ValueError):
            do("edit", **{**edit, **bad})
    do("edit", **edit)
    with pytest.raises(ValueError):
        do("edit", **edit)
    db.close()
    db = sqlite3.connect(tmp_path / "local.db")
    assert do("templates") == [template]
    assert do("preview", project=2)["pending"] == 1
    assert do("preview", rules=req["rules"][::-1])["corrected"] == 0
    assert do("preview", issues=True)["total"] == 0
    after = do("preview", branch="低")
    assert after["total"] == 1 and after["rows"][0][-2:] == ["多重命中", "低"]
    blob = do("report")[0]
    formulas = load_workbook(io.BytesIO(blob))
    cache = load_workbook(io.BytesIO(blob), data_only=True)
    assert cache["逐行复核"]["I5"].value == "=1+2"
    assert cache["核对"]["B10"].value == 0
    assert cache["分类汇总"]["E6"].value == 10
    for _, loc, value, f in do("trace", line=5)["steps"]:
        sheet, addr = loc.split("!")
        assert formulas[sheet][addr].value == f
        assert cache[sheet][addr].value == value
    assert b"=1+2" not in do("csv")[0]
    do(
        "edit",
        **{
            **edit,
            "choice": "",
            "revision": after["edits"][0]["revision"],
            "reason": "恢复",
        }
    )
    assert do("preview")["pending"] == 1
    assert len(do("trace", line=5)["history"]) == 2
    assert db.execute("SELECT count(*) FROM excel_decision").fetchone()[0] == 2
    assert do("remove", id=template["id"]) == []
    db.close()


def test_detail_mapping_and_metric_types():
    from consumer_intelligence.excel_review import detail_index, FIRST_DETAIL
    from consumer_intelligence.workbook import Report
    import numpy as np

    assert detail_index(str(FIRST_DETAIL), 1) == 0
    for line in (True, FIRST_DETAIL - 1, FIRST_DETAIL + 1):
        with pytest.raises(ValueError):
            detail_index(line, 1)

    def total(*values):
        table = Table(["量"], [[x] for x in values], "demo")
        return Report(None, table, dict(metric="量"), Audit(table, [])).total

    assert total(np.int64(2), np.float64(1.5), None) == 3.5
    for invalid in (True, np.bool_(False), None, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            total(invalid)
