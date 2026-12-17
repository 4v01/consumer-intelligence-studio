from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sys

import pytest

from consumer_intelligence import drafts, monitor, tracker

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace


def test_incremental(tmp_path):
    folder = tmp_path / "inbox"
    folder.mkdir()
    path = folder / "样本__01.json"
    post = dict(
        source="微博",
        external_id="p",
        content="帖子",
        captured_at="2024-01-01",
        engagement=2,
    )
    comment = dict(source="微博", external_id="p", comment_id="c", content="评论")
    path.write_text(json.dumps([post]))
    with closing(workspace.open_db(tmp_path)) as db:
        monitor.scan(db, tmp_path)
        tid = monitor.dashboard(db, {})["tasks"][0][0]
        monitor.dashboard(db, dict(action="pause", task=tid))
    with closing(workspace.open_db(tmp_path)) as db:
        path.write_text(json.dumps([dict(post, captured_at="2024-02-01"), comment]))
        assert "新增 0" in monitor.scan(db, tmp_path)
        monitor.dashboard(db, dict(action="resume", task=tid))
        assert "新增 1" in monitor.scan(db, tmp_path)
        assert monitor.dashboard(db, {})["history"][0][3:] == (2, 0, 1, 0, 1, 2)
        path.write_text(json.dumps([dict(post, engagement=-1), comment]))
        assert "失败 1" in monitor.scan(db, tmp_path)
        path.write_text(json.dumps([dict(post, engagement=3), comment]))
        assert "新增 1" in monitor.scan(db, tmp_path)
        assert monitor.dashboard(db, {})["history"][0][3:] == (2, 0, 0, 1, 1, 2)
        assert db.execute("SELECT count(*) FROM observation").fetchone()[0] == 3
        result = workspace.campaign.handle(db, dict(sid=1), workspace.download)
        assert result["tracker"]["missing"] == 1


def test_calendar():
    row = dict(comment=False, official=False, text="#工费 #工费", source="社区")
    rows = [dict(row, day=date(y, m, 1)) for y in (2022, 2023) for m in (1, 2, 3)]
    rows.extend(
        [
            dict(rows[3], engagement=0),
            dict(rows[3], engagement=4),
            dict(rows[3], official=True),
            dict(rows[3], comment=True),
            dict(row, day=None),
        ]
    )
    r = tracker.report(rows)
    assert r["summary"] == dict(
        quarter="2023 Q1", months=3, total=5, measured=2, yoy=66.7
    )
    assert r["months"][-3] == ["2023-01", 3, 4, 2, 2]
    assert r["topics"][-1][2:] == [5, 1, None, 66.7, 3]
    assert r["missing"] == 1
    rows[0]["source"] = "其他"
    assert tracker.report(rows)["platforms"][-1][4] is None
    assert tracker.report(rows[1:])["summary"]["yoy"] is None


def test_save_conflicts(tmp_path):
    body = dict(pages=[], inputs=[1] * 7)
    req = dict(project=0, body=body, version=0)
    with closing(workspace.open_db(tmp_path)) as db:
        assert drafts.handle(db, req)["version"] == 1
        with pytest.raises(ValueError, match="其他窗口"):
            drafts.handle(db, req)
    with closing(workspace.open_db(tmp_path)) as db:
        assert drafts.handle(db, dict(project=0)) == dict(version=1, body=body)
        assert drafts.handle(db, dict(req, version=1))["version"] == 2
        with pytest.raises(ValueError, match="其他窗口"):
            drafts.handle(db, dict(req, version=1))
