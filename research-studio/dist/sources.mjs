const text=s=>new DOMParser().parseFromString(String(s??''),'text/html').body.textContent.trim(),stamp=n=>new Date(n*1000).toISOString(),now=()=>new Date().toISOString();
async function get(url,signal,activity=()=>{}){
 for(let attempt=0;;attempt++){
  signal.throwIfAborted();
  let response;
  try{response=await fetch(url,{signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})}
  catch(error){signal.throwIfAborted();if(attempt===0){activity('网络未响应，重试一次');await pause(700,signal);continue}throw Error(error.name==='TimeoutError'?'来源响应超时':'无法连接来源（网络或跨域响应）')}
  if(response.ok)return response.json();
  const detail=await response.json().catch(()=>({}));
  const message=detail.error_message||detail.message||'';
  if(attempt===0&&[502,503,504].includes(response.status)){activity('来源暂不可用，重试一次');await pause(1000,signal);continue}
  throw Error('HTTP '+response.status+(message?' · '+message:''));
 }
}
export async function collect({source,q,limit,start,end,children,signal,write,progress,admit=()=>true,activity=()=>{},warning=()=>{}}){
const seen=new Set();let n=0;const epoch=(d,e)=>Math.floor(Date.parse(d+'T'+(e?'23:59:59':'00:00:00')+'+08:00')/1000);
if(source==='hn'){for(let page=0;;page++){activity("搜索第 "+(page+1)+" 页");const arg=new URLSearchParams({query:q,tags:'story',page,hitsPerPage:Math.min(50,limit)});const bounds=[start?'created_at_i>='+epoch(start):'',end?'created_at_i<='+epoch(end,true):''].filter(Boolean);if(bounds.length)arg.set('numericFilters',bounds.join(','));const data=await get('https://hn.algolia.com/api/v1/search_by_date?'+arg,signal,activity);for(const h of data.hits){const id=String(h.objectID);if(seen.has(id))continue;seen.add(id);let root={kind:'post',platform:'Hacker News',post:id,id,text:text([h.title,h.story_text].filter(Boolean).join('\n')),published:h.created_at,observed:now(),author:h.author,score:h.points,comments:h.num_comments,url:'https://news.ycombinator.com/item?id='+id};if(!admit(root))continue;await write([root]);progress(++n);if(children&&h.num_comments!==0){activity("正在获取评论树");let d;try{d=await get('https://hn.algolia.com/api/v1/items/'+id,signal,activity)}catch(error){signal.throwIfAborted();warning('评论树 '+id+' · '+error.message);if(n>=limit)return n;continue}let stack=(d.children||[]).map(x=>[x,null]),records=[];while(stack.length){let [c,parent]=stack.pop();if(c.text)records.push({...root,kind:'comment',id:String(c.id),parent,text:text(c.text),author:c.author,published:c.created_at,observed:now(),score:c.points??null,comments:null,url:'https://news.ycombinator.com/item?id='+c.id});for(const a of c.children||[])stack.push([a,String(c.id)])}await write(records)}if(n>=limit)return n}if(!data.hits.length||page+1>=data.nbPages)return n}}
async function* pages(path,params={},label='评论与回复'){
 // Anonymous access supports pages 1–25. Continue searches with an overlapping
 // creation-time cursor, deduplicating boundary posts by question ID.
 let page=1;
 for(;;){
  const stage=label+'第 '+page+' 页';
  activity(stage+' · 等待响应');
  const args=new URLSearchParams({site:source,pagesize:100,page,filter:'withbody',...params});
  let d;
  try{d=await get('https://api.stackexchange.com/2.3/'+path+'?'+args,signal,activity)}
  catch(error){signal.throwIfAborted();throw Error(stage+' · '+error.message)}
  if(d.backoff){activity('来源要求等待 '+d.backoff+' 秒');await pause(d.backoff*1000,signal)}
  yield d.items||[];
  if(!d.has_more)return;
  if(d.quota_remaining===0)throw Error('共享来源配额已用完');
  if(++page<=25)continue;
  const boundary=d.items?.at(-1)?.creation_date;
  if(path!=='search/advanced'||!boundary||boundary>=Number(params.todate))throw Error('匿名分页已达边界，已保留部分数据，请缩小时间范围');
  params={...params,todate:boundary};page=1;
 }
}
const dates={};if(start)dates.fromdate=epoch(start);if(end)dates.todate=epoch(end,true);
for await(const batch of pages('search/advanced',{q,...dates,sort:'creation',order:'desc'},'搜索')){
 const roots=new Map();
 for(const h of batch){
  const post=String(h.question_id);if(seen.has(post))continue;seen.add(post);
  const root={kind:'post',platform:source==='apple'?'Ask Different':'Stack Overflow',post,id:post,text:text(h.title)+'\n'+text(h.body),url:h.link,published:stamp(h.creation_date),observed:now(),author:text(h.owner?.display_name),views:h.view_count,score:h.score,license:h.content_license};
  if(!admit(root))continue;roots.set(post,root);if(n+roots.size>=limit)break;
 }
 if(!roots.size)continue;
 await write([...roots.values()]);n+=roots.size;progress(n);
 if(children){
  const ids=[...roots.keys()].join(';');
  const record=(root,v,type,parent)=>({...root,kind:'comment',id:type+'-'+(v.comment_id??v.answer_id),parent,text:text(v.body),published:stamp(v.creation_date),observed:now(),author:text(v.owner?.display_name),score:v.score,views:null,url:v.link||root.url+'#'+(v.comment_id?'comment'+v.comment_id+'_'+v.post_id:v.answer_id),license:v.content_license});
  async function comments(path,owner,parent){
   for await(const cs of pages(path))await write(cs.map(c=>record(owner(c),c,'c',parent(c))));
  }
  try{await comments('questions/'+ids+'/comments',c=>roots.get(String(c.post_id)),()=>null)}
  catch(error){signal.throwIfAborted();warning('原帖评论 · '+error.message)}
  try{
   for await(const answers of pages('questions/'+ids+'/answers',{},'回答')){
    if(!answers.length)continue;
    const parents=new Map(answers.map(a=>[a.answer_id,roots.get(String(a.question_id))]));
    await write(answers.map(a=>record(parents.get(a.answer_id),a,'a',null)));
    try{await comments('answers/'+[...parents.keys()].join(';')+'/comments',c=>parents.get(c.post_id),c=>'a-'+c.post_id)}
    catch(error){signal.throwIfAborted();warning('回答评论 · '+error.message)}
   }
  }catch(error){signal.throwIfAborted();warning('回答 · '+error.message)}
 }
 if(n>=limit)return n;
}
return n;
}
function pause(ms,signal){return new Promise((resolve,reject)=>{signal.throwIfAborted();const finish=()=>{signal.removeEventListener("abort",cancel);resolve()};const timer=setTimeout(finish,ms);const cancel=()=>{clearTimeout(timer);reject(signal.reason)};signal.addEventListener("abort",cancel,{once:true})})}
