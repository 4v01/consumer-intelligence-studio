"""Opt-in immutable Parquet copies for repeated offline aggregates."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import pandas as pd


def freeze(database, sid, destination):
    import duckdb

    target = Path(destination).resolve()
    if target.exists():
        raise FileExistsError(target)
    with TemporaryDirectory(dir=target.parent) as tmp, closing(
        sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
    ) as db, duckdb.connect(config={"threads": 2, "memory_limit": "512MB"}) as engine:
        cursor = db.execute(
            """SELECT o.revision_id,coalesce(nullif(substr(o.published,1,7),''),'unknown'),p.name,o.original
        FROM observation o JOIN revision r ON r.id=o.revision_id JOIN item i ON i.id=r.item_id JOIN platform p ON p.id=i.platform_id WHERE o.sample_id=?""",
            (sid,),
        )
        output = Path(tmp) / "snapshot"
        for n, rows in enumerate(iter(lambda: cursor.fetchmany(50000), [])):
            frame = pd.DataFrame(rows, columns=["revision", "month", "source", "label"])
            frame["label"] = frame.label.astype("Int8")
            engine.register("batch", frame)
            engine.execute(
                f"""COPY (SELECT * FROM batch) TO ? (FORMAT PARQUET, PARTITION_BY (month), OVERWRITE_OR_IGNORE,FILENAME_PATTERN 'batch{n}_{{i}}')""",
                [str(output)],
            )
        if not output.exists():
            raise ValueError("空批次")
        output.rename(target)


def summary(destination):
    import duckdb

    with duckdb.connect() as engine:
        return engine.execute(
            "SELECT month,source,label,count(*) FROM read_parquet(?,hive_partitioning=true) GROUP BY ALL ORDER BY ALL",
            [str(Path(destination) / "month=*" / "*.parquet")],
        ).fetchall()
