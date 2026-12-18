from pathlib import Path
import sys, json, csv, shutil, threading, tempfile
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from pptx import Presentation
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'examples')]
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot
from serve_release import make_handler
snap=client_snapshot(load(root)[0])
html=(root.parent/'delivery/TU_Dashboard_Studio.html').read_bytes()
srv=ThreadingHTTPServer(('127.0.0.1',0),make_handler(snap,html))
threading.Thread(target=srv.serve_forever,daemon=True).start()
try:
 with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1440,'height':980},accept_downloads=True)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(5000)
  page.goto(f'http://127.0.0.1:{srv.server_port}')
  def count(n):assert page.locator('.scope-summary b').inner_text()==f'{n:,}'
  def tab(key):page.click('#nav [data-tab="'+key+'"]')
  def close(dialog):page.click(f'[data-dismiss="{dialog}"]')
  count(1000)
  page.click('[data-basis="sentiment_c"]');page.click('[data-label-filter="-1"]');count(540)
  page.click('#resetFilter');page.click('[data-basis=""]');page.click('[data-date="2024-09-23"]');count(493)
  page.click('#backBtn');count(1000);page.click('#forwardBtn');count(493);page.click('#resetFilter')
  page.click('#openFilters');page.select_option('#platform','抖音 APP');page.keyboard.press('Escape');count(1000)
  page.click('#openFilters');page.select_option('#platform','抖音 APP');page.click('#filterForm [type="submit"]');count(315)
  page.click('[data-clear-chip="platform"]');count(1000)
  page.locator('.rank-row[data-topic]').first.click();assert page.locator('.subtopic-list').is_visible()
  page.click('#resetFilter');tab('overview');page.click('[data-channel-detail]');assert page.get_by_role('heading',name='各平台的负面占比').is_visible()
  assert page.get_by_role('columnheader',name='95% Wilson 区间').is_visible()
  with page.expect_download() as f:page.click('#exportChannels')
  channel_file=Path(tmp)/'channels.csv';f.value.save_as(channel_file)
  with channel_file.open(encoding='utf-8-sig') as inp:channels=list(csv.DictReader(inp))
  assert sum(int(row['buzz']) for row in channels)==1000
  for row in channels:
   assert 0 <= float(row['wilson_low']) <= float(row['negative_rate']) <= float(row['wilson_high']) <= 1
  page.click('[data-explore="records"]');page.click('[data-post]');page.click('#close')
  tab('aspects');tab('events');tab('review')
  page.select_option('#reviewMode','model');entry=page.locator('[data-review-id]').first
  pid=int(entry.get_attribute('data-review-id'));entry.click()
  p=next(p for p in snap['posts'] if int(p['id'])==pid)
  label='0' if p['revised_sentiment']=='-1' else '-1'
  page.select_option('#reviewLabel',label);page.fill('#reviewer','QA');page.fill('#evidenceSpan',(p['content'] or p['headline']).strip()[:16]);page.fill('#reviewReason','临时验证')
  page.click('#reviewForm [type="submit"]');page.click('#applyReviews')
  expected=132+(1 if label=='-1' else -1)
  page.click('#openFilters');page.select_option('#sentiment','-1');page.click('#filterForm [type="submit"]');count(expected)
  tab('explorer');page.click('[data-explore="pivot"]');page.select_option('#row','topic')
  page.click('#toggleOps')
  with page.expect_response('**/api/analyze') as resp:page.click('#runPython')
  assert resp.value.json()['summary']['negative']==expected
  page.wait_for_selector('.mini-matrix')
  with page.expect_download() as f:page.click('#exportPostsSide')
  target=Path(tmp)/'posts.csv';f.value.save_as(target)
  with target.open(encoding='utf-8-sig') as inp:assert len(list(csv.DictReader(inp)))==expected
  close('toolsPanel');page.click('#openComposer');assert str(expected) in page.inner_text('#filteredCopy')
  page.click('#filteredCopy')
  page.select_option('#category12',index=1)
  assert 0<page.locator('.chart12:visible').count()<page.locator('.chart12').count()
  page.select_option('#category12',index=0)
  page.fill('#search12','情感 TI')
  assert page.locator('.chart12:visible').count()>=1
  page.fill('#search12','zzzzzzz')
  assert page.locator('#gallery12 h3:visible').count()==0
  page.fill('#search12','')
  (root/'build').mkdir(exist_ok=True)
  page.screenshot(path=root/'build/composer15.png')
  page.click('#export')
  for selector in ['#generate','#generateNative']:
   with page.expect_download(timeout=30000) as f:page.click(selector)
   tgt=Path(tmp)/'copy.pptx';f.value.save_as(tgt);shapes=Presentation(tgt).slides[0].shapes
   assert next(s for s in shapes if s.shape_id==8).text==str(expected)
  page.keyboard.press('Escape');assert page.locator('#composer12').is_hidden()
  page.click('#resetFilter');tab('review');page.click('#restoreReviews')
  for w in (320,390,768):
   page.set_viewport_size({'width':w,'height':844})
   for key in ('overview','issues','aspects','events','explorer','review'):
    page.click('#mobileNav');page.click('#mobileViews [data-tab="'+key+'"]');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(w,key)
   page.click('#openFilters');assert page.locator('#filterPanel').is_visible();close('filterPanel')
  assert not errors,errors
  print('PASS desktop and mobile navigation, filter apply/cancel, scope history, TI/TU, drill-down, review, pivot, Python, CSV, scoped image/native PPTX')
  browser.close()
finally:
 srv.shutdown();srv.server_close()
