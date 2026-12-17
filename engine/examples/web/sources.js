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
