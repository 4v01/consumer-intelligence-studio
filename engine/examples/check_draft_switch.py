"""A failed autosave must not silently discard the current project on switch."""

from contextlib import closing
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import threading

from playwright.sync_api import expect, sync_playwright
from workspace import SAMPLES, open_db, serve, wh


with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server, sync_playwright() as pw:
    with closing(open_db(Path(tmp))) as db:
        for name in ["甲", "乙"]:
            wh.ingest(db, name, SAMPLES / "soinlove_demo.csv")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page()
    page.set_default_timeout(12000)
    page.goto(f"http://127.0.0.1:{server.server_port}/lab#charts")
    page.wait_for_selector("#pin:enabled")
    initial = page.input_value("#sid")
    other = "2" if initial == "1" else "1"

    def fail_write(route):
        if "body" in route.request.post_data_json:
            route.fulfill(status=400, json={"error": "模拟保存冲突"})
        else:
            route.continue_()

    page.route("**/draft", fail_write)
    page.click("#pin")
    expect(page.locator("#draftState")).to_contain_text("未保存")
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.select_option("#sid", other)
    expect(page.locator("#error")).to_contain_text("已保留当前项目")
    expect(page.locator("#sid")).to_have_value(initial)
    page.locator("#labNav button").nth(5).click()
    expect(page.locator("#tray > span")).to_have_count(1)
    page.unroute("**/draft", fail_write)
    page.click("#pin")
    expect(page.locator("#draftState")).to_contain_text("已保存")
    page.select_option("#sid", other)
    page.wait_for_function("draft?.project === +document.querySelector('#sid').value")
    page.locator("#labNav button").nth(5).click()
    expect(page.locator("#tray > span")).to_have_count(0)
    page.select_option("#sid", initial)
    page.wait_for_function("draft?.project === +document.querySelector('#sid').value")
    page.locator("#labNav button").nth(5).click()
    expect(page.locator("#tray > span")).to_have_count(2)
    browser.close()
    server.shutdown()
print("Draft recovery passed")
