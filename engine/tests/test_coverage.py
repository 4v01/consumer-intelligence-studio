import sys
from pathlib import Path
from contextlib import closing
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from workspace import open_db
from consumer_intelligence import feeds, coverage, monitor


def test_coverage_contract(tmp_path):
    with closing(open_db(tmp_path)) as db:
        rows = coverage.summary(db)
        assert len(rows) == 11 and sum(r["mode"] != "外部接入" for r in rows) == 6
        assert not any(r["sid"] for r in rows)

        def ingest(project, platform, text, date):
            batch = [
                dict(source=platform, external_id="1", content=text, pub_time=date),
                dict(
                    source=platform, external_id="1", comment_id="C1", content="reply"
                ),
            ]
            return feeds.ingest_rows(
                db, project, batch, {k: k for r in batch for k in r}
            )

        ingest("one", "Bilibili", "first", "")
        sid = ingest("one", "Bilibili", "second", "2025-10-15")
        ingest("two", "other", "new", "")

        def lookup(project, key):
            return next(r for r in coverage.summary(db, project) if r["name"] == key)

        b = lookup("one", "B站")
        assert (b["sid"], b["aliases"], b["posts"], b["comments"], b["missing"]) == (
            sid,
            ["Bilibili"],
            1,
            1,
            1,
        )
        assert not lookup("two", "B站")["sid"]
        assert lookup("", "other")["group"] == "其他"
        assert not any(r["sid"] for r in coverage.summary(db, "' OR 1=1 --"))
        with db:
            db.execute(
                "INSERT INTO comment(item_id,external_id,published) SELECT id,'C1','' FROM item WHERE external_id='1' AND platform_id=(SELECT id FROM platform WHERE name='Bilibili')"
            )
        assert lookup("one", "B站")["comments"] == 1


def test_redacted_monitor(tmp_path, monkeypatch):
    with closing(open_db(tmp_path)) as db:
        (tmp_path / "sources.json").write_text(
            json.dumps([{"url": "https://example.invalid/private", "project": "one"}])
        )

        def fail(job):
            raise ValueError("secret" + job["url"])

        monkeypatch.setattr(monitor, "fetch", fail)
        errors = []
        assert "失败 1" in monitor.scan(db, tmp_path, errors)
        assert errors[0][0].endswith("接口 1")
        assert "secret" not in str(errors) and "private" not in str(errors)
