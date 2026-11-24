from pathlib import Path
import json,argparse
from collections import Counter
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot,analyze_request

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'examples/web'
OUT=ROOT/'outputs_tu10'

p=argparse.ArgumentParser()
p.add_argument('--request',type=Path)
p.add_argument('--response',type=Path)
a=p.parse_args()

data,_=load(ROOT)
client=client_snapshot(data)
OUT.mkdir(exist_ok=True)

if a.request:
    result=analyze_request(client,json.loads(a.request.read_text()))
    target=a.response or OUT/'analysis_response.json'
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('Python analyzed',result['summary'])
    raise SystemExit

css=':root{'+''.join(f'--{k}:{v}{"px" if k=="radius" else ""};' for k,v in json.loads((WEB/'tokens.json').read_text()).items())+'}'+(WEB/'theme.css').read_text()+(WEB/'stage10.css').read_text()

def payload(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('\u2028','\\u2028').replace('\u2029','\\u2029')

# Candidate scores are advisory metadata, outside the historical analytics snapshot.
candidates=json.loads((ROOT/'outputs_review_model/predictions.json').read_text(encoding='utf8'))
by_id={int(p['id']):p for p in client['posts']}
if len(candidates)!=len(by_id) or {r['post_id'] for r in candidates}!=set(by_id) or any(r['fingerprint']!=by_id[r['post_id']]['fingerprint'] for r in candidates):
    raise ValueError('Review model predictions do not match the source snapshot')
queue={r['task']['post_id']:r for r in data['queue'] if r['task_id'].startswith('sentiment:')}
client['review_hints']={r['post_id']:{**queue[r['post_id']]['local'], 'challenger':r['label'],'challenger_score':r['score'],'partition':r['partition'],
    'skill':queue[r['post_id']]['skill'], 'unstable':queue[r['post_id']]['route']=='skill_unstable'} for r in candidates}
html=(WEB/'stage10.html').read_text().replace('__THEME__',css).replace('__JS__',(WEB/'review.js').read_text()+'\n'+(WEB/'stage10.js').read_text()).replace('__DATA__',payload(client))
(OUT/'TU_Dashboard.html').write_text(html)

posts={int(x['id']):x for x in data['posts']}
issues=data['issues'];aspects=data['aspects']
topics=Counter(x['topic'] for x in issues)
days=sorted({p['date'] for p in posts.values()})
top=[t for t,_ in topics.most_common(6)]
summary=json.loads((ROOT/'outputs_tu8/deck_data.json').read_text())
summary['dates']=days
summary['daily']=[sum(p['date']==day for p in posts.values()) for day in days]
summary['heatmap']={t:[sum(x['topic']==t and posts[int(x['post_id'])]['date']==day for x in issues) for day in days] for t in top}
summary['heatmap_topics']=top
summary['evidence_scatter']=[{'topic':t,'buzz':n,'direct':sum(x['topic']==t and '亲述' in x['direct_evidence_types'] for x in issues),'span':sum(x['topic']==t and x['has_span'] for x in issues)} for t,n in topics.most_common(8)]
summary['aspect_polarity']=dict(Counter(x['polarity'] for x in aspects))
summary['topic_span_ratio']={t:sum(x['topic']==t and x['has_span'] for x in issues)/n for t,n in topics.items()}
(OUT/'deck_data.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print('Built stage10',client['snapshot_sha256'])
