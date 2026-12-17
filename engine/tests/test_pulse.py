import sys, json
from pathlib import Path
from contextlib import closing
from consumer_intelligence import pulse, monitor, feeds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace

url = "https://www.xiaohongshu.com/explore/" + "a" * 24


def snapshot(day, rows):
    return dict(
        schema="studio.comments.1",
        url=url,
        captured_at=f"2025-05-{day}T12:00:00+08:00",
        rows=[
            dict(
                comment_id=key,
                content="评论" + key,
                likes=likes,
                sentiment=label,
                published="",
            )
            for key, likes, label in rows
        ],
    )


def test_series(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    path = inbox / "研究__01.json"
    first = snapshot(11, [("a", 0, -1), ("b", 10, ""), ("d", None, 0)])
    second = snapshot(12, [("a", 20, -1), ("b", 10, 1), ("c", 10, 1)])
    req = dict(url=url, project="研究")
    with closing(workspace.open_db(tmp_path)) as db:
        for x in (second, first):
            path.write_text(json.dumps(x))
            assert "新增 1" in monitor.scan(db, tmp_path)
            assert "重复 1" in monitor.scan(db, tmp_path)
        d = pulse.compare(db, req)
        assert d["paired"] == [[1, -100], [1, -100]]
        assert d["history"][1][2:8] == [2, 3, 3, 2, 1, 33.3]
        assert d["changes"][0][2:7] == [2, 1, 0, 20, 20]
        assert d["changes"][2][3] == 2
        assert d["changes"][3][1] == "本次未见"
        assert not pulse.compare(db, dict(req, project="其他"))["history"]
        reviewed = pulse.compare(
            db, dict(req, b=d["b"], time=d["b"], cid="a", label="1")
        )
        assert reviewed["paired"] == [[1, -100], [1, 100]]
        path.write_text(json.dumps(snapshot(12, [("c", 9, 1)])))
        assert "失败 1" in monitor.scan(db, tmp_path)
        assert pulse.compare(db, req) == reviewed


def test_authorized(tmp_path, monkeypatch):
    job = dict(
        url="https://example.invalid/feed",
        project="示例",
        adapter="xhs-comments",
        post_url=url,
    )
    (tmp_path / "sources.json").write_text(json.dumps([job]))
    item = dict(id="abc", content="示例", note_id="a" * 24, like_count="17")
    payload = dict(code=0, data=dict(comments=[item]))
    monkeypatch.setattr(monitor, "fetch", lambda _: json.dumps(payload).encode())
    with closing(workspace.open_db(tmp_path)) as db:
        assert "新增 1" in monitor.scan(db, tmp_path)
        assert pulse.compare(db, dict(project="示例", url=url))["changes"][0][5] == 17
        item["note_id"] = "other"
        assert "失败 1" in monitor.scan(db, tmp_path)


def test_clean(tmp_path):
    with closing(workspace.open_db(tmp_path)) as db:
        rows = [
            dict(
                source=s, external_id="1", content="七夕送礼选择小巧的黄金吊坠怎么样！"
            )
            for s in ("快手", "抖音")
        ]
        feeds.ingest_rows(db, "甲", rows, {k: k for k in rows[0]})
        assert pulse.audit(db, "甲")["duplicates"] == 1
        assert not pulse.audit(db, "乙")["duplicates"]
