from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from consumer_intelligence.model_runner import Provider
from consumer_intelligence.quick_delivery import raw_snapshot
from consumer_intelligence.warehouse import (PromptSpec, analyze, backup, check,
                                             connect, export, ingest)

HEADER = 'source,external_id,pub_time,content,sentiment_c\n'
POST = '小红书,001,2026-02-03,款式好看,1\n'


def test_history_and_recovery(tmp_path):
    source = tmp_path / 'input.csv'
    source.write_text(HEADER + POST * 2 + POST.replace('小红书', '微博'))
    with closing(connect(tmp_path / 'test.db', True)) as db:
        first = ingest(db, 'A', source)
        assert ingest(db, 'A', source) == first
        assert ingest(db, 'B', source) != first
        assert db.execute('select count(*) from item').fetchone()[0] == 2
        source.write_text(HEADER + POST.replace('好看', '特别'))
        assert ingest(db, 'A', source) != first
        assert db.execute('select count(*) from revision').fetchone()[0] == 3
        copy = tmp_path / 'backup.db'
        backup(db, copy)
        with pytest.raises(FileExistsError):
            backup(db, copy)
    with closing(connect(copy)) as restored:
        check(restored)
        output = tmp_path / 'data.csv'
        assert export(restored, first, output)['rows'] == 2
        assert all(p['content'] == '款式好看' for p in raw_snapshot(output)['posts'])


def test_duplicate_rejected(tmp_path):
    source = tmp_path / 'input.csv'
    source.write_text(HEADER + POST + POST.replace('好看', '特别'))
    with closing(connect(tmp_path / 'test.db', True)) as db:
        with pytest.raises(ValueError):
            ingest(db, 'A', source)
        assert not db.execute('select * from sample').fetchall()


def test_replay_and_review(tmp_path):
    calls = []

    def generate(spec, task):
        calls.append(task)
        return dict(post_id=task['post_id'], fingerprint=task['fingerprint'],
                    label='Mixed', evidence_span=task['content'], reason='一褒一贬')

    provider = Provider('mock', 'test', '1', generate, {})
    spec = PromptSpec.load(Path(__file__).parents[1] / 'config/prompts/sentiment.v1.2.json')
    source = tmp_path / 'input.csv'
    source.write_text(HEADER + POST.replace('好看,1', '好看但工费贵,'))
    with closing(connect(tmp_path / 'test.db', True)) as db:
        sample = ingest(db, 'A', source)
        first = analyze(db, sample, '手镯', provider, spec)
        assert analyze(db, sample, '手镯', provider, spec) != first
        assert len(calls) == 1
        analyze(db, sample, '项链', provider, spec)
        assert len(calls) == 2
        out = tmp_path / 'review.csv'
        assert export(db, sample, out, first)['needs_review'] == 1
        assert pd.read_csv(out).label[0] == 'Mixed'
        with pytest.raises(ValueError):
            export(db, ingest(db, 'B', source), tmp_path / 'wrong.csv', first)
