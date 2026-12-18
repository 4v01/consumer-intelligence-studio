"""Local inputs shared by the assembly gallery and spreadsheet exports."""

import io, math, re
from collections import Counter
from datetime import datetime
from xlsxwriter import Workbook
from .report_data import source
from . import market_plan

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PALETTES = {
    "rose": ("#7C3151", "#BF8054", "#F9EDF2"),
    "jade": ("#11554E", "#BC873F", "#E7F4EF"),
    "studio": ("#393E81", "#546CE5", "#EEF0FF"),
}


def terms(db, req, download):
    import jieba

    if req["source"] == "paste":
        texts = [req["text"]]
        scope = "粘贴文本"
    else:
        table = source(db, req, download)
        fields = [
            table.columns.index(c)
            for c in ("标题", "正文", "评论内容")
            if c in table.columns
        ]
        if not fields:
            raise ValueError("请选择主帖或评论")
        texts = [
            " ".join(dict.fromkeys(r[j] for j in fields if r[j])) for r in table.rows
        ]
        scope = table.scope
    if sum(map(len, texts)) > 2_000_000:
        raise ValueError("文本超过 200 万字，请缩小样本")
    ignore = set(re.split(r"[\s,，、]+", req.get("stop", "").lower()))
    freq = Counter()
    for text in texts:
        tokens = [
            w
            for w in jieba.cut(text.lower())
            if w not in ignore
            and re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9·-]{2,24}", w)
            and not w.isdecimal()
        ]
        freq.update(sorted(set(tokens)) if req.get("unique") else tokens)
    if not freq:
        raise ValueError("没有符合条件的词，请检查来源或停用词")
    return dict(
        words=freq.most_common(80),
        source=scope + (" · 文档数" if req.get("unique") else " · 出现次数"),
    )


def number(v, limit=1e10):
    if type(v) not in (int, float) or not 0 <= v <= limit or not math.isfinite(v):
        raise ValueError("请填写有效非负数，比例为 0 至 100")
    return v


