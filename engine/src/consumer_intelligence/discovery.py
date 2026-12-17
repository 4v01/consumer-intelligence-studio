"""Bounded traversal of observed links. No inferred author identity or sentiment."""

from collections import Counter, defaultdict, deque
import re
from . import research

PATTERNS = {
    "正话反说": r"(?:真有你的|真是|真会|好一个|谢谢|太棒了|太贴心|真贴心|好贴心|可真|好得很|绝了|真不错|真好|真耐用|真牢固|质量真好).{0,30}(?:掉色|断了|坏了|过敏|排队|等了|退货|不给退|不退|拒绝|脱落|掉钻|涨价|掉了|翻倍|割韭菜|裂开|售后失联)",
    "委婉批评": r"一言难尽|懂的都懂|还有很大.{0,4}空间|有待提升|不敢恭维|不予置评|再也不见|仁者见仁|祝.{0,12}早日倒闭|不是很推荐|不太满意|劝退|避雷",
    "转折或双重否定": r"不是不|不能说不|不算不|没有不|说不上好|好看是好看|虽然.{0,40}(?:但是|可是)|看着不错.{0,15}但",
    "价格错位": r"没(?:有)?(?:及时)?(?:跟(?:着|随)?涨?|调价|涨价|涨)|未(?:及时)?(?:调价|涨价|跟涨|跟随)|还没涨|来不及涨|旧价|原价锁单|价差|倒挂|滞后",
    "金价上行": r"(?:国际金价|金价|黄金|金子|金市|大盘|现货金)[^没未不跌，。！？]{0,12}(?:上涨|猛涨|涨|大涨|飙升|新高|暴涨|起飞)",
    "集中购买": r"抢购|抢疯|疯抢|扫货|抢光|抢空|抢断货|排队买|售罄|卖爆",
    "价差动机": r"套利|薅羊毛|赶紧囤|趁.{0,10}(?:没涨|调价前|旧价)|转手赚|买到就是赚",
    "正向表达": r"真好|喜欢|好看|漂亮|划算|太值|赚到|太贴心|真不错|真香|太棒|满意|推荐",
    "负向体验": r"掉色|断了|坏了|过敏|不给退|售后失联|脱落|掉钻|不满意|不推荐|拒绝退款",
}
RULES = {k: re.compile(v) for k, v in PATTERNS.items()}


def assess(text):
    clean = " ".join(text.split())
    found = {
        name: m.group() for name, rule in RULES.items() if (m := rule.search(clean))
    }
    if not found:
        return None
    tone = next(
        (k for k in ("正话反说", "委婉批评", "转折或双重否定") if k in found), "未判定"
    )
    stress = "价格错位" in found and "金价上行" in found
    rush = "集中购买" in found
    negated = bool(
        re.search(
            r"(?:没有|并未|不会|并没有|未见|不存在|并非|不是|没出现|未出现|不必|别).{0,6}(?:抢购|疯抢|扫货|售罄|卖爆)",
            clean,
        )
    )
    if negated:
        rush = False
    motive = "价差线索" if "价差动机" in found else "动机未明"
    if tone == "正话反说":
        stance = "疑似负面，核对反话"
    elif tone != "未判定" or ("负向体验" in found and "正向表达" in found):
        stance = "需核对语境"
    elif "负向体验" in found:
        stance = "负向体验线索"
    else:
        stance = "品牌态度未定"
    hypothetical = bool(
        re.search(
            "如果|假如|假设|可能|一旦|万一|要是|听说|并未|并没有抢|没有抢|没出现|未出现|不是抢|不会抢|不必抢|别抢|没有涨|没涨的传闻",
            clean,
        )
    )
    risk = "补货成本与毛利压力待核" if stress else "未判定"
    if tone == "未判定" and not (
        stress or rush or negated or "价差动机" in found or "负向体验" in found
    ):
        return None
    return dict(
        tone=tone,
        stance=stance,
        demand=(
            "否定或劝阻抢购"
            if negated
            else ("集中购买线索 · " + motive if rush else motive)
        ),
        surface="正向措辞" if "正向表达" in found else "未判定",
        risk=risk,
        status=(
            "假设、转述或否定，待核" if hypothetical or negated else "文本线索，未验证"
        ),
        evidence=list(dict.fromkeys(found.values())),
        priority=3 if stress else 2 if tone != "未判定" else 1,
    )


