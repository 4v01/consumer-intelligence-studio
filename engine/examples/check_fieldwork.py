"""Validate the Advanced tab on synthetic cards and visible comment fixtures."""

import json
import shutil
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from workspace import ROOT, serve, open_db, intake


def check(folder, server):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 1350, "height": 1000})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        db = open_db(folder)
        for xhs in [True, False]:
            url = (
                "https://www.xiaohongshu.com/explore/" + "2" * 24
                if xhs
                else "https://www.douyin.com/video/" + "3" * 19
            )
            page.route(
                url,
                lambda route: route.fulfill(
                    content_type="text/html; charset=utf-8",
                    body="""
            <div data-comment-id="first"><span class="content comment-content">工费贵</span><span data-like-count>1,287</span><time>2025年5月16日 17:00</time></div>
            <div data-comment-id="reply" data-parent-id="first"><span class="content comment-content">现在有折扣，价格合适了</span><time>2025-05-20 19:00</time></div>
            <div data-comment-id="third"><span class="content comment-content">未判断</span><span data-like-count>1.2万</span><time>昨天</time></div>""",
                ),
            )
            page.goto(url)
            page.add_script_tag(path=str(ROOT / "examples/collector/comments.js"))
            fixture = page.evaluate("readThread()")
            assert [r["likes"] for r in fixture["rows"]] == [1287, None, None]
            assert len(fixture["rows"]) == 3 and fixture["rows"][1]["parent"] == "first"
            assert fixture["rows"][2]["published"] == ""
            intake.collect(
                db,
                dict(
                    mode="browser",
                    name="模拟场景 · 节日促销",
                    keyword="模拟",
                    rows=[dict(url=url, content="工费贵", pub_time="2025-05-15")],
                ),
                None,
            )
        db.close()
        page.route("**/quote?*", lambda r: r.fulfill(json={"offline": True}))
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.locator("nav button").nth(2).click()
        page.locator("#advanced summary").click()
        page.get_by_text("评论风向", exact=True).click()
        page.locator("#thread input[type=file]").set_input_files(
            dict(
                name="comments.json",
                mimeType="application/json",
                buffer=json.dumps(fixture).encode(),
            )
        )
        page.locator("#s0").select_option("-1")
        page.locator("#s1").select_option("1")
        assert not page.locator("#c2").is_checked()
        page.get_by_text("保存所选评论").click()
        page.get_by_text("新增快照 2", exact=False).wait_for()
        page.locator("#eventTime").fill("2025-05-20T00:00")
        page.get_by_text("对比前后").click()
        page.locator("#trend h2").wait_for()
        assert "100.0" in page.inner_text("#trend")
        page.evaluate("document.getElementById('toast').hidden=true")
        page.locator("#advanced").evaluate("e=>e.scrollIntoView()")
        out = ROOT / "build/acceptance"
        out.mkdir(parents=True, exist_ok=True)
        page.locator("#advanced").screenshot(path=str(out / "timeline.png"))
        page.get_by_text("SQL 快查", exact=True).click()
        for i in range(4):
            page.evaluate(f"preset({i});")
            page.get_by_text("运行查询").click()
            page.locator("#result table").wait_for()
            if i == 1:
                page.locator("#advanced").screenshot(path=str(out / "sql.png"))
        page.fill("#sqlText", "DELETE FROM item")
        page.get_by_text("运行查询").click()
        page.locator("#result").get_by_text("仅允许", exact=False).wait_for()
        page.get_by_text("采集核对", exact=True).first.click()
        audit = browser.new_page()
        audit.goto(f"http://127.0.0.1:{server.server_port}/trial")
        raw = dict(
            schema="studio.capture.1",
            platform="抖音",
            captured_at=fixture["captured_at"],
            diag=dict(empty_text=0, unique_ids=1),
            rows=[
                dict(url=url, content="模拟样本 · 黄金首饰工费", pub_time="2025-05-15")
            ],
        )
        audit.locator("#upload").set_input_files(
            dict(
                name="mock.json",
                mimeType="application/json",
                buffer=json.dumps(raw).encode(),
            )
        )
        audit.fill("#term", "模拟 · 工费")
        audit.get_by_label("1 relevance").select_option("yes")
        audit.get_by_label("1 content").select_option("yes")
        with audit.expect_download() as dl:
            audit.click("#save")
        file = folder / "mock.json"
        dl.value.save_as(file)
        page.locator("#audit input").set_input_files(file)
        page.locator("#auditLog").get_by_text("模拟 · 工费").wait_for()
        page.locator("#advanced").screenshot(path=str(out / "trial.png"))
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            check(Path(tmp), server)
        finally:
            server.shutdown()
    print("Advanced tab passed")
