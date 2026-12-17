"""Local research warehouse. Each import is an independent, immutable sample."""

import argparse
from contextlib import closing, nullcontext
import hashlib
import json
from pathlib import Path
import sqlite3

import pandas as pd

from .model_runner import Runner, digest, openai_provider
from .prompt_registry import PromptSpec

SCHEMA = """
CREATE TABLE platform(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE item(id INTEGER PRIMARY KEY, platform_id INTEGER REFERENCES platform,
                  external_id TEXT NOT NULL, UNIQUE(platform_id, external_id));
CREATE TABLE revision(id INTEGER PRIMARY KEY, item_id INTEGER REFERENCES item,
    fingerprint TEXT, headline TEXT, content TEXT, UNIQUE(item_id,fingerprint));
CREATE TABLE project(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE sample(id INTEGER PRIMARY KEY, project_id INTEGER REFERENCES project,
    created TEXT DEFAULT CURRENT_TIMESTAMP, checksum TEXT, UNIQUE(project_id,checksum));
CREATE TABLE observation(sample_id INTEGER REFERENCES sample, revision_id INTEGER REFERENCES revision,
    published TEXT, url TEXT, original INTEGER CHECK(original IN (-1,0,1)),
    PRIMARY KEY(sample_id, revision_id));
CREATE TABLE analysis(id INTEGER PRIMARY KEY, sample_id INTEGER REFERENCES sample,
    target TEXT, provider TEXT, model TEXT, version TEXT, prompt_hash TEXT,
    created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE prediction(analysis_id INTEGER REFERENCES analysis, revision_id INTEGER REFERENCES revision,
    envelope TEXT NOT NULL, PRIMARY KEY(analysis_id,revision_id));
CREATE INDEX revision_lookup ON observation(revision_id);
PRAGMA user_version=1;
"""


def check(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Broken foreign key")
    if db.execute("""SELECT 1 FROM prediction p JOIN analysis a ON a.id=p.analysis_id
        LEFT JOIN observation o ON o.sample_id=a.sample_id AND o.revision_id=p.revision_id
        WHERE o.sample_id IS NULL""").fetchone():
        raise ValueError("Prediction outside sample")


def connect(path, create=False):
    db = sqlite3.connect(
        Path(path).resolve().as_uri() + ("?mode=rwc" if create else "?mode=rw"),
        uri=True,
    )
    db.execute("PRAGMA foreign_keys=ON")
    if create and not db.execute("SELECT 1 FROM sqlite_master").fetchone():
        db.executescript("BEGIN;" + SCHEMA + "COMMIT;")
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        db.close()
        raise ValueError("Unsupported warehouse version")
    return db


def backup(db, destination):
    destination.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(destination)) as copy:
            db.backup(copy)
            check(copy)
    except Exception:
        destination.unlink()
        raise


def key(db, table, **values):
    # Only internal schema identifiers reach this helper.
    columns = ",".join(values)
    params = tuple(values.values())
    db.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({','.join('?' for _ in values)}) "
        "ON CONFLICT DO NOTHING",
        params,
    )
    where = " AND ".join(f"{k}=?" for k in values)
    return db.execute(f"SELECT id FROM {table} WHERE {where}", params).fetchone()[0]


def ingest(
    db,
    project,
    path,
    *,
    capture=None,
    details=None,
    allow_undated=False,
    atomic_group=False,
):
    frame = (pd.read_csv if path.suffix.lower() == ".csv" else pd.read_excel)(
        path, dtype=str, keep_default_na=False
    )
    if not project.strip() or frame.empty:
        raise ValueError("Empty project or input")
    rows = {}
    for n, raw in enumerate(frame.to_dict("records"), 2):
        source, external, date, title, body, url, sentiment = (
            raw.get(k, "").strip()
            for k in (
                "source",
                "external_id",
                "pub_time",
                "headline",
                "content",
                "url",
                "sentiment_c",
            )
        )
        if not (source and external and (date or allow_undated) and (title or body)):
            raise ValueError(f"Missing identity, date or text at row {n}")
        if sentiment not in ("", "-1", "0", "1"):
            raise ValueError(f"Invalid sentiment at row {n}")
        row = (
            source,
            external,
            pd.Timestamp(date).isoformat() if date else "",
            title,
            body,
            url,
            sentiment,
        )
        if row[2] == "NaT" or rows.setdefault((source, external), row) != row:
            raise ValueError(f"Invalid date or conflicting duplicate at row {n}")
    records = sorted(rows.values())
    with nullcontext() if atomic_group else db:
        project_id = key(db, "project", name=project.strip())
        sample = key(
            db,
            "sample",
            project_id=project_id,
            checksum=digest([records, sorted(details.items())] if details else records),
        )
        for source, external, date, title, body, url, sentiment in records:
            platform = key(db, "platform", name=source)
            item = key(db, "item", platform_id=platform, external_id=external)
            fp = hashlib.sha256((title + "\0" + body).encode()).hexdigest()
            rev = key(
                db,
                "revision",
                item_id=item,
                fingerprint=fp,
                headline=title,
                content=body,
            )
            db.execute(
                "INSERT INTO observation VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
                (sample, rev, date, url, sentiment or None),
            )
            if details and (source, external) in details:
                db.execute(
                    "INSERT INTO note_detail VALUES(?,?,?) ON CONFLICT DO NOTHING",
                    (sample, rev, details[source, external]),
                )
        if capture is not None:
            db.execute(
                "INSERT INTO capture(sample_id,mode,keyword,received,accepted) VALUES(?,?,?,?,?)",
                (sample, *capture, len(records)),
            )
    return sample


