from dataclasses import replace
from pathlib import Path
import json
import pytest
from consumer_intelligence import *
from consumer_intelligence.export import ReportExporter

def post(i,s=-1,tags=(),text='测试文字'):
    return Post(i,'2024-09-23','平台','作者','','',text,s,tags=tags)

def test_ti_immutable_and_tu():
    d=Dataset((post(2),post(3,1)))
    class Stub(SentimentProvider):
        def predict(self,p): return (1,'test') if p.id==2 else (None,'test')
    t=Stub().apply(d)
    assert d.posts[0].sentiment==-1 and t.posts[0].sentiment==1
    assert t.posts[0].original_sentiment==-1 and t.mode=='TU'
    assert t.posts[1].sentiment_source=='TI_inherited'
    with pytest.raises(ValueError): Dataset(t.posts,mode='TI')

def test_multilabel_and_denominator():
    d=Dataset((post(2,tags=(('A','a'),('A','b'),('B','x'))),post(3,0)))
    a=Analytics(d);s=a.summary();assert s['coded']==1 and s['groups']=={'A':1,'B':1}
    p=a.pivot('topic','sentiment');assert next(r for r in p['rows'] if r['key']=='A')['total']==1
    assert a.deep_dive('A')['buzz']==1
    assert Analytics(Dataset(())).summary()['negative_rate'] is None
    assert len(d.filter(topic='B').posts)==1

def test_candidates_do_not_replace_labels():
    d=Dataset((post(2,tags=(('existing','x'),)),post(3),post(4,1)))
    t=RegexClassifier({'new':{'new':'测试'}}).apply(d)
    assert t.posts[0].tags==d.posts[0].tags and t.posts[1].classification_source=='regex_candidate' and not t.posts[2].tags

def test_annotation_guard(tmp_path):
    d=Dataset((post(2),));p=tmp_path/'a.json';p.write_text(json.dumps({'2':{'fingerprint':'wrong','tags':[['A','a']],'evidence':'other'}}))
    with pytest.raises(ValueError): AnnotationClassifier(p).apply(d)

def test_clustering():
    d=Dataset((post(2,text='这是用于测试相似度的长文本内容，描述同一个手机故障及其表现。'),post(3,text='这是用于测试相似度的长文本内容，描述同一个手机故障及其表现。'),post(4,text='短文')))
    t=NearDuplicateClusterer(min_chars=15).apply(d); assert t.posts[0].cluster==t.posts[1].cluster>=0 and t.posts[2].cluster==-1
    assert Analytics(t).clusters()[0]['buzz']==2

def test_export_and_tu_guard(tmp_path):
    d=Dataset((post(2,text='</script>'),)); p=tmp_path/'template';p.write_text('<script>const D=__DATA__;</script>');ReportExporter().export(d,tmp_path/'out',p)
    assert '\\u003c/script>' in (tmp_path/'out/index.html').read_text()
    assert json.loads((tmp_path/'out/summary.json').read_text())['total']==1
    with pytest.raises(ValueError): ReportExporter().export(replace(d,mode='TU'),tmp_path/'tu',p)

def test_ti_regression():
    p=Path(__file__).parents[1]; source=p/'case/source/AC Quiz(1).xlsx'
    if not source.exists(): pytest.skip('Original source workbook not distributed')
    d=Pipeline([MentionExtractor(),AnnotationClassifier(p/'config/ti_annotations.json')]).run(Reader().read(source));s=Analytics(d).summary()
    assert (s['total'],s['sentiment'],s['coded'],s['safety'],s['overlap'])==(1000,{-1:540,0:215,1:245},99,92,5)

def test_compare_and_supervised():
    d=Dataset((post(2,text='触控屏幕失灵无法操作'),post(3,text='购买价格过高')))
    class Stub(SentimentProvider):
        def predict(self,p): return 1,'test'
    assert compare(d,Stub().apply(d))['changed']==2
    model=SupervisedTopicClassifier(threshold=0).fit([('触控屏幕失灵',('A','a')),('购买价格过高',('B','b'))])
    assert all(p.classification_source=='supervised_candidate' for p in model.apply(d).posts)

def test_chart_config():
    d=Dataset((post(2,tags=(('A','a'),('B','b'))),post(3,0)))
    spec=ChartSpec('x','test','bar','subtopic',filters={'topic':'A','sentiment':-1})
    result=spec.evaluate(d)
    assert result['base']==1 and [r['key'] for r in result['rows']]==['a']
    assert result['rows'][0]['total']==1
    with pytest.raises(ValueError): evaluate_specs(d,{'charts':[dict(id='x',title='x',chart_type='bar',dimension='topic')]*2})
