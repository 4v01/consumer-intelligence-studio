from pathlib import Path
from playwright.sync_api import sync_playwright
from pptx import Presentation
import json,zipfile
R=Path(__file__).resolve().parents[1]; O=R/'outputs_tu13'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1500,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content((O/'TU_Dashboard.html').read_text());page.click('#openComposer');page.click('#fullCopy');assert page.locator('[data-chart]').count()==len(json.loads((O/'catalog.json').read_text()));page.click('#export')
 with page.expect_download() as dl:page.click('#generate')
 dl.value.save_as(O/'Full_Copy.pptx');p0=Presentation(O/'Full_Copy.pptx');assert len(p0.slides)==1
 page.click('#cclose');page.select_option('#sentiment','-1');page.click('#openComposer');page.click('#filteredCopy');assert '132 帖' in page.locator('#composer12 .studio-note').first.inner_text();assert page.locator('.slot12 .replacement').count()==6;assert page.locator('[data-chart="cluster"]').count()==0
 page.locator('[data-chart="platform"]').drag_to(page.locator('[data-slot="daily"]'));page.click('#undo');page.screenshot(path=str(O/'Filtered_Composer.png'));page.click('#export')
 with page.expect_download() as dl:page.click('#generate')
 dl.value.save_as(O/'Filtered_Copy.pptx');pr=Presentation(O/'Filtered_Copy.pptx');ss={s.shape_id:s.text for s in pr.slides[0].shapes if s.has_text_frame};assert ss[8]=='132';assert ss[12]=='100.0%';assert ss[24]!='8' or ss[25]!='22 条关联帖';assert '供货 17/20' not in ' '.join(ss.values());assert zipfile.ZipFile(O/'Filtered_Copy.pptx').testzip() is None
 with page.expect_download() as dl:page.click('#save')
 dl.value.save_as(O/'Filtered_Layout.json');page.click('#cclose');page.click('#resetFilter');page.click('#openComposer');page.click('#fullCopy');page.locator('#file12').set_input_files(str(O/'Filtered_Layout.json'));page.wait_for_timeout(300);assert '132 帖' in page.locator('#composer12 .studio-note').first.inner_text();assert page.locator('.slot12 .replacement').count()==6
 assert not errors,errors; print('PASS: full copy, filtered 132-post copy, six replacement slots, drag/undo, PPTX KPI verification, layout reimport, zero JS errors');b.close()
