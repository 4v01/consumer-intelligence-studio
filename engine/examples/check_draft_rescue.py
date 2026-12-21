"""Exercise save races and offline recovery with two tabs in one browser profile."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import threading
from playwright.sync_api import expect, sync_playwright
from workspace import SAMPLES, open_db, serve, wh

with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    with closing(open_db(Path(tmp))) as db:
        wh.ingest(db, "练习", SAMPLES / "soinlove_demo.csv")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    context = browser.new_context()
    context.set_default_timeout(8000)
    url = f"http://127.0.0.1:{server.server_port}"
    errors = []

    def tab():
        p = context.new_page()
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(url + "/lab#charts")
        p.wait_for_selector("#pin:enabled")
        return p

    p = tab()
    writes = []
    assets = []

    def count(req):
        if req.url == url + "/draft-assets":
            assets.append(req.post_data_json["id"])
        if req.url == url + "/draft" and "body" in req.post_data_json:
            writes.append(req.post_data)

    p.on("request", count)
    p.click("#pin")
    p.evaluate("for(let i=0;i<20;i++){inputs[0]++; saveDraft()}")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v1")
    assert len(writes) == len(assets) == 1 and "base64" not in writes[0]
    p.evaluate("inputs[0]=2026;saveDraft()")
    p.click("#saveNow")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v2")
    assert len(assets) == 1 and len(writes) == 2

    def offline(route):
        if "body" in route.request.post_data_json:
            route.abort()
        else:
            route.continue_()

    p.route("**/draft", offline)
    p.evaluate("inputs[0]=3030;saveDraft()")
    expect(p.locator("#saveNow")).to_have_text("未保存（本地已暂存）")
    p.reload()
    p.get_by_text("恢复未保存草稿", exact=True).click()
    p.wait_for_selector("#pin:enabled")
    assert p.evaluate("inputs[0]") == 3030
    p.unroute("**/draft", offline)
    p.click("#saveNow")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v3")
    p.reload()
    p.wait_for_selector("#pin:enabled")
    assert p.evaluate("inputs[0]") == 3030
    p.click("#assemble")
    p.fill("#asmTitle", "只存在于组装弹窗")
    expect(p.locator(".assembly footer small")).to_contain_text("本地已暂存")
    p.reload()
    p.get_by_text("恢复未保存草稿", exact=True).click()
    expect(p.locator("#tray")).to_contain_text("只存在于组装弹窗")
    p.click("#saveNow")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v4")
    other = tab()
    p.evaluate("inputs[0]=4040;saveDraft()")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v5")
    other.evaluate("inputs[0]=5050;saveDraft()")
    other.click("#saveNow")
    expect(other.locator(".saveChoice")).to_contain_text("v5")
    with other.expect_download() as backup:
        other.get_by_text("先导出本页备份", exact=True).click()
    assert json.loads(backup.value.path().read_bytes())["body"]["inputs"][0] == 5050
    other.get_by_text("刷新加载最新", exact=True).click()
    expect(other.locator("#saveNow")).to_have_text("已恢复 · v5")
    assert other.evaluate("inputs[0]") == 4040
    # Block IndexedDB without affecting the backend.
    other.add_init_script("Object.defineProperty(window,'indexedDB',{value:null})")
    other.reload()
    other.wait_for_selector("#pin:enabled")
    other.evaluate("inputs[0]=6060;saveDraft()")
    expect(other.locator("#saveNow")).to_have_text("已保存 · v6")
    # Delay one acknowledgement until the user has made another change.
    p.bring_to_front()
    p.reload()
    p.wait_for_selector("#pin:enabled")
    p.evaluate("""() => {
      const original=window.fetch;
      window.fetch=async (...args)=>{
        const r=await original(...args);
        if(args[0]==='/draft' && !window.releaseWrite){
          await new Promise(resolve=>window.releaseWrite=resolve);
        }
        return r;
      };
      inputs[0]=7070;saveDraft();flushDraft();
    }""")
    p.wait_for_function("!!window.releaseWrite")
    p.evaluate("inputs[0]=8080;saveDraft();releaseWrite()")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v8")
    p.reload()
    p.wait_for_selector("#pin:enabled")
    assert p.evaluate("inputs[0]") == 8080
    # Refresh after local assembly edits but before /draft reaches SQLite.
    stalled = []

    def stall(route):
        if "body" in route.request.post_data_json:
            stalled.append(route)
        else:
            route.continue_()

    p.route("**/draft", stall)
    p.click("#assemble")
    p.click("#asmCopy")
    p.fill("#asmTitle", "中断时的标题")
    expect(p.locator(".assembly footer small")).to_contain_text("本地已暂存")
    with p.expect_request(lambda r: r.url == url + "/draft"):
        p.click("#asmSave")
    p.reload()
    p.get_by_text("恢复未保存草稿", exact=True).click()
    expect(p.locator("#tray")).to_contain_text("中断时的标题")
    p.unroute("**/draft", stall)
    p.click("#saveNow")
    expect(p.locator("#saveNow")).to_have_text("已保存 · v9")
    assert not errors, errors
    browser.close()
    server.shutdown()
print("Rescue and concurrency passed")
