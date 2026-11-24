"""Native PowerPoint chart export and local UI endpoint integration tests."""
import json, tempfile, threading, zipfile, shutil
from pathlib import Path
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer
from pptx import Presentation
from playwright.sync_api import sync_playwright
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot
from serve_release import make_handler
from export_native_deck import export
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'build/compat'

def main():
    snap=client_snapshot(load(ROOT)[0]);f={k:'' for k in ('date','platform','sentiment','topic','subtopic','evidence','q','sentiment_basis','other_sentiment')}
    full={'schema':'ci.deck.v3','snapshot':snap['snapshot_sha256'],'copy':{'kind':'full','filters':f,'snapshot':snap['snapshot_sha256']},'edits':{'rank':'rank','surface':'surface','scatter':'scatter','voc':'evidence','sentiment':'sentiment','daily':'line'},'title':'消费者洞察 · 原生图表验收','subtitle':'基础图表采用 PowerPoint 原生对象；复杂图保留高分辨率图片。','actions':['验证产品问题','验证用户体验','区分传播线索']}
    with tempfile.TemporaryDirectory() as td:
        td=Path(td);layout=td/'layout.json';layout.write_text(json.dumps(full,ensure_ascii=False));out=td/'full.pptx';meta=export(layout,out);prs=Presentation(out);charts=[s for s in prs.slides[0].shapes if s.has_chart];pics=[s for s in prs.slides[0].shapes if s.shape_type==13]
        assert len(charts)==4,(len(charts),meta);assert len(pics)>=2,len(pics);assert zipfile.ZipFile(out).testzip() is None
        z=zipfile.ZipFile(out);chart_xml=[n for n in z.namelist() if n.startswith('ppt/charts/chart') and n.endswith('.xml')];assert len(chart_xml)==4,chart_xml
        # A filtered TI copy must keep its source basis and recompute KPI values.
        raw={**full,'copy':{'kind':'filtered','filters':{**f,'sentiment_basis':'sentiment_c','sentiment':'-1'},'snapshot':snap['snapshot_sha256']},'edits':{'rank':'rank','surface':'surface','scatter':'scatter','voc':'voc','sentiment':'sentiment','daily':'line'}}
        layout.write_text(json.dumps(raw,ensure_ascii=False));filtered=td/'filtered.pptx';m2=export(layout,filtered);p2=Presentation(filtered);texts={s.shape_id:s.text for s in p2.slides[0].shapes if s.has_text_frame};assert m2['posts']==540 and texts[8]=='540' and texts[12]=='100.0%' and texts[11]=='TI 原始情感';assert sum(1 for s in p2.slides[0].shapes if s.has_chart)==3;assert sum(1 for s in p2.slides[0].shapes if s.shape_type==13)>=3
        # Native export endpoint serves the actual editable deck, and the HTML button uses it.
        html=(OUT/'TU_Dashboard.html').read_bytes();server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(snap,html));threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            base=f'http://127.0.0.1:{server.server_port}';url=base+'/api/export-deck';body=urlopen(Request(url,data=json.dumps(full,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'}),timeout=20).read();ep=td/'endpoint.pptx';ep.write_bytes(body);assert sum(1 for s in Presentation(ep).slides[0].shapes if s.has_chart)==4
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html.decode());page.click('#openComposer');page.click('#fullCopy');page.click('#export')
                with page.expect_download(timeout=30000) as dl:page.click('#generateNative')
                ui=td/'ui-native-layout.json';dl.value.save_as(ui);assert json.loads(ui.read_text())['schema']=='ci.deck.v3';assert not errors,errors;browser.close()
        finally:server.shutdown();server.server_close()
    print('PASS: native bar/line/pie charts, filtered complex-image regeneration, filtered TI copy, and browser export endpoint')
if __name__=='__main__':main()
