"""Offline workbench contract. Historic outputs remain immutable; review imports are explicit."""
import json
from pathlib import Path
from collections import Counter
from .prompt_registry import PromptSpec
from .review_workflow import ingest_skill, adjudicate
from .model_runner import digest
from .core import Reader

KINDS=('sentiment','absa','event_pair')

def load(root):
    root=Path(root)
    def read(p): return json.loads((root/p).read_text())
    specs={k:PromptSpec.load(root/f'config/prompts/{k}.v1.json') for k in KINDS}
    posts={p.id:p for p in Reader().read(root/'case/source/AC Quiz(1).xlsx').posts}
    tasks={}
    for k in KINDS:
        for line in (root/f'case/review/blind_{k}_tasks.jsonl').read_text().splitlines():
            b=json.loads(line);t=b['task'];key=b['task_id']
            if b['input_sha256']!=digest(t) or b['prompt_sha256']!=specs[k].sha256: raise ValueError('Stale task '+key)
            for p in ([t['a'],t['b']] if k=='event_pair' else [t]):
                original=posts[p['post_id']]
                if (p['fingerprint'],p['headline'],p['content'])!=(original.fingerprint,original.headline,original.content): raise ValueError('Source mismatch')
            tasks[key]=b
    repeats={}
    by_hash={(b['prompt_id'],b['input_sha256']):key for key,b in tasks.items()}
    for env in read('case/repeats/repeat_dialogue.json'):
        key=by_hash[(env['prompt_id'],env['input_sha256'])];repeats[key]=ingest_skill(specs[env['prompt_id']],tasks[key]['task'],env)
    first={}
    for env in read('case/review/skill_pilot.json'):
        key=by_hash[(env['prompt_id'],env['input_sha256'])];first[key]=ingest_skill(specs[env['prompt_id']],tasks[key]['task'],env)
    rows=[]
    for row in read('case/review/dual_channel_queue.json'):
        key=row['task_id'];b=tasks[key];k=b['prompt_id'];a=first.get(key);r=repeats.get(key)
        if 'skill_envelope' in row:
            if a is not None:raise ValueError('External result collides with frozen pilot '+key)
            a=ingest_skill(specs[k],b['task'],row['skill_envelope'])
        if row['input_sha256']!=b['input_sha256'] or row['prompt_sha256']!=b['prompt_sha256'] or row['skill']!=a:raise ValueError('Queue mismatch '+key)
        def semantic(x):
            if x is None:return None
            if k=='sentiment':return x['label']
            if k=='event_pair':return x['relation']
            return sorted(set((o['topic'],o['subtopic'],o['polarity'],o['product_target']) for o in x['observations']))
        unstable=a is not None and r is not None and semantic(a)!=semantic(r)
        route='skill_unstable' if unstable else row['status']
        item={**row,'task':b['task'],'repeat':r,'route':route}
        item['snapshot_sha256']=digest(item);rows.append(item)
    if len(rows)!=len(tasks) or len({r['task_id'] for r in rows})!=len(tasks):raise ValueError('Incomplete queue')
    import csv
    hist=list(csv.DictReader((root/'case/labels/TU.csv').open(encoding='utf-8-sig')))
    for p in hist:
        if posts[int(p['id'])].fingerprint!=p['fingerprint'] or str(posts[int(p['id'])].sentiment_c)!=p['original_sentiment'] or p.get('sentiment_c',p['original_sentiment'])!=p['original_sentiment']:raise ValueError('Historic source mismatch')
    return {'version':'0.3.6','posts':[{k:p[k] for k in ('id','date','platform','headline','content','url','original_sentiment','revised_sentiment','sentiment_source','fingerprint')} for p in hist], 'queue':rows,'issues':read('case/coding/canonical_issues.json'),'aspects':read('case/coding/aspect_observations.json'),'events':read('case/coding/events.json')['events'],'stability':read('case/repeats/repeatability.json')['summary']},specs

def validate_decisions(data,specs,decisions):
    rows={r['task_id']:r for r in data['queue']};seen=set();out=[]
    for d in decisions:
        key=d['task_id'];r=rows[key]
        if key in seen or d.get('snapshot_sha256')!=r['snapshot_sha256']:raise ValueError('Duplicate or stale decision '+key)
        seen.add(key)
        out.append(adjudicate(specs[key.split(':')[0]],r['task'],r,d))
    return out
