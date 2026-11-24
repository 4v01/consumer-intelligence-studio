import pytest
from consumer_intelligence.exchange import client_snapshot,analyze_request,SCHEMA

@pytest.fixture
def data():
    return client_snapshot({'posts':[{'id':'1','date':'2024-09-22','platform':'A','revised_sentiment':'-1','headline':'foo','content':'x'},{'id':'2','date':'2024-09-23','platform':'B','revised_sentiment':'0','headline':'bar','content':'x'}], 'issues':[{'post_id':1,'topic':'T','subtopics':['S','U'],'has_span':True},{'post_id':1,'topic':'Q','subtopics':[],'has_span':False},{'post_id':2,'topic':'T','subtopics':['U'],'has_span':False}],'aspects':[{'post_id':1}],'events':[]})

def request(d,filters=None,metric='count'):
    return {'schema':SCHEMA,'kind':'analysis_request','snapshot_sha256':d['snapshot_sha256'],'request_id':'test','filters':filters or {},'pivot':{'row':'topic','col':'sentiment','metric':metric}}

def test_scope_is_same_issue_unit(data):
    r=analyze_request(data,request(data,{'topic':'T','subtopic':'S','evidence':'span'}));assert r['post_ids']==[1];assert r['summary']['issue_units']==1;assert r['summary']['topic_counts']=={'T':1};assert r['matrix']['rows']==['Q','T']
    r=analyze_request(data,request(data,{'topic':'T','evidence':'historical','subtopic':'S'}));assert r['post_ids']==[]

def test_rate_and_multi_label(data):
    r=analyze_request(data,request(data,metric='rate'));assert r['summary']['buzz']==2;assert r['matrix']['columns']==['-1','0'];assert r['matrix']['values']==[[1.0,None],[1.0,0.0]]

def test_reject_stale_and_invalid(data):
    r=request(data);r['snapshot_sha256']='bad'
    with pytest.raises(ValueError):analyze_request(data,r)
    with pytest.raises(ValueError):analyze_request(data,request(data,{'wrong':'x'}))
    with pytest.raises(ValueError):analyze_request(data,request(data,metric='wrong'))
