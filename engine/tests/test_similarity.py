"""The optional native wheel must agree with the pure Python reference."""
import random

import pytest

from consumer_intelligence import research


@pytest.mark.skipif(research.native_match is None, reason="install ./native for parity")
def test_native_parity():
    rng = random.Random(551)
    texts = ["", "短句", "🌷" * 18, "珠宝的设计让我想起了塞纳河畔的春天和花园"]
    posts = [
        (rng.choice(texts) + str(i % 5), rng.choice(["", "", "a", "b"]))
        for i in range(180)
    ]
    for sample in [
        [], posts, [(str(i), "") for i in range(25)],
        [("", str(i // 80)) for i in range(2100)],
    ]:
        assert research.native_match(sample) == research.python_match(sample)
