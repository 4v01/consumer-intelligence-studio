from datetime import date
from pathlib import Path
import pytest
from consumer_intelligence import brand, campaign


def test_survey():
    data = brand.read(
        (Path(__file__).parents[2] / "samples" / "brand-demo.csv").read_bytes(), "csv"
    )
    assert len(data) == 440
    assert data[0][2:5] == ["总体", "第一提及", 1000]


@pytest.mark.parametrize(
    "tail", ["0,20", "10,101", "10,nan", "10,35\n2025,A,总体,考虑,10,35"]
)
def test_bad_survey(tail):
    with pytest.raises(ValueError):
        brand.read(
            ("波次,品牌,人群,指标,基数,百分比\n2025,A,总体,考虑," + tail).encode(),
            "csv",
        )


def test_daily_filters():
    rows = [
        dict(
            id=str(i),
            text="X",
            content="X",
            day=date(2025, 1, 1),
            official=False,
            comment=i == 1,
            source="示例",
            score=None,
            state=state,
            verdict=v,
            collection_method="指定页面",
            account_type="行业媒体",
            ocr_type="视频画面",
        )
        for i, (state, v) in enumerate(
            [("其余", "-1"), ("自然", "1"), ("疑似", "-1"), ("其余", "pending")]
        )
    ]
    r = campaign.study(rows, dict(time="2025-01-01", days=1, brand="x", control=""))
    assert r["daily"] == [[-1, 0, 0, 0, 0], [0, 1, 0, 1, 1]]
    assert r["sources"] == [["指定页面", "行业媒体", "视频画面", 4]]
    assert r["channels"] == [["示例", 0, 4, 0, 3, 1, 1]]
    assert sum(x[2] for x in r["flows"]) == 4
