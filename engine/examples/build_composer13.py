from pathlib import Path
import json,base64,subprocess,sys,os,hashlib,tempfile
from pptx import Presentation
from pptx.util import Inches,Pt
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'outputs_tu13'; WEB=ROOT/'examples/web'; OUT.mkdir(exist_ok=True)
import shutil
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
snapshot=client_snapshot(load(ROOT)[0])['snapshot_sha256']
chart_manifest=ROOT/'outputs_tu12/chart_manifest.json'
chart_files=[ROOT/'outputs_tu12/catalog.json',*sorted((ROOT/'outputs_tu12/charts').glob('*.png'))]
expected={'snapshot':snapshot,'files':{p.relative_to(ROOT).as_posix():sha(p) for p in chart_files}}
if not chart_manifest.exists() or json.loads(chart_manifest.read_text())!=expected: raise SystemExit('Chart cache missing/stale; run build_release.py --refit-charts')
shutil.copytree(ROOT/'outputs_tu12/charts',OUT/'charts',dirs_exist_ok=True);shutil.copy2(ROOT/'outputs_tu12/catalog.json',OUT/'catalog.json')
p=Presentation(ROOT/'examples/templates/TU_reference.pptx'); slide=p.slides[0]; shapes=list(slide.shapes)
# Preserve all original master/layout and editable objects except the old heatmap.
for s in shapes[65:111]: s._element.getparent().remove(s._element)
cap=slide.shapes.add_textbox(Inches(.53),Inches(5.07),Inches(4.05),Inches(.19)); tf=cap.text_frame;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0; r=tf.paragraphs[0].add_run();r.text='Top 6 主题 × 日期 · 曲面插值（非预测）';r.font.name='Noto Sans CJK SC';r.font.size=Pt(9);r.font.bold=True
img=OUT/'charts/surface.png'; iw,ih=Image.open(img).size; w,h=4.05,1.27; scale=min(w/iw,h/ih); pic=slide.shapes.add_picture(str(img),Inches(.53+(w-iw*scale)/2),Inches(5.27+(h-ih*scale)/2),width=Inches(iw*scale),height=Inches(ih*scale))
slots=[('rank','问题规模',.51,2.88,4.12,2.10,shapes[26:64]),('surface','时间结构',.51,5.06,4.12,1.49,[cap,pic]),('scatter','亲述体验',5.13,2.88,4.03,2.40,shapes[113:143]),('voc','原帖证据',5.13,5.38,4.03,1.16,shapes[144:151]),('sentiment','情感结构',9.64,2.94,3.17,1.63,shapes[153:175]),('daily','每日 Buzz',9.64,4.65,3.17,1.42,shapes[176:186]),('event','报道家族',9.64,6.13,3.17,.40,shapes[187:189])]
# Last event slot too short for charts; keep fixed.
meta=[dict(id=k,label=l,x=x,y=y,w=w,h=h,ids=[s.shape_id for s in ss]) for k,l,x,y,w,h,ss in slots[:-1]]
# Reuse the rendered immutable master only when its inputs and all outputs match.
cache_file=OUT/'master_manifest.json'
inputs={'template':sha(ROOT/'examples/templates/TU_reference.pptx'),'surface':sha(img),'builder':sha(__file__)}
products=[OUT/'TU_Deck.pptx',OUT/'Deck.png']
cache=json.loads(cache_file.read_text()) if cache_file.exists() else {}
valid=all(p.exists() for p in products) and cache=={'inputs':inputs,'files':{p.name:sha(p) for p in products}}
if not valid:
    soffice=shutil.which('soffice') or shutil.which('libreoffice'); ppm=shutil.which('pdftoppm')
    if not soffice or not ppm:raise SystemExit('Rendering changed master requires LibreOffice and Poppler on PATH; packaged frozen master is usable without them.')
    p.save(OUT/'TU_Deck.pptx')
    with tempfile.TemporaryDirectory() as tmp:
        profile=(Path(tmp)/'profile').as_uri();subprocess.run([soffice,'-env:UserInstallation='+profile,'--headless','--convert-to','pdf','--outdir',tmp,str(OUT/'TU_Deck.pptx')],check=True);subprocess.run([ppm,'-r','135','-png','-f','1','-singlefile',str(Path(tmp)/'TU_Deck.pdf'),str(OUT/'Deck')],check=True);shutil.copy2(Path(tmp)/'TU_Deck.pdf',OUT/'TU_Deck.pdf')
    cache_file.write_text(json.dumps({'inputs':inputs,'files':{p.name:sha(p) for p in products}},indent=2))
def b64(f):return base64.b64encode(Path(f).read_bytes()).decode()
cat=json.loads((OUT/'catalog.json').read_text());
for c in cat:
 f=OUT/c['file'];c['image']='data:image/png;base64,'+b64(f);c['size']=list(Image.open(f).size)
(OUT/'composer_manifest.json').write_text(json.dumps({'schema':'ci.composer.manifest.v1','template':'examples/templates/TU_reference.pptx','slots':meta,'title_id':shapes[2].shape_id,'subtitle_id':shapes[3].shape_id,'action_ids':[shapes[x].shape_id for x in (191,193,195)],'panel_ids':[shapes[x].shape_id for x in (25,112,152)]},ensure_ascii=False,indent=2))
payload=dict(catalog=cat,slots=meta,base=b64(OUT/'TU_Deck.pptx'),preview='data:image/png;base64,'+b64(OUT/'Deck.png'),title_id=shapes[2].shape_id,subtitle_id=shapes[3].shape_id,action_ids=[shapes[x].shape_id for x in (191,193,195)],panel_ids=[shapes[x].shape_id for x in (25,112,152)])
# Vendored JSZip, with license included; no network or npm needed for this renderer.
lib=ROOT/'third_party/jszip.min.js'
html=(ROOT/'outputs_tu10/TU_Dashboard.html').read_text(); html=html.replace('</head>','<style>'+ (WEB/'composer12.css').read_text()+'</style></head>').replace('</body>','<script>'+lib.read_text().replace('</script','<\\/script')+'</script><script>'+ (WEB/'composer13.js').read_text().replace('__COMPOSER_DATA__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c'))+'</script></body>');(OUT/'TU_Dashboard.html').write_text(html); print('Built template-based dashboard')
