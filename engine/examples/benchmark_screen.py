"""Time source screening only. Read a local Studio file without printing its text."""

import argparse
import json
from pathlib import Path
from statistics import median
from timeit import repeat
from consumer_intelligence.screening import ENGINE, screen

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    pairs = [
        (r.get("headline", ""), r.get("body") or r.get("content", ""))
        for r in json.loads(args.capture.read_text(encoding="utf-8-sig"))["rows"]
    ]
    if not pairs or ENGINE is None:
        raise SystemExit("需要非空的作品文件和 fast 可选依赖")

    def run(engine):
        return [screen(*p, engine=engine) for p in pairs]

    assert run(ENGINE) == run(None)
    n = max(1, 10000 // len(pairs))
    print("rows per round", len(pairs) * n)
    for name, engine in [("Python", None), ("Rust", ENGINE)]:
        print(
            name,
            "median seconds",
            round(median(repeat(lambda: run(engine), number=n, repeat=5)), 4),
        )
