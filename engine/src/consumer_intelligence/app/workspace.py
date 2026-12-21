"""Local Studio home and research exchange."""

import errno
from . import health, discover, sentiment
from .. import searxng, volume, signals
import uuid, re, shutil
import argparse, base64, io, json, zipfile
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pandas as pd
from consumer_intelligence import (
    warehouse as wh,
    intake,
    fieldwork,
    pulse,
    screening,
    research,
    feeds,
    discovery,
    campaign,
    lens,
    drafts,
    coverage,
    brand,
    monitor,
)
from consumer_intelligence.exchange import analyze_request
from consumer_intelligence import workbook
from consumer_intelligence import excel_review
from consumer_intelligence.quick_delivery import raw_snapshot
from .build_kit import extension
from .guided import Guided
from .build_quick_delivery import build_deck, render_quick

from .paths import ROOT, DOCS, SAMPLES, WEB

FIELDS = sentiment.FIELDS
# New warehouse metadata must never enter the external review package by default.
PACKAGE_FIELDS = (
    "row_id source pub_time headline content record_kind cover_text cover_method "
    "account_signal source_signal source_evidence source_hold auto_isolate "
    "signal_note signal_evidence semantic_hold"
).split()
CODES = sentiment.CODES


def open_db(folder):
    db = wh.connect(folder / "research.db", True)
    db.execute("""CREATE TABLE IF NOT EXISTS external_review(
        id INTEGER PRIMARY KEY, sample_id INTEGER REFERENCES sample, created TEXT DEFAULT CURRENT_TIMESTAMP,
        results TEXT NOT NULL,pending INTEGER NOT NULL)""")
    intake.schema(db)
    fieldwork.schema(db)
    feeds.schema(db)
    campaign.schema(db)
    sentiment.schema(db)
    volume.schema(db)
    signals.schema(db)
    excel_review.schema(db)
    return db


def review_status(db, sid, run, cache=None):
    """Only aggregate counts are cached. Samples and review runs are immutable."""
    version = db.execute(
        "SELECT coalesce(max(id),0) FROM human_review WHERE sample_id=? AND run=?",
        (sid, run),
    ).fetchone()[0]
    key = sid, run
    if cache is not None:
        previous = cache.get(key)
        if previous and previous.get("manual", 0) == version:
            return previous.copy()
    frame = download(db, sid, "frame", run)
    result = intake.apply(db, sid, run, frame)
    rows = result["rows"]
    pending = sum(r["verdict"] == "pending" for r in rows)
    excluded = sum(r["verdict"] == "exclude" for r in rows)
    status = dict(
        pending=pending,
        excluded=excluded,
        eligible=len(rows) - pending - excluded,
        consumer_negative=sum(r["verdict"] == "-1" for r in rows),
    )
    if result["version"]:
        status["manual"] = result["version"]
    if cache is not None:
        cache[key] = status.copy()
    return status