def explore(rows, comments, kind="auto", seed="", depth=3, limit=250):
    if not 1 <= depth <= 6 or not 1 <= limit <= 500:
        raise ValueError("遍历深度 1–6，节点数 1–500")
    nodes = {}
    edges = defaultdict(dict)
    weights = Counter()

    def put(key, label, text="", score=0):
        nodes[key] = (label, text, score)

    def connect(a, b, relation):
        edges[a][b] = relation
        edges[b][a] = relation

    def topics(k, text, campaign=""):
        tags = re.findall(r"#([^#\s，。！？、]{2,48})", text)[:24]
        if campaign:
            tags.append(campaign)
        for label in tags:
            token = research.norm(label)
            if not token:
                continue
            topic = ("活动", token)
            put(topic, label)
            connect(topic, k, "活动或话题")

    for r in rows:
        pid = r["id"]
        k = ("作品", pid)
        text = " ".join([r["headline"], r["content"]]).strip()
        put(k, pid, text, int(r.get("engagement") or 0))
        topics(k, text, r.get("campaign", ""))
        if r.get("author_key"):
            a = ("账号", r["source"] + "/" + r["author_key"])
            put(a, a[1][:18])
            connect(a, k, "作者")
    for pid, cid, parent, text, campaign in comments:
        k = ("评论", pid, cid)
        put(k, cid, text)
        root = ("作品", pid)
        if root not in nodes:
            put(root, pid)
        connect(k, root, "评论归属")
        if parent:
            parent_key = ("评论", pid, parent)
            connect(k, parent_key, "回复")
            edges[k][parent_key] = "回复上级"
        topics(k, text, campaign)
    # Rank within the observed corpus. Engagement and comment counts can overlap.
    for k in nodes:
        if k[0] not in ("活动", "账号"):
            continue
        weights[k] = sum(
            1 + max(nodes[n][2], sum(x[0] == "评论" for x in edges[n]))
            for n in edges[k]
            if n in nodes
        )
    popular = sorted(weights, key=lambda k: (-weights[k], k))
    leaders = [
        [*k, nodes[k][0], len(edges[k]), weights[k]]
        for group in ("账号", "活动")
        for k in [x for x in popular if x[0] == group][:10]
    ]
    if kind == "auto":
        starts = [
            k
            for group in ("账号", "活动")
            for k in [x for x in popular if x[0] == group][:2]
        ]
        if not starts:
            starts = sorted(
                (k for k in nodes if k[0] == "作品"),
                key=lambda k: -(len(edges[k]) + nodes[k][2]),
            )[:3]
    elif kind in ("账号", "活动", "作品"):
        starts = [
            k
            for k in nodes
            if k[0] == kind
            and (k[1] == seed or (kind == "活动" and k[1] == research.norm(seed)))
        ]
    elif kind == "检索" and research.norm(seed):
        word = research.norm(seed)
        starts = [
            k
            for k, (_, text, _) in nodes.items()
            if k[0] in ("作品", "评论") and word in research.norm(text)
        ]
    else:
        starts = []
    seen = set(starts[:limit])
    queue = deque((k, 0, None) for k in starts[:limit])
    links = []
    capped = len(starts) > limit
    while queue:
        key, level, prev = queue.popleft()
        label, text, _ = nodes[key]
        links.append(
            [
                level,
                key[0],
                label,
                text[:200],
                edges[prev][key] if prev else "起点",
                nodes[prev][0] if prev else "",
                key[1],
            ]
        )
        if level >= depth:
            continue
        for other in edges[key]:
            if other in seen or other not in nodes:
                continue
            if len(seen) >= limit:
                capped = True
                break
            if other[0] == "评论" and key[0] == "作品":
                # Prefer the actual reply chain when the parent is present.
                if any(
                    n in nodes and n[0] == "评论" and edges[other][n] == "回复上级"
                    for n in edges[other]
                ):
                    continue
            seen.add(other)
            queue.append((other, level + 1, key))
    return dict(leaders=leaders, links=links, capped=capped, total=len(nodes))


def report(db, request, download):
    project, latest = research.project_rows(db, int(request["sid"]), download)
    posts, external = research.split_rows(latest)
    threads = {}
    for pid, cid, parent, text in db.execute(
        """SELECT DISTINCT p.name||'/'||i.external_id,c.external_id,c.parent,s.content
       FROM sample b JOIN observation o ON o.sample_id=b.id JOIN revision r ON r.id=o.revision_id
       JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id JOIN comment c ON c.item_id=i.id
       JOIN comment_snapshot s ON s.comment_id=c.id WHERE b.project_id=? AND
       s.captured=(SELECT max(captured) FROM comment_snapshot WHERE comment_id=c.id)""",
        (project,),
    ):
        threads[pid, cid] = (parent, text, "")
    threads.update(external)
    entries = [(pid, cid, *v) for (pid, cid), v in threads.items()]
    result = explore(
        posts,
        entries,
        request.get("kind", "auto"),
        str(request.get("seed", "")).strip(),
        int(request.get("depth", 3)),
        int(request.get("limit", 250)),
    )
    signals = []
    texts = [("作品", r["id"], r["headline"] + " " + r["content"]) for r in posts]
    texts.extend(("评论", pid + "/" + cid, text) for pid, cid, _, text, _ in entries)
    for group, key, text in texts:
        if flag := assess(text):
            signals.append(dict(group=group, key=key, text=text[:350], **flag))
    result.update(
        signals=sorted(signals, key=lambda r: -r["priority"])[:200],
        flagged=len(signals),
        inspected=len(texts),
    )
    return result


def annotate(data):
    signals = [assess(r.headline + " " + r.content) for r in data.itertuples()]
    data["signal_note"] = [
        (
            " · ".join(s[k] for k in ("tone", "stance", "demand", "risk", "status"))
            if s
            else ""
        )
        for s in signals
    ]
    data["signal_evidence"] = [" / ".join(s["evidence"]) if s else "" for s in signals]
    data["semantic_hold"] = [
        bool(s and (s["priority"] >= 2 or s["demand"].startswith("集中购买")))
        for s in signals
    ]
    return data
