"""Exercise rollback and compatibility with real SQLite and inline PNGs."""

import base64
import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest
from consumer_intelligence import drafts

IMAGE = (
    drafts.PNG
    + "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
KEY = "png:" + hashlib.sha256(base64.b64decode(IMAGE.split(",")[1])).hexdigest()


def body(image):
    slide = dict(
        title="测试", caption="", source="", notes="", img=image, underlay=image
    )
    return dict(pages=[slide, slide.copy()], inputs=[0] * 7)


def test_old_body_round_trips_and_migrates_on_write():
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            "create table deck_draft(project integer primary key,version integer,body text)"
        )
        with db:
            db.execute(
                "insert into deck_draft values (0,4,?)", (json.dumps(body(IMAGE)),)
            )
        got = drafts.handle(db, dict(project=0))
        assert got == dict(version=4, body=body(IMAGE))
        drafts.handle(db, dict(project=0, **got))
        assert json.loads(
            db.execute("select body from deck_draft").fetchone()[0]
        ) == body(KEY)
        assert db.execute("select count(*) from deck_image").fetchone()[0] == 1
        assert drafts.handle(db, dict(project=0))["body"] == body(IMAGE)
        with pytest.raises(ValueError):
            drafts.handle(
                db, dict(project=0, version=5, body=dict(pages=[], inputs=[]))
            )
        assert drafts.handle(db, dict(project=0)) == dict(version=5, body=body(IMAGE))
        drafts.handle(
            db, dict(project=0, version=5, body=dict(pages=[], inputs=[0] * 7))
        )
        assert not db.execute("select 1 from deck_image").fetchone()


def test_upload_missing_and_corrupt():
    with closing(sqlite3.connect(":memory:")) as db:
        req = dict(project=0, version=0)
        with pytest.raises(ValueError, match="尚未上传"):
            drafts.handle(db, dict(req, body=body(KEY)))
        with pytest.raises(ValueError, match="校验失败"):
            drafts.upload(db, dict(req, id="other", data=IMAGE))
        drafts.upload(db, dict(req, id=KEY, data=IMAGE))
        drafts.handle(db, dict(req, body=body(KEY)))
        assert drafts.handle(db, dict(project=0, resources=True))["known"] == [KEY]
        with pytest.raises(drafts.Conflict) as error:
            drafts.upload(db, dict(req, id=KEY, data=IMAGE))
        assert error.value.latest == 1


def test_only_one_concurrent_commit(tmp_path):
    path = tmp_path / "d.db"
    barrier = Barrier(2)

    def save(i):
        with closing(sqlite3.connect(path)) as db:
            version = drafts.handle(db, dict(project=0))["version"]
            barrier.wait(timeout=5)
            try:
                drafts.handle(
                    db,
                    dict(
                        project=0, version=version, body=dict(pages=[], inputs=[i] * 7)
                    ),
                )
                return "saved"
            except drafts.Conflict as e:
                assert e.latest == 1
                return "conflict"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(save, [1, 2])) == ["conflict", "saved"]
