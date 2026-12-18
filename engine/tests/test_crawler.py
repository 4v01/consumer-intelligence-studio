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
