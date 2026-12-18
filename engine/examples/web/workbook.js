// A local, project-scoped report editor. No cell data is sent to external services.
function openWorkbook({ project, pages = [], at = 0, theme }) {
  const d = document.createElement("dialog");
  d.id = "workbook";
  d.setAttribute("aria-label", "Excel 报告");
  d.innerHTML = `
 <div class="wbbar"><strong>Excel 报告</strong><select aria-label="输出方式" id="wbMode"><option value="report">联动工作簿</option><option value="flat">选列给 GPT · XLSX</option><option value="csv">选列给 GPT · CSV</option></select><span></span><button id="wbSizing">市场测算</button><button id="wbClose">关闭</button></div>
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
 <div id="wbRules"></div><div class="wbline"><select id="wbTemplates" aria-label="规则模板"></select><button id="wbApply">套用</button><button id="wbStore">保存模板</button><button id="wbRemove">删除模板</button></div><div id="wbTree" hidden></div></div>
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
      choices.push({ source: "chart", table, project: project ?? p.project });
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
    o.onchange();
    b.onclick = () => {
      row.remove();
      branch = "";
      refresh();
    };
    rules.append(row);
  }
  let branch = "",
    library = [];
  async function templates(args = { mode: "templates" }) {
    try {
      library = await call(args);
      const s = q("Templates");
      s.replaceChildren();
      option(s, "本机规则模板 · " + library.length, "");
      for (const item of library) option(s, item.name, item.id);
      if (args.mode === "store") {
        s.selectedIndex = 1;
        message("模板已保存，仅含规则");
      }
    } catch (e) {
      message(e.message);
    }
  }
  const template = () => library[q("Templates").selectedIndex - 1];
  q("Apply").onclick = () => {
    const item = template();
    if (!item || !meta) return message("请先选择模板和数据来源");
    const missing = item.rules.filter((r) => !selected().includes(r.field));
    if (missing.length)
      return message(
        "缺少已选字段，请先勾选或更换来源 · " +
          missing.map((r) => r.field).join("、"),
      );
    if (
      rules.children.length &&
      !confirm("替换当前判断列？已保存的修正仍保留在原规则下。")
    )
      return;
    rules.replaceChildren();
    for (const r of item.rules) add(r.name, r.field, r.op, r.value);
    branch = "";
    q("Issues").checked = false;
    refresh();
  };
  q("Remove").onclick = () => {
    const item = template();
    if (item && confirm("删除本机模板「" + item.name + "」？"))
      templates({ mode: "remove", id: item.id });
  };
  q("Store").onclick = () => {
    if (!meta || !rules.children.length) return message("请先添加判断列");
    const name = prompt("模板名称 · 仅在本机保存类别、字段、条件和比较值");
    if (name) templates({ ...payload(), mode: "store", name });
  };
  function tree(result, body) {
    const root = q("Tree");
    root.hidden = !body.rules.length;
    if (root.hidden) return;
    const leaves = el("div");
    function node(name, label, count, condition) {
      const b = el("button");
      b.append(el("strong", label + " · " + count), el("small", condition));
      b.setAttribute("aria-pressed", String(branch === name));
      b.onclick = () => {
        branch = name === branch ? "" : name;
        q("Issues").checked = false;
        refresh();
      };
      return b;
    }
    result.branches.forEach(({ name, count }, i) => {
      const rule = body.rules[i];
      leaves.append(
        node(
          name,
          name,
          count,
          rule
            ? rule.field +
                " " +
                rule.op +
                " " +
                (rule.op === "为空" ? "" : rule.value)
            : ["无条件满足", "多个条件满足", "输入异常"][i - body.rules.length],
        ),
      );
    });
    root.replaceChildren(
      node(
        "",
        "最终归类",
        meta.count,
        "待复核 " + result.pending + " · 已修正 " + result.corrected,
      ),
      leaves,
    );
  }
  function inspect(result, body, index) {
    const line = result.rows[index][0],
      edit = result.edits[index];
    const panel = el("dialog");
    panel.id = "wbInspect";
    panel.innerHTML = `
    <div class="wbbar"><strong></strong><span></span><button>返回</button></div>
    <div class="wbdetail"><div class="wbvalues"></div>
    <div class="wbline"><b>人工修正</b><small>保留原判 · 修正仅匹配当前快照和规则</small></div>
    <div class="wbedit"><select aria-label="修正类别"></select><input aria-label="修正理由" placeholder="填写修正或撤销理由" maxlength="240"><button id="wbCommit">保存修正</button></div>
    <p role="status"></p><details hidden id="wbHistory"><summary>修正历史 · UTC</summary></details>
    <div class="wbline"><b>公式追踪</b><small>当前已保存结果 · 点击单元格查看公式</small></div>
    <div class="wbpath"></div></div>`;
    d.append(panel);
    panel.oninput = (e) => {
      e.stopPropagation();
      text(get("p"), "");
    };
    const get = (s) => panel.querySelector(s);
    text(
      get("strong"),
      "明细行 " +
        line +
        "　·　" +
        result.rows[index].at(-2) +
        " → " +
        result.rows[index].at(-1),
    );
    const values = get(".wbvalues");
    body.columns.forEach((n, i) =>
      values.append(
        el("span", n + "　" + (result.rows[index][i + 1] ?? "缺值")),
      ),
    );
    const choice = get("select"),
      reason = get("input"),
      status = get("p"),
      commit = get("#wbCommit");
    option(choice, edit.choice ? "撤销，恢复原判" : "选择人工类别", "");
    body.rules.forEach((r) => option(choice, r.name));
    choice.value = edit.choice || "";
    if (edit.revision)
      text(
        status,
        (edit.choice ? "上次修正 · " + edit.choice : "已撤销") +
          "　" +
          edit.reason,
      );
    const close = () => panel.close();
    panel.onclose = () => panel.remove();
    get("button").onclick = close;
    panel.showModal();
    commit.onclick = async () => {
      if (!choice.value && !edit.choice) return text(status, "请选择人工类别");
      if (!reason.value.trim()) return text(status, "请填写理由");
      commit.disabled = true;
      try {
        await call({
          ...body,
          mode: "edit",
          line,
          scope: result.scope,
          revision: edit.revision || 0,
          choice: choice.value,
          reason: reason.value,
        });
        close();
        refresh(offset);
      } catch (e) {
        text(status, e.message);
        commit.disabled = false;
      }
    };
    const path = get(".wbpath");
    text(path, "正在计算…");
    call({ ...body, mode: "trace", line })
      .then(({ steps, history }) => {
        const log = get("#wbHistory");
        log.hidden = !history.length;
        for (const [date, original, choice, reason] of history)
          log.append(
            el(
              "p",
              date +
                "　" +
                original +
                " → " +
                (choice || "撤销") +
                "　" +
                reason,
            ),
          );
        path.replaceChildren();
        for (const [label, cell, value, formula] of steps) {
          const item = el("details"),
            summary = el("summary");
          summary.append(el("span", cell), el("b", label), el("span", value));
          item.append(summary, el("code", formula));
          path.append(item);
        }
      })
      .catch((e) => text(path, e.message));
  }

  function draw(result, body) {
    offset = result.offset;
    tree(result, body);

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
        ? "1 命中  ·  0 不满足  ·  −1 异常　 原判合计 · " +
            Object.entries(result.counts)
              .map(([s, n]) => s + " " + n)
              .join("　")
        : "",
    );
    const table = el("table");
    if (k) result.columns.push("复核依据", "操作");
    const rows = result.rows.map((r) => r.slice());
    for (const row of rows) {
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
    [result.columns, ...rows].forEach((r, i) => {
      const tr = table.insertRow();
      r.forEach((v, j) => {
        const cell = el(i ? "td" : "th", v ?? "—");
        cell.title = String(v ?? "缺值");
        if (i && j >= start && j < start + k)
          cell.className = v === 1 ? "yes" : v === -1 ? "warn" : "no";
        if (i && k && j === start + k + 2 && v !== "单一命中")
          cell.className = "warn";
        if (i && k && j === start + k + 4 && result.edits[i - 1].choice) {
          cell.className = "yes";
          cell.title = result.edits[i - 1].reason;
          cell.append(el("small", " · 人工"));
        }
        tr.append(cell);
      });
    });
    if (k)
      for (let i = 1; i < table.rows.length; i++) {
        const b = el("button", "复核 / 追踪");
        b.onclick = () => inspect(result, body, i - 1);
        table.rows[i].insertCell().append(b);
      }
    q("Scroll").replaceChildren(table);
    if (
      k &&
      body.columns.length > 4 &&
      table.scrollWidth > q("Scroll").clientWidth
    )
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
    q("Sizing").disabled = busy;
  }
  function refresh(page = 0) {
    const id = ++seq;
    clearTimeout(timer);
    offset = page;
    save.disabled = true;
    q("Scroll").replaceChildren();
    q("Tree").hidden = true;
    text(q("Counts"), "");
    text(q("Label"), "逐行预览");
    q("Prev").disabled = q("Next").disabled = true;
    q("Design").hidden = !report();
    q("Sizing").disabled = true;
    q("Sizing").hidden = !report();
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
          branch: report() ? branch : "",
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
    branch = "";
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
      branch = "";
      for (const c of q("Fields").querySelectorAll("input"))
        c.checked = id === "Safe" && c.dataset.safe === "true";
      dimensions(true);
      refresh();
    };
  q("Prev").onclick = () => refresh(offset - 12);
  q("Next").onclick = () => refresh(offset + 12);
  d.oninput = (e) => {
    if (e.target === q("Templates")) return;
    branch = "";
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
  q("Sizing").onclick = async () => {
    const id = seq,
      chosen = pages.find((_, i) => source.value === "page" + i);
    try {
      const args = payload();
      const data =
        chosen?.tool === "sizing"
          ? null
          : await call({ ...args, mode: "segments" });
      if (id !== seq) return;
      openMarketing({
        tool: "sizing",
        page: chosen?.tool === "sizing" ? chosen : null,
        theme: q("Theme").value,
        pages: data ? [{ title: data.label, table: data }] : [],
      });
    } catch (e) {
      message(e.message);
    }
  };
  q("Close").onclick = () => d.close();
  d.onclose = () => {
    seq++;
    clearTimeout(timer);
    d.remove();
  };
  d.showModal();
  templates();
  load();
}
