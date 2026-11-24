"""Descriptive association for the active post scope, with finite-sample correction."""
from collections import Counter
from math import sqrt


def wilson_interval(negative, size):
    """Two-sided 95% Wilson score interval for a nonempty group."""
    z = 1.959963984540054
    rate = negative / size
    denominator = 1 + z**2 / size
    center = rate + z**2 / (2 * size)
    radius = z * sqrt(rate * (1 - rate) / size + z**2 / (4 * size**2))
    return [0.0 if negative == 0 else (center - radius) / denominator,
            1.0 if negative == size else (center + radius) / denominator]


def channel_profile(posts, label):
    cells = Counter((p['platform'], label(p)) for p in posts)
    platforms = Counter(p['platform'] for p in posts)
    sentiments = Counter(label(p) for p in posts)
    n = len(posts)
    rows = []
    chi2 = 0.0
    for platform, size in sorted(platforms.items(), key=lambda item: (-item[1], item[0])):
        negative = cells[platform, '-1']
        rows.append(dict(platform=platform, buzz=size, negative=negative, negative_rate=negative/size, wilson_95=wilson_interval(negative, size)))
        for sentiment, total in sentiments.items():
            expected = size * total / n
            chi2 += (cells[platform, sentiment] - expected) ** 2 / expected
    r, c = len(platforms), len(sentiments)
    association = None
    if n > 1 and min(r, c) > 1:
        denominator = min(r-1-(r-1)**2/(n-1), c-1-(c-1)**2/(n-1))
        if denominator > 0:
            phi2 = max(0.0, chi2/n - (r-1)*(c-1)/(n-1))
            association = (phi2/denominator)**0.5
    return dict(n=n, corrected_cramers_v=association, channels=rows)
