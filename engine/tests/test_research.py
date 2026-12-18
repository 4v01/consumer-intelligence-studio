from contextlib import closing
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace as home
from consumer_intelligence import research, fieldwork


def test_marketing():
    rows = []
    for i, (author, label) in enumerate(zip("aabc", ["1", "1", "-1", "0"])):
        rows.append(
            dict(
                id=str(i),
                author_key=author,
                asset_key="same",
                headline="SOINLOVE",
                content="星光项链今天全新上市欢迎各位朋友到店咨询试戴",
                pub_time="2025-01-01" if i != 3 else "",
                sentiment_c=label,
                verdict=label,
                auto_isolate=i == 0,
                source_hold=i < 2,
            )
        )
    data = research.analyze(rows, [], ["soinlove"])
    assert data["scenarios"] == [[4, 2, 1, 1], [3, 1, 1, 1], [2, 0, 1, 1], [4, 2, 1, 1]]
    assert data["accounts"][0][5] == 2
    assert data["pair_count"] == 5 and data["bursts"] == [["2025-01-01", 2, 3, 2]]
    assert data["pairs"][0][2:] == [100, True, 0]
    assert data["pairs"][-1][-1] is None


def test_project_search(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        url = "https://www.xiaohongshu.com/explore/" + "a" * 24
        row = dict(
            url=url,
            headline="节日送礼",
            content="节日送礼",
            date_raw="11-12",
            pub_time="",
            search_seed="七夕",
            author_key="e" * 32,
            asset_key="a" * 32,
        )
        comment = dict(
            comment_id="one", content="ＳＯＩＮ love 呢？", published="", parent=""
        )
        thread = dict(
            schema="studio.comments.1",
            url=url,
            rows=[comment],
            captured_at="2025-05-01T12:00",
        )
        job = dict(
            schema="studio.capture.2",
            rows=[row],
            threads=[thread],
            captured_at=thread["captured_at"],
        )
        req = dict(name="礼物", file=job)
        sid = fieldwork.history(db, req)["sample"]

        def run(q="SOINLOVE"):
            return research.report(db, dict(sid=sid, terms=[q]), home.download)

        assert run()["extra"] == 1
        assert run()["linked"] == 1
        assert run()["comments"] == 1
        assert run()["examples"][0][1] == "七夕"
        newer = dict(
            thread,
            captured_at="2025-05-04T12:00",
            rows=[dict(comment, content="求折扣")],
        )
        fieldwork.history(db, dict(req, file=newer))
        fieldwork.history(
            db, dict(req, file=dict(thread, captured_at="2025-05-02T12:00"))
        )
        assert run()["hits"] == 0 and run("折扣")["hits"] == 1
        assert run("求折扣")["hits"] == 1
        assert run()["dated"] == 0
        fieldwork.history(db, req)
        assert run()["works"] == 1
        with pytest.raises(ValueError):
            run("！")


def test_backfill_preserves_latest_capture(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        def add(text, captured):
            row = dict(source="微博", external_id="001", content=text, captured_at=captured)
            return home.feeds.ingest_rows(db, "跨时区", [row], {k: k for k in row})

        sid = add("新", "2025-05-01T06:00:00Z")
        add("旧", "2025-05-01T13:00:00+08:00")
        add("无采集时间", "")
        with pytest.raises(ValueError, match="采集时间"):
            add("日期错误", "NaT")
        _, rows = research.project_rows(db, sid, home.download)
        assert rows["微博/001"]["content"] == "新"
        add("同一时刻修订", "2025-05-01 14:00:00")
        _, rows = research.project_rows(db, sid, home.download)
        assert rows["微博/001"]["content"] == "同一时刻修订"
