"""Rebuild local suggestions for the release review queue from the frozen split."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report
from threadpoolctl import threadpool_limits

from consumer_intelligence.core import Reader
from consumer_intelligence.dual_channel import LABELS, LocalEncoder, groups_for
from consumer_intelligence.sentiment_tuning import classifier, combine, select_settings

ROOT = Path(__file__).resolve().parents[1]


def run(out):
    posts = Reader().read(ROOT/'case/source/AC Quiz(1).xlsx').posts
    ids = [p.id for p in posts]
    positions = {pid: i for i, pid in enumerate(ids)}
    hist = pd.read_csv(ROOT / 'case/labels/TU.csv').set_index('id').loc[ids]
    if hist.fingerprint.tolist() != [p.fingerprint for p in posts]:
        raise ValueError('Training snapshot mismatch')
    labels = np.array([LABELS[n] for n in hist.revised_sentiment])
    texts = np.array([p.text for p in posts], dtype=object)
    groups = groups_for(posts, hist.cluster.to_dict())
    directory = ROOT / 'case/review'
    split = json.loads((directory / 'split_manifest.json').read_text())
    train, test, pilot = (np.array([positions[k] for k in split[key]]) for key in
                          ('train_ids', 'weak_test_ids', 'pilot_ids'))
    if any(set(groups[a]) & set(groups[b]) for a, b in ((train, test), (test, pilot), (train, pilot))):
        raise ValueError('Partition group overlap')
    source = np.array([p.sentiment_c for p in posts])
    (weight, prior, c), cv = select_settings(texts[train], labels[train], groups[train], source[train])
    encoder = LocalEncoder().fit(texts[train])
    x = combine(encoder.transform(texts), weight, source, prior)
    model = classifier(c, "balanced").fit(x[train], labels[train])
    probabilities = model.predict_proba(x)
    pred = model.classes_[probabilities.argmax(axis=1)]
    baseline = {r['post_id']: r for r in json.loads((directory / 'post_predictions.json').read_text())}
    if any(baseline[p.id]['fingerprint'] != p.fingerprint for p in posts):
        raise ValueError('Baseline snapshot mismatch')
    def evaluate(guess):
        return classification_report(labels[test], guess, labels=list(LABELS.values()),
                                     output_dict=True, zero_division=0)
    gold_pilot = [baseline[ids[i]]['skill']['sentiment']['label'] for i in pilot]
    report = dict(train=len(train), weak_test=len(test), pilot=len(pilot), folds=cv,
                  selected=dict(lexical_weight=weight, source_weight=prior, C=c, class_weight="balanced"),
                  weak_baseline=evaluate([baseline[ids[i]]['local']['label'] for i in test]),
                  weak_tuned=evaluate(pred[test]), pilot_agreement=accuracy_score(gold_pilot, pred[pilot]),
                  pilot_baseline=accuracy_score(gold_pilot, [baseline[ids[i]]['local']['label'] for i in pilot]),
                  interpretation='Historical weak labels. Reused holdout. Scores are uncalibrated.')
    old_labels = np.array([baseline[ids[i]]['local']['label'] for i in test])
    disagree = old_labels != pred[test]
    report['review_routing'] = {
        name: {'posts': int(mask.sum()), 'baseline_weak_mismatches': int((old_labels[mask] != labels[test][mask]).sum())}
        for name, mask in [('local_models_disagree', disagree), ('local_models_agree', ~disagree)]
    }
    predictions = [dict(post_id=p.id, fingerprint=p.fingerprint, label=pred[i],
                        score=float(probabilities[i].max()), partition=baseline[p.id]['partition'])
                   for i, p in enumerate(posts)]
    out.mkdir(parents=True, exist_ok=True)
    for name, value in [('evaluation', report), ('predictions', predictions)]:
        (out / (name + '.json')).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps({k: report[k]['macro avg']['f1-score'] for k in ('weak_baseline', 'weak_tuned')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'case/review_model')
    with threadpool_limits(limits=2):
        run(parser.parse_args().out)
