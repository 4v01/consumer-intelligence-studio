// Project snapshots use a common vocabulary and a shared model across both periods.
const lensGroup = "研究图谱";
function lensPlots(report, add) {
  if (!report) return;
  const plot = (...args) => add(lensGroup, ...args);
  const keys = ["前期", "后期"];
  const heads = [
    "维度",
    "前期量",
    "后期量",
    "前期 %",
    "后期 %",
    "变化 pp",
    "JSD 贡献 bit",
  ];
  const matrix = (title, note, head, rows) => {
    const x = [...new Set(rows.map((r) => r[1]))],
      y = [...new Set(rows.map((r) => r[0]))];
    plot(
      title,
      note,
      head,
      rows,
      heat(
        x,
        y,
        rows.map((r) => [x.indexOf(r[1]), y.indexOf(r[0]), r.at(-1)]),
      ),
    );
  };
  const tags = ["负面", "中性", "正面", "未判"];
  plot(
    "情感构成与未判率",
    "分母为各期未排除的全部记录。先检查未判占比，再比较负面占比。",
    ["期间", "总量", "已判", ...tags.map((v) => v + " %")],
    report.mix,
    cart(
      keys,
      tags.map((v, i) => ({
        ...bar(
          v + " %",
          report.mix.map((r) => r[3 + i]),
        ),
        stack: "情感",
      })),
    ),
  );
  const names = { platform: "平台", terms: "用词", labels: "已判情感" };
  const shifts = Object.entries(report.shifts);
  const bases = report.mix.map((r) => r[2]).join(" / ");
  const warning = report.mix.some((r) => r[2] < 20)
    ? "已判样本少，仅作探索。"
    : "";
  const bits = shifts.map(([k, v]) => [names[k], v.bits]);
  plot(
    "分布漂移 · Jensen-Shannon",
    "0 表示两期分布相同，1 表示没有共同类别。平台按记录、用词按词频、情感按已判记录计，前后期已判 " +
      bases +
      " 条。" +
      warning,
    ["分布", "JSD · bit"],
    bits,
    cart(
      bits.map((r) => r[0]),
      [
        bar(
          "JSD · bit",
          bits.map((r) => r[1]),
        ),
      ],
      true,
    ),
  );
  for (const [key, v] of shifts) {
    const labels = v.rows.map((r) => r[0]);
    if (!v.rows.some((r) => r[5])) {
      plot(
        names[key] + "两期对照",
        "两期占比在展示精度下相同。底表保留频数与分布漂移贡献。",
        heads,
        v.rows,
        cart(
          labels,
          keys.map((k, i) =>
            bar(
              k + " %",
              v.rows.map((r) => r[3 + i]),
            ),
          ),
          true,
        ),
      );
      continue;
    }
    plot(
      names[key] + "漂移贡献",
      (key === "labels" ? "前后期已判 " + bases + " 条。" + warning : "") +
        "按对总漂移的贡献选取前 12 项，横轴为后期减前期的占比变化。正负表示占比升降，底表列出各项贡献。",
      heads,
      v.rows,
      cart(
        labels,
        [
          bar(
            "变化 · 百分点",
            v.rows.map((r) => r[5]),
          ),
        ],
        true,
      ),
    );
  }
  if (report.breakdown.length) {
    const rows = report.breakdown;
    const total = rows.reduce((a, r) => a + r[5] + r[6], 0);
    plot(
      "负面率变化拆解",
      "两期共同平台的已判负面率变化 " +
        total.toFixed(2) +
        " 个百分点。用两期均值作权重，分开观察平台内变化与平台份额变化，不作因果归因。",
      [
        "平台",
        "前期已判",
        "后期已判",
        "前期负面 %",
        "后期负面 %",
        "平台内 pp",
        "结构 pp",
      ],
      rows,
      cart(
        rows.map((r) => r[0]),
        ["平台内 pp", "结构 pp"].map((v, i) =>
          bar(
            v,
            rows.map((r) => r[i + 5]),
          ),
        ),
        true,
      ),
    );
  }
  if (report.shifts.terms) {
    const rows = report.shifts.terms.rows;
    plot(
      "词汇迁移象限",
      "横轴为前期词频占比，纵轴为后期占比。仅显示贡献最大的词，不能据此推断购买意愿。",
      heads,
      rows,
      {
        grid,
        xAxis: { ...axis, name: "前期 %" },
        yAxis: { ...axis, name: "后期 %" },
        series: [
          {
            type: "scatter",
            symbolSize: 14,
            label: { show: true, position: "top", formatter: "{b}" },
            labelLayout: { hideOverlap: true },
            data: rows.map((r) => ({ name: r[0], value: [r[3], r[4]] })),
          },
        ],
      },
    );
  }
  if (report.association.length)
    matrix(
      "关键词共现 · Jaccard",
      "按两期合计词频选前 14 词。同一条内重复出现只算一次，数值为共同出现篇数除以至少出现其一的篇数。",
      ["词 A", "词 B", "共同记录", "Jaccard"],
      report.association,
    );
  if (report.edits.length)
    matrix(
      "人工复核迁移矩阵",
      "行是复核前标签，列是人工最终标签。只统计两端均有三分类的复核记录，不能外推到未复核样本。",
      ["复核前", "人工确认", "记录数"],
      report.edits,
    );
  const t = report.topics;
  if (t) {
    const labels = t.rows.map((r) => r[0]);
    plot(
      "LDA 主题份额",
      "在两期合并语料上训练同一个本地模型，按每条记录的主题权重取平均。有效文本 " +
        t.base.join(" / ") +
        " 条，主题词供人工命名。",
      ["主题", "代表词", "前期 %", "后期 %", "变化 pp"],
      t.rows,
      cart(
        labels,
        keys.map((k, i) =>
          bar(
            k + " %",
            t.rows.map((r) => r[i + 2]),
          ),
        ),
        true,
      ),
    );
    if (t.by_label.length)
      matrix(
        "主题与情感交叉",
        "每行是同一情感标签下的平均主题权重，每行合计约 100%。它回答不同情绪各自在谈什么。",
        ["情感", "主题", "该情感样本", "平均权重 %"],
        t.by_label.flatMap(([name, n, ...weights]) =>
          weights.map((v, i) => [name, labels[i], n, v]),
        ),
      );
  }
  const edges = report.association
    .filter(([a, b, n]) => a < b && n >= 2)
    .sort((a, b) => b[3] - a[3] || b[2] - a[2])
    .slice(0, 24);
  if (edges.length) {
    const names = new Set(edges.flatMap((r) => r.slice(0, 2)));
    const nodes = report.association.filter(
      ([a, b]) => a === b && names.has(a),
    );
    const max = Math.max(...nodes.map((r) => r[2]));
    plot(
      "语义网络 · 关键词共现",
      "节点大小表示出现篇数，连线粗细表示 Jaccard 相似度。保留至少共同出现两次的前 24 对，连接不代表因果。",
      ["词 A", "词 B", "共同篇数", "Jaccard"],
      edges,
      {
        series: [
          {
            type: "graph",
            layout: "none",
            left: "16%",
            right: "16%",
            top: "14%",
            bottom: "14%",
            emphasis: { focus: "adjacency" },
            label: { show: true, position: "bottom", color: "#163847" },
            data: nodes.map(([name, , value], i) => {
              const angle = (i * 2 * Math.PI) / nodes.length;
              return {
                name,
                value,
                x: Math.cos(angle),
                y: nodes.length === 2 ? i : Math.sin(angle),
                symbolSize: 14 + 28 * Math.sqrt(value / max),
                itemStyle: { color: palette[i % palette.length] },
              };
            }),
            links: edges.map(([source, target, n, value]) => ({
              source,
              target,
              value,
              lineStyle: {
                width: 1 + 5 * value,
                opacity: 0.48,
                color: "#458c89",
              },
            })),
          },
        ],
      },
    );
  }
  if (t?.river?.length >= 2) {
    const labels = t.rows.map((r) => r[0]);
    const opt = cart(
      t.river.map((r) => r[0]),
      labels.map((name, i) => ({
        ...line(
          name,
          t.river.map((r) => r[i + 2]),
        ),
        stack: "主题",
        areaStyle: { opacity: 0.85 },
        showSymbol: false,
        lineStyle: { width: 1 },
      })),
    );
    opt.xAxis.boundaryGap = false;
    opt.yAxis = { ...axis, max: 100 };
    plot(
      "主题演化河流图",
      "同一 LDA 模型的主题权重占比，纵轴为 %。按有记录的日期、月份或年份等距排列，未观测时段跳过。底表列出各期样本量。",
      ["期间", "有效篇数", ...labels],
      t.river,
      opt,
    );
  }
  if (report.points?.length) {
    plot(
      "UMAP · 文本邻域",
      "本地 TF-IDF 余弦距离投影，最多抽取 400 条。颜色区分前后期，坐标无业务单位。近邻供探索，不能据此认定人群或因果关系。",
      ["点号", "期间", "X", "Y", "词语片段"],
      report.points,
      {
        legend: {},
        grid,
        xAxis: { ...axis, scale: true },
        yAxis: { ...axis, scale: true },
        series: keys.map((name) => ({
          type: "scatter",
          name,
          symbolSize: 9,
          data: report.points
            .filter((r) => r[1] === name)
            .map((r) => ({ name: r[4], value: r.slice(2, 4) })),
        })),
      },
    );
  }
  const d = report.diagnostics;
  if (d) {
    if (d.shap.length)
      plot(
        "SHAP · 负面识别特征",
        "本地逻辑回归，人工复核 " +
          d.n +
          " 条，负面 " +
          d.negative +
          " 条。按平均绝对 SHAP 排序，单位为对数几率。底表系数正值表示词权重增加推高负面评分。",
        ["词", "平均绝对 SHAP", "模型系数"],
        d.shap,
        cart(
          d.shap.map((r) => r[0]),
          [
            bar(
              "平均绝对 SHAP",
              d.shap.map((r) => r[1]),
            ),
          ],
          true,
        ),
      );
    const opt = cart(
      d.bins.map((r) => r[0]),
      [
        bar(
          "实际负面率 %",
          d.bins.map((r) => r[3]),
        ),
        line(
          "平均预测概率 %",
          d.bins.map((r) => r[2]),
        ),
      ],
    );
    opt.yAxis = { ...axis, max: 100 };
    plot(
      "置信度校准 · 负面概率",
      "本地模型分组五折留出，人工复核 " +
        d.n +
        " 条，ECE " +
        d.ece +
        " pp，Brier " +
        d.brier +
        "。仅列非空概率区间，人工选样可能偏置。无法评价外部模型。",
      ["预测区间", "样本数", "平均预测 %", "实际负面 %"],
      d.bins,
      opt,
    );
  }
}
function lensSource(r) {
  return (
    $("sid").selectedOptions[0].text +
    " · " +
    r.scope +
    " · " +
    r.start +
    " — " +
    r.end +
    " · " +
    r.split +
    " 起为后期 · 研究 #" +
    r.run
  );
}
function bindLens() {
  const panel = $("lensPanel");
  panel.hidden = !data.project_id;
  if (panel.hidden) return;
  const history = $("lensHistory");
  api("lens", { sid: $("sid").value, history: true })
    .then((rows) => {
      if (!panel.isConnected) return;
      for (const [id, scope, date, time] of rows)
        history.add(
          new Option(
            "#" + id + " · " + scope + " · " + date + " 起 · " + time + " UTC",
            id,
          ),
        );
      history.hidden = !rows.length;
    })
    .catch((e) => {
      if (panel.isConnected) $("lensStatus").textContent = e.message;
    });
  const r = data.lens;
  if (r) {
    $("lensMap").checked = !!r.project_map;
    $("lensScope").value = r.scope;
    $("lensSplit").value = r.split;
    $("lensK").value = r.k;
    $("lensStatus").textContent =
      "研究 #" +
      r.run +
      " · 前后期 " +
      r.mix.map((v) => v[1]).join(" / ") +
      " 条 · 无日期 " +
      r.missing +
      " · 排除 " +
      r.excluded +
      (r.mix.some((row) => row[2] < 20) ? " · 已判样本偏少，仅作探索" : "") +
      (r.topics ? "" : " · LDA 有效文本或词汇不足") +
      (r.edits.length ? "" : " · 缺少人工复核对") +
      (r.map_reason ? " · " + r.map_reason : "") +
      (r.diagnostics || r.manual == null
        ? ""
        : " · SHAP 与校准需至少 30 条有效人工标签（当前 " +
          r.manual +
          "），负面和非负面各需 5 组不同文本");
  }
  for (const id of ["lensMap", "lensScope", "lensSplit", "lensK"])
    $(id).onchange = () => {
      $("lensStatus").textContent =
        "设置已调整，请点击分析。原有图表仍按上次运行口径展示。";
    };
  $("runLens").onclick = () => load();
  history.onchange = () => history.value && load(history.value);
  async function load(restore) {
    const current = data;
    for (const id of [
      "lensScope",
      "lensSplit",
      "lensK",
      "lensMap",
      "runLens",
      "lensHistory",
    ])
      $(id).disabled = true;
    $("lensStatus").textContent = restore
      ? "读取历史快照…"
      : "正在本地分词、对比并拟合主题…";
    try {
      const result = await api(
        "lens",
        restore
          ? { sid: $("sid").value, restore }
          : {
              sid: $("sid").value,
              scope: $("lensScope").value,
              split: $("lensSplit").value,
              project_map: $("lensMap").checked,
              topics: Number($("lensK").value),
            },
      );
      if (data !== current || !panel.isConnected) return;
      data.lens = result;
      selected = "分布漂移 · Jensen-Shannon";
      gallery();
      $("plotGroup").value = lensGroup;
      $("plotGroup").onchange();
    } catch (e) {
      if (panel.isConnected) $("lensStatus").textContent = e.message;
    } finally {
      if (panel.isConnected)
        for (const id of [
          "lensScope",
          "lensSplit",
          "lensK",
          "lensMap",
          "runLens",
          "lensHistory",
        ])
          $(id).disabled = false;
    }
  }
}
