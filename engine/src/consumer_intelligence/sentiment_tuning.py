"""Local sentiment candidates. Fit the lexical and latent spaces on training rows."""

from itertools import product
from functools import lru_cache

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

from .dual_channel import LABELS, LocalEncoder


def combine(features, lexical_weight, source, source_weight):
    blocks = [csr_matrix(features["hybrid"])]
    if lexical_weight:
        blocks.append(features["tfidf"] * lexical_weight)
    if source_weight:
        # Immutable TI is an explicit, optional prior. Skill and TU stay blinded.
        blocks.append(
            csr_matrix(source[:, None] == np.array([-1, 0, 1])) * source_weight
        )
    return hstack(blocks, format="csr")


def classifier(c, balance):
    return LogisticRegression(C=c, class_weight=balance, max_iter=1000, random_state=42)


def select_settings(texts, labels, groups, source):
    """Share encoder fits across candidates, never across validation folds."""
    grid = list(product((0.0, 1.0), (0.0, 0.5), (1, 3)))
    scores = {k: [] for k in grid}
    folds = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=34)
    for train, valid in folds.split(texts, labels, groups):
        encoder = LocalEncoder().fit(texts[train])
        train_features = encoder.transform(texts[train])
        valid_features = encoder.transform(texts[valid])
        for key in grid:
            weight, prior, c = key
            model = classifier(c, "balanced").fit(
                combine(train_features, weight, source[train], prior), labels[train]
            )
            pred = model.predict(combine(valid_features, weight, source[valid], prior))
            scores[key].append(
                float(
                    f1_score(
                        labels[valid],
                        pred,
                        labels=list(LABELS.values()),
                        average="macro",
                        zero_division=0,
                    )
                )
            )
    best = max(grid, key=lambda k: np.mean(scores[k]))
    return best, [
        dict(
            lexical_weight=w,
            source_weight=p,
            C=c,
            fold_macro_f1=v,
            mean_macro_f1=float(np.mean(v)),
        )
        for (w, p, c), v in scores.items()
    ]


def temperature(logits, gold, classes):
    """Fit one scalar on calibration data only. Never change the winning class."""
    from scipy.optimize import minimize_scalar
    from scipy.special import log_softmax

    logits = np.asarray(logits, dtype=float)
    cols = [list(classes).index(y) for y in gold]
    if (
        logits.shape != (len(cols), len(classes))
        or not cols
        or not np.isfinite(logits).all()
    ):
        raise ValueError("无效校准数据")

    def loss(t):
        return -log_softmax(logits / t, axis=1)[np.arange(len(cols)), cols].mean()

    return float(minimize_scalar(loss, bounds=(0.1, 10), method="bounded").x)


def trained_screen(path, target, texts):
    """Gold CSV with explicitly separated training, calibration and test groups."""
    import csv
    from scipy.special import softmax
    from .model_runner import digest

    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["target"] == target]
    if not rows:
        return None
    gold_hash = digest(rows)
    report, model, features = _fit_gold(
        gold_hash,
        tuple(
            (r["split"], r["group"].strip(), r["text"].strip(), int(r["label"]))
            for r in rows
        ),
    )
    t = report["temperature"]
    probs = softmax(model.decision_function(features(texts)) / t, axis=1)
    return report, [(int(model.classes_[p.argmax()]), float(p.max())) for p in probs]


@lru_cache(maxsize=1)
def _fit_gold(gold_hash, rows):
    """Cache only the latest local fit, invalidated by target-specific CSV contents."""
    from .dual_channel import normalized_text
    from scipy.special import softmax

    splits = {k: [] for k in ("train", "cal", "test")}
    seen = {}
    for split, group, text, label in rows:
        if split not in splits or label not in LABELS or not text or not group:
            raise ValueError("请检查金标准的分组、标签和文本")
        for key in (("group", group), ("text", normalized_text(text))):
            if seen.setdefault(key, split) != split:
                raise ValueError("金标准跨集合重复")
        splits[split].append((text, label))
    if any(set(y for _, y in part) != set(LABELS) for part in splits.values()):
        raise ValueError("训练、校准、独立测试集均需覆盖五类人工标签")
    train, cal, test = splits.values()
    encoder = LocalEncoder().fit([t for t, _ in train])

    def features(ts):
        return encoder.transform(ts)["hybrid"]

    model = classifier(3, "balanced").fit(
        features([t for t, _ in train]), [y for _, y in train]
    )

    def scores(part):
        return model.decision_function(features([t for t, _ in part]))

    t = temperature(scores(cal), [y for _, y in cal], model.classes_)
    truth = np.array([y for _, y in test])
    logits = scores(test)
    pred = model.classes_[logits.argmax(1)]

    def nll(temp):
        from sklearn.metrics import log_loss

        return float(
            log_loss(truth, softmax(logits / temp, axis=1), labels=model.classes_)
        )

    report = dict(
        gold_hash=gold_hash,
        sizes=[len(train), len(cal), len(test)],
        temperature=t,
        agreement=float((pred == truth).mean()),
        macro_f1=float(f1_score(truth, pred, average="macro")),
        before_nll=nll(1),
        after_nll=nll(t),
    )
    return report, model, features


def main():
    """Evaluate a manually adjudicated local CSV without sending text anywhere."""
    import argparse, json
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("gold", type=Path)
    parser.add_argument("target")
    args = parser.parse_args()
    result = trained_screen(args.gold, args.target, ["评估"])
    if not result:
        parser.error("没有对应研究对象的金标准记录")
    print(json.dumps(result[0], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
