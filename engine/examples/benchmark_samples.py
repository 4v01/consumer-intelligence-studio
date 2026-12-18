"""Measure cold and cached home-page counts on ten temporary synthetic batches."""

from contextlib import closing
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from timeit import repeat

from workspace import feeds, open_db, samples


def benchmark(db):
    for start in range(0, 10000, 1000):
        rows = [
            dict(
                source="微博",
                external_id=str(i),
                content="送礼搭配建议，好看但有点贵，想看看实物。" * 4 + str(i),
                sentiment_c=str(i % 3 - 1),
            )
            for i in range(start, start + 1000)
        ]
        feeds.ingest_rows(db, "模拟", rows, {k: k for k in rows[0]})
    cache = {}
    assert samples(db) == samples(db, cache) == samples(db, cache)
    for label, counts in (("cold", None), ("warm", cache)):
        times = repeat(lambda: samples(db, counts), number=1, repeat=5)
        print(label, round(median(times) * 1000, 1), "ms")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, closing(open_db(Path(tmp))) as db:
        benchmark(db)