def samples(db, cache=None):
    items = [
        dict(
            zip(
                (
                    "id",
                    "name",
                    "created",
                    "count",
                    "missing",
                    "run",
                    "pending",
                    "versions",
                    "channels",
                    "negative",
                    "reviewed_negative",
                ),
                r,
            )
        )
        for r in db.execute(
            """SELECT s.id,p.name,s.created,count(*),sum(o.original IS NULL),
        e.id,e.pending,(SELECT group_concat(id) FROM external_review WHERE sample_id=s.id),
        count(distinct i.platform_id),sum(coalesce(o.original=-1,0)),
        (SELECT count(*) FROM json_each(e.results) WHERE json_extract(value,'$.label')='Negative')
        FROM sample s JOIN project p ON p.id=s.project_id JOIN observation o ON o.sample_id=s.id
        JOIN revision r ON r.id=o.revision_id JOIN item i ON i.id=r.item_id LEFT JOIN external_review e ON e.id=(SELECT max(id) FROM external_review WHERE sample_id=s.id)
        GROUP BY s.id ORDER BY s.id DESC"""
        )
    ]

    big = {
        r[0]
        for r in db.execute(
            "SELECT project FROM volume_import WHERE sample_id IS NOT NULL GROUP BY project HAVING sum(total)>50000"
        )
    }
    providers = dict(db.execute("SELECT run,provider FROM sentiment_run"))
    for item in items:
        if item["versions"]:
            item["providers"] = {
                v: providers[int(v)]
                for v in item["versions"].split(",")
                if int(v) in providers
            }
            if item["run"] in providers:
                item["target"] = db.execute(
                    "SELECT target FROM sentiment_run WHERE run=?", (item["run"],)
                ).fetchone()[0]
        if item["name"] in big:
            item.update(large=True, consumer_negative=item["negative"])
            continue
        sid, run = item["id"], item["run"] or 0
        item["archive"] = bool(
            db.execute(
                "SELECT 1 FROM input_archive WHERE sample_id=?", (sid,)
            ).fetchone()
        )
        if (
            run
            or item["missing"] < item["count"]
            or db.execute(
                "SELECT 1 FROM human_review WHERE sample_id=? AND run=?", (sid, run)
            ).fetchone()
        ):
            item.update(review_status(db, sid, run, cache))
    return items


def records(db, sid):
    rows = db.execute(
        """SELECT p.name,i.external_id,o.published,r.headline,r.content,o.original,s.checksum,nd.metadata
        FROM observation o JOIN revision r ON r.id=o.revision_id JOIN item i ON i.id=r.item_id
        JOIN platform p ON p.id=i.platform_id JOIN sample s ON s.id=o.sample_id
        LEFT JOIN note_detail nd ON nd.revision_id=r.id AND nd.sample_id=s.id
        WHERE s.id=? ORDER BY r.id""",
        (sid,),
    )
    data = [
        dict(
            row_id="r" + wh.digest([sid, h, p, i])[:20],
            source=p,
            external_id=i,
            pub_time=d,
            headline=t,
            content=b,
            original="" if v is None else str(v),
            **json.loads(metadata or "{}"),
        )
        for p, i, d, t, b, v, h, metadata in rows
    ]
    if not data:
        raise ValueError("找不到批次")
    return pd.DataFrame(data, dtype=object).fillna("")


def csv(frame):
    return frame.to_csv(index=False).encode("utf-8-sig")


def package(data):
    stream = io.BytesIO()
    guide = (DOCS / "CSV_REVIEW.md").read_text(encoding="utf8")
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "01_Data.csv",
            csv(data.loc[:, [k for k in PACKAGE_FIELDS if k in data]]),
        )
        z.writestr(
            "02_Prompt.txt",
            guide.split("```text")[1].split("```")[0].replace("{{TARGET}}", "SOINLOVE")
            + "\n严格保留 row_id。review 仅填 1（待复核）或 0。relevance 仅填相关、无关、不确定。",
        )
        z.writestr("03_Output_Template.csv", csv(pd.DataFrame(columns=FIELDS)))
        z.writestr("04_Example.csv", (SAMPLES / "soinlove_demo.csv").read_bytes())
        z.writestr(
            "README.md", guide.replace("../samples/soinlove_demo.csv", "04_Example.csv")
        )
    return stream.getvalue()


