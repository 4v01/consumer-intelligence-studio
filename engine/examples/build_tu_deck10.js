const pptxgen=require('pptxgenjs'),fs=require('fs'),path=require('path');
const root=path.resolve(__dirname,'..'),out=path.join(root,'outputs_tu10'),d=JSON.parse(fs.readFileSync(path.join(out,'deck_data.json'))),tok=JSON.parse(fs.readFileSync(path.join(__dirname,'web/tokens.json')));
const C=Object.fromEntries(Object.entries(tok).filter(([k,v])=>typeof v==='string').map(([k,v])=>[k,v.slice(1)]));
const pptx=new pptxgen(); pptx.layout='LAYOUT_WIDE'; pptx.author='Consumer Intelligence'; pptx.company='OpenAI';
const slide=pptx.addSlide(); slide.background={color:C.background}; const F='Noto Sans CJK SC';
function text(v,x,y,w,h,z=10,c=C.ink,b=false,ex={}){slide.addText(String(v),{x,y,w,h,fontFace:F,fontSize:z,color:c,bold:b,margin:0,fit:'shrink',valign:'mid',...ex})}
function rect(x,y,w,h,c,line=C.line){if(w>0&&h>0)slide.addShape(pptx.ShapeType.roundRect,{x,y,w,h,rectRadius:.08,line:{color:line,width:.5},fill:{color:c}})}
function flat(x,y,w,h,c){if(w>0&&h>0)slide.addShape(pptx.ShapeType.rect,{x,y,w,h,line:{transparency:100},fill:{color:c}})}
function panel(x,y,w,h){slide.addShape(pptx.ShapeType.roundRect,{x,y,w,h,rectRadius:.12,line:{color:C.line,width:.5},fill:{color:C.surface}})}
function line(x,y,w,h=0,c=C.line,wt=.7){slide.addShape(pptx.ShapeType.line,{x,y,w,h,line:{color:c,width:wt}})}
function dot(x,y,d,c){slide.addShape(pptx.ShapeType.ellipse,{x:x-d/2,y:y-d/2,w:d,h:d,line:{color:C.surface,width:.6},fill:{color:c}})}
function mix(a,b,f){return [0,2,4].map(i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-f)+parseInt(b.slice(i,i+2),16)*f).toString(16).padStart(2,'0')).join('').toUpperCase()}
function cube(x,y,w,h,color){ const dx=.06, topH=.06, sideW=.06; flat(x,y-h,w,h,color); flat(x+dx,y-h-topH,w,topH,mix(color,'FFFFFF',.35)); flat(x+w,y-h+topH/4,sideW,h,mix(color,'000000',.18)); }
const short={'触控与显示':'触控','影像与相机':'影像','价格与维修':'价格','供货与售后':'供货','升级与设计':'升级','系统与连接':'系统','发热与电池':'电池','做工与耐用':'做工','宣传与预期':'宣传','功能可用性':'可用'};
text('CONSUMER INTELLIGENCE   /   IPHONE 16 NPI',.35,.17,9,.22,10,C.muted,true); text('TU STAGE 10  ·  22–24 SEP 2024',10,.17,2.98,.22,10,C.muted,false,{align:'right'});
text('让页面更像 dashboard，也让 deck 更像一页“摆忙但能读”的 client slide',.35,.45,12.4,.5,23,C.ink,true);
text('新版把“问题声量 × 日期”做成伪 3D 热力图，并新增饼图，补充图表层次。',.36,.96,12.4,.25,11.2,C.muted);
const kpis=[[d.n,'总 Buzz','原始帖子'],[`${(100*d.tu['-1']/d.n).toFixed(1)}%`,'TU 负面','非真实故障率'],[d.issue_posts,'问题帖',`${d.issue_units} 帖×主题单元`],[d.aspect_posts,'ABSA 覆盖帖',`${d.aspect_n} 项定向观察`],[d.events,'报道家族',`${d.event_posts} 条关联帖`]];
kpis.forEach(([v,l,s],i)=>{let x=.35+2.55*i; panel(x,1.35,2.43,.84); text(l,x+.15,1.43,2.13,.16,9,C.muted); text(v,x+.15,1.60,2.13,.30,22,i===1?C.negative:C.ink,true); text(s,x+.15,1.96,2.13,.14,8.5,C.muted)});

