"""Descriptive association for the active post scope, with finite-sample correction."""
from collections import Counter


def channel_profile(posts, label):
    cells = Counter((p['platform'], label(p)) for p in posts)
    platforms = Counter(p['platform'] for p in posts)
    sentiments = Counter(label(p) for p in posts)
    n = len(posts)
    rows = []
    chi2 = 0.0
    for platform, size in sorted(platforms.items(), key=lambda item: (-item[1], item[0])):
        negative = cells[platform, '-1']
        rows.append(dict(platform=platform, buzz=size, negative=negative, negative_rate=negative/size))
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
