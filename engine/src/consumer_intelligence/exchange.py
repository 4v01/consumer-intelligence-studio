"""Versioned offline browser ↔ Python analysis request/response contract."""
from collections import Counter
from .model_runner import digest
from .sentiment_review import apply_reviews
from .channel_profile import channel_profile
from .diagnostics import diagnostics

SCHEMA='ci.analysis.v1'
FILTERS=('date','platform','sentiment','topic','subtopic','evidence','q','sentiment_basis','other_sentiment')
DIMS=('date','platform','sentiment','topic','sentiment_c','revised_sentiment')
METRICS=('count','neg','rate')

def client_snapshot(data):
    result={k:data[k] for k in ('posts','issues','aspects','events')}
    # sentiment_c is a deterministic numeric alias of immutable original_sentiment.
    canonical={**result,'posts':[{k:v for k,v in p.items() if k!='sentiment_c'} for p in result['posts']]}
    for p in result['posts']:
        if 'original_sentiment' in p:
            if str(p['original_sentiment']) not in ('-1','0','1'): raise ValueError('Invalid original sentiment')
            if 'sentiment_c' in p and str(p['sentiment_c'])!=str(p['original_sentiment']): raise ValueError('Original sentiment alias mismatch')
    result['posts']=[{**p,**({'sentiment_c':int(p['original_sentiment'])} if 'original_sentiment' in p else {})} for p in canonical['posts']]
    return {**result,'snapshot_sha256':digest(canonical),'exchange_schema':SCHEMA}

def analyze_request(data,request):
    if not isinstance(request,dict):raise ValueError('Invalid request')
    if request.get('schema')!=SCHEMA or request.get('kind')!='analysis_request' or request.get('snapshot_sha256')!=data['snapshot_sha256']:
        raise ValueError('Unsupported schema or stale snapshot')
    if not isinstance(request.get('request_id'),str) or not request['request_id']:raise ValueError('Missing request ID')
    data=apply_reviews(data, request.get('reviews', []))
    f=request.get('filters',{}); pivot=request.get('pivot',{})
    if not isinstance(f,dict) or set(f)-set(FILTERS) or any(not isinstance(v,str) for v in f.values()):raise ValueError('Invalid filters')
    if not isinstance(pivot,dict):raise ValueError('Invalid pivot')
    row,col,metric=(pivot.get('row','platform'),pivot.get('col','sentiment'),pivot.get('metric','count'))
    if row not in DIMS or col not in DIMS or metric not in METRICS:raise ValueError('Invalid pivot')
    basis=f.get('sentiment_basis','') or ('sentiment_c' if data.get('raw_only') else 'revised_sentiment')
    if data.get('raw_only') and (basis!='sentiment_c' or any(k in ('topic','revised_sentiment') for k in (row,col)) or any(f.get(k) for k in ('other_sentiment','topic','subtopic','evidence'))):raise ValueError('TU not run')
    if basis not in ('sentiment_c','revised_sentiment'):raise ValueError('Invalid sentiment basis')
    if f.get('sentiment') and f['sentiment'] not in (('-1','0','1') if basis=='sentiment_c' else ('-1','0','1','2','9')):raise ValueError('Invalid sentiment value')
    other_basis='revised_sentiment' if basis=='sentiment_c' else 'sentiment_c'
    if f.get('other_sentiment') and f['other_sentiment'] not in (('-1','0','1') if other_basis=='sentiment_c' else ('-1','0','1','2','9')):raise ValueError('Invalid comparison label')
    def other_label(p): return str(p['revised_sentiment']) if other_basis=='revised_sentiment' else str(p['sentiment_c'])
    def label(p): return str(p.get('sentiment_c',p.get('original_sentiment'))) if basis=='sentiment_c' else str(p['revised_sentiment'])
    def issue_match(i):
        return (not f.get('topic') or i['topic']==f['topic']) and (not f.get('subtopic') or f['subtopic'] in (i['subtopics'] or ['未细分'])) and (not f.get('evidence') or ('span' if i['has_span'] else 'historical')==f['evidence'])
    eligible={int(i['post_id']) for i in data['issues'] if issue_match(i)}
    posts=[p for p in data['posts'] if all(not f.get(k) or p[field]==f[k] for k,field in [('date','date'),('platform','platform')]) and (not f.get('sentiment') or label(p)==f['sentiment']) and (not f.get('other_sentiment') or other_label(p)==f['other_sentiment']) and (not any(f.get(k) for k in ('topic','subtopic','evidence')) or int(p['id']) in eligible) and (not f.get('q') or f['q'].lower() in (p['headline']+' '+p['content']).lower())]
    ids={int(p['id']) for p in posts}; issues=[i for i in data['issues'] if int(i['post_id']) in ids and issue_match(i)]; aspects=[a for a in data['aspects'] if int(a['post_id']) in ids]
    topics={k:set() for k in ids}
    for i in data['issues']:
        if int(i['post_id']) in ids:topics[int(i['post_id'])].add(i['topic'])
    def values(p,k):
        if k=='topic':return sorted(topics[int(p['id'])]) or ['未编码']
        return [label(p) if k=='sentiment' else str(p.get('sentiment_c',p.get('original_sentiment'))) if k=='sentiment_c' else p[k]]
    counts=Counter();negative=Counter()
    for p in posts:
        for r in values(p,row):
            for c in values(p,col):
                counts[r,c]+=1;negative[r,c]+=label(p)=='-1'
    rs=sorted({r for r,c in counts});cs=sorted({c for r,c in counts})
    matrix=[[counts[r,c] if metric=='count' else negative[r,c] if metric=='neg' else (negative[r,c]/counts[r,c] if counts[r,c] else None) for c in cs] for r in rs]
    return {**({'reviews':request['reviews']} if request.get('reviews') else {}),'schema':SCHEMA,'kind':'analysis_response','snapshot_sha256':data['snapshot_sha256'],'request_id':request['request_id'],'filters':f,'pivot':{'row':row,'col':col,'metric':metric},'post_ids':sorted(ids),'summary':{'buzz':len(posts),'negative':sum(label(p)=='-1' for p in posts),'issue_posts':len({i['post_id'] for i in issues}),'issue_units':len(issues),'aspect_observations':len(aspects),'topic_counts':dict(Counter(i['topic'] for i in issues))},'matrix':{'rows':rs,'columns':cs,'values':matrix},'diagnostics':diagnostics(posts,basis),'channel_profile':channel_profile(posts,label),'provenance':'Python snapshot; sentiment basis='+basis+'; issue evidence independent of sentiment'}
