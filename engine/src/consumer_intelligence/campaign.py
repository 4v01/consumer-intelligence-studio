"""Local, project-scoped campaign analysis. No network access."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json, re
from . import research

CN = timezone(timedelta(hours=8))
OFFICIAL = {"公众号", "微信公众号", "微信公众平台"}


def local(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t.astimezone(CN) if t.tzinfo else t.replace(tzinfo=CN)


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS campaign_event(
      id INTEGER PRIMARY KEY, project INTEGER REFERENCES project, spec TEXT NOT NULL,
      created TEXT NOT NULL, outcome INTEGER, evidence TEXT, settled TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS campaign_label(
      project INTEGER REFERENCES project, target TEXT, kind TEXT, note TEXT,
      PRIMARY KEY(project,target))""")


def project_data(db, sid, download):
    project, rows = research.project_rows(db, sid, download)
    indexed = {
        (r["source"] + "/" + r["root_id"], r["comment_id"])
        for r in rows.values()
        if r.get("record_kind") == "评论"
    }
    result = list(rows.values())
    for pid, cid, time, text, score in db.execute(
        """SELECT DISTINCT p.name||'/'||i.external_id,c.external_id,c.published,s.content,s.sentiment
       FROM sample b JOIN observation o ON o.sample_id=b.id JOIN revision r ON r.id=o.revision_id
       JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id JOIN comment c ON c.item_id=i.id
       JOIN comment_snapshot s ON s.comment_id=c.id WHERE b.project_id=? AND
       s.captured=(SELECT max(captured) FROM comment_snapshot WHERE comment_id=c.id)""",
        (project,),
    ):
        if (pid, cid) not in indexed:
            result.append(
                dict(
                    id=pid + "/评论/" + cid,
                    record_kind="评论",
                    content=text,
                    headline="",
                    pub_time=time,
                    source=pid.split("/")[0],
                    verdict=str(score),
                )
            )
    for r in result:
        r["text"] = (r["headline"] + " " + r["content"]).strip()
        r["day"] = local(r["pub_time"]).date() if r["pub_time"] else None
        r["comment"] = r.get("record_kind") == "评论"
        r["official"] = not r["comment"] and r["source"] in OFFICIAL
    return project, result


def learned(rows, labels):
    """Fit on explicit post labels only, predict unseen texts, never override human decisions."""
    train = [r for r in rows if "p:" + r["id"] in labels and r["text"]]
    y = [int(labels["p:" + r["id"]] == "营销") for r in train]
    if min(y.count(0), y.count(1)) < 5:
        return {}, len(y)
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    vector = TfidfVectorizer(
        analyzer="char", ngram_range=(1, 4), max_features=30000, sublinear_tf=True
    )
    matrix = vector.fit_transform([r["text"][:1200] for r in train])
    model = LogisticRegression(class_weight="balanced").fit(matrix, y)
    names = vector.get_feature_names_out()
    scores = {}
    for i in range(0, len(rows), 512):
        batch = rows[i : i + 512]
        x = vector.transform([r["text"][:1200] for r in batch])
        for j, (r, score, n) in enumerate(
            zip(batch, model.predict_proba(x)[:, 1], x.getnnz(axis=1))
        ):
            if n and "p:" + r["id"] not in labels:
                scores[r["id"]] = round(float(score), 3)
                if score >= 0.7:
                    start, end = x.indptr[j : j + 2]
                    idx = x.indices[start:end]
                    weights = model.coef_[0, idx] * x.data[start:end]
                    terms = []
                    for pos in weights.argsort()[::-1]:
                        word = names[idx[pos]]
                        if weights[pos] <= 0 or len(terms) == 3:
                            break
                        if len(word) >= 2 and all(
                            word not in t and t not in word for t in terms
                        ):
                            terms.append(word)
                    r["features"] = "、".join(terms)
    return scores, len(y)


def classify(rows, labels):
    scores, n = learned(rows, labels)
    pairs, repeated, capped = research.compare_posts(
        [r for r in rows if not r["comment"]]
    )
    sync = set()
    for a, b, sim, asset, diff in pairs:
        if diff is not None and diff <= 2:
            sync.update((a, b))
    for r in rows:
        key = r["id"]
        author = r.get("author_key", "")
        explicit = labels.get("p:" + key)
        signals = []
        if r.get("source_hold") and r.get("source_signal") not in (
            "信息不足",
            "活动话题",
        ):
            signals.append(r["source_signal"])
        if key in sync:
            signals.append("跨账号同期相似物料")
        if len(repeated.get(author, ())) >= 3:
            signals.append("账号重复推介")
        if scores.get(key, 0) >= 0.7:
            signals.append("模型偏营销 " + r.get("features", ""))
        if r.get("auto_isolate"):
            signals.append("账号初筛")
        state = explicit or (
            "名单"
            if author and "a:" + author in labels
            else "疑似" if signals else "其余"
        )
        if r.get("verdict") == "exclude" and (r.get("reviewer") or not explicit):
            signals.append("原复核已排除")
            state = "排除"
        r.update(state=state, why=" · ".join(signals), score=scores.get(key))
    return dict(trained=n, scored=len(scores), capped=capped)


