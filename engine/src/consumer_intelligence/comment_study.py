"""Descriptive, project-scoped panel of visible comments, not a population estimate."""

from collections import Counter
from datetime import datetime
import re
import numpy as np

PROMO = re.compile(
    "私信我|加微|联系我|找我下单|领券链接|本店|到店报|专属优惠码|扫码下单"
)


def stats(rows):
    labels = [v[1] for v in rows if v[1] is not None]
    return [len(labels), round(100 * sum(labels) / len(labels), 2) if labels else None]


def trend(series, event):
    # Require a minimum denominator and at least four observations on each side.
    points = [(row[0], row[3]) for row in series if row[2] >= 5]
    out = dict(usable=len(points), split=None, fit=None)
    if len(points) < 8:
        return out
    stamps, y = zip(*points)
    y = np.array(y)
    total = float(np.sum((y - y.mean()) ** 2))
    if total > 0:
        sums = np.cumsum(y)

        def gain(i):
            return (
                i
                * (len(y) - i)
                / len(y)
                * (sums[i - 1] / i - (sums[-1] - sums[i - 1]) / (len(y) - i)) ** 2
            )

        k = max(range(4, len(y) - 3), key=gain)
        out["split"] = [
            stamps[k],
            round(float(y[:k].mean()), 2),
            round(float(y[k:].mean()), 2),
            round(float(gain(k) / total) * 100, 1),
        ]
    if event:
        t = datetime.fromisoformat(event)
        days = np.array(
            [(datetime.fromisoformat(s) - t).total_seconds() / 86400 for s in stamps]
        )
        post = (days >= 0).astype(float)
        if min(sum(post), len(post) - sum(post)) >= 4:
            design = np.column_stack([np.ones(len(y)), days, post, days * post])
            beta, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
            if rank == 4:
                out["fit"] = [
                    round(float(v), 2)
                    for v in [beta[2], beta[1], beta[1] + beta[3], beta[3]]
                ]
    return out


def study(groups, a, b, ranks, event="", omit=""):
    times = [t for t in groups if a <= t <= b]
    excluded = set(re.split(r"[,，\s]+", omit)) - {""}
    born = {}
    for t, rows in groups.items():
        if t > b:
            break
        for key in rows:
            born.setdefault(key, t)
    series = []
    cohorts = []
    flagged = []
    latest = {}
    paths = {}
    for t in times:
        rows = groups[t]
        rank = ranks(rows)
        paths[t] = rank
        latest.update(rows)
        seen = Counter(re.sub(r"\W+", "", r[0]).casefold() for r in rows.values())
        retained = []
        for k, v in rows.items():
            norm = re.sub(r"\W+", "", v[0]).casefold()
            reason = (
                "手动排除"
                if k in excluded
                else (
                    "导购用语"
                    if PROMO.search(v[0])
                    else "同轮重复" if len(norm) >= 12 and seen[norm] >= 3 else ""
                )
            )
            if not reason:
                retained.append(v)
            else:
                flagged.append([t, k, reason, v[0][:100]])
        series.append(
            [
                t,
                len(rows),
                *stats(rows.values()),
                len(rows) - len(retained),
                *stats(retained),
                *stats(v for k, v in rows.items() if (rank[k] or 999) <= 5),
            ]
        )
    for t, n in sorted(Counter(born.values()).items()):
        if t < a:
            continue
        end = [v for k, v in groups[b].items() if born[k] == t]
        cohorts.append([t, n, len(end), round(len(end) * 100 / n, 1), *stats(end)])
    keys = sorted(
        latest, key=lambda k: (paths[b].get(k) or 1e9, paths[a].get(k) or 1e9, k)
    )
    # End leaders plus earlier leaders which may have disappeared.
    leaders = list(
        dict.fromkeys(
            [k for k in keys if paths[b].get(k)][:5]
            + sorted((k for k in keys if paths[a].get(k)), key=lambda k: paths[a][k])[
                :5
            ]
        )
    )
    tracks = [[k, latest[k][0][:45], [paths[t].get(k) for t in times]] for k in leaders]
    hours = (
        datetime.fromisoformat(b) - datetime.fromisoformat(a)
    ).total_seconds() / 3600
    rates = []
    for k in keys:
        if not hours or not paths[a].get(k) or not paths[b].get(k):
            continue
        start, end = groups[a][k][2], groups[b][k][2]
        rates.append(
            [
                k,
                latest[k][0][:60],
                start,
                end,
                end - start,
                round((end - start) / hours, 4),
                paths[a][k] - paths[b][k],
            ]
        )
    rates.sort(key=lambda r: -r[5])
    return dict(
        series=series,
        cohorts=cohorts,
        tracks=tracks,
        hours=hours,
        rates=rates,
        flags=flagged,
        event=event,
        raw=trend(series, event),
        clean=trend([[r[0], 0, r[5], r[6]] for r in series], event),
    )
