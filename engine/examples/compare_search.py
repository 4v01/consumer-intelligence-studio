"""Compare a local Studio capture with a local search JSON. Never emit identifiers."""

import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def compare(studio, search):
    platform = studio["platform"]
    if platform not in ("小红书", "抖音"):
        raise ValueError("不支持的平台")
    xhs = platform == "小红书"
    pattern = re.compile(r"[0-9a-f]{24}" if xhs else r"[0-9]{15,22}")
    baseline = {
        urlsplit(row["url"]).path.rstrip("/").split("/")[-1]
        for row in studio["rows"]
    }
    if not baseline or not all(pattern.fullmatch(key) for key in baseline):
        raise ValueError("Studio 参照作品编号为空或格式错误")
    rows = search.get("data", search) if isinstance(search, dict) else search
    if isinstance(rows, dict):
        rows = rows.get("items")
    if not isinstance(rows, list):
        raise ValueError("需要搜索结果列表或原始搜索响应")
    found = {}
    skipped = 0
    for row in rows:
        card = row.get("note_card" if xhs else "aweme_info")
        if not isinstance(card, dict):
            skipped += 1
            continue
        key = str(row.get("id") if xhs else card.get("aweme_id"))
        if not pattern.fullmatch(key):
            skipped += 1
            continue
        title = (card.get("display_title") or card.get("title")) if xhs else card.get("desc")
        found[key] = found.get(key, False) or bool(str(title or "").strip())
    if rows and not found:
        raise ValueError("未识别到作品，请检查平台及返回格式")
    return {
        "Studio去重数": len(baseline),
        "外部去重数": len(found),
        "共同作品数": len(baseline.intersection(found)),
        "仅Studio": len(baseline.difference(found)),
        "仅外部": len(found.keys() - baseline),
        "外部缺标题或描述": sum(not value for value in found.values()),
        "跳过非作品或无效行": skipped,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studio", type=Path)
    parser.add_argument("search", type=Path)
    args = parser.parse_args()
    inputs = (json.loads(path.read_text(encoding="utf-8-sig")) for path in (args.studio, args.search))
    print(json.dumps(compare(*inputs), ensure_ascii=False, indent=2))
