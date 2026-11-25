"""Browser acceptance for independent workspaces, diagnostics, and evidence export."""
import io,json,shutil,tempfile,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from pptx import Presentation
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot
from serve_release import make_handler
ROOT=Path(__file__).resolve().parents[1]
snap=client_snapshot(load(ROOT)[0]);html=(ROOT.parent/'delivery/TU_Dashboard_Studio.html').read_bytes()
server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(snap,html));threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
  browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
  page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
  errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{server.server_port}')
  assert page.locator('#workspaceModes').is_visible(),errors
  page.click('[data-workspace="sentiment_c"]');page.click('[data-label-filter="-1"]')
  assert page.locator('.scope-summary b').inner_text()=='540'
  assert page.locator('#nav [data-tab="review"]').count()==0
  page.click('[data-workspace=""]');assert page.locator('.scope-summary b').inner_text()=='1,000'
  page.click('[data-workspace="sentiment_c"]');assert page.locator('.scope-summary b').inner_text()=='540'
  page.click('#resetFilter');page.click('#compareWorkspace');assert page.locator('.transition-cell').count()==15
  assert sum(map(int,page.locator('.transition-cell').all_text_contents()))==1000
  page.click('#toggleOps')
  with page.expect_response('**/api/analyze') as result:page.click('#runPython')
  assert result.value.json()['diagnostics']['paired_n']==1000
  page.click('[data-dismiss="toolsPanel"]')
  assert page.get_by_text('配对负面变化精确 p',exact=True).is_visible()
  page.locator('.transition-cell').first.click();assert page.locator('.scope-summary b').inner_text()!='1,000'
  page.click('#resetFilter');page.click('#nav .gallery-nav');assert page.locator('.gallery-card').count()==11
  page.select_option('#galleryChoice','cluster-map');assert page.locator('.gallery-card').count()==1
  with page.expect_download() as dl:page.click('[data-svg="cluster-map"]')
  dl.value.save_as(Path(tmp)/'cluster.svg');assert (Path(tmp)/'cluster.svg').read_text().startswith('<svg')
  page.click('[data-workspace=""]')
  with page.expect_download() as dl:page.click('#evidenceDeck')
  target=Path(tmp)/'evidence.pptx';dl.value.save_as(target);assert len(Presentation(target).slides)==1
  for width in (1440,768,390,320):
   page.set_viewport_size({'width':width,'height':950});page.click('#compareWorkspace')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
  page.set_viewport_size({'width':1440,'height':1000});page.screenshot(path=str(ROOT/'build/workspaces.png'),full_page=True)
  assert not errors,errors
  browser.close()
 print('PASS: workspace isolation, paired drilldown, diagnostics API, 11 gallery views, SVG, evidence PPTX, responsive widths')
finally:server.shutdown();server.server_close()