// Left block
panel(.35,2.33,4.55,4.32); text('01  问题规模与时间结构',.52,2.48,4.2,.26,14,C.ink,true); text('主题排名中蓝色部分为已有原文片段；下方为 Top 6 × 日期 伪 3D 热力图。',.52,2.80,4.05,.16,8.5,C.muted);
const top=Object.entries(d.topics).sort((a,b)=>b[1]-a[1]); const max=top[0][1];
top.slice(0,6).forEach(([k,v],j)=>{let y=3.04+j*.225,span=d.span_topics[k]||0; text(k,.52,y,1.35,.18,8.5); flat(1.98,y+.05,2.10*span/max,.10,C.blue); flat(1.98+2.10*span/max,y+.05,2.10*(v-span)/max,.10,'D8DCE2'); text(`${v}`,4.22,y,.42,.18,8.8,C.ink,true,{align:'right'})});
line(.52,4.47,4.0); text('Top 6 主题 × 日期 / 3D 热力图',.52,4.55,3.2,.18,10,C.ink,true);
const hx=1.88, colW=.72, baseY=6.16, hm=Math.max(...Object.values(d.heatmap).flat()); d.dates.forEach((day,j)=>text(day.slice(5),hx+j*colW,4.82,colW-.03,.15,8,C.muted,false,{align:'center'}));
Object.entries(d.heatmap).forEach(([topic,vals],i)=>{let rowY=5.09+i*.26; text(short[topic]||topic,.53,rowY+.08,1.20,.16,8.1,C.muted); vals.forEach((v,j)=>{let h=.06+.32*v/hm; cube(hx+j*colW,rowY+.35,.42,h,mix('D8EAFE',C.blue,.18+.72*(v/hm))); text(v,hx+j*colW-.01,rowY+.37-h-.12,.44,.12,7.5,C.ink,true,{align:'center'})})});

// Middle top scatter
panel(5.04,2.33,4.10,2.33); text('02  声量 ≠ 亲述体验',5.20,2.48,3.7,.26,14,C.ink,true); text('横轴：问题单元数；纵轴：含亲述线索的单元占比',5.20,2.78,3.65,.16,8.4,C.muted);
const px=5.60,py=3.05,pw=3.10,ph=1.10; for(let j=0;j<=2;j++){let yy=py+ph*(1-j/2); line(px,yy,pw,0,'E2E5EA'); text(j*50+'%',5.18,yy-.07,.34,.14,7.8,C.muted,false,{align:'right'})} for(let j=0;j<=4;j++){let xx=px+pw*j/4; text(j*10,xx-.09,py+ph+.03,.18,.14,7.8,C.muted,false,{align:'center'})} line(px,py,0,ph);
const offsets={'触控':[.03,-.18],'影像':[.08,-.18],'价格':[.07,.01],'供货':[.11,-.11],'升级':[-.36,-.18],'系统':[-.39,-.12],'电池':[.05,-.18],'做工':[-.34,-.16]};
d.evidence_scatter.forEach(q=>{let k=short[q.topic],x=px+pw*q.buzz/40,y=py+ph*(1-q.direct/Math.max(1,q.buzz)),co=['触控','影像'].includes(k)?C.blue:['供货','系统'].includes(k)?C.positive:C.neutral; dot(x,y,.115,co); let [dx,dy]=offsets[k]||[.03,.03]; text(k,x+dx,y+dy,.38,.13,7.8,co,true)});
text('供货、系统更像体验问题；触控更偏传播话题。',5.20,4.28,3.72,.17,8.7,C.ink,true);

