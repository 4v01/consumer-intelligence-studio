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
    errors = []
    p.on("pageerror", lambda e: print(str(e), flush=True) or errors.append(str(e)))
    p.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")
    p.wait_for_timeout(450)
    p.screenshot(path=str(out / "landing.png"))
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
    p.get_by_text("预警与来源", exact=True).click()
    assert "触发 2 天" in p.inner_text("#alarms")
    p.get_by_text("图表与报告", exact=True).click()
    p.locator("#viz svg").wait_for()
    p.click("#demoSurvey")
    p.get_by_text("品牌机会象限", exact=True).first.wait_for()
    print("chart list", p.locator("#chartList button").all_text_contents(), flush=True)
    for b in p.locator("#chartList button").all():
        b.click()
        p.wait_for_function("document.querySelector('#viz svg path')!==null")
        if b.inner_text() in ("品牌机会象限", "情感混合堆积与负面率", "累计净情感变化"):
            p.wait_for_timeout(540)
            p.locator("#viz").screenshot(path=str(out / (b.inner_text() + ".png")))
        if b.inner_text() == "品牌机会象限":
            p.fill("#slideHeadline", "月桂认知领先，考虑率仍有提升空间")
            p.select_option("#pptMode", "xy")
            with p.expect_download() as bubble:
                p.click("#singlePpt")
            bubble.value.save_as(out / "bubble.pptx")
            p.select_option("#pptMode", "graphics")
            p.evaluate("document.activeElement.blur();window.scrollTo(0,0)")
            p.screenshot(path=str(out / "quadrant.png"))
        headline = {
            "品牌认知层级": "月桂的提示认知率达 87%，第一提及率为 20%",
            "认知跨期追踪": "四个季度里，月桂的三项认知指标均上升 3 个百分点",
            "多品牌购买漏斗": "星砂的考虑率为 55%，高于其他四个品牌",
            "不考虑原因排行": "款式不合适是月桂未进入考虑名单的首要原因",
            "声量与营销筛选": "活动后七天提及量从 18 增至 50 条，其中 48 条通过严格筛选",
            "来源筛选桑基图": "68 条提及中有 2 条需核对营销来源",
            "情感结构分解": "后期 48 条严格样本中仅 12 条已判，暂不推断整体情绪",
            "增量利润瀑布": "按 60% 增量占比试算，投放净贡献为 16,656 元",
            "A/B 转化率区间": "B 组转化率比 A 组高 2 个百分点，差异区间仍包含零",
            "复购与获客回本": "若月留存率保持 70%，预计第 5 个月覆盖获客成本",
        }.get(b.inner_text())
        if headline:
            p.fill("#slideHeadline", headline)
        p.click("#pin")
        assert not errors, (b.inner_text(), errors)
        if b.inner_text() == "来源筛选桑基图":
            p.wait_for_timeout(550)
            p.screenshot(path=str(out / "charts.png"))
            with p.expect_download() as one:
                p.click("#singlePpt")
            one.value.save_as(out / "flow.pptx")
            for kind in ["svg", "png", "csv"]:
                with p.expect_download() as d:
                    p.click("#" + kind)
                d.value.save_as(out / ("flow." + kind))
    with p.expect_download() as d:
        p.click("#ppt")
    d.value.save_as(out / "sample.pptx")
    from pptx import Presentation

    deck = Presentation(out / "sample.pptx")
    assert len(deck.slides) == p.locator("#chartList button").count() >= 26
    assert "第一提及" in deck.slides[0].notes_slide.notes_text_frame.text
    assert len(Presentation(out / "flow.pptx").slides) == 1
    assert any(x.has_chart for x in Presentation(out / "bubble.pptx").slides[0].shapes)
    assert all(
        not any(x.shape_type == 13 for x in slide.shapes) for slide in deck.slides
    )
    assert p.evaluate("carton.every(c=>c.native || c.graphics?.length)")
    with p.expect_download() as xy:
        p.evaluate(
            """async()=>exportChartPages(carton.filter(c=>c.xy).map(c=>({...c,useXY:true})), "coordinates.pptx")"""
        )
    xy.value.save_as(out / "coordinates.pptx")
    xy_deck = Presentation(out / "coordinates.pptx")
    assert len(xy_deck.slides) >= 3
    assert all(any(x.has_chart for x in slide.shapes) for slide in xy_deck.slides)
    p.get_by_text("星愿预测局", exact=True).first.click()
    p.fill("#chance", "67")
    p.wait_for_timeout(425)
    p.screenshot(path=str(out / "game.png"))
    for i in range(5):
        p.click("#draw")
        p.locator(".draw").wait_for()
        p.click("#draw")
    p.click("#again")
    p.set_viewport_size({"width": 390, "height": 844})
    p.emulate_media(reduced_motion="reduce")
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    p.get_by_text("图表与报告", exact=True).click()
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    browser.close()
    server.shutdown()
print("Atelier passed")
