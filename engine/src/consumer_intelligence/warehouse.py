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
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA cache_size=-65536")
    db.execute("PRAGMA foreign_keys=ON")
    if create and not db.execute("SELECT 1 FROM sqlite_master").fetchone():
        db.executescript("BEGIN;" + SCHEMA + "COMMIT;")
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        db.close()
        raise ValueError("Unsupported warehouse version")
    db.execute(
        "CREATE INDEX IF NOT EXISTS observation_labels ON observation(sample_id,original)"
    )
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


BATCH_COLUMNS = "source TEXT,external TEXT,published TEXT,title TEXT,body TEXT,url TEXT,label TEXT,fp TEXT,meta TEXT"


def fingerprint(title, body):
    return hashlib.sha256((title + "\0" + body).encode()).hexdigest()


def publish(db, sample, *, metadata=True, staged=False):
    """Resolve IDs by indexed joins rather than one SELECT per entity."""
    table = "incoming.payload" if staged else "batch"
    src = f" FROM {table} b JOIN platform p ON p.name=b.source"
    db.execute(
        f"INSERT OR IGNORE INTO platform(name) SELECT DISTINCT source FROM {table}"
    )
    db.execute(
        "INSERT OR IGNORE INTO item(platform_id,external_id) SELECT p.id,b.external"
        + src
    )
    src += " JOIN item i ON i.platform_id=p.id AND i.external_id=b.external"
    db.execute(
        "INSERT OR IGNORE INTO revision(item_id,fingerprint,headline,content) SELECT i.id,b.fp,b.title,b.body"
        + src
    )
    src += " JOIN revision r ON r.item_id=i.id AND r.fingerprint=b.fp"
    db.execute(
        "INSERT OR IGNORE INTO observation SELECT ?,r.id,b.published,b.url,nullif(b.label,'')"
        + src,
        (sample,),
    )
    if metadata:
        db.execute(
            "INSERT OR IGNORE INTO note_detail SELECT ?,r.id,b.meta"
            + src
            + " WHERE b.meta IS NOT NULL",
            (sample,),
        )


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
    frame = (
        path
        if isinstance(path, pd.DataFrame)
        else (pd.read_csv if path.suffix.lower() == ".csv" else pd.read_excel)(
            path, dtype=str, keep_default_na=False
        )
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
        db.execute("CREATE TEMP TABLE IF NOT EXISTS batch(" + BATCH_COLUMNS + ")")
        for start in range(0, len(records), 5000):
            db.execute("DELETE FROM batch")
            db.executemany(
                "INSERT INTO batch VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    (*r, fingerprint(r[3], r[4]), (details or {}).get(r[:2]))
                    for r in records[start : start + 5000]
                ),
            )
            publish(db, sample, metadata=bool(details))
        db.execute("DELETE FROM batch")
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
    import csv

    query = """SELECT p.name,i.external_id,o.published,r.headline,r.content,o.url,o.original,r.fingerprint,x.envelope
        FROM observation o JOIN revision r ON r.id=o.revision_id
        JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id
        LEFT JOIN prediction x ON x.revision_id=r.id AND x.analysis_id=?
        WHERE o.sample_id=? ORDER BY r.id"""
    if not db.execute(
        "SELECT 1 FROM observation WHERE sample_id=?", (sample,)
    ).fetchone():
        raise ValueError("Unknown sample")
    if (
        run is not None
        and not db.execute(
            "SELECT 1 FROM analysis WHERE id=? AND sample_id=?", (run, sample)
        ).fetchone()
    ):
        raise ValueError("Wrong sample or incomplete analysis")
    header = "source external_id pub_time headline content url".split()
    header += (
        "sentiment_c fingerprint"
        if run is None
        else "fingerprint original_sentiment_c label reason evidence_span sentiment_c analysis_id"
    ).split()
    count = missing = 0
    with Path(output).open("x", encoding="utf-8-sig", newline="") as f:
        try:
            writer = csv.writer(f)
            writer.writerow(header)
            for *base, old, fp, envelope in db.execute(query, (run, sample)):
                label = old
                if run is None:
                    writer.writerow([*base, old, fp])
                else:
                    if not envelope:
                        raise ValueError("Wrong sample or incomplete analysis")
                    r = json.loads(envelope)["result"]
                    label = {"Positive": 1, "Negative": -1, "Neutral": 0}.get(
                        r["label"]
                    )
                    writer.writerow(
                        [
                            *base,
                            fp,
                            old,
                            r["label"],
                            r["reason"],
                            r["evidence_span"],
                            label,
                            run,
                        ]
                    )
                count += 1
                missing += label is None
        except BaseException:
            f.close()
            Path(output).unlink(missing_ok=True)
            raise
    return {"rows": count, "needs_review": missing}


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
    model.add_argument(
        "--base-url",
        help="OpenAI-compatible /v1 endpoint. Use --local for loopback without credentials.",
    )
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
            provider = openai_provider(
                a.model, a.revision, local=a.local, base_url=a.base_url
            )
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
