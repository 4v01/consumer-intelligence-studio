from collections import Counter
from contextlib import closing
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
import workspace
from consumer_intelligence import lens, feeds, fieldwork, intake


def test_shift_endpoints():
    assert not lens.divergence(Counter(), Counter(a=1))
    assert lens.divergence(Counter(a=5), Counter(a=1))[0][-1] == 0
    assert sum(r[-1] for r in lens.divergence(Counter(a=4), Counter(b=2))) == 1


def test_mix_without_platform_change():
    cells = Counter(
        {
            (0, "甲", "主帖", "-1"): 8,
            (0, "乙", "评论", "1"): 2,
            (1, "甲", "评论", "-1"): 2,
            (1, "乙", "主帖", "1"): 8,
            (1, "乙", "主帖", "pending"): 100,
        }
    )
    result = lens.breakdown(cells)
    assert sum(r[5] for r in result) == 0
    assert sum(r[6] for r in result) == -60


def test_project_lens(tmp_path):
    rows = [
        dict(
            source="社区",
            external_id=str(i),
            content="项链 礼物 项链",
            sentiment_c="1",
            pub_time=d,
        )
        for i, d in enumerate(["2025-01-01", "2025-01-05", ""])
    ]
    rows.append(dict(rows[0], source="公众号"))
    with closing(workspace.open_db(tmp_path)) as db:
        sid = feeds.ingest_rows(db, "独立测试", rows, {k: k for k in rows[0]})

        def run(**opts):
            return lens.report(db, dict(sid=sid, **opts), workspace.download)

        a = run()
        assert a == run()
        assert a["missing"] == 1 and a["split"] == "2025-01-03"
        assert not a["topics"] and not a["edits"]
        assert sum(r[1] for r in a["mix"]) == 2
        frame = workspace.download(db, sid, "frame", 0)
        target = frame[(frame.external_id == "0") & (frame.source == "社区")].iloc[0]
        version = intake.save(
            db,
            dict(
                sid=sid,
                run=0,
                version=0,
                reviewer="W",
                row_id=target.row_id,
                verdict="-1",
                evidence="项链",
                reason="核对",
            ),
            frame,
        )
        b = run()
        assert b["run"] != a["run"]
        assert ["正面", "负面", 1] in b["edits"]
        assert db.execute(
            "SELECT manual_version FROM lens_input ORDER BY run_id"
        ).fetchall() == [(0,), (version,)]
        assert fieldwork.query(
            tmp_path / "research.db", "SELECT sum(n) FROM lens_cell GROUP BY run_id"
        )["rows"] == [["2"], ["2"]]
        with pytest.raises(ValueError):
            run(scope="评论")
        with pytest.raises(ValueError):
            run(topics=10)
        assert run(split="2025-01-05")["mix"] == b["mix"]

        assert run(restore=a["run"]) == a
        assert len(run(history=True)) == 3
        other = feeds.ingest_rows(db, "另一项目", rows, {k: k for k in rows[0]})
        assert not lens.report(db, dict(sid=other, history=True), workspace.download)
        with pytest.raises(ValueError):
            lens.report(db, dict(sid=other, restore=b["run"]), workspace.download)


def test_linear_shap_and_reliability():
    from consumer_intelligence import lens_ml

    docs = [["退货" if i % 2 else "喜欢", f"品类{i//2}"] for i in range(60)]
    labels = [i % 2 for i in range(60)]
    result = lens_ml.diagnostics(docs, labels)
    assert result["negative"] == 30
    assert sum(r[1] for r in result["bins"]) == len(docs)
    assert result["brier"] < 0.25
    assert result["ece"] == pytest.approx(
        sum(n * abs(p - q) for _, n, p, q in result["bins"]) / 60, abs=0.01
    )
    values = {w: (v, b) for w, v, b in result["shap"]}
    assert values["退货"][1] > 0 > values["喜欢"][1]
    assert values["退货"][0] == pytest.approx(values["喜欢"][0], abs=0.0001)
    assert lens_ml.diagnostics(docs[:20], labels[:20]) is None
    assert lens_ml.diagnostics([["同文"]] * 60, labels) is None
    assert lens_ml.diagnostics(docs, [0] * 60) is None


def test_calendar_river():
    import numpy as np
    from consumer_intelligence import lens_ml

    meta = [(0, "0", "2026-05-01"), (0, "1", "2026-05-01"), (1, "0", "2026-05-10")]
    result = lens_ml.river(meta, [0, 1, 2], np.array([[1, 0], [0.5, 0.5], [0, 1]]))
    assert result == [["2026-05-01", 2, 75, 25], ["2026-05-10", 1, 0, 100]]
    assert lens_ml.projection([["相同"]] * 50, [])[0] == []