def study(rows, spec):
    anchor = local(spec["time"]).date()
    window = spec["days"]
    terms = [research.norm(spec[k]) for k in ("brand", "control")]
    history = defaultdict(lambda: [0, 0])
    timeline = {d: [0] * 5 for d in range(-window, window)}
    counts = Counter()
    topics = defaultdict(lambda: [0, 0, set(), set()])
    queue = []
    channels = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    flows = Counter()
    sources = Counter()
    daily = {d: [0] * 4 for d in timeline}
    sentiment = [[0] * 4 for _ in range(2)]
    for r in rows:
        if r["official"]:
            continue
        if not r["day"]:
            counts["missing"] += 1
            continue
        d = (r["day"] - anchor).days
        if not -max(window, 28) <= d < window:
            continue
        # Match each field independently so a match cannot straddle a field boundary.
        fields = [
            research.norm(r.get(k, "")) for k in ("headline", "content", "campaign")
        ]
        match = any(terms[0] in value for value in fields)
        if -28 <= d < 0:
            history[d][0] += 1
            history[d][1] += int(match)
        if d not in timeline:
            continue
        line = timeline[d]
        line[0] += 1
        if terms[1] and any(terms[1] in val for val in fields):
            line[4] += 1
        if not match:
            continue
        line[1] += 1
        seed = r.get("search_seed", "")
        method = r.get("collection_method") or (
            "账号"
            if re.fullmatch(r"博主 \d+", seed)
            else "关键词" if seed else "未标注"
        )
        sources[
            (method, r.get("account_type") or "未标注", r.get("ocr_type") or "未标注")
        ] += 1
        counts[r["state"]] += 1
        queue.append(r)
        after = int(d >= 0)
        kind = "评论" if r["comment"] else "主帖"
        source = r.get("source") or "未知平台"
        group = (
            "已排除"
            if r["state"] in ("名单", "营销", "排除")
            else "待核营销" if r["state"] == "疑似" else "严格样本"
        )
        flows[(kind, group)] += 1
        channels[source][after] += 1
        if r["state"] in ("名单", "营销", "排除"):
            continue
        line[2] += 1
        if r["state"] == "疑似":
            continue
        line[3] += 1
        channels[source][after + 2] += 1
        if after:
            channels[source][4] += int(r["comment"])
            channels[source][5] += int(r.get("verdict") == "-1")
        sentiment[after][{"1": 0, "0": 1, "-1": 2}.get(r.get("verdict"), 3)] += 1
        daily[d][{"1": 0, "0": 1, "-1": 2}.get(r.get("verdict"), 3)] += 1
        phase = "after" if d >= 0 else "before"
        counts[phase + "评论" if r["comment"] else phase + "主帖"] += 1
        if r.get("verdict") in ("-1", "0", "1"):
            counts[phase + "已判"] += 1
            counts[phase + "负面"] += int(r["verdict"] == "-1")
        tags = set(re.findall(r"#([^#\s，。！？、]{2,40})", r["text"])[:16])
        if r.get("campaign"):
            tags.add(r["campaign"])
        author = r.get("author_key")
        if author:
            tags.add("账号/" + r["source"] + "/" + author)
        for tag in tags:
            hit = topics[tag]
            hit[int(d >= 0)] += 1
            if d >= 0:
                if author:
                    hit[2].add(author)
                hit[3].add(r["source"])
    rank = sorted(
        (
            [k, a, b, len(auth), len(platform), b - a]
            for k, (a, b, auth, platform) in topics.items()
            if b > a
        ),
        key=lambda x: (-x[5], -x[3], -x[4], x[0]),
    )
    queue.sort(
        key=lambda r: (
            r["state"] != "疑似",
            -(r["score"] or 0),
            -r["day"].toordinal(),
            r["id"],
        )
    )
    # Estimate the expected count at the observed sample size, matching weekday.
    # Never treat an unobserved historical day as zero mentions.
    baseline = []
    for d in range(window):
        days = [(n, k) for day, (n, k) in history.items() if (d - day) % 7 == 0]
        size, observed = timeline[d][:2]
        expected = excess = None
        if len(days) >= 3 and size:
            expected = round(size * sum(k / n for n, k in days) / len(days), 2)
            excess = round(observed - expected, 2)
        baseline.append([d, len(days), size, observed, expected, excess])
    return dict(
        channels=[
            [key, *counts]
            for key, counts in sorted(
                channels.items(), key=lambda item: -sum(item[1][:2])
            )
        ],
        daily=[[k, *v] for k, v in daily.items()],
        sources=[[*key, v] for key, v in sources.most_common()],
        flows=[[*key, v] for key, v in sorted(flows.items())],
        sentiment=sentiment,
        baseline=baseline,
        timeline=[[d, *v] for d, v in timeline.items()],
        counts=dict(counts),
        rank=rank[:20],
        total=len(queue),
        queue=queue,
    )


