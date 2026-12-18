"""Smoke test the Studio UI and a second Chromium with offline platform fixtures."""

from pathlib import Path
import shutil, threading
from tempfile import TemporaryDirectory
from contextlib import closing
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import guided
from workspace import serve, open_db, ROOT

out = ROOT / "build"
out.mkdir(exist_ok=True)
closed = []
starts = []


def launch(pw, profile):
    # Block fallback traffic, including service workers in a reused profile.
    opts = dict(
        executable_path=shutil.which("chromium"),
        args=["--host-resolver-rules=MAP * ~NOTFOUND", "--no-proxy-server"],
    )
    if profile:
        ctx = pw.chromium.launch_persistent_context(
            str(profile), service_workers="block", **opts
        )
    else:
        browser = pw.chromium.launch(**opts)
        ctx = browser.new_context(service_workers="block")
    ctx.on("close", lambda *_: closed.append(True))

    def fixture(route):
        url = route.request.url
        red = "xiaohongshu" in url
        key = "a" * 24 if red else "1234567890123456789"
        path = ("/explore/" if red else "/video/") + key
        starts.append(url)
        card = f'<article><a href="{path}?tracking=secret"><h2>七夕 · 测试</h2></a></article>'
        if path in url:
            card = '<div data-comment-id="c1"><div class="content comment-content">好看</div><span data-like-count>31</span></div>'
        ready = (
            '<header><a href="/user/profile/test">个人中心</a></header>'
            if red
            else '<div data-e2e="user-avatar">个人中心</div>'
        )
        html = '<div class="login-modal">扫码登录</div>'
        if "block" in url:
            html = "<title>安全验证</title>" + card
        elif "manual" in url:
            html = card
        elif "pause" not in url:
            html += f"<script>setTimeout(()=>document.body.innerHTML='{ready+card}',1300)</script>"
        route.fulfill(content_type="text/html; charset=utf-8", body=html)

    ctx.route("**/*", fixture)
    ctx.set_offline(True)
    return ctx


with TemporaryDirectory() as tmp, patch.object(guided, "launch", launch), serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1360, "height": 1000})
    p.set_default_timeout(18000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.route("**/quote?*", lambda r: r.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")
    p.get_by_text("采集", exact=True).first.click()
    p.wait_for_selector("#guideStart:enabled")
    p.screenshot(path=out / "guided.png")

    def run(text):
        p.click("#guideStart")
        try:
            p.wait_for_function(
                "s=>document.querySelector('#guideStatus').innerText.includes(s)",
                arg=text,
            )
        except Exception:
            print(
                server.guided.control({}),
                starts,
                errors,
                p.inner_text("#guideStatus"),
                flush=True,
            )
            raise

    run("采集完成")
    assert len(closed) == 2 and len(starts) == 2
    assert p.locator("#guideLinks button").count() == 2
    p.check("#guideKeep")
    p.select_option("#guideMode", "post")
    p.fill(
        "#guideUrl", "https://www.xiaohongshu.com/explore/" + "a" * 24 + "?extra=abc"
    )
    p.click("#guideStart")
    p.locator("#guideLinks").get_by_text("1 条新评论快照", exact=False).wait_for()
    assert len(closed) == 3 and "extra" not in starts[-1]
    p.select_option("#guideMode", "search")
    p.fill("#guideTerm", "block")
    run("安全验证")
    p.fill("#guideTerm", "pause")
    run("请在官网完成登录")
    p.click("#guideStop")
    p.locator("#guideStatus").get_by_text("已停止", exact=False).wait_for()
    assert len(closed) == 5
    p.fill("#guideTerm", "manual")
    p.uncheck("#guideSearch [value=抖音]")
    p.click("#guideStart")
    p.click("#guideNext")
    p.locator("#guideStatus").get_by_text("采集完成", exact=False).wait_for()
    assert len(closed) == 6
    assert not errors, errors
    with closing(open_db(Path(tmp))) as db:
        assert db.execute("select count(*) from sample").fetchone()[0] >= 2
        assert db.execute("select likes from pulse_member").fetchone() == (31,)
        assert "secret" not in str(db.execute("select url from observation").fetchall())
    browser.close()
    server.shutdown()
print("Guided passed")
