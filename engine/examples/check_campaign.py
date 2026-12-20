"""Offline campaign acceptance, including the browser-independent inbox."""

from tempfile import TemporaryDirectory
from pathlib import Path
import threading, shutil
from playwright.sync_api import sync_playwright
from workspace import serve, ROOT, SAMPLES

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1380, "height": 1120})
    p.set_default_timeout(6000)
    p.on("pageerror", lambda err: print("ERROR", err))
    p.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")
    p.get_by_text("活动研究 · MKT").click()
    p.get_by_text("后台采集", exact=True).click()
    inbox = Path(tmp) / "inbox"
    inbox.mkdir(exist_ok=True)
    shutil.copy(SAMPLES / "campaign-demo.jsonl", inbox / "七夕 · 模拟调研__01.jsonl")
    p.click("#run")
    p.get_by_text("新增 1", exact=False).wait_for()
    p.click("#refresh")
    p.locator("#anchors option").nth(1).wait_for(state="attached")
    p.get_by_text("事件复盘", exact=True).click()
    p.select_option("#anchors", "0")
    p.fill("[name=control]", "其他品牌")
    p.click("#add summary")
    p.fill("[name=question]", "首周提及能否达到 40 条？")
    p.fill("[name=deadline]", "2099-08-20T12:00")
    p.get_by_text("保存并分析").click()
    p.locator(".chart").wait_for()
    p.screenshot(path=str(out / "campaign.png"))
    p.get_by_text("来源复核", exact=True).click()
    p.screenshot(path=str(out / "campaign-review.png"))
    p.on("dialog", lambda d: d.accept("模拟核对"))
    p.locator("#queue button").first.click()
    p.get_by_text("项目标记与撤销 · 1").wait_for()
    p.get_by_text("预期记录", exact=True).click()
    p.locator("#proof").wait_for()
    p.get_by_text("投放试算", exact=True).click()
    assert "16656" in p.inner_text("#roi")
    p.screenshot(path=str(out / "mkt.png"))
    browser.close()
    server.shutdown()
print("Campaign UI passed")
