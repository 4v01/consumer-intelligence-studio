"""Compare validated independent run envelopes; never treat cache replay as inference."""
from collections import Counter
from itertools import combinations
from sklearn.metrics import cohen_kappa_score
from .review_workflow import ingest_skill
import re

ALIASES={'卡顿':'卡顿','系统卡顿':'卡顿','充电慢':'充电速度','充电速度慢':'充电速度','相机控制键':'相机键交互','按键交互':'相机键交互','侧边按键':'相机键交互','手感':'握持体验','握持':'握持体验','外观配色':'配色','颜色':'配色','续航能力':'续航','电池续航':'续航'}
def norm(s):
    s=re.sub(r'\s+','',s).casefold()
    return ALIASES.get(s,s)
def units(r,level):
    if level=='topic': return {(o['topic'],o['polarity'],o['product_target']) for o in r['observations']}
    if level=='subtopic': return {(o['topic'],norm(o['subtopic']),o['polarity'],o['product_target']) for o in r['observations']}
    return {(o['topic'],norm(o['subtopic']),o['polarity'],o['product_target'],o['evidence_type'],o['issue_status']) for o in r['observations']}
def jacc(a,b):return len(a&b)/len(a|b) if a or b else 1.0
def compare_runs(specs,tasks,left,right,*,allow_prompt_change=False):
    """tasks keyed by (prompt_id,input_sha256); specs keyed by prompt SHA."""
    def index(records):
        out={}
        for e in records:
            k=(e['prompt_id'],e['input_sha256'])
            if k in out:raise ValueError('Duplicate task in run')
            spec=specs[e['prompt_sha256']]; task=tasks[k]
            ingest_skill(spec,task,e);out[k]=e
        return out
    a,b=index(left),index(right); details=[]; report={}
    for k in sorted(a.keys()&b.keys()):
        x,y=a[k],b[k]
        if x['prompt_sha256']!=y['prompt_sha256'] and not allow_prompt_change:raise ValueError('Prompt changed: use intervention comparison')
        r,s=x['result'],y['result']; kind=k[0]; d={'kind':kind,'input_sha256':k[1],'task_id':r.get('post_id',r.get('pair_id')),'prompt_changed':x['prompt_sha256']!=y['prompt_sha256'],'cache_replay':bool(x.get('cache_hit') or y.get('cache_hit')),'same_run_id':bool(x.get('run_id') and x.get('run_id')==y.get('run_id')),'same_json':r==s}
        if kind=='absa':
            for level in ('topic','subtopic','full'):
                u,v=units(r,level),units(s,level);d[level+'_equal']=u==v;d[level+'_jaccard']=jacc(u,v);d[level+'_intersection']=len(u&v);d[level+'_union']=len(u|v)
            d['both_empty']=not r['observations'] and not s['observations'];d['evidence_equal']={o['span'] for o in r['observations']}=={o['span'] for o in s['observations']};d['left_units']=sorted(units(r,'subtopic'));d['right_units']=sorted(units(s,'subtopic'));d['equal']=d['subtopic_equal']
        else:
            field='label' if kind=='sentiment' else 'relation';d.update(left=r[field],right=s[field],equal=r[field]==s[field]);d['evidence_equal']=all(r.get(f)==s.get(f) for f in ('evidence_span','span_a','span_b'))
        details.append(d)
    for kind in sorted({k[0] for k in a.keys()|b.keys()}):
        ds=[d for d in details if d['kind']==kind];n=len(ds);z={'left_count':sum(k[0]==kind for k in a),'right_count':sum(k[0]==kind for k in b),'paired':n,'equal':sum(d['equal'] for d in ds),'exact_json':sum(d['same_json'] for d in ds),'evidence_equal':sum(d['evidence_equal'] for d in ds),'cache_or_same_run':sum(d['cache_replay'] or d['same_run_id'] for d in ds)}
        if n and kind=='absa':
            z['both_empty']=sum(d['both_empty'] for d in ds)
            for l in ('topic','subtopic','full'):
                z[l+'_exact']=sum(d[l+'_equal'] for d in ds);z[l+'_mean_jaccard']=sum(d[l+'_jaccard'] for d in ds)/n
                den=sum(d[l+'_union'] for d in ds);z[l+'_micro_jaccard']=sum(d[l+'_intersection'] for d in ds)/den if den else None
        elif n:
            l=[d['left'] for d in ds];r=[d['right'] for d in ds];z['transition']={f'{i} -> {j}':v for (i,j),v in Counter(zip(l,r)).items()};z['left_distribution']=dict(Counter(l));z['right_distribution']=dict(Counter(r));z['kappa']=float(cohen_kappa_score(l,r)) if len(set(l+r))>1 else None
        report[kind]=z
    return {'summary':report,'details':details,'missing_left':len(b.keys()-a.keys()),'missing_right':len(a.keys()-b.keys()),'limitations':'Agreement, not accuracy; independent provider runs must be verified from execution provenance.'}
