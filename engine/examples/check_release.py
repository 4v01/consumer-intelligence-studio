"""Release smoke + adversarial edge-case tests on actual business snapshot (no mutations)."""
import json, threading, tempfile, os, shutil, zipfile, hashlib, csv
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from pptx import Presentation
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot,analyze_request
from serve_release import make_handler
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'build/compat'; HTML=(OUT/'TU_Dashboard.html').read_text(); snap=client_snapshot(load(ROOT)[0]); master=(ROOT/'case/report/TU_Deck.pptx').read_bytes();
results=[]
def check(name,condition=True):
    assert condition,name; results.append(name); print('PASS',name,flush=True)
def texts(p):return {s.shape_id:s.text for s in Presentation(p).slides[0].shapes if s.has_text_frame}
def req(filters={},row='topic',col='sentiment',metric='count'):
    return {'schema':snap['exchange_schema'],'kind':'analysis_request','snapshot_sha256':snap['snapshot_sha256'],'request_id':'qa','filters':filters,'pivot':dict(row=row,col=col,metric=metric)}
with tempfile.TemporaryDirectory() as temp:
    tmp=Path(temp)
    # HTTP route via real socket, even if browser is blocked by sandbox.
    try:
        server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(snap,HTML.encode()));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
        try:
            assert b'composer12' in urlopen(url,timeout=5).read(); assert json.load(urlopen(url+'/api/status',timeout=5))['snapshot_sha256']==snap['snapshot_sha256'];q=req({'topic':'触控与显示'},metric='rate');ans=json.load(urlopen(Request(url+'/api/analyze',data=json.dumps(q).encode(),headers={'Content-Type':'application/json'}),timeout=5));check('loopback GET/status/POST exact Python result',ans==analyze_request(snap,q))
            for headers,body,code in [({'Host':'evil.example'},q,403),({'Origin':'https://evil.example'},q,403),({},[],400),({},dict(q,pivot=[]),400),({},dict(q,snapshot_sha256='bad'),400)]:
                try:urlopen(Request(url+'/api/analyze',data=json.dumps(body).encode(),headers={'Content-Type':'application/json',**headers}),timeout=5);raise AssertionError('request unexpectedly accepted')
                except HTTPError as e:assert e.code==code,(e.code,code)
            check('HTTP rejects bad host/origin/schema/pivot')
        finally:server.shutdown();server.server_close()
    except OSError as e:print('SKIP socket test:',e,flush=True)
    with sync_playwright() as p:
        executable=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser');browser=p.chromium.launch(**({'executable_path':executable} if executable else {}),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True);page.set_default_timeout(8000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(HTML)
        check('offline dashboard load', '1000 帖' in page.locator('#scopebar').inner_text())
        check('desktop no horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
        page.screenshot(path=str(OUT/'Dashboard_QA.png'))
        page.click('[data-tab="issues"]');page.locator('[data-topic="触控与显示"]').first.click();subs=page.locator('[data-subtopic]').count();page.locator('[data-subtopic]').first.click();check('sibling subtopics retained',page.locator('[data-subtopic]').count()==subs and subs>1);page.click('#backBtn');check('back restores theme scope','37' in page.locator('#scopebar').inner_text());page.click('#forwardBtn');check('forward restores subtopic',page.locator('.subtopic-list .active').count()==1)
        page.click('[data-tab="explorer"]');page.select_option('#row','topic');page.select_option('#col','sentiment');page.select_option('#metric','rate');
        with page.expect_download() as dl:page.click('#exportRequest')
        dl.value.save_as(tmp/'request.json');request=json.loads((tmp/'request.json').read_text());answer=analyze_request(snap,request);(tmp/'response.json').write_text(json.dumps(answer));page.locator('#importFile').set_input_files(tmp/'response.json');page.wait_for_timeout(250);check('filtered Python roundtrip', '通过校验' in page.locator('#ops .status').inner_text())
        # Tamper with a single returned cell and ensure rejected.
        answer['summary']['buzz']+=1;(tmp/'tamper.json').write_text(json.dumps(answer));page.locator('#importFile').set_input_files(tmp/'tamper.json');page.wait_for_timeout(250);check('tampered response rejected','失败' in page.locator('#ops .status').inner_text())
        page.click('#resetFilter');page.click('[data-tab="overview"]');page.select_option('#sentiment','-1');page.click('#openComposer');page.click('#filteredCopy');check('132-post locked copy','132 帖' in page.locator('#composer12 .studio-note').first.inner_text());check('filtered catalog only scope-safe charts',page.locator('[data-chart]').count()==9)
        with page.expect_download() as dl:page.click('#save')
        dl.value.save_as(tmp/'layout.json');o=json.loads((tmp/'layout.json').read_text());bad={**o,'edits':{**o['edits'],'rank':'cluster'}};(tmp/'bad.json').write_text(json.dumps(bad));page.locator('#file12').set_input_files(tmp/'bad.json');page.wait_for_timeout(250);check('invalid import leaves current copy intact','132 帖' in page.locator('#composer12 .studio-note').first.inner_text() and '不兼容' in page.locator('#status12').inner_text() and page.locator('.slot12 .replacement').count()==6)
        page.fill('#search12','平台');check('chart search',page.locator('[data-chart]:visible').count()==1);page.locator('[data-chart="platform"]').click();page.fill('#search12','');check('search clear after redraw',page.locator('[data-chart]:visible').count()==9)
        page.click('#reset');page.click('#undo');check('filtered reset undo retains valid replacements',page.locator('.slot12 .replacement').count()==6);page.click('#reset');page.click('#export')
        with page.expect_download() as dl:page.click('#generate')
        dl.value.save_as(OUT/'Filtered_Copy.pptx');t=texts(OUT/'Filtered_Copy.pptx');check('filtered export reconciles KPI',t[8]=='132' and t[12]=='100.0%' and t[16]=='87');check('filtered PPTX zip valid',zipfile.ZipFile(OUT/'Filtered_Copy.pptx').testzip() is None)
        page.click('#cclose');page.click('#resetFilter');page.click('#openComposer');page.click('#fullCopy');check('full copy catalog intact',page.locator('[data-chart]').count()==22);page.locator('#file12').set_input_files(tmp/'layout.json');page.wait_for_timeout(250);check('saved copy recovers after filter reset','132 帖' in page.locator('#composer12 .studio-note').first.inner_text());page.click('#cclose');page.fill('#q','QA_NO_SUCH_POST_123456789');page.click('#applyFilter');check('empty filter','0 帖' in page.locator('#scopebar').inner_text());page.click('#openComposer');page.click('#filteredCopy');page.click('#export')
        with page.expect_download() as dl:page.click('#generate')
        dl.value.save_as(OUT/'Empty_Copy_QA.pptx');t=texts(OUT/'Empty_Copy_QA.pptx');check('empty export zero counts and undefined rate',t[8]=='0' and t[12]=='—' and t[16]=='0');page.click('#cclose');page.click('#resetFilter');page.click('#openComposer');page.click('#fullCopy');page.locator('[data-chart="absa"]').drag_to(page.locator('[data-slot="daily"]'));check('drag updates selected slot',page.locator('[data-slot="daily"] .replacement').count()==1);page.click('#undo');check('undo restores original slot',page.locator('[data-slot="daily"] .replacement').count()==0);page.click('#export')
        with page.expect_download() as dl:page.click('#generate')
        dl.value.save_as(OUT/'Full_Copy.pptx');t=texts(OUT/'Full_Copy.pptx');check('full export original metrics',t[8]=='1000' and t[12]=='13.2%');page.click('#cclose');page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(200);page.screenshot(path=str(OUT/'Mobile_QA.png'));check('mobile no horizontal overflow',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'));check('zero browser JS errors',not errors);browser.close()
check('read-only master unchanged',(ROOT/'case/report/TU_Deck.pptx').read_bytes()==master)
print(f'{len(results)} release checks passed',flush=True)
