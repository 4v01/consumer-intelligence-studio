from pathlib import Path
from types import SimpleNamespace as NS
import pytest,numpy as np
from consumer_intelligence.dual_channel import *
from consumer_intelligence.review_workflow import *
from consumer_intelligence.prompt_registry import PromptSpec
ROOT=Path(__file__).resolve().parents[1]
def spec_task(kind='sentiment'):
    s=PromptSpec.load(ROOT/f'config/prompts/{kind}.v1.json');p=NS(id=1,fingerprint='fp',headline='新机续航不错',content='但充电太慢');return s,s.task(p,'示例手机',['发热与电池'])
def test_group_isolation():
    p=[NS(id=i,text=t) for i,t in [(1,'同一 内容'),(2,'同一内容'),(3,'不同'),(4,'其他')]];g=groups_for(p,{1:-1,2:7,3:7,4:-1});assert g[0]==g[1]==g[2] and g[3]!=g[0]
def test_route_disagreement_and_unclear():
    assert compare_sentiment({'label':'Positive','score':.9},{'label':'Negative'})=='disagreement'
    assert compare_sentiment({'label':'Unclear','score':.9},{'label':'Unclear'})=='agreement_review'
    assert compare_sentiment({'label':'Positive','score':.9},None)=='missing_skill'
    assert compare_aspects([],[])=='both_empty_review'
def test_blind_export_and_import():
    s,t=spec_task();b=blind_task(s,{**t,'local_prediction':'Negative','original_sentiment':-1});assert b['task']==t
    r=dict(post_id=1,fingerprint='fp',label='Mixed',evidence_span='充电太慢',reason='同帖褒贬')
    env=s.envelope(t,r,model='synthetic_fixture',source='test');assert ingest_skill(s,t,env)==r
    with pytest.raises(ValueError):ingest_skill(s,t,{**env,'input_sha256':'old'})
    with pytest.raises(ValueError):ingest_skill(s,t,{**env,'result':{**r,'evidence_span':'虚构'}})
def test_human_review_requires_complete_result():
    s,t=spec_task();item={'task_id':'sentiment:1','input_sha256':digest(t),'local':{'label':'Mixed'},'skill':None};d={'task_id':'sentiment:1','input_sha256':digest(t),'reviewer':'fixture','reason':'人工阅读','decision':'accept_local'}
    with pytest.raises(ValueError):adjudicate(s,t,item,d)
    r=dict(post_id=1,fingerprint='fp',label='Mixed',evidence_span='充电太慢',reason='同帖褒贬')
    assert adjudicate(s,t,item,{**d,'correction':r})['status']=='human_verified'
    with pytest.raises(ValueError):adjudicate(s,t,item,{**d,'correction':{**r,'label':'Negative'}})
    assert adjudicate(s,t,item,{**d,'decision':'abstain'})['status']=='unresolved'
    with pytest.raises(ValueError):adjudicate(s,t,item,{**d,'input_sha256':'stale','correction':r})
def test_candidate_span_filter():
    assert '具体卡顿' in content_segments('具体卡顿！具体卡顿！#广告标签') or content_segments('新机具体卡顿！新机具体卡顿！#广告标签')==['新机具体卡顿']
