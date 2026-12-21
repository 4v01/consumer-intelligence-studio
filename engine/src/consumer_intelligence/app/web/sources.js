let coverageRequest = 0;
async function loadCoverage() {
  const current = $("sourceProject")?.value ?? "",
    request = ++coverageRequest;
  const rows = await api("coverage?project=" + encodeURIComponent(current));
  if (request !== coverageRequest || page !== 3) return;
  const n = (x) => x.toLocaleString("zh-CN");
  const volume = (r) => r.posts + r.comments;
  const total = rows.reduce((a, r) => a + volume(r), 0);
  const missing = rows.reduce((a, r) => a + r.missing, 0);
  const covered = rows.filter((r) => r.sid && r.group !== "其他").length;
  const projects = [...new Set(items.map((i) => i.name))];
  $("sources").innerHTML =
    `<div class="row sourceToolbar"><div class="group"><select aria-label="选择项目" id="sourceProject"><option value="">全部项目</option></select><button id="recount">刷新</button></div><div class="group"><a href="/lab#jobs">后台接入 ↗</a><button id="sourceExport">导出覆盖表 ↓</button></div></div>
 <div class="coverageStats">
 <article><small>参考平台已有数据</small><strong>${covered} <em>/ 11</em></strong><div class="meter"><i style="width:${(covered / 11) * 100}%"></i></div></article>
 <article><small>主帖与评论</small><strong>${n(total)}</strong><small>含自定义来源</small></article>
 <article><small>缺少发布时间</small><strong>${n(missing)}</strong><small>${total ? "占全部记录 " + ((100 * missing) / total).toFixed(1) + "%" : "暂无记录"}</small></article>
 <article><small>浏览器扩展</small><strong>6 <em>个平台</em></strong><small>仅小红书支持定时场景</small></article>
 </div>
 <article class="directory"><div class="row"><h2>采集与入库</h2><div class="group"><select aria-label="筛选平台" id="sourceFilter"><option>全部平台</option><option>已有数据</option><option>尚无数据</option><option>时间缺失</option><option>扩展支持</option><option>本机 Crawler</option></select></div></div>
 <p>外部接入支持文件和授权数据源。入库记录不能证明平台在线或采集完整。</p>
 <div id="channelRows"></div>
 <small>按原始平台和作品编号去重，评论另按所属作品和评论编号去重。取最近入库批次的记录，关联评论为库内该作品的共享历史。时间为北京时间。平台别名仅合并展示，不跨别名去重。微信暂按公众号，黑猫投诉图标待确认。</small></article>`;
  const selector = $("sourceProject");
  projects.forEach((s) => selector.add(new Option(s, s)));
  selector.value = current;
  selector.onchange = loadCoverage;
  $("recount").onclick = loadCoverage;
  const headings = [
    "平台",
    "接入方式",
    "主帖",
    "评论",
    "缺时间",
    "最近入库批次",
  ];
  const hasCrawler = (r) =>
    ["小红书", "抖音", "微博", "B站", "快手"].includes(r.name);
  const stats = (r) => [
    r.name,
    r.mode + (hasCrawler(r) ? " / 本机 Crawler" : ""),
    r.posts,
    r.comments,
    r.missing,
    r.sid ? "#" + r.sid + " · " + r.updated.slice(0, 16) : "—",
  ];
  const visible = () =>
    rows.filter(
      (r) =>
        [
          true,
          !!r.sid,
          !r.sid,
          !!r.missing,
          r.mode !== "外部接入",
          hasCrawler(r),
        ][$("sourceFilter").selectedIndex],
    );
  function paint() {
    const chosen = visible();
    $("channelRows").innerHTML = chosen.length
      ? `<div class="sourceScroll"><table><thead><tr>${headings.map((h) => "<th>" + h + "</th>").join("")}<th>操作</th></tr></thead><tbody>${chosen.map((r, i) => `<tr><td><span class="channelIcon tone${rows.indexOf(r) % 6}">${esc([...r.name][0])}</span><b title="${esc(r.aliases.join(" / "))}">${esc(r.name)}</b><small>${esc(r.group)}</small></td><td><span class="mode ${r.mode === "外部接入" ? "" : "native"}">${r.mode}</span>${hasCrawler(r) ? '<a href="/lab#jobs">定点复采 ↗</a>' : ""}</td><td>${n(r.posts)}</td><td>${n(r.comments)}</td><td class="${r.missing ? "warn" : ""}">${n(r.missing)}</td><td>${r.sid ? `<button class="link" onclick="detail(${r.sid})">#${r.sid} · ${r.updated.slice(0, 16)}</button>` : "暂无数据"}</td><td><button data-source="${i}">接入 →</button></td></tr>`).join("")}</tbody></table></div>`
      : '<p class="empty">此筛选条件下没有平台</p>';
    $("channelRows")
      .querySelectorAll("[data-source]")
      .forEach(
        (b) =>
          (b.onclick = () => connectSource(chosen[b.dataset.source], current)),
      );
  }
  $("sourceFilter").onchange = paint;
  paint();
  $("sourceExport").onclick = () =>
    saveTable("Studio-coverage.csv", [
      headings.concat("原始平台名"),
      ...visible().map((r) => [...stats(r), r.aliases.join(" / ")]),
    ]);
}
function saveTable(name, rows) {
  const csv = rows
    .map((row) =>
      row
        .map(
          (x) =>
            '"' +
            String(x)
              .replace(/^([\s]*[=+@-])/, "'$1")
              .replaceAll('"', '""') +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function connectSource(r, project) {
  const single = r.mode === "单页扩展",
    native = !single && r.mode !== "外部接入";
  modal(
    r.name + " · 数据接入",
    `
 <p id="sourceNote"></p><div class="group">${single ? '<a href="/collector.zip">下载单页扩展 ↓</a>' : native ? '<button id="nativeCollect" class="dark">打开登录采集与扩展</button>' : ""}<button id="sourceUpload">导入已有文件</button><a href="/lab#jobs">后台接入 ↗</a><button id="sourceTemplate">下载字段模板</button></div><h3>字段口径</h3><p>平台、原帖 ID 和正文或标题必填。评论沿用原帖 ID，填写评论 ID 和父评论 ID。建议补齐发布时间，区分关键词、账号和指定页面。模板中的示例编号与文字请替换。</p>`,
  );
  $("sourceNote").textContent = single
    ? "打开" +
      {
        微博: "微博正文",
        知乎: "知乎回答或专栏文章",
        微信公众号: "公众号文章",
        B站: "B站视频",
      }[r.name] +
      "，点击扩展的「读取当前公开页」，下载 JSON 后导入。仅提取页面展示的主帖，缺日期请核对。"
    : r.name === "小红书"
      ? "支持搜索卡片、详情、可见评论、账号主页和定时任务。覆盖受实际加载范围限制。"
      : r.name === "抖音"
        ? "扩展可手动读取搜索结果和有稳定编号的可见评论，未提供自动历史遍历。"
        : r.name === "微信公众号"
          ? "导入公众号文章后，可在活动研究中选择发文时间作为事件起点。"
          : "支持已有导出和授权 HTTPS 数据源。当前没有专用在线采集器。";
  if (native)
    $("nativeCollect").onclick = () => {
      collectPanel();
      $("projectName").value = project;
      if (project) $("guideName").value = project;
      document
        .querySelectorAll("#guideSearch [type=checkbox]")
        .forEach((c) => (c.checked = c.value === r.name));
    };
  $("sourceUpload").onclick = () => {
    start();
    $("name").value = project;
  };
  $("sourceTemplate").onclick = () =>
    saveTable("Studio-template.csv", [
      [
        "平台",
        "原帖ID",
        "标题",
        "正文",
        "发布时间",
        "作者编号",
        "评论ID",
        "父评论ID",
        "采集方式",
        "账号类型",
        "识别来源",
      ],
      [
        r.name,
        "P001",
        "",
        "示例主帖",
        "2026-01-01 12:00",
        "A001",
        "",
        "",
        "关键词",
        "",
        "",
      ],
      [
        r.name,
        "P001",
        "",
        "示例评论",
        "2026-01-01 13:00",
        "A002",
        "C001",
        "",
        "指定页面",
        "",
        "",
      ],
    ]);
}
async function pulseOpen(target) {
  const prior = target?.project || $("pulseProject").value,
    post = target?.post || $("pulsePost").value;
  const rows = await api("pulse", { list: true });
  const projects = [
    ...new Set(["", ...items.map((r) => r.name), ...rows.map((r) => r[0])]),
  ];
  $("pulseProject").replaceChildren(
    ...projects.map((n) => new Option(n || "未分项目 · 含旧库", n)),
  );
  $("pulseProject").value = prior || rows.at(-1)?.[0] || projects[1] || "";
  $("pulseProject").onchange = () => {
    const options = rows
      .filter((r) => r[0] === $("pulseProject").value)
      .map(
        ([, s, k]) =>
          new Option(
            s + " · " + k.slice(5),
            {
              小红书: "https://www.xiaohongshu.com/explore/",
              抖音: "https://www.douyin.com/video/",
              微博: "https://weibo.com/detail/",
              B站: "https://www.bilibili.com/video/",
              快手: "https://www.kuaishou.com/short-video/",
            }[s] + k.slice(5),
          ),
      );
    $("pulsePost").replaceChildren(...options);
    if (options.some((o) => o.value === post)) $("pulsePost").value = post;
    $("pulsePost").onchange();
  };
  $("pulsePost").onchange = () => {
    pulseSeq++;
    $("threadUrl").value = $("pulsePost").value;
    clearStudy();
    $("pulseResult").replaceChildren();
    if ($("pulsePost").value) pulseShow();
  };
  $("pulseProject").onchange();
}
async function pulseAudit() {
  const seq = ++pulseSeq;
  const d = await api("pulse", {
    audit: true,
    project: $("pulseProject").value,
  });
  if (seq !== pulseSeq) return;
  clearStudy();
  $("pulseResult").innerHTML =
    `<h2>项目体检 · ${d.count} 个批次内容编号</h2><p>评论快照 · 优先列出最久未观察的 100 篇。间隔按采集时间计算，不自动清除历史。</p>` +
    table(
      ["平台", "原帖", "首次采集", "最近采集", "时点", "评论观测", "距今天数"],
      d.lifecycle,
    ) +
    "<p>同一平台别名或编号前缀差异 · 最多 50 组，需核对是否同一作品。</p>" +
    table(["归一平台", "候选编号", "原始键与批次"], d.aliases) +
    `<p>跨平台同文候选 ${d.duplicates} 组 · 规范化后至少 12 字，最多展示 50 组。仅提示复核，不自动合并。</p>` +
    table(["文本片段", "数量", "平台 · 编号 · 最近批次"], d.groups) +
    `<p>多版本、缺时间或日期冲突 ${d.issues} 条，最多展示 100 条。</p>` +
    table(
      [
        "平台",
        "编号",
        "首次批次",
        "最近批次",
        "观测",
        "文本版本",
        "发布时间种数",
        "缺时间",
      ],
      d.review,
    );
}
let pulseSeq = 0;
async function pulseShow(options = {}) {
  const seq = ++pulseSeq,
    el = $("pulseResult");
  try {
    const d = await api("pulse", {
      project: $("pulseProject").value,
      url: $("threadUrl").value,
      include_backfill: $("includeBackfill").checked,
      ...options,
    });
    if (seq !== pulseSeq) return;
    if (!d.history.length) {
      el.textContent =
        "本项目暂无符合条件的快照。若仅做了深页补采，请勾选包含补采窗口。";
      return;
    }
    const history = d.history.map(([t, ...rest]) => [
      t.slice(0, 23).replace("T", " "),
      ...rest,
    ]);
    const last = d.history.find((r) => r[0] === d.b),
      first = d.history.find((r) => r[0] === d.a);
    const signed = (x) => (x > 0 ? "+" : "") + x;
    const diff =
      last[7] == null || first[7] == null || d.a === d.b
        ? "—"
        : signed(Math.round((last[7] - first[7]) * 10) / 10) + " pp";
    const summary = (arr) =>
      arr
        .map(([n, x]) => (x == null ? "—" : x + "% (n=" + n + ")"))
        .join(" → ");
    clearStudy();
    el.innerHTML =
      `<div class="quarterStrip"><div><small>采集时点</small><strong>${history.length} 次</strong></div><div><small>可见评论</small><strong>${first[1]} → ${last[1]}</strong></div><div><small>已标注</small><strong>${first[4]} → ${last[4]}</strong></div><div><small>净情感变化</small><strong>${diff}</strong></div></div>
 <div class="group pulseRange"><label>起点<select id="pulseA"></select></label><label>终点<select id="pulseB"></select></label><button id="pulseRun" class="dark">比较快照</button></div>
 <div id="pulseStudy"></div><p>共同可见且两次均标注的评论　<b>${summary(d.paired)}</b>　｜　点赞前五名次（含并列）　<b>${summary(d.leaders)}</b></p>
 <p>净情感 =（正面 − 负面）÷ 已标注 × 100。样本、标注和排序变化都会影响结果。仅比较采集时可见的评论，未见不代表删除。旧库缺赞数时留空。</p>` +
      table(
        [
          "采集时点 · 北京",
          "可见",
          "与上次重合",
          "有赞数",
          "已标",
          "正",
          "负",
          "净情感",
          "来源",
        ],
        history,
      ) +
      "<p>按可见评论点赞数降序，同赞并列。可对终点逐条复核，结果仅用于此视图。标签 1 / 0 / −1 对应正、中、负。</p>" +
      table(
        [
          "编号",
          "可见性",
          "前排名",
          "后排名",
          "前赞",
          "后赞",
          "增赞",
          "前标",
          "后标",
          "正文",
          "终点复核",
        ],
        d.changes,
      );
    for (const [id, v] of [
      ["pulseA", d.a],
      ["pulseB", d.b],
    ]) {
      $(id).replaceChildren(
        ...d.history.map(
          (r) => new Option(r[0].slice(0, 23).replace("T", " "), r[0]),
        ),
      );
      $(id).value = v;
    }
    const filters = { event: options.event || "", omit: options.omit || "" };
    $("pulseRun").onclick = () => {
      if ($("pulseA").value > $("pulseB").value) {
        message("起点不能晚于终点");
        return;
      }
      pulseShow({ a: $("pulseA").value, b: $("pulseB").value, ...filters });
    };
    const tr = el.querySelectorAll("table")[1].querySelectorAll("tbody tr");
    d.changes.forEach(([cid, status], i) => {
      if (status === "本次未见" || last[8] === "旧库") return;
      const s = document.createElement("select");
      s.setAttribute("aria-label", "复核 " + cid);
      s.add(new Option("选择", ""));
      for (const [v, n] of [
        ["1", "正面"],
        ["0", "中性"],
        ["-1", "负面"],
        ["", "恢复原标"],
      ])
        s.add(new Option(n, v));
      s.onchange = () =>
        pulseShow({
          a: d.a,
          b: d.b,
          time: d.b,
          cid,
          label: s.value,
          ...filters,
        });
      tr[i].insertCell().append(s);
    });
    renderStudy(d, filters, options.tab || 0);
  } catch (e) {
    el.textContent = e.message;
  }
}

let pulsePlot;
function clearStudy() {
  pulsePlot?.dispose();
  pulsePlot = null;
}
window.addEventListener("resize", () => pulsePlot?.resize());
function renderStudy(d, filters, tab) {
  const r = d.study;
  const project = $("pulseProject").value || "未分项目";
  const post = $("threadUrl").value.split(/[?#]/)[0];
  const source =
    project +
    " · " +
    post +
    " · " +
    d.a.slice(0, 10) +
    " 至 " +
    d.b.slice(0, 10) +
    ($("includeBackfill").checked ? " · 包含深页窗口" : "");
  const labels = [
    "排名迁移",
    "点赞增速",
    "风评与营销",
    "首见队列",
    "事件与突变",
  ];
  const short = (t) => t.slice(5, 16).replace("T", " ");
  const times = r.series.map((x) => x[0]);
  const axis = times.map(short);
  const scene = $("pulseStudy");
  scene.innerHTML = `<div class="studyNav">${labels.map((x, i) => `<button data-study="${i}">${x}</button>`).join("")}</div>
 <div id="studyParams"><label>事件时间 · 北京<input id="studyEvent" type="datetime-local"></label><label>排除评论 ID · 空格或逗号分隔<input id="studyOmit" placeholder="例如 c1, c7"></label><button id="studyGo">应用条件</button></div>
 <div id="studySummary"></div><div id="studyPlot" role="img"></div>
 <p id="studyNote"></p><div class="group"><button id="studyPNG">下载图表 PNG</button><button id="studyCSV">导出底表 CSV</button><button id="studyAdd">加入项目并组装</button><button id="studyDeck" class="dark">导出评论研究 PPT</button><small>全部可用图页 · 备注含评论片段与 ID</small></div>
 <details><summary>核对计算底表</summary><div id="studyData"></div></details>`;
  $("studyEvent").value = filters.event;
  $("studyOmit").value = filters.omit;
  $("studyGo").onclick = () =>
    pulseShow({
      a: d.a,
      b: d.b,
      event: $("studyEvent").value,
      omit: $("studyOmit").value,
      tab,
    });
  const buttons = [...scene.querySelectorAll("[data-study]")];
  buttons.forEach((btn, i) => (btn.onclick = () => draw(i)));
  $("studyAdd").disabled = !d.project_id;
  $("studyAdd").onclick = async () => {
    const current = tab,
      project = d.project_id;
    let slide;
    const available = [];
    try {
      for (let i = 0; i < labels.length; i++) {
        const page = draw(i, true);
        if (page) available.push(page);
        if (i === current) slide = page;
      }
    } finally {
      draw(current);
    }
    if (!slide) return alert("当前图表暂无可导出的数据");
    try {
      const doc = await deckStore.read(project);
      const body = doc.body || {
        pages: [],
        inputs: [1000, 80, 1000, 100, 180, 70, 70],
      };
      if (body.pages.length >= 32) {
        doc.release?.();
        return alert("草稿已有 32 页，请先移除部分页面");
      }
      openAssembly(
        [...body.pages, slide],
        async (pages) => {
          await deckStore.write(doc, { ...body, pages });
          await deckStore.clear(doc);
          message("已保存到项目 Deck");
        },
        { project, doc, inputs: body.inputs, appended: true, charts: available, snapshot: (p) => p },
      );
    } catch (e) {
      alert(e.message);
    }
  };
  $("studyDeck").onclick = async () => {
    const current = tab;
    const pages = [];
    try {
      for (let i = 0; i < labels.length; i++) {
        const page = draw(i, true);
        if (page) pages.push(page);
      }
    } finally {
      draw(current);
    }
    await exportChartPages(pages, "Studio-Comments.pptx");
  };
  function draw(i, forDeck = false) {
    tab = i;
    clearStudy();
    buttons.forEach((b, j) => b.setAttribute("aria-pressed", String(j === i)));
    $("studyParams").hidden = ![2, 4].includes(i);
    let series = [],
      title = labels[i],
      categories = axis,
      note = "",
      head,
      rows,
      summary = "",
      more = "",
      horizontal = false;
    const value = {
      type: "value",
      splitLine: { lineStyle: { color: "#eef0f8" } },
    };
    const line = (name, data) => ({
      name,
      type: "line",
      data,
      showSymbol: true,
      symbolSize: 8,
      lineStyle: { width: 3 },
      connectNulls: false,
    });
    if (i === 0) {
      head = ["编号", "评论", ...times];
      rows = r.tracks.map(([k, t, v]) => [k, t, ...v]);
      series = r.tracks.map(([k, t, v], index) =>
        line(
          (forDeck ? index + 1 + " · " + k.slice(-6) : k) +
            " · " +
            t.slice(0, 10),
          v,
        ),
      );
      Object.assign(value, {
        inverse: true,
        min: 1,
        minInterval: 1,
        axisLabel: { formatter: "#{value}" },
      });
      note =
        "首尾各取前 5 条可见高赞评论，并集去重。每轮对全部已知赞数做密集排名，缺失断线。横轴按采集顺序等距排列。";
    } else if (i === 1) {
      head = [
        "评论 ID",
        "正文",
        "起点赞数",
        "终点赞数",
        "增赞",
        "赞 / 小时",
        "升位",
      ];
      rows = r.rates;
      const top = rows.slice(0, 12).reverse();
      horizontal = true;
      categories = top.map((x) => x[0] + " · " + x[1].slice(0, 10));
      series = [
        {
          type: "bar",
          name: "净增赞 / 小时",
          barMaxWidth: 22,
          data: top.map((x) => ({
            value: x[5],
            itemStyle: {
              color: x[5] < 0 ? "#d46359" : "#6856d9",
              borderRadius: 4,
            },
          })),
        },
      ];
      note = `实际间隔 ${r.hours.toFixed(2)} 小时。按两端均有赞数的评论计算平均净增速，展示最高 12 条。负值可能来自取消点赞或计数修正。`;
    } else if (i === 3) {
      head = [
        "首次观察",
        "首见条数",
        "终点仍可见",
        "可见率 %",
        "终点已标",
        "终点净情感 %",
      ];
      rows = r.cohorts;
      categories = rows.map((x) => short(x[0]));
      series = [
        {
          name: "终点仍可见 %",
          type: "bar",
          barMaxWidth: 35,
          data: rows.map((x) => x[3]),
        },
      ];
      value.max = 100;
      note =
        "按本项目历史中第一次看到评论的时间分组，只列区间内首见的队列。终点是否仍可见受采样深度和排序影响，最近一组天然观察期较短。";
    } else {
      head = [
        "采集时点",
        "可见",
        "已标",
        "净情感 %",
        "排除数",
        "筛后已标",
        "筛后净情感 %",
        "高赞已标",
        "高赞净情感 %",
      ];
      rows = r.series;
      const col = (n) => rows.map((x) => x[n]);
      series = [line("全量净情感 %", col(3)), line("排除疑似营销后 %", col(6))];
      series[1].lineStyle.type = "dashed";
      Object.assign(value, { min: -100, max: 100 });
      if (i === 2) {
        series.push(line("高赞净情感 %", col(8)));
        note =
          "筛选条件为手动指定的评论 ID、导购用语、同轮至少 3 条规范化后相同且不少于 12 字的文案。仅作敏感性分析，保留原始数据。";
        more =
          "<h3>排除明细</h3>" +
          table(["采集时间", "ID", "原因", "片段"], r.flags);
      } else {
        const explain = (label, t) =>
          `<div><b>${label} · ${t.usable} 个有效时点</b><p>${t.split ? `候选分界 ${short(t.split[0])}，均值 ${t.split[1]}% → ${t.split[2]}%，解释样本波动 ${t.split[3]}%。` : "有效时点不足或序列无变化。"}<br>${t.fit ? `事件即时差 ${t.fit[0]} 个百分点，斜率 ${t.fit[1]} → ${t.fit[2]} 个百分点/天。` : r.event ? "事件两侧数据不足。" : "选择事件时间可估计前后趋势。"}</p></div>`;
        summary = explain("全量", r.raw) + explain("筛后", r.clean);
        const markers = [];
        if (r.raw.split)
          markers.push({
            xAxis: times.indexOf(r.raw.split[0]),
            name: "候选分界",
          });
        if (r.event && r.event >= d.a && r.event <= d.b)
          markers.push({
            xAxis: times.findIndex((t) => t >= r.event),
            name: "事件后首次观察",
            lineStyle: { color: "#dc6343" },
          });
        if (markers.length === 2 && markers[0].xAxis === markers[1].xAxis) {
          markers.pop();
          markers[0].name = "候选分界 / 事件后首次观察";
        }
        series[0].markLine = {
          symbol: "none",
          data: markers,
          label: { formatter: "{b}", position: "insideStartTop" },
        };
        note =
          "每次至少 5 条已标评论，两侧各至少 4 个有效时点。候选分界按两段均值拟合，事件回归按真实时间，折线按观察顺序等距。结果仅供排查，不证明因果或显著性。";
      }
    }
    $("studySummary").innerHTML = summary;
    $("studyNote").textContent = note;
    $("studyData").innerHTML = table(head, rows) + more;
    $("studyCSV").onclick = () => saveTable(title + ".csv", [head, ...rows]);
    const node = $("studyPlot");
    node.replaceChildren();
    node.setAttribute("aria-label", title);
    const empty =
      !rows.length ||
      (i === 4 &&
        !r.raw.split &&
        !r.raw.fit &&
        !r.clean.split &&
        !r.clean.fit) ||
      (i === 2 && rows.every((x) => !x[2]));
    $("studyPNG").disabled = empty;
    if (empty) {
      node.textContent = "当前区间缺少可比数据，请检查时点与点赞字段。";
      return;
    }
    const cat = {
      type: "category",
      data: categories,
      axisLabel: {
        width: horizontal ? 130 : 110,
        overflow: "truncate",
        color: "#545875",
      },
    };
    pulsePlot = echarts.init(
      node,
      null,
      forDeck ? { width: 1120, height: 448 } : {},
    );
    pulsePlot.setOption({
      animation: false,
      backgroundColor: "#fff",
      color: [
        "#624bd6",
        "#079785",
        "#e17a43",
        "#487cd4",
        "#b75080",
        "#ae8525",
        "#364965",
        "#59994b",
        "#9b6bcc",
        "#5cbace",
      ],
      title: {
        text: title + "   ·   " + short(d.a) + " — " + short(d.b),
        left: 8,
        top: 6,
        textStyle: { fontSize: 14, color: "#292449" },
      },
      legend: {
        type: forDeck ? "plain" : "scroll",
        top: 40,
        textStyle: { fontSize: 11 },
      },
      grid: {
        top: forDeck && i === 0 ? 116 : 86,
        left: 18,
        right: 32,
        bottom: 18,
        containLabel: true,
      },
      tooltip: { trigger: "axis", renderMode: "richText", confine: true },
      xAxis: horizontal ? value : cat,
      yAxis: horizontal ? cat : value,
      series,
    });
    if (forDeck) {
      const summaryText = $("studySummary").textContent;
      const caption =
        i === 4 && r.raw.fit
          ? "全量即时差 " +
            r.raw.fit[0] +
            " 个百分点" +
            (r.clean.fit ? "，筛后 " + r.clean.fit[0] + " 个百分点" : "") +
            "。按真实时间拟合，不能单独证明因果。"
          : note;
      const notes = [
        note,
        summaryText,
        "事件时间 " + (r.event || "未指定"),
        "手动排除 " + filters.omit,
        ...[head, ...rows].map((row) => row.map((v) => v ?? "—").join(" | ")),
      ].join("\n");
      return {
        title,
        chartName: title,
        table: { columns: head, rows },
        graphics: series.some((s) => s.markLine)
          ? pptGraphics.capture(pulsePlot)
          : undefined,
        native: delivery.nativeSpec({
          series,
          xAxis: horizontal ? value : cat,
          yAxis: horizontal ? cat : value,
        }),
        caption,
        source,
        notes,
        img: pulsePlot.getDataURL({ pixelRatio: 2 }),
      };
    }
    $("studyPNG").onclick = () => {
      const a = document.createElement("a");
      a.href = pulsePlot.getDataURL({ pixelRatio: 2 });
      a.download = title + ".png";
      a.click();
    };
  }
  draw(tab);
}

function setupGuide() {
  const box = $("guideBox");
  let timer,
    seq = 0,
    active = false;
  $("guideMode").onchange = () => {
    const post = $("guideMode").value === "post";
    $("guideSearch").hidden = post;
    $("guidePost").hidden = !post;
  };
  async function call(action = "status") {
    clearTimeout(timer);
    const n = ++seq;
    $("guideStart").disabled = true;
    try {
      const body = { action };
      if (action === "start") {
        Object.assign(body, {
          project: $("guideName").value,
          keyword: $("guideTerm").value,
          post: $("guideMode").value === "post" ? $("guideUrl").value : "",
          remember: $("guideKeep").checked,
          sites: [...box.querySelectorAll("#guideSearch input:checked")].map(
            (c) => c.value,
          ),
        });
        if ($("guideMode").value === "post" && !body.post.trim())
          throw Error("请粘贴完整作品链接。");
      }
      const d = await api("guided", body);
      if (n !== seq || !box.isConnected) return;
      $("guideStatus").textContent = d.message
        ? d.project + " · " + d.message
        : "";
      $("guideStatus").classList.toggle("issue", d.phase === "paused");
      $("guideForm").disabled = d.running;
      $("guideStart").hidden = d.running;
      $("guideStop").hidden = !d.running;
      $("guideNext").hidden = d.phase !== "waiting";
      $("guideLinks").replaceChildren();
      for (const row of d.results) {
        const b = document.createElement("button");
        b.textContent =
          row.site +
          (row.sample
            ? " · " +
              row.works +
              " 篇作品" +
              (row.empty ? " · " + row.empty + " 篇待补" : "")
            : " · " + row.comments + " 条新评论快照") +
          " ↗";
        b.onclick = async () => {
          closeModal();
          await load();
          if (row.sample) detail(row.sample);
          else {
            view(2);
            $("advanced").open = true;
            tool("thread", {
              project: d.project,
              post: row.post?.replace("/note/", "/video/"),
            });
            $("advanced").scrollIntoView();
          }
        };
        $("guideLinks").append(b);
      }
      if (d.running && $("modal").open) timer = setTimeout(() => call(), 950);
      if (!d.running && active) await load();
      active = d.running;
    } catch (e) {
      if (box.isConnected) $("guideStatus").textContent = e.message;
    } finally {
      if (n === seq && box.isConnected) $("guideStart").disabled = false;
    }
  }
  $("guideStart").onclick = () => call("start");
  $("guideStop").onclick = () => call("stop");
  $("guideNext").onclick = () => call("resume");
  call();
}
