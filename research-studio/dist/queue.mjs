import {platforms,localSource,plan,matches} from './planner.mjs';
import {runPool} from './pool.mjs';
import {collect} from './sources.mjs';
const $=id=>document.getElementById(id),e=(t,s)=>{let n=document.createElement(t);n.textContent=s??'';return n};
const day=t=>new Date(t+8*3600000).toISOString().slice(0,10);
function span(days){$('to').value=day(Date.now());$('from').value=day(Date.now()-(days-1)*86400000)}
export function setup(api){
 let control=null;let notify=localStorage.getItem('winnie-notify')==='yes';
 for(const [value,name] of Object.entries(platforms)){let l=e('label'),c=e('input');c.type='checkbox';c.value=value;c.checked=value==='apple';l.append(c,document.createTextNode(name));$(localSource(value)?'domestic':'overseas').append(l)}
 for(const n of [7,30,90]){let b=e('button','近 '+n+' 天');b.onclick=()=>{span(n);preview()};$('presets').append(b)}span(30);
 const config=()=>plan({start:$('from').value,end:$('to').value,json:$('keywords').value,sources:[...$('sources').querySelectorAll(':checked')].map(x=>x.value),limit:$('limit').value,minutes:$('minutes').value});
 function preview(){if(control)return;try{const p=config(),web=p.jobs.filter(j=>!localSource(j.source)),local=p.jobs.length-web.length;
 $('preview').replaceChildren(e('strong',p.jobs.length+' 项查询'),e('p',p.start+' 至 '+p.end+' · 北京时间'),e('p',web.length+' 项网页执行 / '+local+' 项桌面执行'),e('p','网页最多命中 '+(web.length*p.limit).toLocaleString()+' 次原帖；跨组可能重复。'),e('small','Hacker News 与 Stack Exchange 可并行。到期停止：'+p.minutes+' 分钟。评论数量随实际返回。'));
 const details=e('details');details.append(e('summary','展开查询清单'));for(const j of p.jobs)details.append(e('p',platforms[j.source]+' · '+j.group.name+' / '+j.alias));$('preview').append(details);$('fetch').disabled=$('probe').disabled=!web.length;$('handoff').disabled=!local
 }catch(err){$('preview').textContent=err.message;$('fetch').disabled=$('probe').disabled=$('handoff').disabled=true}}
 $('settings').oninput=preview;preview();
 function permission(){$('permission').textContent=!('Notification'in window)?'此浏览器仅支持页面内提醒。':Notification.permission==='denied'?'系统通知已被浏览器阻止，结束时仍有页面提示。':notify&&Notification.permission==='granted'?'桌面提醒已启用。':'开启后系统会询问通知权限。'}
 permission();$('notify').onclick=async()=>{try{if('Notification'in window){notify=(await Notification.requestPermission())==='granted';localStorage.setItem('winnie-notify',notify?'yes':'no')}}catch{}permission()};
 function done(text){$('progress').textContent=$('notice').textContent=text;$('running').hidden=false;$('running').textContent=text+'　查看任务';if(notify&&'Notification'in window&&Notification.permission==='granted'){try{new Notification('声量研究室 · 任务结束',{body:text})}catch{$('permission').textContent='此设备无法显示系统通知，结果已显示在页面中。'}}}
 $('running').onclick=()=>$('input').showModal();
 $('handoff').onclick=()=>{const p=config();const a=e('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({format:'winnie-batch-1',start:p.start,end:p.end,platforms:p.sources.filter(localSource).map(s=>platforms[s]),groups:p.groups,limit:p.limit},null,2)],{type:'application/json'}));a.download='桌面采集任务.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);$('progress').textContent='桌面任务已导出。在桌面工作台选择“导入批量任务 JSON”后运行。'};
 async function run(trial){
 if(control)return;let p;try{p=config();if(!api.ready())throw Error('浏览器存储不可用，请检查站点权限')}catch(err){$('progress').textContent=err.message;return}
 const jobs=p.jobs.filter(j=>!localSource(j.source)),total=jobs.length;if(!total)return;
 const ctl=new AbortController();control=ctl;const start=Date.now(),deadline=start+p.minutes*60000;
 let completed=0,failed=0,postCount=0,commentCount=0,reason='',phase='准备',partial=0;const started=new Set();
 const statuses=jobs.map(j=>e('li',platforms[j.source]+' · '+j.group.name+' / '+j.alias+'　待运行'));
 const lines=(i,text)=>{statuses[i].textContent=platforms[jobs[i].source]+' · '+jobs[i].group.name+' / '+jobs[i].alias+'　'+text};
 $('jobs').replaceChildren(...statuses);$('queue').hidden=false;$('settings').disabled=true;$('probe').disabled=$('fetch').disabled=$('handoff').disabled=true;$('stop').hidden=false;$('running').hidden=false;
 const meter=e('progress'),status=e('p');meter.max=total;meter.value=0;$('meter').replaceChildren(meter,status);
 const update=()=>{const elapsed=Math.floor((Date.now()-start)/1000);status.textContent='已结束 '+(completed+failed)+' / '+total+' 项 · 原帖命中 '+postCount+' · 评论记录 '+commentCount+' · '+elapsed+' 秒';$('running').textContent=status.textContent+'　'+phase+'　查看任务';meter.value=completed+failed;if(Date.now()>=deadline&&!ctl.signal.aborted){reason='时间预算已用完';ctl.abort()}};
 const timer=setInterval(update,500);$('stop').onclick=()=>{reason='已停止';ctl.abort()};let fatal='';
 try{await api.begin();await runPool(jobs,ctl.signal,async index=>{started.add(index);const j=jobs[index];let hits=0,comments=0,warnings=0,lastWarning='';phase='连接 '+platforms[j.source];lines(index,phase);update();
 try{await collect({source:j.source,q:j.alias,start:p.start,end:p.end,limit:trial?Math.min(3,p.limit):p.limit,children:$('children').checked,signal:ctl.signal,warning:m=>{warnings++;lastWarning=m;lines(index,m)},admit:r=>matches(r.text,j),activity:s=>{phase=s;lines(index,s+' · '+hits+' 篇')},progress:n=>{hits=n;lines(index,'已取得 '+n+' 篇')},write:async batch=>{if(!batch.length)return;await api.write(batch.map(r=>({...r,queryGroup:j.group.name,alias:j.alias})));postCount+=batch.filter(x=>x.kind==='post').length;let c=batch.filter(x=>x.kind==='comment').length;commentCount+=c;comments+=c}});
 completed++;if(warnings)partial++;lines(index,(warnings?'部分完成':'完成')+' · '+hits+' 篇 / '+comments+' 条评论'+(warnings?' · '+warnings+' 项评论请求异常，最近一次：'+lastWarning:''))
 }catch(err){if(ctl.signal.aborted){lines(index,(reason||'已停止')+' · 已保存部分结果')}else{failed++;lines(index,'失败 · '+err.message+' · 已保存 '+hits+' 篇')}}
 await api.log({time:new Date().toISOString(),q:platforms[j.source]+' / '+j.group.name+' / '+j.alias,result:statuses[index].textContent+' ｜ '+p.start+' 至 '+p.end});update()})
 }catch(err){fatal=err.message}finally{clearInterval(timer);for(let i=0;i<total;i++)if(!started.has(i))lines(i,'未执行');phase=reason||'已结束';update();$('stop').hidden=true;$('settings').disabled=false;control=null;preview();
 let msg=(fatal?'执行异常：'+fatal:reason||'批量任务结束')+'。完成 '+completed+' 项（其中评论不完整 '+partial+' 项），失败 '+failed+' 项；保存原帖命中 '+postCount+' 次、评论 '+commentCount+' 条。';try{await api.log({time:new Date().toISOString(),q:'批量汇总',result:msg});await api.finish()}finally{done(msg)}}}
 $('probe').onclick=()=>run(true);$('fetch').onclick=()=>run(false)
}
