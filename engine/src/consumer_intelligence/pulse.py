"""Observed comment cohorts. Absence is never a deletion."""

from datetime import datetime, timezone
from collections import defaultdict
import re, unicodedata
from .intake import identity
from .coverage import ALIASES
from .comment_study import study


def bind(db, project, cid, time, row, origin):
    likes = row.get("likes")
    if likes is not None and (type(likes) != int or not 0 <= likes <= 9007199254740991):
        raise ValueError("点赞数须为非负整数或 null")
    key = (project, cid, time)
    db.execute(
        "INSERT OR IGNORE INTO pulse_member(project,comment_id,captured,likes,origin) VALUES(?,?,?,?,?)",
        (*key, likes, origin),
    )
    if (
        db.execute(
            "SELECT likes FROM pulse_member WHERE project=? AND comment_id=? AND captured=?",
            key,
        ).fetchone()[0]
        != likes
    ):
        raise ValueError("同一采集时点点赞数冲突")


def convert(job, obj):
    """Optional adapter for an authorized paginated JSON response (one page per snapshot)."""
    if job.get("adapter") != "xhs-comments":
        return obj
    url = job["post_url"]
    source, root, _ = identity(url)
    if obj.get("code") == 3:
        raise ValueError("crawler-no-account")
    if source != "小红书" or obj.get("code") != 0:
        raise ValueError("response")
    data = obj["data"]
    if isinstance(data, dict) and "data" in data:
        data = data["data"]
    rows = []

    def append(c, parent=""):
        if str(c["note_id"]) != root[5:]:
            raise ValueError("wrong post")
        stamp = c.get("create_time")
        likes = c.get("like_count")
        rows.append(
            dict(
                comment_id=str(c["id"]),
                content=c["content"],
                parent=parent,
                likes=(
                    int(likes)
                    if str(likes).isascii() and str(likes).isdecimal()
                    else None
                ),
                published=(
                    datetime.fromtimestamp(
                        stamp / (1000 if stamp > 10**11 else 1), timezone.utc
                    ).isoformat()
                    if stamp
                    else ""
                ),
            )
        )

    for c in data["comments"]:
        append(c)
        for child in c.get("sub_comments") or []:
            append(child, str(c["id"]))
    return dict(
        schema="studio.comments.1",
        url=url,
        captured_at=datetime.now(timezone.utc).isoformat(),
        rows=rows,
    )


def audit(db, project):
    matches = defaultdict(list)
    entities = defaultdict(list)
    anomalies = []
    count = 0
    for (
        platform,
        key,
        title,
        text,
        first,
        last,
        n,
        versions,
        dates,
        missing,
    ) in db.execute(
        """
    WITH obs AS (SELECT p.name AS platform,i.id AS item,i.external_id,r.headline,r.content,b.id AS batch,r.id AS revision,o.published,
    row_number() OVER(PARTITION BY i.id ORDER BY b.id DESC,r.id DESC) AS pos
    FROM project j JOIN sample b ON b.project_id=j.id JOIN observation o ON o.sample_id=b.id
    JOIN revision r ON r.id=o.revision_id JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id
    WHERE j.name=?)
    SELECT platform,external_id,max(CASE WHEN pos=1 THEN headline END),max(CASE WHEN pos=1 THEN content END),min(batch),max(batch),count(*),count(distinct revision),count(distinct nullif(published,'')),sum(coalesce(published,'')='')
    FROM obs GROUP BY item ORDER BY max(batch) DESC,item""",
        (project,),
    ):
        count += 1
        canonical = ALIASES.get(platform.casefold(), platform)
        entities[canonical, key.removeprefix("post:")].append(
            f"{platform} {key} #{last}"
        )
        norm = re.sub(
            r"[\W_]+", "", unicodedata.normalize("NFKC", text or title or "").casefold()
        )
        if len(norm) >= 12:
            matches[norm].append([platform, key, last])
        if dates > 1 or missing or versions > 1:
            anomalies.append([platform, key, first, last, n, versions, dates, missing])
    dupes = [
        [k[:60], len(v), " / ".join(f"{s} {i} #{b}" for s, i, b in v[:6])]
        for k, v in matches.items()
        if len({ALIASES.get(s.casefold(), s) for s, *_ in v}) > 1
    ]
    aliases = [[s, k, " / ".join(v)] for (s, k), v in entities.items() if len(v) > 1]
    lifecycle = list(
        db.execute(
            """SELECT p.name,i.external_id,min(m.captured),max(m.captured),count(distinct m.captured),count(*),cast(julianday('now','+8 hours')-julianday(substr(max(m.captured),1,19)) as integer)
      FROM pulse_member m JOIN comment c ON c.id=m.comment_id JOIN item i ON i.id=c.item_id
      JOIN platform p ON p.id=i.platform_id WHERE project=? GROUP BY i.id ORDER BY max(m.captured) LIMIT 100""",
            (project,),
        )
    )
    return dict(
        aliases=aliases[:50],
        lifecycle=lifecycle,
        count=count,
        duplicates=len(dupes),
        groups=dupes[:50],
        issues=len(anomalies),
        review=anomalies[:100],
    )


