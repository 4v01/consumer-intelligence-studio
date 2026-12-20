"""Exercise field audit UI with a known reference set, without visiting a platform."""

import json
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=shutil.which("chromium"))
    tab = b.new_page()
    tab.set_default_timeout(4000)
    errors = []
    tab.on("pageerror", lambda err: errors.append(str(err)))
    for xhs in [True, False]:
        prefix = (
            "https://www.xiaohongshu.com/explore/"
            if xhs
            else "https://www.douyin.com/video/"
        )
        ids = [str(n) * (24 if xhs else 19) for n in (1, 2, 3, 4)]
        url = prefix + "test"
        html = "".join(
            f'<article><a href="{prefix}{pid}?secret=ignored"><h2>{text}</h2></a>{stamp}</article>'
            for pid, text, stamp in zip(
                ids, ["样本甲", "样本乙", ""], ["<time>2025-02-01</time>", "", ""]
            )
        )
        tab.route(
            url,
            lambda route: route.fulfill(
                body=html, content_type="text/html;charset=utf-8"
            ),
        )
        tab.goto(url)
        tab.add_script_tag(path=str(root / "collector/read.js"))
        raw = tab.evaluate("readCards()")
        assert raw["diag"]["empty_text"] == 1 and raw["diag"]["missing_date"] == 2
        assert "ignored" not in str(raw)
        assert len(raw["rows"]) == 3 and raw["rows"][2]["content"] == ""
        assert raw["rows"][2]["id"] == ids[2]
        tab.set_content((root.parent / "src/consumer_intelligence/app/web/trial.html").read_text(encoding="utf-8"))
        tab.locator("#upload").set_input_files(
            dict(
                name="trial.json",
                mimeType="application/json",
                buffer=json.dumps(raw).encode(),
            )
        )
        tab.locator("#reference").fill("\n".join(ids))
        tab.get_by_label("1 relevance").select_option("yes")
        tab.get_by_label("2 relevance").select_option("no")
        tab.get_by_label("1 content").select_option("yes")
        with tab.expect_download() as dl:
            tab.click("#save")
        out = dl.value.path().read_text()
        assert "样本甲" not in out and ids[0] not in out
        report = json.loads(out)
        for key, pair in dict(
            content=(1, 1),
            relevance=(1, 2),
            recall=(3, 4),
            text_missing=(1, 3),
            date_missing=(2, 3),
            id=(0, 0),
        ).items():
            assert report["counts"][key] == dict(
                zip(("numerator", "denominator"), pair)
            )
        print(report["platform"], "fixture OK")
    assert not errors, errors
    b.close()
