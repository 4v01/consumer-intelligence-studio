"""Offline UI acceptance with a local search fixture, never a public query."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler
import json, shutil
from playwright.sync_api import sync_playwright
from workspace import serve, ROOT


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            json.dumps(
                {
                    "results": [
                        {
                            "title": "模拟品牌 · 发布消息",
                            "content": "活动公告示例",
                            "url": "https://example.org/news/1",
                        },
                        {
                            "title": "搭配讨论 · 样例",
                            "url": "https://www.douyin.com/video/1234567890123456",
                        },
                    ]
                }
            ).encode()
        )


out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server, HTTPServer(
    ("127.0.0.1", 0), Fixture
) as search, sync_playwright() as pw:
    for app in (server, search):
        Thread(target=app.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1440, "height": 1030})
    p.set_default_timeout(7000)
    errors = []
    p.on("pageerror", lambda error: errors.append(str(error)))
    p.on("request", lambda r: errors.append(r.url) if "/quote?" in r.url else None)
    url = f"http://127.0.0.1:{server.server_port}"
    p.goto(url)
    p.get_by_text("本地数仓已就绪").wait_for()
    for mode in ("light", "dark"):
        p.click(f'[data-choice="{mode}"]')
        p.wait_for_timeout(300)
        p.screenshot(path=out / f"studio-{mode}.png")
    p.click("#practice")
    p.wait_for_url("**/lab#charts")
    p.wait_for_function(
        "data.tracker?.months.length===18 && document.getElementById('plotGroup')?.value==='季度追踪'"
    )
    p.wait_for_timeout(800)
    p.screenshot(path=out / "studio-lesson.png")
    p.click("#pin")
    p.wait_for_timeout(500)
    p.click("#assemble")
    p.wait_for_timeout(500)
    p.screenshot(path=out / "studio-assembly.png")
    p.click("#asmClose")
    p.click("#excelReport")
    p.wait_for_timeout(500)
    p.screenshot(path=out / "studio-workbook.png")
    p.goto(url)
    p.click("#practice")
    p.wait_for_url("**/lab#charts")
    p.wait_for_function("data.tracker?.months.length===18")
    assert p.locator("#sid option").count() == 1
    p.goto(url)
    p.click("#connections summary")
    p.fill("#sxBase", f"http://127.0.0.1:{search.server_port}")
    p.click("#sxSave")
    p.get_by_text("已保存到本机", exact=False).wait_for()
    p.fill("#sxQuery", "模拟品牌")
    p.fill("#sxProject", "模拟研究")
    for _ in range(2):
        p.click("#sxFind")
        p.locator("#sxResults input").nth(1).wait_for()
        for item in p.locator("#sxResults input").all():
            item.check()
        p.click("#sxApply")
        p.get_by_text("跳过重复", exact=False).wait_for()
        assert ("跳过重复 2" if _ else "详情任务 1 · 网页线索 1") in p.inner_text(
            "#sxStatus"
        )
    p.goto(url + "/lab#jobs")
    p.wait_for_timeout(750)
    assert p.get_attribute("html", "data-mode") == "dark"
    p.screenshot(path=out / "studio-jobs.png")
    p.goto(url + "/#sources")
    p.wait_for_timeout(600)
    p.screenshot(path=out / "studio-sources.png")
    p.evaluate("notifyStudio('一'); notifyStudio('二')")
    assert p.locator("#toast button").count() == 2
    p.locator("#toast button").first.click()
    assert p.locator("#toast button").count() == 1
    assert not errors, errors
    browser.close()
    server.shutdown()
    search.shutdown()
