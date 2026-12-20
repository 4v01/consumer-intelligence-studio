"""Export a saved Deck Composer layout with native editable PowerPoint charts.

Basic charts (bar/column, line, pie/doughnut) are real OOXML chart objects.
Complex visualisations (Axes3D, scatter, heatmap, text evidence, ML embeddings)
remain high-resolution images.
"""

from __future__ import annotations
import argparse, json, io, warnings, threading
from consumer_intelligence.workbench import load
from consumer_intelligence.exchange import client_snapshot, analyze_request
from consumer_intelligence.sentiment_review import apply_reviews
from collections import Counter, defaultdict
from pathlib import Path
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parents[1]
_PLOT_LOCK = threading.Lock()
COLORS = ["B64C3D", "8392A3", "287A59", "9A681D", "B9BBC4", "0066CC"]
BASIS_LABELS = {"sentiment_c": "TI 原始情感", "revised_sentiment": "TU 历史复验"}
SUPPORTED = {
    "rank",
    "platform",
    "daily",
    "line",
    "absa",
    "evidence",
    "platform_sent",
    "sentiment",
    "aspect_stack",
}


def _request(snapshot, copy):
    filters = copy.get("filters") or {}
    return {
        "schema": snapshot["exchange_schema"],
        "kind": "analysis_request",
        "snapshot_sha256": snapshot["snapshot_sha256"],
        "request_id": "native-export",
        "filters": filters,
        "pivot": {"row": "platform", "col": "sentiment", "metric": "count"},
    }


IMAGES = frozenset({"surface", "scatter", "voc"})
SCOPED = SUPPORTED | IMAGES


def _font():
    from matplotlib import font_manager
    from matplotlib.ft2font import FT2Font

    preferred = (
        "PingFang SC",
        "Microsoft YaHei",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "WenQuanYi Zen Hei",
    )
    entries = sorted(
        font_manager.fontManager.ttflist, key=lambda f: f.name not in preferred
    )
    for entry in entries:
        try:
            face = FT2Font(entry.fname)
            if all(face.get_char_index(ord(ch)) for ch in "中文声量"):
                return entry.name
        except (OSError, RuntimeError, ValueError):
            continue
    warnings.warn(
        "未找到支持中文的字体，复杂图可能缺字。请安装 Noto Sans CJK SC。",
        RuntimeWarning,
        stacklevel=2,
    )
    return "DejaVu Sans"


def _render_scoped_image(chart_id, posts, issues):
    import matplotlib
    from matplotlib.figure import Figure

    # rcParams are process-wide. Do not switch the backend or register figures in pyplot.
    with _PLOT_LOCK, matplotlib.rc_context(
        {
            "font.family": _font(),
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.unicode_minus": False,
        }
    ):
        return _plot(
            Figure(figsize=(6, 2.4), facecolor="white"), chart_id, posts, issues
        )


