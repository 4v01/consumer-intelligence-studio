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
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0]["engagement"] += 3
    rows.append(dict(source="小红书", external_id="1", comment_id="c", content="示例"))
    path.write_text("\n".join(map(json.dumps, rows)))
    p.click("#run")
    p.locator("#jobHistory tr").nth(2).wait_for()
    p.click("#jobList button")
    p.get_by_text("▶ 恢复", exact=False).wait_for()
    p.click("#jobList button")
    p.evaluate(
        "document.querySelector('#folder').textContent='~/.consumer-studio/inbox'"
    )
    p.screenshot(path=out / "tasks.png")
    p.fill("#crawlerProject", "珠宝季报 · 模拟样本")
    p.fill("#crawlerPost", "https://www.bilibili.com/video/BV1234567890")
    p.click("#depthSettings summary")
    p.fill("#depthPages", "3")
    p.fill("#depthReplies", "2")
    p.click("#registerPost")
    p.locator("#jobList button").nth(2).wait_for()
    assert "前 3 楼" in p.inner_text("#jobList")
    p.locator("#crawlerForm").screenshot(path=out / "depth.png")
    p.screenshot(path=out / "crawler.png")
    p.click("#refresh")
    p.wait_for_function("data.tracker?.months.length===18")
    p.locator("#labNav button").nth(5).click()
    p.click("#assemble")
    p.fill("#asmQuestion", "评论区风评反转了吗")
    assert "缺图" in p.inner_text("#asmAdvice")
    p.screenshot(path=out / "gaps.png")
    for topic in ["评论区风评", "活动效果", "投放预算", "问卷人群", "整体概览"]:
        p.fill("#asmQuestion", topic)
        p.click("#asmBuild")
        assert p.locator(".assembly nav button").count() >= 2, p.inner_text(
            ".assembly footer"
        )
        assert "管理层摘要" in p.input_value("#asmTitle")
        p.click("#asmUndo")
    p.select_option("#asmTheme", "rose")
    p.fill("#asmQuestion", "本季声量增长由哪些平台驱动？")
    p.click("#asmBuild")
    p.wait_for_timeout(250)
    assert p.input_value("#asmTheme") == "rose"
    assert "P5" in p.inner_text("#asmStory summary")
    p.screenshot(path=out / "briefing.png")
    p.locator(".assembly nav button").nth(3).click()
    p.click("#asmDelete")
    assert "引用页已移除" in p.locator("#asmStory").text_content()
    p.click("#asmUndo")
    assert p.locator(".assembly nav button").count() == 8, p.locator(
        ".assembly nav"
    ).inner_text()
    p.locator(".assembly nav button").nth(4).click()
    assert "瀑布" in p.input_value("#asmTitle")
    p.screenshot(path=out / "bridge.png")
    p.locator("#asmFields textarea").first.fill("期初 10\n正项 12\n负项 -15")
    assert p.locator("#asmFields :invalid").count() == 0
    p.locator("#asmFields textarea").first.fill("缺数")
    assert p.locator("#asmFields :invalid").count() == 1
    p.click("#asmUndo")
    p.click("#asmBuild")
    p.click("#asmSave")
    p.locator(".assembly").wait_for(state="detached")
    p.reload()
    p.locator("#tray span").nth(7).wait_for()
    with p.expect_download() as d:
        p.click("#ppt")
    d.value.save_as(out / "briefing.pptx")
    report = Presentation(out / "briefing.pptx")
    from zipfile import ZipFile
    from io import BytesIO
    from openpyxl import load_workbook

    with ZipFile(out / "briefing.pptx") as z:
        charts = [v for v in z.namelist() if v.endswith(".xlsx")]
        assert len(charts) == 3
        assert any(
            b"SOINLOVE" in z.read(f)
            for f in z.namelist()
            if f.startswith("ppt/slideLayouts/")
        )
        xml = z.read("ppt/charts/chart1.xml")
        assert (
            b"<c:barChart>" in xml
            and b"<c:lineChart>" in xml
            and xml.count(b"<c:valAx>") == 2
        )
        sheet = load_workbook(
            BytesIO(z.read("ppt/embeddings/Microsoft_Excel_Worksheet3.xlsx"))
        ).active
        assert sheet["B2"].value is None and sheet["B7"].value == 55.6
    assert len(report.slides) == 8 and len(report.slides[4].shapes) > 12
    p.click("#assemble")
    p.select_option("#asmFormat", "action")
    p.click("#asmInsert")
    p.locator("#asmFields textarea").first.fill("检查原帖")
    for _ in range(9):
        p.click("#asmDelete")
    p.click("#asmSave")
    p.locator(".assembly").wait_for(state="detached")
    p.keyboard.press("Control+k")
    p.fill(".jumpBox input", "季报")
    p.keyboard.press("Enter")
    p.locator("#viz svg").wait_for()
    charts = p.locator("#chartList button").all()[:6]
    for i, b in enumerate(charts):
        b.click()
        p.wait_for_timeout(500)
        if i == 0:
            p.evaluate("scrollTo(0,0)")
            p.screenshot(path=out / "tracker.png")
        p.click("#pin")
        p.wait_for_function(
            f"document.querySelector('#draftState').innerText.includes('已保存 · v{i+3}')"
        )
    assert "增长机会" in charts[-1].inner_text()
    p.reload()
    p.locator("#tray span").nth(5).wait_for()
    p.click("#assemble")
    p.click("#asmCopy")
    p.click("#asmUp")
    p.click("#asmUndo")
    p.click("#asmUndo")
    for idx in [1, 3]:
        p.select_option("#asmStyle", index=idx)
        p.click("#asmApply")
        with p.expect_download() as download:
            p.click("#asmExport")
        assert len(Presentation(download.value.path()).slides) == 6
        p.click("#asmUndo")
    p.select_option("#asmStyle", index=2)
    p.click("#asmApply")
    p.fill("#asmTitle", "季度追踪 · 市场规模与增长来源")
    p.screenshot(path=out / "assembly.png")
    p.click("#asmSave")
    p.locator(".assembly").wait_for(state="detached")
    p.reload()
    p.locator("#tray span").nth(5).wait_for()
    p.click("#assemble")
    assert p.locator("#asmStyle").evaluate("e=>e.selectedIndex") == 2
    p.click("#asmClose")
    with p.expect_download() as d:
        p.click("#ppt")
    d.value.save_as(out / "quarterly.pptx")
    deck = Presentation(out / "quarterly.pptx")
    assert (
        len(deck.slides) == 6
        and any(
            "2025-01" in slide.notes_slide.notes_text_frame.text
            for slide in deck.slides
        )
        and any(
            "季度追踪 · 市场规模" in getattr(shape, "text", "")
            for shape in deck.slides[0].shapes
        )
    )
    assert not errors, errors
    code = (ROOT / "examples/collector/platforms.js").read_text()
    p.route(
        "https://**/*",
        lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=html),
    )
    for url, html, name in [
        (
            "weibo.com/12/Ab34",
            '<article><div class="detail_wbtext">正文</div></article>',
            "微博",
        ),
        ("mp.weixin.qq.com/s/id", '<div id="js_content">正文</div>', "微信公众号"),
        (
            "www.zhihu.com/question/2/answer/3",
            '<div class="AnswerItem"><div class="RichText">正文</div></div>',
            "知乎",
        ),
        (
            "zhuanlan.zhihu.com/p/3",
            '<article><div class="RichText">正文</div></article>',
            "知乎",
        ),
        (
            "www.bilibili.com/video/BVabc",
            '<h1 class="video-title">示例</h1><div class="basic-desc-info">正文</div>',
            "B站",
        ),
    ]:
        p.goto("https://" + url + "?token=secret")
        r = p.evaluate("(" + code + ")()")[0]
        assert (
            r["content"] == "正文" and r["source"] == name and "secret" not in r["url"]
        )
    browser.close()
    server.shutdown()
print("Tracker passed")
