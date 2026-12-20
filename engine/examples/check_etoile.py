"""Exercise the optional navigation dialog in a disposable browser profile."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import threading

from playwright.sync_api import sync_playwright, expect
from workspace import serve, ROOT

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"),
        args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
    )
    p = browser.new_page(viewport={"width": 1260, "height": 830})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: print(m.text[:230]) if m.type == "error" else None)
    p.set_default_timeout(10000)
    expect.set_options(timeout=15000)
    p.route("**/quote?*", lambda r: r.fulfill(json={"offline": True}))
    url = f"http://127.0.0.1:{server.server_port}"
    p.clock.install(time="2026-04-17T12:00:00Z")
    p.goto(url)
    p.evaluate("() => {crypto.getRandomValues = a => {a[0]=2;a[1]=13;return a}}")
    p.locator(".rail").screenshot(path=out / "rail.png")
    p.click(".petiteEtoile")
    expect(p.locator(".pick")).to_have_count(3)
    expect(p.locator(".tableau canvas")).to_have_count(2)
    p.locator(".clair").screenshot(path=out / "stars.png")
    p.locator(".pick").nth(1).click()
    expect(p.locator("#clairTitle")).to_have_text("节制")
    p.locator(".clair").screenshot(path=out / "reveal.png")
    expect(p.locator(".sign")).to_contain_text("正位")
    expect(p.locator(".sign")).to_contain_text("塞纳河双岸")
    p.click(".edition")
    expect(p.locator(".sign")).to_contain_text("Claude Monet")
    expect(p.locator("#clairTitle")).to_have_text("节制")
    p.click(".edition")
    expect(p.locator(".sign")).to_contain_text("塞纳河双岸")
    p.get_by_role("button", name="时间之河").click()
    p.locator(".pick").nth(1).click()
    expect(p.locator(".positions button")).to_have_count(3)
    p.locator(".positions button").nth(1).click()
    expect(p.locator(".sign")).to_contain_text("现在  ·  逆位")
    hand = p.locator(".positions").text_content()
    p.locator(".clair").screenshot(path=out / "spread.png")
    p.get_by_role("button", name="每日一签").click()
    expect(p.locator("#clairTitle")).to_have_text("节制")
    p.keyboard.press("Escape")
    p.goto(url + "/lab")
    p.set_viewport_size({"width": 375, "height": 780})
    p.click(".petiteEtoile")
    expect(p.locator("#clairTitle")).to_have_text("节制")
    p.screenshot(path=out / "small.png")
    p.get_by_role("button", name="时间之河").click()
    expect(p.locator(".positions")).to_have_text(hand.replace("\n", ""))
    assert p.locator(".clair").evaluate("b=>b.scrollWidth<=b.clientWidth")
    p.locator(".clair").screenshot(path=out / "spread-small.png")
    p.click(".auRevoir")
    p.clock.fast_forward(86400000)
    p.emulate_media(reduced_motion="reduce")
    p.click(".petiteEtoile")
    expect(p.locator(".paper")).to_have_count(3)
    p.locator(".pick").first.press("Enter")
    expect(p.locator(".tableau.read .paper")).to_have_count(1)
    p.click(".auRevoir")
    p.emulate_media(reduced_motion="no-preference")
    p.clock.fast_forward(86400000)
    p.evaluate("""() => {
        const get = HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
            return kind === "webgl2" ? null : get.call(this, kind, ...args);
        };
    }""")
    p.click(".petiteEtoile")
    expect(p.locator(".paper")).to_have_count(3)
    p.locator(".pick").last.click()
    expect(p.locator(".tableau.read .paper")).to_have_count(1)
    p.get_by_role("button", name="花园小径").click()
    p.locator(".pick").first.press("Enter")
    expect(p.locator(".laid .paper")).to_have_count(3)
    p.locator(".inspect").last.click()
    expect(p.locator(".sign")).to_contain_text("建议")
    assert not errors, errors
    browser.close()
    server.shutdown()