def validate(data, result):
    if not set(FIELDS) <= set(result):
        raise ValueError("缺少列 " + ", ".join(sorted(set(FIELDS) - set(result))))
    if result.row_id.duplicated().any() or set(result.row_id) != set(data.row_id):
        raise ValueError("行号重复、缺失或批次不匹配")
    indexed = result.set_index("row_id")
    forced = set()
    discovery.annotate(screening.annotate(data))
    for row in data.itertuples():
        r = indexed.loc[row.row_id]
        if (
            r.relevance not in ("相关", "无关", "不确定")
            or (r.relevance != "相关" and r.label != "Unclear")
            or CODES.get(r.label) != r.sentiment_c
        ):
            raise ValueError(row.row_id + " 标签或情感值不一致")
        if r.review not in ("0", "1") or not r.reason.strip():
            raise ValueError(row.row_id + " 请提供理由和 review (0/1)")
        for span, required in [
            (r.positive_quote, r.label in ("Positive", "Mixed")),
            (r.negative_quote, r.label in ("Negative", "Mixed")),
            (r.motive_quote, bool(r.motives.strip())),
        ]:
            if (required and not span.strip()) or (
                span and span not in row.headline and span not in row.content
            ):
                raise ValueError(row.row_id + " 证据缺失或不在原文中")
        if r.duplicate_of and (
            r.duplicate_of not in indexed.index or r.duplicate_of == row.row_id
        ):
            raise ValueError(row.row_id + " 重复行引用错误")
        if (
            not r.sentiment_c
            or r.duplicate_of
            or row.semantic_hold
            or row.source_hold
            or screening.PROMOTIONAL.search(r.content_type)
        ):
            forced.add(row.row_id)
    result.loc[result.row_id.isin(forced), "review"] = "1"
    return int((result.review == "1").sum())


def download(db, sid, kind, run, version=0):
    data = records(db, sid)
    if kind == "package":
        return package(discovery.annotate(screening.annotate(data)))
    if run:
        saved = db.execute(
            "SELECT results FROM external_review WHERE id=? AND sample_id=?", (run, sid)
        ).fetchone()
        if not saved:
            raise ValueError("分析与批次不匹配")
        data = data.merge(
            pd.DataFrame(json.loads(saved[0])).drop(columns=["source", "pub_time"]),
            on="row_id",
            validate="one_to_one",
        )
    else:
        data["sentiment_c"] = data.original
    discovery.annotate(screening.annotate(data))
    if kind == "frame":
        return data
    if version:
        review = intake.apply(db, sid, run, data, version)
        if kind == "audit":
            return csv(pd.DataFrame(review["history"]))
        data = pd.DataFrame(review["rows"])
        data["before_review"] = data.sentiment_c
        data["sentiment_c"] = data.verdict.replace({"pending": "", "exclude": ""})
        if kind != "csv":
            data = data[data.verdict != "exclude"].copy()
            if data.empty:
                raise ValueError("没有可交付记录")
            data["review"] = "0"
    if kind == "csv":
        return csv(data)
    if not version:
        data = data[~data.auto_isolate].copy()
        if data.empty or data.source_hold.any() or data.semantic_hold.any():
            raise ValueError("来源或语义仍有未决记录，或没有可交付记录，请先人工复核")
    if (data.sentiment_c == "").any() or (run and (data.review == "1").any()):
        raise ValueError("仍有未决记录，请在该批次的人工复核中完成判断后再导出。")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / f"sample-{sid}-run-{run}.csv"
        path.write_bytes(csv(data))
        snapshot = raw_snapshot(path)
        if kind == "snapshot":
            return snapshot
        via = (
            "情感复验"
            if db.execute("SELECT 1 FROM sentiment_run WHERE run=?", (run,)).fetchone()
            else "GPT 回传"
        )
        if kind == "dashboard":
            return render_quick(
                snapshot, workspace=(sid, run, version), via=via
            ).encode()
        deck = path.with_suffix(".pptx")
        build_deck(snapshot, deck, review_run=run, manual=version, via=via)
        return deck.read_bytes()


