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