def analyze(db, sample, target, provider, spec):
    tasks = [
        dict(post_id=i, fingerprint=fp, headline=h, content=c, target=target)
        for i, fp, h, c in db.execute(
            """SELECT r.id,fingerprint,headline,content
             FROM observation o JOIN revision r ON r.id=o.revision_id
             WHERE sample_id=? ORDER BY r.id""",
            (sample,),
        )
    ]
    if not tasks or not target.strip():
        raise ValueError("Missing sample or target")
    with db:
        run = db.execute(
            """INSERT INTO analysis(sample_id,target,provider,model,version,prompt_hash)
            VALUES(?,?,?,?,?,?)""",
            (
                sample,
                target,
                provider.name,
                provider.model,
                provider.revision,
                spec.sha256,
            ),
        ).lastrowid
    with closing(
        Runner(db.execute("PRAGMA database_list").fetchone()[2], provider)
    ) as runner:
        for task in tasks:
            value = runner.run(spec, task, run_id=str(run), retries=0)
            with db:
                db.execute(
                    "INSERT INTO prediction VALUES(?,?,?)",
                    (run, task["post_id"], json.dumps(value, ensure_ascii=False)),
                )
    return run


def export(db, sample, output, run=None):
    data = pd.read_sql_query(
        """SELECT p.name source,i.external_id,o.published pub_time,
        r.headline,r.content,o.url,o.original sentiment_c,r.fingerprint,x.envelope
        FROM observation o JOIN revision r ON r.id=o.revision_id
        JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id
        LEFT JOIN prediction x ON x.revision_id=r.id AND x.analysis_id=?
        WHERE o.sample_id=? ORDER BY r.id""",
        db,
        params=(run, sample),
    )
    envelopes = data.pop("envelope")
    if data.empty:
        raise ValueError("Unknown sample")
    if run is not None:
        if (
            not db.execute(
                "SELECT 1 FROM analysis WHERE id=? AND sample_id=?", (run, sample)
            ).fetchone()
            or envelopes.isna().any()
        ):
            raise ValueError("Wrong sample or incomplete analysis")
        data["original_sentiment_c"] = data.pop("sentiment_c")
        results = [json.loads(v)["result"] for v in envelopes]
        for col in ("label", "reason", "evidence_span"):
            data[col] = [v[col] for v in results]
        data["sentiment_c"] = data.label.map(
            {"Positive": 1, "Negative": -1, "Neutral": 0}
        )
        data["analysis_id"] = run
    data["sentiment_c"] = data.sentiment_c.astype("Int64")
    data.to_csv(output, index=False, encoding="utf-8-sig", mode="x")
    return {"rows": len(data), "needs_review": int(data.sentiment_c.isna().sum())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    imp = commands.add_parser("import")
    imp.add_argument("project")
    imp.add_argument("source", type=Path)
    for cmd in ("backup", "restore"):
        commands.add_parser(cmd).add_argument("destination", type=Path)
    commands.add_parser("check")
    commands.add_parser("maintain")
    commands.add_parser("list")
    model = commands.add_parser("analyze")
    model.add_argument("sample", type=int)
    model.add_argument("target")
    model.add_argument("model")
    model.add_argument("revision")
    model.add_argument("--local", action="store_true")
    out = commands.add_parser("export")
    out.add_argument("sample", type=int)
    out.add_argument("output", type=Path)
    out.add_argument("--run", type=int)
    a = parser.parse_args()
    with closing(connect(a.database, create=a.action == "import")) as db:
        if a.action == "import":
            print("sample", ingest(db, a.project, a.source))
        elif a.action == "list":
            for row in db.execute("""SELECT s.id,p.name,s.created,count(*) FROM sample s
                    JOIN project p ON s.project_id=p.id JOIN observation o ON o.sample_id=s.id
                    GROUP BY s.id"""):
                print("sample, project, UTC, rows", row)
            for row in db.execute(
                """SELECT a.id,a.sample_id,a.target,a.provider,a.model,a.version,
                    count(x.revision_id) FROM analysis a LEFT JOIN prediction x ON x.analysis_id=a.id
                    GROUP BY a.id"""
            ):
                print(
                    "run, sample, target, provider, model, revision, completed rows",
                    row,
                )
        elif a.action == "analyze":
            spec = PromptSpec.load("config/prompts/sentiment.v1.2.json")
            provider = openai_provider(a.model, a.revision, local=a.local)
            print("run", analyze(db, a.sample, a.target, provider, spec))
        elif a.action == "export":
            print(export(db, a.sample, a.output, a.run))
        else:
            check(db)
            if a.action in ("backup", "restore"):
                backup(db, a.destination)
            elif a.action == "maintain":
                db.execute("PRAGMA optimize")
                db.commit()
                db.execute("VACUUM")
                check(db)
            print("OK")


if __name__ == "__main__":
    main()
