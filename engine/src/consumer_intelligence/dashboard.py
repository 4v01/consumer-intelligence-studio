"""Attach validated local and Skill suggestions to the release snapshot."""
import json


def attach_review_hints(root, data, client):
    # Candidate scores are advisory metadata, outside the historical analytics snapshot.
    candidates=json.loads((root/'outputs_review_model/predictions.json').read_text(encoding='utf8'))
    by_id={int(p['id']):p for p in client['posts']}
    if len(candidates)!=len(by_id) or {r['post_id'] for r in candidates}!=set(by_id) or any(r['fingerprint']!=by_id[r['post_id']]['fingerprint'] for r in candidates):
        raise ValueError('Review model predictions do not match the source snapshot')
    queue={r['task']['post_id']:r for r in data['queue'] if r['task_id'].startswith('sentiment:')}
    client['review_hints']={r['post_id']:{**queue[r['post_id']]['local'], 'challenger':r['label'],'challenger_score':r['score'],'partition':r['partition'],
        'skill':queue[r['post_id']]['skill'], 'unstable':queue[r['post_id']]['route']=='skill_unstable'} for r in candidates}
