"""Offline acceptance screenshots, synthetic posts and simulated Chrome settings."""

from pathlib import Path
import json, shutil, threading
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from workspace import ROOT, serve, open_db, fieldwork

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    db = open_db(Path(tmp))
    texts = [
        "七夕给女朋友买什么？",
        "SOINLOVE 夏季系列星光耳钉现已上市欢迎到店体验",
        "SOINLOVE 夏季系列星光耳钉现已上市欢迎到店体验",
        "SOINLOVE 扣子很难开",
    ]
    rows = [
        dict(
            url="https://www.xiaohongshu.com/explore/" + str(i) * 24,
            content=t,
            body=t,
            pub_time="2025-07-19",
            author_key=str(i) * 32,
            asset_key="a" * 32 if i in (1, 2) else "",
            account_signal="品牌同名" if i == 1 else "未见账号线索",
            search_seed="七夕送礼",
        )
        for i, t in enumerate(texts)
    ]
    stamp = "2025-07-21T12:00"
    thread = dict(
        schema="studio.comments.1",
        captured_at=stamp,
        url=rows[0]["url"],
        rows=[
            dict(comment_id="demo", published="", content="可以看看 Soin Love 的项链")
        ],
    )
    data = dict(
        schema="studio.capture.2", captured_at=stamp, rows=rows, threads=[thread]
    )
    fieldwork.history(db, dict(name="七夕送礼 · 模拟研究", file=data))
    with db:
        db.execute(
            "UPDATE observation SET original=CASE WHEN revision_id=4 THEN -1 ELSE 1 END WHERE revision_id>1"
        )
    db.close()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 1350, "height": 1060})
    page.set_default_timeout(5500)
    page.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.get_by_text("采集", exact=True).first.click()
    page.click("#manualCapture summary")
    page.fill("#projectName", "七夕送礼 · 模拟研究")
    page.locator("#historyFiles").set_input_files(
        dict(
            name="bundle.json",
            mimeType="application/json",
            buffer=json.dumps(dict(schema="studio.runs.1", runs=[data, data])).encode(),
        )
    )
    page.get_by_text("批量归档全部文件", exact=True).click()
    page.wait_for_function(
        "document.querySelector('#historyResult').textContent.includes('重复 2')"
    )
    page.keyboard.press("Escape")
    page.get_by_text("数据仓库", exact=True).first.click()
    page.locator("#advanced summary").click()
    page.get_by_text("评论搜索与营销分析", exact=True).click()
    page.get_by_text("检索项目", exact=True).click()
    page.get_by_text("仅评论命中", exact=True).first.wait_for()
    page.locator("#advanced").screenshot(path=str(out / "research.png"))
    page.add_init_script(
        """window.chrome={storage:{local:{get:async()=>({})},onChanged:{addListener(){}}},alarms:{get:async()=>null}}"""
    )
    for name in ["watch.html", "watch-core.js", "watch.js"]:
        page.route(
            "**/" + name,
            lambda route: route.fulfill(
                path=ROOT / "examples/collector" / route.request.url.split("/")[-1]
            ),
        )
    page.goto(f"http://127.0.0.1:{server.server_port}/watch.html")
    page.get_by_text("定时未启用", exact=True).wait_for()
    page.screenshot(path=str(out / "watch.png"), full_page=True)
    browser.close()
    server.shutdown()
print("Project insight and schedule screens OK")
