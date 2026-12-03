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
