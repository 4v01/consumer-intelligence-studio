from io import BytesIO
from openpyxl import load_workbook
import pytest
from consumer_intelligence.workbook import render
from consumer_intelligence.marketing import sizing


def model():
    return dict(
        title="模拟",
        scope="分群",
        benchmark="参考",
        base=1000,
        rows=[
            ["甲", 20, 10, 2, 100, 50, 0, 1, 100],
            ["乙", 80, 20, 1, 100, 50, 0, 1, 100],
        ],
    )


def test_sizing():
    blob, mime, name = sizing(model())
    assert name.endswith(".xlsx")
    b = load_workbook(BytesIO(blob), data_only=True)
    assert b["总览"]["B6"].value == 20000
    assert b["总览"]["C6"].value == 0 and b["总览"]["E6"].value is None
    assert b["细分测算"]["B5"].value == 200
    assert b["细分测算"]["C5"].value == 20
    assert b["细分测算"]["D5"].value == 40
    assert b["细分测算"]["E5"].value == 4000
    f = load_workbook(BytesIO(blob))
    assert f["细分测算"]["E5"].value == "=D5*'假设'!E5"
    assert f["总览"]["B6"].value == "=SUM('细分测算'!E5:E6)"
    for j, x in [
        (0, "乙"),
        (1, 19),
        (2, 101),
        (3, -1),
        (4, None),
        (5, 49),
        (6, float("nan")),
    ]:
        m = model()
        m["rows"][0][j] = x
        with pytest.raises(ValueError):
            sizing(m)


def test_source_projection():
    req = dict(
        source="chart",
        table=dict(columns=["类别", "互动"], rows=[["甲", 3], ["乙", 2], ["甲", 4]]),
        columns=["类别", "互动"],
        metric="互动",
        by="类别",
    )

    def run(mode, **kw):
        return render(None, dict(req, mode=mode, **kw), None)

    req["fingerprint"] = run("schema")["fingerprint"]
    assert run("segments")["rows"] == [("甲", 7), ("乙", 2)]
    with pytest.raises(ValueError, match="待复核"):
        run("segments", rules=[dict(field="互动", op=">", name="大", value=3)])


def test_words():
    data = render(
        None,
        dict(
            mode="terms",
            source="paste",
            text="送礼 送礼 项链 项链 Gold gold",
            stop="项链",
        ),
        None,
    )
    assert dict(data["words"]) == {"送礼": 2, "gold": 2}


def test_plan():
    plan = dict(
        cases=[[20, 5], [50, 10], [100, 20]],
        channel=[2, 300, 0.5, 4],
        step=10,
        basis="模拟",
    )
    m = dict(model(), plan=plan)
    data = sizing(m)[0]
    b = load_workbook(BytesIO(data), data_only=True)
    assert len(b.sheetnames) == 7
    assert b["情景预测"]["D6"].value == 10000
    assert b["情景预测"]["F6"].value == b["敏感性"]["D7"].value == 1000
    assert b["双向核对"]["F5"].value == 1200
    assert b["双向核对"]["C8"].value == 200
    assert b["总览"]["D13"].value == "通过"
    form = load_workbook(BytesIO(data))
    assert form["情景预测"]["B6"].value == "='总览'!$B$6"
    assert "'总览'!$B$6" in form["敏感性"]["D7"].value
    for bad in [
        dict(cases=[[101, 0]] * 3),
        dict(channel=[1, 367, 1, 1]),
        dict(channel=[1.5, 1, 1, 1]),
        dict(step=0),
        dict(basis=""),
    ]:
        with pytest.raises(ValueError):
            sizing(dict(m, plan=dict(plan, **bad)))
    b = load_workbook(
        BytesIO(
            sizing(dict(m, plan=dict(plan, cases=[[0, 0], [100, 0], [100, 1]])))[0]
        ),
        data_only=True,
    )
    assert b["双向核对"]["D8"].value is None
    assert b["敏感性"]["D9"].value is None


def test_benchmarks(tmp_path):
    import sqlite3

    db = sqlite3.connect(tmp_path / "demo.db")
    data = dict(
        mode="benchmark.save",
        name="基准",
        source="样本",
        scope="测试",
        period="2026",
        segments=[["a", 100, 25, 1, 1000]],
    )
    first = render(db, data, None)
    assert first[0]["segments"] == data["segments"]
    with pytest.raises(ValueError):
        render(db, data, None)
    with pytest.raises(ValueError):
        render(db, dict(data, name="bad", segments=[["a", 30, 10, 1, 2]]), None)
    db.close()
    db = sqlite3.connect(tmp_path / "demo.db")
    assert render(db, dict(mode="benchmark.list"), None) == first
    assert render(db, dict(mode="benchmark.delete", id=first[0]["id"]), None) == []
    db.close()
