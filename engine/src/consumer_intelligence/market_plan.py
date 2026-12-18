"""Annual demand and channel cross-check, in yuan. Inputs use percentage points."""

import json
from math import isfinite

CASES = ("保守", "基准", "乐观")


def bounded(v, maximum):
    if type(v) not in (float, int) or not 0 <= v <= maximum or not isfinite(v):
        raise ValueError("数值超出范围或缺失")
    return v


def library(db, req):
    db.execute("""CREATE TABLE IF NOT EXISTS market_benchmark(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
        source TEXT NOT NULL, period TEXT NOT NULL, scope TEXT NOT NULL,
        segments TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    if req["mode"] == "benchmark.save":
        labels = [req.get(k) for k in ("name", "source", "period", "scope")]
        if any(
            not isinstance(s, str) or not 1 <= len(s.strip()) <= 120 for s in labels
        ):
            raise ValueError("请填写名称、来源、期间和适用范围")
        rows = req["segments"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 40:
            raise ValueError("无效分群")
        names = set()
        for r in rows:
            if (
                not isinstance(r, list)
                or len(r) != 5
                or not isinstance(r[0], str)
                or not 1 <= len(r[0].strip()) <= 120
                or r[0].strip() in names
            ):
                raise ValueError("分群名称为空或重复")
            r[0] = r[0].strip()
            names.add(r[0])
            for j, v in enumerate(r[1:]):
                bounded(v, 100 if j < 2 else 1e10)
        if abs(sum(r[1] for r in rows) - 100) > 1e-5:
            raise ValueError("基准分配比例须合计 100%")
        with db:
            if not db.execute(
                "INSERT OR IGNORE INTO market_benchmark(name,source,period,scope,segments) VALUES(?,?,?,?,?)",
                (*[s.strip() for s in labels], json.dumps(rows)),
            ).rowcount:
                raise ValueError("名称已存在，请另存为新版本")
    elif req["mode"] == "benchmark.delete":
        with db:
            db.execute("DELETE FROM market_benchmark WHERE id=?", (int(req["id"]),))
    elif req["mode"] != "benchmark.list":
        raise ValueError("无效操作")
    return [
        dict(id=i, name=name, source=src, period=t, scope=s, segments=json.loads(rows))
        for i, name, src, t, s, rows in db.execute(
            "SELECT id,name,source,period,scope,segments FROM market_benchmark ORDER BY id DESC"
        )
    ]


def extend(plan, tam, sheet, numeric, head, note, overview, accent):
    cases = plan["cases"]
    if len(cases) != 3 or any(len(r) != 2 for r in cases):
        raise ValueError("请填写三组比例")
    for r in cases:
        for v in r:
            bounded(v, 100)
    channel = plan["channel"]
    if len(channel) != 4:
        raise ValueError("请填写渠道数据")
    shops, days, orders, ticket = [
        bounded(v, m) for v, m in zip(channel, [1e8, 366, 1e9, 1e9])
    ]
    if int(shops) != shops or int(days) != days:
        raise ValueError("渠道数和天数应为整数")
    step = bounded(plan["step"], 50) / 100
    if step < 0.0001:
        raise ValueError("敏感性步长必须大于零")
    basis = plan["basis"]
    if not isinstance(basis, str) or not 1 <= len(basis.strip()) <= 120:
        raise ValueError("请注明渠道估算范围与来源")
    s = sheet(
        "情景预测",
        ["情景", "TAM · 元", "可服务比例", "SAM · 元", "可获取份额", "SOM · 元"],
        "同一年度 · TAM 引用分群预测，SAM = TAM × 可服务比例，SOM = SAM × 可获取份额。",
    )
    amounts = []
    for i, (label, (reach, share)) in enumerate(zip(CASES, cases), 5):
        sam = tam * reach / 100
        amounts.append(sam * share / 100)
        s.write(f"A{i}", label, note)
        s.write_formula(f"B{i}", "='总览'!$B$6", numeric(False), tam)
        s.write(f"C{i}", reach / 100, numeric(True, True))
        s.write_formula(f"D{i}", f"=B{i}*C{i}", numeric(False), sam)
        s.write(f"E{i}", share / 100, numeric(True, True))
        s.write_formula(f"F{i}", f"=D{i}*E{i}", numeric(False), amounts[-1])
    for c in "CE":
        s.data_validation(
            c + "5:" + c + "7",
            dict(validate="decimal", criteria="between", minimum=0, maximum=1),
        )
    s.write("A9", "情景与范围核对", head)
    s.write_formula(
        "B9",
        '=IF(AND(COUNT(C5:C7,E5:E7)=6,MIN(C5:C7,E5:E7)>=0,MAX(C5:C7,E5:E7)<=1,F5<=F6,F6<=F7),"通过","需复核")',
        note,
        "通过" if amounts == sorted(amounts) else "需复核",
    )
    b = sheet(
        "双向核对",
        [
            "渠道数",
            "营业天数",
            "单渠道日均单",
            "客单价 · 元",
            "年订单",
            "年销售额 · 元",
        ],
        "仅比较同年度、同渠道范围、同销售额口径。差额为渠道估算减基准 SOM，不做平均。",
    )
    b.write_row("A5", channel, numeric(True))
    for c, m in zip("ABCD", [1e8, 366, 1e9, 1e9]):
        b.data_validation(
            c + "5",
            dict(
                validate="integer" if c in "AB" else "decimal",
                criteria="between",
                minimum=0,
                maximum=m,
            ),
        )
    volume = shops * days * orders
    sales = volume * ticket
    b.write_formula("E5", "=A5*B5*C5", numeric(False), volume)
    b.write_formula("F5", "=E5*D5", numeric(False), sales)
    b.write_row("A7", ["基准 SOM", "渠道估算", "差额", "差额 / SOM", "输入核对"], head)
    target = amounts[1]
    for c, expr, v in [
        ("A", "='情景预测'!F6", target),
        ("B", "=F5", sales),
        ("C", "=B8-A8", sales - target),
        ("D", '=IFERROR(C8/A8,"")', (sales - target) / target if target else ""),
    ]:
        b.write_formula(c + "8", expr, numeric(False, c == "D"), v)
    b.write_formula(
        "E8",
        '=IF(AND(COUNT(A5:D5)=4,MIN(A5:D5)>=0,A5=INT(A5),B5=INT(B5),B5<=366),"通过","需复核")',
        note,
        "通过",
    )
    b.merge_range("A10:F10", basis, note)
    m = sheet(
        "敏感性",
        ["可服务率 ↓ / 份额 →", *[""] * 5],
        "基准 SOM · 行列均为相对变动，超出 100% 的组合留空。黄色步长为相对百分比。",
    )
    m.write("A11", "相对步长", head)
    m.write("B11", step, numeric(True, True))
    m.data_validation(
        "B11", dict(validate="decimal", criteria="between", minimum=0.0001, maximum=0.5)
    )
    reach, share = [v / 100 for v in cases[1]]
    for i, c in enumerate("BCDEF"):
        factor = 1 + (i - 2) * step
        m.write_formula(
            f"{c}4",
            f"='情景预测'!$E$6*(1+({i-2})*$B$11)",
            numeric(False, True),
            share * factor,
        )
        m.write_formula(
            f"A{i+5}",
            f"='情景预测'!$C$6*(1+({i-2})*$B$11)",
            numeric(False, True),
            reach * factor,
        )
        for j in range(5):
            y = reach * (1 + (j - 2) * step)
            x = share * factor
            m.write_formula(
                f"{c}{j+5}",
                f"""=IF(OR(MAX($A{j+5},{c}$4)>1,MIN($A{j+5},{c}$4)<0),"",'总览'!$B$6*$A{j+5}*{c}$4)""",
                numeric(False),
                tam * x * y if max(x, y) <= 1 else "",
            )
    m.conditional_format(
        "B5:F9", dict(type="2_color_scale", min_color="#F2F6FC", max_color="#8AD9CE")
    )
    overview.write("C13", "扩展核对", head)
    overview.write_formula(
        "D13",
        """=IFERROR(IF(AND('情景预测'!B9="通过",'双向核对'!E8="通过",'敏感性'!B11>=0.0001,'敏感性'!B11<=0.5),"通过","需复核"),"需复核")""",
        note,
        "通过" if amounts == sorted(amounts) else "需复核",
    )
