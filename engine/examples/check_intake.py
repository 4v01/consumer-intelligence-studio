"""Two simulated public search pages, the real historical workbook, and review delivery."""

import json
import shutil
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from pptx import Presentation
from workspace import serve, ROOT


def exercise(folder, server, out):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        tab = browser.new_page(viewport={"width": 1360, "height": 980})
        tab.set_default_timeout(10000)
        errors = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        cards = []
        for domain, body in [
            (
                "www.xiaohongshu.com",
                '<section class="note-item"><a href="/explore/aaaa1111bbbb2222cccc3333?ignored=1"><span class="title">SOINLOVE 这条小金链好看，叠戴也很舒服。</span></a><time>2025-03-18</time></section>',
            ),
            (
                "www.douyin.com",
                '<li><a href="/video/1234567890123456789"><h2>SOINLOVE 这款工费太贵了。</h2></a><time>2025年3月19日</time></li>',
            ),
        ]:
            url = "https://" + domain + "/fixture"
            tab.route(
                url,
                lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=body),
            )
            tab.goto(url)
            tab.add_script_tag(path=str(ROOT / "examples/collector/read.js"))
            result = tab.evaluate("readCards()")
            assert len(result["rows"]) == 1 and "?" not in result["rows"][0]["url"]
            cards.extend(result["rows"])
            tab.evaluate("document.title='验证码中间页'")
            assert "error" in tab.evaluate("readCards()")
        assert [r["pub_time"] for r in cards] == ["2025-03-18", "2025-03-19"]
        source = folder / "demo.json"
        source.write_text(json.dumps(dict(schema="studio.capture.1", rows=cards)))
        tab.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
        tab.goto(f"http://127.0.0.1:{server.server_port}/")

        def click(text):
            tab.get_by_text(text, exact=True).first.click()

        def snap(name):
            tab.evaluate("document.getElementById('toast').hidden=true")
            tab.screenshot(path=str(out / (name + ".png")), animations="disabled")

        click("采集")
        tab.click("#manualCapture summary")
        click("回放 421 条历史记录")
        tab.get_by_text("421 → 421").wait_for()
        assert "106" in tab.inner_text("#assets") and "315" in tab.inner_text("#assets")
        snap("warehouse")
        click("采集")
        tab.click("#manualCapture summary")
        tab.fill("#projectName", "SOINLOVE · 双平台模拟验收")
        tab.locator("#form [type=file]").set_input_files(source)
        tab.locator("#pick1").wait_for()
        snap("collect")
        click("将所选作品入库")
        tab.get_by_text("2 → 2").wait_for()
        click("研究项目")
        tab.locator("#list button").filter(has_text="人工复核").first.click()
        tab.fill("#who", "Winnie · 演示")
        tab.check('input[value="1"]')
        tab.fill("#why", "作者直接肯定设计和佩戴舒适度")
        tab.fill("#span", "无此证据")
        click("保存判断并继续")
        tab.locator("#error").get_by_text("正负评价", exact=False).wait_for()
        tab.fill("#span", "叠戴也很舒服")
        click("保存判断并继续")
        tab.locator("#quote").get_by_text("工费", exact=False).wait_for()
        tab.check('input[value="-1"]')
        tab.fill("#why", "对目标款式的工费明确表达不满")
        tab.fill("#span", "工费太贵了")
        snap("review")
        click("保存判断并继续")
        tab.get_by_text("复核 PPTX ↓").wait_for()
        snap("complete")
        with tab.expect_download() as d:
            click("复核 PPTX ↓")
        d.value.save_as(out / "review.pptx")
        assert any(
            "人工复核 #2" in getattr(shape, "text", "")
            for shape in Presentation(out / "review.pptx").slides[0].shapes
        )
        with tab.expect_popup() as popup:
            click("复核看板 ↗")
        dash = popup.value
        dash.wait_for_load_state()
        assert "人工复核 #2" in dash.inner_text("body") and "50.0%" in dash.inner_text(
            "body"
        )
        (out / "dashboard.html").write_bytes(dash.request.get(dash.url).body())
        with dash.expect_response("**/api/analyze?*") as response:
            dash.locator("#runPython").click()
        assert response.value.ok
        dash.close()
        tab.keyboard.press("Escape")
        tab.reload()
        tab.get_by_text("人工复核 #2", exact=False).wait_for()
        tab.set_viewport_size({"width": 390, "height": 844})
        tab.locator("#list button").filter(has_text="人工复核").first.click()
        tab.locator("#quote").wait_for()
        assert tab.evaluate(
            "document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth"
        )
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            exercise(Path(tmp), server, ROOT / "build/acceptance")
        finally:
            server.shutdown()
    print("Collection fixtures, archive and human review passed")
