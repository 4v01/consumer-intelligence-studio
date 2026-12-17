from datetime import datetime, timedelta, timezone
from consumer_intelligence.comment_study import trend, study
from consumer_intelligence import monitor, pulse
import pytest


def time(day):
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()


def test_event():
    series = [
        [time(i), 6, 5, 2 * (i - 6) if i < 6 else 25 - 3 * (i - 6)] for i in range(12)
    ]
    result = trend(series, time(6))
    assert result["fit"] == [25, 2, -3, -5]
    assert result["split"][0] == time(6)
    assert trend(series, time(2))["fit"] is None
    assert trend(series[:7], time(4))["split"] is None
    assert trend([[time(i), 10, 4, 10] for i in range(15)], "")["usable"] == 0
    assert trend([[time(i), 10, 9, 0] for i in range(12)], "")["split"] is None


def test_window():
    promo = ("扫码下单", 1, 5, "x")
    neg = ("工费贵", -1, 11, "x")
    pos = ("挺好", 1, 8, "x")
    groups = {
        time(0): {"a": pos},
        time(1): {"a": neg, "b": promo},
        time(1.25): {"b": promo},
        time(1.5): {"a": pos, "b": promo, "c": neg},
    }

    def rank(rows):
        return {k: 1 for k in rows}

    d = study(groups, time(1), time(1.5), rank, omit="c")
    assert d["series"][-1][4:7] == [2, 1, 100]
    assert d["cohorts"][0][1] == 1
    assert d["tracks"][0][-1] == [1, None, 1]
    assert d["rates"][-1][4:6] == [-3, -0.25]
    assert not study(groups, time(1), time(1), rank)["rates"]


def test_crawler_boundary():
    job = dict(
        adapter="xhs-comments",
        post_url="https://www.xiaohongshu.com/explore/" + "a" * 24,
    )
    with pytest.raises(ValueError) as e:
        pulse.convert(job, {"code": 3, "msg": "private"})
    assert "账号" in monitor.failure_hint(
        e.value
    ) and "private" not in monitor.failure_hint(e.value)
    for host in [
        "localhost:8000",
        "127.0.0.1:8080@evil.invalid",
        "192.168.0.1:8080",
        "127.0.0.1:80/account_list",
    ]:
        with pytest.raises(ValueError):
            monitor.fetch(
                dict(job, url="http://" + host + "/xhs/comments?id=" + "a" * 24)
            )
