from pathlib import Path
import json, subprocess, sys, os, threading
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot,analyze_request
from serve_tu_stage9 import make_handler
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'outputs_tu9';html=(out/'TU_Dashboard.html').read_text();d,_=load(ROOT);snap=client_snapshot(d)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content(html);assert '1000 / 1000' in page.locator('#filters').inner_text();page.screenshot(path=str(out/'Dashboard.png'),full_page=True)
 page.locator('[data-dim=topic][data-key="触控与显示"]').first.click();assert '37 / 1000' in page.locator('#filters').inner_text();assert '触控与显示' in page.locator('#app h2').inner_text();page.screenshot(path=str(out/'Issue.png'),full_page=True)
 page.locator('[data-dim=subtopic]').first.click();n=page.evaluate('filtered().length');assert 0<n<=37;page.locator('#back').click();assert page.evaluate('filtered().length')==37;page.locator('#forward').click();assert page.evaluate('filtered().length')==n;page.locator('#topicRoot').click();assert page.evaluate('filtered().length')==37
 page.locator('[data-heat-topic]').first.click();assert 0<page.evaluate('filtered().length')<=37;page.locator('#back').click();assert page.evaluate('filtered().length')==37
 page.locator('#scopeVoc').click();assert '原帖检索' in page.locator('#app h2').inner_text();page.locator('[data-post]').first.click();assert page.locator('dialog').is_visible();page.click('#close');page.click('#back');page.click('#scopeOps');assert '数据与操作台' in page.locator('#app h2').inner_text()
 with page.expect_download() as dl:page.click('#exportRequest')
 req=out/'sample_request.json';dl.value.save_as(req);r=json.loads(req.read_text());assert r['filters']['topic']=='触控与显示'
 res=out/'sample_response.json';subprocess.run([sys.executable,str(ROOT/'examples/build_tu_stage9.py'),'--request',str(req),'--response',str(res)],check=True,env={**os.environ,'PYTHONPATH':str(ROOT/'src')});assert json.loads(res.read_text())['summary']['buzz']==37
 page.locator('#importFile').set_input_files(str(res));page.wait_for_function("document.querySelector('[role=status]').textContent.includes('校验通过')");page.screenshot(path=str(out/'Operations.png'),full_page=True)
 for button in ['exportScope','exportIssues','exportAspects','exportSnapshot']:
  with page.expect_download() as dl:page.click('#'+button)
  assert dl.value.suggested_filename
 bad=out/'invalid_test_response.json';x=json.loads(res.read_text());x['snapshot_sha256']='wrong';bad.write_text(json.dumps(x));page.locator('#importFile').set_input_files(str(bad));page.wait_for_function("document.querySelector('[role=status]').textContent.includes('导入失败')");bad.unlink()
 page.set_content(html);page.locator('[data-group=operations]').click();page.locator('#importFile').set_input_files(str(req));page.wait_for_function("document.querySelector('[role=status]').textContent.includes('请求已恢复')");assert page.evaluate('filtered().length')==37;page.locator('#importFile').set_input_files(str(res));page.wait_for_function("document.querySelector('[role=status]').textContent.includes('校验通过')")
 # Local server direct call
 srv=ThreadingHTTPServer(('127.0.0.1',0),make_handler(snap,html.encode()));threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  page.goto(f'http://127.0.0.1:{srv.server_port}');page.locator('[data-dim=topic][data-key="触控与显示"]').first.click();page.click('#scopeOps');page.click('#runPython');page.wait_for_function("document.querySelector('[role=status]').textContent.includes('重算完成')");assert page.evaluate('response.summary.buzz')==37
 finally:srv.shutdown();srv.server_close()
 assert not errors,errors;print('PASS: 1000 posts; topic/subtopic; backward/forward; breadcrumbs; heatmap; VOC; request download; Python CLI response import; all four exports; stale snapshot rejection; request restoration; local HTTP direct recalc; zero JS errors');b.close()
