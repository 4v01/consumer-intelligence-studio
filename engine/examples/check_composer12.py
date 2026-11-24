from pathlib import Path
from playwright.sync_api import sync_playwright
from pptx import Presentation
import zipfile,json
ROOT=Path(__file__).resolve().parents[1]; O=ROOT/'outputs_tu12'; html=(O/'TU_Dashboard.html').read_text()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1500,'height':1050},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html);page.click('#openComposer');assert page.locator('[data-chart]').count()==len(json.loads((O/'catalog.json').read_text()));page.screenshot(path=str(O/'Composer.png'));page.click('#export');
 with page.expect_download() as dl:page.click('#generate')
 dl.value.save_as(O/'Default_Composed.pptx');assert len(Presentation(O/'Default_Composed.pptx').slides)==1
 page.click('#design');page.locator('[data-chart="absa"]').drag_to(page.locator('[data-slot="daily"]'));assert page.locator('[data-slot="daily"] .replacement').count()==1;page.locator('[data-slot="voc"]').click();page.locator('[data-chart="cluster"]').click();assert page.locator('[data-slot="voc"] .replacement').count()==1;page.click('#undo');assert page.locator('[data-slot="voc"] .replacement').count()==0
 page.locator('[data-slot="scatter"]').click();page.locator('[data-chart="transition"]').click();page.click('#export');page.screenshot(path=str(O/'Composer_Custom.png'))
 with page.expect_download() as dl:page.click('#generate')
 dl.value.save_as(O/'TU_Composed_Deck.pptx');custom=Presentation(O/'TU_Composed_Deck.pptx');assert len(custom.slides)==1;assert len([s for s in custom.slides[0].shapes if s.shape_type==13])==3;assert zipfile.ZipFile(O/'TU_Composed_Deck.pptx').testzip() is None
 assert not errors,errors;print('PASS: chart gallery, native template default export, drag-drop, click insert, undo, custom export, 1 slide, valid ZIP, 3 pictures, zero JS errors');b.close()
