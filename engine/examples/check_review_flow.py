"""Exercise a temporary analyst decision across the live Dashboard, Python and both decks."""
import csv
import json
import shutil
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright
from pptx import Presentation

from consumer_intelligence.exchange import client_snapshot
from consumer_intelligence.workbench import load
from serve_release import make_handler
from export_native_deck import export

ROOT = Path(__file__).resolve().parents[1]


def main():
    data, _ = load(ROOT)
    snap = client_snapshot(data)
    post = next(p for p in snap['posts'] if p['revised_sentiment'] != '-1' and p['content'].strip())
    number = int(post['id'])
    expected = 1 + sum(p['revised_sentiment'] == '-1' for p in snap['posts'])
    html = (ROOT/'outputs_tu13/TU_Dashboard.html').read_bytes()
    server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(snap, html))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=['--no-sandbox'])
            page = browser.new_page(accept_downloads=True, viewport={'width':1440,'height':900})
            errors = []
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(f'http://127.0.0.1:{server.server_port}')
            page.click('[data-tab="review"]')
            scope = page.locator('#scopebar')
            page.fill('#q', post['headline'] or post['content'][:30])
            page.click('#applyFilter')
            page.click(f'[data-review-id="{number}"]')
            page.select_option('#reviewLabel', '-1')
            page.fill('#reviewer', '回归测试')
            page.fill('#reviewReason', '仅用于验证本次临时会话')
            page.fill('#evidenceSpan', 'QA-invalid-evidence')
            page.click('#reviewForm [type="submit"]')
            assert '连续原文' in page.inner_text('#reviewError')
            page.fill('#evidenceSpan', post['content'].strip()[:12])
            page.click('#reviewForm [type="submit"]')
            page.click('#resetFilter')
            page.reload()
            page.click('[data-tab="review"]')
            assert '草稿 1 条' in page.inner_text('#main')
            page.click('#applyReviews')
            assert '已应用' in scope.inner_text()
            page.select_option('#sentiment', '-1')
            assert f'{expected} 帖' in scope.inner_text()
            page.click('[data-tab="explorer"]')
            assert '各平台的负面占比' in page.inner_text('#main')
            with page.expect_response('**/api/analyze') as response:
                page.click('#runPython')
            body = response.value.json()
            page.wait_for_selector('#ops .mini-matrix')
            assert body['summary']['negative'] == body['channel_profile']['n'] == expected
            assert body['reviews'][0]['post_id'] == number
            with page.expect_download() as download:
                page.click('#exportPostsSide')
            source = Path(tmp)/'posts.csv'
            download.value.save_as(source)
            with source.open(encoding='utf-8-sig') as f:
                row = next(r for r in csv.DictReader(f) if int(r['id']) == number)
            assert row['historical_tu'] == post['revised_sentiment']
            assert row['sentiment_c'] == str(post['sentiment_c']) and row['active_sentiment'] == '-1'
            page.click('#openComposer')
            page.click('#filteredCopy')
            with page.expect_download() as layout_download:
                page.click('#save')
            layout = Path(tmp)/'layout.json'
            layout_download.value.save_as(layout)
            assert json.loads(layout.read_text())['copy']['reviews'][0]['post_id'] == number
            page.click('#cclose')
            page.click('[data-tab="review"]')
            page.click('#restoreReviews')
            assert f'{expected-1} 帖' in scope.inner_text()
            page.click('#openComposer')
            page.click('#fullCopy')
            page.locator('#file12').set_input_files(layout)
            page.get_by_text(f'筛选副本 · {expected} 帖', exact=False).first.wait_for()
            page.click('#export')
            for button in ('#generate', '#generateNative'):
                with page.expect_download(timeout=60000) as download:
                    page.click(button)
                target = Path(tmp)/'report.pptx'
                download.value.save_as(target)
                shapes = Presentation(target).slides[0].shapes
                text = {s.shape_id:s.text for s in shapes if s.has_text_frame}
                assert text[8] == str(expected) and text[12] == '100.0%'
                assert '人工' in text[198]
            page.click('#cclose')
            page.click('#resetFilter')
            # Empty native scopes must never substitute full-snapshot charts or families.
            empty=json.loads(layout.read_text())
            empty['copy']['filters']['q']='no-matching-post-qa-999'
            layout.write_text(json.dumps(empty))
            target=Path(tmp)/'empty.pptx'
            export(layout,target,snapshot=snap)
            shapes=Presentation(target).slides[0].shapes
            text={s.shape_id:s.text for s in shapes if s.has_text_frame}
            assert text[8]==text[24]=='0' and text[12]=='—'
            assert '当前范围无数据' in text.values() and not any(s.has_chart for s in shapes)
            page.set_viewport_size({'width':390,'height':844})
            page.click('[data-tab="review"]')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+2')
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print('PASS review edit, evidence, draft reload, applied scope, Python, CSV, saved copy, both decks and mobile')


if __name__ == '__main__':
    main()
