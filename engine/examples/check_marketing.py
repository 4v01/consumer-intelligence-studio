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
    p.set_default_timeout(16000)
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
    p.locator(".assembly").wait_for(state="detached")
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
    p.click("#mtClose")
    p.click("#wbClose")
    p.click("#asmToolEdit")
    p.click("#mpLibrary")
    p.fill("#mpName", "模拟渠道 · 01")
    p.fill("#mpPeriod", "2026")
    p.fill("#mpScope", "全国 · 模拟样本")
    p.click("#mpSave")
    p.wait_for_selector("#mpList option", state="attached")
    p.locator("#szGrid tbody input").nth(8).fill("100")
    p.once("dialog", lambda x: x.accept())
    p.click("#mpApply")
    assert p.locator("#szGrid tbody input").nth(8).input_value() == "1200"
    p.click("#mpLibrary")
    p.select_option("#mpView", "matrix")
    assert p.inner_text("#mpMatrix .mpFocus") == "1,829,250"
    p.set_viewport_size({"width": 1440, "height": 1150})
    p.locator("#marketTools").screenshot(path=out / "plan.png")
    with p.expect_download() as dl:
        p.click("#szExcel")
    dl.value.save_as(out / "plan.xlsx")
    p.click("#szDone")
    choose("词云")
    p.select_option("#wcSource", "list")
    words = "金饰 悦己 送礼 叠戴 蝴蝶结 轻盈 纪念日 小克重 心形 项链 新品 折扣 手链 戒指 生日 日常 刻字 开箱 旅行 质感 搭配 浪漫 灵动 金价 设计 款式 平安 心愿 星光 幸运 礼盒 夏日 珍珠 温柔".split()
    p.fill(
        "#wcText", "\n".join(f"{v} {int(100/(i+1)**0.7)}" for i, v in enumerate(words))
    )
    p.click("#wcGenerate")
    p.select_option("#shKind", "gem")
    p.select_option("#shKind", "")
    p.select_option("#shKind", "heart")
    import base64

    # Transparent mock product, created in memory for this offline test.
    data = p.evaluate(
        """()=>{const c=document.createElement('canvas');c.width=1200;c.height=700;
      const x=c.getContext('2d');x.fillStyle='#d4a869';
      x.fill(new Path2D('M600 300 C350 30 30 -30 60 120 Q70 320 280 350 C100 500 290 850 600 470 C910 850 1100 500 920 350 Q1130 320 1140 120 C1170 -30 850 30 600 300 Z'))
      return c.toDataURL().split(',')[1]}"""
    )
    p.set_input_files(
        "#shFile",
        dict(name="mock.png", mimeType="image/png", buffer=base64.b64decode(data)),
    )
    p.wait_for_function("document.querySelector('#shKind').value==='photo'")
    assert p.is_enabled("#wcDone")
    p.focus("#wcCanvas")
    for _ in range(18):
        p.keyboard.press("Shift+ArrowUp")
    assert p.is_disabled("#wcDone")
    p.click("#wcLayout")
    assert p.is_enabled("#wcDone")
    assert "无重叠" in p.inner_text("#wcInfo") and "超出" not in p.inner_text("#wcInfo")
    p.fill("#wcTitle", "蝴蝶吊坠讨论词 · 模拟")
    p.locator("#marketTools").screenshot(path=out / "shape.png")
    p.click("#wcDone")
    p.click("#asmSave")
    p.locator(".assembly").wait_for(state="detached")
    p.reload()
    p.locator("#tray span").nth(2).wait_for()
    p.click("#assemble")
    p.click("#asmToolEdit")
    assert p.input_value("#shKind") == "photo"
    p.click("#mtClose")
    p.locator(".assembly nav button").nth(1).click()
    p.click("#asmToolEdit")
    assert p.input_value("#mpView") == "matrix"
    assert p.inner_text("#mpMatrix .mpFocus") == "1,829,250"
    p.click("#mtClose")
    for view in ["funnel", "cases", "cross"]:
        p.click("#asmCopy")
        p.click("#asmToolEdit")
        p.select_option("#mpView", view)
        p.click("#szDone")
    with p.expect_download() as dl:
        p.click("#asmExport")
    dl.value.save_as(out / "plan.pptx")
    report = Presentation(out / "plan.pptx")
    assert len(report.slides) == 6
    assert any(x.has_table for x in report.slides[1].shapes)
    assert any(getattr(x, "text", "") == "金饰" for x in report.slides[-1].shapes)
    assert (
        sum(shape.has_chart for slide in report.slides for shape in slide.shapes) == 3
    )
    assert not errors, errors
    browser.close()
