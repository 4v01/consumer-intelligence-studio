from contextlib import closing
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from workspace import open_db
from consumer_intelligence.monitor import Monitor, scan


def test_scan_breakdown(tmp_path):
    with closing(open_db(tmp_path)) as db:
        inbox = tmp_path / "inbox"
        inbox.mkdir(exist_ok=True)
        (inbox / "input.csv").write_text(
            "source,external_id,content\n微博,1,测试内容\n", encoding="utf8"
        )
        counts = {}
        assert "新增 1" in scan(db, tmp_path)
        assert "重复 1" in scan(db, tmp_path, breakdown=counts)
        assert counts == {"unchanged_inputs": 1}


def test_safe_failure_history(tmp_path):
    def locked(folder):
        raise sqlite3.OperationalError("database is locked /private/file")

    m = Monitor.__new__(Monitor)
    m.folder, m.open_db, m.recent = tmp_path, locked, []
    for _ in range(12):
        m.run_once()
    assert len(m.recent) == 10
    assert "OperationalError" in m.last and "/private" not in str(m.recent)
