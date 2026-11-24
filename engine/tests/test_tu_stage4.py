from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np
from consumer_intelligence.retrieval import neighbors,pair_set,reciprocal_rank_fusion,lexical,latent
from consumer_intelligence.model_runner import Runner,Provider
from consumer_intelligence.prompt_registry import PromptSpec
ROOT=Path(__file__).resolve().parents[1]
def test_neighbors():
    n=neighbors(np.array([[1,0],[.9,.1],[0,1]]),[10,20,30],1)
    assert n[10][0][0]==20 and (10,20) in pair_set(n)
    assert reciprocal_rank_fusion([n,n])[0][0] == (10,20)
def test_latent():
    x=lexical(['手机屏幕异常','手机屏幕正常','手机电池异常']);assert latent(x).shape[0]==3
def test_cache(tmp_path):
    spec=PromptSpec.load(ROOT/'config/prompts/event_pair.v1.json');a=NS(id=1,fingerprint='a',headline='测试',content='测试');b=NS(id=2,fingerprint='b',headline='测试',content='测试');task=spec.pair_task(a,b,'示例');calls=[]
    def fn(s,t):
        calls.append(t);return dict(pair_id=t['pair_id'],relation='same_theme',span_a='测试',span_b='测试',reason='共同主题')
    r=Runner(tmp_path/'cache.db',Provider('synthetic_test','fixture','1',fn,{}));first=r.run(spec,task);second=r.run(spec,task);assert first['result']==second['result'] and not first['cache_hit'] and second['cache_hit'];r.close();assert len(calls)==1
    r=Runner(tmp_path/'cache.db',Provider('synthetic_test','fixture','2',fn,{}));r.run(spec,task);r.close();assert len(calls)==2
def test_invalid_not_cached(tmp_path):
    spec=PromptSpec.load(ROOT/'config/prompts/event_pair.v1.json');r=Runner(tmp_path/'cache.db',Provider('synthetic_test','fixture','1',lambda s,t:{},{}));out=list(r.batch(spec,[{}]));assert out[0]['status']=='error';assert r.db.execute('select count(*) from cache').fetchone()[0]==0;r.close()