def compare(db, req):
    project = req.get("project", "")
    if req.get("audit"):
        return audit(db, project)
    source, root, _ = identity(req["url"])
    if "label" in req:
        label = req["label"]
        if label not in ("", "1", "0", "-1"):
            raise ValueError("情感值错误")
        if req["time"] != req.get("b"):
            raise ValueError("请选择终点再标注")
        with db:
            cur = db.execute(
                """UPDATE pulse_member SET verdict=? WHERE project=? AND captured=? AND comment_id IN (
              SELECT c.id FROM comment c JOIN item i ON i.id=c.item_id JOIN platform p ON p.id=i.platform_id
              WHERE p.name=? AND i.external_id=? AND c.external_id=?)""",
                (
                    None if not label else int(label),
                    project,
                    req["time"],
                    source,
                    root,
                    req["cid"],
                ),
            )
            if not cur.rowcount:
                raise ValueError("该快照无法标注")
            db.execute(
                "INSERT INTO pulse_review(project,platform,root,cid,captured,label) VALUES(?,?,?,?,?,?)",
                (project, source, root, req["cid"], req["time"], label),
            )
    groups = defaultdict(dict)
    for time, key, text, label, likes, origin in db.execute(
        """
    SELECT s.captured,c.external_id,s.content,coalesce(m.verdict,s.sentiment),m.likes,coalesce(m.origin,'旧库')
    FROM platform p JOIN item i ON i.platform_id=p.id JOIN comment c ON c.item_id=i.id JOIN comment_snapshot s ON s.comment_id=c.id
    LEFT JOIN pulse_member m ON m.comment_id=c.id AND m.captured=s.captured
    WHERE p.name=? AND i.external_id=? AND coalesce(m.project,'')=? ORDER BY s.captured,c.external_id""",
        (source, root, project),
    ):
        groups[time][key] = (text, label, likes, origin)
    history = []
    prev = {}
    for t, rows in groups.items():
        labels = [v[1] for v in rows.values() if v[1] is not None]
        pos, neg = labels.count(1), labels.count(-1)
        history.append(
            [
                t,
                len(rows),
                len(rows.keys() & prev.keys()) if prev else None,
                sum(v[2] is not None for v in rows.values()),
                len(labels),
                pos,
                neg,
                round((pos - neg) * 100 / len(labels), 1) if labels else None,
                next(iter(rows.values()))[3],
            ]
        )
        prev = rows
    times = list(groups)
    if not times:
        return dict(history=[], changes=[])
    a = req.get("a") or times[0]
    b = req.get("b") or times[-1]
    if a not in groups or b not in groups or a > b:
        raise ValueError("请选择有效的起止快照")

    def ranks(rows):
        values = sorted({v[2] for v in rows.values() if v[2] is not None}, reverse=True)
        rank = {n: i + 1 for i, n in enumerate(values)}
        return {k: rank.get(v[2]) for k, v in rows.items()}

    old, new = groups[a], groups[b]
    r1, r2 = ranks(old), ranks(new)
    changes = []
    for k in sorted(old.keys() | new.keys(), key=lambda k: (r2.get(k) or 1e9, k)):
        x, y = old.get(k), new.get(k)
        same = x and y
        delta = y[2] - x[2] if same and None not in (x[2], y[2]) else None
        changes.append(
            [
                k,
                (
                    "仅后次可见"
                    if not x
                    else (
                        "本次未见"
                        if not y
                        else "正文变化" if x[0] != y[0] else "两次可见"
                    )
                ),
                r1.get(k),
                r2.get(k),
                x and x[2],
                y and y[2],
                delta,
                x and x[1],
                y and y[1],
                (y or x)[0][:180],
            ]
        )
    shared = [
        k
        for k in old.keys() & new.keys()
        if old[k][1] is not None and new[k][1] is not None
    ]

    def cohort(rows, keys):
        values = [rows[k][1] for k in keys if rows[k][1] is not None]
        return [
            len(values),
            round(100 * sum(values) / len(values), 1) if values else None,
        ]

    def top(rows, ranks):
        return cohort(rows, [k for k, n in ranks.items() if n and n <= 5])

    from .fieldwork import stamp

    event = stamp(req["event"]) if req.get("event") else ""
    return dict(
        study=study(groups, a, b, ranks, event, req.get("omit", "")),
        history=history,
        changes=changes,
        a=a,
        b=b,
        paired=[cohort(old, shared), cohort(new, shared)],
        leaders=[top(old, r1), top(new, r2)],
    )
