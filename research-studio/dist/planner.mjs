export const platforms={apple:'Ask Different',stackoverflow:'Stack Overflow',hn:'Hacker News',xhs:'小红书',dy:'抖音'};
export const localSource=s=>s==='xhs'||s==='dy';
export const fold=s=>s.normalize('NFKC').toLowerCase().replace(/[\p{P}\p{Z}\s]/gu,'');
function strings(v,label){if(!Array.isArray(v)||v.some(x=>typeof x!=='string'||!fold(x)))throw Error(label+' 应为非空字符串组成的数组');return [...new Map(v.map(x=>[fold(x),x.trim()])).values()]}
export function plan(conf){
 let j;try{j=JSON.parse(conf.json)}catch{throw Error('JSON 格式有误，请检查双引号、逗号和括号。')}
 if(!Array.isArray(j))throw Error('关键词根节点需要是数组。');
 if(!conf.sources.length||conf.sources.some(x=>!(x in platforms)))throw Error('请选择平台。');
 if(!conf.start||!conf.end||conf.start>conf.end)throw Error('请选择完整且有效的日期范围。');
 const groups=j.map((g,i)=>{if(!g||typeof g.name!=='string'||!g.name.trim())throw Error('第 '+(i+1)+' 组缺少 name');
 const any=strings(g.any,'any'),all=strings(g.all??[],'all'),exclude=strings(g.exclude??[],'exclude');if(!any.length)throw Error('每组至少需要一个 any 别名');return {name:g.name.trim(),any,all,exclude}});
 if(!groups.length)throw Error('请至少添加一组关键词。');
 const jobs=[];for(const source of conf.sources)for(const group of groups)for(const alias of group.any)jobs.push({source,group,alias});
 const limit=Number(conf.limit),minutes=Number(conf.minutes);if(!Number.isSafeInteger(limit)||limit<=0||!Number.isFinite(minutes)||minutes<=0)throw Error('篇数上限与时间预算必须大于零。');
 return {...conf,groups,jobs,limit,minutes}
}
export function matches(text,job){const s=fold(text);const contains=t=>t.trim().split(/\s+/).every(word=>s.includes(fold(word)));return contains(job.alias)&&job.group.all.every(contains)&&!job.group.exclude.some(contains)}