def _plot(fig, chart_id, posts, issues):
    postmap = {int(p["id"]): p for p in posts}
    topics = Counter(i["topic"] for i in issues)
    days = sorted({p["date"] for p in posts})
    top = [t for t, _ in topics.most_common(6)]
    if chart_id == "surface":
        z = [
            [
                sum(
                    1
                    for i in issues
                    if i["topic"] == t
                    and int(i["post_id"]) in postmap
                    and postmap[int(i["post_id"])]["date"] == d
                )
                for d in days
            ]
            for t in top
        ]
        import numpy as np
        from scipy.interpolate import PchipInterpolator

        arr = np.asarray(z, dtype=float) if z else np.zeros((0, len(days)))
        if arr.size and len(top) >= 2 and len(days) >= 2:
            xd = np.linspace(0, len(days) - 1, 70)
            yd = np.linspace(0, len(top) - 1, 70)
            zz = PchipInterpolator(
                np.arange(len(top)),
                PchipInterpolator(np.arange(len(days)), arr, axis=1)(xd),
                axis=0,
            )(yd)
            X, Y = np.meshgrid(xd, yd)
            ax = fig.add_subplot(111, projection="3d")
            ax.plot_surface(
                X, Y, zz, cmap="Blues", edgecolor="none", antialiased=True, alpha=0.94
            )
            yy, xx = np.indices(arr.shape)
            ax.scatter(xx, yy, arr, color="#163a55", s=9, depthshade=False)
            ax.set_xticks(range(len(days)), [d[5:] for d in days])
            ax.set_yticks(range(len(top)), [t[:5] for t in top])
            ax.set_zlabel("问题单元")
            ax.view_init(23, -22)
            ax.set_box_aspect((1.2, 3.0, 0.65))
        else:
            ax = fig.add_subplot(111)
            ax.imshow(arr if arr.size else [[0]], cmap="Blues", aspect="auto")
            ax.set_title("当前筛选范围 · 主题 × 日期（样本不足以绘制平滑曲面）")
            ax.set_xticks(range(len(days)), [d[5:] for d in days], rotation=25)
            ax.set_yticks(range(len(top)), [t[:8] for t in top])
        fig.suptitle(
            "Top 6 主题 × 日期 · 当前副本观察值", fontsize=10, fontweight="bold"
        )
    elif chart_id == "scatter":
        ax = fig.add_subplot(111)
        pairs = []
        for t, n in topics.most_common(8):
            subset = [i for i in issues if i["topic"] == t]
            direct = sum("亲述" in i.get("direct_evidence_types", []) for i in subset)
            pairs.append((n, 100 * direct / max(1, len(subset)), t))
        if pairs:
            ax.scatter(
                [x[0] for x in pairs], [x[1] for x in pairs], color="#0066CC", s=30
            )
            for x, y, t in pairs:
                ax.annotate(
                    t[:5], (x, y), xytext=(4, 3), textcoords="offset points", fontsize=7
                )
        ax.set_title("当前副本 · 声量 × 亲述线索")
        ax.set_xlabel("问题单元")
        ax.set_ylabel("亲述线索占比 %")
        ax.set_ylim(0, 105)
    elif chart_id == "voc":
        ax = fig.add_subplot(111)
        ax.axis("off")
        ax.set_title("当前范围 · 原帖证据片段", loc="left", fontweight="bold")
        rows = []
        for i in issues:
            for o in i.get("observations", []):
                if o.get("span"):
                    rows.append((i.get("post_id"), o.get("span")))
                if len(rows) >= 5:
                    break
            if len(rows) >= 5:
                break
        if not rows:
            ax.text(0.03, 0.8, "当前范围没有可展示的原文片段", transform=ax.transAxes)
        for j, (pid, span) in enumerate(rows):
            ax.text(
                0.03,
                0.82 - j * 0.17,
                f"#{pid}  {str(span)[:54]}",
                transform=ax.transAxes,
                fontsize=8,
                color="#1D1D1F",
                va="top",
            )
    else:
        raise ValueError("Unsupported scoped chart")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight", facecolor="white")
    buf.seek(0)
    return buf


