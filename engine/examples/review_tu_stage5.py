"""Export blind tasks and full private review context; validate human decisions.
Usage: python examples/review_tu_stage5.py [--decisions path.json]
"""
from pathlib import Path
import argparse,json
from consumer_intelligence import Reader
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.review_workflow import blind_task,adjudicate,ingest_skill
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--decisions',type=Path);p.add_argument('--out',type=Path,default=ROOT/'outputs_tu5');args=p.parse_args();out=args.out
    queue=json.loads((out/'review_queue.json').read_text());rows={r['task_id']:r for r in queue};posts={p.id:p for p in Reader().read(ROOT.parent/'AC Quiz(1).xlsx').posts};taxonomy=json.loads((ROOT/'config/taxonomy.v1.json').read_text())['topics'];specs={k:PromptSpec.load(ROOT/f'config/prompts/{k}.v1.json') for k in ('sentiment','absa','event_pair')};target='iPhone 16 系列';event_tasks={r['task']['pair_id']:r['task'] for r in map(json.loads,(ROOT/'outputs_tu4/event_candidates.jsonl').read_text().splitlines())}
    # Prefer refined candidates, preserve initial comparisons in their own files.
    for r in json.loads((out/'aspect_review_refined.json').read_text()):rows[r['task_id']]=r
    for r in json.loads((out/'event_predictions_refined.json').read_text()):
        key='event:'+r['pair_id']
        if key in rows:rows[key]={**rows[key],'local':{'relation':r['local'],'score':r['score'],'operational_prediction':r['operational_prediction']},'status':r['status'] if r['operational_prediction']!='abstain' else 'uncertain_review'}
    tasks={};full=[];blind=[]
    for key,r in rows.items():
        kind,ident=key.split(':',1);kind='event_pair' if kind=='event' else kind;spec=specs[kind];task=event_tasks[ident] if kind=='event_pair' else spec.task(posts[int(ident)],target,taxonomy)
        # Match canonical review ID to prompt task ID.
        canonical=kind+':'+ident;item={**r,'task_id':canonical};
        if kind=='absa':item['skill']={'post_id':int(ident),'fingerprint':task['fingerprint'],'observations':r['skill']}
        tasks[canonical]=(spec,task,item);full.append({**item,'task':task});blind.append(blind_task(spec,task))
    (out/'human_review_tasks.json').write_text(json.dumps(full,ensure_ascii=False,indent=2));(out/'blind_skill_pilot_tasks.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in blind))
    # Verify stored pilot envelopes against original blind tasks.
    envelopes=json.loads((out/'skill_pilot.json').read_text());by_hash={r['input_sha256']:r for r in blind};n=0
    for env in envelopes:
        entry=by_hash[env['input_sha256']];ingest_skill(specs[env['prompt_id']],entry['task'],env);n+=1
    if args.decisions:
        decisions=json.loads(args.decisions.read_text());seen=set();results=[]
        for d in decisions:
            key=d['task_id']
            if key in seen:raise ValueError('Duplicate adjudication')
            seen.add(key);spec,task,item=tasks[key];results.append(adjudicate(spec,task,item,d))
        (out/'human_adjudicated.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print(f'{n} verified skill envelopes, {len(full)} review tasks; no automatic human acceptance')
if __name__=='__main__':main()
