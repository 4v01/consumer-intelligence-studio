"""Local sentiment candidates. Fit the lexical and latent spaces on training rows."""
from itertools import product

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

from .dual_channel import LABELS, LocalEncoder


def combine(features, lexical_weight, source, source_weight):
    blocks = [csr_matrix(features['hybrid'])]
    if lexical_weight:
        blocks.append(features['tfidf'] * lexical_weight)
    if source_weight:
        # Immutable TI is an explicit, optional prior. Skill and TU stay blinded.
        blocks.append(csr_matrix(source[:, None] == np.array([-1, 0, 1])) * source_weight)
    return hstack(blocks, format="csr")


def classifier(c, balance):
    return LogisticRegression(C=c, class_weight=balance, max_iter=1000, random_state=42)


def select_settings(texts, labels, groups, source):
    """Share encoder fits across candidates, never across validation folds."""
    grid = list(product((0., 1.), (0., 0.5), (1, 3)))
    scores = {k: [] for k in grid}
    folds = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=34)
    for train, valid in folds.split(texts, labels, groups):
        encoder = LocalEncoder().fit(texts[train])
        train_features = encoder.transform(texts[train])
        valid_features = encoder.transform(texts[valid])
        for key in grid:
            weight, prior, c = key
            model = classifier(c, "balanced").fit(combine(train_features, weight, source[train], prior), labels[train])
            pred = model.predict(combine(valid_features, weight, source[valid], prior))
            scores[key].append(float(f1_score(labels[valid], pred, labels=list(LABELS.values()),
                                              average="macro", zero_division=0)))
    best = max(grid, key=lambda k: np.mean(scores[k]))
    return best, [dict(lexical_weight=w, source_weight=p, C=c, fold_macro_f1=v,
                       mean_macro_f1=float(np.mean(v))) for (w, p, c), v in scores.items()]
