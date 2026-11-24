"""Evidence-bound event families and aspect metrics. No implicit inference."""
from collections import Counter, defaultdict
from itertools import combinations
from .tu_stage2 import merge_issues, issue_summary


def reviewed_events(tasks, reviews, spec, data):
    task_map={t['pair_id']:t for t in tasks}
    if len(task_map)!=len(tasks): raise ValueError('duplicate pair task')
    posts={p.id:p for p in data.posts}; seen=set(); groups=defaultdict(set); edges=defaultdict(set); envelopes=[]
    for r in reviews:
        result={k:v for k,v in r.items() if k!='event_key'}; key=r['pair_id']
        if key in seen: raise ValueError('duplicate review')
        seen.add(key); t=task_map[key]
        for side in ('a','b'):
            p=posts[t[side]['post_id']]
            if (p.fingerprint,p.headline,p.content)!=(t[side]['fingerprint'],t[side]['headline'],t[side]['content']): raise ValueError('stale task')
        env=spec.envelope(t,result,model='GPT-6.2 dialogue',source='targeted_dialogue_review')
        # Registry validation is retrospective; original review was not a recorded API request.
        env['prompt_execution']='schema_validated_dialogue_not_api'; envelopes.append(env)
        if result['relation']=='same_event':
            e=r.get('event_key'); a,b=sorted([t['a']['post_id'],t['b']['post_id']]);
            if not e: raise ValueError('missing event key')
            groups[e].update([a,b]); edges[e].add((a,b))
    events=[]
    for e,ids in sorted(groups.items()):
        # Prevent chaining unrelated posts through bridge edges.
        if set(combinations(sorted(ids),2))!=edges[e]: raise ValueError('event requires complete reviewed pair support')
        events.append(dict(event_key=e,members=sorted(ids),buzz=len(ids),platforms=dict(Counter(posts[i].platform for i in sorted(ids))),dates=dict(Counter(posts[i].date for i in sorted(ids)))))
    return {'reviewed_pairs':len(seen),'candidate_pairs':len(tasks),'relations':dict(Counter(x['result']['relation'] for x in envelopes)),'events':events,'reviewed_event_posts':len(set().union(*groups.values())) if groups else 0,'envelopes':envelopes,'warning':'Reviewed shared report families, not verified incidents; scope restricted to lexical candidates.'}


def aspect_metrics(aspects, data):
    groups=defaultdict(lambda: defaultdict(set)); sub=defaultdict(set)
    for a in aspects:
        groups[a.aspect][a.polarity].add(a.post_id); sub[(a.aspect,a.subaspect,a.polarity)].add(a.post_id)
    return {'posts':len(data.posts),'observations':len(aspects),'covered_posts':len({a.post_id for a in aspects}),'topics':{k:{p:len(ids) for p,ids in v.items()} for k,v in groups.items()},'subtopics':[dict(topic=k[0],subtopic=k[1],polarity=k[2],posts=len(v)) for k,v in sorted(sub.items())], 'warning':'Targeted sample; no population-level aspect sentiment rate.'}
