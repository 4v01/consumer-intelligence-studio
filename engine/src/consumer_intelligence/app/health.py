"""Cheap offline status checks, no installations, imports of optional libraries or probes."""

from contextlib import closing
from importlib.util import find_spec
import sqlite3
from ..searxng import endpoint


def configured(folder):
    path = folder / "searxng.url"
    return path.read_text(encoding="utf8").strip() if path.is_file() else ""


def configure(folder, value):
    path = folder / "searxng.url"
    if value.strip():
        path.write_text(endpoint(value), encoding="utf8")
    else:
        path.unlink(missing_ok=True)


def status(folder):
    try:
        with closing(
            sqlite3.connect(
                (folder / "research.db").resolve().as_uri() + "?mode=ro",
                uri=True,
                timeout=0.3,
            )
        ) as db:
            db.execute("SELECT id FROM project LIMIT 1").fetchone()
        ready = True
    except sqlite3.Error:
        ready = False
    return dict(
        sqlite=ready,
        searxng=bool(configured(folder)),
        **{
            k: find_spec(k) is not None
            for k in ("playwright", "ahocorasick_rs", "umap", "sentence_transformers")
        }
    )
