import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from guided import options, same_target, Guided


def test_guided_target():
    name, term, targets = options(
        dict(project="珠宝", keyword="黄金 & 送礼", sites=["小红书", "抖音", "小红书"])
    )
    assert len(targets) == 2
    assert same_target(targets[0][1] + "&source=web", targets[0][1])
    assert not same_target(targets[0][1] + "extra", targets[0][1])
    assert not same_target("https://example.org/", targets[1][1])
    link = "https://www.xiaohongshu.com/explore/" + "a" * 24
    assert options(dict(project=name, post=link + "?extra=test"))[2] == [
        ("小红书", link)
    ]


@pytest.mark.parametrize(
    "bad",
    [
        dict(sites=["其他"], keyword="词"),
        dict(post="http://127.0.0.1/"),
        dict(post="https://www.douyin.com.evil.invalid/video/1234567890123456789"),
        dict(keyword="..", sites=["抖音"]),
    ],
)
def test_bad_task(tmp_path, bad):
    job = Guided(tmp_path, None)
    with pytest.raises(ValueError):
        job.control(dict(action="start", project="测试", **bad))
    assert not job.control({})["running"]
