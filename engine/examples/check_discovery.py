"""Exercise an offline multi-platform feed, pivot, BFS, pragmatics and cost scenario."""

import shutil, threading
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from workspace import ROOT, SAMPLES, serve

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1420, "height": 1140})
    p.set_default_timeout(5500)
    p.on("pageerror", lambda err: print("ERROR", err))
    p.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")
    p.locator('button[onclick="start()"]').first.click()
    p.fill("#name", "七夕 · 多平台模拟数据")
    p.locator("#drop input").set_input_files(SAMPLES / "partner-demo.jsonl")
    p.get_by_text("确认入库", exact=True).click()
    p.get_by_text("自定义字段统计", exact=True).click()
    p.select_option("#dimension", "区域")
    p.select_option("#metric", "收藏数")
    p.click("#pivotGo")
    p.get_by_text("148", exact=True).wait_for()
    p.locator("dialog").screenshot(path=str(out / "pivot.png"))
    p.keyboard.press("Escape")
    p.get_by_text("数据仓库", exact=True).first.click()
    p.locator("#advanced summary").click()
    p.get_by_text("关联探索与经营风险", exact=True).click()
    p.locator("#seedChoices button").first.wait_for()
    p.select_option("#graphKind", "活动")
    p.fill("#graphSeed", "七夕送礼")
    p.get_by_text("广度优先搜索", exact=True).click()
    p.locator("#graphOutput").get_by_text("回复", exact=True).wait_for()
    assert "正话反说" in p.inner_text("#signalOutput")
    assert "补货成本" in p.inner_text("#signalOutput")
    for key, x in zip(
        ["goldDelta", "saleDelta", "exposed", "grams"], [50, 10, 60, 100]
    ):
        p.fill("#" + key, str(x))
    p.get_by_text("试算", exact=True).click()
    assert "2000.00" in p.inner_text("#riskResult")
    p.locator("#network").screenshot(path=str(out / "discovery.png"))
    browser.close()
    server.shutdown()
print("Discovery UI passed")
