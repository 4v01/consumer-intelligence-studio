import {plan,platforms} from './planner.mjs';
const input=id=>document.getElementById(id);
const date=t=>new Date(t+28800000).toISOString().slice(0,10);
input('start').value=date(Date.now()-29*86400000);input('end').value=date(Date.now());
input('task').onsubmit=event=>{
 event.preventDefault();
 try{
  const p=plan({start:input('start').value,end:input('end').value,json:input('terms').value,
   sources:[...document.querySelectorAll('[name=source]:checked')].map(x=>x.value),limit:input('limit').value,minutes:1});
  const task={format:'winnie-batch-1',start:p.start,end:p.end,groups:p.groups,platforms:p.sources.map(s=>platforms[s]),limit:p.limit};
  const url=new URL('http://127.0.0.1:8765/');
  url.hash=new URLSearchParams({plan:JSON.stringify(task)}).toString();
  window.open(url,'_blank','noopener');input('message').textContent='在本机窗口确认任务并点击“运行报告取数”。若提示连接失败，请先运行启动脚本，再打开任务。';
 }catch(e){input('message').textContent=e.message}
};
