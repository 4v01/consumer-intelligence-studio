// Table adapters keep tool pages and regular chart snapshots interchangeable.
function openMarketing({
  library = {},
  pages = [],
  page,
  theme = "studio",
  tool,
  commit,
}) {
  const dialog = document.createElement("dialog");
  dialog.id = "marketTools";
  dialog.setAttribute("aria-label", "插入图表");
  dialog.innerHTML = `<div class="mtTop"><strong>插入图表</strong><select aria-label="图表分类" id="mtGroup"></select><span></span><button id="mtClose">关闭</button></div><div id="mtBody"></div><div id="mtFoot"><span role="status" id="mtStatus"></span></div>`;
  document.body.append(dialog);
  const q = (id) => dialog.querySelector("#" + id),
    body = q("mtBody"),
    group = q("mtGroup");
  const el = (tag, label) => {
    const n = document.createElement(tag);
    if (label != null) n.textContent = label;
    return n;
  };
  const status = (s) => (q("mtStatus").textContent = s);
  const close = () => dialog.close();
  q("mtClose").onclick = close;
  dialog.onclose = () => dialog.remove();
  if (!commit) dialog.querySelector("strong").textContent = "Excel 测算";
  dialog.showModal();
  const charts = library.charts || [],
    tables = [];
  for (const c of [...pages, ...charts]) {
    const t = c.table || { columns: c.head, rows: c.rows };
    if (t.columns?.length && t.rows?.length)
      tables.push({ ...t, name: c.title });
  }
  const categories = [...new Set(charts.map((c) => c.group || "评论研究"))];
  group.add(new Option("选择图表分类", ""));
  for (const name of ["MKT 工具", ...categories]) group.add(new Option(name));
  function insert(result) {
    if (result.tool) {
      result.autoCaption = result.caption;
      result.notes = [
        result.source,
        ...(result.model?.plan
          ? [
              "保守、基准、乐观 · 可服务率 % / 份额 %　" +
                result.model.plan.cases.map((x) => x.join(" / ")).join("　"),
              "渠道数 × 天数 × 日均单 × 客单价　" +
                result.model.plan.channel.join(" × "),
              "敏感性相对步长 " + result.model.plan.step + "%",
            ]
          : []),
        ...[result.table.columns, ...result.table.rows].map((r) =>
          r.join(" | "),
        ),
      ].join("\n");
    }
    commit(result);
    close();
  }
  function gallery() {
    body.oninput = null;
    body.onchange = null;
    body.replaceChildren();
    status("选择分类，再选择工具或图表。插入后可在组装器中保存到项目。");
    const list = el("div");
    list.className = "mtCards";
    body.append(list);
    function card(title, note, fn) {
      const b = el("button");
      b.append(el("b", title), el("small", note));
      b.onclick = fn;
      list.append(b);
    }
    if (!group.value)
      for (const o of [...group.options].slice(1))
        card(
          o.value,
          o.value === "MKT 工具" ? "词云 · 市场规模测算" : "查看可用分析图表",
          () => {
            group.value = o.value;
            gallery();
          },
        );
    else {
      if (group.value === "MKT 工具") {
        card("词云", "自动提词、词频底表、拖拽与重点框线", () =>
          start("cloud"),
        );
        card("市场规模测算", "Sizing · 分群假设、Benchmark 与差额", () =>
          start("sizing"),
        );
      }
      for (const c of charts.filter(
        (c) => (c.group || "评论研究") === group.value,
      )) {
        card(c.title, c.note || c.caption, () => {
          try {
            insert(library.snapshot(c));
          } catch (e) {
            status(e.message);
          }
        });
      }
    }
  }
  async function api(req, file = false) {
    const res = await fetch("/workbook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    });
    if (!res.ok) throw Error((await res.json()).error);
    if (!file) return res.json();
    const a = el("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = "Studio-Sizing.xlsx";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  function mapping(apply) {
    const host = q("mtMap");
    if (!tables.length) return;
    host.innerHTML =
      '<select aria-label="来源底表"></select><select aria-label="名称列"></select><select aria-label="权重列"></select><button>读取底表</button>';
    const [s, l, w, b] = host.children;
    tables.forEach((t, i) => s.add(new Option(t.name, i)));
    s.onchange = () => {
      const cols = tables[s.value].columns;
      l.replaceChildren();
      w.replaceChildren(new Option("按行计数", ""));
      cols.forEach((c, i) => {
        l.add(new Option(c, i));
        w.add(new Option(c, i));
      });
      const n = cols.findIndex(
        (_, i) =>
          i > 0 && tables[s.value].rows.some((row) => Number.isFinite(row[i])),
      );
      if (n >= 0) w.value = n;
    };
    s.onchange();
    b.onclick = () => {
      try {
        const table = tables[s.value],
          weights = new Map();
        for (const r of table.rows) {
          const key = String(r[l.value] ?? "").trim(),
            v = w.value === "" ? 1 : r[w.value];
          if (!key || !Number.isFinite(v) || v < 0)
            throw Error("名称不能为空，权重需为完整的非负数值列");
          weights.set(key, (weights.get(key) || 0) + v);
        }
        const rows = [...weights]
          .filter(([, v]) => v > 0)
          .sort((a, b) => b[1] - a[1]);
        if (!rows.length) throw Error("没有正权重");
        apply(
          rows,
          table.name +
            " · " +
            l.selectedOptions[0].text +
            " / " +
            w.selectedOptions[0].text,
        );
      } catch (e) {
        status(e.message);
      }
    };
  }
  function start(type) {
    group.value = "MKT 工具";
    group.disabled = true;
    body.oninput = null;
    body.onchange = null;
    body.replaceChildren();
    status("");
    const back = el("button", "返回分类");
    if (!page && commit) {
      group.after(back);
      back.onclick = () => {
        back.remove();
        group.disabled = false;
        gallery();
      };
    }
    const ctx = {
      q,
      body,
      el,
      status,
      insert,
      api,
      page,
      theme,
      project: library.project,
      mapping,
      standalone: !commit,
    };
    if (type === "cloud") openCloudEditor(ctx);
    else sizingEditor(ctx);
  }
  group.onchange = gallery;
  if (tool) start(tool);
  else gallery();
}

function sizingEditor({
  q,
  body,
  el,
  status,
  insert,
  api,
  page,
  theme,
  mapping,
  standalone,
}) {
  body.innerHTML = `<div class="mtLine"><h2>市场规模测算</h2><button id="szAdd">＋ 细分</button><button id="szExcel">下载联动 Excel</button><button class="mtPrimary" id="szDone">应用到 Deck</button></div>
 <div class="mtLine"><label>标题<input id="szTitle" maxlength="70"></label><label>共同基数（人）<input type="number" min="0" id="szBase"></label><label>分配口径<input id="szScope" maxlength="120"></label><label>Benchmark 来源<input id="szBenchmark" maxlength="120"></label></div>
 <div class="mtLine" id="mtMap"></div>
 <p>读取底表按权重归一化，仅用于分配假设。请确认分群互斥、计量可加。缺少依据时请保留模拟标记。</p>
 <div class="mtOverflow"><table id="szGrid"><thead><tr><th>细分</th><th colspan="4">预测假设</th><th colspan="4">Benchmark 假设</th><th colspan="3">年金额 · 元</th><th></th></tr>
 <tr><th>名称</th>${["占比 %", "购买率 %", "年频次", "客单价"]
   .map((s) => "<th>" + s + "</th>")
   .join("")
   .repeat(
     2,
   )}<th>预测</th><th>基准</th><th>差额</th><th></th></tr></thead><tbody></tbody><tfoot></tfoot></table></div>
 <div id="szBars"></div>`;
  q("szDone").hidden = standalone;
  const model = structuredClone(
    page?.model || {
      title: "细分市场年规模 · 模拟",
      base: 100000,
      scope: "模拟人群分配",
      benchmark: "模拟参考值，非行业数据",
      rows: [
        ["日常自购", 50, 18, 1.5, 1300, 55, 16, 1.4, 1200],
        ["节日送礼", 35, 22, 1, 1800, 30, 20, 1, 1650],
        ["纪念场合", 15, 15, 1, 2300, 15, 18, 1, 2200],
      ],
    },
  );
  const grid = q("szGrid"),
    tbody = grid.tBodies[0],
    fmt = (n) => n.toLocaleString("zh-CN", { maximumFractionDigits: 2 });
  for (const k of ["Title", "Base", "Scope", "Benchmark"])
    q("sz" + k).value = model[k.toLowerCase()];
  function mount() {
    tbody.replaceChildren();
    for (const [i, r] of model.rows.entries()) {
      const tr = tbody.insertRow();
      r.forEach((v, j) => {
        const input = el("input");
        input.value = v ?? "";
        input.setAttribute(
          "aria-label",
          "细分 " +
            (i + 1) +
            " " +
            (j > 4 ? "基准" : "预测") +
            grid.tHead.rows[1].cells[j].textContent,
        );
        if (j) {
          input.type = "number";
          input.min = 0;
          input.step = "any";
        } else input.maxLength = 32;
        tr.insertCell().append(input);
      });
      for (let j = 0; j < 3; j++) tr.insertCell();
      const b = el("button", "×");
      b.onclick = () => {
        delete model.reference;
        model.rows.splice(i, 1);
        mount();
      };
      tr.insertCell().append(b);
    }
    update();
  }
  let output;
  const advanced = marketPlan({
    model,
    body,
    q,
    el,
    api,
    status,
    fmt,
    mount,
    update,
  });
  function update() {
    const num = (input) => (input.value === "" ? null : Number(input.value));
    model.base = num(q("szBase"));
    model.theme = theme;
    for (const k of ["Title", "Scope", "Benchmark"])
      model[k.toLowerCase()] = q("sz" + k).value.trim();
    const totals = [0, 0, 0, 0],
      names = new Set();
    let valid =
      model.base !== null &&
      model.base >= 0 &&
      model.base <= 1e10 &&
      model.title &&
      model.scope &&
      model.benchmark;
    output = Array.from(tbody.rows, (tr, i) => {
      const r = (model.rows[i] = Array.from(
        tr.querySelectorAll("input"),
        (input, j) => (j ? num(input) : input.value.trim()),
      ));
      valid =
        valid &&
        r[0] &&
        !names.has(r[0]) &&
        r
          .slice(1)
          .every(
            (v, j) => v !== null && v >= 0 && v <= (j % 4 < 2 ? 100 : 1e10),
          );
      names.add(r[0]);
      const vals = [1, 5].map((j, k) => {
        totals[k] += r[j];
        const v =
          ((((model.base * r[j]) / 100) * r[j + 1]) / 100) *
          r[j + 2] *
          r[j + 3];
        totals[k + 2] += v;
        return v;
      });
      vals.push(vals[0] - vals[1]);
      vals.forEach((v, j) => (tr.cells[9 + j].textContent = fmt(v)));
      return [r[0], ...vals];
    });
    const [a, b, c, d] = totals;
    grid.tFoot.replaceChildren();
    const foot = grid.tFoot.insertRow();
    for (const x of [
      "合计",
      fmt(a) + "%",
      "",
      "",
      "",
      fmt(b) + "%",
      "",
      "",
      "",
      fmt(c),
      fmt(d),
      fmt(c - d),
      "",
    ])
      foot.insertCell().textContent = x;
    const advancedError = advanced.refresh(valid ? c : NaN);
    const warning = !valid
      ? "请检查空值、重复名称、基数和比例范围"
      : Math.abs(a - 100) > 1e-5 || Math.abs(b - 100) > 1e-5
        ? "两组占比须分别为 100%"
        : advancedError;
    q("szDone").disabled = q("szExcel").disabled = !!warning;
    if (!valid) {
      for (const tr of [...tbody.rows, foot])
        for (const j of [9, 10, 11]) tr.cells[j].textContent = "—";
      q("szBars").replaceChildren();
      status(warning);
      return;
    }
    status(
      warning ||
        advanced.summary() ||
        "年金额 = 人数 × 分配比例 × 购买率 × 年频次 × 客单价　·　差额 " +
          fmt(c - d) +
          " 元",
    );
    const bars = q("szBars");
    bars.replaceChildren();
    const max = Math.max(1, ...output.flatMap((r) => r.slice(1, 3)));
    for (const [n, x, y] of output) {
      const line = el("div"),
        pair = el("div");
      for (const v of [x, y]) {
        const bar = el("i");
        bar.style.width = (v / max) * 100 + "%";
        pair.append(bar);
      }
      line.append(el("b", n), pair, el("span", fmt(x) + " / " + fmt(y)));
      bars.append(line);
    }
  }
  body.oninput = (e) => {
    if (!q("mtMap").contains(e.target)) update();
  };
  q("szAdd").onclick = () => {
    delete model.reference;
    if (model.rows.length >= 40) return status("最多 40 个细分");
    model.rows.push(["", 0, 0, 1, 0, 0, 0, 1, 0]);
    mount();
  };
  mapping((rows, src) => {
    if (rows.length > 40) throw Error("细分超过 40 类，请先汇总");
    if (
      !standalone &&
      !confirm("用底表占比替换当前细分？预测及基准的购买率和客单价需重新填写。")
    )
      return;
    const sum = rows.reduce((v, r) => v + r[1], 0);
    let remaining = 1000000;
    model.rows = rows.map(([n, v], i) => {
      const unit =
        i === rows.length - 1 ? remaining : Math.floor((v / sum) * 1e6);
      remaining -= unit;
      return [n, unit / 10000, null, 1, null, unit / 10000, null, 1, null];
    });
    q("szScope").value = src;
    q("szBase").value = "";
    q("szBenchmark").value = "";
    delete model.reference;
    mount();
  });
  q("szExcel").onclick = async () => {
    try {
      await api({ mode: "sizing", model }, true);
    } catch (e) {
      status(e.message);
    }
  };
  q("szDone").onclick = () => {
    if (model.plan && model.view !== "segments")
      return insert(advanced.slide());
    const cv = el("canvas");
    cv.width = 1500;
    cv.height = 600;
    const ctx = cv.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, 1500, 600);
    const max = Math.max(...output.flatMap((r) => r.slice(1, 3)), 1);
    const colors = ["#464fb0", "#c59b63"];
    const names = ["预测", "Benchmark"];
    const step = 1300 / output.length;
    ctx.font = "22px sans-serif";
    ctx.textAlign = "center";
    output.forEach(([n, x, y], i) => {
      const cx = 100 + step * (i + 0.5);
      [x, y].forEach((v, j) => {
        ctx.fillStyle = colors[j];
        ctx.fillRect(
          cx + (j ? 0 : -0.34) * step,
          500 - (v / max) * 400,
          step * 0.33,
          (v / max) * 400,
        );
      });
      ctx.fillStyle = "#243050";
      ctx.fillText(n, cx, 542, step * 0.95);
    });
    names.forEach((n, i) => {
      ctx.fillStyle = colors[i];
      ctx.fillText(n + " · 元", 600 + i * 260, 48);
    });
    const caption =
      "年金额预测 " +
      fmt(output.reduce((a, r) => a + r[1], 0)) +
      " 元，较基准差额 " +
      fmt(output.reduce((a, r) => a + r[3], 0)) +
      " 元";
    insert({
      tool: "sizing",
      model,
      title: model.title,
      chartName: "市场规模测算",
      caption,
      source: model.scope + " / " + model.benchmark,
      table: {
        columns: ["细分", "预测年金额", "基准年金额", "差额"],
        rows: output,
      },
      img: cv.toDataURL(),
      native: {
        horizontal: false,
        labels: output.map((r) => r[0]),
        series: names.map((name, j) => ({
          name,
          type: "bar",
          values: output.map((r) => r[j + 1]),
          stack: "",
          right: false,
        })),
        percent: [false],
      },
    });
  };
  mount();
  if (standalone && !page && q("mtMap").children.length) {
    q("mtMap").querySelector("button").click();
  }
}
