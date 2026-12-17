from contextlib import closing
import pytest
from consumer_intelligence import fieldwork as fw, warehouse, intake

URL = "https://www.douyin.com/video/1234567890123456789"


@pytest.fixture
def db(tmp_path):
    with closing(warehouse.connect(tmp_path / "sample.db", True)) as conn:
        intake.schema(conn)
        fw.schema(conn)
        intake.collect(
            conn,
            dict(
                mode="browser",
                name="演示",
                rows=[dict(url=URL, content="工费太贵", pub_time="2025-01-01")],
            ),
            None,
        )
        yield conn


def post(cid, stamp, label, parent=""):
    return dict(
        comment_id=cid, published=stamp, sentiment=label, parent=parent, content="示例"
    )


def test_time(db):
    a = post("a", "2025-01-01T13:30", -1)
    b = post("b", "2025-01-02T00:00", 1, "a")
    early = dict(url=URL, captured_at="2025-01-02T02:00", rows=[a, b])
    assert fw.comments(db, early)["inserted"] == 2
    assert fw.comments(db, early)["duplicates"] == 2
    late = dict(
        url=URL,
        captured_at="2025-01-03T02:00",
        rows=[
            a,
            b,
            post("c", "2025-01-02T15:59Z", ""),
            post("d", "2025-01-01T23:30", 1),
            post("e", "2025-01-03T00:00", -1),
        ],
    )
    fw.comments(db, late)
    req = dict(url=URL, event="2025-01-02 00:00", days=1)
    before, after = fw.timeline(db, dict(req, asof="2025-01-02T03:00"))
    assert [before["positive_rate"], after["positive_rate"]] == [0, 1]
    assert after["partial"]
    before, after = fw.timeline(db, req)
    assert before["positive_rate"] == 0.5 and after["positive_rate"] == 1
    assert after["unlabeled"] == after["replies"] == 1 and after["total"] == 2
    fw.comments(
        db, dict(early, captured_at="2025-01-04T00:00", rows=[dict(a, sentiment=1)])
    )
    assert fw.timeline(db, req)[0]["positive_rate"] == 1
    assert (
        fw.timeline(db, dict(req, asof="2025-01-03T12:00"))[0]["positive_rate"] == 0.5
    )


def test_comment_conflict(db):
    a = post("a", "2025-01-01T10:00", "", "b")
    b = post("b", "2025-01-01T10:00", "", "a")
    for rows in [[a, b], [a, dict(a, content="不一致")], [dict(a, published="昨天")]]:
        with pytest.raises(ValueError):
            fw.comments(db, dict(url=URL, captured_at="2025-01-01T12:00", rows=rows))
        assert db.execute("select count(*) from comment").fetchone()[0] == 0


def test_queries(db, tmp_path):
    path = tmp_path / "sample.db"
    assert fw.query(path, "WITH a AS (SELECT * FROM item) SELECT count(*) FROM a")[
        "rows"
    ] == [["1"]]
    for sql in (
        "UPDATE item SET external_id=1",
        "PRAGMA table_info(item)",
        "SELECT * FROM sqlite_master",
        "SELECT 1; DELETE FROM item",
        "WITH a AS (SELECT 1) DELETE FROM item",
        "select randomblob(50000)",
    ):
        with pytest.raises(ValueError):
            fw.query(path, sql)
    assert db.execute("select count(*) from item").fetchone()[0] == 1


def test_reports(db):
    check = dict(relevance="yes", content="no", id="yes", pub_time="missing")
    summary = dict(
        relevance=(1, 1),
        id=(1, 1),
        content=(0, 1),
        pub_time=(0, 0),
        date_missing=(1, 1),
        text_missing=(2, 3),
        recall=(1, 3),
    )
    req = dict(
        schema="studio.quality.1",
        platform="小红书",
        exported=1,
        keyword="SOINLOVE",
        captured_at="2026-02-01T11:30Z",
        truncated=False,
        checks=[check],
        counts={k: dict(numerator=n, denominator=d) for k, (n, d) in summary.items()},
    )
    fw.record_test(db, req)
    fw.record_test(db, req)
    assert db.execute("SELECT count(*) FROM field_test").fetchone()[0] == 1
    req["counts"]["content"]["numerator"] = 1
    with pytest.raises(ValueError):
        fw.record_test(db, req)


def test_quality_retained_empty(db):
    check = dict(relevance="", content="missing", id="yes", pub_time="missing")
    metrics = dict(
        relevance=(0, 0),
        id=(1, 1),
        content=(0, 0),
        pub_time=(0, 0),
        date_missing=(1, 1),
        text_missing=(1, 1),
        recall=(1, 1),
    )
    report = dict(
        schema="studio.quality.2",
        platform="小红书",
        exported=1,
        keyword="样本",
        captured_at="2026-02-01T11:30Z",
        truncated=False,
        checks=[check],
        counts={k: dict(numerator=n, denominator=d) for k, (n, d) in metrics.items()},
    )
    assert fw.record_test(db, report)["text_missing"] == [1, 1]
    report["counts"]["text_missing"]["numerator"] = 0
    with pytest.raises(ValueError):
        fw.record_test(db, report)


def test_batch_history(db):
    row = post("undated", "", "")
    row["date_raw"] = "昨天"
    capture = "2025-02-02T01:00"
    thread = dict(schema="studio.comments.1", url=URL, captured_at=capture, rows=[row])
    data = dict(
        schema="studio.capture.2",
        captured_at=capture,
        rows=[
            dict(url=URL, content="折扣", pub_time=""),
        ],
        threads=[thread],
    )
    req = dict(name="测试", file=data)
    broken = dict(thread, rows=[post("bad", "昨天", "")])
    with pytest.raises(ValueError):
        fw.history(db, dict(req, file=dict(data, threads=[thread, broken])))
    for table in ["comment", "capture_history", "comment_date_raw"]:
        assert db.execute("select count(*) from " + table).fetchone()[0] == 0
    assert db.execute("select count(*) from sample").fetchone()[0] == 1
    assert fw.history(db, req)["undated"] == 1
    assert fw.history(db, req)["duplicates"] == 1
    assert db.execute("select date_raw from comment_date_raw").fetchone()[0] == "昨天"
    event = dict(url=URL, event="2025-02-01 00:00", days=2, asof=capture)
    assert fw.timeline(db, event)[1]["total"] == 0
    fw.comments(db, dict(thread, rows=[dict(row, published="2025-02-01 08:00")]))
    assert fw.timeline(db, event)[1]["total"] == 1
