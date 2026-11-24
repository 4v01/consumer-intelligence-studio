"""Grouped training-only model selection; exploratory reuse of previous held-out data."""
from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.sparse import hstack,csr_matrix
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score,f1_score
from consumer_intelligence import Reader
from consumer_intelligence.dual_channel import LocalEncoder,groups_for,LABELS
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'outputs_tu5'

def features(m,weight):return hstack([m['tfidf']*weight,csr_matrix(m['hybrid'])],format='csr')
def main():
    posts=Reader().read(ROOT.parent/'AC Quiz(1).xlsx').posts;ids=[p.id for p in posts];idx={p.id:i for i,p in enumerate(posts)};text=[p.text for p in posts];old=pd.read_csv(ROOT/'outputs_tu/TU.csv',keep_default_na=False).set_index('id').loc[ids];y=np.array([LABELS[v] for v in old.revised_sentiment]);groups=groups_for(posts,old.cluster.to_dict());s=json.loads((out/'split_manifest.json').read_text());train=np.array([idx[i] for i in s['train_ids']]);test=np.array([idx[i] for i in s['weak_test_ids']]);pilot=np.array([idx[i] for i in s['pilot_ids']]);settings=[(w,c) for w in [.5,1,2] for c in [1,3,10]];scores={k:[] for k in settings}
    for a,b in StratifiedGroupKFold(n_splits=3,shuffle=True,random_state=34).split(train,y[train],groups[train]):
        ti,vi=train[a],train[b];encoder=LocalEncoder().fit([text[i] for i in ti]);mt=encoder.transform([text[i] for i in ti]);mv=encoder.transform([text[i] for i in vi]);
        for w,c in settings:
            clf=LogisticRegression(C=c,class_weight='balanced',max_iter=1000,random_state=42).fit(features(mt,w),y[ti]);pred=clf.predict(features(mv,w));scores[w,c].append(float(f1_score(y[vi],pred,labels=list(LABELS.values()),average='macro',zero_division=0)))
    w,c=max(settings,key=lambda k:np.mean(scores[k]));encoder=LocalEncoder().fit([text[i] for i in train]);m=encoder.transform(text);x=features(m,w);clf=LogisticRegression(C=c,class_weight='balanced',max_iter=1000,random_state=42).fit(x[train],y[train]);pred=clf.predict(x);score=clf.predict_proba(x).max(axis=1)
    oldrows=json.loads((out/'post_predictions.json').read_text());skill={r['post_id']:r['skill']['sentiment']['label'] for r in oldrows if r['skill']};report={'cv_folds':3,'fold_encoder_refit':True,'cv':[{ 'lexical_weight':k[0],'C':k[1],'mean_macro_f1':float(np.mean(v)),'fold_scores':v} for k,v in scores.items()],'selected':{'lexical_weight':w,'C':c},'weak_test_agreement':float(accuracy_score(y[test],pred[test])),'weak_test_macro_f1':float(f1_score(y[test],pred[test],average='macro',zero_division=0)),'skill_pilot_agreement':float(accuracy_score([skill[ids[i]] for i in pilot],pred[pilot])),'warning':'Previous weak test and pilot reused, exploratory. Selection used only grouped training folds; no gold ground truth, no calibration.'}
    predictions=[{'post_id':pid,'fingerprint':posts[i].fingerprint,'label':str(pred[i]),'score':float(score[i])} for i,pid in enumerate(ids)];(out/'sentiment_refinement.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(out/'sentiment_predictions_refined.json').write_text(json.dumps(predictions,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
