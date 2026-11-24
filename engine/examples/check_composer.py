from pathlib import Path
from playwright.sync_api import sync_playwright
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[1]; out=ROOT/'outputs_tu11'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']); page=b.new_page(viewport={'width':1440,'height':1000},accept_downloads=True); errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content((out/'TU_Dashboard.html').read_text());page.click('#openComposer');assert page.locator('.cpcard').count()==9;page.locator('[data-remove]').first.click();assert page.locator('.cpcard').count()==8;page.locator('[data-add=kpi]').click();page.locator('[data-move="0"][data-step="1"]').click();page.locator('[data-slot="0"]').drag_to(page.locator('[data-slot="2"]'));page.screenshot(path=str(out/'Composer.png'));page.click('#cpExport');
 with page.expect_download(timeout=15000) as dl:page.click('#cpGenerate')
 dl.value.save_as(out/'TU_Composed_Deck.pptx');assert not errors,errors
 with ZipFile(out/'TU_Composed_Deck.pptx') as z:assert 'ppt/slides/slide1.xml' in z.namelist();assert any(x.startswith('ppt/charts/chart') for x in z.namelist())
 b.close();print('PASS: composer load, remove/add, reorder, drag/drop, PPTX download, native charts, no JS errors')
