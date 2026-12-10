export const day=t=>t&&Number.isFinite(Date.parse(t))?new Date(Date.parse(t)+28800000).toISOString().slice(0,10):'';
export const key=r=>JSON.stringify([r.platform,r.post,r.kind,r.id]);
export function normalize(r){if(!r||!r.id||!r.post||!r.platform||!['post','comment'].includes(r.kind)||!Number.isFinite(Date.parse(r.observed)))throw Error('缺少有效的 ID、所属帖、平台、类型或观测时间');return {...r,id:String(r.id),post:String(r.post),text:String(r.text??''),observed:new Date(r.observed).toISOString()}}
export function merge(rows,batch){const m=new Map(rows.map(r=>[key(r)+r.observed,r]));for(const v of batch){const r=normalize(v);m.set(key(r)+r.observed,r)}return [...m.values()]}
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[\s\p{P}]/gu,'');
export function project(rows,f={}){const m=new Map();for(const r of rows){if(f.platform&&r.platform!==f.platform||f.until&&day(r.observed)>f.until)continue;const k=key(r);if(!m.has(k))m.set(k,[]);m.get(k).push(r)}const list=[];for(const h of m.values()){h.sort((a,b)=>a.observed.localeCompare(b.observed));const r=h.at(-1),d=day(r.published);if(f.start&&(!d||d<f.start)||f.end&&(!d||d>f.end)||f.q&&!f.q.trim().split(/\s+/).every(t=>norm(r.text).includes(norm(t))))continue;list.push({...r,h})}return list.sort((a,b)=>String(b.published??'').localeCompare(String(a.published??'')))}
export function demo(){const a=[],notes=['导航半小时后的发热表现','夜景人像对焦体验','更新后的待机耗电','无线充电温度观察','通勤时的信号变化','视频切换镜头测试'],comments=['同样的场景我也遇到了。','我的设备暂时没有复现。','更新以后好一些。','请问系统版本是多少？','使用时间长了更明显。','换了线，结果相同。'];for(let i=0;i<12;i++){let platform=['小红书','抖音','哔哩哔哩'][i%3],post='demo-'+i,published='2024-09-'+String(10+i).padStart(2,'0')+'T04:00:00Z';for(let w=0;w<2;w++){let observed='2024-10-0'+(2+4*w)+'T04:00:00Z';a.push({kind:'post',platform,id:post,post,published,observed,text:'iPhone 16｜'+notes[i%6],author:'测试作者 '+(1+i),likes:12+i*4+w*10,comments:4+w*2,shares:1+w,saves:3+i});for(let j=0;j<4+w*2;j++)a.push({platform,kind:'comment',post,id:post+'-'+j,parent:j===5?post+'-0':null,published:j<4?published:'2024-10-04T09:00:00Z',observed,text:comments[(j+i)%6],author:'测试参与者 '+(j+1),likes:i+j+(j===0?12:1)*w})}}return merge([],a)}
export function mediaGroup(platform){
 if(['小红书','抖音','哔哩哔哩'].includes(platform))return '国内主流媒体';
 if(['Ask Different','Stack Overflow','Hacker News'].includes(platform))return '国外主流媒体';
 return '未分类';
}
export function groupCounts(rows){
 const counts=new Map();
 for(const row of rows){
  const group=mediaGroup(row.platform),n=counts.get(group)||[0,0];
  n[row.kind==='post'?0:1]++;counts.set(group,n);
 }
 return [...counts].sort().map(([group,n])=>[group,...n]);
}
