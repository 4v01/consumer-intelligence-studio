import base64, csv, io, json, zipfile
from contextlib import closing
import numpy as np
import pytest
from consumer_intelligence import (
    intake,
    model_runner as models,
    sentiment_tuning as tuning,
)
from consumer_intelligence.app import workspace as w, sentiment as s


@pytest.fixture
def batch(tmp_path):
    with closing(w.open_db(tmp_path)) as db:
        rows = [
            dict(source="站点", external_id=str(i), content=text, sentiment_c=c)
            for i, (text, c) in enumerate(
                [
                    ("普通记录", "0"),
                    ("不错 13800138000 @张三 https://example.org/abc", ""),
                    ("好看但太贵", ""),
                    ("质量真好，才戴了三天就掉钻了。", "1"),
                    ("品牌合作 点击购买", "1"),
                ]
            )
        ]
        sid = w.feeds.ingest_rows(db, "模拟", rows, {k: k for k in rows[0]})

        def call(action, **kw):
            return s.handle(
                db,
                tmp_path,
                dict(action=action, sid=sid, target="珠宝", **kw),
                w.download,
                w.records,
                w.validate,
            )

        yield db, sid, call


def parts(call):
    body, _ = call("export", size=1)
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        assert "珠宝" in z.read("02_Prompt.txt").decode()
        return [
            next(csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig"))))
            for n in z.namelist()
            if n.startswith("01")
        ]


def answer(row, **extra):
    data = dict.fromkeys(s.FIELDS, "")
    data.update(
        row_id=row["row_id"],
        label="Positive",
        reason="认可",
        sentiment_c="1",
        positive_quote="不错",
        review="0",
        relevance="相关",
    )
    data.update(extra)
    f = io.StringIO()
    out = csv.DictWriter(f, fieldnames=s.FIELDS)
    out.writeheader()
    out.writerow(data)
    return base64.b64encode(f.getvalue().encode()).decode()


def test_partial(batch):
    db, sid, call = batch
    files = parts(call)
    assert (
        len(files) == 4
        and "138" not in str(files)
        and "张三" not in str(files)
        and "http" not in str(files)
    )
    assert list(files[0]) == ["row_id", "headline", "content"]
    a = answer(files[0])
    b = answer(
        files[1],
        label="Mixed",
        positive_quote="好看",
        negative_quote="太贵",
        sentiment_c="",
    )
    with pytest.raises(ValueError):
        call("merge", provider="GPT", files=[a, answer(files[1])])
    assert not db.execute("select count(*) from external_review").fetchone()[0]
    v = call("merge", provider="Gemini", files=[b])["run"]
    assert call("preview")["count"] == 3
    with pytest.raises(ValueError):
        call("merge", provider="GPT", files=[b])
    with pytest.raises(ValueError):
        call("merge", provider="GPT", files=[a, a])
    v2 = call("merge", provider="Skill", files=[a])["run"]
    assert w.download(db, sid, "frame", v).iloc[1].label == "Unclear"
    assert list(w.download(db, sid, "frame", v2).label[:3]) == [
        "Neutral",
        "Positive",
        "Mixed",
    ]
    trace = json.loads(call("trace")[0])["rows"]
    assert [r[-1]["source"] for r in trace.values()][:3] == [
        "original",
        "Skill",
        "Gemini",
    ]
    assert w.samples(db)[0]["providers"][str(v2)] == "Skill"


def test_human_wins(batch, monkeypatch):
    db, sid, call = batch
    data = w.download(db, sid, "frame", 0)
    row = data.iloc[1]
    first = parts(call)[0]
    intake.save(
        db,
        dict(
            sid=sid,
            run=0,
            version=0,
            row_id=row.row_id,
            reviewer="测试",
            reason="忽略",
            evidence="",
            verdict="exclude",
        ),
        data,
    )
    with pytest.raises(ValueError):
        call("merge", provider="GPT", files=[answer(first)])
    seen = []

    def fake(base, path, body):
        task = json.loads(body["messages"][1]["content"])
        seen.append(task["content"])
        r = dict(
            post_id=task["post_id"],
            fingerprint=task["fingerprint"],
            label="Negative",
            reason="不满",
            evidence_span="太贵",
        )
        return {"choices": [{"message": {"content": json.dumps(r)}}]}

    monkeypatch.setattr(models, "local_json", fake)
    v = call("local", model="test", base=models.LOCAL_ENDPOINTS["MLX"])["run"]
    assert seen == ["好看但太贵"]
    result = intake.apply(db, sid, v, w.download(db, sid, "frame", v))
    assert result["rows"][1]["verdict"] == "exclude"
    trace = json.loads(call("trace")[0])["rows"]
    assert trace[data.iloc[2].row_id][-1]["raw"]["prompt_version"] == "1.2.0"
    with pytest.raises(ValueError):
        call("local", model="test", base=models.LOCAL_ENDPOINTS["MLX"])
    assert call("preview")["run"] == v


def test_adapters():
    for k, v in s.LABELS.items():
        env = s.envelope("r", "ML", k)
        assert env["label"] == v and env["raw"] == k
        assert env["sentiment_c"] == (str(k) if k in (-1, 0, 1) else "")
    with pytest.raises(ValueError):
        s.envelope("r", "ML", 4)
    with pytest.raises(ValueError):
        s.envelope("r", "human_review", {"row_id": "z", "verdict": "1"})
    for endpoint in (
        "https://example.org/v1",
        "http://127.0.0.1:80@evil.com/v1",
        "http://localhost:80/other",
    ):
        with pytest.raises(ValueError):
            models.local_url(endpoint)


def test_temperature():
    z = np.array([[8.0, 0.0], [0.0, 8.0], [0.0, 8.0]])
    assert tuning.temperature(z, [0, 1, 0], [0, 1]) > 1


def test_gold(tmp_path):
    pytest.importorskip("gensim")
    path = tmp_path / "gold.csv"
    with path.open("w", encoding="utf8") as f:
        print("target,split,group,text,label", file=f)
        for split in ("train", "cal", "test"):
            for label, word in s.LABELS.items():
                for n in range(2):
                    print(
                        f"珠宝,{split},{split}{word}{n},模拟{word}珠宝{split}{n},{label}",
                        file=f,
                    )
    report, scores = tuning.trained_screen(path, "珠宝", ["珠宝"])
    assert (
        report["sizes"] == [10, 10, 10]
        and 0 <= report["macro_f1"] <= 1
        and scores[0][0] in s.LABELS
    )
    path.write_text(path.read_text().replace("calNegative0,", "trainNegative0,"))
    with pytest.raises(ValueError, match="跨集合"):
        tuning.trained_screen(path, "珠宝", ["珠宝"])
