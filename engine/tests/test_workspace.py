import base64
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pandas as pd
import pytest

from consumer_intelligence import market

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace as home


def test_workbook(tmp_path):
    file = BytesIO()
    pd.DataFrame(
        [dict(平台="微博", 编号="0002", 时间="2025-04-01", 标题="喜欢")]
    ).to_excel(file, index=False)
    req = dict(file=base64.b64encode(file.getvalue()), xlsx=True)
    with closing(home.open_db(tmp_path)) as db:
        assert home.upload(db, req)["count"] == 1
        req.update(
            name="A",
            mapping=dict(
                source="平台", external_id="编号", pub_time="时间", headline="标题"
            ),
        )
        sid = home.upload(db, req)
        assert home.records(db, sid).external_id.tolist() == ["0002"]
        req["mapping"]["headline"] = "平台"
        with pytest.raises(ValueError, match="同一列"):
            home.upload(db, req)


def test_exchange(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        sid = home.upload(db, {"demo": True})
        data = home.records(db, sid)
        results = pd.DataFrame("", columns=home.FIELDS, index=data.index)
        results["row_id"] = data.row_id
        results["relevance"] = "相关"
        results["label"] = "Unclear"
        results["review"] = "0"
        results["reason"] = "需核实"

        def submit(frame):
            return home.upload(
                db, dict(file=base64.b64encode(home.csv(frame)), sid=sid)
            )

        with pytest.raises(ValueError, match="行号"):
            submit(results.head(7))
        with pytest.raises(ValueError, match="行号"):
            submit(results.assign(row_id="wrong"))
        with pytest.raises(ValueError, match="标签"):
            submit(results.assign(sentiment_c="0"))
        with pytest.raises(ValueError, match="证据"):
            submit(results.assign(positive_quote="凭空编造"))
        assert home.samples(db)[0]["run"] is None
        submit(results)
        submit(results.iloc[::-1])
        assert home.samples(db)[0]["pending"] == 8
        with pytest.raises(ValueError, match="未决"):
            home.download(db, sid, "deck", 1)
        path = tmp_path / "copy.db"
        home.wh.backup(db, path)
        with closing(home.wh.connect(path)) as restored:
            assert home.samples(restored)[0]["run"] == 2
            assert home.download(restored, sid, "csv", 1) == home.download(
                db, sid, "csv", 2
            )


def test_market(tmp_path):
    sample = "<table><tr><th>日期</th><th>合约</th><th>收盘价</th></tr><tr><td>2025-05-01</td><td>Au99.99</td><td>801.25</td></tr><tr><td>2025-05-01</td><td>iAu99.99</td><td>555</td></tr></table>"
    assert market.parse("au", sample.encode())["price"] == 801.25
    with pytest.raises(ValueError):
        market.parse("au", sample.replace("收盘价", "开盘价").encode())
    cached = dict(stamp="2025-01-01", price=7, time=1)
    (tmp_path / "fx.json").write_text(json.dumps(cached))
    with patch.object(market, "urlopen", side_effect=OSError):
        assert market.quote(tmp_path, "fx") == dict(cached, offline=True)
        assert market.quote(tmp_path, "au") == dict(offline=True)


def test_source_filter_and_override(tmp_path):
    from consumer_intelligence import intake, screening

    with closing(home.open_db(tmp_path)) as db:
        rows = [
            dict(
                url=f"https://www.xiaohongshu.com/explore/{n:024x}",
                account_signal=kind,
                content="好看",
                body="好看",
                pub_time="2025-01-01",
            )
            for n, kind in enumerate(["品牌同名", "疑似门店销售", "未见账号线索"])
        ]
        sid = intake.collect(
            db, dict(name="来源核对", mode="browser", rows=rows), None
        )["id"]
        data = home.records(db, sid)
        result = pd.DataFrame("", columns=home.FIELDS, index=data.index)
        result["row_id"] = data.row_id
        for k, v in dict(
            relevance="相关",
            label="Positive",
            sentiment_c="1",
            positive_quote="好看",
            reason="款式",
            review="0",
        ).items():
            result[k] = v
        home.upload(db, dict(sid=sid, file=base64.b64encode(home.csv(result))))
        frame = home.download(db, sid, "frame", 1)
        assert [r["verdict"] for r in intake.apply(db, sid, 1, frame)["rows"]] == [
            "exclude",
            "exclude",
            "1",
        ]
        assert home.samples(db)[0]["eligible"] == 1
        assert len(pd.read_csv(BytesIO(home.download(db, sid, "csv", 1)))) == 3
        assert home.download(db, sid, "snapshot", 1)
        version = intake.save(
            db,
            dict(
                row_id=frame.row_id[1],
                sid=sid,
                run=1,
                verdict="1",
                version=0,
                reviewer="测试",
                reason="核实为消费者",
                evidence="好看",
            ),
            frame,
        )
        assert home.samples(db)[0]["eligible"] == 2
        assert home.download(db, sid, "snapshot", 1, version)
        result.loc[2, "content_type"] = "广告"
        home.upload(db, dict(sid=sid, file=base64.b64encode(home.csv(result))))
        with pytest.raises(ValueError, match="未决"):
            home.download(db, sid, "snapshot", 2)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("好看，求个折扣，蹲柜姐", "未见线索"),
        ("欢迎到店，找我下单", "销售招揽"),
        ("#首饰 #SOINLOVE", "信息不足"),
        ("我买了这个戒指 #SOINLOVE七夕", "活动话题"),
        ("美术设计：某工作室", "创作署名"),
        ("没有想到售后这么差", "未见线索"),
    ],
)
def test_screening_engines(text, expected):
    from consumer_intelligence.screening import screen

    assert screen("", text) == screen("", text, engine=None)
    assert screen("", text)[0] == expected


def test_review_count_cache_isolated_by_run_and_revision(tmp_path):
    with closing(home.open_db(tmp_path)) as db:
        sid = home.upload(db, {"demo": True})
        cache = {}
        original = home.review_status(db, sid, 0, cache)
        with patch.object(home, "download", side_effect=AssertionError):
            assert home.review_status(db, sid, 0, cache) == original
        frame = home.download(db, sid, "frame", 0)
        version = home.intake.save(
            db,
            dict(sid=sid, run=0, row_id=frame.row_id[0], version=0, reviewer="验收",
                 verdict="pending", evidence="", reason="待核对"),
            frame,
        )
        assert home.samples(db, cache)[0]["manual"] == version
        with pytest.raises(ValueError, match="不匹配"):
            home.review_status(db, sid, 1, cache)
        assert set(cache) == {(sid, 0)}


def test_package_does_not_forward_new_metadata():
    from zipfile import ZipFile

    data = pd.DataFrame([dict(row_id="r1", content="正文", source_signal="未见线索",
                              future_field="local-only", external_id="001")])
    with ZipFile(BytesIO(home.package(data))) as pkg:
        exported = pd.read_csv(BytesIO(pkg.read("01_Data.csv")))
    assert list(exported) == ["row_id", "content", "source_signal"]
