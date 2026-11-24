import json

import pytest

from consumer_intelligence.channel_profile import wilson_interval
from consumer_intelligence.cli import main
from consumer_intelligence.segmentation import segment_texts


@pytest.mark.parametrize(('negative', 'size', 'expected'), [
    (0, 1, [0, 0.793450686]), (1, 1, [0.206549314, 1]), (5, 10, [0.23659309, 0.76340691])
])
def test_wilson_reference(negative, size, expected):
    assert wilson_interval(negative, size) == pytest.approx(expected)


@pytest.mark.parametrize('texts', [[], ['相同文本'] * 4, ['甲', '乙', '丙']])
def test_no_estimable_segments(texts):
    result, _, _ = segment_texts(texts)
    assert result['k'] is None and result['labels'] == [None] * len(texts)


def test_segment_cli_alignment_and_mapping(tmp_path, monkeypatch):
    source = tmp_path / 'posts.csv'
    texts = ['屏幕失灵触控故障', '触控故障屏幕损坏', '屏幕失灵无法操作'] * 2
    texts += ['快递包裹送货上门', '快递包裹配送时间', '快递包裹何时送达'] * 2 + ['x']
    source.write_text('日期,渠道,正文,标签\n' +
                      ''.join(f'2024-01-01,A,{text},0\n' for text in texts), encoding='utf8')
    mapping = tmp_path / 'mapping.json'
    mapping.write_text(json.dumps(dict(日期='pub_time', 渠道='source', 正文='content', 标签='sentiment_c')))
    monkeypatch.setattr('sys.argv', ['ci', str(source), '--out', str(tmp_path), '--mapping', str(mapping), '--segments'])
    main()
    result = json.loads((tmp_path / 'segments.json').read_text())
    assert result['k'] == int(max(result['scores'], key=result['scores'].get))
    assert result['posts'][-1] == dict(post_id=14, cluster=None)
    assert result['fitted_posts'] == result['scored_posts'] == 12
    assert [r['post_id'] for r in result['posts']] == list(range(2, 15))
    repeat, _, _ = segment_texts(['\n' + text for text in texts])
    assert [r['cluster'] for r in result['posts']] == repeat['labels']
