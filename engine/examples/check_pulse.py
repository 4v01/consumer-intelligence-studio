"""Local browser fixture for comment cohorts and tool navigation."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json, threading, shutil, zipfile
from playwright.sync_api import expect, sync_playwright
from workspace import serve, ROOT, open_db, monitor

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    db = open_db(Path(tmp))
    path = Path(tmp) / "inbox" / "七夕礼赠 · 模拟__评论.json"
    for i in range(5):
        records = [
            ("折扣前买贵了", -1, 48 + i),
            ("门店可以补差价吗", 0, 12 + i),
            ("工费偏高", -1, 32 + i),
            ("这条叠戴很好看", 1, 14 + i * 18),
            ("售后给补差了", 1, 62),
            ("送朋友很喜欢", 1, 61),
            ("活动力度不错", 1, 60),
            ("有同款耳钉吗", 0, 49),
        ]
        rows = [
            dict(comment_id="c" + str(j), content=t, sentiment=s, likes=n, published="")
            for j, (t, s, n) in enumerate(records[: 4 + i])
            if not (i == 4 and j == 2)
        ]
        path.write_text(
            json.dumps(
                dict(
                    schema="studio.comments.1",
                    url="https://www.xiaohongshu.com/explore/" + "a" * 24,
                    captured_at=f"2026-08-{10+i}T09:30:00+08:00",
                    rows=rows,
                )
            )
        )
        assert "新增 1" in monitor.scan(db, Path(tmp))
    path = Path(tmp) / "inbox" / "A · 活动模拟__评论.json"
    samples = []
    phrases = [
        "活动前买贵了",
        "工费超预算",
        "链子太细",
        "柜台没有现货",
        "线上能补差吗",
        "有同款手链吗",
        "叠戴很合适",
        "很适合送朋友",
        "领券后便宜不少",
        "补差成功",
        "配礼盒很漂亮",
        "门店服务不错",
    ]
    for i in range(12):
        rows = [
            dict(
                comment_id=f"p{j}",
                content=("联系我领券" if j >= 12 else phrases[j]),
                sentiment=(1 if j >= 6 else -1 if j < 4 else 0),
                likes=(15 - j) * 2 + i * (1 + (j * 5) % 8),
                published="",
            )
            for j in range((8 + i % 2) if i < 6 else (14 + i % 3))
            if not (i >= 8 and j in (1, 8)) and not (i == 11 and j == 13)
        ]
        path.write_text(
            json.dumps(
                dict(
                    schema="studio.comments.1",
                    url="https://www.xiaohongshu.com/explore/" + "b" * 24,
                    captured_at=f"2026-08-{10+i}T09:30:00+08:00",
                    rows=rows,
                )
            )
        )
        assert "新增 1" in monitor.scan(db, Path(tmp))
        samples.append(path.read_bytes())
    with zipfile.ZipFile(out / "pulse-demo.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for i, raw in enumerate(samples):
            z.writestr(f"七夕评论模拟__{i+1:02}.json", raw)
    db.close()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1440, "height": 1080})
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**/quote?*", lambda r: r.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")

    def jump(q):
        p.keyboard.press("Control+k")
        p.fill(".jumpBox input", q)
        p.keyboard.press("Enter")

    jump("高风")
    p.select_option("#pulseA", index=0)
    p.click("#pulseRun")
    p.locator("#pulseResult .quarterStrip").get_by_text("4 → 7").first.wait_for()
    p.locator("#advanced").evaluate("e=>e.scrollIntoView()")
    p.screenshot(path=out / "pulse.png")
    p.select_option('[aria-label="复核 c3"]', "-1")
    p.wait_for_function(
        "document.querySelector('#pulseResult').innerText.includes('14.3')"
    )
    p.get_by_role("button", name="项目体检", exact=True).click()
    p.locator("#pulseResult h2").wait_for()
    assert "七夕" in p.locator("#pulseProject").inner_text()
    p.select_option("#pulseProject", "A · 活动模拟")
    p.locator("#studyPlot canvas").wait_for()
    for i in [1, 2, 3, 4]:
        p.click(f'[data-study="{i}"]')
        p.locator("#studyPlot canvas").wait_for()
    p.fill("#studyEvent", "2026-08-16T00:00")
    p.click("#studyGo")
    p.wait_for_function(
        "document.querySelector('#studySummary')?.innerText.includes('事件即时差')"
    )
    p.locator("#pulseResult").evaluate("e=>e.scrollIntoView()")
    p.screenshot(path=out / "event-study.png")
    for key in ("PNG", "CSV"):
        with p.expect_download() as file:
            p.click("#study" + key)
        assert file.value.path().stat().st_size > 200
    p.click("#studyAdd", timeout=4000)
    p.fill("#asmQuestion", "评论区风评是否发生反转")
    p.click("#asmBuild")
    assert p.locator(".assembly nav button").count() == 7, p.locator(
        ".assembly nav"
    ).inner_text()
    p.click("#asmUndo")
    p.click("#asmSave", timeout=4000)
    p.locator(".assembly").wait_for(state="detached", timeout=4000)
    p.click("#studyAdd")
    expect(p.locator(".assembly nav button")).to_have_count(2)
    p.click("#asmClose")
    with p.expect_download() as deck:
        p.click("#studyDeck")
    deck.value.save_as(out / "comments.pptx")
    from pptx import Presentation

    slides = Presentation(out / "comments.pptx").slides
    assert (
        len(slides) == 5 and "事件即时差" in slides[4].notes_slide.notes_text_frame.text
    )
    jump("增瀑")
    p.wait_for_function(
        "document.querySelector('#chartTitle')?.textContent==='增量利润瀑布'"
    )
    p.fill("#findPlot", "回本")
    p.press("#findPlot", "Enter")
    assert "回本" in p.inner_text("#chartTitle")
    p.wait_for_timeout(600)
    p.screenshot(path=out / "tools.png")
    assert not errors, errors
    browser.close()
    server.shutdown()
print("Pulse passed")
