from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import threading
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
import pytest

from consumer_intelligence import searxng, feeds
from consumer_intelligence.app.workspace import serve, open_db
from consumer_intelligence.app.discover import enqueue

XHS = "https://www.xiaohongshu.com/explore/" + "1" * 24
DY = "https://www.douyin.com/video/1234567890123456"
WEB = "https://example.org/article?id=1"


def test_health_and_port(tmp_path):
    with serve(tmp_path, 8766) as server, serve(tmp_path / "other", 8766) as other:
        assert server.server_port != other.server_port
        threading.Thread(target=other.serve_forever, daemon=True).start()
        try:
            with urlopen(f"http://127.0.0.1:{other.server_port}/health") as res:
                info = json.load(res)
                assert info["sqlite"] and not info["searxng"]
                assert set(info) >= {
                    "umap",
                    "playwright",
                    "ahocorasick_rs",
                    "sentence_transformers",
                }
        finally:
            other.shutdown()


def test_real_http_adapter():
    requests = []

    class Fixture(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.path, self.headers.get("Cookie")))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {
                        "results": [
                            {"url": s}
                            for s in [
                                XHS,
                                XHS + "?xsec_token=test",
                                DY,
                                "https://weibo.com/detail/1234567",
                                "https://www.bilibili.com/video/BV1234567890",
                                "https://www.kuaishou.com/short-video/qqqqqq",
                                WEB,
                                WEB + "&utm_medium=test#ref",
                                "javascript:alert(1)",
                                "https://user@invalid.com/",
                            ]
                        ]
                    }
                ).encode()
            )

    with HTTPServer(("127.0.0.1", 0), Fixture) as api:
        threading.Thread(target=api.handle_request, daemon=True).start()
        hits = searxng.search(
            f"http://127.0.0.1:{api.server_port}/search", "品牌", "news"
        )
    path, cookie = requests[0]
    assert cookie is None
    assert parse_qs(urlsplit(path).query) == dict(
        format=["json"], q=["品牌"], categories=["news"]
    )
    assert [h["source"] for h in hits] == [
        "小红书",
        "抖音",
        "微博",
        "B站",
        "快手",
        "网页线索",
    ]
    assert hits[0]["url"] == XHS and hits[-1]["url"] == WEB


def test_atomic_replay(tmp_path):
    rows = [
        dict(url=s, title="模拟", content="摘要")
        for s in (XHS, DY, DY.replace("video", "note"), WEB)
    ]
    with closing(open_db(tmp_path)) as db:
        post = dict(source="小红书", external_id="1" * 24, content="原文")
        feeds.ingest_rows(db, "A", [post], {k: k for k in post})
        with pytest.raises(ValueError):
            enqueue(db, "A", [rows[1], dict(url="file:///")])
        assert not db.execute("SELECT * FROM crawler_job").fetchall()

    def submit(_):
        with closing(open_db(tmp_path)) as db:
            return enqueue(db, "A", rows)

    with ThreadPoolExecutor(2) as pool:
        runs = list(pool.map(submit, range(2)))
    assert sum(r["queued"] for r in runs) == sum(r["leads"] for r in runs) == 1
    assert sum(r["skipped"] for r in runs) == 6
    with closing(open_db(tmp_path)) as db:
        assert (
            enqueue(db, "A", [dict(url=WEB + "&utm_source=new", content="摘要变化")])[
                "skipped"
            ]
            == 1
        )
        for table, n in [
            ("sample", 2),
            ("item", 2),
            ("observation", 2),
            ("crawler_job", 1),
            ("task", 1),
            ("analysis", 0),
        ]:
            assert db.execute("SELECT count(*) FROM " + table).fetchone()[0] == n
        assert enqueue(db, "B", rows)["queued"] == 2
