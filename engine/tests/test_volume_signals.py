from contextlib import closing
import json
import pytest
import xlsxwriter
from consumer_intelligence import volume, signals, snapshot_lake, fieldwork, research
from consumer_intelligence.app.workspace import open_db, samples


@pytest.fixture
def db(tmp_path):
    with closing(open_db(tmp_path)) as db:
        yield db


def test_merge(tmp_path, db):
    p = tmp_path / "test.xlsx"
    with xlsxwriter.Workbook(p) as b:
        for name in ("甲", "乙", "隐藏"):
            sh = b.add_worksheet(name)
            sh.write_row(0, 0, ["平台", "id", "评论", "正文", "额外字段"])
            sh.write_row(1, 0, [name, "001", "c", "收到", "补充"])
        sh.hide()
        b.add_worksheet("空")
        b.add_worksheet("冲突").write_row(0, 0, ["x", "x"])
    a, b, h, e, c = volume.inspect(p)
    assert a["estimate"] == 1 and h["hidden"] and not e["rows"] and "重名" in c["error"]
    choices = {
        n: dict(source="平台", external_id="id", comment_id="评论", content="正文")
        for n in ("甲", "乙")
    }
    assert volume.ingest(db, p, "研究", choices)["added"] == 2
    assert volume.ingest(db, p, "研究", choices)["added"] == 0
    assert len(volume.overview(db, 1, 0)["rows"]) == 2
    assert "补充" in db.execute("select raw from volume_row").fetchone()[0]
    child = volume.subset(db, 1, 1, "收到")
    assert samples(db)[0]["count"] == 1
    assert db.execute(
        "select source_id from sample_origin where sample_id=?", (child,)
    ).fetchone() == (1,)
    assert db.execute("pragma journal_mode").fetchone()[0] == "wal"
    assert db.execute("pragma foreign_key_check").fetchall() == []


def test_rollback_and_delta(db, tmp_path, monkeypatch):
    monkeypatch.setattr(volume, "CHUNK", 1)
    f = tmp_path / "x.jsonl"
    row = dict(source="论坛", external_id="001", content="测试", comment_id="c")
    raw = json.dumps(row)
    f.write_text(raw + "\n" + json.dumps(dict(row, content="冲突")))
    with pytest.raises(ValueError, match="第 2 行"):
        volume.ingest(db, f, "研究")
    assert samples(db) == []
    f.write_text(raw + "\n" + raw)
    assert volume.ingest(db, f, "研究")["added"] == 1
    f.write_text(json.dumps(dict(row, engagement="1")))
    assert volume.ingest(db, f, "研究")["changed"] == 1
    assert len(samples(db)) == 2


def test_parquet(db, tmp_path):
    pytest.importorskip("duckdb")
    f = tmp_path / "x.csv"
    f.write_text(
        "source,external_id,content,sentiment_c,pub_time\na,1,A,1,2025-01-01\nb,2,B,,2025-02-01",
        encoding="utf8",
    )
    volume.ingest(db, f, "季度")
    target = tmp_path / "lake"
    snapshot_lake.freeze(tmp_path / "research.db", 1, target)
    assert sum(r[-1] for r in snapshot_lake.summary(target)) == 2


def test_radar(db, tmp_path, monkeypatch):
    def call(**kw):
        return signals.handle(db, tmp_path, kw)

    def fake(url):
        if "gamma-api" in url:
            return {
                "events": [
                    dict(
                        slug="demo",
                        markets=[
                            dict(
                                active=True,
                                closed=False,
                                question="Gold?",
                                description="rules",
                                outcomes='["yes","no"]',
                                outcomePrices='["0.3","0.7"]',
                            )
                        ],
                    )
                ]
            }
        return {
            "daily": dict(
                temperature_2m_mean=[18] * 7,
                relative_humidity_2m_mean=[80] * 7,
                precipitation_sum=[1] * 7,
            )
        }

    monkeypatch.setattr(signals, "fetch", fake)
    item = call(action="refresh", kind="gamma", key="gold")["signals"][0]
    assert "30.0%" in item["items"][0]["detail"]
    assert call(action="refresh", kind="weather", key="深圳")["signals"][0]["items"][0][
        "values"
    ] == [18, 80, 7]
    card = call(action="add", title="假设", signal_ref=item["id"])["cards"][0]
    card.update(stage=3, report_path="Deck.pptx")
    assert call(action="edit", **card)["cards"][0]["stage"] == 3
    call(action="search", row=dict(headline="新闻", url="https://example.org/news"))
    assert samples(db) == [] and len(call()["cards"]) == 2

    def fail(url):
        raise TimeoutError()

    monkeypatch.setattr(signals, "fetch", fail)
    assert "缓存" in call(action="refresh", kind="gamma", key="gold")["notice"]
    call(action="offline", value=True)
    monkeypatch.setattr(signals, "fetch", lambda _: pytest.fail("offline"))
    assert "已关闭" in call(action="refresh", kind="gamma", key="gold")["notice"]
    assert signals.price(db, tmp_path, "fx", True)["offline"]


