import json, sqlite3, sys, base64
from pathlib import Path
from contextlib import closing
from zipfile import ZipFile
from io import BytesIO
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace as home
from consumer_intelligence import discovery as d, feeds, research


def test_signals():
    assert d.assess("真贴心，三天就断了")["tone"] == "正话反说"
    assert d.assess("这个服务一言难尽")["tone"] == "委婉批评"
    assert d.assess("不是不喜欢，有点贵")["tone"] == "转折或双重否定"
    assert d.assess("国际金价没有涨，大家在抢购")["risk"] == "未判定"
    assert d.assess("没有出现抢购")["demand"] == "否定或劝阻抢购"
    example = d.assess("如果国际金价猛涨但首饰金并没有及时跟随，可能出现抢购")
    assert example["stance"] == "品牌态度未定" and "压力待核" in example["risk"]
    assert "假设" in example["status"]
    assert d.assess("我很喜欢这件首饰") is None


def test_partner(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        rows = feeds.parse(
            (home.SAMPLES / "partner-demo.jsonl").read_bytes(), dict(format="jsonl")
        )
        mapping = dict(
            source="平台",
            external_id="原帖ID",
            comment_id="评论ID",
            parent_id="父评论ID",
            content="正文",
            author_id="作者编号",
            campaign="活动",
            engagement="互动量",
        )
        rows[0]["nested"] = {"v": "private-value"}
        sid = feeds.ingest_rows(db, "七夕", rows, mapping)
        assert feeds.ingest_rows(db, "七夕", rows, mapping) == sid
        assert (
            json.loads(db.execute("select payload from input_archive").fetchone()[0])
            == rows
        )
        with ZipFile(BytesIO(home.download(db, sid, "package", 0))) as pkg:
            raw = pkg.read("01_Data.csv")
            assert (
                b"private-value" not in raw
                and b"author_key" not in raw
                and b"root_id" not in raw
            )
        g = d.report(
            db, dict(sid=sid, kind="活动", seed="七夕送礼", depth=4), home.download
        )
        assert [r[0] for r in g["links"] if r[1] == "评论"] == [2, 3]
        assert g["links"][-1][4] == "回复"
        assert g["inspected"] == 5
        assert g["leaders"][0][-1] == 521
        assert (
            d.report(
                db, dict(sid=sid, kind="检索", seed="SOin LOVE", depth=1), home.download
            )["links"][0][1]
            == "评论"
        )
        res = research.report(db, dict(sid=sid, terms=["soinlove"]), home.download)
        assert (res["works"], res["comments"], res["extra"]) == (3, 2, 1)
        assert feeds.pivot(db, dict(sid=sid, dimension="区域", metric="收藏数"))[
            "data"
        ][0] == ["华东", 3, 2, 148, 74]
        assert home.samples(db)[0]["archive"]


def test_db_snapshot(tmp_path):
    path = tmp_path / "test.db"
    with closing(sqlite3.connect(path)) as src, closing(home.open_db(tmp_path)) as db:
        src.execute("create table events(site,post,body,counter)")
        src.execute("insert into events values ('新平台','0004','试用',88)")
        src.commit()
        raw = path.read_bytes()
        data = dict(format="db", file=base64.b64encode(raw).decode())
        assert home.upload(db, data) == dict(tables=["events"])
        with pytest.raises(ValueError):
            home.upload(db, dict(data, table="events;drop table events"))
        mapping = dict(source="site", external_id="post", content="body")
        sid = home.upload(db, dict(data, table="events", name="数据", mapping=mapping))
        assert sid == feeds.ingest_cursor(
            db, "数据", src.execute("select * from events"), mapping
        )
        assert home.records(db, sid).iloc[0].external_id == "0004"
        assert path.read_bytes() == raw


def test_cycle_rollback(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        rows = [
            dict(p="通用平台", i="001", t="回复", cid=a, parent=b)
            for a, b in [("1", "2"), ("2", "1")]
        ]
        with pytest.raises(ValueError, match="循环"):
            feeds.ingest_rows(
                db,
                "示例",
                rows,
                dict(
                    source="p",
                    external_id="i",
                    content="t",
                    comment_id="cid",
                    parent_id="parent",
                ),
            )
        assert db.execute("select count(*) from sample").fetchone()[0] == 0
