"""Check saved chart metadata before offering editable export."""

from consumer_intelligence import drafts
import sqlite3
import pytest


def test_invalid_chart_is_rejected():
    db = sqlite3.connect(":memory:")
    page = dict(
        title="test",
        caption="",
        source="",
        notes="",
        img="data:image/png;base64,",
        native={"labels": ["Q1"], "series": [{"values": ["bad"]}]},
    )
    with pytest.raises(ValueError):
        drafts.handle(
            db, dict(project=0, version=0, body=dict(inputs=[0] * 7, pages=[page]))
        )
    db.close()
