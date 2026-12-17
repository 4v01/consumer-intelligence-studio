"""Run the source review panel on synthetic cards and save a public UI snapshot."""

from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import threading

from playwright.sync_api import sync_playwright
from workspace import serve, open_db, intake, ROOT

with TemporaryDirectory() as folder, serve(
    Path(folder), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    db = open_db(Path(folder))
    cards = [
        ("品牌同名", "本季新品展示，欢迎到店试戴"),
        ("疑似门店销售", "星星吊坠到货了，欢迎咨询"),
        ("未见账号线索", "想问一下有没有折扣？"),
        ("未见账号线索", "买了第一条金链，戴起来很轻。 #SOINLOVE七夕"),
    ]
    rows = [
        dict(
            url=f"https://www.xiaohongshu.com/explore/{i:024x}",
            account_signal=a,
            date_raw="10-20",
            body=b,
            content=b,
            pub_time="",
        )
        for i, (a, b) in enumerate(cards)
    ]
    intake.collect(
        db,
        dict(name="来源核对 · 模拟样本", mode="browser", rows=rows, allow_undated=True),
        None,
    )
    db.close()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    tab = browser.new_page(viewport={"width": 1240, "height": 1150})
    tab.set_default_timeout(5000)
    tab.route("**/quote?*", lambda r: r.fulfill(json={"offline": True}))
    tab.goto(f"http://127.0.0.1:{server.server_port}/")
    tab.locator("#list button").filter(has_text="人工复核").first.click()
    tab.get_by_text("账号隔离 2 条", exact=False).first.wait_for()
    tab.locator("dialog button").filter(has_text="疑似门店销售").click()
    assert tab.locator("input[value=exclude]").is_checked()
    assert "欢迎咨询" in tab.inner_text("#quote")
    out = ROOT / "build" / "source-review.png"
    out.parent.mkdir(exist_ok=True)
    tab.locator("dialog").screenshot(path=str(out))
    browser.close()
    server.shutdown()
print("Source audit UI passed")
