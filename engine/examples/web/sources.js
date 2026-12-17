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
 <article class="directory"><div class="row"><h2>采集与入库</h2><div class="group"><select aria-label="筛选平台" id="sourceFilter"><option>全部平台</option><option>已有数据</option><option>尚无数据</option><option>时间缺失</option><option>扩展支持</option></select></div></div>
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
  const stats = (r) => [
    r.name,
    r.mode,
    r.posts,
    r.comments,
    r.missing,
    r.sid ? "#" + r.sid + " · " + r.updated.slice(0, 16) : "—",
  ];
  const visible = () =>
    rows.filter(
      (r) =>
        [true, !!r.sid, !r.sid, !!r.missing, r.mode !== "外部接入"][
          $("sourceFilter").selectedIndex
        ],
    );
  function paint() {
    const chosen = visible();
    $("channelRows").innerHTML = chosen.length
      ? `<div class="sourceScroll"><table><thead><tr>${headings.map((h) => "<th>" + h + "</th>").join("")}<th>操作</th></tr></thead><tbody>${chosen.map((r, i) => `<tr><td><span class="channelIcon tone${rows.indexOf(r) % 6}">${esc([...r.name][0])}</span><b title="${esc(r.aliases.join(" / "))}">${esc(r.name)}</b><small>${esc(r.group)}</small></td><td><span class="mode ${r.mode === "外部接入" ? "" : "native"}">${r.mode}</span></td><td>${n(r.posts)}</td><td>${n(r.comments)}</td><td class="${r.missing ? "warn" : ""}">${n(r.missing)}</td><td>${r.sid ? `<button class="link" onclick="detail(${r.sid})">#${r.sid} · ${r.updated.slice(0, 16)}</button>` : "暂无数据"}</td><td><button data-source="${i}">接入 →</button></td></tr>`).join("")}</tbody></table></div>`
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
 <p id="sourceNote"></p><div class="group">${single ? '<a href="/collector.zip">下载单页扩展 ↓</a>' : native ? '<button id="nativeCollect" class="dark">打开扩展采集入口</button>' : ""}<button id="sourceUpload">导入已有文件</button><a href="/lab#jobs">后台接入 ↗</a><button id="sourceTemplate">下载字段模板</button></div><h3>字段口径</h3><p>平台、原帖 ID 和正文或标题必填。评论沿用原帖 ID，填写评论 ID 和父评论 ID。建议补齐发布时间，区分关键词、账号和指定页面。模板中的示例编号与文字请替换。</p>`,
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
async function pulseOpen() {
  const prior = $("pulseProject").value,
    post = $("pulsePost").value;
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
            s === "小红书"
              ? "https://www.xiaohongshu.com/explore/" + k.slice(5)
              : "https://www.douyin.com/video/" + k.slice(5),
          ),
      );
    $("pulsePost").replaceChildren(...options);
    if (options.some((o) => o.value === post)) $("pulsePost").value = post;
    $("pulsePost").onchange();
  };
  $("pulsePost").onchange = () => {
    pulseSeq++;
    $("threadUrl").value = $("pulsePost").value;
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
      ...options,
    });
    if (seq !== pulseSeq) return;
    if (!d.history.length) {
      el.textContent = "本项目尚无这篇作品的可见快照。";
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
    const bars = d.history
      .slice(-24)
      .map(
        (r) =>
          `<div title="${esc(r[0])}"><span>${r[7] ?? "—"}</span><i style="height:${Math.abs(r[7] || 0) / 2}px;bottom:${r[7] < 0 ? 50 + r[7] / 2 : 50}%;background:${r[7] < 0 ? "#e47665" : "#218879"}"></i></div>`,
      )
      .join("");
    el.innerHTML =
      `<div class="quarterStrip"><div><small>采集时点</small><strong>${history.length} 次</strong></div><div><small>可见评论</small><strong>${first[1]} → ${last[1]}</strong></div><div><small>已标注</small><strong>${first[4]} → ${last[4]}</strong></div><div><small>净情感变化</small><strong>${diff}</strong></div></div>
 <div class="pulseBars" aria-label="可见样本净情感，最近最多 24 次">${bars}</div>
 <p>最近最多 24 次采集 · 按先后等距排列，绿色为正、珊瑚色为负。<br>共同可见且两次均标注的评论　<b>${summary(d.paired)}</b>　｜　点赞前五名次（含并列）　<b>${summary(d.leaders)}</b></p>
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
      '<div class="group"><label>起点<select id="pulseA"></select></label><label>终点<select id="pulseB"></select></label><button id="pulseRun">比较快照</button></div><p>按可见评论点赞数降序，同赞并列。可对终点逐条复核，结果仅用于此视图。标签 1 / 0 / −1 对应正、中、负。</p>' +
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
    $("pulseRun").onclick = () =>
      pulseShow({ a: $("pulseA").value, b: $("pulseB").value });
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
        pulseShow({ a: d.a, b: d.b, time: d.b, cid, label: s.value });
      tr[i].insertCell().append(s);
    });
  } catch (e) {
    el.textContent = e.message;
  }
}
