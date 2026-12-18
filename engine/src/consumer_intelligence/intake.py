"""Collect visible search cards and replay existing platform exports."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import pandas as pd
from . import warehouse as wh

XHS = "小红书"
DY = "抖音"


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS note_detail(
      sample_id INTEGER REFERENCES sample, revision_id INTEGER REFERENCES revision,
      metadata TEXT NOT NULL, PRIMARY KEY(sample_id,revision_id))""")
    db.execute("""CREATE TABLE IF NOT EXISTS capture(
        id INTEGER PRIMARY KEY, sample_id INTEGER NOT NULL REFERENCES sample,
        mode TEXT NOT NULL, keyword TEXT NOT NULL, received INTEGER NOT NULL,
        accepted INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS human_review(
        id INTEGER PRIMARY KEY, sample_id INTEGER NOT NULL REFERENCES sample,
        run INTEGER NOT NULL, row_id TEXT NOT NULL, reviewer TEXT NOT NULL,
        verdict TEXT NOT NULL CHECK(verdict IN ('-1','0','1','exclude','pending')),
        reason TEXT NOT NULL, evidence TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )
    db.execute(
        "CREATE INDEX IF NOT EXISTS decision_lookup ON human_review(sample_id,run,row_id,id)"
    )
    db.execute("CREATE INDEX IF NOT EXISTS capture_sample ON capture(sample_id)")


def identity(url):
    u = urlsplit(url)
    if u.scheme != "https":
        raise ValueError("请使用平台 HTTPS 作品链接")
    if u.netloc in ("www.xiaohongshu.com", "xiaohongshu.com"):
        m = re.fullmatch(
            r"/(?:explore|search_result|discovery/item)/([0-9a-f]{24})/?", u.path
        )
        if m:
            return XHS, "post:" + m[1], "https://www.xiaohongshu.com/explore/" + m[1]
    if u.netloc in ("www.douyin.com", "douyin.com", "www.iesdouyin.com"):
        m = re.fullmatch(r"/(?:share/)?(video|note)/([0-9]{15,22})/?", u.path)
        if m:
            return DY, "post:" + m[2], f"https://www.douyin.com/{m[1]}/{m[2]}"
    raise ValueError("无法识别平台或作品编号")


def collect(db, req, archive, *, atomic_group=False):
    mode = req["mode"]
    keyword = req.get("keyword", "").strip()
    demo = mode == "archive" and archive is None
    if demo:
        keyword = "珠宝 · 合成样本"
        entries = [
            dict(
                source=XHS if i < 106 else DY,
                pub_time=f"2025-{1+i%12:02}-{1+i%27:02}",
                content=f"模拟记录 {i+1} · "
                + ("项链款式不错", "关注戒指价格", "手链工费偏高")[i % 3],
                sentiment_c=("1", "0", "-1")[i % 3],
            )
            for i in range(421)
        ]
    elif mode == "archive":
        frame = pd.read_excel(archive, keep_default_na=False, dtype=str)
        entries = frame[frame.source.isin([XHS + " APP", DY + " APP"])].to_dict(
            "records"
        )
        keyword = "iPhone 16"
    elif mode == "browser":
        entries = req["rows"]
        if not isinstance(entries, list) or not 1 <= len(entries) <= 500:
            raise ValueError("每批请选择 1 至 500 条")
    else:
        raise ValueError("未知来源")
    normalized = {}
    details = {}
    today = datetime.now(timezone(timedelta(hours=8))).date()
    for n, r in enumerate(entries, 1):
        try:
            if demo:
                platform, key, url = r["source"], f"demo:jewelry:{n}", ""
            else:
                platform, key, url = identity(r["url"])
            incomplete = (
                mode == "browser"
                and not r["pub_time"]
                and req.get("allow_undated") is True
            )
            when = (
                None
                if incomplete
                else (
                    pd.Timestamp(r["pub_time"])
                    if mode == "archive"
                    else date.fromisoformat(r["pub_time"])
                )
            )
            if not incomplete and (
                pd.isna(when)
                or (when.date() if isinstance(when, pd.Timestamp) else when) > today
            ):
                raise ValueError
            text = r["content"].strip()
            title = r.get("headline", "").strip()
            if mode == "browser" and (
                "date_raw" in r or "cover_text" in r or "body" in r or "author_key" in r
            ):
                meta = {
                    k: r.get(k, "").strip()
                    for k in (
                        "body",
                        "cover_text",
                        "cover_method",
                        "date_raw",
                        "date_kind",
                        "detail_at",
                    )
                }
                for field in ("account_signal", "ocr_state"):
                    if r.get(field):
                        meta[field] = r[field].strip()[:50]
                for field in ("author_key", "asset_key"):
                    key_value = r.get(field, "")
                    if key_value:
                        if not re.fullmatch("[0-9a-f]{32}", key_value):
                            raise ValueError("匿名编号格式错误")
                        meta[field] = key_value
                if r.get("search_seed"):
                    meta["search_seed"] = r["search_seed"].strip()[:80]
                if "search_level" in r:
                    meta["search_level"] = int(r["search_level"])
                    meta["search_parent"] = str(r.get("search_parent", ""))[:24]
                if r.get("observed_at"):
                    meta["observed_at"] = r["observed_at"][:35]
                tags = r.get("tags", [])
                if not isinstance(tags, list) or not all(
                    isinstance(t, str) for t in tags
                ):
                    raise ValueError
                meta["tags"] = " ".join(tags)
                if r.get("date_corrected"):
                    meta["date_kind"] = "manual"
                value = json.dumps(meta, ensure_ascii=False)
                if details.setdefault((platform, key), value) != value:
                    raise ValueError
                text = "\n".join(
                    dict.fromkeys(
                        v
                        for v in [meta["body"], meta["cover_text"]]
                        if v and v != title
                    )
                )
                if not title and not text:
                    text = r["content"].strip()
            if mode == "browser" and not 1 <= len(text) + len(title) <= 20000:
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"第 {n} 条链接、发布日期或文案无效") from exc
        row = dict(
            source=platform,
            external_id=key,
            url=url,
            pub_time=when.isoformat() if when else "",
            content=text,
            headline=title,
            sentiment_c=r.get("sentiment_c", "") if mode == "archive" else "",
        )
        if normalized.setdefault((platform, key), row) != row:
            raise ValueError(f"第 {n} 条与同一作品已有内容冲突")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "cards.csv"
        pd.DataFrame(normalized.values()).to_csv(path, index=False)
        name = "iPhone 16 · 双平台历史回放" if mode == "archive" else req["name"]
        if demo:
            name = "珠宝 · 双平台合成回放"
        sid = wh.ingest(
            db,
            name,
            path,
            capture=(mode, keyword, len(entries)),
            details=details,
            atomic_group=atomic_group,
            allow_undated=mode == "browser" and req.get("allow_undated") is True,
        )
    return dict(
        id=sid, count=len(normalized), duplicates=len(entries) - len(normalized)
    )


def stats(db):
    def query(sql):
        return [
            dict(zip([c[0] for c in cur.description], row))
            for cur in [db.execute(sql)]
            for row in cur
        ]

    return dict(
        platforms=query(
            """SELECT p.name,count(distinct i.id) items,count(distinct r.id) revisions,
         count(distinct o.sample_id) batches FROM platform p JOIN item i ON p.id=i.platform_id
         JOIN revision r ON r.item_id=i.id JOIN observation o ON o.revision_id=r.id GROUP BY p.id ORDER BY items DESC"""
        ),
        log=query("""SELECT c.*,p.name FROM capture c JOIN sample s ON c.sample_id=s.id
        JOIN project p ON p.id=s.project_id ORDER BY c.id DESC LIMIT 20"""),
        reviews=db.execute("SELECT count(*) FROM human_review").fetchone()[0],
    )


def decisions(db, sid, run, cutoff=None):
    if (
        cutoff is not None
        and not db.execute(
            "SELECT 1 FROM human_review WHERE sample_id=? AND run=? AND id=?",
            (sid, run, cutoff),
        ).fetchone()
    ):
        raise ValueError("复核版本与样本不符")
    cur = db.execute(
        "SELECT * FROM human_review WHERE sample_id=? AND run=? AND (? IS NULL OR id<=?) ORDER BY id",
        (sid, run, cutoff, cutoff),
    )
    return [dict(zip([c[0] for c in cur.description], r)) for r in cur]


def apply(db, sid, run, data, cutoff=None):
    history = decisions(db, sid, run, cutoff)
    latest = {v["row_id"]: v for v in history}
    result = []
    for r in data.to_dict("records"):
        decision = latest.get(r["row_id"])
        if decision:
            verdict = decision["verdict"]
        elif r.get("auto_isolate"):
            verdict = "exclude"
        elif (
            r.get("source_hold")
            or r.get("semantic_hold")
            or r.get("review") == "1"
            or not r["sentiment_c"]
        ):
            verdict = "pending"
        else:
            verdict = r["sentiment_c"]
        result.append(
            {
                **r,
                "verdict": verdict,
                "reviewer": (decision or {}).get("reviewer", ""),
                "manual_reason": (decision or {}).get("reason", ""),
                "evidence": (decision or {}).get("evidence", ""),
            }
        )
    return dict(
        rows=result, history=history, version=history[-1]["id"] if history else 0
    )


def save(db, req, data):
    row = data[data.row_id == req["row_id"]]
    if len(row) != 1:
        raise ValueError("无此原帖")
    who, why, span = [req[k].strip() for k in ("reviewer", "reason", "evidence")]
    verdict = req["verdict"]
    if not who or not why or verdict not in ("-1", "0", "1", "exclude", "pending"):
        raise ValueError("请填写复核人、判断及理由")
    if (not span and verdict in ("1", "-1")) or (
        span not in row.iloc[0].content and span not in row.iloc[0].headline
    ):
        raise ValueError("正负评价需要连续的原文证据")
    sid, run = req["sid"], req["run"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute(
            "SELECT coalesce(max(id),0) FROM human_review WHERE sample_id=? AND run=?",
            (sid, run),
        ).fetchone()[0]
        if req["version"] != current:
            raise ValueError("此版本已更新，请重新打开复核")
        return db.execute(
            """INSERT INTO human_review(sample_id,run,row_id,reviewer,verdict,reason,evidence)
                VALUES(?,?,?,?,?,?,?)""",
            (sid, run, req["row_id"], who, verdict, why, span),
        ).lastrowid
