import json
import sys
from pathlib import Path
import pytest
from consumer_intelligence.diagnostics import diagnostics


def post(i, a, b, platform='A'):
    return dict(id=i, sentiment_c=a, revised_sentiment=str(b), platform=platform)


def test_paired_exact_changes():
    d=diagnostics([post(i,-1,0) for i in range(10)]+[post(10,0,-1)])
    assert d['mcnemar']['negative_rate_delta']==pytest.approx(-9/11)
    assert d['mcnemar']['p_value']==pytest.approx(0.01171875)
    assert d['changed']==11


def test_empty_and_identical_are_not_significant():
    for rows in ([],[post(1,0,0)]):
        d=diagnostics(rows)
        assert d['mcnemar']['p_value'] is None
        assert d['platform_association']['p_value'] is None
        json.dumps(d,allow_nan=False)


def test_sparse_association_suppressed():
    d=diagnostics([post(1,0,0),post(2,-1,-1,'B')])
    assert d['platform_association']['p_value'] is None
    assert not d['platform_association']['valid_asymptotic']


def test_dense_association_and_missing_pair():
    rows=[post(i,0,0,'A') for i in range(30)]+[post(i+30,-1,-1,'B') for i in range(30)]
    d=diagnostics(rows+[dict(id=99,sentiment_c=1,platform='C')])
    assert d['paired_n']==60
    assert d['platform_association']['p_value']<1e-10


def test_evidence_report_scope_and_editable_chart(tmp_path):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'examples'))
    from evidence_deck import build_evidence_deck
    from pptx import Presentation
    target=tmp_path/'evidence.pptx'
    result=build_evidence_deck([post(1,-1,0)],[],target,'sentiment_c')
    slide=Presentation(target).slides[0]
    assert result['posts']==1 and sum(s.has_chart for s in slide.shapes)==1
    assert all(s.left+s.width<=Presentation(target).slide_width for s in slide.shapes)
    assert '当前范围 1 帖' in '\n'.join(s.text for s in slide.shapes if s.has_text_frame)
