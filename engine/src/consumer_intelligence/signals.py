"""Read-only external observations. No path from this module into consumer data."""

from datetime import datetime, timezone, timedelta, date
from urllib.request import urlopen
from urllib.parse import urlencode, quote
import json, math
from . import market, searxng

CITIES = {
    "深圳": (22.54, 114.06),
    "广州": (23.13, 113.26),
    "上海": (31.23, 121.47),
    "北京": (39.90, 116.41),
    "香港": (22.32, 114.17),
    "成都": (30.57, 104.07),
    "杭州": (30.27, 120.15),
    "武汉": (30.59, 114.3),
}
NAMES = {"au": "Au99.99 元/克", "fx": "USD/CNY", "xau": "XAU 美元/盎司"}


def schema(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS radar_setting(id INTEGER PRIMARY KEY,offline INTEGER)"
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS signal_snapshot(id INTEGER PRIMARY KEY,kind TEXT,lookup TEXT,observed TEXT,payload TEXT,UNIQUE(kind,lookup,observed))"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS board_card(id INTEGER PRIMARY KEY,title TEXT NOT NULL,stage INTEGER CHECK(stage BETWEEN 0 AND 3),project_id INTEGER REFERENCES project,sample_id INTEGER REFERENCES sample,signal_ref INTEGER REFERENCES signal_snapshot,report_path TEXT,note TEXT,signal_item INTEGER NOT NULL DEFAULT 0,updated TEXT DEFAULT CURRENT_TIMESTAMP)"""
    )

    if not any(
        r[1] == "signal_item" for r in db.execute("PRAGMA table_info(board_card)")
    ):
        db.execute(
            "ALTER TABLE board_card ADD COLUMN signal_item INTEGER NOT NULL DEFAULT 0"
        )


def offline(db):
    return bool(db.execute("SELECT 1 FROM radar_setting WHERE offline=1").fetchone())


def fetch(url):
    with urlopen(url, timeout=6) as r:
        return json.loads(r.read(4000000))


def array(x):
    return json.loads(x) if isinstance(x, str) else x


def markets(term):
    data = fetch(
        "https://gamma-api.polymarket.com/public-search?"
        + urlencode(dict(q=term, events_status="active", limit_per_type=10))
    )
    results = []
    for e in data["events"]:
        for m in e.get("markets", []):
            if not m.get("active") or m.get("closed"):
                continue
            try:
                labels = array(m["outcomes"])
                values = [float(x) for x in array(m["outcomePrices"])]
                if (
                    not labels
                    or len(labels) != len(values)
                    or not all(0 <= x <= 1 for x in values)
                ):
                    continue
                results.append(
                    dict(
                        title=m["question"],
                        detail=" · ".join(
                            f"{k} {p:.1%}" for k, p in zip(labels, values)
                        ),
                        rules=(
                            m.get("description")
                            or e.get("description")
                            or "请在来源核对结算规则"
                        )[:5000],
                        url="https://polymarket.com/event/" + quote(e["slug"], safe=""),
                    )
                )
            except (TypeError, KeyError, ValueError):
                continue
            if len(results) >= 8:
                return results
    return results


def weather(city):
    lat, lon = CITIES[city]
    end = datetime.now(timezone(timedelta(hours=8))).date() - timedelta(days=7)
    keys = ["temperature_2m_mean", "relative_humidity_2m_mean", "precipitation_sum"]

    def week(last):
        start = last - timedelta(days=6)
        url = "https://archive-api.open-meteo.com/v1/archive?" + urlencode(
            dict(
                latitude=lat,
                longitude=lon,
                start_date=start,
                end_date=last,
                daily=",".join(keys),
                timezone="Asia/Shanghai",
            )
        )
        d = fetch(url)["daily"]
        nums = []
        for k in keys:
            if len(d[k]) != 7 or not all(math.isfinite(x) for x in d[k]):
                raise ValueError("缺测")
            nums.append(sum(d[k]) / (1 if k == keys[-1] else 7))
        return nums, url, f"{start} 至 {last}"

    now, url, period = week(end)
    prior, base, window = week(
        date(
            end.year - 1, end.month, 28 if (end.month, end.day) == (2, 29) else end.day
        )
    )
    return [
        dict(
            title=city + " · " + period,
            detail=" · ".join(
                f"{k} {x:.1f}{u}（{x-y:+.1f}）"
                for x, y, k, u in zip(
                    now, prior, ["均温", "平均湿度", "累计降水"], ["℃", "%", "mm"]
                )
            ),
            rules="括号为与 "
            + window
            + " 的差值，湿度以百分点计。Open-Meteo 再分析，非多年气候均值。",
            url=url,
            baseline=base,
            values=now,
            prior=prior,
        )
    ]


def save(db, kind, key, items, stamp=None):
    stamp = stamp or datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT OR IGNORE INTO signal_snapshot(kind,lookup,observed,payload) VALUES(?,?,?,?)",
        (kind, key, stamp, json.dumps(items, ensure_ascii=False)),
    )
    return db.execute(
        "SELECT id FROM signal_snapshot WHERE kind=? AND lookup=? AND observed=?",
        (kind, key, stamp),
    ).fetchone()[0]


