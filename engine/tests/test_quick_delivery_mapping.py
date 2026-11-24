import csv,json
from pathlib import Path
from consumer_intelligence.quick_delivery import raw_snapshot

def test_example_column_mapping_preserves_numeric_sentiment(tmp_path):
    source=tmp_path/'source.csv'
    with source.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['发布时间','平台','正文','情感值']);w.writeheader()
        w.writerows([
            {'发布时间':'2024-09-22','平台':'平台A','正文':'体验不错','情感值':1},
            {'发布时间':'2024-09-23','平台':'平台B','正文':'体验较差','情感值':-1},
            {'发布时间':'2024-09-24','平台':'平台A','正文':'一般','情感值':0},
        ])
    mapping=json.loads((Path(__file__).resolve().parents[1]/'config/column_mapping.example.json').read_text(encoding='utf8'))
    data=raw_snapshot(source,mapping=mapping)
    assert data['raw_only'] is True
    assert [p['sentiment_c'] for p in data['posts']]==[1,-1,0]
    assert [p['platform'] for p in data['posts']]==['平台A','平台B','平台A']
