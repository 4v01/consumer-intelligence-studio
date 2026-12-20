"""Offline browser check for the actual worksheet-to-hypothesis workflow."""

from pathlib import Path
from threading import Thread
from tempfile import TemporaryDirectory
import shutil
from unittest.mock import patch
import xlsxwriter
from playwright.sync_api import sync_playwright
from workspace import serve, ROOT
from consumer_intelligence import signals

with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as srv, sync_playwright() as pw:
    Thread(target=srv.serve_forever, daemon=True).start()
    f = Path(tmp) / "quarter.xlsx"
    with xlsxwriter.Workbook(f) as book:
        for i in range(2):
            sh = book.add_worksheet(f"平台{i}")
            sh.write_row(0, 0, ["平台", "原帖ID", "评论ID", "正文", "情感"])
            sh.write_row(1, 0, ["模拟", str(i), "a", "金价上涨", -1])
        book.add_worksheet("隐藏").hide()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1440, "height": 970})
    p.set_default_timeout(12000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    p.goto(f"http://127.0.0.1:{srv.server_port}/")
    p.get_by_text("＋ 新建研究 / 导入").click()
    p.fill("#name", "黄金 · 合成样本")
    p.locator("#drop input").set_input_files(f)
    p.wait_for_selector("#publish")
    assert p.locator("[data-sheet]:checked").count() == 2
    p.click("#publish")
    p.wait_for_selector("#list .row")
    p.click("#radar summary")
    with patch.object(
        signals,
        "markets",
        return_value=[
            dict(
                title="模拟 · 金价是否继续上涨？",
                detail="是 54% · 否 46%",
                rules="合成示例",
                url="https://example.org/",
            )
        ],
    ):
        p.click("#gamma")
        p.click("[data-idea]")
    p.select_option("[data-move]", "2")
    p.click("[data-edit]")
    p.select_option("#bcsample_id", "1")
    p.fill("#bcnote", "对照上周，核对工费和价格敏感评论")
    p.click("#saveCard")
    p.locator("#modal").wait_for(state="hidden")
    p.reload()
    p.locator("#radar").evaluate("el=>el.open=true")
    p.wait_for_selector("[data-move]")
    assert p.input_value("[data-move]") == "2"
    assert "批次 #1" in p.inner_text(".lanes")
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    p.wait_for_timeout(450)
    p.locator("#radar").screenshot(path=out / "radar.png")
    assert not errors, errors
    browser.close()
    srv.shutdown()
