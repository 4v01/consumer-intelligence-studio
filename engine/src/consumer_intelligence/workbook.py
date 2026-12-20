"""Write local linked reports or isolated, explicitly projected data files."""

import io, math
from collections import Counter
from datetime import datetime
from xlsxwriter import Workbook
from xlsxwriter.utility import xl_col_to_name as col
from .excel_review import FIRST_DETAIL, detail_index, Review, templates
from . import marketing
from .report_data import Audit, STATUS, flat_csv, source

from .marketing import XLSX, PALETTES


def render(db, req, download):
    if req["mode"].startswith("benchmark."):
        return marketing.market_plan.library(db, req)
    if req["mode"] == "sizing":
        return marketing.sizing(req["model"])
    if req["mode"] == "terms":
        return marketing.terms(db, req, download)
    if req["mode"] in ("templates", "remove"):
        return templates(db, req)
    table = source(db, req, download)
    meta = table.describe()
    if req["mode"] == "schema":
        return meta
    if req.get("fingerprint") != meta["fingerprint"]:
        raise ValueError("数据已变化，请刷新来源再导出")
    data = table.project(req["columns"])
    mode = req["mode"]
    if mode == "csv":
        return flat_csv(data), "text/csv; charset=utf-8", "Studio-Selected.csv"
    if mode == "flat":
        return workbook(data, {}, flat=True), XLSX, "Studio-Selected.xlsx"
    if mode == "store":
        return templates(db, req, data)
    if mode in ("preview", "report", "edit", "trace", "segments"):
        audit = Audit(data, req.get("rules", []))
        review = Review(db, req, data, audit)
        if mode == "segments":
            return marketing.segments(req, data, review)
        if mode == "preview":
            return review.preview(req, data)
        if mode == "edit":
            return review.edit(db, req)
        if mode == "trace":
            index = detail_index(req["line"], len(data.rows))
            line = index + FIRST_DETAIL
            steps = Report(None, data, req, audit, review).trace(line)
            history = (
                list(
                    db.execute(
                        "SELECT created,original,choice,reason FROM excel_decision WHERE scope=? AND line=? ORDER BY id DESC",
                        (review.scope, index),
                    )
                )
                if db
                else []
            )
            return dict(steps=steps, history=history)
        return workbook(data, req, audit, review=review), XLSX, "Studio-Report.xlsx"
    raise ValueError("不支持的导出类型")


def workbook(data, req, audit=None, flat=False, review=None):
    buf = io.BytesIO()
    with Workbook(
        buf,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "strings_to_numbers": False,
        },
    ) as book:
        book.set_properties(
            {"created": datetime(2026, 1, 1), "author": "Consumer Intelligence Studio"}
        )
        if flat:
            sh = book.add_worksheet("Data")
            sh.write_row(
                0,
                0,
                data.columns,
                book.add_format(
                    {"bold": True, "font_color": "white", "bg_color": "#273A54"}
                ),
            )
            for i, row in enumerate(data.rows, 1):
                sh.write_row(i, 0, row)
            sh.freeze_panes(1, 0)
            sh.autofilter(0, 0, len(data.rows), len(data.columns) - 1)
            sh.set_column(0, len(data.columns) - 1, 22)
        else:
            Report(
                book, data, req, audit or Audit(data, req.get("rules", [])), review
            ).build()
    return buf.getvalue()


# The worksheet, trace, validation and summary use the same zero-based column map.
REVIEW_FIELDS = {
    "hits": ("命中数", 12),
    "errors": ("异常数", 12),
    "state": ("原判状态", 23),
    "original": ("原判", 25),
    "choice": ("人工修正", 20),
    "reason": ("修正理由", 42),
    "progress": ("复核进度", 18),
    "final": ("最终归类", 25),
    "baseline": ("修正时原判", 23),
}


