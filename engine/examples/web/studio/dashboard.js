'use strict';
const D=JSON.parse(document.getElementById('payload').textContent);
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const LABEL={'-1':'Negative','0':'Neutral','1':'Positive','2':'Mixed','9':'Unclear'};
const COLOR={Negative:'var(--negative)',Neutral:'var(--neutral)',Positive:'var(--positive)',Mixed:'var(--mixed)',Unclear:'var(--unclear)','原文片段':'var(--blue)','历史编码':'#D8DCE2'};
const POSTS=new Map(D.posts.map(p=>[+p.id,p]));
const reviewDesk=createReviewDesk(D);
const issueTopics=new Map();
for(const i of D.issues){const id=+i.post_id;if(!issueTopics.has(id))issueTopics.set(id,new Set());issueTopics.get(id).add(i.topic)}
const TABS={overview:'概览',issues:'问题声量',aspects:'属性评价',events:'传播家族',explorer:'探索与导出',...(D.review_hints?{review:'人工复核'}:{})};
const FILTER_KEYS=['date','platform','sentiment','topic','subtopic','evidence','q','sentiment_basis','other_sentiment'];
const state={sentiment_basis:D.raw_only?'sentiment_c':'',tab:'overview',date:'',platform:'',sentiment:'',other_sentiment:'',topic:'',subtopic:'',evidence:'',q:'',page:0,row:'platform',col:'sentiment',metric:'count',postsMode:'all'};
const past=[],future=[]; let response=null,lastRequest=null,notice='';
function openTools(){if(!$('toolsPanel').open)$('toolsPanel').showModal()}
$('toggleOps').onclick=openTools;
$('mobileNav').onclick=()=>$('navPanel').showModal();
document.querySelectorAll('[data-dismiss]').forEach(b=>b.onclick=()=>$(b.dataset.dismiss).close());
document.querySelectorAll('dialog.sheet').forEach(d=>d.addEventListener('click',e=>{
  if(e.target!==d)return;
  const r=d.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)d.close();
}));

