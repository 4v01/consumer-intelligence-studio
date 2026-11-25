"""Paired label diagnostics. Association is descriptive, never model accuracy."""
from collections import Counter
import numpy as np
from scipy.stats import binomtest, chi2_contingency


def diagnostics(posts, basis='revised_sentiment'):
    labels = ['-1', '0', '1', '2', '9']
    paired = [p for p in posts if str(p.get('revised_sentiment')) in labels]
    transitions = Counter((str(p.get('sentiment_c', p.get('original_sentiment'))),
                           str(p['revised_sentiment'])) for p in paired)
    left = sum(n for (a,b),n in transitions.items() if a == '-1' and b != '-1')
    entered = sum(n for (a,b),n in transitions.items() if a != '-1' and b == '-1')
    discordant = left + entered
    platforms = sorted({p['platform'] for p in posts})
    matrix = np.array([[sum(p['platform']==platform and str(p.get(basis))==label for p in posts)
                        for label in labels] for platform in platforms], dtype=float)
    association = {'p_value': None, 'cramers_v': None, 'min_expected': None, 'valid_asymptotic': False}
    if matrix.size:
        matrix = matrix[matrix.sum(axis=1)>0][:,matrix.sum(axis=0)>0]
        if min(matrix.shape)>1:
            chi,p,df,expected = chi2_contingency(matrix, correction=False)
            valid = bool(expected.min()>=1 and (expected<5).mean()<=.2)
            association = dict(p_value=float(p) if valid else None, cramers_v=float(np.sqrt(chi/matrix.sum()/min(np.array(matrix.shape)-1))),
                               min_expected=float(expected.min()), valid_asymptotic=valid)
    n=len(paired)
    return dict(n=len(posts), paired_n=n, changed=sum(v for (a,b),v in transitions.items() if a!=b),
                transitions=[dict(ti=a,tu=b,n=v) for (a,b),v in sorted(transitions.items())],
                mcnemar=dict(left_negative=left,entered_negative=entered,discordant=discordant,
                             p_value=float(binomtest(left,discordant,.5).pvalue) if discordant else None,
                             negative_rate_delta=(entered-left)/n if n else None),
                platform_association=association,
                note='McNemar exact tests paired negative/non-negative changes, not correctness. Chi-square p suppressed for sparse expected counts. Posts may be dependent; no causal or population claim.')
