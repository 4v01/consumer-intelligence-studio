from pathlib import Path
from dataclasses import replace
import pytest
from consumer_intelligence import Reader,Pipeline,MentionExtractor,AnnotationClassifier,Analytics
from consumer_intelligence.tu import *
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture(scope='module')
def case():
    if not (ROOT/"case/source/AC Quiz(1).xlsx").exists():pytest.skip("Private workbook not distributed")
    ti=Pipeline([MentionExtractor(),AnnotationClassifier(ROOT/'config/ti_annotations.json')]).run(Reader().read(ROOT/'case/source/AC Quiz(1).xlsx'))
    h=load_historical(ti,ROOT/'config/historical_tu.csv'); a=load_annotations(ti,h,ROOT/'config/stage1_labels.json'); obs=load_aspects(ti,ROOT/'config/aspect_seed.tsv');return ti,h,a,obs

def test_full_source_pairing_and_isolation(case):
    ti,h,a,obs=case;tu=apply_annotations(ti,a)
    assert len(a)==len(ti.posts)==1000
    assert sum(x.source=='stage1_dialogue_excerpt' for x in a.values())==488
    assert all(x.revised_sentiment is None for x in ti.posts)
    assert sum(x.original_sentiment==-1 for x in tu.posts)==540
    assert Analytics(ti).summary()['coded']==99
    assert len({p.fingerprint for p in tu.posts})==len({p.fingerprint for p in ti.posts})

def test_evidence_integrity_and_mixed(case):
    ti,h,a,obs=case;posts={p.id:p for p in ti.posts}
    for o in obs:o.validate(posts[o.post_id])
    assert {o.polarity for o in obs if o.post_id==543}=={'Negative','Positive'}
    with pytest.raises(ValueError):replace(obs[0],span='__not_original__').validate(posts[obs[0].post_id])
    with pytest.raises(ValueError):replace(a[543],fingerprint='wrong').validate(posts[543])

def test_issue_evidence_independent_from_sentiment(case):
    ti,h,a,obs=case;tu=apply_annotations(ti,a); issues=issue_evidence(ti,h,obs); s=semantic_summary(ti,tu,a,obs,issues)
    assert s['ti_issue_posts_retained']==99
    assert any(i.post_id==547 and i.status=='宣传变更报道' for i in issues)
    assert next(p for p in tu.posts if p.id==547).sentiment==0
    assert s['reviewed_unclear']+s['reviewed_determinate']==1000
    assert sum(s['source_counts'].values())==1000