def test_latest(db):
    url = "https://www.xiaohongshu.com/explore/" + "1" * 24
    db.execute("insert into platform values(1,'小红书')")
    db.execute("insert into item values(1,1,?)", (fieldwork.identity(url)[1],))
    db.commit()
    rows = [
        dict(comment_id=str(i), content="测试评论", published="2025-12-31T00:00")
        for i in range(5001)
    ]
    for day in (2, 1, 3):
        fieldwork.comments(
            db, dict(rows=rows, url=url, captured_at=f"2026-01-0{day}T10:00")
        )
        assert not research.index_ready(db)
        if research.sync_index(db):
            assert research.index_ready(db)
    assert db.execute(
        "select count(*) from comment_latest where captured like '2026-01-03%'"
    ).fetchone() == (5001,)


def test_quote_cache_and_card_reference(db, tmp_path, monkeypatch):
    def price(*args):
        return dict(
            url="https://example.org", stamp="2026-01-01", time=1767225600, price=10
        )

    monkeypatch.setattr(signals.market, "quote", price)
    for _ in range(2):
        signals.price(db, tmp_path, "au", True)
    signals.handle(db, tmp_path, dict(action="offline", value=True))
    monkeypatch.setattr(signals.market, "quote", lambda *_: pytest.fail("offline"))
    assert signals.price(db, tmp_path, "au", True)["price"] == 10
    assert db.execute("SELECT count(*) FROM signal_snapshot").fetchone() == (1,)
    with db:
        ref = signals.save(db, "gamma", "gold", [{"title": "A"}, {"title": "B"}])
    req = dict(action="add", title="第二个议题", signal_ref=ref, signal_item=1)
    signals.handle(db, tmp_path, req)
    with db:
        signals.save(db, "gamma", "gold", [{"title": "新一轮"}])
    data = signals.handle(db, tmp_path, {})
    card = data["cards"][0]
    saved = next(x for x in data["signals"] if x["id"] == card["signal_ref"])
    assert saved["items"][card["signal_item"]]["title"] == "B"
    with pytest.raises(ValueError, match="议题"):
        signals.handle(db, tmp_path, dict(req, signal_item=2))
    with pytest.raises(ValueError, match="批次"):
        signals.handle(db, tmp_path, dict(req, sample_id=999))
    assert db.execute("SELECT count(*) FROM board_card").fetchone() == (1,)


def test_monitor_multisheet_and_fallback(tmp_path, db, monkeypatch):
    import sys
    from consumer_intelligence import monitor

    monkeypatch.setitem(sys.modules, "python_calamine", None)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with xlsxwriter.Workbook(inbox / "季度__模拟.xlsx") as b:
        for i in range(3):
            sh = b.add_worksheet()
            sh.write_row(0, 0, ["source", "external_id", "comment_id", "content"])
            sh.write_row(1, 0, ["平台", "a", str(i), "模拟"])
        sh.hide()
    for _ in range(2):
        monitor.scan(db, tmp_path)
    assert len(samples(db)) == 1 and samples(db)[0]["count"] == 2
    assert db.execute("SELECT count(*) FROM task_run").fetchone() == (1,)


def test_publish_failure_no_partial_sample(tmp_path, db):
    f = tmp_path / "data.csv"
    f.write_text("source,external_id,content\ns,1,ok\ns,2,abc", encoding="utf8")
    import sqlite3

    db.execute(
        """CREATE TEMP TRIGGER failure BEFORE INSERT ON volume_row WHEN NEW.line=3
       BEGIN SELECT RAISE(ABORT,'full'); END"""
    )
    with pytest.raises(sqlite3.IntegrityError):
        volume.ingest(db, f, "模拟")
    for table in (
        "sample",
        "item",
        "observation",
        "revision",
        "task_record",
        "volume_import",
        "volume_row",
    ):
        assert not db.execute(f"SELECT 1 FROM {table}").fetchone()
    db.execute("DROP TRIGGER failure")
    assert volume.ingest(db, f, "模拟")["added"] == 2


def test_cycle_and_hidden_rejected(db, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text(
        "source,external_id,comment_id,parent_id,content\ns,1,a,b,x\ns,1,b,a,y",
        encoding="utf8",
    )
    with pytest.raises(ValueError, match="循环"):
        volume.ingest(db, f, "模拟")
    with pytest.raises(ValueError, match="可见"):
        volume.ingest(db, f, "模拟", {"隐藏表": {}})
    assert not samples(db)


def test_configurable_similarity_limits():
    posts = [("重复的模拟内容" * 5, "image")] * 4
    matches, capped = research.python_match(posts, group_limit=2, pair_limit=1)
    assert capped and len(matches) == 1
    assert len(research.python_match(posts, group_limit=4, pair_limit=50)[0]) == 6
