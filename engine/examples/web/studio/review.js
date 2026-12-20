function createReviewDesk(data) {
  const original = data.posts;
  const base = new Map(original.map(p => [+p.id, p]));
  const storageKey = 'ci.sentiment.review.v1.' + data.snapshot_sha256;
  const names = {'-1':'负面','0':'中性','1':'正面','2':'混合','9':'不明确'};
  const english = {Negative:'负面',Neutral:'中性',Positive:'正面',Mixed:'混合',Unclear:'不明确'};
  let draft = new Map(), applied = [], message = '', mode = 'all', lastReviewer = '';

  function validate(records) {
    if (!Array.isArray(records) || records.length > original.length) throw Error('复核记录数量无效');
    const valid = new Map();
    for (const r of records) {
      const p = base.get(r?.post_id);
      if (!p || r.fingerprint !== p.fingerprint || valid.has(r.post_id)) throw Error('原帖指纹不匹配或 ID 重复');
      if (Object.keys(r).sort().join() !== 'evidence,fingerprint,label,post_id,reason,reviewer' ||
          !Number.isInteger(r.label) || !Object.hasOwn(names,r.label)) throw Error('复核字段或标签无效');
      for (const [key,limit] of [['reviewer',80],['reason',500],['evidence',500]]) {
        if (typeof r[key] !== 'string' || [...r[key]].length > limit ||
            (key !== 'evidence' && !r[key].trim())) throw Error('请填写复核人和判断理由');
      }
      if (([-1,1,2].includes(r.label) && !r.evidence.trim()) ||
          !(p.headline.includes(r.evidence) || p.content.includes(r.evidence))) throw Error('证据须为标题或正文的连续原文');
      valid.set(r.post_id, r);
    }
    return valid;
  }
  function envelope(records) {
    return {schema:'ci.sentiment.review.v1', snapshot_sha256:data.snapshot_sha256, records};
  }
  function unpack(obj) {
    if (obj?.schema !== 'ci.sentiment.review.v1' || obj.snapshot_sha256 !== data.snapshot_sha256)
      throw Error('复核文件与当前快照不匹配');
    return validate(obj.records);
  }
  const sorted = map => [...map.values()].sort((a,b)=>a.post_id-b.post_id);
  if (data.review_hints) {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) draft = unpack(JSON.parse(saved));
    } catch { message = '本机草稿未能读取，可导入已下载的复核文件。'; }
  }
  function sameRecord(a,b) {
    return a===b || (!!a && !!b && Object.keys(a).every(k=>a[k]===b[k]));
  }
  async function commit(next) {
    const previous=draft;
    const changed=[...new Set([...previous.keys(),...next.keys()])].filter(id=>!sameRecord(previous.get(id),next.get(id)));
    function write() {
      let text;
      try { text=localStorage.getItem(storageKey); }
      catch { draft=next;message+=' 浏览器无法保存草稿，请导出备份。';return; }
      const merged=text?unpack(JSON.parse(text)):new Map();
      for(const id of changed) {
        if(!sameRecord(merged.get(id),previous.get(id)) && !sameRecord(merged.get(id),next.get(id))) {
          throw Error('其他窗口已修改 #'+id+'，请导出当前草稿并刷新核对。');
        }
        if(next.has(id))merged.set(id,next.get(id));else merged.delete(id);
      }
      try { localStorage.setItem(storageKey,JSON.stringify(envelope(sorted(merged)))); }
      catch { message+=' 浏览器无法保存草稿，请导出备份。'; }
      draft=merged;
    }
    if(navigator.locks) await navigator.locks.request(storageKey,write);else write();
  }
  function postsFor(records) {
    const edits = validate(records);
    return original.map(p=>{
      const r = edits.get(+p.id);
      return r ? {...p,historical_sentiment:p.revised_sentiment,revised_sentiment:String(r.label),sentiment_source:'human_review'} : p;
    });
  }
  function activate(records) {
    data.posts = postsFor(records);
    applied = [...records];
    for (const p of data.posts) POSTS.set(+p.id,p);
    sessionView.lastRequest = null;
    sessionView.response = null;
    sessionView.notice = '';
  }
  function matchesApplied(records) {
    const checked=validate(records);
    return checked.size===applied.length && applied.every(r=>sameRecord(r,checked.get(r.post_id)));
  }
  function queue(posts) {
    const disagree = p => {
      const h = data.review_hints[p.id];
      return h.unstable || (h.skill && h.skill.label !== h.label);
    };
    const sortedPosts = posts.filter(p=>mode==='saved'?draft.has(+p.id):mode==='pending'?!draft.has(+p.id):
      mode==='conflict'?disagree(p):mode==='model'?data.review_hints[p.id].label!==data.review_hints[p.id].challenger:true).sort((a,b)=>Number(!!disagree(b))-Number(!!disagree(a)) || +a.id-+b.id);
    const pages = Math.max(1,Math.ceil(sortedPosts.length/20));
    state.page = Math.min(state.page,pages-1);
    const rows = sortedPosts.slice(state.page*20,state.page*20+20).map(p=>{
      const h = data.review_hints[p.id], r = draft.get(+p.id);
      return [`<button class="review-doc" data-review-id="${+p.id}"><b>复核 #${+p.id}</b><span>${esc(p.headline || p.content.slice(0,70))}</span></button>`,
        names[p.sentiment_c],names[base.get(+p.id).revised_sentiment],english[h.label],english[h.challenger],
        h.skill?english[h.skill.label]:'未运行',r?esc(names[r.label]):'待复核'];
    });
    const pendingChanges=!matchesApplied(sorted(draft));
    return `<section class="panel review-summary"><div class="review-overview"><div><h2>复核版本</h2><small>草稿 ${draft.size} 条 · 当前分析已应用 ${applied.length} 条</small></div>
      <div class="review-actions"><button id="restoreReviews" ${applied.length?'':'disabled'}>切回历史 TU</button>
      <button id="applyReviews" class="primary" ${pendingChanges?'':'disabled'}>应用草稿到分析</button></div></div>
      <p class="subtle">单帖保存后进入草稿，点击应用后纳入当前分析和新建报告。</p>
      ${message?`<p class="status" role="status">${esc(message)}</p>`:''}</section>
      <section class="panel"><div class="card-head"><h2>复核队列</h2><div class="review-actions"><button id="readReviews">导入草稿</button>
      <button id="saveReviews" ${draft.size?'':'disabled'}>导出草稿</button><input id="reviewFile" type="file" accept=".json" hidden></div></div>
      <div class="review-list-controls"><label>队列 ${select('reviewMode',[['all','全部帖子'],['conflict','双通道分歧或复读不一致'],['model','本地两模型分歧'],['pending','待复核'],['saved','已有草稿']],mode)}</label>
      <small>${sortedPosts.length} 帖 · 第 ${state.page+1} / ${pages} 页</small></div>
      <div class="review-table">${rows.length?table(['帖子与原文','TI','历史 TU','原模型','调优候选','Skill','人工草稿'],rows):'<p>当前队列没有符合条件的帖子。</p>'}</div>
      <div class="smallbtns"><button id="prevPage" ${!state.page?'disabled':''}>上一页</button><button id="nextPage" ${state.page+1>=pages?'disabled':''}>下一页</button></div></section>`;
  }
  function edit(id) {
    const p = base.get(id), h = data.review_hints[id], r = draft.get(id);
    const skill = h.skill ? english[h.skill.label] + ' · ' + h.skill.reason : '未运行';
    $('detailbody').innerHTML = `<h2 id="detail-title">复核 #${id}</h2><h3>${esc(p.headline)}</h3><p class="source">${esc(p.content)}</p>
      <button type="button" id="copyEvidence">取用选中的原文</button>
      <h3 class="edit-heading">模型与历史判断</h3><div class="review-compare"><div><small>原始 TI / 历史 TU</small><b>${names[p.sentiment_c]} / ${names[p.revised_sentiment]}</b></div>
      <div><small>本地候选 · ${h.partition==='train'?'训练内预测':'非训练样本'}</small><b>${english[h.label]} · 得分 ${h.score.toFixed(2)}</b></div>
      <div><small>调优候选 · 含 TI 先验</small><b>${english[h.challenger]} · 得分 ${h.challenger_score.toFixed(2)}</b></div>
      <div><small>Skill ${h.unstable?'· 复读不一致':''}</small><b>${esc(skill)}</b></div></div>
      <form id="reviewForm"><h3 class="edit-heading">人工判断</h3><div class="review-fields"><label>人工标签${select('reviewLabel',Object.entries(names),r?.label??p.revised_sentiment)}</label>
      <label>复核人<input id="reviewer" maxlength="80" required value="${esc(r?.reviewer||lastReviewer)}"></label></div>
      <label>原文证据（负面、正面、混合必填）<textarea id="evidenceSpan" maxlength="500">${esc(r?.evidence||'')}</textarea></label>
      <label>判断理由<textarea id="reviewReason" maxlength="500" required>${esc(r?.reason||'')}</textarea></label>
      <p id="reviewError" role="alert"></p><div class="smallbtns"><button class="primary" type="submit">保存草稿</button>${r?'<button type="button" id="discardReview">移除此条草稿</button>':''}</div></form>`;
    $('detail').setAttribute('aria-label','情感复核');
    $('detail').showModal();
    $('copyEvidence').onmousedown=e=>e.preventDefault();
    $('copyEvidence').onclick=()=>{
      const span=String(window.getSelection()).trim();
      if(!span || span.length>500 || !(p.headline.includes(span)||p.content.includes(span))) {
        $('reviewError').textContent='请先选中标题或正文中最多 500 字的连续片段。';return;
      }
      $('evidenceSpan').value=span;$('reviewError').textContent='';
    };
    $('reviewForm').onsubmit = async e=>{
      e.preventDefault();
      const rec = {post_id:id,fingerprint:p.fingerprint,label:Number($('reviewLabel').value),reviewer:$('reviewer').value.trim(),
        reason:$('reviewReason').value.trim(),evidence:$('evidenceSpan').value};
      try {
        validate([rec]);message='已保存 #'+id+' 的草稿。';
        await commit(new Map(draft).set(id,rec));
      } catch (err) { $('reviewError').textContent=err.message; return; }
      lastReviewer=rec.reviewer;$('detail').close();render();(document.querySelector('[data-review-id="'+id+'"]')||$('reviewMode'))?.focus({preventScroll:true});
    };
    if ($('discardReview')) $('discardReview').onclick=async()=>{
      try {
        const next=new Map(draft);next.delete(id);message='已移除草稿。';await commit(next);$('detail').close();render();(document.querySelector('[data-review-id="'+id+'"]')||$('reviewMode'))?.focus({preventScroll:true});
      } catch(err) {$('reviewError').textContent=err.message}
    };
  }
  function bind() {
    if (!$('reviewMode')) return;
    $('reviewMode').onchange=e=>{mode=e.target.value;go({page:0})};
    document.querySelectorAll('[data-review-id]').forEach(b=>b.onclick=()=>edit(+b.dataset.reviewId));
    $('applyReviews').onclick=()=>{activate(sorted(draft));message='分析口径已更新。';render()};
    $('restoreReviews').onclick=()=>{activate([]);message='已恢复历史分析口径。';render()};
    $('saveReviews').onclick=()=>downloadJson('sentiment_reviews.json',envelope(sorted(draft)));
    $('readReviews').onclick=()=>$('reviewFile').click();
    $('reviewFile').onchange=async e=>{
      try {
        const f=e.target.files[0]; if (!f) return;
        const incoming=unpack(JSON.parse(await f.text()));
        const merged=new Map(draft);
        for(const [id,r] of incoming) {
          if(draft.has(id) && Object.keys(r).some(k=>r[k]!==draft.get(id)[k])) throw Error('与本机草稿冲突 #'+id+'，请先核对该条');
          merged.set(id,r);
        }
        message='已合并导入 '+incoming.size+' 条。';await commit(merged);
      } catch(err) {message='导入失败：'+err.message}
      render();
    };
  }
  return {queue, bind, postsFor, matchesApplied, get applied(){return applied}, get historical(){return original}};
}

