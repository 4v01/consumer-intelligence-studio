"""End-to-end local home acceptance, no external model or market requests."""

import io
import shutil
import threading
import zipfile
from tempfile import TemporaryDirectory
from pathlib import Path
import pandas as pd
from playwright.sync_api import sync_playwright
from pptx import Presentation
from workspace import serve, csv


def check(folder, server):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(7000)
        page.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
        page.goto(f"http://127.0.0.1:{server.server_port}")
        page.get_by_text("试用 SOINLOVE 样本", exact=False).click()
        page.locator("dialog").wait_for()
        page.keyboard.press("Escape")
        page.get_by_text("＋ 新建研究 / 导入").click()
        page.fill("#name", "试验")
        sample = folder / "test.csv"
        sample.write_text(
            "平台,原帖ID,发布时间,正文\n微博,003,2025-01-01,很好看\n小红书,009,2025-01-02,喜欢\n",
            encoding="utf8",
        )
        page.locator("#drop input").set_input_files(sample)
        page.get_by_text("确认入库").click()
        with page.expect_download() as dl:
            page.get_by_text("下载 ZIP ↓").click()
        with zipfile.ZipFile(dl.value.path()) as z:
            assert b"(04_Example.csv)" in z.read("README.md") and z.read("04_Example.csv")
            data = pd.read_csv(io.BytesIO(z.read("01_Data.csv")))
            assert len(data) == 2 and "external_id" not in data
            output = pd.read_csv(io.BytesIO(z.read("03_Output_Template.csv")))
        for col in ["row_id", "source", "pub_time"]:
            output[col] = data[col]
        output["label"] = "Positive"
        output["positive_quote"] = data.content
        output["reason"] = "认可"
        output["relevance"] = "相关"
        output["sentiment_c"] = "1"
        output["review"] = "0"
        result = folder / "response.csv"
        result.write_bytes(csv(output))
        page.get_by_label("回传 CSV").set_input_files(result)
        page.get_by_text("校验通过", exact=False).wait_for()
        with page.expect_download() as dl:
            page.get_by_text("PPTX ↓").click()
        assert any(
            "GPT 回传 #1" in getattr(shape, "text", "")
            for shape in Presentation(dl.value.path()).slides[0].shapes
        )
        with page.expect_popup() as pop:
            page.get_by_text("看板 ↗").click()
        pop.value.wait_for_load_state()
        assert "小红书" in pop.value.inner_text(
            "body"
        ) and "GPT 回传 #1" in pop.value.inner_text("body")
        with pop.value.expect_response("**/api/analyze?*") as response:
            pop.value.locator("#runPython").click()
        assert response.value.ok, response.value.text()
        pop.value.wait_for_function(
            "sessionView.response?.summary.buzz === 2", timeout=5000
        )
        assert pop.value.evaluate(
            """()=>{Object.freeze(state);validateExchange(sessionView.response);return [sentimentCode("bad"),sentimentCode(""),sentimentCode(null),sentimentCode("-1"),sentimentCode(2,true),typeof window.currentPivot]}"""
        ) == ["", "", "", -1, "", "undefined"]
        # The original batch is still unlabeled even after a complete GPT run.
        selector = page.get_by_label("结果版本")
        selector.select_option("0")
        page.get_by_text("还有 2 条待复核", exact=False).wait_for()
        assert not page.locator("#report a[href^='/deck']").count()
        selector.select_option("1")
        page.locator("#report a[href^='/deck']").wait_for()
        page.locator("dialog").get_by_text("人工复核", exact=True).click()
        page.fill("#who", "验收")
        page.check('input[name="vote"][value="0"]')
        page.fill("#why", "示例改判")
        page.get_by_text("保存判断并继续").click()
        page.locator("#outputs").get_by_text("复核 #1").wait_for()
        page.keyboard.press("Escape")
        page.locator("#list").get_by_text("打开 →").first.click()
        page.locator("#report a[href^='/deck']").wait_for()
        for anchor in page.locator("#report a").all():
            assert "run=1&v=1" in anchor.get_attribute("href")
        with page.expect_download() as dl:
            page.get_by_text("复核明细 CSV").click()
        updated = pd.read_csv(dl.value.path())
        assert updated.sentiment_c.tolist() == [0, 1]
        assert updated.before_review.tolist() == [1, 1]
        page.set_viewport_size({"width": 375, "height": 750})
        assert page.evaluate(
            "document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth"
        )
        page.keyboard.press("Escape")
        page.reload()
        page.get_by_text("人工复核 #1", exact=False).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, serve(Path(tmp), 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            check(Path(tmp), server)
        finally:
            server.shutdown()
    print("Workspace passed")