def _chart_data(chart_id, posts, issues, aspects, basis):
    labels = []
    series = []
    typ = None
    legend = False
    sent = lambda p: (
        str(p.get("sentiment_c", p.get("original_sentiment")))
        if basis == "sentiment_c"
        else str(p.get("revised_sentiment", "9"))
    )
    if chart_id == "rank":
        c = Counter()
        for i in issues:
            c[i["topic"]] += 1
        pairs = c.most_common(8)
        labels = [k for k, v in pairs]
        series = [("问题单元", [v for k, v in pairs])]
        typ = XL_CHART_TYPE.BAR_CLUSTERED
    elif chart_id == "platform":
        c = Counter(p["platform"] for p in posts)
        pairs = c.most_common(8)
        labels = [k for k, v in pairs]
        series = [("帖子数", [v for k, v in pairs])]
        typ = XL_CHART_TYPE.BAR_CLUSTERED
    elif chart_id in ("daily", "line"):
        c = Counter(p["date"] for p in posts)
        labels = sorted(c)
        series = [("Buzz", [c[x] for x in labels])]
        typ = (
            XL_CHART_TYPE.LINE_MARKERS
            if chart_id == "line"
            else XL_CHART_TYPE.COLUMN_CLUSTERED
        )
    elif chart_id == "absa":
        c = Counter(a.get("polarity", "Unclear") for a in aspects)
        order = ["Negative", "Neutral", "Positive", "Mixed", "Unclear"]
        labels = [x for x in order if c[x]]
        series = [("属性观察", [c[x] for x in labels])]
        typ = XL_CHART_TYPE.DOUGHNUT
        legend = True
    elif chart_id == "evidence":
        c = Counter("原文片段" if i.get("has_span") else "历史编码" for i in issues)
        labels = [x for x in ("原文片段", "历史编码") if c[x]]
        series = [("问题证据", [c[x] for x in labels])]
        typ = XL_CHART_TYPE.PIE
        legend = True
    elif chart_id == "platform_sent":
        plats = [x for x, _ in Counter(p["platform"] for p in posts).most_common(6)]
        labels = plats
        keys = ["-1", "0", "1", "2", "9"]
        names = {"-1": "负面", "0": "中性", "1": "正面", "2": "混合", "9": "不明确"}
        pc = Counter((p["platform"], sent(p)) for p in posts)
        series = [
            (names[k], [pc[(x, k)] for x in plats])
            for k in keys
            if any(pc[(x, k)] for x in plats)
        ]
        typ = XL_CHART_TYPE.COLUMN_STACKED
        legend = True
    elif chart_id == "sentiment":
        keys = ["-1", "0", "1", "2", "9"]
        names = {"-1": "负面", "0": "中性", "1": "正面", "2": "混合", "9": "不明确"}
        c = Counter(sent(p) for p in posts)
        labels = [names[k] for k in keys if c[k]]
        series = [("当前情感", [c[k] for k in keys if c[k]])]
        typ = XL_CHART_TYPE.DOUGHNUT
        legend = True
    elif chart_id == "aspect_stack":
        c = defaultdict(Counter)
        for a in aspects:
            c[a.get("aspect", "未分类")][a.get("polarity", "Unclear")] += 1
        labels = [
            x
            for x, _ in Counter(a.get("aspect", "未分类") for a in aspects).most_common(
                7
            )
        ]
        keys = ["Negative", "Neutral", "Positive", "Mixed", "Unclear"]
        series = [
            (k, [c[x][k] for x in labels]) for k in keys if any(c[x][k] for x in labels)
        ]
        typ = XL_CHART_TYPE.COLUMN_STACKED
        legend = True
    if not labels or not series or not any(any(v for v in vals) for _, vals in series):
        return None
    return typ, labels, series, legend


def _style_chart(chart, typ, legend):
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(8)
    chart.has_title = False
    chart.chart_style = 10
    if typ in (XL_CHART_TYPE.PIE, XL_CHART_TYPE.DOUGHNUT):
        plot = chart.plots[0]
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.show_percentage = True
        dl.show_value = False
        dl.font.size = Pt(9)
        for i, point in enumerate(chart.series[0].points):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = RGBColor.from_string(
                COLORS[i % len(COLORS)]
            )
    else:
        try:
            chart.value_axis.minimum_scale = 0
            chart.value_axis.tick_labels.font.size = Pt(8)
            chart.value_axis.has_major_gridlines = True
            chart.category_axis.tick_labels.font.size = Pt(8)
        except Exception:
            pass
        for i, ser in enumerate(chart.series):
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = RGBColor.from_string(
                COLORS[i % len(COLORS)]
            )
            try:
                ser.format.line.color.rgb = RGBColor.from_string(
                    COLORS[i % len(COLORS)]
                )
            except Exception:
                pass