def handle(db, req, download):
    from . import tracker

    project, rows = project_data(db, int(req["sid"]), download)
    action = req.get("action")
    now = datetime.now(CN)
    eid = int(req.get("eid") or 0)
    if action == "add":
        spec = {
            k: str(req.get(k, "")).strip()[:500]
            for k in (
                "title",
                "time",
                "brand",
                "control",
                "source",
                "question",
                "deadline",
            )
        }
        spec["days"] = int(req["days"])
        if (
            not spec["title"]
            or not research.norm(spec["brand"])
            or not spec["source"]
            or not 1 <= spec["days"] <= 90
        ):
            raise ValueError("请填写名称、有效目标词和来源，窗口为 1–90 天")
        local(spec["time"])
        if spec["question"]:
            prob = float(req["prob"])
            if not 0 <= prob <= 100 or local(spec["deadline"]) <= now:
                raise ValueError("预期需填写未来截止时间和 0–100 的概率")
            spec["prob"] = prob / 100
        with db:
            eid = db.execute(
                "INSERT INTO campaign_event(project,spec,created) VALUES(?,?,?)",
                (project, json.dumps(spec), now.isoformat()),
            ).lastrowid
    events = []
    for i, s, t, y, note in db.execute(
        "SELECT id,spec,created,outcome,evidence FROM campaign_event WHERE project=? ORDER BY id DESC",
        (project,),
    ):
        e = json.loads(s)
        e.update(id=i, created=t, outcome=y, evidence=note)
        events.append(e)
    if not eid and events:
        eid = events[0]["id"]
    event = next((e for e in events if e["id"] == eid), None)
    if eid and not event:
        raise ValueError("事件与项目不匹配")
    if action == "settle":
        note = req["note"].strip()
        y = int(req["outcome"])
        if (
            not event
            or not event["question"]
            or local(event["deadline"]) > now
            or y not in (0, 1)
            or not note
        ):
            raise ValueError("请在到期后填写结果与核验依据")
        with db:
            if not db.execute(
                "UPDATE campaign_event SET outcome=?,evidence=?,settled=? WHERE id=? AND outcome IS NULL",
                (y, note[:500], now.isoformat(), eid),
            ).rowcount:
                raise ValueError("该预测已结算")
        event.update(outcome=y, evidence=note[:500])
    if action == "label":
        kind = req["kind"]
        target = req["target"]
        if kind:
            valid = {("p:" + r["id"]) for r in rows}
            valid.update("a:" + r["author_key"] for r in rows if r.get("author_key"))
            if (
                target not in valid
                or kind not in ("营销", "自然")
                or target.startswith("a:")
                and kind != "营销"
                or not req["note"].strip()
            ):
                raise ValueError("请核实标记对象并填写依据")
        with db:
            if kind:
                db.execute(
                    "INSERT OR REPLACE INTO campaign_label VALUES(?,?,?,?)",
                    (project, target, kind, req["note"].strip()[:300]),
                )
            else:
                db.execute(
                    "DELETE FROM campaign_label WHERE project=? AND target=?",
                    (project, target),
                )
    saved = list(
        db.execute(
            "SELECT target,kind,note FROM campaign_label WHERE project=?", (project,)
        )
    )
    anchors = [
        [local(r["pub_time"]).isoformat(), r["text"][:100], r["id"]]
        for r in rows
        if r["official"] and r["day"]
    ]
    settled = [
        (e["prob"] - e["outcome"]) ** 2 for e in events if e["outcome"] is not None
    ]
    out = dict(
        project_id=project,
        tracker=tracker.report(rows),
        events=events,
        anchors=anchors,
        labels=saved,
        eid=eid,
        brier=round(sum(settled) / len(settled), 4) if settled else None,
    )
    if event:
        out.update(classify(rows, {k: v for k, v, _ in saved}))
        result = study(rows, event)
        result["overlaps"] = [
            other["title"]
            for other in events
            if other["id"] != eid
            and -event["days"]
            <= (local(other["time"]).date() - local(event["time"]).date()).days
            < event["days"]
        ]
        start = max(0, int(req.get("offset", 0)))
        result["queue"] = [
            [
                r["id"],
                r.get("author_key", ""),
                str(r["day"]),
                r["text"][:450],
                r["state"],
                r["why"],
                r["score"],
            ]
            for r in result["queue"][start : start + 30]
        ]
        out.update(result)
    return out
