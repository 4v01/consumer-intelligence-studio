"""Versioned project comparisons. Input is one latest observation per logical item."""

from collections import Counter
from datetime import date
from hashlib import sha256
from importlib.util import find_spec
from math import log2
import json
import re

from . import campaign, lens_ml

VERSION = "lens-2"
LABELS = ["-1", "0", "1"]
NAMES = ["负面", "中性", "正面"]


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS lens_run(
      id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES project,
      fingerprint TEXT NOT NULL, version TEXT NOT NULL, scope TEXT NOT NULL,
      split TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
      report TEXT NOT NULL, UNIQUE(project_id,fingerprint));
    CREATE TABLE IF NOT EXISTS lens_input(
      run_id INTEGER REFERENCES lens_run ON DELETE CASCADE, sample_id INTEGER REFERENCES sample,
      review_run INTEGER, manual_version INTEGER, PRIMARY KEY(run_id,sample_id));
    CREATE TABLE IF NOT EXISTS lens_cell(
      run_id INTEGER REFERENCES lens_run ON DELETE CASCADE, period INTEGER, platform TEXT,
      kind TEXT, verdict TEXT, n INTEGER NOT NULL,
      PRIMARY KEY(run_id,period,platform,kind,verdict));
    """)


def divergence(left, right):
    """Per-category contributions to Jensen-Shannon divergence, base 2."""
    a, b = sum(left.values()), sum(right.values())
    if not a or not b:
        return []
    result = []
    for k in sorted(left.keys() | right.keys()):
        x, y = left[k] / a, right[k] / b
        if not x + y:
            continue
        m = (x + y) / 2
        bit = sum(v * log2(v / m) for v in (x, y) if v) / 2
        result.append(
            [
                k,
                left[k],
                right[k],
                round(100 * x, 2),
                round(100 * y, 2),
                round((y - x) * 100, 2),
                bit,
            ]
        )
    return sorted(result, key=lambda r: -r[-1])


def tokens(text):
    import jieba

    text = re.sub(r"https?://\S+|@[^\s]+", " ", text[:2000].lower())
    stop = {
        "这个",
        "那个",
        "真的",
        "还是",
        "可以",
        "一个",
        "就是",
        "没有",
        "自己",
        "不是",
        "什么",
        "感觉",
        "我们",
        "你们",
        "怎么",
        "一下",
        "现在",
        "今天",
        "已经",
        "时候",
        "但是",
        "大家",
        "因为",
        "他们",
        "以及",
        "所以",
        "非常",
        "一直",
        "还有",
        "不要",
        "一下子",
    }
    return [
        w
        for w in jieba.lcut(text)
        if w not in stop and re.fullmatch(r"[a-z\u4e00-\u9fff]{2,18}", w)
    ]


def topics(docs, meta, k):
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.decomposition import LatentDirichletAllocation
    import numpy as np

    if len(docs) < 20:
        return None
    vec = CountVectorizer(analyzer=list, min_df=2, max_df=0.95, max_features=3000)
    try:
        x = vec.fit_transform(docs)
    except ValueError:
        return None
    valid = np.flatnonzero(x.getnnz(axis=1))
    if (
        len(valid) < 20
        or x.shape[1] < 2 * k
        or len(set(tuple(docs[i]) for i in valid)) < k
    ):
        return None
    model = LatentDirichletAllocation(
        n_components=k, random_state=42, max_iter=8, learning_method="batch"
    )
    weights = model.fit_transform(x[valid])
    vocab = vec.get_feature_names_out()
    groups = [[j for j, i in enumerate(valid) if meta[i][0] == t] for t in (0, 1)]
    if not all(groups):
        return None
    rows = []
    for j, component in enumerate(model.components_):
        words = vocab[component.argsort()[::-1][:5]]
        a, b = [float(weights[g, j].mean() * 100) for g in groups]
        rows.append(
            [
                f"T{j+1} " + "/".join(words[:2]),
                " · ".join(words),
                round(a, 2),
                round(b, 2),
                round(b - a, 2),
            ]
        )
    by_label = []
    for label, name in zip(LABELS, NAMES):
        idx = [j for j, i in enumerate(valid) if meta[i][1] == label]
        if idx:
            by_label.append(
                [
                    name,
                    len(idx),
                    *[round(float(v) * 100, 2) for v in weights[idx].mean(axis=0)],
                ]
            )
    return dict(
        rows=rows,
        base=list(map(len, groups)),
        by_label=by_label,
        river=lens_ml.river(meta, valid, weights),
    )


def breakdown(cells):
    """Symmetric rate decomposition on platforms with labels in both periods."""
    totals = Counter()
    negative = Counter()
    for (period, source, _, verdict), n in cells.items():
        if verdict in LABELS:
            totals[period, source] += n
            if verdict == "-1":
                negative[period, source] += n
    shared = sorted(s for i, s in totals if i == 0 and totals[1, s])
    if not 2 <= len(shared) <= 20:
        return []
    base = [sum(totals[i, s] for s in shared) for i in (0, 1)]
    result = []
    for source in shared:
        n, m = [totals[i, source] for i in (0, 1)]
        a, b = n / base[0], m / base[1]
        x, y = negative[0, source] / n, negative[1, source] / m
        result.append(
            [
                source,
                n,
                m,
                round(x * 100, 2),
                round(y * 100, 2),
                round(50 * (a + b) * (y - x), 4),
                round(50 * (x + y) * (b - a), 4),
            ]
        )
    return result


def compare(rows, split, k, project_map=False):
    manual, labels = [], []
    cells = Counter()
    review = Counter()
    docs, meta = [], []
    words = [Counter(), Counter()]
    sources = [Counter(), Counter()]
    verdicts = [Counter(), Counter()]
    for r in rows:
        i = int(r["day"] >= split)
        v = r["verdict"]
        cells[i, r["source"], "评论" if r["comment"] else "主帖", v] += 1
        if r.get("reviewer") and r.get("sentiment_c") in LABELS and v in LABELS:
            review[r["sentiment_c"], v] += 1
        if v == "exclude":
            continue
        sources[i][r["source"]] += 1
        verdicts[i][v] += 1
        docs.append(tokens(r["text"]))
        words[i].update(docs[-1])
        meta.append((i, v, r["day"]))
        if r.get("reviewer") and v in LABELS and docs[-1]:
            manual.append(docs[-1])
            labels.append(v == "-1")
    if not all(sources):
        raise ValueError(
            "前后期都需要至少一条有日期、未排除的记录，请调整切分日或范围。"
        )
    shifts = {}
    for key, pair in (
        ("platform", sources),
        ("terms", words),
        ("labels", [{NAMES[j]: c[v] for j, v in enumerate(LABELS)} for c in verdicts]),
    ):
        d = divergence(*[Counter(c) for c in pair])
        if d:
            top = d[:12]
            shifts[key] = dict(
                bits=round(sum(r[-1] for r in d), 6),
                rows=[r[:-1] + [round(r[-1], 7)] for r in top],
            )
    mix = []
    for i, c in enumerate(verdicts):
        n = sum(c.values())
        known = sum(c[l] for l in LABELS)
        mix.append(
            [
                "前期" if not i else "后期",
                n,
                known,
                *[round(100 * c[l] / n, 2) for l in LABELS],
                round(100 * (n - known) / n, 2),
            ]
        )
    terms = sorted(
        words[0].keys() | words[1].keys(), key=lambda w: (-words[0][w] - words[1][w], w)
    )[:14]
    termset = set(terms)
    pairs = Counter()
    for doc in docs:
        present = termset.intersection(doc)
        pairs.update((a, b) for a in present for b in present)
    association = [
        [
            a,
            b,
            pairs[a, b],
            round(pairs[a, b] / (pairs[a, a] + pairs[b, b] - pairs[a, b]), 3),
        ]
        for a in terms
        for b in terms
    ]
    edits = (
        [
            [a, b, review[x, y]]
            for a, x in zip(NAMES, LABELS)
            for b, y in zip(NAMES, LABELS)
        ]
        if review
        else []
    )
    points, reason = lens_ml.projection(docs, meta) if project_map else ([], "")
    report = dict(
        points=points,
        map_reason=reason,
        project_map=project_map,
        diagnostics=lens_ml.diagnostics(manual, labels),
        manual=len(labels),
        breakdown=breakdown(cells),
        mix=mix,
        shifts=shifts,
        association=association,
        edits=edits,
        topics=topics(docs, meta, k),
    )
    return report, cells


def report(db, req, download):
    scope = req.get("scope", "全部")
    k = req.get("topics", 4)
    if scope not in ("全部", "主帖", "评论") or type(k) is not int or not 2 <= k <= 8:
        raise ValueError("请选择主帖、评论或全部，主题数为 2–8。")
    schema(db)
    if req.get("history") or req.get("restore"):
        sid = int(req["sid"])
        if req.get("history"):
            return list(
                db.execute(
                    """SELECT id,scope,split,created FROM lens_run
                WHERE project_id=(SELECT project_id FROM sample WHERE id=?)
                ORDER BY id DESC LIMIT 30""",
                    (sid,),
                )
            )
        row = db.execute(
            """SELECT id,report FROM lens_run WHERE id=? AND
                project_id=(SELECT project_id FROM sample WHERE id=?)""",
            (int(req["restore"]), sid),
        ).fetchone()
        if not row:
            raise ValueError("当前项目无此研究记录")
        return dict(json.loads(row[1]), run=row[0])
    # Freeze source rows and review pointers together; train outside the read transaction.
    with db:
        db.execute("BEGIN")
        project, records = campaign.project_data(db, int(req["sid"]), download)
        inputs = list(
            db.execute(
                """WITH versions AS (
        SELECT s.id,coalesce(max(e.id),0) AS run FROM sample s LEFT JOIN external_review e
        ON s.id=e.sample_id WHERE s.project_id=? GROUP BY s.id)
        SELECT v.id,v.run,coalesce(max(h.id),0) FROM versions v LEFT JOIN human_review h
        ON v.id=h.sample_id AND h.run=v.run GROUP BY v.id,v.run ORDER BY v.id""",
                (project,),
            )
        )
    pool = [
        r
        for r in records
        if not r["official"] and (scope == "全部" or (scope == "评论") == r["comment"])
    ]
    rows = sorted((r for r in pool if r["day"]), key=lambda r: (r["day"], r["id"]))
    if not rows or rows[0]["day"] == rows[-1]["day"]:
        raise ValueError("本范围至少需要两个不同的发布日期。")
    if len(rows) > 20000:
        raise ValueError(
            "当前本地主题模型支持两万条记录，请按主帖、评论或项目分开分析。"
        )
    lo, hi = rows[0]["day"], rows[-1]["day"]
    split = (
        date.fromisoformat(req["split"])
        if req.get("split")
        else date.fromordinal((lo.toordinal() + hi.toordinal() + 1) // 2)
    )
    project_map = req.get("project_map") is True
    h = sha256()
    h.update(
        json.dumps(
            [
                VERSION,
                project_map,
                project_map and find_spec("umap") is not None,
                scope,
                k,
                str(split),
                inputs,
                len(pool),
            ]
        ).encode()
    )
    for r in rows:
        h.update(
            json.dumps(
                [
                    str(r["day"]),
                    r["id"],
                    r["comment"],
                    r["source"],
                    r["text"],
                    r["verdict"],
                    r.get("sentiment_c"),
                    bool(r.get("reviewer")),
                ],
                ensure_ascii=False,
            ).encode()
        )
    key = (project, h.hexdigest())

    def cached():
        hit = db.execute(
            "SELECT id,report FROM lens_run WHERE project_id=? AND fingerprint=?", key
        ).fetchone()
        if hit:
            return dict(json.loads(hit[1]), run=hit[0])

    hit = cached()
    if hit:
        return hit
    result, cells = compare(rows, split, k, project_map)
    result.update(
        start=str(lo),
        end=str(hi),
        split=str(split),
        scope=scope,
        missing=len(pool) - len(rows),
        excluded=sum(r["verdict"] == "exclude" for r in rows),
        k=k,
    )
    with db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO lens_run(project_id,fingerprint,version,scope,split,report) VALUES(?,?,?,?,?,?)",
            (*key, VERSION, scope, str(split), json.dumps(result, ensure_ascii=False)),
        )
        if not cursor.rowcount:
            return cached()
        rid = cursor.lastrowid
        db.executemany(
            "INSERT INTO lens_input VALUES(?,?,?,?)", ((rid, *r) for r in inputs)
        )
        db.executemany(
            "INSERT INTO lens_cell VALUES(?,?,?,?,?,?)",
            ((rid, *r, n) for r, n in cells.items()),
        )
    return dict(result, run=rid)
