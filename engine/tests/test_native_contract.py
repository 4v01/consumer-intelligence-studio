import json, sys
from pathlib import Path
import pytest
from pptx import Presentation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from export_native_deck import export, client_snapshot


def test_filtered_export(tmp_path):
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])
    prs.save(tmp_path / "TU_Deck.pptx")

    def write(name, data):
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf8")
        return path

    write(
        "composer_manifest.json",
        dict(
            slots=[dict(id="daily", x=1, y=1, w=3, h=2, ids=[])],
            title_id=100,
            subtitle_id=101,
            action_ids=[],
            panel_ids=[],
        ),
    )
    write(
        "catalog.json", [dict(id="daily", title="每日", group="趋势"), dict(id="bad")]
    )
    data = client_snapshot(
        dict(
            posts=[
                dict(
                    id="1",
                    platform="微博",
                    date="2025-02-01",
                    headline="ok",
                    content="test",
                    original_sentiment="1",
                    revised_sentiment="-1",
                )
            ],
            issues=[],
            aspects=[],
            events=[],
        )
    )
    h = data["snapshot_sha256"]

    def run(chart, **filters):
        layout = dict(
            schema="ci.deck.v3",
            snapshot=h,
            copy=dict(snapshot=h, kind="filtered", filters=filters),
            edits={"daily": chart},
            actions=["", "", ""],
        )
        return export(
            write("layout.json", layout),
            tmp_path / "out.pptx",
            data,
            report_dir=tmp_path,
        )

    assert run("daily")["native_charts"] == 1
    assert run("scatter", platform="其他")["native_charts"] == 0
    with pytest.raises(ValueError, match="scope-safe"):
        run("bad")
