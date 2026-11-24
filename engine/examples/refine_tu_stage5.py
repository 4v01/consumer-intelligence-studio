"""Second exploratory iteration; pilot already inspected, not a new blind benchmark."""
from pathlib import Path
from collections import Counter
import json,numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import balanced_accuracy_score
from consumer_intelligence import Reader
from consumer_intelligence.dual_channel import *
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'outputs_tu5'
def main():
    posts=Reader().read(ROOT.parent/'AC Quiz(1).xlsx').posts;idx={p.id:i for i,p in enumerate(posts)};texts=[p.text for p in posts];manifest=json.loads((out/'split_manifest.json').read_text());train=[idx[i] for i in manifest['train_ids']];encoder=LocalEncoder().fit([texts[i] for i in train]);m=encoder.transform(texts)
    obs=json.loads((ROOT/'outputs_tu3/aspect_observations.json').read_text());local=span_aspect_candidates(encoder,posts,train,obs);review=json.loads((out/'review_queue.json').read_text());baseline=[r for r in review if r['task_id'].startswith('absa:')];new=[];scores={'baseline':Counter(),'segment':Counter()};routes=Counter()
    for r in baseline:
        pid=int(r['task_id'].split(':')[1]);g={(x['topic'],x['polarity']) for x in r['skill'] if x['product_target']=='target'}
        for name,rows in [('baseline',r['local']),('segment',local[pid])]:
            a={(x['topic'],x['polarity']) for x in rows};scores[name].update({'exact':int(a==g),'intersection':len(a&g),'predicted':len(a),'skill':len(g),'empty_predictions':int(not a)})
        status=compare_aspects(local[pid],r['skill']);routes[status]+=1;new.append({**r,'local':local[pid],'status':status,'baseline_local':r['local']})
    # event model: connected components of all training pair edges for grouped CV.
    erows=json.loads((out/'event_predictions.json').read_text());pilot=[r for r in erows if r['skill']];ends={int(v) for r in pilot for v in r['pair_id'].split(':')};history=json.loads((ROOT/'outputs_tu3/events.json').read_text())['envelopes'];pairs=[];parent={}
    def root(x):
        parent.setdefault(x,x)
        while parent[x]!=x:x=parent[x]
        return x
    for e in history:
        r=e['result'];i,j=map(int,r['pair_id'].split(':'))
        if i in ends or j in ends or r['relation']=='uncertain':continue
        pairs.append((i,j,int(r['relation']=='same_event')));parent[root(i)]=root(j)
    xx=np.array([event_detail_features(encoder,m,idx[i],idx[j],texts) for i,j,_ in pairs]);yy=np.array([z for _,_,z in pairs]);groups=np.array([root(i) for i,_,_ in pairs]);cv=[]
    for c in [.1,1,10,100]:
        py=[];gy=[]
        for a,b in LeaveOneGroupOut().split(xx,yy,groups):
            if len(set(yy[a]))<2:continue
            model=LogisticRegression(class_weight='balanced',C=c,random_state=42).fit(xx[a],yy[a]);py.extend(model.predict(xx[b]));gy.extend(yy[b])
        cv.append({'C':c,'group_cv_balanced_agreement':float(balanced_accuracy_score(gy,py)),'pairs':len(gy)})
    c=max(cv,key=lambda r:r['group_cv_balanced_agreement'])['C'];model=LogisticRegression(class_weight='balanced',C=c,random_state=42).fit(xx,yy);er=[];routes2=Counter();strict=Counter()
    for r in erows:
        i,j=map(int,r['pair_id'].split(':'));s=float(model.predict_proba([event_detail_features(encoder,m,idx[i],idx[j],texts)])[0,1]);label='same_event' if s>=.5 else 'not_same_event';status='missing_skill'
        if r['skill']:
            rel=r['skill']['relation'];gold=rel if rel in ('same_event','uncertain') else 'not_same_event';status=review_status(label,gold);routes2[status]+=1
            if .35<s<.65:strict['abstain']+=1
            elif gold=='uncertain':strict['uncertain_review']+=1
            else:strict['agreement' if label==gold else 'disagreement']+=1
        er.append({**r,'baseline_score':r['score'],'baseline_local':r['local'],'local':label,'score':s,'status':status,'operational_prediction':label if s<=.35 or s>=.65 else 'abstain'})
    result={'aspect':{'baseline':dict(scores['baseline']),'segment':dict(scores['segment']),'routes':dict(routes),'warning':'Reused pilot for exploratory comparison; incomplete skill aspect labels; no gold precision or recall.'},'event':{'training_groups':len(set(groups)),'training_pairs':len(pairs),'cv':cv,'selected_C':c,'pilot_routes':dict(routes2),'abstention_routes':dict(strict),'warning':'Training-only grouped CV on 39 weak pairs; same pilot reused after observation; not an independent final test. Thresholds heuristic, scores uncalibrated.'}}
    for fn,o in [('refinement.json',result),('aspect_segment_candidates.json',local),('aspect_review_refined.json',new),('event_predictions_refined.json',er)]: (out/fn).write_text(json.dumps(o,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
