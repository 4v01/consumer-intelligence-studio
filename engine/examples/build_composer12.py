from pathlib import Path
import json,base64,subprocess,sys,os
from pptx import Presentation
from pptx.util import Inches,Pt
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'outputs_tu12'; WEB=ROOT/'examples/web'; OUT.mkdir(exist_ok=True)
if '--reuse' not in sys.argv:
 subprocess.run([sys.executable,str(ROOT/'examples/chart_library.py')],check=True,env={**os.environ,'OPENBLAS_NUM_THREADS':'2','OMP_NUM_THREADS':'2'})
p=Presentation(ROOT/'examples/templates/TU_reference.pptx'); slide=p.slides[0]; shapes=list(slide.shapes)
# Preserve all original master/layout and editable objects except the old heatmap.
for s in shapes[65:111]: s._element.getparent().remove(s._element)
cap=slide.shapes.add_textbox(Inches(.53),Inches(5.07),Inches(4.05),Inches(.19)); tf=cap.text_frame;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0; r=tf.paragraphs[0].add_run();r.text='Top 6 主题 × 日期 · 曲面插值（非预测）';r.font.name='Noto Sans CJK SC';r.font.size=Pt(9);r.font.bold=True
img=OUT/'charts/surface.png'; iw,ih=Image.open(img).size; w,h=4.05,1.27; scale=min(w/iw,h/ih); pic=slide.shapes.add_picture(str(img),Inches(.53+(w-iw*scale)/2),Inches(5.27+(h-ih*scale)/2),width=Inches(iw*scale),height=Inches(ih*scale))
slots=[('rank','问题规模',.51,2.88,4.12,2.10,shapes[26:64]),('surface','时间结构',.51,5.06,4.12,1.49,[cap,pic]),('scatter','亲述体验',5.13,2.88,4.03,2.40,shapes[113:143]),('voc','原帖证据',5.13,5.38,4.03,1.16,shapes[144:151]),('sentiment','情感结构',9.64,2.94,3.17,1.63,shapes[153:175]),('daily','每日 Buzz',9.64,4.65,3.17,1.42,shapes[176:186]),('event','报道家族',9.64,6.13,3.17,.40,shapes[187:189])]
# Last event slot too short for charts; keep fixed.
meta=[dict(id=k,label=l,x=x,y=y,w=w,h=h,ids=[s.shape_id for s in ss]) for k,l,x,y,w,h,ss in slots[:-1]]
p.save(OUT/'TU_Deck.pptx')
subprocess.run(['soffice','-env:UserInstallation=file:///tmp/ci12-lo','--headless','--convert-to','pdf','--outdir',str(OUT),str(OUT/'TU_Deck.pptx')],check=True);subprocess.run(['pdftoppm','-r','135','-png','-f','1','-singlefile',str(OUT/'TU_Deck.pdf'),str(OUT/'Deck')],check=True)
def b64(f):return base64.b64encode(Path(f).read_bytes()).decode()
cat=json.loads((OUT/'catalog.json').read_text());
for c in cat:
 f=OUT/c['file'];c['image']='data:image/png;base64,'+b64(f);c['size']=list(Image.open(f).size)
payload=dict(catalog=cat,slots=meta,base=b64(OUT/'TU_Deck.pptx'),preview='data:image/png;base64,'+b64(OUT/'Deck.png'),title_id=shapes[2].shape_id,subtitle_id=shapes[3].shape_id,action_ids=[shapes[x].shape_id for x in (191,193,195)],panel_ids=[shapes[x].shape_id for x in (25,112,152)])
# Resolve JSZip installed as dependency of PptxGenJS, not a network resource.
lib=Path(subprocess.check_output(['node','-p','require.resolve("pptxgenjs")'],cwd=ROOT,text=True).strip()).parent.parent/'node_modules/jszip/dist/jszip.min.js'
if not lib.exists():lib=Path(subprocess.check_output(['node','-p','require.resolve("jszip/dist/jszip.min.js")'],cwd=ROOT,text=True).strip())
html=(ROOT/'outputs_tu10/TU_Dashboard.html').read_text(); html=html.replace('</head>','<style>'+ (WEB/'composer12.css').read_text()+'</style></head>').replace('</body>','<script>'+lib.read_text().replace('</script','<\\/script')+'</script><script>'+ (WEB/'composer12.js').read_text().replace('__COMPOSER_DATA__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c'))+'</script></body>');(OUT/'TU_Dashboard.html').write_text(html); print('Built template-based dashboard')
