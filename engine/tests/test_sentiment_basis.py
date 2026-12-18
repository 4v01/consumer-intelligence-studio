import csv,json
from pathlib import Path
from dataclasses import replace
import pytest
from consumer_intelligence import Post,Dataset,Analytics,ChartSpec
from consumer_intelligence.exchange import client_snapshot,analyze_request,SCHEMA
from consumer_intelligence.quick_delivery import raw_snapshot
ROOT=Path(__file__).resolve().parents[1]
def request(d,**f):return dict(schema=SCHEMA,kind='analysis_request',snapshot_sha256=d['snapshot_sha256'],request_id='qa-basis',filters=f,pivot=dict(row='platform',col='sentiment',metric='count'))

def test_immutable_field_and_chart_basis():
    p=Post(2,'2024-01-01','A','','','','x',-1,revised_sentiment=0);q=replace(p,id=3,original_sentiment=1,revised_sentiment=-1);d=Dataset((p,q),mode='TU')
    assert p.sentiment_c==-1 and d.frame().sentiment_c.tolist()==[-1,1]
    assert Analytics(d,'sentiment_c').summary()['sentiment']=={-1:1,1:1}
    assert Analytics(d,'revised_sentiment').summary()['sentiment']=={0:1,-1:1}
    for basis,expected in [('sentiment_c',[-1]),('revised_sentiment',[-1])]:
        r=ChartSpec('a','a','bar','platform',filters={'sentiment':-1},sentiment_basis=basis).evaluate(d);assert r['base']==1 and r['columns']==expected
    assert len(d.filter(sentiment_c=-1).posts)==1
    with pytest.raises(ValueError): Analytics(Dataset((replace(p,revised_sentiment=None),)),'revised_sentiment')

def test_fresh_minimal_schema_and_mapping(tmp_path):
    path=tmp_path/'source.csv';path.write_text('day,channel,body,label\n2024-01-01,A,hello,-1\n2024-01-02,B,world,1\n',encoding='utf8')
    d=raw_snapshot(path,mapping={'day':'pub_time','channel':'source','body':'content','label':'sentiment_c'});assert d['raw_only'] and [x['sentiment_c'] for x in d['posts']]==[-1,1]
    assert analyze_request(d,request(d))['summary']['negative']==1
    with pytest.raises(ValueError):analyze_request(d,request(d,sentiment_basis='revised_sentiment'))
    with pytest.raises(ValueError):analyze_request(d,request(d,sentiment_basis='sentiment_c',other_sentiment='0'))
    path.write_text('day,channel,body,label\n2024-01-01,A,x,2\n');
    with pytest.raises(ValueError):raw_snapshot(path,mapping={'day':'pub_time','channel':'source','body':'content','label':'sentiment_c'})

def test_alias_integrity():
    with pytest.raises(ValueError):client_snapshot(dict(posts=[dict(original_sentiment=-1,sentiment_c=1)],issues=[],aspects=[],events=[]))

def test_real_tu_two_bases():
    if not (ROOT/"case/source/AC Quiz(1).xlsx").exists():pytest.skip("Private workbook not distributed")
    from consumer_intelligence.workbench import load
    d=client_snapshot(load(ROOT)[0]);assert len(d['posts'])==1000
    a=analyze_request(d,request(d,sentiment_basis='sentiment_c',sentiment='-1'));b=analyze_request(d,request(d,sentiment_basis='revised_sentiment',sentiment='-1'));assert a['summary']['buzz']==540 and b['summary']['buzz']==132
    r=analyze_request(d,request(d,sentiment_basis='sentiment_c',sentiment='-1',other_sentiment='0'));assert r['summary']['buzz']==sum(p['sentiment_c']==-1 and p['revised_sentiment']=='0' for p in d['posts'])
    with pytest.raises(ValueError):analyze_request(d,request(d,sentiment_basis='sentiment_c',sentiment='2'))
    with (ROOT/'case/labels/TU.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    assert all(x['sentiment_c']==x['original_sentiment'] for x in rows)
