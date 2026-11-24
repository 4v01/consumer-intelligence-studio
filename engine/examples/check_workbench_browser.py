from pathlib import Path
from playwright.sync_api import sync_playwright
import json
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'outputs_tu7'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':1000},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content((out/'TU_Workbench.html').read_text());page.wait_for_selector('h2');page.screenshot(path=str(out/'overview.png'),full_page=True)
    for key in ['issues','events','stability','method','review']:
        page.locator(f'[data-tab={key}]').click();assert page.locator('h2').count()==1
    page.select_option('#kind','sentiment');page.select_option('#route','skill_unstable');assert page.locator('.item').count()==3
    page.locator('.item').first.click();page.select_option('#decision','accept_skill');page.fill('#reviewer','browser_test_only');page.fill('#reason','synthetic browser test; not a human decision');page.click('#save');assert '草稿已保存' in page.locator('#msg').inner_text()
    with page.expect_download() as dl:page.click('#export')
    path=out/'browser_test_decisions.json';dl.value.save_as(str(path));assert len(json.loads(path.read_text()))==1
    page.screenshot(path=str(out/'review.png'),full_page=True)
    page.click('#delete');page.set_input_files('#import',str(path));page.wait_for_timeout(200);assert '1 项草稿' in page.locator('#app').inner_text()
    page.fill('#query','no_such_record_979797');page.click('#search');assert '无匹配任务' in page.locator('#detail').inner_text();assert not errors,errors
    print('PASS: six tabs, task filters, draft save/export/delete/import, empty results, zero page errors');b.close()
