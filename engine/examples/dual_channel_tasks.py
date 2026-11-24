"""Create blinded full-corpus tasks or merge externally returned skill envelopes.
No network requests; all outputs contain private data and stay in the selected review directory.
"""
import argparse,json
from pathlib import Path
from collections import Counter
from consumer_intelligence import Reader
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.review_workflow import blind_task,ingest_skill
from consumer_intelligence.dual_channel import compare_sentiment,compare_aspects,review_status
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--results',type=Path,action='append',default=[]);p.add_argument('--source',type=Path,default=ROOT/'case/source/AC Quiz(1).xlsx');p.add_argument('--out',type=Path,default=ROOT/'case/review');a=p.parse_args();out=a.out
    posts=Reader().read(a.source).posts;target='iPhone 16 系列';taxonomy=json.loads((ROOT/'config/taxonomy.v1.json').read_text())['topics'];specs={k:PromptSpec.load(ROOT/f'config/prompts/{k}.v1.json') for k in ('sentiment','absa','event_pair')};rows=json.loads((out/'post_predictions.json').read_text());local={r['post_id']:r for r in rows};aspects=json.loads((out/'aspect_segment_candidates.json').read_text());events=json.loads((out/'event_predictions_refined.json').read_text());event_local={r['pair_id']:r for r in events};tasks={};seen=set()
    for post in posts:
        if local[post.id]['fingerprint']!=post.fingerprint:raise ValueError('Post changed since local prediction')
        for kind in ('sentiment','absa'):
            spec=specs[kind];b=blind_task(spec,spec.task(post,target,taxonomy));b['task_id']=f'{kind}:{post.id}';tasks[(kind,b['input_sha256'])]=b
    lookup={p.id:p for p in posts}
    for key in event_local:
        i,j=map(int,key.split(':'));spec=specs['event_pair'];b=blind_task(spec,spec.pair_task(lookup[i],lookup[j],target));b['task_id']='event_pair:'+key;tasks[('event_pair',b['input_sha256'])]=b
    for kind in specs:
        (out/f'blind_{kind}_tasks.jsonl').write_text(''.join(json.dumps(b,ensure_ascii=False)+'\n' for (k,_),b in tasks.items() if k==kind))
    validated={};envelopes={};errors=[]
    previous=out/'dual_channel_queue.json'
    saved=[r['skill_envelope'] for r in json.loads(previous.read_text(encoding='utf8')) if 'skill_envelope' in r] if previous.exists() else []
    def merge(records,external):
        for record in records:
            env=record.get('envelope',record)
            key=(env.get('prompt_id'),env.get('input_sha256'))
            try:
                if key not in tasks:raise ValueError('Unknown or stale task')
                result=ingest_skill(specs[key[0]],tasks[key]['task'],env)
                if key in validated:
                    if key in envelopes and envelopes[key]==env:continue
                    raise ValueError('Duplicate result; use explicit new run/version')
                validated[key]=result
                if external:envelopes[key]=env
            except Exception as exc:
                errors.append({'prompt_id':key[0],'input_sha256':key[1],'error':str(exc)})
    merge(json.loads((out/'skill_pilot.json').read_text(encoding='utf8')),False)
    merge(saved,True)
    for path in a.results:
        raw=path.read_text(encoding='utf8')
        merge([json.loads(line) for line in raw.splitlines() if line.strip()] if path.suffix=='.jsonl' else json.loads(raw),True)
    queue=[]
    for key,b in tasks.items():
        kind=key[0];t=b['task'];skill=validated.get(key)
        if kind=='sentiment':l=local[t['post_id']]['local'];status=compare_sentiment(l,skill)
        elif kind=='absa':l=aspects[str(t['post_id'])];status=compare_aspects(l,skill['observations'] if skill is not None else None)
        else:
            r=event_local[t['pair_id']];l={'relation':r['local'],'score':r['score'],'operational_prediction':r['operational_prediction']};relation=skill['relation'] if skill else None;status=review_status(l['relation'],relation if relation in ('same_event','uncertain',None) else 'not_same_event');status='uncertain_review' if skill and l['operational_prediction']=='abstain' else status
        queue.append({'task_id':b['task_id'],'input_sha256':b['input_sha256'],'prompt_sha256':b['prompt_sha256'],'local':l,'skill':skill,'status':status,**({'skill_envelope':envelopes[key]} if key in envelopes else {})})
    priority={'disagreement':0,'uncertain_review':1,'agreement_review':1,'both_empty_review':2,'missing_skill':3,'agreement_sample_audit':4};queue.sort(key=lambda x:(priority[x['status']],x['task_id']))
    import tempfile,os
    with tempfile.NamedTemporaryFile(dir=out, mode='w',encoding='utf8',delete=False) as pending:
        json.dump(queue,pending,ensure_ascii=False,indent=2)
    os.replace(pending.name,previous)
    (out/'skill_import_errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2));print(json.dumps({'tasks':len(tasks),'validated_skill':len(validated),'routes':dict(Counter(r['status'] for r in queue)),'errors':len(errors)},ensure_ascii=False))
if __name__=='__main__':main()
