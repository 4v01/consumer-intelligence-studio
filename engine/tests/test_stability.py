from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from consumer_intelligence.prompt_registry import PromptSpec
from consumer_intelligence.model_runner import Provider,Runner,digest
from consumer_intelligence.stability import compare_runs
ROOT=Path(__file__).resolve().parents[1]
def task(kind='sentiment',version='v1'):
    s=PromptSpec.load(ROOT/f'config/prompts/{kind}.{version}.json');p=NS(id=1,fingerprint='fp',headline='示例手机续航不错',content='但充电太慢');return s,s.task(p,'示例手机',['发热与电池'])
def env(s,t,label):
    return s.envelope(t,dict(post_id=1,fingerprint='fp',label=label,evidence_span='充电太慢',reason='示例'),model='fixture',source='synthetic')
def test_fresh_does_not_reuse_or_overwrite_cache(tmp_path):
    s,t=task();calls=[]
    def generate(spec,task):
        calls.append(1);return env(s,t,'Negative' if len(calls)==1 else 'Mixed')['result']
    r=Runner(tmp_path/'cache.db',Provider('synthetic','fixture','1',generate,{}))
    first=r.run(s,t);replay=r.run(s,t);fresh=r.run(s,t,fresh=True);again=r.run(s,t)
    assert len(calls)==2 and replay['cache_hit'] and again['result']==first['result']
    assert not fresh['cache_hit'] and fresh['run_id']!=first['run_id'] and fresh['result']!=first['result'];r.close()
def test_duplicate_and_prompt_change():
    s,t=task();q,_=task(version='v1.1');a=env(s,t,'Negative');b=env(q,t,'Mixed');sp={s.sha256:s,q.sha256:q};ts={('sentiment',digest(t)):t}
    with pytest.raises(ValueError):compare_runs(sp,ts,[a,a],[b])
    with pytest.raises(ValueError):compare_runs(sp,ts,[a],[b])
    assert compare_runs(sp,ts,[a],[b],allow_prompt_change=True)['summary']['sentiment']['equal']==0
    assert compare_runs(sp,ts,[a],[])['missing_right']==1
    assert compare_runs(sp,ts,[a],[{**a,'cache_hit':True}])['summary']['sentiment']['cache_or_same_run']==1
def test_closed_taxonomy():
    s,t=task('absa','v1.1');o=dict(topic='发热与电池',subtopic='续航',polarity='Positive',product_target='target',evidence_type='opinion',issue_status='none',span='续航不错');r=dict(post_id=1,fingerprint='fp',observations=[o]);s.validate(t,r)
    with pytest.raises(Exception):s.validate(t,{**r,'observations':[{**o,'subtopic':'卡顿'}]})
def test_absa_both_empty_not_micro_evidence():
    s,t=task('absa');r=dict(post_id=1,fingerprint='fp',observations=[]);e=s.envelope(t,r,model='fixture',source='synthetic');d=compare_runs({s.sha256:s},{('absa',digest(t)):t},[e],[e])['summary']['absa'];assert d['both_empty']==1 and d['subtopic_micro_jaccard'] is None
