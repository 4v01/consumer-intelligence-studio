"""Compare end-to-end project queries on a temporary 10,000-comment fixture."""

from statistics import median
from pathlib import Path
from tempfile import TemporaryDirectory
from timeit import repeat
from unittest.mock import patch
from workspace import open_db, download, research

with TemporaryDirectory() as tmp:
    db = open_db(Path(tmp))
    db.execute("INSERT INTO project(name) VALUES ('synthetic')")
    db.execute("INSERT INTO sample(project_id,checksum) VALUES(1,'fixture')")
    db.execute("INSERT INTO platform(name) VALUES('测试')")
    db.execute("INSERT INTO item(platform_id,external_id) VALUES(1,'post:1')")
    db.execute(
        "INSERT INTO revision(item_id,fingerprint,headline,content) VALUES(1,'one','七夕送礼','礼物推荐')"
    )
    db.execute("INSERT INTO observation VALUES(1,1,'','',NULL)")
    db.executemany(
        "INSERT INTO comment(item_id,external_id,published) VALUES(1,?,'')",
        ((str(i),) for i in range(10000)),
    )
    db.executemany(
        "INSERT INTO comment_snapshot VALUES(?,'2025-01-02',?,NULL)",
        (
            (i, ("Soin Love" if i % 100 == 0 else "其他项链") + " 送礼搭配建议" * 10)
            for i in range(1, 10001)
        ),
    )
    db.commit()

    def run():
        report = research.report(db, dict(sid=1, terms=["SOINLOVE"]), download)
        assert report["hits"] == 100 and report["comments"] == 10000
        return report["indexed"]

    research.sync_index(db)
    indexed = run()
    for mode in ("index", "scan"):
        with patch.object(
            research,
            "index_ready",
            research.index_ready if mode == "index" else lambda db: False,
        ):
            print(
                mode,
                run(),
                round(median(repeat(run, number=1, repeat=7)) * 1000, 2),
                "ms",
            )
    db.close()
