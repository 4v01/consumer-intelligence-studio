from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];o=ROOT/'outputs_tu8'
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content((o/'TU_Dashboard.html').read_text());assert '1000 / 1000' in page.locator('#filters').inner_text();assert 'queue' not in page.evaluate('Object.keys(D)');page.screenshot(path=str(o/'Dashboard.png'),full_page=True)
 page.select_option('#sentiment','-1');assert '132 / 1000' in page.locator('#filters').inner_text();page.click('#reset');page.locator('[data-dim=topic]').first.click();assert '37 / 1000' in page.locator('#filters').inner_text();page.click('#reset')
 for key in ['issues','aspects','events','pivot','voc']:page.locator(f'[data-tab={key}]').click();assert page.locator('h2').count()==1
 page.locator('[data-tab=pivot]').click();page.select_option('#metric','rate');assert '%' in page.locator('table').inner_text();
 with page.expect_download() as dl:page.click('#exportPivot')
 assert dl.value.suggested_filename=='pivot.csv'
 page.locator('[data-tab=voc]').click();page.click('#next');page.locator('[data-post]').first.click();assert page.locator('dialog').is_visible();page.click('#close');page.fill('#q','__notfound_92823');page.click('#search');assert '0 / 1000' in page.locator('#filters').inner_text()
 page=b.new_page(viewport={'width':1440,'height':1000},accept_downloads=True);page.on('pageerror',lambda e:errors.append(str(e)));page.set_content((o/'TU_Workbench.html').read_text());page.locator('[data-tab=review]').click();page.select_option('#kind','sentiment');page.select_option('#route','skill_unstable');assert page.locator('.item').count()==3;page.locator('.item').first.click();page.screenshot(path=str(o/'Review.png'),full_page=True);assert not errors,errors
 print('PASS: six client pages, full counts, sentiment/topic filters, pivot rate and CSV, VOC pagination/dialog, empty state, review routing, zero JS errors');b.close()
