"""Batch review adapters. Only validated, immutable versions feed existing reports."""

import base64, csv, io, json, re, time, zipfile
from collections import Counter
from pathlib import Path
import pandas as pd
from .. import intake, model_runner as models
from ..dual_channel import LABELS
from ..prompt_registry import PromptSpec
from ..warehouse import fingerprint
from .paths import ROOT, DOCS

FIELDS = "row_id source pub_time relevance content_type label sentiment_c positive_quote negative_quote reason aspects motives motive_quote switch_from switch_to switch_stage duplicate_of review".split()
CODES = {v: str(k) if k in (-1, 0, 1) else "" for k, v in LABELS.items()}
MASK = re.compile(
    r"https?://[^\s，。！？]+|[\w.+-]+@[\w.-]+\.\w+|@[\w.-]+|(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}|\d{7,}[Xx]?|(?:微信号?|电话|姓名|地址|订单号|收件人)\s*[:：]?\s*[^\s，。！？;；]+",
    re.I,
)


def envelope(row_id, source, raw, **metadata):
    if not row_id or not source:
        raise ValueError("缺少来源或行号")
    if isinstance(raw, dict):
        if "row_id" in raw and raw["row_id"] != row_id:
            raise ValueError("行号不匹配")
        value = (
            raw["result"]["label"]
            if "result" in raw
            else raw.get("verdict", raw.get("label"))
        )
    else:
        value = raw
    if isinstance(value, bool):
        raise ValueError("未知标签")
    label = str(value)
    if label in ("", "None", "pending", "exclude"):
        label = "Unclear"
    if label not in CODES:
        try:
            label = LABELS[int(label)]
        except (KeyError, ValueError):
            raise ValueError("未知情感标签")
    code = CODES[label]
    if (
        isinstance(raw, dict)
        and "sentiment_c" in raw
        and str(raw["sentiment_c"]) != code
    ):
        raise ValueError("标签与编码不一致")
    return dict(
        row_id=row_id,
        source=source,
        raw=raw,
        label=label,
        sentiment_c=code,
        meta=metadata,
    )


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS sentiment_run(
      run INTEGER PRIMARY KEY REFERENCES external_review,base INTEGER,target TEXT,
      provider TEXT,trace TEXT,calibration TEXT)""")


def clean(text):
    text = MASK.sub("【隐去】", text)
    return "'" + text if text.lstrip().startswith(("=", "-", "+", "@")) else text


def prompt(target):
    return (
        (DOCS / "CSV_REVIEW.md")
        .read_text(encoding="utf8")
        .split("```text")[1]
        .split("```")[0]
        .replace("{{TARGET}}", target)
        .strip()
    )


def plan(db, folder, sid, target, download):
    if (
        db.execute(
            "SELECT count(*) FROM observation WHERE sample_id=?", (sid,)
        ).fetchone()[0]
        > 5000
    ):
        raise ValueError("请先选择最多 5000 条的批次或抽样项目")
    run = db.execute(
        "SELECT coalesce(max(id),0) FROM external_review WHERE sample_id=?", (sid,)
    ).fetchone()[0]
    frame = download(db, sid, "frame", run)
    review = intake.apply(db, sid, run, frame)
    manual = {x["row_id"]: x for x in review["history"]}
    prev = db.execute(
        "SELECT target,trace,calibration FROM sentiment_run WHERE run=?", (run,)
    ).fetchone()
    if prev and target != prev[0]:
        raise ValueError("当前批次已按「" + prev[0] + "」分析。更换研究对象请另建项目")
    traces = json.loads(prev[1]) if prev else {}
    report = json.loads(prev[2]) if prev else None
    rows = review["rows"]
    gold = Path(folder) / "sentiment-gold.csv"
    predictions = {}
    if gold.is_file() and not run:
        from ..sentiment_tuning import trained_screen

        try:
            trained = trained_screen(
                gold, target, [r["headline"] + " " + r["content"] for r in rows]
            )
        except ImportError:
            trained = None
        if trained:
            report, values = trained
            predictions = dict(zip(frame.row_id, values))
    candidates = {}
    results = {}
    reasons = Counter()
    for n, r in enumerate(rows, 1):
        key = r["row_id"]
        events = traces.setdefault(key, [envelope(key, "original", r["original"])])
        if run and not prev:
            events.append(
                envelope(key, "legacy-csv", {k: r[k] for k in FIELDS}, run=run)
            )
        if key in manual:
            h = envelope(key, "human_review", manual[key])
            if events[-1]["source"] != "human_review" or any(
                events[-1]["raw"][k] != manual[key][k]
                for k in ("verdict", "evidence", "reason", "reviewer", "created")
            ):
                events.append(h)
        flags = []
        if r["source_hold"] or r["auto_isolate"]:
            flags.append("推广或账号线索")
        if r["semantic_hold"]:
            flags.append("反话或语义风险")
        if r.get("review") == "1":
            flags.append("需复核")
        if key in predictions and not r["original"] and key not in manual:
            code, score = predictions[key]
            events.append(envelope(key, "LocalEncoder", code, confidence=score))
            if score < 0.65:
                flags.append("低置信")
        last = events[-1]
        if not last["sentiment_c"]:
            flags.append("混合或未决")
        output = {k: r.get(k, "") for k in FIELDS}
        if not run:
            output.update(
                label=last["label"],
                sentiment_c=last["sentiment_c"],
                review=str(int(bool(flags))),
                reason="初筛",
                relevance="相关",
            )
        results[key] = output
        if key in manual:
            continue
        if last["source"] in ("GPT", "Gemini", "Skill"):
            continue
        if flags or r["verdict"] == "pending" and last["source"] != "LocalEncoder":
            token = "s" + models.digest([target, key])[:24]
            candidates[token] = (key, n, r)
            reasons.update(flags or ["人工待核"])
    return dict(
        run=run,
        version=review["version"],
        results=results,
        traces=traces,
        candidates=candidates,
        report=report,
        reasons=reasons,
    )


def bundle(p, target, size):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        rows = [
            dict(
                row_id=token, headline=clean(r["headline"]), content=clean(r["content"])
            )
            for token, (_, _, r) in p["candidates"].items()
        ]
        for pos in range(0, len(rows), size):
            z.writestr(
                f"01_part_{1+pos//size:03}.csv",
                pd.DataFrame(rows[pos : pos + size])
                .to_csv(index=False)
                .encode("utf-8-sig"),
            )
        z.writestr("02_Prompt.txt", prompt(target))
        z.writestr("03_Output_Template.csv", ",".join(FIELDS) + "\n")
    return stream.getvalue()


def merge_csv(p, files, provider, validate, records):
    if provider not in ("GPT", "Gemini", "Skill") or not files:
        raise ValueError("请选择结果文件和来源")
    seen = set()
    incoming = []
    originals = {}
    for encoded in files:
        reader = csv.DictReader(
            io.StringIO(base64.b64decode(encoded, validate=True).decode("utf-8-sig"))
        )
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError("回传须保留全部 18 列")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("CSV 列数错误")
            token = row["row_id"]
            if token not in p["candidates"] or token in seen:
                raise ValueError("行号重复、已处理、来自其他批次或研究对象不同")
            seen.add(token)
            key, _, r = p["candidates"][token]
            for k in ("positive_quote", "negative_quote", "motive_quote"):
                if row[k] and not any(
                    row[k] in clean(r[v]) for v in ("headline", "content")
                ):
                    raise ValueError("证据必须来自已送审文本，隐去片段请人工处理")
            originals[key] = row.copy()
            row["row_id"] = key
            if row["duplicate_of"]:
                if row["duplicate_of"] not in p["candidates"]:
                    raise ValueError("重复编号无效")
                row["duplicate_of"] = p["candidates"][row["duplicate_of"]][0]
            incoming.append(row)
    if not incoming:
        raise ValueError("未读到结果")
    result = pd.DataFrame(incoming)
    validate(records[records.row_id.isin(result.row_id)].copy(), result)
    for row in result.to_dict("records"):
        key = row["row_id"]
        previous = p["traces"][key][-1]
        if previous["label"] not in ("Unclear", row["label"]):
            row["review"] = "1"
        p["traces"][key].append(
            envelope(
                key,
                provider,
                row,
                returned=originals[key],
                template=models.digest(prompt(p["target"])),
            )
        )
        p["results"][key] = row
    return len(incoming)


def local(p, base, model):
    provider = models.compatible_provider(base, model, "local-unversioned")
    spec = PromptSpec.load(ROOT / "config/prompts/sentiment.v1.2.json")
    done = 0
    for key, n, r in p["candidates"].values():
        events = p["traces"][key]
        if events[-1]["meta"].get("stage") == "judge":
            continue
        task = dict(
            post_id=n,
            fingerprint=fingerprint(r["headline"], r["content"]),
            headline=r["headline"],
            content=r["content"],
            target=p["target"],
            taxonomy=[],
        )
        try:
            result = provider.generate(spec, task)
            env = spec.envelope(
                task,
                result,
                model=model,
                source=provider.name,
                model_revision=provider.revision,
                parameters=provider.parameters,
            )
        except Exception:
            if done:
                break
            raise ValueError(
                "本机模型没有返回有效的五分类结果和原文证据。请检查服务或改用分块复验。"
            ) from None
        item = envelope(key, provider.name, env, stage="judge", task_id=n)
        prior = events[-1]
        events.append(item)
        disagreement = prior["label"] != item["label"] and prior["label"] != "Unclear"
        review = (
            disagreement
            or not item["sentiment_c"]
            or r["semantic_hold"]
            or r["source_hold"]
            or prior["source"] == "legacy-csv"
            and r.get("review") == "1"
        )
        p["results"][key].update(
            label=item["label"],
            sentiment_c=item["sentiment_c"],
            review=str(int(review)),
            reason=result["reason"],
            positive_quote=(
                result["evidence_span"] if item["label"] == "Positive" else ""
            ),
            negative_quote=(
                result["evidence_span"] if item["label"] == "Negative" else ""
            ),
        )
        done += 1
        if done >= p["limit"]:
            break
    return done


def publish(db, sid, p, provider):
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute(
            "SELECT coalesce(max(id),0) FROM external_review WHERE sample_id=?", (sid,)
        ).fetchone()[0]
        version = db.execute(
            "SELECT coalesce(max(id),0) FROM human_review WHERE sample_id=? AND run=?",
            (sid, current),
        ).fetchone()[0]
        if (current, version) != (p["run"], p["version"]):
            raise ValueError("已有新版本，请重新打开")
        rows = list(p["results"].values())
        new = db.execute(
            "INSERT INTO external_review(sample_id,results,pending) VALUES(?,?,?)",
            (
                sid,
                json.dumps(rows, ensure_ascii=False),
                sum(r["review"] == "1" for r in rows),
            ),
        ).lastrowid
        db.execute(
            "INSERT INTO sentiment_run VALUES(?,?,?,?,?,?)",
            (
                new,
                current,
                p["target"],
                provider,
                json.dumps(p["traces"], ensure_ascii=False),
                json.dumps(p["report"]),
            ),
        )
        inherit_manual(db, sid, current, new)
        return new


def inherit_manual(db, sid, current, new):
    db.execute(
        """INSERT INTO human_review(sample_id,run,row_id,reviewer,verdict,reason,evidence,created)
            SELECT sample_id,?,row_id,reviewer,verdict,reason,evidence,created FROM human_review WHERE sample_id=? AND run=? ORDER BY id""",
        (new, sid, current),
    )


def handle(db, folder, req, download, records, validate):
    action = req["action"]
    if action == "probe":
        from concurrent.futures import ThreadPoolExecutor

        bases = (
            [models.local_url(req["base"])]
            if req.get("base")
            else list(models.LOCAL_ENDPOINTS.values())
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            return dict(
                servers=[
                    dict(base=b, model=m)
                    for b, ids in zip(bases, pool.map(models.local_models, bases))
                    for m in ids
                ]
            )
    sid = int(req["sid"])
    target = req.get("target", "").strip()
    if not target or len(target) > 100 or "\n" in target:
        raise ValueError("请填写研究对象")
    p = plan(db, folder, sid, target, download)
    p["target"] = target
    if action == "trace":
        return (
            json.dumps(
                dict(
                    sid=sid,
                    target=target,
                    run=p["run"],
                    manual=p["version"],
                    rows=p["traces"],
                    calibration=p["report"],
                ),
                ensure_ascii=False,
                indent=2,
            ).encode(),
            "trace.json",
        )
    if action == "preview":
        return dict(
            run=p["run"],
            total=len(p["results"]),
            screenable=not p["run"] and any(
                events[-1]["source"] == "LocalEncoder" for events in p["traces"].values()
            ),
            count=len(p["candidates"]),
            reasons=p["reasons"],
            report=p["report"],
            prompt=prompt(target),
            local=sum(
                p["traces"][k][-1]["meta"].get("stage") != "judge"
                for k, _, _ in p["candidates"].values()
            ),
        )
    if action == "export":
        if not p["candidates"]:
            raise ValueError("没有需要复验的记录")
        size = int(req.get("size", 50))
        if not 1 <= size <= 200:
            raise ValueError("每份 1 至 200 行")
        return bundle(p, target, size), "review.zip"
    if action == "merge":
        provider = req["provider"]
        done = merge_csv(p, req["files"], provider, validate, records(db, sid))
    elif action == "local":
        provider = "本机模型"
        p["limit"] = min(10, max(1, int(req.get("limit", 1))))
        started = time.monotonic()
        done = local(p, req["base"], req["model"])
    elif action == "screen" and not p["run"] and p["report"]:
        provider = "LocalEncoder"
        done = sum(v[-1]["source"] == "LocalEncoder" for v in p["traces"].values())
    else:
        raise ValueError("请重新预览")
    if not done:
        raise ValueError("无新增结果，请刷新")
    return dict(
        run=publish(db, sid, p, provider),
        done=done,
        seconds=time.monotonic() - started if action == "local" else None,
    )
