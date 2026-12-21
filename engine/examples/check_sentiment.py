"""Exercise the wizard with synthetic text and a loopback model fixture."""

from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
import csv, json, shutil
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from workspace import ROOT, open_db, serve, feeds, FIELDS


class Fixture(BaseHTTPRequestHandler):
    def send_json(self, data):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        assert self.path == "/v1/models"
        self.send_json(dict(data=[dict(id="mock")]))

    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        task = json.loads(body["messages"][1]["content"])
        assert task["content"] == "质量真好，才戴了三天就掉钻了。"
        result = dict(
            post_id=task["post_id"],
            fingerprint=task["fingerprint"],
            label="Negative",
            reason="反话",
            evidence_span="掉钻",
        )
        self.send_json({"choices": [{"message": {"content": json.dumps(result)}}]})


with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server, HTTPServer(
    ("127.0.0.1", 0), Fixture
) as fixture, sync_playwright() as pw:
    folder = Path(tmp)
    with closing(open_db(folder)) as db:
        rows = [
            dict(source="模拟平台", external_id=str(i), content=text, sentiment_c=code)
            for i, (text, code) in enumerate(
                [("质量真好，才戴了三天就掉钻了。", "1"), ("收到礼物", "0")]
            )
        ]
        feeds.ingest_rows(db, "五月 · 合成评论", rows, {k: k for k in rows[0]})
    for app in (server, fixture):
        Thread(target=app.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport=dict(width=1350, height=1010), locale="zh-CN")
    p.set_default_timeout(8000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.goto(f"http://127.0.0.1:{server.server_port}")
    p.click("#list .row .dark")
    with patch("consumer_intelligence.model_runner.LOCAL_ENDPOINTS", {}):
        p.click("#routeSentiment")
        p.wait_for_selector("#sentPack:enabled")
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    p.locator("#modal").screenshot(path=out / "sentiment.png")
    p.click("#sentLocal")
    p.fill("#sentBase", f"http://127.0.0.1:{fixture.server_port}/v1")
    p.click("#sentProbe")
    p.click("#sentRun")
    p.get_by_text("已保存 1 条", exact=False).wait_for()
    p.click("#sentExternal")
    with p.expect_download() as dl:
        p.click("#sentPack")
    with ZipFile(dl.value.path()) as z:
        records = list(
            csv.DictReader(z.read("01_part_001.csv").decode("utf-8-sig").splitlines())
        )
    assert len(records) == 1
    f = folder / "return.csv"
    with f.open("w", encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(
            dict(
                row_id=records[0]["row_id"],
                relevance="相关",
                label="Negative",
                sentiment_c="-1",
                reason="反话",
                negative_quote="掉钻",
                review="1",
            )
        )
    p.select_option("#sentSource", "Gemini")
    p.set_input_files("#sentCSV", f)
    p.click("#sentMerge")
    p.get_by_text("已合并 1 条", exact=False).wait_for()
    p.click("#sentHuman")
    p.wait_for_selector("#quote")
    assert "掉钻" in p.inner_text("#quote")
    # Trigger the actual screening path with a deterministic synthetic fit.
    with closing(open_db(folder)) as db:
        row = dict(
            source="模拟平台", external_id="blank", content="送礼", sentiment_c=""
        )
        feeds.ingest_rows(db, "初筛保护", [row], {k: k for k in row})
    (folder / "sentiment-gold.csv").touch()
    with patch(
        "consumer_intelligence.sentiment_tuning.trained_screen",
        return_value=(
            {"sizes": [10, 10, 10], "agreement": 0.8, "macro_f1": 0.7},
            [(0, 0.9)],
        ),
    ):
        p.reload()
        p.locator("#list .row").filter(has_text="初筛保护").locator(
            "button.dark"
        ).click()
        p.click("#routeSentiment")
        p.wait_for_selector("#sentSaveNow:enabled")
        assert not p.evaluate(
            "window.dispatchEvent(new Event('beforeunload',{cancelable:true}))"
        )
        prompts = []

        def stay(dialog):
            prompts.append(dialog.message)
            dialog.dismiss()

        p.on("dialog", stay)
        p.click("#sentBack")
        p.keyboard.press("Escape")
        p.click('#modal [aria-label="关闭"]')
        p.click("#sentHuman")
        p.wait_for_selector("#sentHuman:enabled")
        assert len(prompts) == 4 and p.is_visible("#sentML"), prompts
        p.click("#sentSaveNow")
        p.get_by_text("已保存 · v", exact=False).wait_for()
        p.click("#sentBack")
        p.wait_for_selector("#routeSentiment")
        assert len(prompts) == 4
        assert p.evaluate(
            "window.dispatchEvent(new Event('beforeunload',{cancelable:true}))"
        )
    assert not errors, errors
    browser.close()
    for app in (server, fixture):
        app.shutdown()
print("Sentiment wizard OK")