def price(db, folder, key, refresh):
    if key not in NAMES:
        raise ValueError("未知行情")
    if offline(db) or not refresh:
        hit = db.execute(
            "SELECT payload FROM signal_snapshot WHERE kind=? ORDER BY id DESC LIMIT 1",
            (key,),
        ).fetchone()
        return (
            dict(json.loads(hit[0])[0]["quote"], offline=True)
            if hit
            else {"offline": True}
        )
    v = market.quote(folder, key, True)
    if v.get("price"):
        with db:
            save(
                db,
                key,
                key,
                [
                    dict(
                        title=NAMES[key],
                        detail=str(v["price"]) + " · " + v["stamp"],
                        url=v["url"],
                        quote=v,
                    )
                ],
                datetime.fromtimestamp(v["time"], timezone.utc).isoformat(),
            )
    return v


def cards(db, req):
    action = req["action"]
    if action == "search":
        hit = searxng.normalize(req["row"])
        if not hit:
            raise ValueError("无效线索")
        ref = save(
            db,
            "SearXNG",
            hit["headline"],
            [dict(title=hit["headline"], url=hit["url"], detail=hit["content"])],
        )
        req = dict(title=hit["headline"], signal_ref=ref)
    title = req["title"].strip()
    stage = int(req.get("stage", 0))
    if not title or len(title) > 500 or not 0 <= stage <= 3:
        raise ValueError("请检查标题和阶段")
    pid, sid, ref = [
        int(req[k]) if req.get(k) else None
        for k in ("project_id", "sample_id", "signal_ref")
    ]
    if sid:
        r = db.execute("SELECT project_id FROM sample WHERE id=?", (sid,)).fetchone()
        if not r or (pid and pid != r[0]):
            raise ValueError("批次与项目不匹配")
        pid = r[0]
    if pid and not db.execute("SELECT 1 FROM project WHERE id=?", (pid,)).fetchone():
        raise ValueError("项目不存在")
    item = int(req.get("signal_item", 0)) if ref else 0
    if ref:
        hit = db.execute(
            "SELECT payload FROM signal_snapshot WHERE id=?", (ref,)
        ).fetchone()
        if not hit or not 0 <= item < len(json.loads(hit[0])):
            raise ValueError("快照或议题不存在")
    args = (
        title,
        stage,
        pid,
        sid,
        ref,
        req.get("report_path", ""),
        req.get("note", ""),
        item,
    )
    if action == "edit":
        if not db.execute(
            "UPDATE board_card SET title=?,stage=?,project_id=?,sample_id=?,signal_ref=?,report_path=?,note=?,signal_item=?,updated=CURRENT_TIMESTAMP WHERE id=?",
            (*args, int(req["id"])),
        ).rowcount:
            raise ValueError("卡片不存在")
    else:
        db.execute(
            "INSERT INTO board_card(title,stage,project_id,sample_id,signal_ref,report_path,note,signal_item) VALUES(?,?,?,?,?,?,?,?)",
            args,
        )


def handle(db, folder, req):
    action = req.get("action", "list")
    notice = ""
    with db:
        if action == "offline":
            db.execute(
                "INSERT OR REPLACE INTO radar_setting VALUES(1,?)",
                (int(bool(req["value"])),),
            )
        elif action in ("add", "search", "edit"):
            cards(db, req)
        elif action == "refresh":
            kind, key = req["kind"], req["key"].strip()
            if (
                kind not in ("weather", "gamma")
                or not 0 < len(key) <= 100
                or (kind == "weather" and key not in CITIES)
            ):
                raise ValueError("请检查城市或关键词")
            if offline(db):
                notice = "已关闭联网"
            else:
                try:
                    results = (weather if kind == "weather" else markets)(key)
                    if results:
                        save(db, kind, key, results)
                    else:
                        notice = "未找到活跃议题"
                except (ValueError, KeyError, OSError, TypeError, IndexError):
                    notice = "连接失败或数据不完整"
            if notice:
                row = db.execute(
                    "SELECT observed FROM signal_snapshot WHERE kind=? AND lookup=? ORDER BY id DESC LIMIT 1",
                    (kind, key),
                ).fetchone()
                notice += " · " + key + (" 仅缓存 " + row[0] if row else " 暂无缓存")
        elif action != "list":
            raise ValueError("未知操作")
    snapshots = [
        dict(id=i, kind=k, key=q, stamp=t, items=json.loads(v))
        for i, k, q, t, v in db.execute(
            """SELECT * FROM signal_snapshot WHERE id IN (SELECT max(id) FROM signal_snapshot GROUP BY kind,lookup) OR id IN (SELECT signal_ref FROM board_card) ORDER BY id DESC"""
        )
    ]
    cur = db.execute("SELECT * FROM board_card ORDER BY updated DESC,id DESC")
    return dict(
        cards=[dict(zip([c[0] for c in cur.description], r)) for r in cur],
        signals=snapshots,
        cities=list(CITIES),
        projects=db.execute("SELECT id,name FROM project").fetchall(),
        offline=offline(db),
        notice=notice,
    )
