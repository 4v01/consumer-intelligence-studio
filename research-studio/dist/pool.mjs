// The two Stack Exchange sites share a quota and a backoff policy.
export async function runPool(jobs, signal, run){
 const stack=[],hn=[];
 jobs.forEach((job,index)=>(job.source==='hn'?hn:stack).push(index));
 async function consume(indices){
  for(const index of indices){
   if(signal.aborted)return;
   await run(index);
  }
 }
 const hnIndices=hn.values();
 const outcomes=await Promise.allSettled([consume(stack),consume(hnIndices),consume(hnIndices)]);
 const failure=outcomes.find(result=>result.status==='rejected');
 if(failure)throw failure.reason;
}
