from types import SimpleNamespace as NS
from pathlib import Path
import pytest
from consumer_intelligence.tu_stage3 import reviewed_events,aspect_metrics
from consumer_intelligence.prompt_registry import PromptSpec
ROOT=Path(__file__).resolve().parents[1]
def fixture():
    posts=[NS(id=i,fingerprint=str(i),headline='共同报道',content='同一测试团队',platform='p',date='d') for i in range(3)]
    spec=PromptSpec.load(ROOT/'config/prompts/event_pair.v1.json'); tasks=[spec.pair_task(posts[a],posts[b],'示例') for a,b in [(0,1),(1,2),(0,2)]]
    reviews=[dict(pair_id=t['pair_id'],relation='same_event',span_a='共同报道',span_b='共同报道',reason='共同报道',event_key='e') for t in tasks]
    return NS(posts=posts),spec,tasks,reviews

def test_complete_event():
    d,s,t,r=fixture(); out=reviewed_events(t,r,s,d); assert out['reviewed_event_posts']==3;assert len(out['events'])==1

def test_bridge_rejected():
    d,s,t,r=fixture();r[2].update(relation='different',event_key=None)
    with pytest.raises(ValueError,match='complete reviewed'):reviewed_events(t,r,s,d)

def test_stale_rejected():
    d,s,t,r=fixture();t[0]['a']['fingerprint']='bad'
    with pytest.raises(ValueError,match='stale'):reviewed_events(t,r,s,d)

def test_aspect_post_dedup():
    d,_,_,_=fixture(); a=NS(post_id=1,aspect='a',subaspect='b',polarity='Positive'); out=aspect_metrics([a,a],d); assert out['observations']==2 and out['topics']['a']['Positive']==1
