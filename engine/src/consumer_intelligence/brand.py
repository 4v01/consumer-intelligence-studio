"""Aggregate survey input; bases belong to estimates, never to social posts."""

import math
from . import feeds

CORE = ["第一提及", "无提示认知", "提示认知", "熟悉", "考虑", "偏好", "主要使用"]


def read(raw, fmt):
    if fmt not in ("csv", "xlsx"):
        raise ValueError("请使用 CSV 或 XLSX")
    rows = feeds.parse(raw, {"format": fmt})
    output = []
    seen = set()
    for i, row in enumerate(rows, 2):
        wave, brand, segment, metric, base, value = [
            str(row.get(k, "")).strip()
            for k in ("波次", "品牌", "人群", "指标", "基数", "百分比")
        ]
        if (
            not all([wave, brand, segment, metric])
            or not base.isdecimal()
            or int(base) <= 0
        ):
            raise ValueError(f"第 {i} 行缺少维度或正整数基数")
        if metric not in CORE and not (
            metric.startswith(("形象/", "障碍/")) and len(metric) > 3
        ):
            raise ValueError(f"第 {i} 行的指标不在模板中")
        key = (wave, brand, segment, metric)
        if key in seen:
            raise ValueError(f"第 {i} 行重复，请分开波次或人群")
        seen.add(key)
        try:
            v = float(value.removesuffix("%"))
        except ValueError:
            raise ValueError(f"第 {i} 行请填 0–100 的百分数")
        if not math.isfinite(v) or not 0 <= v <= 100:
            raise ValueError(f"第 {i} 行比例越界")
        output.append([*key, int(base), v])
    if not any(x[2] == "总体" for x in output):
        raise ValueError("请至少提供一条总体数据")
    return output
