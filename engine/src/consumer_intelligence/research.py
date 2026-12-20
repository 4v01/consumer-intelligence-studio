"""Project-level post deduplication, comment discovery and source sensitivity."""

from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
import re
import unicodedata
import sqlite3

from . import intake, fieldwork

try:
    from studio_similarity import match_posts as native_match
except ImportError:
    native_match = None


def norm(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def python_match(posts, group_limit=80, pair_limit=80000):
    # Block on rare four-character sequences and exact asset IDs. Bound dense campaigns.
    groups = defaultdict(list)
    grams = []
    for i, (text, asset) in enumerate(posts):
        tokens = (
            {text[j : j + 4] for j in range(len(text) - 3)}
            if len(text) >= 16
            else set()
        )
        grams.append(tokens)
        for word in sorted(tokens):
            groups["t" + word].append(i)
        if asset:
            groups["a" + asset].append(i)
        if tokens:
            groups["e" + text].append(i)
    candidates = set()
    capped = False
    for key, ids in sorted(groups.items(), key=lambda pair: pair[0][0]):
        if len(ids) < 2:
            continue
        if key.startswith("t") and len(ids) > group_limit:
            capped = True
            continue
        if len(ids) > group_limit:
            capped = True
        for pair in combinations(ids[:group_limit], 2):
            candidates.add(pair)
            if len(candidates) >= pair_limit:
                break
        if len(candidates) >= pair_limit:
            capped = True
            break
    matches = []
    for i, j in sorted(candidates):
        shared = len(grams[i] & grams[j])
        score = shared / max(1, len(grams[i]) + len(grams[j]) - shared)
        asset = bool(posts[i][1] and posts[i][1] == posts[j][1])
        if score >= 0.72 or asset:
            matches.append((i, j, score if grams[i] and grams[j] else None, asset))
    return matches, capped


def compare_posts(rows, limits=(80, 80000)):
    posts = [
        (
            (norm(re.sub(r"#[^#\s]+", "", r["text"]))[:2000], r.get("asset_key") or "")
            if r.get("author_key")
            else ("", "")
        )
        for r in rows
    ]
    matches, capped = (
        native_match(posts)
        if native_match and limits == (80, 80000)
        else python_match(posts, *limits)
    )
    pairs = []
    repeated = defaultdict(set)
    for i, j, score, asset in matches:
        a, b = rows[i], rows[j]
        if a["author_key"] == b["author_key"]:
            repeated[a["author_key"]].update([i, j])
            continue
        delta = abs((a["day"] - b["day"]).days) if a["day"] and b["day"] else None
        pairs.append(
            [
                a["id"],
                b["id"],
                round(score * 100, 1) if score is not None else None,
                asset,
                delta,
            ]
        )
    pairs.sort(key=lambda p: (p[4] is None or p[4] > 2, not p[3], -(p[2] or 0)))
    return pairs, repeated, capped


def terms_for(terms):
    if not isinstance(terms, list):
        raise ValueError("品牌别名格式错误")
    words = {norm(x) for x in terms if isinstance(x, str)} - {""}
    if not words or len(words) > 12 or max(map(len, words)) > 60:
        raise ValueError("请提供 1 到 12 个品牌别名，每个最多 60 字")

    return words


def analyze(rows, comments, terms, *, count=None, limits=(80, 80000)):
    words = terms_for(terms)

    def hits(text):
        value = norm(text)
        return any(w in value for w in words)

    by_id = {r["id"]: r for r in rows}
    brand = set()
    authors = defaultdict(list)
    for r in rows:
        r["text"] = "\n".join([r["headline"], r["content"]])
        r["day"] = date.fromisoformat(r["pub_time"][:10]) if r["pub_time"] else None
        if hits(r["text"]):
            brand.add(r["id"])
        if r.get("author_key"):
            authors[r["author_key"]].append(r)
    extra = set()
    unknown = set()
    details = []
    total = matched = 0
    for pid, cid, text in comments:
        total += 1
        if not hits(text):
            continue
        matched += 1
        row = by_id.get(pid, {})
        if (
            not row.get("text", "").strip()
            or not norm(re.sub(r"#[^#\s]+", "", row["text"]))
            and pid not in brand
        ):
            unknown.add(pid)
            channel = "主帖待核"
        elif pid in brand:
            channel = "主帖也命中"
        else:
            extra.add(pid)
            channel = "仅评论命中"
        if len(details) < 200:
            details.append([channel, row.get("search_seed", ""), pid, cid, text[:300]])
    pairs, repeats, capped = compare_posts(rows, limits)
    history = []
    for key, posts in authors.items():
        dates = sorted(p["day"] for p in posts if p["day"])
        # Observed span only; a single date does not establish a posting interval.
        rate = (
            round(7 * len(dates) / ((dates[-1] - dates[0]).days + 1), 2)
            if dates and dates[-1] > dates[0]
            else None
        )
        history.append(
            [
                key[:12],
                len(posts),
                sum(r["id"] in brand for r in posts),
                len(dates),
                rate,
                len(repeats[key]),
                sum(
                    bool(r.get("source_hold")) and r.get("source_signal") != "信息不足"
                    for r in posts
                ),
            ]
        )
    history.sort(key=lambda x: -x[1])
    dates = defaultdict(list)
    for r in rows:
        if r["id"] in brand and r["day"] and r.get("author_key"):
            dates[r["day"]].append(r)
    bursts = []
    for day, posts in dates.items():
        distinct = len({r["author_key"] for r in posts})
        if distinct > 1:
            bursts.append(
                [
                    day.isoformat(),
                    distinct,
                    len(posts),
                    sum(bool(r.get("source_hold")) for r in posts),
                ]
            )
    bursts.sort(key=lambda b: (b[1], b[0]), reverse=True)
    scenarios = [Counter() for _ in range(4)]
    for row in rows:
        if row["id"] not in brand:
            continue
        # Keep original/model labels as an explicitly unfiltered baseline.
        label = row["sentiment_c"]
        scenarios[0][label] += 1
        if row["verdict"] not in ("exclude", "pending"):
            scenarios[3][row["verdict"]] += 1
        if row.get("auto_isolate"):
            continue
        scenarios[1][label] += 1
        if row.get("source_hold") and row.get("source_signal") != "信息不足":
            continue
        scenarios[2][label] += 1

    def stats(counts):
        return [sum(counts.values()), counts["1"], counts["0"], counts["-1"]]

    return dict(
        works=len(rows),
        direct=len(brand),
        comments=total if count is None else count,
        bursts=bursts[:200],
        hits=matched,
        extra=len(extra),
        unknown=len(unknown),
        examples=details,
        accounts=history[:200],
        account_count=len(history),
        linked=sum(map(len, authors.values())),
        pairs=pairs[:200],
        pair_count=len(pairs),
        capped=capped,
        scenarios=list(map(stats, scenarios)),
        dated=sum(bool(r["day"]) for r in rows),
        assets=sum(bool(r.get("asset_key")) for r in rows),
    )


def capture_order(row):
    """Compare instants in China time, falling back to observation for old imports."""
    for field in ("detail_at", "observed_at"):
        try:
            return fieldwork.stamp(row.get(field))
        except (ValueError, OverflowError):
            continue
    return ""


def project_rows(db, sid, download):
    info = db.execute("SELECT project_id FROM sample WHERE id=?", (sid,)).fetchone()
    if not info:
        raise ValueError("请选择已有批次")
    project = info[0]
    latest = {}
    for sample, run in db.execute(
        """SELECT s.id,coalesce(max(e.id),0) FROM sample s
          LEFT JOIN external_review e ON e.sample_id=s.id WHERE s.project_id=? GROUP BY s.id ORDER BY s.id""",
        (project,),
    ):
        data = download(db, sample, "frame", run)
        for r in intake.apply(db, sample, run, data)["rows"]:
            pid = r["source"] + "/" + r["external_id"]
            r["id"] = pid
            stamp = capture_order(r)
            old = latest.get(pid)
            if old and stamp < old["stamp"]:
                continue
            r["stamp"] = stamp
            latest[pid] = r

    return project, latest


def split_rows(latest):
    posts = []
    external = {}
    for r in latest.values():
        if r.get("record_kind") == "评论":
            external[r["source"] + "/" + r["root_id"], r["comment_id"]] = (
                r.get("parent_id", ""),
                r["content"] or r["headline"],
                r.get("campaign", ""),
            )
        else:
            posts.append(r)
    return posts, external


def report(db, request, download):
    limits = (
        int(request.get("group_limit", 80)),
        int(request.get("pair_limit", 80000)),
    )
    if not 2 <= limits[0] <= 500 or not 1 <= limits[1] <= 500000:
        raise ValueError("分组上限 2–500，候选对上限 1–500000")
    words = terms_for(request["terms"])
    project, latest = project_rows(db, int(request["sid"]), download)
    posts, external = split_rows(latest)
    scope = """WITH scope AS (
      SELECT DISTINCT r.item_id FROM sample s JOIN observation o ON o.sample_id=s.id
      JOIN revision r ON r.id=o.revision_id WHERE s.project_id=?
      UNION SELECT h.item_id FROM capture_history h JOIN project p ON p.name=h.project WHERE p.id=?)
    """
    join = """ FROM scope a JOIN item i ON i.id=a.item_id JOIN platform p ON p.id=i.platform_id
      JOIN comment c ON c.item_id=i.id """
    params = (project, project)
    count = None
    clause = ""
    if not external and min(map(len, words)) >= 3 and index_ready(db):
        count = db.execute(scope + "SELECT count(*)" + join, params).fetchone()[0]
        clause = " AND c.id IN (SELECT rowid FROM comment_search WHERE comment_search MATCH ?)"
        params += (" OR ".join('"' + w + '"' for w in words),)
    comments = db.execute(
        scope + "SELECT p.name||'/'||i.external_id,c.external_id,s.content" + join + """
      JOIN comment_latest l ON l.comment_id=c.id JOIN comment_snapshot s ON s.comment_id=c.id AND s.captured=l.captured WHERE 1
      """ + clause + " ORDER BY c.id",
        params,
    )
    if external:
        merged = {(pid, cid): text for pid, cid, text in comments}
        merged.update({key: v[1] for key, v in external.items()})
        comments = [(pid, cid, text) for (pid, cid), text in merged.items()]
    result = analyze(posts, comments, request["terms"], count=count, limits=limits)
    result["limits"] = limits
    result["indexed"] = count is not None
    return result


def index_ready(db):
    return (
        db.execute("SELECT 1 FROM sqlite_master WHERE name='search_dirty'").fetchone()
        is not None
        and not db.execute("SELECT 1 FROM search_dirty LIMIT 1").fetchone()
    )


def sync_index(db):
    """Lazy FTS index over only the newest snapshot of each comment."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='comment_search'"
        ).fetchone():
            try:
                db.execute(
                    "CREATE VIRTUAL TABLE comment_search USING fts5(body, tokenize='trigram case_sensitive 1')"
                )
            except sqlite3.OperationalError as exc:
                if "tokenizer" in str(exc) or "no such module" in str(exc):
                    return False
                raise
            db.execute("CREATE TABLE search_dirty(id INTEGER PRIMARY KEY)")
            db.execute("INSERT INTO search_dirty SELECT id FROM comment")
            db.execute("""CREATE TRIGGER dirty_comment AFTER INSERT ON comment_snapshot
               BEGIN INSERT OR IGNORE INTO search_dirty VALUES(NEW.comment_id); END""")
        from hashlib import sha256

        db.execute(
            "CREATE TABLE IF NOT EXISTS comment_text_hash(id INTEGER PRIMARY KEY,hash BLOB)"
        )
        rows = db.execute("""SELECT d.id,s.content,h.hash FROM search_dirty d
        JOIN comment_latest l ON l.comment_id=d.id JOIN comment_snapshot s ON s.comment_id=d.id AND s.captured=l.captured
        LEFT JOIN comment_text_hash h ON h.id=d.id""")
        while batch := rows.fetchmany(5000):
            changed = []
            for cid, text, old in batch:
                body = norm(text)
                h = sha256(body.encode()).digest()
                if h != old:
                    changed.append((cid, body, h))
            db.executemany(
                "INSERT OR REPLACE INTO comment_search(rowid,body) VALUES(?,?)",
                ((i, b) for i, b, _ in changed),
            )
            db.executemany(
                "INSERT OR REPLACE INTO comment_text_hash VALUES(?,?)",
                ((i, h) for i, _, h in changed),
            )
        db.execute("DELETE FROM search_dirty")
    return True
