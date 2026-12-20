// Optional annual model. All percentage inputs are in points, not fractions.
function marketPlan({ model, body, q, el, api, status, fmt, mount, update }) {
  const host = el("div");
  host.id = "mp";
  host.innerHTML = `<div class="mtLine"><label><input id="mpEnable" type="checkbox"> 双向测算与三情景</label>
 <button id="mpToggle">查看测算</button><button id="mpLibrary">Benchmark 资料库</button>
 <label>图页<select id="mpView"><option value="segments">分群对比</option><option value="cases">三情景 SOM</option><option value="funnel">TAM / SAM / SOM</option><option value="cross">双向核对</option><option value="matrix">敏感性矩阵</option></select></label></div>
 <div id="mpLib" hidden><div class="mtLine"><input id="mpName" maxlength="100" placeholder="资料名称 / 版本"><input id="mpPeriod" maxlength="50" placeholder="期间，例如 2026 年"><input id="mpScope" maxlength="100" placeholder="地区、渠道与样本范围"><button id="mpSave">保存基准列</button></div><div class="mtLine"><input id="mpFind" type="search" placeholder="搜索本机资料"><select id="mpList" aria-label="基准资料"></select><button id="mpApply">按名称套用</button><button id="mpDelete">删除</button></div><p id="mpDetail"></p><small>只保存分群名称、右侧四列、来源、期间及范围。复用前请确认样本与价格口径。</small></div>
 <div id="mpPanel" hidden>
 <div class="mpCols"><div><b>01　Top-down · 年度需求</b><table><thead><tr><th>情景</th><th>TAM</th><th>可服务 %</th><th>SAM</th><th>份额 %</th><th>SOM</th></tr></thead><tbody id="mpCases"></tbody></table>
 <small>单位为元。TAM 取分群年金额预测，份额指可获取的 SAM 比例。</small></div>
 <div><b>02　Bottom-up · 渠道年销售额</b><div id="mpChannel"></div><input id="mpBasis" maxlength="120" placeholder="渠道口径及来源"><div id="mpGap"></div></div></div>
 <div class="mtLine"><b>03　敏感性 · 基准 SOM</b><label>相对步长 % <input id="mpStep" type="number" min="0.01" max="50" step="any"></label><small>横轴为份额，纵轴为可服务比例。超出 100% 的组合留空。</small></div>
 <table id="mpMatrix"></table></div>`;
  q("mtMap").before(host);
  const labels = ["保守", "基准", "乐观"];
  const params = model.plan || {
    cases: [
      [35, 6],
      [50, 10],
      [65, 14],
    ],
    channel: [12, 350, 0.3, 1400],
    step: 10,
    basis: "模拟假设 · 同年度目标渠道",
  };
  const enable = q("mpEnable"),
    view = q("mpView"),
    panel = q("mpPanel"),
    lib = q("mpLib");
  enable.checked = !!model.plan;
  view.value = model.view || "segments";
  let result,
    records = [];
  function field(lbl, v) {
    const n = el("input");
    n.type = "number";
    n.min = 0;
    n.step = "any";
    n.value = v;
    n.setAttribute("aria-label", lbl);
    return n;
  }
  const cases = params.cases.map(([a, b], i) => {
    const r = q("mpCases").insertRow();
    r.insertCell().textContent = labels[i];
    const inputs = [
      field(labels[i] + "可服务比例", a),
      field(labels[i] + "份额", b),
    ];
    for (let j = 1; j <= 5; j++) {
      const c = r.insertCell();
      if (j === 2 || j === 4) c.append(inputs[j / 2 - 1]);
    }
    return { r, inputs };
  });
  const channel = ["渠道数", "营业天数", "日均单 / 渠道", "客单价"].map(
    (s, i) => {
      const l = el("label", s),
        n = field(s, params.channel[i]);
      l.append(n);
      q("mpChannel").append(l);
      return n;
    },
  );
  q("mpBasis").value = params.basis;
  q("mpStep").value = params.step;
  function show(active) {
    panel.hidden = !active;
    q("mpToggle").textContent = active ? "返回分群" : "查看测算";
    for (const n of [
      q("mtMap"),
      q("szGrid").parentElement,
      q("szBars"),
      q("szAdd"),
      body.querySelector("p:not(#mpDetail)"),
    ])
      n.hidden = active;
  }
  q("mpToggle").onclick = () => {
    if (panel.hidden) enable.checked = true;
    show(panel.hidden);
    update();
  };
  enable.onchange = () => {
    if (!enable.checked) view.value = "segments";
    show(enable.checked);
    update();
  };
  view.onchange = () => {
    if (view.value !== "segments") enable.checked = true;
    show(view.value !== "segments");
    update();
  };
  q("mpLibrary").onclick = () => {
    lib.hidden = !lib.hidden;
    if (!lib.hidden) load();
  };
  const list = q("mpList");
  const selected = () => records.find((r) => String(r.id) === list.value);
  list.onchange = () => {
    const r = selected();
    q("mpDetail").textContent = r
      ? [
          r.source,
          r.period,
          r.scope,
          r.segments.map((x) => x[0]).join(" / "),
        ].join(" · ")
      : "没有匹配的资料";
  };
  function filter() {
    list.replaceChildren();
    for (const r of records)
      if (
        [r.name, r.period, r.source, r.scope]
          .join(" ")
          .toLowerCase()
          .includes(q("mpFind").value.trim().toLowerCase())
      )
        list.add(new Option(r.name, r.id));
    list.onchange();
  }
  q("mpFind").oninput = filter;
  async function load(data = { mode: "benchmark.list" }) {
    try {
      records = await api(data);
      q("mpFind").value = "";
      filter();
      if (data.mode === "benchmark.save") status("已保存至本机资料库");
    } catch (e) {
      status(e.message);
    }
  }
  q("mpSave").onclick = () =>
    load({
      mode: "benchmark.save",
      name: q("mpName").value,
      source: model.benchmark,
      scope: q("mpScope").value,
      period: q("mpPeriod").value,
      segments: model.rows.map((r) => [r[0], ...r.slice(5)]),
    });
  q("mpDelete").onclick = () => {
    const r = selected();
    if (r && confirm("删除本机资料「" + r.name + "」？已保存图页不变。"))
      load({ mode: "benchmark.delete", id: r.id });
  };
  q("mpApply").onclick = () => {
    const r = selected();
    if (!r) return;
    const m = new Map(r.segments.map(([n, ...x]) => [n, x]));
    if (
      m.size !== model.rows.length ||
      new Set(model.rows.map((row) => row[0])).size !== m.size ||
      model.rows.some((row) => !m.has(row[0]))
    )
      return status("分群名称不完全一致，未覆盖原值");
    if (!confirm("替换右侧基准四列和来源？")) return;
    model.rows = model.rows.map((row) => [
      ...row.slice(0, 5),
      ...m.get(row[0]),
    ]);
    q("szBenchmark").value = r.source;
    model.reference = { name: r.name, scope: r.scope, period: r.period };
    mount();
  };
  function clearRef(e) {
    if (
      e.target === q("szBenchmark") ||
      e.target.closest("#szGrid td")?.cellIndex >= 5 ||
      e.target.closest("#szGrid td")?.cellIndex === 0
    )
      delete model.reference;
  }
  body.onchange = clearRef;
  const pct = (v) => fmt(v) + "%";
  function refresh(tam) {
    model.view = view.value;
    if (!enable.checked) {
      delete model.plan;
      return "";
    }
    const values = cases.map((c) => c.inputs.map((x) => x.valueAsNumber)),
      channels = channel.map((x) => x.valueAsNumber),
      basis = q("mpBasis").value.trim(),
      step = q("mpStep").valueAsNumber;
    const valid =
      values.flat().every((v) => v >= 0 && v <= 100) &&
      channels.every((v, i) => v >= 0 && v <= [1e8, 366, 1e9, 1e9][i]) &&
      channels.slice(0, 2).every(Number.isInteger) &&
      step >= 0.01 &&
      step <= 50 &&
      basis;
    if (!valid || !Number.isFinite(tam)) {
      for (const { r } of cases)
        for (const j of [1, 3, 5]) r.cells[j].textContent = "—";
      q("mpMatrix").replaceChildren();
      q("mpGap").textContent = "请补全有效输入";
      return "请检查渠道来源、整数渠道数、天数、比例及步长";
    }
    model.plan = { cases: values, channel: channels, basis, step };
    const amounts = values.map(([a, b], i) => {
      const sam = (tam * a) / 100,
        som = (sam * b) / 100;
      const cells = cases[i].r.cells;
      [tam, sam, som].forEach(
        (v, j) => (cells[2 * j + 1].textContent = fmt(v)),
      );
      return som;
    });
    const base = amounts[1],
      sales = channels.reduce((a, b) => a * b, 1);
    q("mpGap").textContent =
      "渠道估算 " +
      fmt(sales) +
      " 元　差额 " +
      fmt(sales - base) +
      " 元　" +
      (base ? pct((100 * (sales - base)) / base) : "无可比基数");
    const [reach, share] = values[1],
      m = q("mpMatrix");
    m.replaceChildren();
    const spread = (v) =>
      [-2, -1, 0, 1, 2].map((i) => v * (1 + (i * step) / 100));
    const xs = spread(share),
      ys = spread(reach);
    const head = m.insertRow();
    for (const v of ["可服务率 ↓ / 份额 →", ...xs.map(pct)])
      head.insertCell().textContent = v;
    const grid = ys.map((y, i) => {
      const r = m.insertRow();
      r.insertCell().textContent = pct(y);
      return xs.map((x, j) => {
        const cell = r.insertCell(),
          n = Math.max(x, y) > 100 ? null : tam * (x / 100) * (y / 100);
        if (n !== null)
          cell.style.background =
            "rgba(25,162,139," +
            (0.06 + 0.36 * (n / (tam * (xs[4] / 100) * (ys[4] / 100) || 1))) +
            ")";
        cell.textContent = n === null ? "—" : fmt(n);
        if (i === 2 && j === 2) cell.className = "mpFocus";
        return n;
      });
    });
    result = { tam, sales, base, amounts, reach, xs, ys, grid };
    return amounts[0] > base || base > amounts[2]
      ? "请核对情景顺序，SOM 应从保守到乐观递增"
      : "";
  }
  function slide() {
    const { tam, sales, base, amounts, reach, xs, ys, grid } = result;
    const parts = {
      cases: ["三情景 SOM", labels, amounts],
      funnel: [
        "基准市场分层",
        ["TAM", "SAM", "SOM"],
        [tam, (tam * reach) / 100, base],
      ],
      cross: [
        "双向核对",
        ["Top-down · SOM", "Bottom-up · 渠道"],
        [base, sales],
      ],
      matrix: ["敏感性矩阵", ys.map(pct), grid],
    };
    const [title, names, vals] = parts[view.value],
      matrix = view.value === "matrix";
    const cv = el("canvas");
    cv.width = 1500;
    cv.height = 600;
    const c = cv.getContext("2d");
    c.fillStyle = "white";
    c.fillRect(0, 0, 1500, 600);
    c.font = "bold 25px sans-serif";
    c.textAlign = "center";
    const max = Math.max(1, ...vals.flat());
    if (matrix) {
      for (const [i, r] of [
        ["可服务率 / 份额", ...xs.map(pct)],
        ...grid.map((r, i) => [pct(ys[i]), ...r]),
      ].entries())
        r.forEach((v, j) => {
          const x = 24 + j * 242,
            y = 20 + i * 94;
          c.fillStyle =
            i && j
              ? "rgba(25,162,139," + (0.07 + (0.5 * (v || 0)) / max) + ")"
              : "#38436b";
          c.fillRect(x, y, 237, 89);
          if (i === 3 && j === 3) {
            c.strokeStyle = "#186556";
            c.lineWidth = 6;
            c.strokeRect(x, y, 237, 89);
          }
          c.fillStyle = i && j ? "#122947" : "white";
          c.fillText(
            v == null ? "—" : typeof v === "number" ? fmt(v) : v,
            x + 118,
            y + 54,
            220,
          );
        });
    } else
      names.forEach((n, i) => {
        const h = (vals[i] / max) * 410,
          x = ((i + 0.5) * 1500) / names.length;
        c.fillStyle = ["#4552a4", "#158775", "#c78f55"][i];
        c.fillRect(x - 125, 510 - h, 250, h);
        c.fillStyle = "#243050";
        c.fillText(n, x, 560);
        c.fillText(fmt(vals[i]), x, 484 - h);
      });
    const caption =
      view.value === "cross"
        ? "渠道估算较基准 SOM 差额 " + fmt(sales - base) + " 元"
        : view.value === "cases"
          ? "保守至乐观区间 " +
            fmt(amounts[0]) +
            " 至 " +
            fmt(amounts[2]) +
            " 元"
          : "基准 SOM 为 " + fmt(base) + " 元";
    return {
      tool: "sizing",
      model,
      title: model.title + " · " + title,
      chartName: title,
      caption,
      source: model.scope + " / " + model.plan.basis,
      table: matrix
        ? {
            columns: [
              "可服务率 / 份额",
              ...xs.map(
                (x, i) =>
                  pct(x) + "（相对变动 " + (i - 2) * model.plan.step + "%）",
              ),
            ],
            rows: grid.map((r, i) => [pct(ys[i]), ...r]),
          }
        : {
            columns: ["项目", "年金额"],
            rows: names.map((n, i) => [n, vals[i]]),
          },
      img: cv.toDataURL(),
      matrix,
      native: matrix
        ? null
        : {
            horizontal: false,
            labels: names,
            series: [
              {
                name: "年金额 · 元",
                type: "bar",
                values: vals,
                stack: "",
                right: false,
              },
            ],
            percent: [false],
          },
    };
  }
  show(enable.checked);
  return {
    refresh,
    slide,
    summary: () =>
      panel.hidden
        ? ""
        : "基准 SOM " +
          fmt(result.base) +
          " 元 · 渠道估算 " +
          fmt(result.sales) +
          " 元 · 差额按渠道减 SOM 计算",
  };
}