// Middle bottom pie
panel(5.04,4.79,4.10,1.86); text('03  ABSA 情感结构',5.20,4.94,3.5,.24,14,C.ink,true); text('按定向属性观察统计；仅用于体验结构拆解。',5.20,5.22,3.5,.14,8.3,C.muted);
const polar=d.aspect_polarity||{}; const labels=Object.keys(polar), values=labels.map(k=>polar[k]);
slide.addChart(pptx.ChartType.pie,[{name:'ABSA',labels,values}],{x:5.15,y:5.28,w:1.55,h:1.12,showLegend:false,showTitle:false,showValue:false,showPercent:false,chartColors:['2D7FF9','34C759','FF9F0A','8E8E93','FF3B30']});
labels.forEach((k,i)=>{let y=5.34+i*.18,c=['2D7FF9','34C759','FF9F0A','8E8E93','FF3B30'][i%5]; flat(6.98,y+.04,.08,.08,c); text(k,7.10,y,.76,.15,8.2,C.muted); text(values[i],7.82,y,.40,.15,8.5,C.ink,true,{align:'right'})});

// Right block
panel(9.28,2.33,3.70,4.32); text('04  情感口径与传播边界',9.45,2.48,3.35,.26,14,C.ink,true);
[['ti','TI 原始标签'],['tu','TU 历史复验']].forEach((row,j)=>{let key=row[0],label=row[1],y=2.86+j*.54,x=9.45,w=3.05; text(label,9.45,y,.98,.15,8.6,C.muted,true); [['-1','FF453A'],['0','8E8E93'],['1','34C759'],['2','FF9F0A'],['9','B0B7C3']].forEach(([k,c])=>{let v=d[key][k]||0; flat(x,y+.21,w*v/d.n,.16,c); x+=w*v/d.n}); text(`${(100*(d[key]['-1']||0)/d.n).toFixed(1)}% 负面`,9.45,y+.40,3.10,.14,8.2,C.ink)});
line(9.45,4.02,3.12); text('每日 Buzz',9.45,4.10,1.2,.16,10,C.ink,true); let bm=Math.max(...d.daily); d.daily.forEach((v,i)=>{let x=9.69+i*.93,bh=.80*v/bm; flat(x,5.28-bh,.58,bh,i===1?C.blue:'CBD7E4'); text(v,x,5.28-bh-.15,.58,.12,8.3,C.ink,true,{align:'center'}); text(d.dates[i].slice(5),x,5.34,.58,.13,7.8,C.muted,false,{align:'center'})});
line(9.45,5.52,3.12); text('报道家族 / 事件边界',9.45,5.61,1.8,.16,10,C.ink,true); text(`${d.events} 个家族 / ${d.event_posts} 条关联帖`,9.45,5.87,2.6,.22,12,C.blue,true); text('只代表已复核候选，不代表全部传播事件。',9.45,6.14,3.1,.14,8.1,C.muted);
slide.addChart(pptx.ChartType.pie,[{name:'Evidence',labels:['原文片段','历史编码'],values:[d.spans,d.issue_units-d.spans]}],{x:11.00,y:5.55,w:1.65,h:.95,showLegend:false,showValue:false,showPercent:false,chartColors:['2D7FF9','D8DCE2']}); text('问题证据来源',11.12,6.42,1.35,.12,7.8,C.muted,false,{align:'center'});

flat(.35,6.84,12.63,.03,C.blue); text('PRODUCT',.35,6.94,1.0,.14,8.4,C.blue,true); text('系统与交付摩擦应尽快验证',1.33,6.90,3.25,.18,10.2,C.ink,true); text('MARKETING',4.65,6.94,1.0,.14,8.4,C.blue,true); text('影像与升级价值需单独表述',5.78,6.90,2.65,.18,10.2,C.ink,true); text('PR',8.77,6.94,.35,.14,8.4,C.blue,true); text('把传播话题与亲述体验拆开',9.16,6.90,3.82,.18,10.2,C.ink,true);
text('Source: AC Quiz · TU 历史定向快照 · 非全量人工金标准 · 多标签问题单元与帖子数分开统计。',.35,7.20,12.63,.13,8,C.muted);

pptx.writeFile({fileName:path.join(out,'TU_Deck.pptx')});