def export(
    layout_path: Path, target: Path, snapshot=None, *, root=ROOT, report_dir=None
):
    root = Path(root)
    assets = Path(report_dir) if report_dir is not None else root / "case/report"
    if snapshot is None:
        data, _ = load(root)
        snapshot = client_snapshot(data)
    layout = json.loads(layout_path.read_text(encoding="utf8"))
    if (
        layout.get("schema") != "ci.deck.v3"
        or layout.get("snapshot") != snapshot["snapshot_sha256"]
    ):
        raise ValueError("Layout schema or data snapshot is stale")
    copy = layout.get("copy") or {}
    if copy.get("snapshot") != snapshot["snapshot_sha256"] or copy.get("kind") not in (
        "full",
        "filtered",
    ):
        raise ValueError("Invalid report copy")
    if snapshot.get("raw_only"):
        raise ValueError("Use Quick Delivery for raw-only reports")
    snapshot = apply_reviews(snapshot, copy.get("reviews", []))
    filters = copy.get("filters") or {}
    historical_full = all(
        not v or (k == "sentiment_basis" and v == "revised_sentiment")
        for k, v in filters.items()
    )
    if copy["kind"] == "full" and (snapshot.get("reviews") or not historical_full):
        raise ValueError("A full master requires the unfiltered historical snapshot")
    result = analyze_request(snapshot, _request(snapshot, copy))
    ids = set(result["post_ids"])
    posts = [p for p in snapshot["posts"] if int(p["id"]) in ids]
    f = copy.get("filters") or {}
    basis = f.get("sentiment_basis") or "revised_sentiment"
    issues = [
        i
        for i in snapshot["issues"]
        if int(i["post_id"]) in ids
        and (not f.get("topic") or i["topic"] == f["topic"])
        and (
            not f.get("subtopic") or f["subtopic"] in (i.get("subtopics") or ["未细分"])
        )
        and (
            not f.get("evidence")
            or ("span" if i.get("has_span") else "historical") == f["evidence"]
        )
    ]
    aspects = [a for a in snapshot["aspects"] if int(a["post_id"]) in ids]
    manifest = json.loads(
        (assets / "composer_manifest.json").read_text(encoding="utf8")
    )
    catalog = {
        x["id"]: x
        for x in json.loads((assets / "catalog.json").read_text(encoding="utf8"))
    }
    edits = layout.get("edits") or {}
    if not edits and copy["kind"] == "full":
        edits = {
            "rank": "rank",
            "surface": "surface",
            "scatter": "scatter",
            "voc": "evidence",
            "sentiment": "sentiment",
            "daily": "line",
        }
    if not isinstance(edits, dict):
        raise ValueError("Invalid chart mapping")
    if set(edits) - {s["id"] for s in manifest["slots"]}:
        raise ValueError("Unknown slot in layout")
    if any(
        not isinstance(v, str)
        or (v not in catalog and not (copy["kind"] == "filtered" and v in IMAGES))
        for v in edits.values()
    ):
        raise ValueError("Unknown chart in layout")
    if copy["kind"] == "filtered":
        if (
            set(edits) != {s["id"] for s in manifest["slots"]}
            or set(edits.values()) - SCOPED
        ):
            raise ValueError(
                "Filtered layouts require a scope-safe chart in every slot"
            )
    title = str(layout.get("title", ""))[:65]
    subtitle = str(layout.get("subtitle", ""))[:90]
    actions = layout.get("actions", [])
    if not isinstance(actions, list) or len(actions) != 3:
        raise ValueError("Three action lines are required")
    prs = Presentation(assets / "TU_Deck.pptx")
    slide = prs.slides[0]
    shape_by_id = {s.shape_id: s for s in slide.shapes}
    # Replace only chart slot contents; all untouched master shapes remain native/editable.
    for slot in manifest["slots"]:
        chart_id = edits.get(slot["id"])
        if not chart_id:
            continue
        for sid in slot["ids"]:
            sh = shape_by_id.get(sid)
            if sh is not None:
                sh._element.getparent().remove(sh._element)
        x, y, w, h = slot["x"], slot["y"], slot["w"], slot["h"]
        title_h = 0.17
        native = _chart_data(chart_id, posts, issues, aspects, basis)
        if native and chart_id in SUPPORTED:
            tb = slide.shapes.add_textbox(
                Inches(x), Inches(y), Inches(w), Inches(title_h)
            )
            tf = tb.text_frame
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            run = tf.paragraphs[0].add_run()
            run.text = catalog[chart_id]["title"] + (
                "（探索）" if catalog[chart_id]["group"] == "机器学习探索" else ""
            )
            run.font.name = "Microsoft YaHei"
            run.font.size = Pt(8.5)
            run.font.bold = True
            run.font.color.rgb = RGBColor.from_string("1D1D1F")
            typ, cats, series, legend = native
            cd = CategoryChartData()
            cd.categories = cats
            for name, vals in series:
                cd.add_series(name, vals)
            chart = slide.shapes.add_chart(
                typ,
                Inches(x),
                Inches(y + title_h),
                Inches(w),
                Inches(max(0.2, h - title_h)),
                cd,
            ).chart
            _style_chart(chart, typ, legend)
        else:
            # Filtered complex charts must be regenerated from the locked copy, never reused from full-snapshot cache.
            if copy["kind"] == "filtered" and chart_id in IMAGES and issues:
                image_stream = _render_scoped_image(chart_id, posts, issues)
                if image_stream is None:
                    raise ValueError("Unable to render scoped image chart")
                slide.shapes.add_picture(
                    image_stream,
                    Inches(x),
                    Inches(y),
                    width=Inches(w),
                    height=Inches(h),
                )
            elif copy["kind"] == "filtered" or chart_id in SUPPORTED:
                box = slide.shapes.add_textbox(
                    Inches(x), Inches(y), Inches(w), Inches(h)
                )
                box.text_frame.text = "当前范围无数据"
                box.text_frame.paragraphs[0].font.size = Pt(10)
            else:
                # Full-snapshot complex chart images already contain their own title and annotation.
                img = assets / catalog[chart_id]["file"]
                if not img.exists():
                    raise FileNotFoundError(img)
                slide.shapes.add_picture(
                    str(img), Inches(x), Inches(y), width=Inches(w), height=Inches(h)
                )

    # Keep the authored report text and update fixed KPI/source fields for the selected copy.
    def set_text(shape_id, text):
        sh = shape_by_id.get(shape_id)
        if sh is None or not sh.has_text_frame:
            return
        p = sh.text_frame.paragraphs[0]
        if p.runs:
            p.runs[0].text = str(text)
            [setattr(r, "text", "") for r in p.runs[1:]]
        else:
            p.text = str(text)

    # Refresh KPI fields whenever the selected basis differs from the master default.
    if copy["kind"] == "filtered" or basis == "sentiment_c":
        n = len(posts)
        neg = (
            sum(
                str(p.get("sentiment_c", p.get("original_sentiment"))) == "-1"
                for p in posts
            )
            if basis == "sentiment_c"
            else sum(str(p.get("revised_sentiment")) == "-1" for p in posts)
        )
        families = [set(map(int, e["members"])) & ids for e in snapshot["events"]]
        visible = sum(bool(m) for m in families)
        members = sum(map(len, families))
        review_note = (
            f" · 含 {len(snapshot['reviews'])} 条人工情感复核"
            if snapshot.get("reviews")
            else ""
        )
        basis_label = (
            "TU 含人工复核"
            if basis == "revised_sentiment" and review_note
            else BASIS_LABELS[basis]
        )
        for sid, val in [
            (3, "TU · 筛选副本"),
            (24, visible),
            (25, f"{members} 条可见成员"),
            (189, f"{visible} 个家族 / {members} 帖"),
            (190, "仅限历史家族的当前可见成员。"),
            (198, "Source: AC Quiz · 当前筛选范围" + review_note),
            (8, n),
            (11, basis_label),
            (12, "—" if not n else f"{neg/n:.1%}"),
            (16, len({i["post_id"] for i in issues})),
            (17, f"{len(issues)} 帖×主题单元"),
            (20, len({a["post_id"] for a in aspects})),
            (21, f"{len(aspects)} 项定向观察"),
        ]:
            set_text(sid, val)
    set_text(manifest["title_id"], title)
    set_text(manifest["subtitle_id"], subtitle)
    for sid, val in zip(manifest["action_ids"], actions):
        set_text(sid, str(val)[:35])
    for sid, slots, title_text in zip(
        manifest["panel_ids"],
        (("rank", "surface"), ("scatter", "voc"), ("sentiment", "daily")),
        ("01  规模与主题分析", "02  消费者洞察分析", "03  情感与传播分析"),
    ):
        if layout.get("edits") and any(slot in edits for slot in slots):
            set_text(sid, title_text)
    target.parent.mkdir(parents=True, exist_ok=True)
    prs.save(target)
    return {
        "output": str(target),
        "posts": len(posts),
        "native_charts": sum(s.has_chart for s in slide.shapes),
        "image_charts": sum(s.shape_type == 13 for s in slide.shapes),
        "basis": basis,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--report-dir", type=Path)
    p.add_argument("--layout", type=Path, required=True)
    p.add_argument(
        "--out", type=Path, default=ROOT.parent / "delivery/TU_Native_Deck.pptx"
    )
    a = p.parse_args()
    print(
        json.dumps(
            export(a.layout, a.out, root=a.root, report_dir=a.report_dir),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
