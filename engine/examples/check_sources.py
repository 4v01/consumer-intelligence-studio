"""Exercise source inventory using synthetic projects only."""

from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
import shutil, threading, json
from playwright.sync_api import sync_playwright
from workspace import ROOT, SAMPLES, serve, open_db, feeds, upload

out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    with closing(open_db(Path(tmp))) as db:
        upload(db, {"demo": True})
        raw = feeds.parse(
            (SAMPLES / "campaign-demo.jsonl").read_bytes(), dict(format="jsonl")
        )
        for i, r in enumerate(raw):
            if r["source"] == "样例社区":
                r["source"] = "小红书" if int(r["pub_time"][8:10]) % 2 else "抖音"
        raw.append(dict(source="Bilibili", content="模拟数据", external_id="X002"))
        feeds.ingest_rows(
            db, "七夕星愿系列 · 模拟调研", raw, {k: k for r in raw for k in r}
        )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(
        viewport={"width": 1440, "height": 1060}, reduced_motion="reduce"
    )
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.set_default_timeout(4500)
    page.route("**/quote?*", lambda r: r.fulfill(json=dict(offline=True)))
    page.goto(f"http://127.0.0.1:{server.server_port}/")
    page.locator("#list article").first.wait_for()
    page.screenshot(path=str(out / "home20.png"))
    page.get_by_role("button", name="来源中心").click()
    page.locator("#channelRows tbody").wait_for()
    assert page.locator("#channelRows tbody tr").count() == 11
    page.screenshot(path=str(out / "sources20.png"), full_page=True)
    page.select_option("#sourceFilter", label="本机 Crawler")
    assert page.locator("#channelRows tbody tr").count() == 5
    page.select_option("#sourceFilter", label="时间缺失")
    assert "B站" in page.inner_text("#channelRows")
    with page.expect_download() as d:
        page.click("#sourceExport")
    assert "Bilibili" in d.value.path().read_text()
    page.locator("#channelRows button[data-source]").first.click()
    page.click("#sourceUpload")
    page.keyboard.press("Escape")
    with page.expect_response("**/coverage?*"):
        page.select_option("#sourceProject", label="七夕星愿系列 · 模拟调研")
    page.wait_for_function("document.querySelector('#sourceFilter').selectedIndex===0")
    page.select_option("#sourceFilter", label="已有数据")
    assert page.locator("#channelRows tbody tr").count() == 4
    for w in [1024, 768, 390, 320]:
        page.set_viewport_size({"width": w, "height": 870})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
    page.get_by_role("button", name="工作台").click()
    page.set_viewport_size({"width": 390, "height": 844})
    page.screenshot(path=str(out / "mobile20.png"))
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.get_by_role("link", name="后台采集").click()
    page.locator("#jobs").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    (Path(tmp) / "inbox" / "invalid.csv").write_text("foo,bar\n1,2")
    page.click("#run")
    page.locator("#failures").get_by_text("invalid.csv").wait_for()
    assert not errs, errs
    browser.close()
    server.shutdown()
print("Sources UI passed")
