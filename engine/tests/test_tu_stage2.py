from pathlib import Path
import pytest
from jsonschema import ValidationError
from consumer_intelligence.core import Post,Dataset
from consumer_intelligence.tu import IssueEvidence
from consumer_intelligence.tu_stage2 import Taxonomy,merge_issues,issue_summary
from consumer_intelligence.prompt_registry import PromptSpec
ROOT=Path(__file__).resolve().parents[1]
def sample(i=1,text='示例手机续航很好，充电太慢'):
    return Post(i,'2024-01-01','synthetic','','',text,'',1)
def spec(k):return PromptSpec.load(ROOT/'config/prompts'/f'{k}.v1.json')
def test_prompt_schema_examples():
    for k in ['sentiment','relevance','absa','issue_evidence']:
        s=spec(k); example=s.document['example']; inp=example['input']; p=sample(text=inp['headline']);t=s.task(p,inp['target']); result=dict(post_id=p.id,fingerprint=p.fingerprint,**example['output_fields']);s.validate(t,result); e=s.envelope(t,result,model='synthetic-test',source='test');assert len(e['input_sha256'])==64 and e['prompt_sha256']==s.sha256
    s=spec('event_pair');e=s.document['example'];p=sample(1,e['input']['a']);q=sample(2,e['input']['b']);t=s.pair_task(p,q,'示例手机');s.validate(t,dict(pair_id=t['pair_id'],**e['output_fields']))
def test_prompt_invalid_spans_and_identity():
    p=sample();s=spec('sentiment');t=s.task(p,'示例手机');r=dict(post_id=p.id,fingerprint=p.fingerprint,label='Mixed',reason='test',evidence_span='编造')
    with pytest.raises(ValueError):s.validate(t,r)
    with pytest.raises(ValueError):s.validate(t,{**r,'fingerprint':'bad','evidence_span':'充电太慢'})
    with pytest.raises(ValueError):s.validate(t,{**r,'evidence_span':''})
    with pytest.raises(ValidationError):s.validate(t,{**r,'label':'bad'})
def test_canonical_issue_union_not_sentiment_filter():
    p=sample();d=Dataset((p,));tax=Taxonomy(ROOT/'config/taxonomy.v1.json');issues=[IssueEvidence(1,'影像与相机控制','相机键','报道','legacy'),IssueEvidence(1,'影像与相机','相机键','亲述','seed','充电太慢','体验异常')];merged=merge_issues(issues,tax);assert len(merged)==1 and len(merged[0]['sources'])==2;stats=issue_summary(d,merged);assert stats[0]['buzz']==1 and stats[0]['firsthand_experience']==1
    with pytest.raises(ValueError):tax.canonical('unknown')
def test_pair_evidence_both_sides():
    s=spec('event_pair');t=s.pair_task(sample(1),sample(2),'示例手机');r=dict(pair_id=t['pair_id'],relation='same_event',span_a='续航很好',span_b='',reason='test')
    with pytest.raises(ValueError):s.validate(t,r)
