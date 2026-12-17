from contextlib import closing
from datetime import datetime, timedelta
import json, sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace
from consumer_intelligence import campaign as c, monitor, feeds


def test_background(tmp_path, monkeypatch):
    folder = tmp_path / "inbox"
    folder.mkdir()
    (folder / "七夕__bad.csv").write_text("a,b\n1,2")
    (folder / "七夕__01.json").write_text(
        '[{"source":"社区","content":"新品","external_id":"1"}]'
    )
    (tmp_path / "sources.json").write_text(
        json.dumps(
            [
                dict(
                    project="七夕",
                    url="https://example.invalid",
                    mapping={
                        "content": "text",
                        "external_id": "key",
                        "source": "platform",
                    },
                )
            ]
        )
    )
    with pytest.raises(ValueError):
        monitor.fetch({"url": "file:///tmp/example"})
    monkeypatch.setattr(
        monitor, "fetch", lambda job: b'[{"text":"hello","key":"2","platform":"news"}]'
    )
    with closing(workspace.open_db(tmp_path)) as db:
        assert monitor.scan(db, tmp_path) == "新增 2 · 重复 0 · 失败 1"
        assert monitor.scan(db, tmp_path) == "新增 0 · 重复 2 · 失败 1"
        assert db.execute("SELECT count(*) FROM sample").fetchone()[0] == 2


def test_forecast_labels(tmp_path, monkeypatch):
    rows = [
        dict(
            source="微信公众号",
            external_id="1",
            content="SOINLOVE",
            pub_time="2025-08-19T17:00Z",
        ),
        dict(
            source="社区",
            external_id="1",
            author_id="a",
            content="SOINLOVE",
            pub_time="2025-08-20",
        ),
        dict(
            source="社区",
            external_id="1",
            comment_id="2",
            content="SOINLOVE",
            pub_time="2025-08-21",
        ),
        dict(source="社区", external_id="2", content="SOINLOVE"),
    ]
    with closing(workspace.open_db(tmp_path)) as db:

        def run(**kw):
            return c.handle(db, dict(sid=sid, **kw), workspace.download)

        sid = feeds.ingest_rows(db, "活动", rows, {k: k for r in rows for k in r})
        now = datetime.now(c.CN)
        spec = dict(
            title="七夕",
            time="2025-08-20T10:00",
            days=2,
            source="公众号",
            brand="soinlove",
            prob=80,
            question="销量过百？",
            deadline=(now + timedelta(days=1)).isoformat(),
        )
        res = run(action="add", **spec)
        assert res["anchors"][0][0].startswith("2025-08-20T01:00")
        assert res["total"] == 2 and res["counts"]["missing"] == 1
        assert res["counts"]["after评论"] == 1
        author = next(r[1] for r in res["queue"] if r[1])
        marked = run(action="label", target="a:" + author, kind="营销", note="同事确认")
        assert marked["timeline"][2] == [0, 1, 1, 0, 0, 0]
        fixed = run(action="label", target="p:社区/1", kind="自然", note="核验")
        assert fixed["timeline"][2][4] == 1
        settle = dict(action="settle", outcome=1, note="测试核验")
        with pytest.raises(ValueError):
            run(**settle)

        class Later(datetime):
            @classmethod
            def now(cls, tz):
                return now + timedelta(days=2)

        monkeypatch.setattr(c, "datetime", Later)
        assert run(**settle)["brier"] == 0.04
        with pytest.raises(ValueError):
            run(**settle)
        with pytest.raises(ValueError):
            run(eid=9999)
        assert run()["brier"] == 0.04


def test_baseline():
    spec = dict(time="2025-08-20", days=2, brand="abc", control="xyz")
    rows = [
        dict(
            id=str(i),
            day=c.local(spec["time"]).date() + timedelta(days=d),
            headline="",
            text="abc" if i % 2 or d == 0 else "xyz",
            content="abc" if i % 2 or d == 0 else "xyz",
            official=False,
            comment=False,
            state="其余",
            score=None,
        )
        for d in [-28, -21, -7, 0, 1]
        for i in range(2)
    ]
    result = c.study(rows, spec)
    assert result["baseline"] == [[0, 3, 2, 2, 1.0, 1.0], [1, 0, 2, 1, None, None]]
    assert result["timeline"][-1][-1] == 1


def test_learning():
    rows = [
        dict(
            id=str(i),
            text=("促销私信下单领红包" if i % 2 else "我戴了半个月有点松") + str(i),
        )
        for i in range(12)
    ]
    labels = {"p:" + str(i): "营销" if i % 2 else "自然" for i in range(10)}
    scores, n = c.learned(rows, labels)
    assert n == 10 and set(scores) == {"10", "11"} and scores["11"] > scores["10"]
    del labels["p:2"]
    assert not c.learned(rows, labels)[0]
