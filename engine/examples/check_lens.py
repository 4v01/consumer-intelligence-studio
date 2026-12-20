"""Exercise scoped research, warehouse replay and editable presentation export."""

from tempfile import TemporaryDirectory
from pathlib import Path
import threading, shutil
from playwright.sync_api import sync_playwright
from contextlib import closing
from workspace import serve, ROOT, SAMPLES, open_db, download
from consumer_intelligence import feeds, intake


def paired_sample(folder):
    # Deliberately change platform weights independently of the negative rate.
    rows = []
    for i in range(160):
        after = i >= 80
        source = "模拟社区" if i % 80 < (30 if after else 60) else "模拟视频"
        kind = (i * 7) % 10
        topic = [
            "项链 送礼 包装",
            "耳环 设计 搭配",
            "手链 工费 金价",
            "吊坠 纪念 生日",
        ][(kind + i // 10) % 4]
        tone = (
            -1
            if kind < (2 if source == "模拟社区" else 5) + int(after)
            else int(kind > 6)
        )
        description = {-1: "不满意", 0: "到店看看", 1: "喜欢"}[tone]
        rows.append(
            dict(
                source=source,
                external_id=str(i),
                pub_time=f"2025-08-{(21 if after else 10)+i%6:02}",
                content=topic
                + " "
                + description
                + (" 七夕 礼盒" if after else " 到店")
                + f" 样例{i}",
                sentiment_c=str(tone if i % 17 else 0),
            )
        )
    with closing(open_db(folder)) as db:
        sid = feeds.ingest_rows(db, "双平台 · 合成验证", rows, {k: k for k in rows[0]})
        data = download(db, sid, "frame", 0)
        version = 0
        for row in data.itertuples():
            if int(row.external_id) % 4 and int(row.external_id) % 17:
                continue
            verdict = (
                "-1"
                if "不满意" in row.content
                else "1" if "喜欢" in row.content else "0"
            )
            version = intake.save(
                db,
                dict(
                    sid=sid,
                    run=0,
                    version=version,
                    row_id=row.row_id,
                    reviewer="模拟",
                    evidence=row.content,
                    reason="模拟核对",
                    verdict=verdict,
                ),
                data,
            )
        return sid


out = ROOT / "build"
out.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp, serve(
    Path(tmp), 0
) as server, sync_playwright() as pw:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    p = browser.new_page(viewport={"width": 1380, "height": 1120})
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda e: print(str(e), flush=True) or errors.append(str(e)))
    p.route("**/quote?*", lambda route: route.fulfill(json={"offline": True}))
    p.goto(f"http://127.0.0.1:{server.server_port}/")
    p.wait_for_timeout(450)
    p.get_by_text("活动研究 · MKT").click()
    p.get_by_text("后台采集", exact=True).click()
    inbox = Path(tmp) / "inbox"
    inbox.mkdir(exist_ok=True)
    shutil.copy(SAMPLES / "campaign-demo.jsonl", inbox / "七夕 · 模拟调研__01.jsonl")
    p.click("#run")
    p.get_by_text("新增 1", exact=False).wait_for()
    p.click("#refresh")
    p.locator("#anchors option").nth(1).wait_for(state="attached")
    p.get_by_text("图表与报告", exact=True).click()
    p.locator("#viz svg").wait_for()
    p.fill("#lensSplit", "2025-08-20")
    p.click("#runLens")
    p.get_by_text("分布漂移 · Jensen-Shannon", exact=True).first.wait_for(timeout=25000)
    assert "74 / 64" in p.inner_text("#lensStatus")
    p.locator("#lensHistory option").nth(1).wait_for(state="attached")
    p.select_option("#lensHistory", "1")
    p.wait_for_function("document.querySelector('#lensHistory')?.value===''")
    p.get_by_text("研究 #1", exact=False).first.wait_for()
    p.locator("#lensPanel").scroll_into_view_if_needed()
    p.screenshot(path=out / "lens.png")
    assert p.locator("#chartList button:visible").count() == 11
    assert "仅作探索" in p.inner_text("#lensStatus")
    for btn in p.locator("#chartList button:visible").all():
        btn.click()
        p.click("#pin")
    with p.expect_download() as dl:
        p.click("#ppt")
    dl.value.save_as(out / "lens.pptx")
    from pptx import Presentation

    deck = Presentation(out / "lens.pptx")
    assert len(deck.slides) == 11
    assert all(
        not any(s.shape_type == 13 for s in slide.shapes) for slide in deck.slides
    )
    sid = paired_sample(Path(tmp))
    import importlib.util

    with_map = importlib.util.find_spec("umap") is not None
    p.reload()
    p.locator(f'#sid option[value="{sid}"]').wait_for(state="attached")
    p.select_option("#sid", str(sid))
    p.wait_for_function("activeSample===document.querySelector('#sid').value")
    p.get_by_text("图表与报告", exact=True).click()
    p.fill("#lensSplit", "2025-08-20")
    if with_map:
        p.check("#lensMap")
    p.click("#runLens")
    p.get_by_text("负面率变化拆解", exact=True).first.wait_for(timeout=90000)
    assert p.locator("#chartList button:visible").count() == 15 + int(with_map)
    for btn in p.locator("#chartList button:visible").all():
        btn.click()
        p.click("#pin")
    with p.expect_download() as dl:
        p.click("#ppt")
    dl.value.save_as(out / "lens-paired.pptx")
    deck = Presentation(out / "lens-paired.pptx")
    assert len(deck.slides) == 15 + int(with_map)
    assert all(
        not any(s.shape_type == 13 for s in slide.shapes) for slide in deck.slides
    )
    assert not errors, errors
    browser.close()
    server.shutdown()
