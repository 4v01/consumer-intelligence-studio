from pathlib import Path
import json,sys,random,argparse
from collections import Counter
import numpy as np,pandas as pd
from sklearn.model_selection import GroupShuffleSplit,LeaveOneGroupOut
from sklearn.metrics import accuracy_score,f1_score,confusion_matrix,classification_report
from sklearn.linear_model import LogisticRegression
from consumer_intelligence import Reader
from consumer_intelligence.dual_channel import *
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.model_runner import digest
ROOT=Path(__file__).resolve().parents[1]

def main():
    a=argparse.ArgumentParser();a.add_argument('--source',type=Path,default=ROOT.parent/'AC Quiz(1).xlsx');a.add_argument('--out',type=Path,default=ROOT/'outputs_tu5');args=a.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    sys.path.insert(0,str(ROOT/'config/local'));from dual_pilot import SENTIMENT,ASPECT,EVENT
    posts=Reader().read(args.source).posts;ids=np.array([p.id for p in posts]);lookup={p.id:p for p in posts};idx={p.id:i for i,p in enumerate(posts)};texts=[p.text for p in posts]
    old=pd.read_csv(ROOT/'outputs_tu/TU.csv',keep_default_na=False).set_index('id').loc[ids];assert all(old.loc[p.id,'fingerprint']==p.fingerprint for p in posts)
    groups=groups_for(posts,old.cluster.to_dict());pilot=np.array([idx[p] for p in SENTIMENT]);excluded=set(groups[pilot]);eligible=np.array([i for i,p in enumerate(posts) if groups[i] not in excluded and '规则复验' not in old.iloc[i].sentiment_source]);tr,te=next(GroupShuffleSplit(n_splits=1,test_size=.20,random_state=105).split(eligible,groups=groups[eligible]));train=eligible[tr];test=eligible[te];assert not(set(groups[train])&set(groups[test]));assert not(set(groups[train])&excluded)
    y=np.array([LABELS[v] for v in old.revised_sentiment]);enc=LocalEncoder().fit([texts[i] for i in train]);m=enc.transform(texts)
    taxonomy=json.loads((ROOT/'config/taxonomy.v1.json').read_text())['topics'];specs={k:PromptSpec.load(ROOT/f'config/prompts/{k}.v1.json') for k in ('sentiment','absa','event_pair')};target='iPhone 16 系列';skill={};envelopes=[]
    for pid,(label,span,reason) in SENTIMENT.items():
        p=lookup[pid];task=specs['sentiment'].task(p,target,taxonomy);result={'post_id':pid,'fingerprint':p.fingerprint,'label':label,'evidence_span':span,'reason':reason};env=specs['sentiment'].envelope(task,result,model='GPT-6.2 dialogue',source='blinded_dialogue_skill_pilot',model_revision=None);env['execution']='dialogue following JSON rubric; not API';envelopes.append(env)
        skill[pid]={'sentiment':result}
        task=specs['absa'].task(p,target,taxonomy);observations=[dict(zip(('topic','subtopic','polarity','product_target','evidence_type','issue_status','span'),x)) for x in ASPECT.get(pid,[])];result={'post_id':pid,'fingerprint':p.fingerprint,'observations':observations};env=specs['absa'].envelope(task,result,model='GPT-6.2 dialogue',source='blinded_dialogue_skill_pilot',model_revision=None);env['execution']='dialogue following JSON rubric; not API';envelopes.append(env);skill[pid]['absa']=result
    report={'train':len(train),'weak_test':len(test),'skill_pilot':len(pilot),'excluded_pilot_group_posts':int(sum(g in excluded for g in groups)),'weak_label_warning':'Historical dialogue labels are not gold; group split by known near-duplicate clusters and exact normalized text. Other semantic duplicates may remain.','models':{}}
    preds={}
    for k,x in m.items():
        clf=sentiment_classifier(x[train],y[train]);pred=clf.predict(x);prob=clf.predict_proba(x).max(axis=1);preds[k]=(pred,prob);report['models'][k]={'weak_test_accuracy':accuracy_score(y[test],pred[test]),'weak_test_macro_f1':f1_score(y[test],pred[test],average='macro',zero_division=0),'skill_agreement':accuracy_score([SENTIMENT[int(ids[i])][0] for i in pilot],pred[pilot]),'weak_test_confusion':confusion_matrix(y[test],pred[test],labels=list(LABELS.values())).tolist()}
    # Preselected hybrid channel; no tuning on pilot or held-out weak labels.
    pred,prob=preds['hybrid'];obs=json.loads((ROOT/'outputs_tu3/aspect_observations.json').read_text());aspect=aspect_candidates(m['hybrid'],train,obs,ids,range(len(posts)))
    reviews=[];rows=[]
    for i,p in enumerate(posts):
        l={'label':str(pred[i]),'score':float(prob[i])};s=skill.get(p.id);status=compare_sentiment(l,s['sentiment'] if s else None);task=specs['sentiment'].task(p,target,taxonomy)
        rows.append({'post_id':p.id,'fingerprint':p.fingerprint,'local':l,'skill':s,'aspect_candidates':aspect[p.id],'partition':'train' if i in set(train) else 'weak_test' if i in set(test) else 'skill_pilot' if i in set(pilot) else 'excluded','status':status})
        if s:
            reviews.append({'task_id':f'sentiment:{p.id}','input_sha256':digest(task),'local':l,'skill':s['sentiment'],'status':status})
            task=specs['absa'].task(p,target,taxonomy);reviews.append({'task_id':f'absa:{p.id}','input_sha256':digest(task),'local':aspect[p.id],'skill':s['absa']['observations'],'status':compare_aspects(aspect[p.id],s['absa']['observations'])})
    report['sentiment_pilot_routes']=dict(Counter(r['status'] for r in reviews if r['task_id'].startswith('sentiment:')));report['absa_pilot_routes']=dict(Counter(r['status'] for r in reviews if r['task_id'].startswith('absa:')))
    # Event binary scorer; remove all historical pairs touching pilot endpoints.
    historical=json.loads((ROOT/'outputs_tu3/events.json').read_text())['envelopes'];tasks={r['task']['pair_id']:r['task'] for r in map(json.loads,(ROOT/'outputs_tu4/event_candidates.jsonl').read_text().splitlines())};ends={int(v) for k in EVENT for v in k.split(':')};event_train=[]
    for env in historical:
        r=env['result'];i,j=map(int,r['pair_id'].split(':'))
        if i in ends or j in ends or r['relation']=='uncertain':continue
        event_train.append((i,j,int(r['relation']=='same_event')))
    xx=np.array([event_features(m,idx[i],idx[j],texts) for i,j,_ in event_train]);yy=np.array([z for _,_,z in event_train]);assert len(set(yy))==2;clf=LogisticRegression(class_weight='balanced',random_state=42).fit(xx,yy)
    # All 200 candidates scored, only 12 have GPT comparison.
    erows=[]
    for key,task in tasks.items():
        i,j=map(int,key.split(':'));score=float(clf.predict_proba([event_features(m,idx[i],idx[j],texts)])[0,1]);local='same_event' if score>=.5 else 'not_same_event';s=None;status='missing_skill'
        if key in EVENT:
            rel,sa,sb,reason=EVENT[key];r={'pair_id':key,'relation':rel,'span_a':sa,'span_b':sb,'reason':reason};env=specs['event_pair'].envelope(task,r,model='GPT-6.2 dialogue',source='blinded_dialogue_skill_pilot',model_revision=None);env['execution']='dialogue following JSON rubric; not API';envelopes.append(env);s=r;status=review_status(local,rel if rel in ('same_event','uncertain') else 'not_same_event');reviews.append({'task_id':f'event:{key}','input_sha256':digest(task),'local':{'relation':local,'score':score},'skill':r,'status':status})
        erows.append({'pair_id':key,'local':local,'score':score,'skill':s,'status':status})
    report['event']={'train_pairs':len(event_train),'train_positive':int(sum(yy)),'pilot':len(EVENT),'routes':dict(Counter(r['status'] for r in erows if r['skill'])),'warning':'Binary scorer trained on prior weak reviews; excludes pilot endpoints; pilot contains previously known event families via other posts, no independent event-family evaluation. Scores are not calibrated.'}
    report['skill_validated_envelopes']=len(envelopes);report['review_queue']=len(reviews);report['prediction_rows']=len(rows);report['event_candidates']=len(erows);report['in_sample_warning']='Rows in train partition are fitted predictions, never independent evaluation; no automatic production label replacement.'
    for name,obj in [('summary.json',report),('post_predictions.json',rows),('event_predictions.json',erows),('skill_pilot.json',envelopes),('review_queue.json',reviews),('split_manifest.json',{'train_ids':ids[train].tolist(),'weak_test_ids':ids[test].tolist(),'pilot_ids':ids[pilot].tolist(),'prompt_hashes':{k:s.sha256 for k,s in specs.items()}})]: (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