class Report:
    def __init__(self, b, d, req, audit, review=None):
        self.review = review or Review(None, req, d, audit)
        self.book, self.data, self.audit = b, d, audit
        self.n = len(d.rows)
        self.last = self.n + FIRST_DETAIL - 1
        self.rc = {key: i for i, key in enumerate(REVIEW_FIELDS, len(audit.rules) + 1)}
        self.review_headers = [
            "明细行",
            *audit.names,
            *(v[0] for v in REVIEW_FIELDS.values()),
        ]
        self.ink, self.accent, self.pale = PALETTES[req.get("theme", "studio")]
        self.title = (
            str(req.get("title", "项目研究报告")).strip()[:70] or "项目研究报告"
        )
        self.height = 19 if req.get("compact") else 26
        self.heat = req.get("heat", True)
        self.metric = req.get("metric")
        self.target = req.get("target")
        if self.target in ("", None):
            self.target = None
        else:
            self.target = float(self.target)
            if not math.isfinite(self.target) or abs(self.target) > 1e14:
                raise ValueError("目标值无效")

        def fmt(**kw):
            if b is None:
                return None
            return b.add_format(
                {
                    "font_name": "Microsoft YaHei",
                    "font_size": 10,
                    "valign": "vcenter",
                    "font_color": "#24344C",
                    **kw,
                }
            )

        self.banner = fmt(
            bold=True, font_size=16, bg_color=self.ink, font_color="white", indent=1
        )
        self.note = fmt(
            font_color=self.ink, bg_color=self.pale, indent=1, text_wrap=True
        )
        self.head = fmt(
            bg_color=self.ink, font_color="white", bold=True, align="center"
        )
        self.base = fmt(bottom=1, bottom_color="#E6E9ED")
        self.key = fmt(bg_color=self.pale, bold=True, font_color=self.ink)
        self.input = fmt(bg_color="#FFF1CD", font_color="#2259A8", bold=True)
        self.bad = fmt(bg_color="#FDE1DB", font_color="#942939", bold=True)
        self.good = fmt(bg_color="#E1F5EC", font_color="#165946")
        self.num = fmt(num_format="#,##0.00;[Red](#,##0.00);0")
        self.pct = fmt(num_format="0.0%;[Red](0.0%);0.0%")
        self.kpi = [
            fmt(
                bold=True,
                font_size=20,
                font_color=self.ink,
                bg_color=self.pale,
                align="center",
                num_format=pattern,
            )
            for pattern in ("#,##0", "#,##0.00")
        ]
        self.metric_index = d.columns.index(self.metric) if self.metric else None
        self.values = [r[self.metric_index] if self.metric else 1 for r in d.rows]
        numbers = [v for v in self.values if v is not None]
        if not numbers or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in numbers
        ):
            raise ValueError("汇总指标需要含有效数字的数值列")
        self.total = sum(numbers)
        self.by = req.get("by")
        self.split = req.get("split")
        self.y, self.ys, self.yref = self.axis(self.by, True)
        self.x, self.xs, self.xref = self.axis(self.split, False)
        if (
            len(self.y) > 100
            or len(self.x) > 36
            or len(self.x) * len(self.y) * self.n > 12000000
        ):
            raise ValueError(
                "交叉表过大，请选择类别较少的维度，行最多 100 类，列最多 36 类"
            )
        self.counts = Counter(zip(self.ys, self.xs))
        self.groups = Counter(self.ys)
        self.sums = Counter()
        self.known = Counter()
        for k, v in zip(self.ys, self.values):
            if v is not None:
                self.sums[k] += v
                self.known[k] += 1

    def ref(self, i, sheet="明细"):
        c = col(i)
        return f"'{sheet}'!${c}${FIRST_DETAIL}:${c}${self.last}"

    def axis(self, name, primary):
        if primary and self.audit.rules:
            return (
                [*self.audit.names, STATUS[0], STATUS[2], STATUS[3]],
                self.review.final,
                self.ref(self.rc["final"], "逐行复核"),
            )
        if not name:
            return ["全部"], ["全部"] * self.n, None
        i = self.data.columns.index(name)
        values = [r[i] for r in self.data.rows]
        keys = sorted(set(values), key=lambda x: (x is None, str(x)))
        if len({str(k).lower() for k in keys}) != len(keys) or any(
            isinstance(k, str) and len(k) > 80 for k in keys
        ):
            raise ValueError("请先统一类别大小写或改用短标签")
        return keys, values, self.ref(i)

    def sheet(self, name, heading, note, widths, headers=()):
        s = self.book.add_worksheet(name)
        s.hide_gridlines(2)
        s.set_zoom(90)
        s.set_tab_color(self.ink if name in ("总览", "核对") else self.accent)
        s.set_default_row(self.height)
        s.set_row(0, 37)
        s.set_row(1, 36)
        s.set_landscape()
        s.fit_to_pages(1, 0)
        header = FIRST_DETAIL - 2 if name in ("明细", "逐行复核") else 3
        s.repeat_rows(0, header)
        s.set_footer("&LStudio   /   &A&R&P  /  &N")
        end = max(3, min(7, len(widths) - 1))
        s.merge_range(0, 0, 0, end, heading, self.banner)
        s.merge_range(1, 0, 1, end, note, self.note)
        for i, w in enumerate(widths):
            s.set_column(i, i, w)
        if headers:
            s.write_row(header, 0, headers, self.head)
        s.freeze_panes(header + 1, 1)
        return s

    def build(self):
        a, d = self.audit, self.data
        home = self.sheet(
            "总览",
            self.title,
            d.scope + "   ·   黄底可调整，蓝字为输入。改动已有明细后请查看核对页。",
            [16] * 8,
        )
        raw = self.sheet(
            "明细",
            "01    /    数据明细",
            "每行一条记录。空单元格表示未知，数字 0 保留。新增行或新类别请回工作台重新生成。",
            [
                min(
                    46,
                    max(
                        16,
                        2 * len(c) + 6,
                        26 if "时间" in c else 0,
                        38 if c in ("正文", "评论内容", "标题") else 0,
                    ),
                )
                for c in d.columns
            ],
        )
        raw.add_table(
            FIRST_DETAIL - 2,
            0,
            self.last - 1,
            len(d.columns) - 1,
            {
                "name": "Observations",
                "style": None,
                "columns": [
                    {"header": c, "header_format": self.head} for c in d.columns
                ],
            },
        )
        for i, r in enumerate(d.rows, FIRST_DETAIL - 1):
            raw.write_row(i, 0, r, self.base if i % 2 else self.note)
        if a.rules:
            self.rules()
        self.matrix()
        self.summary()
        self.checks()
        self.home(home)
        home.activate()

    def row_formulas(self, i):
        a = self.audit
        k = len(a.rules)
        index = detail_index(i, self.n)
        values = a.rows[index]
        for j, (_, idx, op, v) in enumerate(a.rules):
            ref = f"'明细'!{col(idx)}{i}"
            arg = f"'规则'!$D${j+5}"
            if op == "为空":
                expr = f"--(LEN({ref})=0)"
            elif isinstance(v, str):
                test = (
                    f"ISNUMBER(FIND(LOWER({arg}),LOWER({ref})))"
                    if op == "包含"
                    else f"LOWER({ref})=LOWER({arg})"
                )
                expr = f"IF(OR(LEN({ref})=0,LEN({arg})=0),-1,--({test}))"
            else:
                expr = f"IF(AND(ISNUMBER({ref}),ISNUMBER({arg})),--({ref}{op}{arg}),-1)"
            yield j + 1, f"=IFERROR({expr},-1)", values[j]
        span = f"B{i}:{col(k)}{i}"

        def cell(key):
            return col(self.rc[key]) + str(i)

        hits, errors, state = map(cell, ("hits", "errors", "state"))
        formulas = [
            f"COUNTIF({span},1)",
            f"COUNTIF({span},-1)",
            f'CHOOSE(IF({errors}>0,4,MIN(3,{hits}+1)),"未命中","单一命中","多重命中","缺值或类型错误")',
            f'IF({state}="单一命中",INDEX($B${FIRST_DETAIL-1}:${col(k)}${FIRST_DETAIL-1},1,MATCH(1,{span},0)),{state})',
        ]
        for j, key in enumerate(("hits", "errors", "state", "original")):
            yield self.rc[key], "=" + formulas[j], values[k + j]
        original, choice, reason, progress = map(
            cell, ("original", "choice", "reason", "progress")
        )
        fixed = self.review.edits.get(index, {}).get("choice")
        label = (
            "已修正" if fixed else "自动通过" if values[-2] == STATUS[1] else "待复核"
        )
        yield self.rc["progress"], (
            f'=IF({state}="单一命中","自动通过","待复核")'
            if not fixed
            else f'=IF(AND(LEN(TRIM({reason}))>0,{original}={cell("baseline")},SUMPRODUCT(--($B${FIRST_DETAIL-1}:${col(k)}${FIRST_DETAIL-1}={choice}))=1),"已修正","待复核")'
        ), label
        yield self.rc[
            "final"
        ], f'=IF({progress}="已修正",{choice},{original})', self.review.final[index]

    def trace(self, line):
        index = detail_index(line, self.n)
        if not self.audit.rules:
            raise ValueError("请选择有规则的明细行")
        key = self.ys[index]
        y = self.y.index(key) + 5
        j = self.x.index(self.xs[index]) + 1
        result = []
        for idx, f, value in self.row_formulas(line):
            result.append(
                [self.review_headers[idx], f"逐行复核!{col(idx)}{line}", value, f]
            )
        end = col(len(self.x) + 1)
        result.extend(
            [
                [
                    "交叉计数",
                    f"交叉分析!{col(j)}{y}",
                    self.counts[key, self.xs[index]],
                    self.matrix_formula(y, j),
                ],
                [
                    "行合计",
                    f"交叉分析!{end}{y}",
                    self.groups[key],
                    f"=SUM(B{y}:{col(len(self.x))}{y})",
                ],
                [
                    "分类记录数",
                    f"分类汇总!B{y}",
                    self.groups[key],
                    f"='交叉分析'!{end}{y}",
                ],
                [
                    "核对记录数",
                    "核对!B5",
                    self.n,
                    f"=SUM('分类汇总'!B5:B{len(self.y)+4})",
                ],
            ]
        )
        return result

    def rules(self):
        a = self.audit
        k = len(a.rules)
        config = self.sheet(
            "规则",
            "02    /    判定条件",
            "只改黄底比较值。各列独立，单一命中才归类。缺值优先送复核，再区分未命中和多重命中。",
            [23, 24, 15, 24, 26],
            ["类别", "字段", "运算", "比较值", "类型要求"],
        )
        sh = self.sheet(
            "逐行复核",
            "03    /    独立判断列",
            "1 命中   ·   0 不满足   ·   -1 缺值、类型或参数异常。按复核进度筛选。人工修正需理由，仅在工作台保存。请勿单独排序底表。",
            [12] + [17] * k + [v[1] for v in REVIEW_FIELDS.values()],
            self.review_headers,
        )
        sh.autofilter(FIRST_DETAIL - 2, 0, self.last - 1, len(self.review_headers) - 1)
        for j, (name, idx, op, v) in enumerate(a.rules):
            config.write_row(
                4 + j,
                0,
                [
                    name,
                    self.data.columns[idx],
                    op,
                    v,
                    (
                        "检查空值"
                        if op == "为空"
                        else "数字" if isinstance(v, float) else "文本"
                    ),
                ],
                self.base,
            )
            if op != "为空":
                config.write(4 + j, 3, v, self.input)
        for index, values in enumerate(a.rows):
            i = FIRST_DETAIL + index
            sh.write(i - 1, 0, i, self.key)
            edit = self.review.edits.get(index, {})
            sh.write(i - 1, self.rc["choice"], edit.get("choice", ""), self.note)
            sh.write(i - 1, self.rc["reason"], edit.get("reason", ""), self.base)
            if edit.get("choice"):
                sh.write(i - 1, self.rc["baseline"], values[-1], self.base)
            for j, expr, value in self.row_formulas(i):
                sh.write_formula(
                    i - 1,
                    j,
                    expr,
                    (
                        self.key
                        if j in (self.rc["original"], self.rc["final"])
                        else self.base
                    ),
                    value,
                )
        sh.conditional_format(
            FIRST_DETAIL - 1,
            self.rc["progress"],
            self.last - 1,
            self.rc["progress"],
            {
                "type": "cell",
                "criteria": "==",
                "value": '"待复核"',
                "format": self.bad,
            },
        )
        sh.conditional_format(
            FIRST_DETAIL - 1,
            1,
            self.last - 1,
            k,
            {"type": "cell", "criteria": "==", "value": 1, "format": self.good},
        )

    def condition(self, ref, value, cell):
        if not ref:
            return ""
        if value is None:
            return f"--(LEN({ref})=0)"
        return f"--(LEN({ref})>0),--({ref}={cell})"

    def matrix_formula(self, i, j):
        terms = [
            self.condition(self.yref, self.y[i - 5], f"$A{i}"),
            self.condition(self.xref, self.x[j - 1], f"{col(j)}$4"),
        ]
        cond = ",".join(filter(None, terms))
        return f"=SUMPRODUCT({cond})" if cond else f"=ROWS({self.ref(0)})"

    def matrix(self):
        end = col(len(self.x) + 1)
        name = "规则归类" if self.audit.rules else self.by or "全部"
        s = self.sheet(
            "交叉分析",
            "04    /    " + name + " × " + (self.split or "全部"),
            "单元格按记录数统计。缺失单列，行列合计与原始行数独立核对。",
            [24] + [16] * len(self.x) + [16],
        )
        s.write_row(
            3,
            0,
            [name, *["（缺失）" if x is None else x for x in self.x], "行合计"],
            self.head,
        )
        for i, key in enumerate(self.y, 5):
            s.write(i - 1, 0, "（缺失）" if key is None else key, self.key)
            for j, x in enumerate(self.x, 1):
                f = self.matrix_formula(i, j)
                s.write_formula(i - 1, j, f, self.base, self.counts[key, x])
            s.write_formula(
                end + str(i),
                f"=SUM(B{i}:{col(len(self.x))}{i})",
                self.key,
                self.groups[key],
            )
        n = len(self.y) + 5
        s.write(n - 1, 0, "列合计", self.head)
        for j, x in enumerate([*self.x, None], 1):
            s.write_formula(
                n - 1,
                j,
                f"=SUM({col(j)}5:{col(j)}{n-1})",
                self.key,
                self.n if j > len(self.x) else self.xs.count(x),
            )
        if self.heat:
            s.conditional_format(
                4,
                1,
                n - 2,
                len(self.x),
                {
                    "type": "2_color_scale",
                    "min_color": self.pale,
                    "max_color": self.accent,
                },
            )

    def summary(self):
        s = self.sheet(
            "分类汇总",
            "05    /    分类汇总",
            "有效数只统计数字，缺值不当零。覆盖率 = 有效数 ÷ 记录数。",
            [25, 16, 16, 16, 25, 16],
            ["类别", "记录数", "占比", "有效数", self.metric or "记录数合计", "覆盖率"],
        )
        end = col(len(self.x) + 1)
        for i, k in enumerate(self.y, 5):
            n = self.groups[k]
            v = self.known[k]
            cond = self.condition(self.yref, k, f"A{i}")
            count = total = f"B{i}"
            if self.metric:
                r = self.ref(self.metric_index)
                count = f"SUMPRODUCT({cond},--ISNUMBER({r}))" if cond else f"COUNT({r})"
                total = f"SUMPRODUCT({cond},{r})" if cond else f"SUM({r})"
            for j, (expr, fmt, cache) in enumerate(
                [
                    (f"'交叉分析'!A{i}", self.key, "（缺失）" if k is None else k),
                    (f"'交叉分析'!{end}{i}", self.base, n),
                    (f'IFERROR(B{i}/ROWS({self.ref(0)}),"")', self.pct, n / self.n),
                    (count, self.base, v),
                    (f'IF(D{i}=0,"",{total})', self.num, self.sums[k] if v else ""),
                    (f'IFERROR(D{i}/B{i},"")', self.pct, v / n if n else ""),
                ]
            ):
                s.write_formula(i - 1, j, "=" + expr, fmt, cache)
        if self.heat:
            s.conditional_format(
                4, 2, len(self.y) + 3, 2, {"type": "data_bar", "bar_color": self.accent}
            )

    def checks(self):
        s = self.sheet(
            "核对",
            "06    /    勾稽检查",
            "若出现复核，请检查缺值、分类范围及判断列。新增行、新类别需重新生成。",
            [28, 18, 18, 16, 43],
            ["检查项", "实际", "应为", "状态", "如何排查"],
        )
        n = len(self.y) + 4
        known = sum(self.known.values())
        self.flags = len(self.review.pending)
        self.badges = 0
        checks = [
            (
                "分类记录数",
                f"SUM('分类汇总'!B5:B{n})",
                self.n,
                f"ROWS({self.ref(0)})",
                self.n,
                "检查交叉表遗漏或重复的类别",
            ),
            (
                "明细行范围",
                "ROWS(Observations[#All])-1",
                self.n,
                str(self.n),
                self.n,
                "明细表长度改变后重新导出",
            ),
        ]
        if self.metric:
            r = self.ref(self.metric_index)
            checks.extend(
                [
                    (
                        "有效数",
                        f"SUM('分类汇总'!D5:D{n})",
                        known,
                        f"COUNT({r})",
                        known,
                        "核查分类与数值格式",
                    ),
                    (
                        "指标合计",
                        f"SUM('分类汇总'!E5:E{n})",
                        self.total,
                        f"SUM({r})",
                        self.total,
                        "检查是否漏算或重复累加",
                    ),
                    (
                        "数值覆盖",
                        f"COUNT({r})",
                        known,
                        f"ROWS({r})",
                        self.n,
                        "找出缺失或非数字的指标",
                    ),
                ]
            )
        if self.audit.rules:
            checks.append(
                (
                    "待复核记录",
                    f'COUNTIF({self.ref(self.rc["progress"],"逐行复核")},"待复核")',
                    self.flags,
                    "0",
                    0,
                    "逐行复核 → 按复核进度筛选",
                )
            )
        for i, (label, f, x, g, y, note) in enumerate(checks, 5):
            s.write(i - 1, 0, label, self.key)
            s.write_formula(i - 1, 1, "=" + f, self.num, x)
            s.write_formula(i - 1, 2, "=" + g, self.num, y)
            self.badges += int(x != y)
            s.write_formula(
                i - 1,
                3,
                f'=IFERROR(IF(ABS(B{i}-C{i})<0.000001,"通过","复核"),"复核")',
                self.good,
                "通过" if x == y else "复核",
            )
            s.write(i - 1, 4, note, self.base)
        self.check_end = len(checks) + 4
        s.conditional_format(
            "D5:D" + str(self.check_end),
            {"type": "cell", "criteria": "==", "value": '"复核"', "format": self.bad},
        )

    def home(self, s):
        s.fit_to_pages(1, 1)
        s.print_area("A1:H" + ("27" if self.height == 19 else "23"))
        n = len(self.y) + 4
        rows = f"ROWS({self.ref(0)})"
        for j, (label, expr, x) in enumerate(
            [
                ("样本数", rows, self.n),
                (
                    self.metric or "已分组记录",
                    f"IF(COUNT('分类汇总'!E5:E{n}),SUM('分类汇总'!E5:E{n}),\"\")",
                    self.total,
                ),
                ("有效记录", f"SUM('分类汇总'!D5:D{n})", sum(self.known.values())),
                (
                    "待复核项",
                    f"COUNTIF('核对'!D5:D{self.check_end},\"复核\")",
                    self.badges,
                ),
            ]
        ):
            s.merge_range(3, j * 2, 3, j * 2 + 1, label, self.head)
            fmt = self.kpi[int(j == 1 and any(type(v) == float for v in self.values))]
            s.merge_range(4, j * 2, 4, j * 2 + 1, "", fmt)
            s.write_formula(4, j * 2, "=" + expr, fmt, x)
        s.set_row(4, 42)
        for j, label in enumerate(["目标值", "实际值", "实际 − 目标", "差异率"]):
            s.merge_range(6, j * 2, 6, j * 2 + 1, label, self.head)
            s.merge_range(7, j * 2, 7, j * 2 + 1, "", self.num if j else self.input)
        s.write("A8", self.target, self.input)
        s.write_formula("C8", "=C5", self.num, self.total)
        t = self.target
        s.write_formula(
            "E8",
            '=IF(COUNT(A8,C8)=2,C8-A8,"")',
            self.num,
            self.total - t if t is not None else "",
        )
        s.write_formula(
            "G8",
            '=IFERROR(E8/ABS(A8),"")',
            self.pct,
            (self.total - t) / abs(t) if t else "",
        )
        s.merge_range(
            "A9:H9",
            "调整 A8 查看差异。目标为 0 时不计算差异率。指标只累加有效数，使用前请检查覆盖情况。",
            self.note,
        )
        chart = self.book.add_chart({"type": "bar"})
        m = min(12, len(self.y))
        chart.add_series(
            {
                "categories": ["分类汇总", 4, 0, m + 3, 0],
                "values": ["分类汇总", 4, 1, m + 3, 1],
                "fill": {"color": self.accent},
                "data_labels": {"value": True},
                "categories_data": [
                    "（缺失）" if k is None else str(k) for k in self.y[:m]
                ],
                "values_data": [self.groups[k] for k in self.y[:m]],
            }
        )
        chart.set_title({"name": "分类记录数 · 前 %d 行" % m})
        chart.set_y_axis({"reverse": True})
        chart.set_legend({"none": True})
        s.insert_chart("A11", chart, {"x_scale": 1.8, "y_scale": 1.1})