function unique(arr){return [...new Set(arr)]}
function num(x){return (+x||0).toLocaleString('en-US')}
function pct(a,b){return b?((100*a/b).toFixed(1)+'%'):'—'}
function go(patch){
  const nextView=patch.tab && (patch.tab!==state.tab || ('topic' in patch && patch.topic!==state.topic));
  past.push({...state});future.length=0;Object.assign(state,patch);render();
  if(nextView){window.scrollTo(0,0);$('pageTitle').focus({preventScroll:true})}
}
function travel(from,to){if(!from.length)return; to.push({...state}); Object.assign(state,from.pop()); render()}
function select(id, options, value, all){return `<select id="${id}">${all?`<option value="">${all}</option>`:''}${options.map(([k,v])=>`<option value="${esc(k)}" ${String(k)===String(value)?'selected':''}>${esc(v)}</option>`).join('')}</select>`}
function table(headers, rows){return `<div class="scroll"><table><thead><tr>${headers.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
function stack(counter){const total=Object.values(counter).reduce((a,b)=>a+b,0); if(!total)return '<small class="muted">无数据</small>'; return `<div class="progress stack">${Object.keys(COLOR).filter(k=>counter[k]).map(k=>`<span title="${k} ${counter[k]}" style="width:${100*counter[k]/total}%;background:${COLOR[k]}"></span>`).join('')}</div><div class="legend-grid">${Object.keys(COLOR).filter(k=>counter[k]).map(k=>`<span><i class="dot" style="background:${COLOR[k]}"></i>${k} ${counter[k]} (${pct(counter[k],total)})</span>`).join('')}</div>`}
function pie(counter){const entries=Object.entries(counter).filter(([,v])=>v>0); const total=entries.reduce((a,[,v])=>a+v,0); if(!total)return '<small class="muted">无数据</small>'; let angle=0; const cx=70, cy=70, r=56; const paths=[]; entries.forEach(([k,v])=>{const a0=angle, a1=angle+Math.PI*2*v/total; angle=a1; const x1=cx+r*Math.cos(a0), y1=cy+r*Math.sin(a0), x2=cx+r*Math.cos(a1), y2=cy+r*Math.sin(a1); const large=(a1-a0)>Math.PI?1:0; paths.push(`<path d="M ${cx} ${cy} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z" fill="${COLOR[k]}"></path>`)}); return `<div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap"><svg width="140" height="140" viewBox="0 0 140 140" aria-label="pie">${entries.length===1?`<circle cx="70" cy="70" r="56" fill="${COLOR[entries[0][0]]||'#8392A3'}"/>`:paths.join('')}<circle cx="70" cy="70" r="26" fill="#fff"></circle><text x="70" y="68" text-anchor="middle" font-size="18" font-weight="700" fill="#1d1d1f">${total}</text><text x="70" y="84" text-anchor="middle" font-size="10" fill="#6b7280">记录</text></svg><div class="pie-legend">${entries.map(([k,v])=>`<div class="pie-row"><span><i class="pie-dot" style="background:${COLOR[k]}"></i> ${k}</span><strong>${v}</strong></div>`).join('')}</div></div>`}
function counts(items, fn){const c=Object.create(null); items.forEach(x=>{const k=fn(x); c[k]=(c[k]||0)+1}); return c}
function linkPost(id){return `<button class="chart-btn" data-post="${+id}">#${+id}</button>`}
function csv(name, rows){const text='\ufeff'+rows.map(r=>r.map(v=>'"'+(typeof v==='number'?String(v):String(v??'').replace(/^[=+\-@\t\r]/,"'$&")).replace(/"/g,'""')+'"').join(',')).join('\r\n'); const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([text],{type:'text/csv;charset=utf-8'})); a.download=name; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1200)}
function downloadJson(name, obj){const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'})); a.download=name; a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1200)}

function issueMatch(issue){
  const subList=issue.subtopics?.length?issue.subtopics:['未细分'];
  return (!state.topic||issue.topic===state.topic) && (!state.subtopic||subList.includes(state.subtopic)) && (!state.evidence||((issue.has_span?'span':'historical')===state.evidence));
}
const sentimentOf=(p,basis=state.sentiment_basis)=>basis==='sentiment_c'?String(p.sentiment_c??p.original_sentiment):p.revised_sentiment;
const otherBasis=()=>state.sentiment_basis==='sentiment_c'?'revised_sentiment':'sentiment_c';
const basisName=()=>state.sentiment_basis==='sentiment_c'?'TI 原始':reviewDesk.applied.length?'TU 含人工复核':'TU 复验';
function filteredPosts(source=D.posts){const eligible=[state.topic,state.subtopic,state.evidence].some(Boolean)?new Set(D.issues.filter(issueMatch).map(i=>+i.post_id)):null;return source.filter(p=>(!state.date||p.date===state.date)&&(!state.platform||p.platform===state.platform)&&(!state.sentiment||sentimentOf(p)===state.sentiment)&&(!state.other_sentiment||sentimentOf(p,otherBasis())===state.other_sentiment)&&(!state.q||(`${p.headline} ${p.content}`).toLowerCase().includes(state.q.toLowerCase()))&&(!eligible || eligible.has(+p.id)))}
function filteredIssues(postIds){return D.issues.filter(i=>postIds.has(+i.post_id)&&issueMatch(i))}
function filteredAspects(postIds){return D.aspects.filter(a=>postIds.has(+a.post_id))}
function requestObj(){return {...(reviewDesk.applied.length?{reviews:reviewDesk.applied}:{}),schema:D.exchange_schema,kind:'analysis_request',snapshot_sha256:D.snapshot_sha256,request_id:'ui-'+Date.now()+'-'+Math.random().toString(36).slice(2),filters:Object.fromEntries(FILTER_KEYS.map(k=>[k,state[k]])),pivot:{row:state.row,col:state.col,metric:state.metric}}}
function validateExchange(r){
  if(!r||r.schema!==D.exchange_schema||r.snapshot_sha256!==D.snapshot_sha256||!['analysis_request','analysis_response'].includes(r.kind)) throw Error('协议或数据快照不匹配');
  if(!reviewDesk.matchesApplied(r.reviews??[]))throw Error('复核版本不同，请在人工复核页应用相同草稿后导入');
  if(r.filters?.sentiment_basis&&!['sentiment_c','revised_sentiment'].includes(r.filters.sentiment_basis))throw Error('情感口径不合法');
  if(typeof r.request_id!=='string'||!r.filters||Object.keys(r.filters).some(k=>!FILTER_KEYS.includes(k)||typeof r.filters[k]!=='string')) throw Error('筛选字段不合法');
  const mode=r.filters.sentiment_basis||'revised_sentiment';if(D.raw_only&&(mode!=='sentiment_c'||['topic','subtopic','evidence','other_sentiment'].some(k=>r.filters[k])))throw Error('原始模式不含模型标注');
  if(r.filters.sentiment&&!((mode==='sentiment_c'?['-1','0','1']:['-1','0','1','2','9']).includes(r.filters.sentiment)))throw Error('情感标签不合法');
  if(r.filters.other_sentiment&&!((mode==='sentiment_c'?['-1','0','1','2','9']:['-1','0','1']).includes(r.filters.other_sentiment)))throw Error('对照标签不合法');
  if(D.raw_only&&r.pivot&&[r.pivot.row,r.pivot.col].some(k=>['topic','revised_sentiment'].includes(k)))throw Error('原始模式不含模型维度');
  if(!r.pivot||!['date','platform','sentiment','topic','sentiment_c','revised_sentiment'].includes(r.pivot.row)||!['date','platform','sentiment','topic','sentiment_c','revised_sentiment'].includes(r.pivot.col)||!['count','neg','rate'].includes(r.pivot.metric)) throw Error('透视配置不合法');
  if(r.kind==='analysis_response'){
    if(!lastRequest || r.request_id!==lastRequest.request_id || FILTER_KEYS.some(k=>(r.filters[k]||'')!==(lastRequest.filters[k]||'')) || ['row','col','metric'].some(k=>r.pivot[k]!==lastRequest.pivot[k])) throw Error('响应与当前请求不匹配');
    const old={...state}; let ps,is,as; try {Object.assign(state,Object.fromEntries(FILTER_KEYS.map(k=>[k,r.filters[k]||'']))); ps=filteredPosts(); const ids=new Set(ps.map(p=>+p.id));is=filteredIssues(ids);as=filteredAspects(ids)} finally {Object.assign(state,old)}
    const expected=ps.map(p=>+p.id).sort((a,b)=>a-b);
    if(!Array.isArray(r.post_ids)||JSON.stringify(expected)!==JSON.stringify(r.post_ids)) throw Error('响应帖子范围不一致');
    const totals={buzz:ps.length,negative:ps.filter(p=>sentimentOf(p,r.filters.sentiment_basis||'revised_sentiment')==='-1').length,issue_posts:new Set(is.map(i=>+i.post_id)).size,issue_units:is.length,aspect_observations:as.length};
    if(!r.summary||Object.entries(totals).some(([k,v])=>r.summary[k]!==v))throw Error('响应指标不一致');
    const t=counts(is,i=>i.topic);if(!r.summary.topic_counts||Object.keys(t).length!==Object.keys(r.summary.topic_counts).length||Object.entries(t).some(([k,v])=>r.summary.topic_counts[k]!==v))throw Error('问题分布不一致');
    if(r.channel_profile!==undefined){
      const profile=r.channel_profile;
      const {association,rows}=channelComparison(ps,r.filters.sentiment_basis||'revised_sentiment');
      const near=(a,b)=>typeof a==='number'&&Number.isFinite(a)&&Math.abs(a-b)<1e-9;
      if(!profile||profile.n!==ps.length||!Array.isArray(profile.channels)||rows.length!==profile.channels.length||
         (association===null?profile.corrected_cramers_v!==null:!near(profile.corrected_cramers_v,association)))
        throw Error('渠道分析口径不一致');
      const channels=new Map(profile.channels.map(x=>[x.platform,x]));
      for(const [name,row] of rows){const x=channels.get(name);if(!x||x.buzz!==row.buzz||x.negative!==row.negative||!near(x.negative_rate,row.negative/row.buzz))throw Error('平台计数不一致');
        if(x.wilson_95!==undefined && (!Array.isArray(x.wilson_95) || x.wilson_95.length!==2 ||
          !row.interval.every((v,i)=>near(x.wilson_95[i],v)))) throw Error('渠道区间不一致');}
    }
    const member=issueTopics;
    const values=(p,k)=>k==='topic'?[...(member.get(+p.id)||new Set(['未编码']))]:[k==='sentiment'?sentimentOf(p,r.filters.sentiment_basis||'revised_sentiment'):k==='sentiment_c'?String(p.sentiment_c):p[k]];
    const rr=unique(ps.flatMap(p=>values(p,r.pivot.row))).sort(),cc=unique(ps.flatMap(p=>values(p,r.pivot.col))).sort();const ag=new Map();for(const p of ps)for(const x of values(p,r.pivot.row))for(const y of values(p,r.pivot.col)){const k=JSON.stringify([x,y]),v=ag.get(k)||[0,0];v[0]++;v[1]+=sentimentOf(p,r.filters.sentiment_basis||'revised_sentiment')==='-1';ag.set(k,v)}
    if(!r.matrix||JSON.stringify(r.matrix.rows)!==JSON.stringify(rr)||JSON.stringify(r.matrix.columns)!==JSON.stringify(cc)||!Array.isArray(r.matrix.values)||r.matrix.values.length!==rr.length||r.matrix.values.some((v,i)=>!Array.isArray(v)||v.length!==cc.length||v.some((x,j)=>{const [n,m]=ag.get(JSON.stringify([rr[i],cc[j]]))||[0,0];const e=r.pivot.metric==='count'?n:r.pivot.metric==='neg'?m:n?m/n:null;return e===null?x!==null:typeof x!=='number'||Math.abs(e-x)>1e-9})))throw Error('透视矩阵不一致');
  }
}

const viewInfo = {
  overview:['声量总览','查看帖子规模、情感构成与主要议题。','view-dashboard-outline'],
  issues:['问题声量','从主题下钻到子问题和原帖证据。','chart-bar'],
  aspects:['属性评价','比较产品属性及其定向评价。','tag-outline'],
  events:['传播家族','查看相近报道的覆盖范围与关联帖子。','source-branch'],
  explorer:['探索与导出','交叉比较分析维度，导出当前范围的数据。','table-search'],
  review:['人工复核','对照原帖与模型判断，保存并应用人工修订。','clipboard-check-outline']
};
const labelCN={'-1':'负面','0':'中性','1':'正面','2':'混合','9':'不明确'};
const labelColors={'-1':'#d16665','0':'#8194b9','1':'#3f9c8c','2':'#c19454','9':'#b3aec9'};
const groupNames={date:'日期',platform:'平台',sentiment:'情感',other_sentiment:'对照情感',topic:'主题',subtopic:'子问题',evidence:'证据',q:'关键词'};
function icon(name){return '<i class="ui-icon i-'+name+'" aria-hidden="true"></i>'}
const emptyFilters=()=>Object.fromEntries(Object.keys(groupNames).map(k=>[k,'']));
const datasetDays=unique(D.posts.map(p=>p.date)).sort();
$('dataPeriod').textContent=datasetDays[0]+' — '+datasetDays.at(-1).slice(5);
function navMarkup(){
  const group=(label,keys)=>'<div class="nav-group"><small>'+label+'</small>'+keys.map(k=>
    '<button data-tab="'+k+'" '+(state.tab===k?'aria-current="page" class="active"':'')+'>'+icon(viewInfo[k][2])+'<span>'+viewInfo[k][0]+'</span></button>').join('')+'</div>';
  return group('数据分析',state.sentiment_basis==='sentiment_c'?['overview']:['overview','issues','aspects','events'])+group('工作流程',state.sentiment_basis==='sentiment_c'?['explorer']:['explorer','review']);
}
function renderNav(){
  $('nav').innerHTML=navMarkup();$('mobileViews').innerHTML=navMarkup();
  $('pageTitle').textContent=viewInfo[state.tab][0];$('pageDescription').textContent=viewInfo[state.tab][1];
  document.body.dataset.view=state.tab;
}
function renderFilters(){
  const sections=Object.keys(groupNames).filter(k=>k!=='q'&&state[k]).length;
  $('filters').innerHTML=`<div class="search-wrap">${icon('magnify')}<input id="q" type="search" aria-label="搜索标题或正文" placeholder="搜索标题或正文" value="${esc(state.q)}"><button id="applyFilter" aria-label="提交搜索" title="提交搜索">${icon('keyboard-return')}</button></div>
    <div class="filter-actions">
    <button id="openFilters" aria-haspopup="dialog">${icon('tune-variant')}筛选${sections?' · '+sections:''}</button></div>`;
}
function openFilterPanel(){
  const options=(xs)=>unique(xs).sort().map(v=>[v,v]);
  const choices=key=>Object.entries(labelCN).filter(([v])=>key!=='sentiment_c'||['-1','0','1'].includes(v));
  let fields=[['date','日期',options(D.posts.map(p=>p.date))],['platform','平台',options(D.posts.map(p=>p.platform))],
    ['sentiment',basisName()+'情感',choices(state.sentiment_basis)],['other_sentiment',(otherBasis()==='sentiment_c'?'TI 原始':'TU 复验')+'对照情感',choices(otherBasis())],
    ['topic','问题主题',options(D.issues.map(i=>i.topic))],['evidence','证据类型',[['span','原文片段'],['historical','历史编码']]]];
  if(state.sentiment_basis==='sentiment_c'&&state.tab!=='compare') fields=fields.filter(([k])=>!['topic','evidence','other_sentiment'].includes(k));
  $('filterFields').innerHTML=fields.map(([id,label,opts])=>'<label>'+esc(label)+select(id,opts,state[id],'不限')+'</label>').join('');
  $('filterPanel').showModal();
  $('clearFields').onclick=()=>{for(const [id] of fields)$(id).value=''};
  $('filterForm').onsubmit=e=>{
    e.preventDefault();const patch=Object.fromEntries(fields.map(([id])=>[id,$(id).value]));
    if(patch.topic!==state.topic)patch.subtopic='';
    $('filterPanel').close();go({...patch,page:0});
  };
}
function renderScopebar(posts){
  const active=Object.keys(groupNames).filter(k=>state[k]);
  $('scopebar').innerHTML=`<div class="scope-left"><span class="scope-summary"><i></i>${active.length?'当前范围':'全部数据'} <b>${num(posts.length)}</b> 帖</span>
    ${reviewDesk.applied.length?`<span class="scopechip">已应用复核 ${reviewDesk.applied.length} 条</span>`:''}
    ${active.map(k=>`<button class="filter-chip" data-clear-chip="${k}" aria-label="清除${groupNames[k]}">${groupNames[k]} · ${esc(['sentiment','other_sentiment'].includes(k)?labelCN[state[k]]:k==='evidence'?(state[k]==='span'?'原文片段':'历史编码'):state[k])} ×</button>`).join('')}
    <button id="resetFilter" ${active.length?'':'hidden'}>清除全部</button></div>
    <div class="history"><button id="backBtn" aria-label="后退" title="后退" ${past.length?'':'disabled'}>${icon('chevron-left')}</button><button id="forwardBtn" aria-label="前进" title="前进" ${future.length?'':'disabled'}>${icon('chevron-right')}</button></div>`;
}
function ranking(title, unit, rows, key, maximum, target){
  return `<section class="panel rank-panel"><div class="card-head"><div><h2>${title}</h2><small>${unit}</small></div><button class="round" ${target==='explorer'?'data-channel-detail':''} data-tabgo="${target}" aria-label="查看${title}明细">${icon('arrow-top-right')}</button></div>
    <div class="rank-list">${rows.slice(0,maximum).map(([name,n],i)=>`<button class="rank-row" data-${key}="${esc(name)}"><span class="rank-index">${String(i+1).padStart(2,'0')}</span><span class="rank-name">${esc(name)}</span><span class="rank-track"><i style="width:${n/rows[0][1]*100}%"></i></span><b>${num(n)}</b></button>`).join('')||'<p class="muted">当前范围无记录</p>'}</div></section>`;
}
function renderOverview(posts,issues,aspects){
  const currentPostIds=new Set(posts.map(p=>+p.id));
  const distribution=counts(posts,p=>sentimentOf(p));const negative=distribution['-1']||0;
  const ordered=['-1','0','1','2','9'].filter(k=>distribution[k]);
  const daily=Object.entries(counts(posts,p=>p.date)).sort();
  const highest=Math.max(...daily.map(d=>d[1]));
  const sorted=(arr,fn)=>Object.entries(counts(arr,fn)).sort((a,b)=>b[1]-a[1]);
  let degrees=0;
  const segments=ordered.map(k=>{const start=degrees;degrees+=360*distribution[k]/posts.length;return labelColors[k]+' '+start+'deg '+degrees+'deg'}).join(',');
  return `<div class="overview-grid">
    <section class="volume-card"><div class="volume-head"><h2>帖子声量</h2><span>按日统计</span></div><div class="volume-number">${num(posts.length)}<small>帖</small></div>
    <div class="trend" role="group" aria-label="每日帖子数，点击按日筛选">${daily.map(([day,n])=>`<button data-date="${esc(day)}" aria-label="${esc(day)}，${n} 帖，按日筛选"><span class="bar-area"><i style="height:${100*n/highest}%"><b>${n}</b></i></span><small>${esc(day.slice(5).replace('-','.'))}</small></button>`).join('')}</div></section>
    <section class="panel sentiment-card"><div class="card-head"><h2>情感构成</h2><span class="basis-tag">${esc(basisName())}</span></div>
    <div class="sentiment-flex"><div class="sentiment-ring" style="background:conic-gradient(${segments})"><div><b>${pct(negative,posts.length)}</b><small>负面占比</small></div></div>
    <div class="sentiment-legend">${ordered.map(k=>`<button data-label-filter="${k}" title="筛选${labelCN[k]}"><i style="background:${labelColors[k]}"></i><span>${labelCN[k]}</span><strong>${num(distribution[k])}</strong></button>`).join('')}</div></div></section>
    <div class="metrics-band">${[
      ['chart-bar','问题帖',new Set(issues.map(i=>+i.post_id)).size,'issues'],
      ['layers-outline','问题单元',issues.length,'issues'],
      ['tag-outline','属性观察',aspects.length,'aspects'],
      ['source-branch','可见传播家族',D.events.filter(e=>e.members.some(id=>currentPostIds.has(+id))).length,'events']
    ].map(([ic,label,n,tab])=>`<button data-tabgo="${tab}"><span class="metric-icon">${icon(ic)}</span><span><small>${label}</small><b>${n}</b></span>${icon('chevron-right')}</button>`).join('')}</div>
    ${ranking('问题主题排名','帖 × 主题',sorted(issues,i=>i.topic),'topic',6,'issues')}
    ${ranking('平台声量','按帖子数排序',sorted(posts,p=>p.platform),'platform',6,'explorer')}
    <section class="panel compare-panel"><div class="card-head"><h2>TI 与 TU 情感对照</h2></div>${[['TI 原始','original_sentiment'],['TU 复验','revised_sentiment']].map(([name,k])=>`<div class="compare-row"><b>${name}</b><div>${stack(counts(posts,p=>LABEL[p[k]]))}</div></div>`).join('')}</section>
    <section class="panel evidence-panel"><h2>问题证据</h2><p class="muted">按问题单元查看证据来源。</p>${[['span','原文片段',issues.filter(i=>i.has_span).length],['historical','历史编码',issues.filter(i=>!i.has_span).length]].map(([k,n,v])=>`<button data-evidence="${k}"><span>${n}</span><b>${v} ${icon('chevron-right')}</b></button>`).join('')}</section>
    </div>`;
}
function bindWorkspace(){
  $('openFilters').onclick=openFilterPanel;
  const channelDetail=document.querySelector('[data-channel-detail]');
  if(channelDetail)channelDetail.onclick=()=>{explorerView='channels';go({tab:'explorer',page:0})};
  document.querySelectorAll('[data-basis]').forEach(b=>b.onclick=()=>{
    if(b.getAttribute('aria-pressed')==='false')switchWorkspace(b.dataset.basis);
  });
  document.querySelectorAll('[data-label-filter]').forEach(b=>b.onclick=()=>go({sentiment:b.dataset.labelFilter,page:0}));
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{
    if($('navPanel').open)$('navPanel').close();
    if(state.tab!==b.dataset.tab)go({tab:b.dataset.tab,page:0});
    window.scrollTo(0,0);$('pageTitle').focus({preventScroll:true});
  });
}

function renderRawOverview(posts){const distribution=counts(posts,p=>LABEL[sentimentOf(p)]),daily=Object.entries(counts(posts,p=>p.date)).sort(),platforms=Object.entries(counts(posts,p=>p.platform)).sort((a,b)=>b[1]-a[1]).slice(0,10);const bars=(xs,key)=>xs.map(([k,v])=>`<div class="issue-card"><button class="chart-btn" data-${key}="${esc(k)}">${esc(k)}</button><div class="progress"><span style="width:${100*v/Math.max(1,...xs.map(x=>x[1]))}%"></span></div><strong>${v}</strong></div>`).join('');return `<div class="top-grid"><section class="panel span-12"><h2>TI · 原始情感分析</h2><p class="muted">此入口只呈现源字段 sentiment_c。TU 标注、问题与属性证据请进入 TU 工作区；配对变化请查看交叉验证。</p><div class="cardgrid">${kpi('Buzz',posts.length,'当前范围')}${kpi('负面',distribution.Negative||0,pct(distribution.Negative||0,posts.length))}${kpi('中性',distribution.Neutral||0,pct(distribution.Neutral||0,posts.length))}${kpi('正面',distribution.Positive||0,pct(distribution.Positive||0,posts.length))}</div></section><section class="panel span-6"><h3>情感构成</h3>${pie(distribution)}<div class=smallbtns>${['-1','0','1'].map(k=>`<button data-label-filter="${k}">${labelCN[k]}</button>`).join('')}</div></section><section class="panel span-6"><h3>日期 Buzz</h3>${bars(daily,'date')}</section><section class="panel span-12"><h3>平台分布</h3>${bars(platforms,'platform')}</section></div>`}
function renderIssueOverview(posts, issues){
  const topicCounts=Object.entries(counts(issues,x=>x.topic)).sort((a,b)=>b[1]-a[1]);
  const topTopics=topicCounts.slice(0,6).map(x=>x[0]);
  const days=unique(posts.map(p=>p.date)).sort();
  const heatRows=topTopics.map(topic=>`<div class="heat-row"><div class="heat-label">${esc(topic)}</div>${days.map(day=>{ const v=issues.filter(i=>i.topic===topic && POSTS.get(+i.post_id).date===day).length; const h=Math.max(10,Math.min(34, 10+v*4)); return `<button class="cube" data-heat-topic="${esc(topic)}" data-heat-date="${esc(day)}"><div class="front" style="height:${h}px"></div><div class="top"></div><b>${v}</b></button>`}).join('')}</div>`).join('');
  const spanTopics=topicCounts.map(([t,v])=>{const s=issues.filter(i=>i.topic===t && i.has_span).length; return [t,v,s]});
  return `<div class="top-grid">
    <section class="panel span-7"><div class="search-header"><div><h2>主题与日期</h2><div class="subtle">选择主题或日期可查看对应原帖。</div></div><div class="smallbtns"><button data-tabgo="explorer">探索当前范围</button></div></div><div class="issue-shell"><div class="topic-list">${spanTopics.map(([t,v,s])=>`<button data-topic="${esc(t)}"><span><strong>${esc(t)}</strong><div class="meta">${s}/${v} 含原文片段</div></span><strong>${v}</strong></button>`).join('')}</div><div><div class="panel tight"><h3>Top 6 主题 × 日期</h3><div class="heatmap3d">${heatRows}</div></div></div></div></section>
    <section class="panel span-5"><h3>问题优先级</h3><p class="muted">优先从高声量且有更多原文片段的主题着手。</p><div class="list-grid">${spanTopics.map(([t,v,s])=>`<div class="issue-card"><div><button class="chart-btn" data-topic="${esc(t)}"><strong>${esc(t)}</strong></button><div class="meta">原文片段 ${s} / ${v}</div></div><div><div class="progress"><span style="width:${100*v/spanTopics[0][1]}%"></span></div></div><strong>${pct(s,v)}</strong></div>`).join('')}</div></section>
    <section class="panel span-12"><h3>问题明细</h3>${table(['主题','子问题','证据类型','原帖'],issues.map(i=>[esc(i.topic),esc((i.subtopics||[]).join(' / ')||'未细分'),esc(i.has_span?'原文片段':'历史编码'),linkPost(i.post_id)]))}</section>
  </div>`;
}
function renderIssueTopic(posts, issues){
  const selectedSub=state.subtopic; let parentIssues; try {state.subtopic=''; parentIssues=filteredIssues(new Set(filteredPosts().map(p=>+p.id)))} finally {state.subtopic=selectedSub} const subs=Object.entries(counts(parentIssues.flatMap(i=>(i.subtopics?.length?i.subtopics:['未细分'])), x=>x)).sort((a,b)=>b[1]-a[1]);
  const onTopic=issues.filter(i=>i.topic===state.topic);
  const span=onTopic.filter(i=>i.has_span).length;
  const dateCounts=Object.entries(counts(onTopic, i=>POSTS.get(+i.post_id).date)).sort();
  return `<div class="top-grid">
    <section class="panel span-12"><div class="breadcrumb"><button data-topic-clear>问题声量</button><span class="sep">›</span><button data-subtopic-clear>${esc(state.topic)}</button>${state.subtopic?`<span class="sep">›</span><strong>${esc(state.subtopic)}</strong>`:''}</div></section>
    <section class="panel span-4"><h3>${esc(state.topic)} · 二级问题</h3><div class="subtopic-list">${subs.map(([s,v])=>`<button data-subtopic="${esc(s)}" class="${state.subtopic===s?'active':''}"><span>${esc(s)}</span><strong>${v}</strong></button>`).join('')}</div><div class="smallbtns"><button data-subtopic-clear>清除二级问题</button><button data-evidence="span">原文片段</button><button data-evidence="historical">历史编码</button></div></section>
    <section class="panel span-4"><h3>主题概况</h3><div class="cardgrid">${kpi('问题单元',onTopic.length,'帖子×主题')}${kpi('原文片段',span,'编码记录')}${kpi('不同帖子',new Set(onTopic.map(x=>x.post_id)).size,'主题覆盖')}</div><div class="list-grid" style="margin-top:12px">${dateCounts.map(([d,v])=>`<div class="issue-card"><div>${esc(d)}</div><div><div class="progress"><span style="width:${100*v/Math.max(...dateCounts.map(x=>x[1]))}%"></span></div></div><strong>${v}</strong></div>`).join('')}</div></section>
    <section class="panel span-4"><h3>证据结构</h3>${pie({'原文片段':span,'历史编码':onTopic.length-span})}<div class="smallbtns"><button data-tabgo="explorer">探索当前范围</button><button data-export-current>导出当前问题范围 CSV</button></div></section>
    <section class="panel span-12"><h3>${state.subtopic?esc(state.subtopic):esc(state.topic)} · 原文证据与原帖</h3>${table(['子问题','证据片段','来源','原帖'],issues.map(i=>[esc((i.subtopics||[]).join(' / ')||'未细分'),esc(i.observations?.filter(o=>o.span).map(o=>o.span).join('；')||'历史编码待复核'),esc(i.has_span?'原文片段':'历史编码'),linkPost(i.post_id)]))}</section>
  </div>`;
}
function renderAspects(aspects){
  const aspectCounts=Object.entries(counts(aspects, a=>a.aspect)).sort((a,b)=>b[1]-a[1]);
  const polar=counts(aspects, a=>a.polarity);
  return `<div class="top-grid">
    <section class="panel span-5"><h2>属性情感构成</h2><p class="muted">当前范围帖子的全部属性观察（可包含其他主题）。</p>${pie(polar)}</section>
    <section class="panel span-7"><h3>属性分布</h3><div class="list-grid">${aspectCounts.map(([a,v])=>`<div class="issue-card"><div><strong>${esc(a)}</strong></div><div><div class="progress"><span style="width:${100*v/aspectCounts[0][1]}%"></span></div></div><strong>${v}</strong></div>`).join('')}</div></section>
    <section class="panel span-12"><h3>属性明细</h3>${table(['一级属性','二级属性','情感','证据类型','原文片段','原帖'],aspects.map(a=>[esc(a.aspect),esc(a.subaspect),esc(a.polarity),esc(a.evidence_type),esc(a.span),linkPost(a.post_id)]))}</section>
  </div>`;
}
function renderEvents(postIds){
  const ev=D.events.map(e=>({...e,visible:e.members.filter(id=>postIds.has(+id))})).filter(e=>e.visible.length);
  return `<div class="top-grid">
    <section class="panel span-4"><h2>家族覆盖</h2><p class="muted">仅显示已复核的历史家族；筛选改变可见成员，不重新聚类。</p><div class="cardgrid">${kpi('家族数',ev.length,'筛选可见')}${kpi('关联帖子',ev.reduce((a,e)=>a+e.visible.length,0),'可见成员')}</div></section>
    <section class="panel span-8"><h3>家族列表</h3>${table(['家族','筛选 Buzz / 全量','可见成员'],ev.map(e=>[esc(e.event_key), `${e.visible.length} / ${e.members.length}`, e.visible.map(linkPost).join(' ')]))}</section>
  </div>`;
}
// Mirrors channel_profile.py so an offline dashboard can show the same descriptive statistic.
function channelComparison(posts,basis=state.sentiment_basis) {
  const channels=new Map(), labels=new Map(), n=posts.length;
  for(const p of posts) {
    const label=sentimentOf(p,basis);
    if(!channels.has(p.platform))channels.set(p.platform,{buzz:0,negative:0,cells:new Map()});
    const row=channels.get(p.platform);
    row.buzz++; if(label==='-1')row.negative++;
    row.cells.set(label,(row.cells.get(label)||0)+1);
    labels.set(label,(labels.get(label)||0)+1);
  }
  let chi2=0;
  for(const row of channels.values()) for(const [label,total] of labels) {
    const expected=row.buzz*total/n;
    chi2+=((row.cells.get(label)||0)-expected)**2/expected;
  }
  const r=channels.size-1,c=labels.size-1;
  const denominator=n>1?Math.min(r-r*r/(n-1),c-c*c/(n-1)):0;
  const association=denominator>0?Math.sqrt(Math.max(0,chi2/n-r*c/(n-1))/denominator):null;
  for (const row of channels.values()) {
    const n = row.buzz, rate = row.negative / n, z = 1.959963984540054;
    const denominator = 1 + z*z/n, center = rate + z*z/(2*n);
    const radius = z * Math.sqrt(rate*(1-rate)/n + z*z/(4*n*n));
    row.interval = [row.negative === 0 ? 0 : (center-radius)/denominator,
                    row.negative === n ? 1 : (center+radius)/denominator];
  }
  const rows=[...channels].sort(([a,x],[b,y])=>y.buzz-x.buzz||(a<b?-1:a>b?1:0));
  return {association,rows};
}

function renderChannelComparison(posts) {
  const {association,rows}=channelComparison(posts);
  return `<section class="panel span-12"><div class="search-header"><div><h3>各平台的负面占比</h3>
    <div class="subtle">${esc(basisName())} · 分母为当前范围内该平台的帖子数</div></div>
    <button id="exportChannels">导出渠道表</button></div>
    ${table(['平台','帖子数','负面帖','平台内负面占比','95% Wilson 区间'],rows.map(([name,r])=>[
      `<button class="chart-btn" data-platform="${esc(name)}">${esc(name)}</button>`,r.buzz,r.negative,pct(r.negative,r.buzz),r.interval.map(v=>(100*v).toFixed(1)+'%').join(' – ')]))}
    <p class="subtle">平台与全部情感类别的关联强度（偏差校正 Cramér’s V）${association===null?'无法估计，当前平台、类别或样本数不足。':
      association.toFixed(3)+'。取值 0–1，越大表示平台间的情感构成差异越大。'} 区间按独立帖子计算。转发和定向采集会影响代表性。</p></section>`;
}

let explorerView="pivot";
function renderExplorer(posts, issues){
  const dims=(D.raw_only||state.sentiment_basis==='sentiment_c')?['date','platform','sentiment','sentiment_c']:['date','platform','sentiment','topic','sentiment_c','revised_sentiment']; const names={date:'日期',platform:'平台',sentiment:basisName()+'情感',topic:'问题主题',sentiment_c:'sentiment_c 原始',revised_sentiment:'TU 复验'};
  const val=(post,k)=>k==='topic' ? [...(issueTopics.get(+post.id)||['未编码'])] : [k==='sentiment'?LABEL[sentimentOf(post)]:k==='sentiment_c'?String(post.sentiment_c):post[k]];
  const rows=unique(posts.flatMap(p=>val(p,state.row))).sort(); const cols=unique(posts.flatMap(p=>val(p,state.col))).sort(); const agg=new Map();
  posts.forEach(p=>{val(p,state.row).forEach(r=>val(p,state.col).forEach(c=>{const key=JSON.stringify([r,c]); const cur=agg.get(key)||[0,0]; cur[0]+=1; cur[1]+=sentimentOf(p)==='-1'; agg.set(key,cur)}))});
  const matrix=rows.map(r=>[r,...cols.map(c=>{const cur=agg.get(JSON.stringify([r,c]))||[0,0]; if(state.metric==='neg')return cur[1]; if(state.metric==='rate')return pct(cur[1],cur[0]); return cur[0]})]);
  const sorted=[...posts].sort((a,b)=>state.postsMode==='recent'?b.date.localeCompare(a.date):+a.id-+b.id); const pages=Math.max(1,Math.ceil(sorted.length/25)); state.page=Math.min(state.page,pages-1);
  window.currentPivot=[[names[state.row],...cols],...matrix];
  return `<div class="explore-tabs" role="group" aria-label="探索视图">${[['pivot','交叉透视'],['channels','渠道对比'],['records','原帖检索']].map(([key,name])=>`<button data-explore="${key}" aria-pressed="${explorerView===key}">${name}</button>`).join('')}</div><div class="top-grid explorer-wrap" data-show="${explorerView}">
    <section class="panel span-12"><div class="search-header"><div><h2>交叉透视表</h2><div class="subtle">透视按筛选后的帖子统计；主题维度含这些帖子的全部主题，多标签可重复计数。</div></div><div class="smallbtns">${D.raw_only?'':''}<button id="exportPivot">导出透视表</button></div></div><div class="toolbar"><label>行${select('row',dims.map(x=>[x,names[x]]),state.row)}</label><label>列${select('col',dims.map(x=>[x,names[x]]),state.col)}</label><label>指标${select('metric',[['count','Buzz'],['neg','当前口径负面帖'],['rate','当前口径负面占比']],state.metric)}</label></div>${table([names[state.row],...cols],matrix.map(r=>r.map(esc)))}</section>
    ${posts.length?renderChannelComparison(posts):'<section class="panel span-12"><h3>没有匹配的帖子</h3><button id="emptyReset">清除全部筛选</button></section>'}
    <section class="panel span-12"><div class="search-header"><h3>原帖明细</h3><div class="smallbtns"><button id="exportPosts">导出原帖 CSV</button></div><div class="segmented"><button data-postmode="all" class="${state.postsMode==='all'?'active':''}">ID 升序</button><button data-postmode="recent" class="${state.postsMode==='recent'?'active':''}">日期降序</button></div></div><div class="subtle">第 ${state.page+1} / ${pages} 页</div>${table(['ID','日期','平台','sentiment_c','TU 复验','当前口径','标题'],sorted.slice(state.page*25,state.page*25+25).map(p=>[linkPost(p.id),esc(p.date),esc(p.platform),esc(p.sentiment_c),esc(D.raw_only?'未运行':LABEL[p.revised_sentiment]),esc(LABEL[sentimentOf(p)]),esc(p.headline)]))}<div class="smallbtns"><button id="prevPage" ${state.page===0?'disabled':''}>上一页</button><button id="nextPage" ${state.page>=pages-1?'disabled':''}>下一页</button></div></section>
  </div>`;
}
function kpi(title, value, sub){return `<div class="panel kpi tight"><small>${esc(title)}</small><strong>${esc(value)}</strong><small>${esc(sub)}</small></div>`}
function renderMain(posts, issues, aspects){
  if(state.tab==='compare') return renderComparison(posts);
  if(state.tab==='gallery') return renderGallery(posts);
  if(state.tab==='review') return reviewDesk.queue(posts);
  if(!posts.length && state.tab!=='explorer') return '<section class="panel"><h2>没有匹配的帖子</h2><p>可移除上方筛选条件，或重新搜索关键词。</p><button id="emptyReset">清除全部筛选</button></section>';
  if(state.tab==='overview') return state.sentiment_basis==='sentiment_c'?renderRawOverview(posts):renderOverview(posts, issues, aspects);
  if(state.tab==='issues') return state.topic ? renderIssueTopic(posts, issues.filter(i=>state.topic?i.topic===state.topic:true).filter(i=>!state.subtopic || (i.subtopics?.length?i.subtopics:['未细分']).includes(state.subtopic))) : renderIssueOverview(posts, issues);
  if(state.tab==='aspects') return renderAspects(aspects);
  if(state.tab==='events') return renderEvents(new Set(posts.map(p=>+p.id)));
  return renderExplorer(posts, issues);
}
function renderOps(posts, issues, aspects){
  const reqValid=response && FILTER_KEYS.every(k=>(response.filters[k]||'')===state[k]) && response.pivot.row===state.row && response.pivot.col===state.col && response.pivot.metric===state.metric;
  $('ops').innerHTML=`
    <section class="ops-section"><h3>数据导出</h3><p class="subtle">CSV 使用当前筛选范围；完整快照包含全量记录。</p><div class="ops-actions"><button id="exportSnapshot">下载完整快照</button>${D.raw_only?'':'<button id="exportIssues">问题 CSV</button><button id="exportAspects">属性 CSV</button>'}<button id="exportPostsSide">原帖 CSV</button></div></section>
    <section class="ops-section"><h3>Python 分析</h3><div class="subtle">${location.protocol==='http:'&&['localhost','127.0.0.1'].includes(location.hostname)?'可直接重算，也可导出请求交由 Python 处理。':'离线模式下可导出分析请求，并导入 Python 返回的结果。'}</div><div class="ops-actions"><button id="exportRequest">导出请求 JSON</button><button id="importExchange">导入请求或结果</button></div><div class="ops-actions"><button id="copyCommand" class="ghost">复制命令</button><button id="runPython" class="primary" ${location.protocol==='http:'&&['localhost','127.0.0.1'].includes(location.hostname)?'':'disabled title="请通过本地 Python 服务打开看板"'}>本地直接重算</button></div><div role="status" class="status ${notice.startsWith('失败')?'warn':''}">${esc(notice||'准备就绪。')}</div>${reqValid?`<div class="mini-matrix" style="margin-top:10px"><h4 style="margin:0 0 8px">Python 回传摘要</h4><div class="smallbtns"><span class="scopechip">Buzz <strong>${response.summary.buzz}</strong></span><span class="scopechip">负面 <strong>${response.summary.negative}</strong></span>${D.raw_only?'':`<span class="scopechip">问题帖 <strong>${response.summary.issue_posts}</strong></span>`}</div><div class="scroll" style="margin-top:8px">${table(['行',...response.matrix.columns],response.matrix.rows.map((r,j)=>[esc(r),...response.matrix.values[j].map(v=>esc(v===null?'—':response.pivot.metric==='rate'?(v*100).toFixed(1)+'%':v))]))}</div></div>`:''}</section>
  `;
}
function bindAll(posts, issues, aspects){
  document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>go({tab:b.dataset.tab,page:0}));
  ['row','col','metric'].forEach(id=>{const el=$(id); if(el) el.onchange=()=>go({[id]:el.value,q:$('q').value,page:0,...(id==='sentiment_basis'?{sentiment:'',other_sentiment:''}:{}),...(id==='topic'?{subtopic:'',evidence:'',tab: state.tab==='overview'?'issues':state.tab}:{})})});
  document.querySelectorAll('[data-explore]').forEach(b=>b.onclick=()=>{
    explorerView=b.dataset.explore;render();document.querySelector('[data-explore="'+explorerView+'"]').focus();
  });
  reviewDesk.bind();
  if($('emptyReset')) $('emptyReset').onclick=()=>$('resetFilter').click();
  if($('applyFilter')) $('applyFilter').onclick=()=>go({q:$('q').value,page:0});
  if($('q')) $('q').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing) $('applyFilter').click()};
  if($('resetFilter')) $('resetFilter').onclick=()=>go({date:'',platform:'',sentiment:'',other_sentiment:'',topic:'',subtopic:'',evidence:'',q:'',page:0});
  if($('backBtn')) $('backBtn').onclick=()=>travel(past,future); if($('forwardBtn')) $('forwardBtn').onclick=()=>travel(future,past); if($('backSide')) $('backSide').onclick=()=>travel(past,future); if($('forwardSide')) $('forwardSide').onclick=()=>travel(future,past);
  if($('clearScope')) $('clearScope').onclick=()=>go({date:'',platform:'',sentiment:'',other_sentiment:'',topic:'',subtopic:'',evidence:'',q:'',page:0});
  document.querySelectorAll('[data-clear-chip]').forEach(b=>b.onclick=()=>go({[b.dataset.clearChip]:'', page:0, ...(b.dataset.clearChip==='topic'?{subtopic:'',evidence:''}:{})}));
  document.querySelectorAll('[data-topic]').forEach(b=>b.onclick=()=>go({tab:'issues',topic:b.dataset.topic,subtopic:'',page:0}));
  document.querySelectorAll('[data-subtopic]').forEach(b=>b.onclick=()=>go({tab:'issues',subtopic:b.dataset.subtopic,page:0}));
  document.querySelectorAll('[data-heat-topic]').forEach(b=>b.onclick=()=>go({tab:'issues',topic:b.dataset.heatTopic,date:b.dataset.heatDate,subtopic:'',page:0}));
  document.querySelectorAll('[data-platform]').forEach(b=>b.onclick=()=>go({platform:b.dataset.platform,page:0}));
  document.querySelectorAll('[data-date]').forEach(b=>b.onclick=()=>go({date:b.dataset.date,page:0}));
  document.querySelectorAll('[data-evidence]').forEach(b=>b.onclick=()=>go({evidence:b.dataset.evidence,page:0,tab:'issues'}));
  document.querySelectorAll('[data-tabgo]').forEach(b=>b.onclick=()=>go({tab:b.dataset.tabgo,page:0}));
  document.querySelectorAll('[data-topic-clear]').forEach(b=>b.onclick=()=>go({topic:'',subtopic:'',evidence:'',tab:'issues',page:0}));
  document.querySelectorAll('[data-subtopic-clear]').forEach(b=>b.onclick=()=>go({subtopic:'',page:0}));
  document.querySelectorAll('[data-postmode]').forEach(b=>b.onclick=()=>go({postsMode:b.dataset.postmode,page:0}));
  if($('prevPage')) $('prevPage').onclick=()=>go({page:Math.max(0,state.page-1)}); if($('nextPage')) $('nextPage').onclick=()=>go({page:state.page+1});
  document.querySelectorAll('[data-post]').forEach(b=>b.onclick=()=>{const x=POSTS.get(+b.dataset.post); if(!x)return; const url=/^https?:\/\//i.test(x.url)?x.url:''; $('detailbody').innerHTML=`<h2>#${esc(x.id)} ${esc(x.headline)}</h2><small>${esc(x.platform)} · ${esc(x.date)} · ${esc(LABEL[sentimentOf(x)])+' · sentiment_c='+esc(x.sentiment_c)}</small><p class="source">${esc(x.content)}</p>${url?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">原帖链接</a>`:''}`; $('detail').showModal()});
  if($('exportPosts')) $('exportPosts').onclick=()=>csv('filtered_posts.csv',[['id','date','platform','sentiment_c','revised_sentiment','active_sentiment','sentiment_basis','historical_tu','sentiment_source','headline','content','url'],...posts.map(p=>[p.id,p.date,p.platform,p.sentiment_c,D.raw_only?'':Number(p.revised_sentiment),Number(sentimentOf(p)),state.sentiment_basis||'revised_sentiment',D.raw_only?'':Number(p.historical_sentiment??p.revised_sentiment),p.sentiment_source,p.headline,p.content,p.url])]);
  if($('exportPostsSide')) $('exportPostsSide').onclick=()=>csv('filtered_posts.csv',[['id','date','platform','sentiment_c','revised_sentiment','active_sentiment','sentiment_basis','historical_tu','sentiment_source','headline','content','url'],...posts.map(p=>[p.id,p.date,p.platform,p.sentiment_c,D.raw_only?'':Number(p.revised_sentiment),Number(sentimentOf(p)),state.sentiment_basis||'revised_sentiment',D.raw_only?'':Number(p.historical_sentiment??p.revised_sentiment),p.sentiment_source,p.headline,p.content,p.url])]);
  if($('exportChannels')) $('exportChannels').onclick=()=>csv('channel_sentiment.csv',[
    ['platform','buzz','negative','negative_rate','sentiment_basis','applied_reviews','wilson_low','wilson_high'],
    ...channelComparison(posts).rows.map(([name,r])=>[name,r.buzz,r.negative,r.negative/r.buzz,state.sentiment_basis||'revised_sentiment',reviewDesk.applied.length,...r.interval])]);
  if($('exportPivot')) $('exportPivot').onclick=()=>csv('pivot.csv',window.currentPivot||[['无数据']]);
  document.querySelectorAll('[data-export-current]').forEach(b=>b.onclick=()=>csv('issue_scope.csv',[['post_id','topic','subtopics','has_span','evidence'],...issues.map(i=>[i.post_id,i.topic,(i.subtopics||[]).join(' / '),i.has_span,i.observations?.filter(o=>o.span).map(o=>o.span).join('；')||''])]));
  if($('exportRequest')) $('exportRequest').onclick=()=>{lastRequest=requestObj(); response=null; downloadJson('analysis_request.json', lastRequest); notice='请求已导出，等待 Python 响应。'; render()};
  if($('importExchange')) $('importExchange').onclick=()=>$('importFile').click();
  if($('exportSnapshot')) $('exportSnapshot').onclick=()=>downloadJson('dashboard_snapshot.json', {...D,posts:reviewDesk.historical,...(reviewDesk.applied.length?{reviews:reviewDesk.applied}:{})});
  if($('exportIssues')) $('exportIssues').onclick=()=>csv('filtered_issues.csv',[['post_id','topic','subtopics','has_span','evidence'],...issues.map(i=>[i.post_id,i.topic,(i.subtopics||[]).join(' / '),i.has_span,i.observations?.filter(o=>o.span).map(o=>o.span).join('；')||''])]);
  if($('exportAspects')) $('exportAspects').onclick=()=>csv('filtered_aspects.csv',[['post_id','aspect','subaspect','polarity','evidence_type','span'],...aspects.map(a=>[a.post_id,a.aspect,a.subaspect,a.polarity,a.evidence_type,a.span])]);
  if($('copyCommand')) $('copyCommand').onclick=async()=>{try{await navigator.clipboard.writeText(D.raw_only?'python examples/build_quick_delivery.py "'+(D.source_file||'input.xlsx')+'" --request analysis_request.json --response analysis_response.json':'python examples/build_classic.py --request analysis_request.json --response analysis_response.json'); notice='命令已复制';}catch{notice='浏览器限制剪贴板，请手动复制命令';} render()};
  if($('runPython')) $('runPython').onclick=async()=>{
    if(!['127.0.0.1','localhost'].includes(location.hostname)||location.protocol!=='http:'){notice=D.raw_only?'当前为离线文件；启动 serve_release.py --source 原始文件 或使用 JSON 往返。':'当前为离线文件，请启动 python examples/serve_release.py 后从本地地址打开。'; render(); return}
    lastRequest=requestObj(); response=null; notice='正在调用本地 Python…'; render();
    try{ const res=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(lastRequest)}); const obj=await res.json(); if(!res.ok) throw Error(obj.error||res.status); validateExchange(obj); response=obj; notice='本地 Python 重算完成，帖子范围校验通过。'; }
    catch(e){ notice='失败：'+e.message; }
    render();
  };
}
$('importFile').onchange=async()=>{try{const file=$('importFile').files[0]; if(!file)return; const obj=JSON.parse(await file.text()); validateExchange(obj); if(obj.kind==='analysis_request'){ lastRequest=obj; response=null; notice='请求已恢复。'; go({...Object.fromEntries(FILTER_KEYS.map(k=>[k,obj.filters[k]||''])), ...obj.pivot, tab:'explorer', page:0}); } else { response=obj; notice='Python 响应已导入并通过校验。'; go({...Object.fromEntries(FILTER_KEYS.map(k=>[k,obj.filters[k]||''])), ...obj.pivot, tab:'explorer', page:0}); }}catch(e){ notice='失败：'+e.message; render(); } finally { $('importFile').value=''; }};
$('close').onclick=()=>$('detail').close();
function render(){
  const posts=filteredPosts(); const ids=new Set(posts.map(p=>+p.id)); const issues=filteredIssues(ids); const aspects=filteredAspects(ids);
  renderNav(); renderFilters(); renderScopebar(posts, issues, aspects); $('main').innerHTML=renderMain(posts, issues, aspects); renderOps(posts, issues, aspects); bindAll(posts, issues, aspects);bindWorkspace();bindInsights(posts);
}

