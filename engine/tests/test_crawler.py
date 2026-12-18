from contextlib import closing
from pathlib import Path
import sys, json
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace
from consumer_intelligence import monitor, pulse

fixtures = [
    (
        "https://www.xiaohongshu.com/explore/" + "a" * 24,
        dict(note=dict(noteId="a" * 24, desc="珠宝")),
        dict(id="x", content="不错", note_id="a" * 24, like_count="11"),
    ),
    (
        "https://www.douyin.com/video/1234567890123456789",
        dict(aweme_id="1234567890123456789", desc="珠宝"),
        dict(cid=11, text="不错", digg_count=11),
    ),
    (
        "https://weibo.com/detail/123456789",
        dict(id=123456789, text="珠宝"),
        dict(
            id=12,
            text="<b>不错</b>",
            like_counts=11,
            created_at="Mon Mar 04 11:00:00 +0800 2024",
        ),
    ),
    (
        "https://www.bilibili.com/video/BV1234567890",
        dict(bvid="BV1234567890", title="珠宝", pubdate=1711111111),
        dict(rpid=12, content=dict(message="不错"), like=11),
    ),
    (
        "https://www.kuaishou.com/short-video/3abc123xyz",
        dict(visionVideoDetail=dict(photo=dict(id="3abc123xyz", caption="珠宝"))),
        dict(commentId="b", content="不错", likedCount=11),
    ),
]


@pytest.mark.parametrize("url,post,comment", fixtures)
def test_panel(tmp_path, monkeypatch, url, post, comment):
    with closing(workspace.open_db(tmp_path)) as db:
        req = dict(
            project="项链",
            action="register",
            post=url + "?tracking=secret",
            kind="both",
        )
        for i in range(2):
            assert len(monitor.dashboard(db, req)["tasks"]) == 2

        def get(job):
            assert "secret" not in job["url"]
            return json.dumps(
                dict(
                    code=0,
                    data=post if "/detail?" in job["url"] else dict(comments=[comment]),
                )
            ).encode()

        monkeypatch.setattr(monitor, "fetch", get)
        assert "新增 2" in monitor.scan(db, tmp_path)
        assert "新增 1" in monitor.scan(db, tmp_path)
        report = pulse.compare(db, dict(project="项链", url=url))
        assert len(report["history"]) == 2
        assert report["changes"][0][5:7] == [11, 0]
        assert report["changes"][0][-1] == "不错"
        assert db.execute("select count(*) from item").fetchone()[0] == 1


def test_backfill(tmp_path, monkeypatch):
    from urllib.parse import urlsplit, parse_qs

    url, _, item = fixtures[0]
    calls = []

    def fetch(job):
        q = parse_qs(urlsplit(job["url"]).query)
        calls.append(q)
        start = int(q["offset"][0])
        if "comment_id" in q:
            rows = [
                dict(item, id="sub" + str(i)) for i in range(start, min(start + 10, 12))
            ]
        else:
            rows = [
                dict(item, id="r" + str(i)) for i in range(start, min(start + 20, 42))
            ]
            rows[0]["sub_comments"] = [dict(item, id="sub0")] if start == 20 else []
        return json.dumps(dict(code=0, data=dict(comments=rows))).encode()

    monkeypatch.setattr(monitor, "fetch", fetch)
    with closing(workspace.open_db(tmp_path)) as db:
        monitor.dashboard(
            db,
            dict(
                project="试验",
                post=url,
                kind="comments",
                action="register",
                pages=3,
                start=1,
                threads=1,
                reply_pages=2,
            ),
        )
        assert "新增 1" in monitor.scan(db, tmp_path)
        assert len(calls) == 4 and calls[2]["comment_id"] == ["r20"]
        assert (
            db.execute("select count(*) from comment where parent='r20'").fetchone()[0]
            == 12
        )
        req = dict(project="试验", url=url)
        assert not pulse.compare(db, req)["history"]
        assert (
            pulse.compare(db, dict(req, include_backfill=True))["history"][0][1] == 34
        )
        monitor.scan(db, tmp_path)
        assert len(calls) == 4


def test_atomic_history(tmp_path):
    url = fixtures[1][0]
    history = dict(
        schema="studio.history.1",
        url=url,
        snapshots=[
            dict(
                captured_at=f"2025-02-0{i}T12:00:00+08:00",
                rows=[dict(comment_id="a", content="示例", published="", likes=i)],
            )
            for i in (2, 1)
        ],
    )
    with closing(workspace.open_db(tmp_path)) as db:
        folder = tmp_path / "inbox"
        folder.mkdir(exist_ok=True)
        path = folder / "历史__01.json"
        history["snapshots"][0]["rows"][0]["likes"] = -1
        path.write_text(json.dumps(history))
        assert "失败 1" in monitor.scan(db, tmp_path)
        assert not db.execute("select count(*) from comment_snapshot").fetchone()[0]
        history["snapshots"][0]["rows"][0]["likes"] = 2
        path.write_text(json.dumps(history))
        assert "新增 2" in monitor.scan(db, tmp_path)
        assert "重复 2" in monitor.scan(db, tmp_path)
        d = pulse.compare(db, dict(project="历史", url=url))
        assert d["changes"][0][5:7] == [2, 1]


def test_repeated_page_and_failure(tmp_path, monkeypatch):
    url, _, item = fixtures[0]
    calls = []

    def fetch(job):
        calls.append(job["url"])
        if len(calls) == 2:
            return b'{"code":3}'
        return json.dumps(
            dict(
                code=0,
                data=dict(comments=[dict(item, id=str(i + 1)) for i in range(20)]),
            )
        ).encode()

    monkeypatch.setattr(monitor, "fetch", fetch)
    with closing(workspace.open_db(tmp_path)) as db:
        monitor.dashboard(
            db,
            dict(project="试验", post=url, kind="comments", action="register", pages=5),
        )
        assert "失败 1" in monitor.scan(db, tmp_path)
        assert not db.execute("select count(*) from comment_snapshot").fetchone()[0]
        assert "新增 1" in monitor.scan(db, tmp_path)
        assert len(calls) == 4
        assert "重复页" in monitor.dashboard(db, {})["history"][0][2]
        assert db.execute("select count(*) from comment_snapshot").fetchone()[0] == 20
