"""Offline fixtures only. No platform credentials or requests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json, threading, shutil
from playwright.sync_api import sync_playwright
from pptx import Presentation
from workspace import serve, ROOT, SAMPLES

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1440, "height": 980})
    p.set_default_timeout(8000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(f"http://127.0.0.1:{server.server_port}/lab#jobs")
    path = Path(tmp) / "inbox" / "珠宝季报 · 模拟样本__01.jsonl"
    shutil.copy(SAMPLES / "tracker-demo.jsonl", path)
    p.click("#run")
    p.locator("#jobHistory tr").nth(1).wait_for()
    p.click("#refresh")
    p.wait_for_function("data.tracker?.months.length===18")
    p.locator("#labNav button").nth(5).click()
    p.click("#assemble")
    p.click("#asmExcel")
    p.click("#wbRange")
    p.fill("#wbTarget", "10000")
    p.fill("#wbTitle", "珠宝季报 · 模拟样本")
    p.select_option("#wbTheme", "jade")
    p.wait_for_selector("#wbSave:enabled")
    p.locator("#workbook").screenshot(path=out / "excel.png")
    with p.expect_download() as dl:
        p.click("#wbSave")
    dl.value.save_as(out / "report.xlsx")
    p.fill("#wbRules>div:first-child input[name=value]", "0")
    p.check("#wbIssues")
    p.wait_for_selector("#wbScroll .warn")
    assert "多重命中 66" in p.inner_text("#wbCounts")
    assert "互动量 < 100" in p.inner_text("#wbScroll")
    p.locator("#workbook").screenshot(path=out / "excel-audit.png")
    p.once("dialog", lambda d: d.accept("互动分档 · 演示"))
    p.click("#wbStore")
    p.wait_for_function("document.querySelector('#wbTemplates').options.length===2")
    p.click("#wbScroll button")
    p.wait_for_selector("#wbInspect .wbpath summary")
    p.select_option("#wbInspect select", "常规")
    p.click("#wbCommit")
    assert "请填写" in p.inner_text("#wbInspect p")
    p.fill("#wbInspect input", "原帖 24 次互动，按 100 次分档，归入常规")
    p.locator("#wbInspect .wbpath summary").first.click()
    p.click("#wbCommit")
    p.get_by_text("待复核 65 · 已修正 1", exact=True).wait_for()
    p.uncheck("#wbIssues")
    p.wait_for_selector("#wbScroll .yes small")
    p.locator("#workbook").screenshot(path=out / "review-tree.png")
    with p.expect_download() as dl:
        p.click("#wbSave")
    dl.value.save_as(out / "review.xlsx")
    p.click("#wbTree>div button:nth-child(2)")
    p.wait_for_selector("#wbScroll .yes small")
    assert "1–1 / 1" in p.inner_text("#wbLabel")
    p.click("#wbScroll button")
    p.wait_for_selector("#wbHistory summary")
    assert "原帖 24" in p.text_content("#wbHistory")
    p.locator("#wbInspect .wbpath summary").first.click()
    p.locator("#wbInspect").screenshot(path=out / "review-trace.png")
    p.click("#wbInspect .wbbar button")
    p.fill("#wbRules>div:first-child input[name=value]", "100")
    p.get_by_text("待复核 0 · 已修正 0", exact=True).wait_for()
    p.once("dialog", lambda d: d.accept())
    p.click("#wbApply")
    p.get_by_text("待复核 65 · 已修正 1", exact=True).wait_for()
    p.select_option("#wbMode", "flat")
    p.click("#wbNone")
    for name in ["平台", "互动量"]:
        p.check('#wbFields input[value="' + name + '"]')
    with p.expect_download() as dl:
        p.click("#wbSave")
    from openpyxl import load_workbook

    book = load_workbook(dl.value.path().open("rb"))
    assert book.sheetnames == ["Data"]
    assert list(book.active.values)[0] == ("平台", "互动量")
    p.click("#wbClose")
    p.click("#asmClose")
    p.click("#wbChart")
    p.wait_for_selector("#wbSave:enabled")
    assert "图页快照" in p.inner_text("#wbScope")
    assert not errors, errors
    browser.close()
