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
