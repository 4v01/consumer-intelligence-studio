"""Validated, replayable corrections over a frozen TU snapshot."""
from .dual_channel import LABELS


def apply_reviews(snapshot, records):
    if not isinstance(records, list) or len(records) > len(snapshot['posts']):
        raise ValueError('Invalid review list')
    if not records:
        return snapshot
    if snapshot.get('raw_only'):
        raise ValueError('Review requires a TU snapshot')
    by_id = {int(p['id']): p for p in snapshot['posts']}
    updated = {}
    fields = {'post_id', 'fingerprint', 'label', 'reviewer', 'reason', 'evidence'}
    for r in records:
        if not isinstance(r, dict) or set(r) != fields or type(r['post_id']) is not int:
            raise ValueError('Invalid review fields')
        pid = r['post_id']
        post = by_id.get(pid)
        if not post or pid in updated or r['fingerprint'] != post['fingerprint']:
            raise ValueError('Unknown, duplicate or stale review')
        if type(r['label']) is not int or r['label'] not in LABELS:
            raise ValueError('Invalid review label')
        for key, limit in (('reviewer', 80), ('reason', 500), ('evidence', 500)):
            value = r[key]
            if not isinstance(value, str) or len(value) > limit or (key != 'evidence' and not value.strip()):
                raise ValueError('Invalid review ' + key)
        span = r['evidence']
        if (r['label'] in (-1, 1, 2) and not span.strip()) or (span not in post['headline'] and span not in post['content']):
            raise ValueError('Review requires a verbatim evidence span')
        updated[pid] = {**post, 'historical_sentiment': post['revised_sentiment'],
                        'revised_sentiment': str(r['label']), 'sentiment_source': 'human_review'}
    return {**snapshot, 'posts': [updated.get(int(p['id']), p) for p in snapshot['posts']],
            'reviews': records}
