"""Offline fixtures only. No platform credentials or requests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json, threading, shutil
from playwright.sync_api import sync_playwright
from pptx import Presentation
from workspace import serve, ROOT, DOCS

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1440, "height": 980})
    p.set_default_timeout(16000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(f"http://127.0.0.1:{server.server_port}/lab#jobs")
    path = Path(tmp) / "inbox" / "珠宝季报 · 模拟样本__01.jsonl"
    shutil.copy(DOCS / "tracker-demo.jsonl", path)
    p.click("#run")
    p.locator("#jobHistory tr").nth(1).wait_for()
    p.click("#refresh")
    p.wait_for_function("data.tracker?.months.length===18")
    p.locator("#labNav button").nth(5).click()
    p.click("#assemble")

    def choose(name):
        p.click("#asmCharts")
        p.select_option("#mtGroup", "MKT 工具")
        p.get_by_text(name, exact=True).last.click()

    choose("词云")
    p.select_option("#wcSource", "posts")
    p.click("#wcGenerate")
    p.wait_for_selector("#wcSelect option", state="attached")
    p.select_option("#wcSource", "list")
    p.fill(
        "#wcText",
        "金价 85\n悦己 63\n送礼 58\n叠戴 42\n蝴蝶结 30\n工费 29\n纪念日 22\n小克重 19\n心形 15\n项链 13\n新品 12\n折扣 11\n手链 9\n戒指 8\n生日 7\n日常 6\n刻字 5\n开箱 4",
    )
    p.click("#wcGenerate")
    p.select_option("#wcFrame", "orange")
    p.select_option("#wcSelect", "1")
    p.select_option("#wcFrame", "dashed")
    p.check("#wcLock")
    p.fill("#wcTitle", "珠宝讨论关键词 · 模拟")
    p.locator("#marketTools").screenshot(path=out / "cloud.png")
    p.click("#wcDone")
    p.click("#asmToolEdit")
    assert p.input_value("#wcFrame") == "orange"
    p.click("#mtClose")
    choose("市场规模测算")
    cell = p.locator("#szGrid tbody input").nth(1)
    cell.fill("49")
    assert p.is_disabled("#szDone")
    cell.fill("50")
    p.locator("#marketTools").screenshot(path=out / "sizing.png")
    with p.expect_download() as dl:
        p.click("#szExcel")
    dl.value.save_as(out / "sizing.xlsx")
    p.click("#szDone")
    with p.expect_download() as dl:
        p.click("#asmExport")
    dl.value.save_as(out / "market.pptx")
    deck = Presentation(out / "market.pptx")
    assert len(deck.slides) == 2 and any(x.has_chart for x in deck.slides[1].shapes)
    p.click("#asmSave")
    p.reload()
    p.locator("#tray span").nth(1).wait_for()
    p.click("#assemble")
    p.click("#asmToolEdit")
    assert p.input_value("#szBase") == "100000"
    p.click("#mtClose")
    p.click("#asmExcel")
    p.wait_for_selector("#wbSizing:enabled")
    p.click("#wbSizing")
    p.wait_for_selector("#szGrid tbody tr")
    assert p.locator("#szGrid tbody tr").count() == 2
    assert p.is_disabled("#szExcel")
    assert not p.is_visible("#szDone")
    assert not errors, errors
    browser.close()
