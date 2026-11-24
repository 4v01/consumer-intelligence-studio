"""Smoke test the handoff workflow using a synthetic fixture, not production labels."""
import importlib.util,json
from pathlib import Path
import pytest
from consumer_intelligence import Dataset, Post

spec=importlib.util.spec_from_file_location('tu_workflow',Path(__file__).parents[1]/'examples/tu_workflow.py')
workflow=importlib.util.module_from_spec(spec);spec.loader.exec_module(workflow)

def test_prepare_and_import(tmp_path):
    p=Post(2,'2024-09-23','test','test','','title','content',-1)
    q=Post(3,'2024-09-23','test','test','','second','text',1)
    ti=Dataset((p,q)); work=tmp_path/'work'; out=tmp_path/'out'
    workflow.prepare(ti,work)
    tasks=[json.loads(x) for x in (work/'tasks.jsonl').read_text().splitlines()]
    assert len(tasks)==2 and 'original_sentiment' not in tasks[0] and 'sentiment' not in tasks[0]
    labels=work/'labels.json'
    with pytest.raises(ValueError):workflow.import_labels(ti,labels,out)
    labels.write_text(json.dumps({'2':{'fingerprint':'incorrect','label':1,'source':'test_fixture'}}))
    with pytest.raises(ValueError):workflow.import_labels(ti,labels,out)
    labels.write_text(json.dumps({'2':{'fingerprint':p.fingerprint,'label':1,'source':'test_fixture'}}))
    workflow.import_labels(ti,labels,out)
    comparison=json.loads((out/'comparison.json').read_text())
    assert comparison['changed']==comparison['revised']==1 and comparison['total']==2
    records=json.loads((out/'data.json').read_text())
    assert records[0]['original_sentiment']==-1 and records[0]['sentiment']==1
    assert records[1]['sentiment_source']=='TI_inherited'
    assert not (out/'index.html').exists()
    assert ti.posts[0].sentiment==-1
