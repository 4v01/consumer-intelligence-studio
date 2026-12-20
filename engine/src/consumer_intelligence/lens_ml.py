"""Local diagnostics. No documents or model binaries leave the workstation."""

from collections import defaultdict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold


def vectorizer():
    return TfidfVectorizer(analyzer=list, max_features=1500, sublinear_tf=True)


def diagnostics(docs, labels):
    """Out-of-fold reliability and exact interventional linear SHAP on log odds."""
    y = np.array(labels, dtype=int)
    groups = [tuple(sorted(d)) for d in docs]
    if len(y) < 30 or any(
        len({g for g, v in zip(groups, y) if v == c}) < 5 for c in (0, 1)
    ):
        return None
    ids = list(range(len(y)))
    group_ids = dict(zip(groups, ids))
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=42)
    prob = np.zeros(len(y))
    for train, test in folds.split(ids, y, [group_ids[g] for g in groups]):
        if len(set(y[train])) < 2 or not len(test):
            return None
        vec = vectorizer()
        x = vec.fit_transform([docs[i] for i in train])
        model = LogisticRegression().fit(x, y[train])
        prob[test] = model.predict_proba(vec.transform([docs[i] for i in test]))[:, 1]
    bins = []
    error = 0.0
    bucket = np.minimum((prob * 5).astype(int), 4)
    for i in range(5):
        mask = bucket == i
        if mask.any():
            p, q = prob[mask].mean(), y[mask].mean()
            error += mask.sum() * abs(p - q)
            bins.append(
                [
                    f"{20*i}–{20*(i+1)}%",
                    int(mask.sum()),
                    round(100 * float(p), 2),
                    round(100 * float(q), 2),
                ]
            )
    vec = vectorizer()
    x = vec.fit_transform(docs)
    beta = LogisticRegression().fit(x, y).coef_[0]
    center = np.asarray(x.mean(axis=0)).ravel()
    impact = np.zeros_like(center)
    for i in range(0, len(y), 256):
        impact += np.abs((x[i : i + 256].toarray() - center) * beta).sum(axis=0)
    impact /= len(y)
    terms = vec.get_feature_names_out()
    top = [
        [str(terms[j]), round(float(impact[j]), 6), round(float(beta[j]), 5)]
        for j in np.argsort(-impact)[:12]
        if impact[j] > 1e-6
    ]
    return dict(
        n=len(y),
        negative=int(y.sum()),
        shap=top,
        bins=bins,
        ece=round(100 * float(error) / len(y), 2),
        brier=round(float(np.mean((prob - y) ** 2)), 4),
    )


def projection(docs, meta):
    choices = [i for i, d in enumerate(docs) if d]
    if len(choices) < 30:
        return [], "UMAP 需要 30 条有效文本"
    chosen = sorted(
        np.random.default_rng(42).choice(choices, min(len(choices), 400), replace=False)
    )
    texts = [docs[i] for i in chosen]
    if len({tuple(sorted(t)) for t in texts}) < 10:
        return [], "UMAP 需要更多不同文本"
    try:
        from umap import UMAP
    except ImportError:
        return [], "请双击 Studio-Tools.command 选择 2，完成后重启工作台"
    x = vectorizer().fit_transform(texts)
    valid = np.flatnonzero(x.getnnz(axis=1))
    if len(valid) < 30:
        return [], "UMAP 有效词不足"
    xy = UMAP(
        n_neighbors=12, metric="cosine", random_state=42, init="random", n_jobs=1
    ).fit_transform(x[valid])
    if not np.isfinite(xy).all():
        return [], "UMAP 无法稳定投影"
    return [
        [
            i + 1,
            ("前期", "后期")[meta[chosen[j]][0]],
            *[round(float(v), 4) for v in xy[i]],
            " · ".join(dict.fromkeys(texts[j]))[:32],
        ]
        for i, j in enumerate(valid)
    ], ""


def river(meta, valid, weights):
    """A shared fit in observed calendar periods. Never impute unobserved dates."""
    days = [str(meta[i][2]) for i in valid]
    width = next(w for w in (10, 7, 4) if len({d[:w] for d in days}) <= 36 or w == 4)
    buckets = defaultdict(list)
    for i, day in enumerate(days):
        buckets[day[:width]].append(i)
    return [
        [day, len(idx), *[round(float(v) * 100, 2) for v in weights[idx].mean(axis=0)]]
        for day, idx in sorted(buckets.items())
    ]