def upload(db, request):
    if request.get("demo") == "tracker":
        name = "珠宝季报 · 344 条模拟数据"
        rows = feeds.parse(
            (SAMPLES / "tracker-demo.jsonl").read_bytes(), {"format": "jsonl"}
        )
        mapping = {k: k for k in sorted(feeds.FIELDS) if any(k in r for r in rows)}
        return dict(name=name, sid=feeds.ingest_rows(db, name, rows, mapping))
    if request.get("demo"):
        return wh.ingest(db, "SOINLOVE · 模拟研究", SAMPLES / "soinlove_demo.csv")
    raw = io.BytesIO(base64.b64decode(request["file"], validate=True))
    parsed = feeds.parse(raw.getvalue(), request)
    if isinstance(parsed, dict):
        return parsed
    if "sid" in request:
        frame = pd.DataFrame(parsed).fillna("")
        sid = request["sid"]
        pending = validate(records(db, sid), frame)
        with db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT coalesce(max(id),0) FROM external_review WHERE sample_id=?",
                (sid,),
            ).fetchone()[0]
            new = db.execute(
                "INSERT INTO external_review(sample_id,results,pending) VALUES(?,?,?)",
                (sid, frame[FIELDS].to_json(orient="records"), pending),
            ).lastrowid
            sentiment.inherit_manual(db, sid, current, new)
        return sid
    if "mapping" not in request:
        return feeds.preview(parsed)
    return feeds.ingest_rows(db, request["name"], parsed, request["mapping"])


