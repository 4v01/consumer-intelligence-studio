/* Studio workspace boundary and scope-aware diagnostic charts. No external CDN. */
const workspaceStates=new Map();
function switchWorkspace(basis){
  workspaceStates.set(state.sentiment_basis==='sentiment_c'?'ti':'tu',{...state,tab:state.tab==='compare'?'overview':state.tab});
  const key=basis==='sentiment_c'?'ti':'tu';
  const saved=workspaceStates.get(key)||{...state,tab:'overview',date:'',platform:'',sentiment:'',other_sentiment:'',topic:'',subtopic:'',evidence:'',q:'',page:0,row:'platform',col:'sentiment',metric:'count'};
  response=null;lastRequest=null;
  go({...saved,sentiment_basis:basis});
}
viewInfo.compare=['TI / TU 交叉验证','同一批原帖的标签迁移、人工复核与问题证据；变化不代表准确率提升。','table-search'];
viewInfo.gallery=['分析图表库','按当前筛选范围重算；聚类沿用全量拟合标签，便于比较子集。','chart-bar'];
function chartBars(items,color='#0071e3'){
  const max=Math.max(1,...items.map(x=>x[1]));
  return `<svg viewBox="0 0 640 ${Math.max(90,items.length*31+20)}" role="img" aria-label="条形图">${items.map(([k,v],j)=>`<text x="4" y="${j*31+25}" font-size="13">${esc(String(k).slice(0,22))}</text><rect x="210" y="${j*31+9}" width="${350*v/max}" height="18" rx="5" fill="${color}"/><text x="${220+350*v/max}" y="${j*31+24}" font-size="12">${esc(v)}</text>`).join('')}</svg>`;
}
function pairedRows(posts){return posts.filter(p=>['-1','0','1','2','9'].includes(String(p.revised_sentiment)))}
function transitionTable(posts){
 const paired=pairedRows(posts), ks=['-1','0','1','2','9'];
 return table(['TI → TU',...ks.map(k=>labelCN[k])],ks.slice(0,3).map(a=>[labelCN[a],...ks.map(b=>{
 const n=paired.filter(p=>String(p.sentiment_c)===a&&String(p.revised_sentiment)===b).length;
 return `<button class="transition-cell" data-transition="${a},${b}" style="background:rgba(0,113,227,${.04+.65*n/Math.max(1,paired.length)})">${n}</button>`;
 })]));
}
function renderComparison(posts){
 const ps=pairedRows(posts),changed=ps.filter(p=>String(p.sentiment_c)!==String(p.revised_sentiment)),tn=ps.filter(p=>String(p.sentiment_c)==='-1').length,un=ps.filter(p=>String(p.revised_sentiment)==='-1').length;
 const ids=new Set(posts.map(p=>+p.id)), issues=filteredIssues(ids), by=Object.entries(counts(issues,i=>i.topic)).sort((a,b)=>b[1]-a[1]);
 return `<div class="top-grid"><section class="panel span-12"><h2>同帖配对 · ${ps.length} 帖</h2><p>当前筛选：${esc(basisName())}。差异为标签变化；没有独立金标准时不计算准确率。</p><div class="cardgrid">${kpi('TI 负面',tn,pct(tn,ps.length))}${kpi('TU 负面',un,pct(un,ps.length))}${kpi('标签变更',changed.length,pct(changed.length,ps.length))}${kpi('负面率变化',ps.length?((un-tn)/ps.length*100).toFixed(1)+' pp':'—','配对样本共同分母')}</div></section>
 <section class="panel span-12"><h2>情感迁移矩阵</h2><p>点击数字查看对应原帖。</p>${transitionTable(posts)}</section>
 <section class="panel span-12"><h2>问题 → 证据 → 原帖</h2><p>问题编码来自 TU，独立于帖子整体情感；下表的“原文片段”按问题单元计数。</p>${table(['主题','问题单元','原文片段','TI 负面帖','TU 负面帖','证据入口'],by.map(([topic,n])=>{const rows=issues.filter(i=>i.topic===topic),pids=new Set(rows.map(i=>+i.post_id)),xs=ps.filter(p=>pids.has(+p.id));return [esc(topic),n,rows.filter(i=>i.has_span).length,xs.filter(p=>String(p.sentiment_c)==='-1').length,xs.filter(p=>String(p.revised_sentiment)==='-1').length,rows.slice(0,3).map(i=>linkPost(i.post_id)).join(' ')];}))}</section>
 <section class="panel span-12"><h2>标签变更明细</h2><button id="exportTransitions">导出全部变更 CSV</button>${table(['原帖','TI','历史 TU','当前 TU','当前来源'],changed.slice(0,100).map(p=>[linkPost(p.id),labelCN[p.sentiment_c],labelCN[p.historical_sentiment??p.revised_sentiment],labelCN[p.revised_sentiment],esc(p.sentiment_source)]))}<p>页面显示前 100 条；导出保留全部。</p></section>
 <section class="panel span-12"><h2>统计检验</h2><p>在「数据工具 → 本地直接重算」或 JSON 往返后查看当前范围的精确 McNemar 检验与平台卡方检验。转载相关性和抽样偏差会限制解释。</p>${response?.diagnostics&&FILTER_KEYS.every(k=>(response.filters[k]||'')===(state[k]||''))?table(['指标','结果'],[['配对负面变化精确 p',response.diagnostics.mcnemar.p_value??'无不一致配对'],['平台 Cramér V',response.diagnostics.platform_association.cramers_v??'不可估计'],['平台卡方 p',response.diagnostics.platform_association.p_value??'样本稀疏或维度不足'],['离开负面 / 进入负面',response.diagnostics.mcnemar.left_negative+' / '+response.diagnostics.mcnemar.entered_negative]]):'<p>尚未计算当前范围。</p>'}</section></div>`;
}
let galleryChoice='all';
function renderGallery(posts){
 const sorted=xs=>Object.entries(xs).sort((a,b)=>b[1]-a[1]);
 const cards=[];const add=(id,title,body,note)=>cards.push({id,title,body,note});
 add('sentiment','情感构成 · 条形',chartBars(sorted(counts(posts,p=>labelCN[sentimentOf(p)]))),'当前口径，按帖子计数');
 add('donut','情感构成 · 环形',pie(counts(posts,p=>LABEL[sentimentOf(p)])),'与条形图相同数据，不同展示');
 add('platform','平台声量',chartBars(sorted(counts(posts,p=>p.platform))),'平台总帖数');
 add('date','每日声量',chartBars(Object.entries(counts(posts,p=>p.date)).sort()),'观测日期，无插值预测');
 const days=unique(posts.map(p=>p.date)).sort();
 add('trend','每日负面率',chartBars(days.map(d=>{const xs=posts.filter(p=>p.date===d);return [d,+(100*xs.filter(p=>sentimentOf(p)==='-1').length/xs.length).toFixed(1)]})),'百分比，每日各自分母');
 add('length','文本长度分布',chartBars([[0,50],[50,100],[100,300],[300,1000],[1000,Infinity]].map(([a,b])=>[`${a}–${b===Infinity?'∞':b} 字`,posts.filter(p=>{const n=(p.headline+' '+p.content).length;return n>=a&&n<b}).length])),'标题与正文字符数，区间左闭右开');
 add('interval','平台负面率与区间',renderChannelComparison(posts),'Wilson 95% 区间；帖子独立是假设');
 const seg=D.segmentation;
 if(seg?.k){const idx=new Map(D.posts.map((p,j)=>[+p.id,j])), selected=posts.map(p=>seg.labels[idx.get(+p.id)]).filter(v=>v!==null);
 add('cluster-size','聚类规模',chartBars(sorted(counts(selected,k=>'簇 '+k))),'当前子集在全量语料拟合簇中的分布；不是重新拟合');
 add('cluster-k','K 候选轮廓系数',chartBars(Object.entries(seg.scores).map(([k,v])=>['K = '+k,+v.toFixed(4)])),'全量拟合诊断，选择 K='+seg.k+'；分数越高表示更清晰的分离');
 let cursor=0;const points=D.posts.map((p,j)=>seg.labels[j]===null?null:{id:+p.id,c:seg.labels[j],xy:seg.projection[cursor++]}).filter(p=>p?.xy);const keep=new Set(posts.map(p=>+p.id)), visible=points.filter(p=>keep.has(p.id));
 const xs=points.map(p=>p.xy[0]),ys=points.map(p=>p.xy[1]),xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
 add('cluster-map','文本簇 · LSA 投影',`<svg viewBox="0 0 640 340" role="img" aria-label="聚类二维投影">${visible.map(p=>`<circle cx="${20+600*(p.xy[0]-xmin)/(xmax-xmin||1)}" cy="${320-300*(p.xy[1]-ymin)/(ymax-ymin||1)}" r="3" opacity=".65" fill="hsl(${p.c*47} 65% 45%)"><title>#${p.id} · 簇 ${p.c}</title></circle>`).join('')}</svg>`,'前两维 LSA 仅作投影；聚类在更多维度拟合，二维重叠不等于模型失败');
 add('cluster-sentiment','簇内负面率',chartBars(Array.from({length:seg.k},(_,k)=>{const ps=posts.filter(p=>seg.labels[idx.get(+p.id)]===k);return ['簇 '+k+' · n='+ps.length,ps.length?+(100*ps.filter(p=>sentimentOf(p)==='-1').length/ps.length).toFixed(1):0]})),'当前情感口径；空簇显示 0 且 n=0，不解释为零风险');
 }
 return `<div class="gallery-toolbar"><label>选择图表 <select id="galleryChoice"><option value="all">全部图表</option>${cards.map(c=>`<option value="${c.id}" ${galleryChoice===c.id?'selected':''}>${c.title}</option>`).join('')}</select></label><p>图表随筛选重算，支持单独下载 SVG；报告组装仍使用已校验的 PPT 图库。</p></div><div class="top-grid">${cards.filter(c=>galleryChoice==='all'||c.id===galleryChoice).map(c=>`<section class="panel span-6 gallery-card"><h2>${c.title}</h2><p>${c.note}</p>${c.body}${c.body.includes('<svg')?'<button data-svg="'+c.id+'">下载 SVG</button>':''}</section>`).join('')}</div>`;
}
function bindInsights(posts){
 $('workspaceModes').innerHTML=`<div class="mode-tabs" role="group" aria-label="数据工作区"><button data-workspace="sentiment_c" data-basis="sentiment_c" aria-pressed="${state.tab!=='compare'&&state.sentiment_basis==='sentiment_c'}">TI 原始分析</button><button data-workspace="" data-basis="" aria-pressed="${state.tab!=='compare'&&state.sentiment_basis!=='sentiment_c'}">TU + 人工复核</button><button id="compareWorkspace" aria-pressed="${state.tab==='compare'}">交叉验证</button></div><p>${state.sentiment_basis==='sentiment_c'?'保留原始标签，独立筛选。':'模型复验与已应用的人工修订；原始 TI 保持不变。'}</p>`;
 document.querySelectorAll('[data-workspace]').forEach(b=>b.onclick=()=>switchWorkspace(b.dataset.workspace));
 $('compareWorkspace').onclick=()=>go({tab:'compare',page:0});
 for(const id of ['nav','mobileViews']){const b=document.createElement('button');b.textContent='分析图表库';b.className='gallery-nav';b.onclick=()=>go({tab:'gallery'});$(id).append(b)}
 if($('galleryChoice'))$('galleryChoice').onchange=e=>{galleryChoice=e.target.value;render()};
 document.querySelectorAll('[data-transition]').forEach(b=>b.onclick=()=>{const [ti,tu]=b.dataset.transition.split(',');explorerView='records';go({tab:'explorer',sentiment:state.sentiment_basis==='sentiment_c'?ti:tu,other_sentiment:state.sentiment_basis==='sentiment_c'?tu:ti,page:0})});
 if($('exportTransitions'))$('exportTransitions').onclick=()=>csv('ti_tu_changes.csv',[['id','TI','historical_TU','current_TU','source'],...pairedRows(posts).filter(p=>String(p.sentiment_c)!==String(p.revised_sentiment)).map(p=>[p.id,p.sentiment_c,p.historical_sentiment??p.revised_sentiment,p.revised_sentiment,p.sentiment_source])]);
 document.querySelectorAll('[data-svg]').forEach(b=>b.onclick=()=>{const svg=b.closest('section').querySelector('svg').cloneNode(true);svg.setAttribute('xmlns','http://www.w3.org/2000/svg');const url=URL.createObjectURL(new Blob([svg.outerHTML],{type:'image/svg+xml'})),a=document.createElement('a');a.href=url;a.download=b.dataset.svg+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
};
render();

const evidenceButton=document.createElement('button');evidenceButton.id='evidenceDeck';evidenceButton.textContent='证据报告';document.querySelector('.header-meta').append(evidenceButton);
evidenceButton.onclick=async()=>{
 const layout={schema:'ci.deck.v3',template:'evidence',snapshot:D.snapshot_sha256,copy:{kind:'filtered',snapshot:D.snapshot_sha256,filters:Object.fromEntries(FILTER_KEYS.map(k=>[k,state[k]])),reviews:reviewDesk.applied},edits:{},title:'配对验证与证据',subtitle:'',actions:['','','']};
 evidenceButton.disabled=true;
 try{if(location.protocol==='http:'&&['127.0.0.1','localhost'].includes(location.hostname)){
 const r=await fetch('/api/export-deck',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(layout)});if(!r.ok)throw Error((await r.json()).error||r.status);
 const url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download='Evidence_Report.pptx';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 }else{downloadJson('evidence_layout.json',layout);notice='已导出证据报告配置；运行 python examples/export_native_deck.py --layout evidence_layout.json --out Evidence_Report.pptx。';openTools();render()}}
 catch(e){notice='失败：'+e.message;openTools();render()}finally{evidenceButton.disabled=false}
};
