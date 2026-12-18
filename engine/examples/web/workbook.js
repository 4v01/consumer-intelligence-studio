// A local, project-scoped report editor. No cell data is sent to external services.
function openWorkbook({ project, pages = [], at = 0, theme }) {
  const d = document.createElement("dialog");
  d.id = "workbook";
  d.setAttribute("aria-label", "Excel 报告");
  d.innerHTML = `
 <div class="wbbar"><strong>Excel 报告</strong><select aria-label="输出方式" id="wbMode"><option value="report">联动工作簿</option><option value="flat">选列给 GPT · XLSX</option><option value="csv">选列给 GPT · CSV</option></select><span></span><button id="wbClose">关闭</button></div>
 <div class="wbbody">
 <aside><b>01　数据来源</b><select id="wbSource" aria-label="来源"></select><small id="wbScope"></small>
 <div class="wbline"><b>导出字段</b><button id="wbSafe">常用</button><button id="wbNone">清空</button></div>
 <div id="wbFields"></div><small>＊可能含身份或原文信息。请逐列检查，选列不会自动脱敏。</small></aside>
 <div class="wbmain"><div id="wbDesign">
 <div class="wbline"><b>02　工作簿设置</b><small>总览　/　明细　/　分类汇总　/　交叉分析　/　核对</small></div>
 <div class="wbgrid"><label>报告名称<input id="wbTitle" maxlength="70" value="社媒研究报告"></label>
 <label>配色<select id="wbTheme"><option value="studio">鸢尾蓝</option><option value="rose">玫瑰金</option><option value="jade">孔雀绿</option></select></label>
 <label>汇总指标<select id="wbMetric"></select></label><label>目标值<input id="wbTarget" type="number" placeholder="选填"></label>
 <label>行分类<select id="wbBy"></select></label><label>列拆分<select id="wbSplit"></select></label>
 <label><input type="checkbox" id="wbHeat" checked> 交叉表热力色</label><label><input type="checkbox" id="wbCompact"> 紧凑行距</label></div>
 <div class="wbline"><b>03　独立判断列</b><button id="wbRange">按指标拆两档</button><button id="wbAdd">＋ 加一列</button></div>
 <small>可选，每列一个条件。只有单一命中才归类。异常优先，其余重叠或漏分的记录单列复核。</small>
 <div id="wbRules"></div></div>
 <div class="wbline"><b id="wbLabel">逐行预览</b><label id="wbExceptions"><input type="checkbox" id="wbIssues"> 只看待复核</label><button id="wbPrev">上一页</button><button id="wbNext">下一页</button></div>
 <div id="wbCounts"></div><div id="wbScroll"></div>
 </div></div>
 <div class="wbbar"><span id="wbStatus" role="status"></span><button id="wbSave">导出工作簿</button></div>`;
  document.body.append(d);
  const q = (id) => d.querySelector("#wb" + id),
    source = q("Source"),
    mode = q("Mode"),
    rules = q("Rules"),
    save = q("Save");
  const text = (node, str) => (node.textContent = str);
  const el = (tag, str) => {
    const n = document.createElement(tag);
    if (str != null) text(n, str);
    return n;
  };
  const option = (node, label, value = label) =>
    node.add(new Option(label, value));
  const choices = [];
  if (project)
    for (const [key, name] of [
      ["posts", "项目 · 去重主帖"],
      ["comments", "项目 · 导入评论"],
      ["snapshots", "项目 · 评论观测"],
    ]) {
      choices.push({ source: key, project });
      option(source, name, key);
    }
  pages.forEach((p, i) => {
    let table = p.table;
    if (!table?.rows?.length && p.native?.labels) {
      const { labels, series } = p.native;
      table = {
        columns: ["维度", ...series.map((s) => s.name)],
        rows: labels.map((x, j) => [x, ...series.map((s) => s.values[j])]),
      };
    }
    if (table?.rows?.length) {
      choices.push({ source: "chart", table });
      option(source, "图页 " + (i + 1) + " · " + p.title, "page" + i);
    }
  });
  if (
    !project &&
    choices.length &&
    [...source.options].some((o) => o.value === "page" + at)
  )
    source.value = "page" + at;
  if (["rose", "jade"].includes(theme)) q("Theme").value = theme;
  let meta,
    offset = 0,
    seq = 0,
    timer,
    busy = false;
  const report = () => mode.value === "report";
  const selected = () =>
    [...q("Fields").querySelectorAll(":checked")].map((c) => c.value);
  const message = (s) => text(q("Status"), s);
  async function call(body, file = false) {
    const res = await fetch("/workbook", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw Error((await res.json()).error);
    return file ? res.blob() : res.json();
  }
  function payload() {
    return {
      ...choices[source.selectedIndex],
      fingerprint: meta.fingerprint,
      columns: selected(),
      rules: report()
        ? [...rules.children].map((row) =>
            Object.fromEntries(
              [...row.querySelectorAll("[name]")].map((t) => [t.name, t.value]),
            ),
          )
        : [],
      by: q("By").value,
      split: q("Split").value,
      metric: q("Metric").value,
      title: q("Title").value,
      theme: q("Theme").value,
      heat: q("Heat").checked,
      compact: q("Compact").checked,
      target: q("Target").value,
    };
  }
  function dimensions(reset = false) {
    const cols = meta.columns.filter((c) => selected().includes(c.name));
    for (const [id, hint, limit] of [
      ["By", "平台", 100],
      ["Split", "发布月份", 36],
      ["Metric", "互动量", 0],
    ]) {
      const s = q(id),
        old = s.value;
      s.replaceChildren();
      option(s, limit ? "全部" : "记录数", "");
      for (const c of cols)
        if (limit ? c.distinct + Number(c.missing > 0) <= limit : c.numeric)
          option(s, c.name);
      const pick = reset
        ? [
            hint,
            ...(limit ? [] : cols.filter((c) => c.numeric).map((c) => c.name)),
          ].find((name) => [...s.options].some((o) => o.value === name))
        : old;
      s.value = pick || "";
      if (s.selectedIndex < 0) s.selectedIndex = 0;
    }
    for (const s of rules.querySelectorAll("select[name=field]")) {
      const old = s.value;
      s.replaceChildren();
      if (!selected().includes(old)) option(s, "请重新选列", "");
      selected().forEach((n) => option(s, n));
      s.value = selected().includes(old) ? old : "";
    }
  }
  function add(name, field, op, value) {
    const row = el("div");
    row.innerHTML =
      '<input aria-label="类别名" name="name" maxlength="28"><select aria-label="判断字段" name="field"></select><select aria-label="运算" name="op"></select><input aria-label="比较值" name="value" placeholder="比较值"><button aria-label="移除判断列">移除</button>';
    const [n, f, o, v, b] = row.children;
    selected().forEach((x) => option(f, x));
    for (const x of [">=", ">", "<", "<=", "=", "包含", "为空"]) option(o, x);
    n.value = name;
    f.value = field;
    o.value = op;
    v.value = value;
    o.onchange = () => (v.disabled = o.value === "为空");
    b.onclick = () => {
      row.remove();
      refresh();
    };
    rules.append(row);
  }
  function draw(result, body) {
    const k = body.rules.length,
      start = body.columns.length + 1;
    text(
      q("Label"),
      "预览 · " +
        (result.total ? offset + 1 : 0) +
        "–" +
        (offset + result.rows.length) +
        " / " +
        result.total,
    );
    q("Prev").disabled = !offset;
    q("Next").disabled = offset + 12 >= result.total;
    text(
      q("Counts"),
      k
        ? "1 命中  ·  0 不满足  ·  −1 异常　  " +
            Object.entries(result.counts)
              .map(([s, n]) => s + " " + n)
              .join("　")
        : "",
    );
    const table = el("table");
    if (k) result.columns.push("复核依据");
    for (const row of result.rows) {
      if (!k) break;
      const why = body.rules.flatMap(({ name, field, op, value }, index) => {
        const x = row[body.columns.indexOf(field) + 1];
        switch (row[start + index]) {
          case -1:
            return [field + (x == null ? " 缺值" : " 需数字")];
          case 1:
            return [
              name +
                " · " +
                field +
                " " +
                op +
                (op === "为空" ? "" : " " + value),
            ];
          default:
            return [];
        }
      });
      row.push([...new Set(why)].join(" / ") || "没有符合条件的列");
    }
    [result.columns, ...result.rows].forEach((r, i) => {
      const tr = table.insertRow();
      r.forEach((v, j) => {
        const cell = el(i ? "td" : "th", v ?? "—");
        cell.title = String(v ?? "缺值");
        if (i && j >= start && j < start + k)
          cell.className = v === 1 ? "yes" : v === -1 ? "warn" : "no";
        if (i && k && j === r.length - 3 && v !== "单一命中")
          cell.className = "warn";
        tr.append(cell);
      });
    });
    q("Scroll").replaceChildren(table);
    if (k && table.scrollWidth > q("Scroll").clientWidth)
      q("Scroll").scrollLeft = Math.max(
        0,
        table.rows[0].cells[start].offsetLeft -
          table.rows[0].cells[0].offsetLeft -
          120,
      );
    message(
      report()
        ? body.columns.length +
            " 列明细 · " +
            k +
            " 列判断 · 导出完整样本，筛选仅用于预览"
        : "仅导出所选 " +
            body.columns.length +
            " 列，共 " +
            meta.count +
            " 行。无隐藏底表，不会上传到 GPT。",
    );
    save.disabled = busy;
  }
  function refresh(page = 0) {
    const id = ++seq;
    clearTimeout(timer);
    offset = page;
    save.disabled = true;
    q("Scroll").replaceChildren();
    text(q("Counts"), "");
    text(q("Label"), "逐行预览");
    q("Prev").disabled = q("Next").disabled = true;
    q("Design").hidden = !report();
    text(save, report() ? "导出工作簿" : "下载所选列");
    const k = rules.children.length;
    q("Exceptions").hidden = !report() || !k;
    q("By").disabled = !!k;
    if (k && !q("By").querySelector("[data-auto]")) {
      const o = new Option("按判断结果", "");
      o.dataset.auto = "1";
      q("By").append(o);
      o.selected = true;
    }
    if (!k) q("By").querySelector("[data-auto]")?.remove();
    q("Range").disabled = !!k || !q("Metric").value;
    q("Add").disabled = k >= 8 || !selected().length;
    d.style.setProperty(
      "--tone",
      { studio: "#4149ac", rose: "#87365a", jade: "#11554e" }[q("Theme").value],
    );
    if (!meta) return;
    if (!selected().length) return message("请至少选择一列");
    message("正在核对…");
    timer = setTimeout(async () => {
      const body = payload();
      try {
        const r = await call({
          ...body,
          mode: "preview",
          layout: mode.value,
          issues: q("Issues").checked,
          offset,
        });
        if (id === seq) draw(r, body);
      } catch (e) {
        if (id === seq) message(e.message);
      }
    }, 180);
  }
  async function load() {
    meta = null;
    q("Fields").replaceChildren();
    rules.replaceChildren();
    q("Issues").checked = false;
    refresh();
    const id = seq;
    message("正在读取…");
    text(q("Scope"), "");
    if (!choices.length) return message("请先选择研究项目或添加有数据的图页");
    try {
      const m = await call({
        ...choices[source.selectedIndex],
        mode: "schema",
      });
      if (id !== seq) return;
      meta = m;
      text(q("Scope"), m.scope + " · " + m.count + " 行");
      for (const c of m.columns) {
        const label = el("label"),
          box = el("input");
        box.type = "checkbox";
        box.value = c.name;
        box.checked = !c.sensitive && q("Fields").children.length < 4;
        box.dataset.safe = String(box.checked);
        label.append(
          box,
          el("span", c.name + (c.sensitive ? " ＊" : "")),
          el("small", c.missing ? "缺 " + c.missing : c.numeric ? "数字" : ""),
        );
        q("Fields").append(label);
      }
      dimensions(true);
      refresh();
    } catch (e) {
      if (id === seq) message(e.message);
    }
  }
  q("Add").onclick = () => {
    add(
      "分类 " + (rules.children.length + 1),
      q("Metric").value || selected()[0],
      q("Metric").value ? ">=" : "=",
      "",
    );
    refresh();
  };
  q("Range").onclick = () => {
    add(
      q("Metric").value === "互动量" ? "高互动" : "达到阈值",
      q("Metric").value,
      ">=",
      "100",
    );
    add(
      q("Metric").value === "互动量" ? "常规" : "低于阈值",
      q("Metric").value,
      "<",
      "100",
    );
    refresh();
  };
  for (const id of ["Safe", "None"])
    q(id).onclick = () => {
      if (!meta) return;
      for (const c of q("Fields").querySelectorAll("input"))
        c.checked = id === "Safe" && c.dataset.safe === "true";
      dimensions(true);
      refresh();
    };
  q("Prev").onclick = () => refresh(offset - 12);
  q("Next").onclick = () => refresh(offset + 12);
  d.oninput = (e) => {
    if (e.target === source) return load();
    if (q("Fields").contains(e.target)) dimensions();
    if (meta) refresh();
  };
  save.onclick = async () => {
    const id = seq,
      kind = mode.value;
    busy = true;
    save.disabled = true;
    message("正在生成…");
    try {
      const blob = await call({ ...payload(), mode: kind }, true);
      if (id !== seq) return;
      const a = el("a");
      a.href = URL.createObjectURL(blob);
      a.download =
        kind === "report"
          ? "Studio-Report.xlsx"
          : kind === "csv"
            ? "Studio-Selected.csv"
            : "Studio-Selected.xlsx";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      message("已生成 " + a.download);
    } catch (e) {
      if (id === seq) message(e.message);
    } finally {
      busy = false;
      if (id === seq) save.disabled = false;
      else if (d.open) refresh();
    }
  };
  q("Close").onclick = () => d.close();
  d.onclose = () => {
    seq++;
    clearTimeout(timer);
    d.remove();
  };
  d.showModal();
  load();
}
