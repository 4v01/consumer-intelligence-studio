const pptxgen=require('pptxgenjs'),fs=require('fs'),path=require('path');
const P=process.argv[2]||path.join(__dirname,'../outputs');
const read=n=>JSON.parse(fs.readFileSync(path.join(P,n),'utf8'));
const D=read('data.json'),S=read('summary.json'),CH=read('charts.json');
if(S.mode!=='TI'||S.total!==1000||S.sentiment['-1']!==540||S.coded!==99)throw Error('Case-specific TI narrative: review copy before using a different dataset or TU.');
const ppt=new pptxgen();ppt.layout='LAYOUT_WIDE';ppt.author='Consumer Intelligence';ppt.subject='iPhone 16 NPI / TI';const s=ppt.addSlide();s.background={color:'FFFFFF'};
const C={ink:'20272D',nav:'17364B',mut:'65727C',line:'DCE4E8',bg:'F3F6F7',red:'B55743',blue:'4E7891',pale:'DCE3E7',gold:'B89570',white:'FFFFFF'};
const font='Noto Sans CJK SC',pct=(n,d)=>(100*n/d).toFixed(1)+'%',neg=S.sentiment['-1'];
function t(v,x,y,w,h,size=10,o={}){s.addText(String(v),{x,y,w,h,fontFace:font,fontSize:size,margin:0,color:C.ink,breakLine:false,vertAlign:'mid',...o})}
function rect(x,y,w,h,color){s.addShape(ppt.ShapeType.rect,{x,y,w,h,line:{color,transparency:100},fill:{color}})}
function line(x,y,w,h=0){s.addShape(ppt.ShapeType.line,{x,y,w,h,line:{color:C.line,width:.8}})}
function stack(x,y,w,h,vs,cs,max){let at=x;vs.forEach((v,i)=>{if(v){rect(at,y,w*v/max,h,cs[i]);at+=w*v/max}})}
function section(n,label,x,y,w){t(n,x,y,.30,.24,11,{bold:true,color:C.red});t(label,x+.36,y,w-.36,.24,13.5,{bold:true,color:C.nav});line(x,y+.34,w)}
function sub(g){return Object.entries(S.subs[g]).sort((a,b)=>b[1]-a[1])}
function ev(g,k){return S.evidence[g][k]||0}
const first='亲述／测试线索',report='报道／转述线索',other='其他／未区分';
const quote=(id,q)=>{const p=D.find(x=>x.id===id);if(!p||!(p.headline+' '+p.content).includes(q))throw Error('Quote mismatch '+id);return p.platform.replace(' APP','').replace('APP','')};
// Editorial headline and single KPI strip; no equal-weight dashboard card grid.
rect(0,0,13.333,.075,C.nav);t('CONSUMER INTELLIGENCE  /  IPHONE 16 NPI',.30,.19,8,.21,9.5,{bold:true,charSpacing:1.1,color:C.nav});t('中国社媒   |   2024.09.22–09.24   |   TI',9.0,.19,4.02,.21,9.2,{align:'right',color:C.mut});
t('触控引发传播疑虑，系统与交付暴露使用旅程摩擦',.30,.47,12.72,.46,24,{bold:true});
t('新品初期应分开处理报道驱动的功能风险、亲述体验问题与电池安全舆情。',.32,.99,12.55,.25,11.1,{color:C.mut});
rect(.30,1.36,12.72,.77,C.bg);
const kpis=[[S.total.toLocaleString('en-US'),'总声量 / Buzz'],[pct(neg,S.total),neg+' 帖原始负面标签'],[S.coded+' 帖','明确问题 · '+pct(S.coded,neg)+' / 负面'],[S.safety+' 帖','电池安全相关讨论']];
kpis.forEach(([v,l],i)=>{let x=.48+i*3.15;t(v,x,1.44,2.85,.36,23,{bold:true,color:i===1?C.red:C.nav});t(l,x,1.84,2.83,.18,9.2,{color:C.mut});if(i<3)line(x+2.91,1.50,0,.48)});
// Main content. Asymmetrical three-column editorial composition.
const A=.30,B=4.48,E=9.64;line(4.28,2.32,0,3.80);line(9.43,2.32,0,3.80);
section('01','负面驱动因素',A,2.30,3.77);t('定向编码 · 按问题 Buzz 排序 / n=540',A,2.69,3.78,.19,9,{color:C.mut});
const rows=CH.drivers.rows;let max=Math.max(...rows.map(r=>r.total));
rows.forEach((r,i)=>{const y=2.99+i*.285;let e=Object.fromEntries(CH.drivers.columns.map((k,j)=>[k,r.values[j]]));t(r.key,A,y,1.24,.21,10.1,{bold:i===0});stack(A+1.25,y+.04,1.95,.145,[e[first]||0,e[report]||0,e[other]||0],[C.red,C.blue,C.pale],max);t(r.total,A+3.25,y,.43,.21,10.5,{bold:true,align:'right'})});
[[C.red,'亲述/测试'],[C.blue,'报道/转述'],[C.pale,'其他']].forEach(([c,l],i)=>{let x=A+i*1.19;rect(x,5.37,.10,.10,c);t(l,x+.15,5.32,1.00,.21,8.5,{color:C.mut})});
const un=neg-S.coded-S.only_safety;
t('编码覆盖 · '+S.coded+' / '+neg,A,5.66,3.77,.20,9.8,{bold:true,color:C.nav});stack(A,5.94,3.76,.13,[S.coded,S.only_safety,un],[C.red,C.gold,C.pale],neg);t('问题 '+S.coded+'   |   仅安全 '+S.only_safety+'   |   尚未归类 '+un,A,6.09,3.77,.17,8.4,{color:C.mut});
// Center: contrast of evidence and three specific insights, with compact microcharts.
section('02','重点问题：声量不等于体验证据',B,2.30,4.74);
const focus=[['触控与显示','报道驱动',636,'屏幕不灵、断触、无响应、打字卡','断触/无响应 '+S.subs['触控与显示']['断触／无响应']+' 帖；优先复现单手操作与边缘触控。'],['系统与连接','亲述集中',14,'已经传4个小时了，连一半都没到','卡顿 '+S.subs['系统与连接']['应用／系统卡顿']+' 帖、迁移/激活 '+S.subs['系统与连接']['迁移／激活']+' 帖；关注首次使用。'],['影像与相机','创新体验',970,'想过不好用,没想过这么难用!','相机键 '+S.subs['影像与相机']['相机键交互']+' 帖；区分学习成本与功能稳定性。']];
focus.forEach(([g,badge,id,q,ins],i)=>{let y=2.75+i*1.14;let n=S.groups[g],f=ev(g,first),r=ev(g,report),o=ev(g,other);let pl=quote(id,q);t(g,B,y,1.74,.25,12.2,{bold:true,color:C.nav});t(n+' 帖 · '+badge,B+1.85,y,2.86,.25,10.2,{bold:true,color:i===0?C.blue:C.red,align:'right'});stack(B,y+.32,2.30,.12,[f,r,o],[C.red,C.blue,C.pale],n);t('亲述 '+f+'  /  报道 '+r,B+2.45,y+.26,2.26,.23,9.2,{color:C.mut,align:'right'});t(ins,B,y+.52,4.74,.22,9.5,{bold:true});t('“'+q+'”',B,y+.79,4.04,.20,9.1,{italic:true,color:C.mut});t('#'+id,B+4.06,y+.79,.64,.20,8.3,{color:C.mut,align:'right',hyperlink:{url:D.find(x=>x.id===id).url}});if(i<2)line(B,y+1.07,4.74)});
// Right: context, trajectory, exposure and business issue.
section('03','传播与商业体验',E,2.30,3.38);
const daily=Object.entries(S.daily).sort();let mx=Math.max(...daily.map(([_,m])=>Object.values(m).reduce((a,b)=>a+b,0)));t('观察期声量 / 总帖数',E,2.69,3.38,.18,9,{color:C.mut});
daily.forEach(([d,m],i)=>{let x=E+.20+i*1.02,n=Object.values(m).reduce((a,b)=>a+b,0),h=.65*n/mx;rect(x,3.66-h,.52,h,i===1?C.blue:C.pale);t(n,x-.15,3.66-h-.22,.82,.18,10,{align:'center',bold:true});t(d.slice(5),x-.15,3.73,.82,.17,8.6,{align:'center',color:C.mut})});line(E,3.66,3.30);
const ps=S.platforms.slice(0,5);let we=D.filter(p=>p.platform==='新浪微博'&&p.sentiment===-1&&p.tags.length).length;let red=D.filter(p=>p.platform==='小红书 APP');t('渠道差异',E,4.05,3.38,.21,11,{bold:true,color:C.nav});t('抖音贡献 '+pct(ps[0][1],S.total)+' 总声量；微博问题编码 '+we+' 帖；小红书原始负面 '+pct(red.filter(p=>p.sentiment===-1).length,red.length)+'。',E,4.30,3.38,.48,9.4);
let safe=D.filter(p=>p.safety),sv=['新浪微博','今日头条'].map(g=>safe.filter(p=>p.platform===g).length);t('安全话题  |  '+pct(sv[0]+sv[1],S.safety)+' 集中于微博/头条',E,4.89,3.38,.20,10.5,{bold:true,color:C.nav});stack(E,5.18,3.37,.15,[...sv,S.safety-sv[0]-sv[1]],[C.blue,C.gold,C.pale],S.safety);t('微博 '+sv[0]+'   头条 '+sv[1]+'   其他 '+(S.safety-sv[0]-sv[1]),E,5.38,3.38,.18,8.8,{color:C.mut});t('价格/维修 '+S.groups['价格与维修']+' 帖：价格波动 '+S.subs['价格与维修']['价格波动']+'、维修费 '+S.subs['价格与维修']['维修费用']+'；供货/售后 '+S.groups['供货与售后']+' 帖，发货等待/缺货 '+S.subs['供货与售后']['发货等待／缺货']+'。',E,5.67,3.38,.52,9.4);
// Closing action band: editorial takeaway, three owners, not more tables.
rect(.30,6.40,12.72,.67,C.nav);t('行动优先级',.46,6.49,1.38,.43,12,{bold:true,color:C.white});
[['产品','验证触控与系统初始化'],['市场','解释新功能与购买维修成本'],['PR','安全议题独立监测与回应']].forEach(([a,b],i)=>{let x=1.95+i*3.60;t(a,x,6.48,3.40,.19,9,{bold:true,color:'CAD9E2'});t(b,x,6.73,3.40,.19,10,{bold:true,color:C.white})});
t('来源：AC Quiz(1).xlsx / NPI - iPhone。Buzz=采集记录；TI情感未校正；问题为定向多标签编码，非完整投诉；证据类型未核验；安全话题含辟谣。',.31,7.19,12.69,.18,7.6,{color:C.mut});
ppt.writeFile({fileName:path.join(P,'TI_Pro.pptx')});
