import {groupCounts,demo,merge,project,key,day,normalize} from './core.mjs';import {excel,read} from './io.mjs';import {setup} from './queue.mjs';
const $=id=>document.getElementById(id),el=(tag,s)=>{let e=document.createElement(tag);e.textContent=s??'';return e},button=(s,fn)=>{let b=el('button',s);b.onclick=fn;return b};
let db,space='demo',rows=[],visible=[],tab='原帖明细',page=0,base='',abort=null,logs=[];
const openDB=()=>new Promise((ok,no)=>{let r=indexedDB.open('winnie-research-03',2);r.onupgradeneeded=()=>{const d=r.result;if(!d.objectStoreNames.contains('work'))d.createObjectStore('work');d.createObjectStore('observations')};r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
async function load(k){return new Promise((ok,no)=>{let r=db.transaction('work').objectStore('work').get(k);r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)})}
async function save(k,v){return new Promise((ok,no)=>{let t=db.transaction('work','readwrite');t.objectStore('work').put(v,k);t.oncomplete=ok;t.onabort=t.onerror=()=>no(t.error)})}
function filters(){return Object.fromEntries(['platform','start','end','until','q'].map(k=>[k,$(k).value]))}
function table(headers,data){let wrap=el('div');wrap.className='scroll';let t=el('table'),h=el('tr');headers.forEach(v=>h.append(el('th',v)));t.append(h);for(let row of data){let tr=el('tr');for(let x of row){let cell=el('td');if(x instanceof Node)cell.append(x);else cell.textContent=x??'—';tr.append(cell)}t.append(tr)}wrap.append(t);return wrap}
function link(r){let b=button(r.text.slice(0,85)||r.id,()=>detail(r));b.className='link';return b}
function detail(r){let d=$('record');d.replaceChildren(el('small',r.platform+' · '+r.id),el('pre',r.text),el('p','作者：'+(r.author||'未知')+'　发布时间：'+(r.published||'未知')));if(/^https?:\/\//i.test(r.url||'')){let a=el('a','查看原始来源');a.href=r.url;a.target='_blank';a.rel='noreferrer';d.append(a)}if(r.license)d.append(el('small','　'+r.license));d.append(el('h3','观测序列'),table(['观测时间','点赞','投票净分','评论数'],r.h.map(h=>[h.observed,h.likes,h.score,h.comments])));
let family=project(rows,{until:$('until').value}).filter(x=>x.platform===r.platform&&x.post===r.post);if(r.kind==='comment'){const root=family.find(x=>x.kind==='post'),parent=family.find(x=>x.id===r.parent);if(root)d.append(button('查看所属原帖',()=>detail(root)));if(parent)d.append(button('查看上级评论',()=>detail(parent)))}let replies=family.filter(x=>x.kind==='comment'&&(r.kind==='post'?!x.parent:x.parent===r.id));if(replies.length)d.append(el('h3','直接回复 · '+replies.length),table(['回复','作者','点赞'],replies.map(x=>[link(x),x.author,x.likes])));if(!$('detail').open)$('detail').showModal()}
function paged(h,list,fn){page=Math.max(0,Math.min(page,Math.ceil(list.length/30)-1));$('view').append(table(h,list.slice(page*30,page*30+30).map(fn)));let f=el('p','共 '+list.length+' 条　');if(page)f.append(button('上一页',()=>{page--;draw()}));if((page+1)*30<list.length)f.append(button('下一页',()=>{page++;draw()}));$('view').append(f)}
function draw(){const opt=$('platform').value,names=[...new Set(rows.map(r=>r.platform))].sort();$('platform').replaceChildren(new Option('全部平台',''),...names.map(p=>new Option(p,p)));if(names.includes(opt))$('platform').value=opt;
let f=filters();visible=project(rows,f);const posts=visible.filter(r=>r.kind==='post'),cs=visible.filter(r=>r.kind==='comment');$('source').textContent=space==='demo'?'演示研究 · 手机使用反馈（合成样本，含两次观测）':'我的研究 · 数据保存在当前浏览器';$('switcher').textContent=space==='demo'?'进入我的研究':'查看演示样本';
$('cards').replaceChildren(...[['去重原帖',posts.length],['二级帖子 / 评论',cs.length],['有上级评论',cs.filter(r=>r.parent).length],['覆盖平台',new Set(visible.map(r=>r.platform)).size]].map(([s,n])=>{let d=el('div',s);d.append(el('b',n));return d}));
for(let b of $('tabs').children)b.className=b.textContent===tab?'on':'';let v=$('view');v.replaceChildren(el('h2',tab));
if(tab==='原帖明细')paged(['平台','正文','发布日期','作者','点赞','平台投票分','评论数'],posts,r=>[r.platform,link(r),day(r.published),r.author,r.likes,r.score,r.comments]);
if(tab==='评论明细')paged(['平台','评论内容','回复对象','发布时间','点赞','投票净分'],cs,r=>[r.platform,link(r),r.parent||'原帖',day(r.published),r.likes,r.score]);
if(tab==='评论动向'){let days=[...new Set(cs.flatMap(r=>r.h.map(x=>day(x.observed))))].sort();let l=el('label','比较基准日（含当日）'),input=el('input');input.type='date';input.value=base||(days.length>1?days[0]:'');input.onchange=()=>{base=input.value;page=0;draw()};l.append(input);v.append(l);if(!input.value||f.until&&input.value>f.until){v.append(el('p','选择一个不晚于观测截止日的基准日进行比较。'));return}
let old=new Map(project(rows,{...f,until:input.value}).filter(r=>r.kind==='comment').map(r=>[key(r),r])),ch=cs.map(r=>{let b=old.get(key(r));return {r,b,g:b&&b.observed!==r.observed&&r.likes!=null&&b.likes!=null?r.likes-b.likes:null}});ch.sort((a,b)=>(b.g??-Infinity)-(a.g??-Infinity));v.append(el('p','基准日已知 '+old.size+' 条；后续首次观察 '+ch.filter(x=>!x.b).length+' 条。补采旧评论也计入首次观察。'));paged(['平台','评论','观测状态','基准赞','最新赞','点赞净变化'],ch,x=>[x.r.platform,link(x.r),!x.b?'首次观察':x.b.observed===x.r.observed?'未再观测':'已复查',x.b?.likes,x.r.likes,x.g])}
if(tab==='分布与导出'){v.append(el('h3','国内外样本对照'),table(['媒体组','去重原帖','评论与回复'],groupCounts(visible)));let map=new Map();for(const r of visible){let k=(day(r.published)||'日期未知')+' / '+r.platform,a=map.get(k)||[0,0];a[r.kind==='post'?0:1]++;map.set(k,a)}v.append(button('导出 Excel',()=>excel(visible,f)),button('导出 PPT',async()=>{try{const p=new pptxgen();p.layout='LAYOUT_WIDE';let s=p.addSlide();s.addText('原帖与评论分布',{x:.6,y:.45,w:12,h:.6,fontSize:30,color:'175746'});let labels=[...new Set(visible.map(x=>x.platform))];if(labels.length)s.addChart(p.ChartType.bar,[{name:'原帖',labels,values:labels.map(k=>posts.filter(x=>x.platform===k).length)},{name:'评论',labels,values:labels.map(k=>cs.filter(x=>x.platform===k).length)}],{x:1,y:1.4,w:11,h:4.7,showLegend:true,chartColors:['295f46','9fbe85']});s.addText((space==='demo'?'合成演示数据':'本机数据')+' ｜ '+JSON.stringify(f),{x:.7,y:6.4,w:12,h:.4,fontSize:11});await p.writeFile({fileName:'研究简报.pptx'})}catch(e){$('notice').textContent=e.message}}),table(['日期 / 平台','原帖','评论'],[...map].sort().map(([k,x])=>[k,...x])))}
if(tab==='采集记录')v.append(table(['时间','检索','结果'],(space==='mine'?logs:[]).slice().reverse().map(x=>[x.time,x.q,x.result])))}
function reset(){for(const k of ['platform','start','end','until','q'])$(k).value='';base='';page=0}
async function switchTo(s){space=s;rows=s==='demo'?demo():(await mine());reset();await save('space',s);draw()}
for(let name of ['原帖明细','评论明细','评论动向','分布与导出','采集记录'])$('tabs').append(button(name,()=>{tab=name;page=0;draw()}));
for(let k of ['platform','start','end','until','q'])$(k).oninput=()=>{page=0;draw()};$('clear').onclick=()=>{reset();draw()};$('open').onclick=()=>$('input').showModal();document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());$('switcher').onclick=()=>switchTo(space==='demo'?'mine':'demo');
$('share').onclick=async()=>{try{await navigator.clipboard.writeText(location.origin+'/');$('notice').textContent='已复制工作台链接。导入数据通过研究快照单独分享。'}catch{$('notice').textContent=location.origin+'/'}};
$('backup').onclick=()=>{let a=el('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({version:3,rows})],{type:'application/json'}));a.download='研究快照.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)};
async function mine(){
 return new Promise((resolve,reject)=>{const req=db.transaction('observations').objectStore('observations').getAll();req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)})
}
async function storeRows(batch){
 const records=batch.map(normalize);await new Promise((resolve,reject)=>{const tx=db.transaction('observations','readwrite'),s=tx.objectStore('observations');for(const r of records)s.put(r,key(r)+r.observed);tx.oncomplete=resolve;tx.onabort=tx.onerror=()=>reject(tx.error)})
}
async function append(batch){await storeRows(batch);rows=await mine()}
$('file').onchange=async()=>{try{let batch=await read($('file').files[0]);if(space==='demo')await switchTo('mine');await append(batch);draw();$('progress').textContent='已读取 '+batch.length+' 条观测'}catch(e){$('progress').textContent=e.message}finally{$('file').value=''}};
try{db=await openDB();const legacy=await load('mine');if(legacy?.length){await storeRows(legacy);await save('mine',[])}logs=await load('runs')||[];await switchTo('mine')}catch(e){rows=[];space='mine';draw();$('notice').textContent='本机数据存储不可用：'+e.message}

$('switcher').hidden=true;
setup({
 ready:()=>!!db,
 begin:async()=>{if(space==='demo')await switchTo('mine');$('switcher').disabled=$('file').disabled=true},
 write:storeRows,
 finish:async()=>{rows=await mine();$('switcher').disabled=$('file').disabled=false;draw()},
 log:async entry=>{logs.push(entry);await save('runs',logs)}
});
