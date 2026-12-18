from contextlib import closing
from pathlib import Path
import sys
from io import BytesIO
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace as home
from consumer_intelligence import intake


@pytest.fixture
def db(tmp_path):
    with closing(home.open_db(tmp_path)) as conn:
        yield conn


def entry(content="设计好看"):
    return dict(
        content=content,
        url="https://www.xiaohongshu.com/explore/" + "a" * 24 + "?other=value",
        pub_time="2025-02-01",
    )


def collect(db, rows):
    return intake.collect(
        db, dict(mode="browser", name="test", keyword="首饰", rows=rows), None
    )


def test_revision(db):
    first = collect(db, [entry(), entry()])
    assert first["duplicates"] == 1 and first["count"] == 1
    assert collect(db, [entry()])["id"] == first["id"]
    assert collect(db, [entry("新文案")])["id"] != first["id"]
    assert intake.stats(db)["platforms"] == [
        dict(name="小红书", items=1, revisions=2, batches=2)
    ]
    assert "?" not in db.execute("select url from observation").fetchone()[0]
    assert home.records(db, first["id"]).content[0] == "设计好看"


def test_bad_cards(db):
    for bad in [
        dict(url="https://www.xiaohongshu.com.invalid/explore/" + "a" * 24),
        dict(pub_time=""),
        dict(content="conflict"),
        dict(pub_time="2099-01-01"),
    ]:
        with pytest.raises(ValueError):
            collect(db, [entry(), {**entry(), **bad}])
    assert intake.stats(db)["log"] == []
    assert home.samples(db) == []


def test_versioned_review(db, tmp_path):
    sid = collect(
        db,
        [
            entry(),
            dict(
                entry("其他品牌"),
                url="https://www.douyin.com/video/1234567890123456789",
            ),
        ],
    )["id"]
    data = home.download(db, sid, "frame", 0)
    req = dict(
        sid=sid,
        run=0,
        row_id=data.row_id[0],
        reviewer="A",
        reason="设计",
        evidence="好看",
        verdict="1",
        version=0,
    )
    v1 = intake.save(db, req, data)
    with pytest.raises(ValueError, match="更新"):
        intake.save(db, req, data)
    with pytest.raises(ValueError, match="未决"):
        home.download(db, sid, "deck", 0, v1)
    v2 = intake.save(
        db,
        dict(
            req,
            row_id=data.row_id[1],
            reason="无关",
            verdict="exclude",
            evidence="",
            version=v1,
        ),
        data,
    )
    snap = home.download(db, sid, "snapshot", 0, v2)
    assert len(snap["posts"]) == 1
    v3 = intake.save(db, dict(req, version=v2, verdict="pending"), data)
    assert home.samples(db)[0]["pending"] == 1
    assert home.download(db, sid, "snapshot", 0, v2) == snap
    assert len(pd.read_csv(BytesIO(home.download(db, sid, "audit", 0, v3)))) == 3
    copy = tmp_path / "backup.db"
    home.wh.backup(db, copy)
    with closing(home.wh.connect(copy)) as other:
        assert intake.stats(other) == intake.stats(db)
        assert home.download(other, sid, "snapshot", 0, v2) == snap


def test_demo_history(db):
    got = intake.collect(db, {"mode": "archive"}, None)
    assert got["count"] == 421
    assert {p["name"]: p["items"] for p in intake.stats(db)["platforms"]} == {
        "抖音": 315,
        "小红书": 106,
    }


def test_history(db):
    path = home.ROOT / "case/source/AC Quiz(1).xlsx"
    if not path.exists():
        pytest.skip("Private workbook not distributed")
    got = intake.collect(db, {"mode": "archive"}, path)
    assert got["count"] == 421
    assert {p["name"]: p["items"] for p in intake.stats(db)["platforms"]} == {
        "抖音": 315,
        "小红书": 106,
    }


def test_cover_note_provenance(db):
    card = dict(
        entry(),
        headline="",
        body="蹲活动 #黄金",
        cover_text="求品牌折扣",
        cover_method="ocr_confirmed",
        tags=["#黄金"],
        date_raw="10-20",
        date_kind="partial",
        pub_time="",
        content="蹲活动 #黄金\n求品牌折扣",
    )
    req = dict(mode="browser", name="空标题", rows=[card], allow_undated=True)
    first = intake.collect(db, req, None)["id"]
    row = home.records(db, first).iloc[0]
    assert not row.pub_time and not row.headline and row.date_raw == "10-20"
    assert row.tags == "#黄金" and row.cover_text == "求品牌折扣"
    assert row.content == card["content"]
    assert intake.collect(db, req, None)["id"] == first
    card.update(tags=["#新品"])
    second = intake.collect(db, req, None)["id"]
    assert second != first and home.records(db, first).iloc[0].tags == "#黄金"
    assert home.records(db, second).iloc[0].tags == "#新品"
