"""Synthetic only. Generate once, run each measurement in a fresh Python process."""

import argparse, json, sqlite3, threading, time, sys
from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory


def generate(folder, n):
    import xlsxwriter

    book = xlsxwriter.Workbook(folder / "sample.xlsx", {"constant_memory": True})
    fields = [
        "source",
        "external_id",
        "comment_id",
        "content",
        "pub_time",
        "sentiment_c",
    ]
    with (folder / "sample.jsonl").open("w", encoding="utf8") as out:
        size = min(500000, (n + 1) // 2)
        for i in range(n):
            j = i % size
            if not j:
                sheet = book.add_worksheet(f"平台{i//size+1}")
                sheet.write_row(0, 0, fields)
            row = [
                "模拟社区",
                str(i // 50),
                str(i),
                "合成评论 金价与工费 " + str(i),
                f"2026-05-{i%28+1:02d}",
                str(i % 3 - 1),
            ]
            sheet.write_row(j + 1, 0, row)
            print(json.dumps(dict(zip(fields, row)), ensure_ascii=False), file=out)
    book.close()


def measure(path, legacy):
    from consumer_intelligence.app.workspace import open_db
    from consumer_intelligence import feeds
    import resource

    with TemporaryDirectory() as tmp, closing(open_db(Path(tmp))) as db:
        stop = threading.Event()
        errors = []
        waits = []

        def read():
            with closing(
                sqlite3.connect(Path(tmp) / "research.db", timeout=0.2)
            ) as reader:
                while not stop.wait(0.05):
                    start = time.perf_counter()
                    try:
                        reader.execute("select count(*) from sample").fetchone()
                    except sqlite3.OperationalError as e:
                        errors.append(e.sqlite_errorname)
                    waits.append(time.perf_counter() - start)

        worker = threading.Thread(target=read)
        worker.start()
        start = time.perf_counter()
        try:
            if legacy:
                if path.suffix == ".xlsx":
                    import pandas as pd

                    rows = []
                    for frame in pd.read_excel(
                        path, sheet_name=None, dtype=str, keep_default_na=False
                    ).values():
                        rows.extend(frame.to_dict("records"))
                else:
                    rows = feeds.parse(path.read_bytes(), dict(format="jsonl"))
                sid = feeds.ingest_rows(db, "模拟", rows, {k: k for k in rows[0]})
            else:
                from consumer_intelligence.volume import ingest

                sid = ingest(db, path, "模拟")["sid"]
        finally:
            stop.set()
            worker.join()
        elapsed = time.perf_counter() - start
        start = time.perf_counter()
        counts = db.execute(
            "SELECT original,count(*) FROM observation WHERE sample_id=? GROUP BY original",
            (sid,),
        ).fetchall()
        print(
            json.dumps(
                dict(
                    input=path.suffix,
                    legacy=legacy,
                    rows=sum(r[1] for r in counts),
                    seconds=round(elapsed, 3),
                    group_ms=round((time.perf_counter() - start) * 1000, 2),
                    peak_mib=round(
                        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                        / (1048576 if sys.platform == "darwin" else 1024),
                        1,
                    ),
                    reads=len(waits),
                    errors=errors,
                    read_max_ms=round(max(waits, default=0) * 1000, 1),
                )
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--generate", type=int)
    parser.add_argument("--legacy", action="store_true")
    args = parser.parse_args()
    if args.generate:
        args.path.mkdir(parents=True, exist_ok=True)
        generate(args.path, args.generate)
    else:
        measure(args.path, args.legacy)
