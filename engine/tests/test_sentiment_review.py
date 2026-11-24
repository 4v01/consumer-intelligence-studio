import copy

import pytest
from consumer_intelligence.channel_profile import channel_profile
from consumer_intelligence.exchange import analyze_request, client_snapshot
from consumer_intelligence.sentiment_review import apply_reviews


def fixture():
    posts = [dict(id=str(i), date='2026-01-01', platform=platform, headline='标题', content='体验欠佳',
                  original_sentiment='0', revised_sentiment='0', fingerprint=str(i))
             for i, platform in ((2, 'A'), (3, 'B'))]
    snap = client_snapshot(dict(posts=posts, issues=[], aspects=[], events=[]))
    record = dict(post_id=2, fingerprint='2', reviewer='测试', reason='原文评价体验', evidence='欠佳', label=-1)
    return snap, record


def test_review_scope_and_immutable_source():
    snap, record = fixture()
    req = dict(schema=snap['exchange_schema'], kind='analysis_request', request_id='test',
               snapshot_sha256=snap['snapshot_sha256'], filters={'sentiment':'-1'}, reviews=[record])
    response = analyze_request(snap, req)
    assert response['summary']['negative'] == 1 and response['post_ids'] == [2]
    assert response['reviews'] == [record] and response['channel_profile']['n'] == 1
    assert analyze_request(snap, {**req, 'filters':{'sentiment_basis':'sentiment_c', 'sentiment':'-1'}})['post_ids'] == []
    assert snap['posts'][0]['revised_sentiment'] == '0'
    assert not analyze_request(snap, {**req, 'reviews':[]})['post_ids']


@pytest.mark.parametrize('patch', [{'post_id':9}, {'fingerprint':'x'}, {'label':True}, {'reason':' '},
                                   {'evidence':'编造内容'}, {'evidence':''}, {'reviewer':None}])
def test_invalid_records_are_atomic(patch):
    snap, record = fixture()
    before = copy.deepcopy(snap)
    with pytest.raises(ValueError):
        apply_reviews(snap, [{**record, **patch}])
    assert snap == before


def test_new_dataset_and_duplicate_guard():
    snap, record = fixture()
    with pytest.raises(ValueError):
        apply_reviews(snap, [record, record])
    with pytest.raises(ValueError):
        apply_reviews({**snap, 'raw_only':True}, [record])


def test_channel_profile_limits():
    groups = [{'platform':p, 'sent':l} for p,l in [('A','-1'),('B','1')]*6]
    result = channel_profile(groups, lambda p:p['sent'])
    assert result['corrected_cramers_v'] == pytest.approx(1)
    assert result['channels'][0]['negative_rate'] == 1
    for rows in ([], groups[:1], [groups[0]]*6):
        assert channel_profile(rows, lambda p:p['sent'])['corrected_cramers_v'] is None