def sizing(model):

    rows = model["rows"]
    if not 1 <= len(rows) <= 40:
        raise ValueError("请配置 1 至 40 个细分")

    def label(s):
        if not isinstance(s, str) or not 1 <= len(s.strip()) <= 120:
            raise ValueError("请填写分组、口径和基准来源（最多 120 字）")
        return s.strip()

    if any(not isinstance(r, list) or len(r) != 9 for r in rows):
        raise ValueError("每个细分需两组各四项参数")
    names = [label(r[0]) for r in rows]
    if len(set(names)) != len(rows):
        raise ValueError("细分名称重复")
    base = number(model["base"])
    title, scope, benchmark = map(
        label, [model["title"], model["scope"], model["benchmark"]]
    )
    buf = io.BytesIO()
    with Workbook(
        buf, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        book.set_properties(
            {"author": "Consumer Intelligence Studio", "created": datetime(2026, 1, 1)}
        )
        ink, accent, pale = PALETTES[model.get("theme", "studio")]

        def fmt(bg="white", color=ink, bold=False, pattern="General"):
            return book.add_format(
                dict(
                    bg_color=bg,
                    font_color=color,
                    bold=bold,
                    font_name="Microsoft YaHei",
                    valign="vcenter",
                    num_format=pattern,
                )
            )

        head = fmt(ink, "white", True)
        note = fmt(pale)

        def numeric(edit, pct=False):
            return fmt(
                "#FFF2D4" if edit else "white",
                "#164DA2" if edit else ink,
                False,
                "0.00%" if pct else "#,##0.00",
            )

        def sheet(name, headers, hint):
            s = book.add_worksheet(name)
            s.hide_gridlines(2)
            s.freeze_panes(4, 1)
            s.set_default_row(25)
            s.set_column(0, len(headers) - 1, 19)
            s.set_column(0, 0, 26)
            s.merge_range(0, 0, 0, len(headers) - 1, title + "   /   " + name, head)
            s.merge_range(1, 0, 1, len(headers) - 1, hint, note)
            s.write_row(3, 0, headers, head)
            s.set_landscape()
            s.fit_to_pages(1, 1)
            return s

        overview = sheet(
            "总览",
            ["指标", "预测", "Benchmark", "差额", "相对差异"],
            "金额单位为元。先检查分配比例与输入完整性，再使用估算。",
        )
        raw = sheet(
            "假设",
            [
                "细分",
                "分配比例",
                "购买率",
                "年频次",
                "客单价",
                "基准占比",
                "基准购买率",
                "基准年频次",
                "基准客单价",
            ],
            "黄色为可修改假设。两组比例分别合计 100%。购买率按人数计算。",
        )
        calc = sheet(
            "细分测算",
            [
                "细分",
                "分配人数",
                "购买人数",
                "年订单",
                "年金额",
                "基准人数",
                "基准购买人数",
                "基准年订单",
                "基准年金额",
                "差额",
            ],
            "同一人数基数下逐列计算。人数和订单为期望值，保留小数。",
        )
        overview.write("A8", "共同基数（人）", head)
        overview.write("B8", base, numeric(True))
        overview.data_validation(
            "B8", dict(validate="decimal", criteria="between", minimum=0, maximum=1e10)
        )
        for i, (key, value) in enumerate(
            [("分配口径", scope), ("基准来源", benchmark)], 9
        ):
            overview.write("A" + str(i), key, head)
            overview.merge_range("B%d:E%d" % (i, i), value, note)
        end = 4 + len(rows)
        totals = [0] * 8
        for i, r in enumerate(rows, 5):
            raw.write(i - 1, 0, names[i - 5], note)
            calc.write_formula("A" + str(i), f"='假设'!A{i}", note, names[i - 5])
            for j, c in enumerate("BCDEFGHI"):
                pct = j % 4 < 2
                x = number(r[j + 1], 100 if pct else 1e10) / (100 if pct else 1)
                raw.write(i - 1, j + 1, x, numeric(True, pct))
                if j % 4 == 0:
                    value = base
                    prev = "'总览'!$B$8"
                else:
                    prev = chr(ord(c) - 1) + str(i)
                value *= x
                totals[j] += value
                calc.write_formula(
                    c + str(i), f"={prev}*'假设'!{c}{i}", numeric(False), value
                )
                if j == 3:
                    forecast = value
            calc.write_formula(f"J{i}", f"=E{i}-I{i}", numeric(False), forecast - value)
        for j, c in enumerate("BCDEFGHI"):
            raw.data_validation(
                f"{c}5:{c}{end}",
                dict(
                    validate="decimal",
                    criteria="between",
                    minimum=0,
                    maximum=1 if j % 4 < 2 else 1e10,
                ),
            )
        for i, lbl in enumerate(["年订单", "年金额"], 5):
            overview.write(f"A{i}", lbl, note)
            a, b = totals[i - 3], totals[i + 1]
            for col, ref, v in zip("BC", "DH" if i == 5 else "EI", [a, b]):
                overview.write_formula(
                    f"{col}{i}",
                    f"=SUM('细分测算'!{ref}5:{ref}{end})",
                    numeric(False),
                    v,
                )
            overview.write_formula(f"D{i}", f"=B{i}-C{i}", numeric(False), a - b)
            overview.write_formula(
                f"E{i}",
                f'=IFERROR(D{i}/C{i},"")',
                numeric(False, True),
                (a - b) / b if b else "",
            )
        overview.write("A12", "分配比例合计", head)
        for c, ref, j in [("B", "B", 1), ("C", "F", 5)]:
            total = sum(r[j] for r in rows) / 100
            if abs(total - 1) > 1e-7:
                raise ValueError("预测与基准的分配比例须分别合计 100%")
            overview.write_formula(
                c + "12", f"=SUM('假设'!{ref}5:{ref}{end})", numeric(False, True), total
            )
        overview.write("A13", "输入核对", head)
        checks = sheet(
            "核对",
            ["检查项目", "实际值", "应满足", "结果"],
            "逐条检查输入完整性及范围。若失败，请返回假设表修改。",
        )
        rules = [
            (
                "共同基数",
                "'总览'!B8",
                base,
                "非负数字",
                "AND(ISNUMBER('总览'!B8),B5>=0)",
            ),
            ("预测人群分配", "'总览'!B12", 1, "合计 100%", "ABS(B6-1)<0.0000001"),
            ("基准人群分配", "'总览'!C12", 1, "合计 100%", "ABS(B7-1)<0.0000001"),
            (
                "完整数字单元格",
                f"COUNT('假设'!B5:I{end})",
                8 * len(rows),
                str(8 * len(rows)),
                f"B8={8*len(rows)}",
            ),
            (
                "假设最小值",
                f"MIN('假设'!B5:I{end})",
                min(
                    r[j] / (100 if j in (1, 2, 5, 6) else 1)
                    for r in rows
                    for j in range(1, 9)
                ),
                "不小于零",
                "B9>=0",
            ),
            (
                "最大比例",
                f"MAX('假设'!B5:C{end},'假设'!F5:G{end})",
                max(r[j] for r in rows for j in (1, 2, 5, 6)) / 100,
                "不超过 100%",
                "B10<=1",
            ),
            (
                "差额勾稽",
                f"SUM('细分测算'!J5:J{end})-'总览'!D6",
                0,
                "差额小于一分",
                "ABS(B11)<0.01",
            ),
        ]
        for i, (key, expression, cached, expect, test) in enumerate(rules, 5):
            checks.write(f"A{i}", key, note)
            checks.write_formula(
                f"B{i}", "=" + expression, numeric(False, i in (6, 7, 10)), cached
            )
            checks.write(f"C{i}", expect)
            checks.write_formula(
                f"D{i}", f'=IFERROR(IF({test},"通过","需复核"),"需复核")', note, "通过"
            )
        overview.write_formula(
            "B13",
            f"""=IF(COUNTIF('核对'!D5:D11,"通过")=7,"通过","需复核")""",
            note,
            "通过",
        )
        overview.conditional_format(
            "B13",
            dict(
                type="cell",
                criteria="==",
                value='"需复核"',
                format=fmt("#FFDBCD", "#942939", True),
            ),
        )
        if model.get("plan") is not None:
            market_plan.extend(
                model["plan"], totals[3], sheet, numeric, head, note, overview, accent
            )
        if model.get("reference"):
            ref = model["reference"]
            overview.merge_range(
                "A11:E11",
                " · ".join(label(ref[k]) for k in ("name", "period", "scope")),
                note,
            )
        chart = book.add_chart({"type": "column"})
        for col, name, color in [(4, "预测", accent), (8, "Benchmark", ink)]:
            chart.add_series(
                dict(
                    name=name,
                    categories=["细分测算", 4, 0, end - 1, 0],
                    values=["细分测算", 4, col, end - 1, col],
                    fill=dict(color=color),
                )
            )
        chart.set_title({"name": "细分年金额 · 元"})
        overview.insert_chart("A15", chart, {"x_scale": 1.4})
    return buf.getvalue(), XLSX, "Studio-Sizing.xlsx"


def segments(req, data, review):
    """Only emit the grouped projection, never raw rows or correction reasons."""
    by = req.get("by")
    metric = req.get("metric")
    if review.final and review.pending:
        raise ValueError("请先完成全部待复核记录")
    if not review.final and not by:
        raise ValueError("请先选择行分类或设置判断列")
    dim = None if review.final else data.columns.index(by)
    index = data.columns.index(metric) if metric else None
    weights = Counter()
    for i, row in enumerate(data.rows):
        key = review.final[i] if review.final else row[dim]
        value = row[index] if metric else 1
        if key is None or type(value) not in (int, float) or value < 0:
            raise ValueError("存在空类别、负数或缺失权重，请先检查明细")
        weights[str(key)] += value
    if not sum(weights.values()) or len(weights) > 40:
        raise ValueError("需要正权重且不超过 40 个细分")
    return dict(
        label="工作簿分配假设",
        columns=["最终归类" if review.final else by, metric or "记录数"],
        rows=list(weights.items()),
    )
