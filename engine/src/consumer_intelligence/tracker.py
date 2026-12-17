"""Calendar comparisons of de-duplicated posts, independent of campaign windows."""

from collections import Counter, defaultdict
import re
from datetime import datetime, timezone, timedelta


def report(rows):
    counts = Counter()
    known = Counter()
    sums = Counter()
    channels = Counter()
    topics = Counter()
    coverage = defaultdict(set)
    missing = 0
    for r in rows:
        if r["comment"] or r["official"]:
            continue
        day = r["day"]
        if not day:
            missing += 1
            continue
        m = day.year * 12 + day.month - 1
        q = m // 3
        counts[m] += 1
        if r.get("engagement") not in (None, ""):
            sums[m] += int(r["engagement"])
            known[m] += 1
        channels[q, r["source"]] += 1
        coverage[q].add(m)
        coverage[q, r["source"]].add(m)
        tags = set(re.findall(r"#([^#\s，。！？、]{2,40})", r["text"])[:16])
        if r.get("campaign"):
            tags.add(r["campaign"])
        for tag in tags:
            topics[q, tag] += 1
    if not counts:
        return dict(months=[], platforms=[], topics=[], missing=missing)

    def label(q):
        return f"{q//4} Q{q%4+1}"

    today = datetime.now(timezone(timedelta(hours=8)))
    current = today.year * 4 + (today.month - 1) // 3

    def ready(q):
        return q < current and len(coverage[q]) == 3

    def growth(x, y, q):
        return round((x / y - 1) * 100, 1) if y and ready(q) and ready(q - 4) else None

    end = max(counts)
    months = []
    for m in range(max(min(counts), end - 59), end + 1):
        k = known[m]
        months.append(
            [
                f"{m//12:04}-{m%12+1:02}",
                counts[m] or None,
                sums[m] if k else None,
                k,
                round(sums[m] / k, 1) if k else None,
            ]
        )
    platforms = []
    ranking = []
    totals = Counter()
    for (q, s), v in channels.items():
        totals[q] += v

    def order(q):
        pairs = sorted(
            ((tag, n) for (period, tag), n in topics.items() if period == q),
            key=lambda a: (-a[1], a[0]),
        )
        result = {}
        for i, (tag, n) in enumerate(pairs):
            if not i or n != pairs[i - 1][1]:
                rank = i + 1
            result[tag] = rank
        return result

    first = max(min(totals), end // 3 - 11)
    prev = order(first - 1)
    for q in range(first, end // 3 + 1):
        for (period, s), v in sorted(channels.items()):
            if period == q:
                yoy = (
                    growth(v, channels[q - 4, s], q)
                    if all(len(coverage[t, s]) == 3 for t in [q, q - 4])
                    else None
                )
                platforms.append(
                    [
                        label(q),
                        s,
                        v,
                        round(100 * v / totals[q], 1),
                        yoy,
                        len(coverage[q, s]),
                        ready(q) and len(coverage[q, s]) == 3,
                    ]
                )
        now = order(q)
        for tag, rank in list(now.items())[:15]:
            n = topics[q, tag]
            delta = (
                prev[tag] - rank if tag in prev and ready(q) and ready(q - 1) else None
            )
            ranking.append(
                [
                    label(q),
                    tag,
                    n,
                    rank,
                    delta,
                    growth(n, topics[q - 4, tag], q),
                    topics[q - 4, tag] or None,
                ]
            )
        prev = now
    q = end // 3
    total = totals[q]
    measured = sum(known[i] for i in range(q * 3, q * 3 + 3))
    summary = dict(
        quarter=label(q),
        months=len(coverage[q]),
        total=total,
        measured=measured,
        yoy=growth(total, totals[q - 4], q),
    )
    return dict(
        summary=summary,
        months=months,
        platforms=platforms,
        topics=ranking,
        missing=missing,
    )
