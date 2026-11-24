"""Exploratory segmentation of Chinese or mixed-language posts."""
import re

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits


def segment_texts(texts):
    """Return aligned cluster IDs and 2-D chart coordinates; None means unassigned."""
    cleaned = [re.sub(r'https?://\S+', ' ', text.lower()).strip() for text in texts]
    result = dict(k=None, silhouette=None, scores={}, seed=42, dimensions=0,
                  scored_posts=0, fitted_posts=0, labels=[None] * len(cleaned))
    if len(cleaned) < 3 or len(set(cleaned)) < 2:
        return result, None, None
    vectorizer = TfidfVectorizer(analyzer='char', ngram_range=(2, 3), min_df=2,
                                 max_features=12000, sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform(cleaned)
    except ValueError as error:
        if any(reason in str(error) for reason in ('empty vocabulary', 'After pruning', 'max_df corresponds')):
            return result, None, None
        raise
    positions = np.flatnonzero(matrix.getnnz(axis=1))
    matrix = matrix[positions]
    dimensions = min(32, matrix.shape[0] - 1, matrix.shape[1] - 1)
    if dimensions < 2:
        return result, None, None
    with threadpool_limits(limits=2):
        svd = TruncatedSVD(n_components=dimensions, random_state=42)
        coordinates = svd.fit_transform(matrix)
        features = normalize(coordinates)
        limit = min(8, len(features) - 1, len(np.unique(features.round(8), axis=0)))
        sample = np.random.default_rng(42).choice(len(features), min(len(features), 2000), replace=False)
        result.update(dimensions=dimensions, fitted_posts=len(features), scored_posts=len(sample))
        for k in range(2, limit + 1):
            model = KMeans(n_clusters=k, n_init=10, random_state=42)
            labels = model.fit_predict(features)
            groups = len(np.unique(labels[sample]))
            if groups != k or groups >= len(sample):
                continue
            score = float(silhouette_score(features[sample], labels[sample]))
            result['scores'][str(k)] = score
            if result['silhouette'] is None or score > result['silhouette']:
                result.update(k=k, silhouette=score)
                for index, label in zip(positions, labels):
                    result['labels'][index] = int(label)
    return result, coordinates, svd.explained_variance_ratio_
