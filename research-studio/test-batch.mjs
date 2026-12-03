import assert from 'node:assert/strict';
import {plan,matches,localSource} from './dist/planner.mjs';
import {collect} from './dist/sources.mjs';
const spec={sources:['apple','hn','xhs'],start:'2024-02-01',end:'2024-02-29',json:JSON.stringify([{name:'发热',any:['iphone','手机'],all:['发热'],exclude:['广告']}]),limit:10000,minutes:3};
const result=plan(spec);assert.equal(result.jobs.length,6);assert.equal(result.jobs.filter(j=>!localSource(j.source)).length,4);
assert(matches('ＩＰＨＯＮＥ，发 热',result.jobs[0]));assert(!matches('iPhone 发热广告',result.jobs[0]));
assert.throws(()=>plan({...spec,json:'{'}));assert.throws(()=>plan({...spec,start:'2025-01-01'}));
globalThis.DOMParser=class{parseFromString(s){return {body:{textContent:s}}}};
let calls=[],saved=[];globalThis.fetch=async url=>{calls.push(String(url));return {ok:true,json:async()=>({nbPages:1,hits:[{title:'iPhone 广告',objectID:'1'},{title:'iPhone 发热',objectID:'2'}]})}};
await collect({source:'hn',q:'iphone',limit:10000,start:spec.start,end:spec.end,children:false,signal:new AbortController().signal,write:async r=>saved.push(...r),progress(){},admit:r=>matches(r.text,result.jobs[0])});assert.equal(saved.length,1);assert.equal(saved[0].id,'2');assert(calls[0].includes('numericFilters'));
console.log('通过：平台批量、别名展开、排除词、格式校验、日期边界、目标 10000 遇来源结束提前完成。')

const {runPool}=await import('./dist/pool.mjs');
const {groupCounts}=await import('./dist/core.mjs');
const starts=[],stops=new AbortController();let release;
const gate=new Promise(ok=>release=ok);
const pending=runPool(['apple','stackoverflow','hn','hn','hn'].map(source=>({source})),stops.signal,async i=>{starts.push(i);await gate});
assert.deepEqual(starts,[0,2,3]);stops.abort();release();await pending;assert.deepEqual(starts,[0,2,3]);
assert.deepEqual(groupCounts([{platform:'抖音',kind:'post'},{platform:'Hacker News',kind:'comment'}]),[['国内主流媒体',1,0],['国外主流媒体',0,1]]);
const neverStop=new AbortController().signal,questions=Array.from({length:2},(_,i)=>({question_id:i+1,creation_date:1720000000,title:'iPhone',body:'ok'}));
let urls=[],warnings=[];saved=[];
globalThis.fetch=async raw=>{
 const url=new URL(raw);urls.push(url.pathname);
 const items=url.pathname.endsWith('advanced')?questions:url.pathname.endsWith('answers')?[{question_id:2,answer_id:9,creation_date:1720000020}]:url.pathname.includes('/answers/')?[{post_id:9,comment_id:10,creation_date:1720000030}]:[];
 const fail=url.pathname.includes('/questions/')&&url.pathname.endsWith('/comments');
 return {ok:!fail,status:fail?400:200,json:async()=>fail?{error_message:'bad fixture'}:{items,has_more:false}};
};
await collect({source:'apple',q:'iPhone',limit:100,children:true,signal:neverStop,write:async r=>saved.push(...r),progress(){},warning:m=>warnings.push(m)});
assert.equal(urls.length,4);assert.match(warnings[0],/HTTP 400.*bad fixture/);assert.equal(saved.at(-1).post,'2');assert.equal(saved.at(-1).parent,'a-9');
let pages=[];globalThis.fetch=async raw=>{let u=new URL(raw),page=Number(u.searchParams.get('page'));pages.push(page);return {ok:true,json:async()=>({has_more:pages.length<26,items:[{...questions[0],question_id:pages.length,creation_date:1720000000-pages.length}]})}};
await collect({source:'apple',q:'iPhone',limit:100,children:false,signal:neverStop,write:async()=>{},progress(){}});
assert.equal(pages.length,26);assert.equal(Math.max(...pages),25);assert.equal(pages.at(-1),1);
console.log('通过：分来源并发与停止、评论批量读取、评论错误隔离、匿名分页边界、媒体组对照。');