class Handler(BaseHTTPRequestHandler):
    def send(self, body, mime="application/json", status=200, name=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        if name:
            self.send_header(
                "Content-Disposition", 'attachment; filename="' + name + '"'
            )
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self):
        host = self.headers.get("Host")
        if host not in (
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        ):
            return self.send({}, status=403)
        folder = self.server.folder
        path, _, query = self.path.partition("?")
        params = parse_qs(query)
        if self.command == "GET" and path == "/health":
            return self.send(health.status(folder))
        if self.command == "POST" and path == "/volume-file":
            if (
                self.headers.get("Origin") != "http://" + host
                or self.headers.get_content_type() != "application/octet-stream"
            ):
                return self.send({}, status=403)
            ext = "." + params["ext"][0].lower()
            size = int(self.headers.get("Content-Length", 0))
            if ext not in volume.FORMATS or not 0 < size <= volume.MAX_BYTES:
                raise ValueError("请使用 2 GiB 内的 XLSX、XLS、CSV 或 JSONL")
            target = Path(self.server.uploads.name) / (uuid.uuid4().hex + ext)
            try:
                with target.open("xb") as out:
                    while size:
                        chunk = self.rfile.read(min(size, 1024**2))
                        if not chunk:
                            raise ValueError("上传中断")
                        out.write(chunk)
                        size -= len(chunk)
                return self.send(
                    dict(ticket=target.name, sheets=volume.inspect(target))
                )
            except Exception:
                target.unlink(missing_ok=True)
                raise
        if self.command == "POST":
            if (
                self.headers.get("Origin") != "http://" + host
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send({}, status=403)
            size = int(self.headers["Content-Length"])
            limit = 64000000 if path in ("/draft", "/draft-assets") else 24000000
            if not 0 < size < limit:
                raise ValueError("文件过大，建议分批上传")
            req = json.loads(self.rfile.read(size))
            if path == "/searxng":
                if req.get("action") == "save":
                    health.configure(folder, req["base"])
                    return self.send(health.status(folder))
                if req.get("action") == "search":
                    return self.send(
                        searxng.search(
                            health.configured(folder),
                            req["query"],
                            req["category"],
                            diagnostics=True,
                        )
                    )
                if req.get("action") == "enqueue":
                    with closing(open_db(folder)) as db:
                        return self.send(
                            discover.enqueue(db, req["project"], req["results"])
                        )
                raise ValueError("未知搜索操作")
            if path == "/guided":
                return self.send(self.server.guided.control(req))
            with closing(open_db(folder)) as db:
                if path == "/sentiment":
                    result = sentiment.handle(
                        db, folder, req, download, records, validate
                    )
                    if isinstance(result, tuple):
                        return self.send(
                            result[0], "application/octet-stream", name=result[1]
                        )
                    return self.send(result)
                if path == "/signals":
                    return self.send(signals.handle(db, folder, req))
                if path == "/research-index":
                    return self.send(research.sync_index(db))
                if path == "/subset":
                    return self.send(
                        volume.subset(
                            db, int(req["sid"]), int(req["size"]), req["term"]
                        )
                    )
                if path == "/volume":
                    token = req["ticket"]
                    if not re.fullmatch(
                        r"[a-f0-9]{32}\.(xlsx|xls|csv|jsonl|ndjson)", token
                    ):
                        raise ValueError("文件无效")
                    target = Path(self.server.uploads.name) / token
                    if req.get("discard"):
                        target.unlink(missing_ok=True)
                        return self.send({})
                    if not target.is_file():
                        raise ValueError("请重新选择文件")
                    result = volume.ingest(db, target, req["name"], req["choices"])
                    target.unlink(missing_ok=True)
                    return self.send(result)
                if path == "/workbook":
                    result = workbook.render(db, req, download)
                    if isinstance(result, tuple):
                        blob, mime, filename = result
                        return self.send(blob, mime, name=filename)
                    return self.send(result)
                if path == "/brand":
                    raw = (
                        (SAMPLES / "brand-demo.csv").read_bytes()
                        if req.get("demo")
                        else base64.b64decode(req["file"], validate=True)
                    )
                    return self.send(brand.read(raw, req.get("format", "csv")))
                if path == "/pulse":
                    if req.get("list"):
                        return self.send(
                            list(
                                db.execute(
                                    """SELECT DISTINCT m.project,p.name,i.external_id FROM pulse_member m JOIN comment c ON c.id=m.comment_id JOIN item i ON i.id=c.item_id JOIN platform p ON p.id=i.platform_id ORDER BY m.project,p.name,i.external_id"""
                                )
                            )
                        )
                    return self.send(pulse.compare(db, req))
                if path in ("/draft", "/draft-assets"):
                    action = drafts.upload if path == "/draft-assets" else drafts.handle
                    try:
                        return self.send(action(db, req))
                    except drafts.Conflict as exc:
                        return self.send(
                            dict(error=str(exc), code="draft_conflict", latest=exc.latest),
                            status=409,
                        )
                if path == "/monitor":
                    return self.send(
                        dict(
                            **monitor.dashboard(db, req),
                            **self.server.monitor.control(req.get("action")),
                        )
                    )
                if path == "/lens":
                    return self.send(lens.report(db, req, download))
                if path == "/campaign":
                    return self.send(campaign.handle(db, req, download))
                if path == "/query":
                    return self.send(
                        fieldwork.query(folder / "research.db", req["sql"])
                    )
                if path == "/pivot":
                    return self.send(feeds.pivot(db, req))
                if path == "/discover":
                    return self.send(discovery.report(db, req, download))
                if path == "/research":
                    return self.send(research.report(db, req, download))
                if path == "/history":
                    return self.send(fieldwork.history(db, req))
                if path == "/quality":
                    return self.send(fieldwork.record_test(db, req))
                if path == "/comments":
                    return self.send(fieldwork.comments(db, req))
                if path == "/timeline":
                    return self.send(fieldwork.timeline(db, req))
                if path == "/collect":
                    return self.send(intake.collect(db, req, None))
                if path == "/review-status":
                    return self.send(
                        review_status(
                            db,
                            int(req["sid"]),
                            int(req["run"]),
                            self.server.review_counts,
                        )
                    )
                if path in ("/queue", "/decision"):
                    sid, run = int(req["sid"]), int(req["run"])
                    data = download(db, sid, "frame", run)
                    if path == "/decision":
                        return self.send(intake.save(db, req, data))
                    return self.send(intake.apply(db, sid, run, data))
                if path == "/api/analyze":
                    snapshot = download(
                        db,
                        int(params["id"][0]),
                        "snapshot",
                        int(params["run"][0]),
                        int(params.get("v", [0])[0]),
                    )
                    return self.send(analyze_request(snapshot, req))
                if path == "/upload":
                    return self.send(upload(db, req))
                if path == "/check":
                    wh.check(db)
                    return self.send(True)
                if path == "/backup":
                    with TemporaryDirectory() as tmp:
                        dest = Path(tmp) / "research.db"
                        wh.backup(db, dest)
                        return self.send(
                            dest.read_bytes(),
                            "application/octet-stream",
                            name="research.db",
                        )
            return self.send({}, status=404)
        if path == "/":
            return self.send(
                (WEB / "home.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        if path == "/lake.jpg":
            return self.send((WEB / "lake.jpg").read_bytes(), "image/jpeg")
        if path.startswith("/atelier/"):
            asset = path.removeprefix("/atelier/")
            if asset in {"cards.js", "draw.js", "paris.js"} or (
                asset.endswith(".jpg") and asset[:-4].isascii() and asset[:-4].isdigit()
            ):
                file = WEB / "atelier" / asset
                if file.is_file():
                    mime = "image/jpeg" if asset.endswith(".jpg") else "text/javascript"
                    return self.send(file.read_bytes(), mime)
            return self.send({}, status=404)
        if path in {
            "/three.module.min.js",
            "/echarts.min.js",
            "/jszip.min.js",
            "/pptxgen.min.js",
            "/lens.js",
            "/studio.js",
            "/studio.css",
            "/shell.css",
            "/home.css",
            "/home.js",
            "/sentiment.js",
            "/volume.js",
            "/radar.js",
            "/radar.css",
            "/environment.js",
            "/watch.js",
            "/media.js",
            "/tracker.js",
            "/appearance.css",
            "/workbook.js",
            "/marketing.js",
            "/market-plan.js",
            "/silhouette.js",
            "/cloud-editor.js",
            "/ppt-graphics.js",
            "/delivery.js",
            "/briefing.js",
            "/shell.js",
            "/draft-store.js",
            "/sources.js",
        }:
            base = ROOT / "third_party" if ".min." in path else WEB
            return self.send(
                (base / path[1:]).read_bytes(),
                (
                    "text/css; charset=utf-8"
                    if path.endswith(".css")
                    else "text/javascript; charset=utf-8"
                ),
            )
        if path == "/brand-demo.csv":
            return self.send(
                (SAMPLES / "brand-demo.csv").read_bytes(),
                "text/csv",
                name="brand-demo.csv",
            )
        if path.startswith("/ocr/") and path[5:] in {
            "tesseract.min.js",
            "worker.min.js",
            "tesseract-core-lstm.wasm.js",
            "chi_sim.traineddata.gz",
            "eng.traineddata.gz",
        }:
            from .build_kit import OCR_BUNDLE

            with zipfile.ZipFile(OCR_BUNDLE) as kit:
                return self.send(
                    kit.read("collector" + path),
                    (
                        "text/javascript"
                        if path.endswith(".js")
                        else "application/octet-stream"
                    ),
                )
        if path == "/lab":
            return self.send(
                (WEB / "lab.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        if path == "/trial":
            return self.send(
                (WEB / "trial.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        if path == "/collector.zip":
            return self.send(
                extension(), "application/zip", name="Studio-Collector.zip"
            )
        if path == "/quote":
            with closing(open_db(folder)) as db:
                return self.send(
                    signals.price(db, folder, params["key"][0], "refresh" in params)
                )
        with closing(open_db(folder)) as db:
            if path == "/volume-summary":
                return self.send(
                    volume.overview(db, int(params["id"][0]), int(params["offset"][0]))
                )
            if path in ("/volume.csv", "/volume.jsonl"):
                sid = int(params["id"][0])
                with TemporaryDirectory() as tmp:
                    out = Path(tmp) / ("batch-" + str(sid) + Path(path).suffix)
                    if path.endswith(".csv"):
                        wh.export(db, sid, out)
                    else:
                        with out.open("w", encoding="utf8") as f:
                            for (raw,) in db.execute(
                                "SELECT raw FROM volume_row WHERE sample_id=? ORDER BY sheet,line",
                                (sid,),
                            ):
                                f.write(raw + "\n")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header(
                        "Content-Disposition", "attachment; filename=" + out.name
                    )
                    self.send_header("Content-Length", str(out.stat().st_size))
                    self.end_headers()
                    with out.open("rb") as f:
                        shutil.copyfileobj(f, self.wfile)
                    return
            if path == "/original":
                sid = int(params["id"][0])
                record = db.execute(
                    "SELECT mapping,payload FROM input_archive WHERE sample_id=?",
                    (sid,),
                ).fetchone()
                if not record:
                    raise ValueError("该批次没有外部源文件归档")
                return self.send(
                    json.dumps(
                        dict(mapping=json.loads(record[0]), rows=json.loads(record[1])),
                        ensure_ascii=False,
                    ).encode(),
                    "application/json",
                    name=f"source-{sid}.json",
                )
            if path == "/stats":
                return self.send(intake.stats(db))
            if path == "/coverage":
                return self.send(coverage.summary(db, params.get("project", [""])[0]))
            if path == "/samples":
                return self.send(samples(db, self.server.review_counts))
            kind = path.lstrip("/")
            extensions = {
                "package": "zip",
                "csv": "csv",
                "dashboard": "html",
                "deck": "pptx",
                "audit": "csv",
            }
            if kind in extensions:
                sid = int(params["id"][0])
                run = int(params.get("run", ["0"])[0])
                version = int(params.get("v", [0])[0])
                if kind == "audit" and not version:
                    raise ValueError("缺少复核版本")
                body = download(db, sid, kind, run, version)
                if kind == "dashboard":
                    return self.send(body, "text/html; charset=utf-8")
                return self.send(
                    body,
                    "application/octet-stream",
                    name=f"sample-{sid}-{run}-{version}-{kind}." + extensions[kind],
                )
        self.send({}, status=404)

    def do_GET(self):
        try:
            self.handle_request()
        except (ValueError, KeyError, zipfile.BadZipFile, IndexError) as e:
            self.send({"error": str(e)[:220]}, status=400)
        except Exception:
            self.log_error("Request failed")
            self.send({"error": "操作失败，请检查文件格式与本地仓库"}, status=500)

    do_POST = do_GET


class StudioServer(ThreadingHTTPServer):
    def server_close(self):
        if hasattr(self, "guided"):
            self.guided.close()
        if hasattr(self, "monitor"):
            self.monitor.stop.set()
            self.monitor.wake.set()
            self.monitor.thread.join(timeout=2)
        super().server_close()
        if hasattr(self, "uploads"):
            self.uploads.cleanup()


def serve(folder, port):
    folder.mkdir(parents=True, exist_ok=True)
    open_db(folder).close()
    try:
        server = StudioServer(("127.0.0.1", port), Handler)
    except OSError as e:
        if port != 8766 or e.errno != errno.EADDRINUSE:
            raise
        server = StudioServer(("127.0.0.1", 0), Handler)
    server.uploads = TemporaryDirectory()
    server.folder = folder
    server.review_counts = {}
    server.guided = Guided(folder, open_db)
    server.monitor = monitor.Monitor(folder, open_db)
    return server


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8766)
    p.add_argument("--folder", type=Path, default=Path.home() / ".consumer-studio")
    p.add_argument(
        "--open", action="store_true", help="Open the home page in your default browser"
    )
    args = p.parse_args()
    with serve(args.folder, args.port) as server:
        print(f"Studio http://127.0.0.1:{server.server_port}", flush=True)
        if args.open:
            import webbrowser

            webbrowser.open(f"http://127.0.0.1:{server.server_port}/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
