shell(false);
const $ = (id) => document.getElementById(id),
  esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
let items = [],
  page = 0,
  upload;
function message(s) {
  if ($("modal").open) {
    $("error").textContent = s;
    return;
  }
  notifyStudio(s);
}
window.addEventListener("unhandledrejection", (e) =>
  message(studioError(e.reason)),
);
async function api(url, body) {
  const r = await fetch(
    "/" + url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!r.ok) throw Error((await r.json()).error || "请求失败");
  return url === "backup" ? r.blob() : r.json();
}
function view(n) {
  page = n;
  $("connections").hidden = ![0, 3].includes(n);
  document.body.dataset.view = n;
  $("sources").hidden = n !== 3;
  $("listTitle").hidden = $("list").hidden = n === 3;
  if (n === 3 && loadedOnce) loadCoverage();
  history.replaceState(
    null,
    "",
    ["/", "/#projects", "/#warehouse", "/#sources"][n],
  );
  if (n === 2) inventory();
  $("search").value = "";
  $("radar").hidden = n !== 0;
  $("market").hidden = n !== 0;
  $("launch").hidden = n !== 0;
  $("storage").hidden = n !== 2;
  document
    .querySelectorAll("nav button")
    .forEach((b, i) => b.classList.toggle("active", n === i));
  $("title").textContent = ["研究工作台", "研究项目", "数据仓库", "来源中心"][
    n
  ];
  $("heading").textContent = ["最近研究", "项目与批次", "样本清单", ""][n];
  render();
}
function render() {
  const latest = items[0];
  const pulse = $("pulse");
  pulse.hidden = page !== 0 || !latest;
  pulse.replaceChildren();
  if (!pulse.hidden) {
    const labeled = latest.eligible ?? latest.count - latest.missing;
    const desc = latest.manual
      ? "人工复核 #" + latest.manual + " · 待复核 " + latest.pending + " 条"
      : latest.run
        ? "分析版本 · 负面 " +
          latest.consumer_negative +
          " 条，待复核 " +
          latest.pending +
          " 条"
        : labeled
          ? "原始标签 · 负面 " +
            latest.consumer_negative +
            " / " +
            labeled +
            " 条已标注"
          : "尚未标注，可导出 GPT 分析包";
    pulse.innerHTML =
      '<article class="row"><div><div class="tag">最新批次 · ' +
      latest.channels +
      " 个平台</div><b>" +
      esc(latest.name) +
      "</b></div><div>" +
      desc +
      '</div><button onclick="detail(' +
      latest.id +
      ')">查看批次</button></article>';
  }
  $("summary").textContent =
    `${new Set(items.map((i) => i.name)).size} 个项目　 /　 ${items.length} 个批次　 /　 ${items.reduce((s, i) => s + (i.pending ?? i.missing), 0)} 条待标注或复核（按批次）`;
  let shown = items.filter((i) =>
    i.name.toLowerCase().includes($("search").value.trim().toLowerCase()),
  );
  $("list").innerHTML = items.length
    ? ((page ? shown : shown.slice(0, 4))
        .map(
          (
            i,
          ) => `<article class="row"><div><div class="tag">BATCH ${i.id}　·　${i.created.slice(0, 10)}</div><h2>${esc(i.name)}</h2><small>${i.count} 条记录　·　${i.manual ? "人工复核 #" + i.manual : i.run ? "回传 #" + i.run : "原始样本"}</small></div>
<div class="group"><span class="pill">${i.pending != null ? i.pending + " 条待复核" : i.missing + " 条待标注"}</span>${i.large ? "大表汇总" : `<button onclick="openReview(${i.id},${i.run || 0})">人工复核</button>`}<button onclick="start(${i.id})">追加批次</button><button class="dark" onclick="detail(${i.id})">打开 →</button></div></article>`,
        )
        .join("") || "<p>未找到匹配项目</p>") +
      (!page && shown.length > 4
        ? '<button onclick="view(1)">查看全部项目</button>'
        : "")
    : `<article class="empty"><div class="tag">FIRST STUDY</div><h2>从一份评论表开始</h2><p>导入 CSV 或 Excel，或用 8 条模拟珠宝评论体验分析流程。</p><div class="group"><button onclick="start()">导入文件</button><button class="dark" onclick="demo()">试用 SOINLOVE 样本 →</button></div></article>`;
}
async function load() {
  items = await api("samples");
  loadedOnce = true;
  render();
  if (page === 3) loadCoverage();
}
let leaveModal;
function allowModalExit() {
  if (leaveModal && !leaveModal()) return false;
  leaveModal = null;
  return true;
}
$("modal").addEventListener("cancel", (event) => {
  if (!allowModalExit()) event.preventDefault();
});
function closeModal() {
  if (!allowModalExit()) return;
  $("modal").close();
}
function modal(title, body) {
  if (!allowModalExit()) return false;
  $("caption").textContent = title;
  $("form").innerHTML = body;
  $("error").textContent = "";
  $("modal").showModal();
  return true;
}
async function demo() {
  const id = await api("upload", { demo: true });
  await load();
  detail(id);
}
function start(id) {
  upload = null;
  modal(
    "新建研究批次",
    `<p>同名项目保留历史批次。工作表和大表按变化行增量入库。</p><label>研究项目<input id="name" placeholder="例如 SOINLOVE · 设计偏好" value="${esc(items.find((i) => i.id === id)?.name)}"></label>
<label class="drop" id="drop">拖入或选择 CSV / XLSX / XLS / JSONL · 2 GiB 内，JSON / SQLite · 17 MB 内<input type="file" accept=".csv,.xls,.xlsx,.json,.jsonl,.ndjson,.sqlite,.sqlite3,.db" onchange="preview(this.files[0])"></label><label><input type="checkbox" id="bigFile"> CSV / JSONL 也用大表模式（超过 10 万行请先勾选）</label><div id="preview"></div>`,
  );
  $("drop").ondragover = (e) => e.preventDefault();
  $("drop").ondrop = (e) => {
    e.preventDefault();
    preview(e.dataTransfer.files[0]);
  };
}
const aliases = {
  source: "平台|来源",
  external_id: "原帖ID|帖子ID|笔记ID|id",
  pub_time: "发布时间|日期",
  headline: "标题",
  content: "正文|评论内容|内容",
  url: "链接",
  sentiment_c: "情感值|情感",
  author_id: "作者编号|作者ID|博主ID|user_id",
  campaign: "活动|活动名|campaign_name",
  engagement: "互动量|总互动|interactions",
  comment_id: "评论ID|评论编号",
  parent_id: "父评论ID|回复对象ID",
  captured_at: "采集时间|抓取时间",
  collection_method: "采集方式|采集方法",
  account_type: "账号类型|账号类别",
  ocr_type: "识别来源|识别类型",
};
async function encode(f) {
  if (!f || f.size > 17000000) throw Error("请选择 17 MB 内的文件");
  return new Promise((resolve, reject) => {
    let reader = new FileReader();
    reader.onload = () =>
      resolve({
        file: reader.result.split(",")[1],
        xlsx: f.name.toLowerCase().endsWith(".xlsx"),
      });
    reader.onerror = reject;
    reader.readAsDataURL(f);
  });
}
async function preview(f) {
  $("preview").textContent = "正在读取…";
  $("error").textContent = "";
  const ticket = (upload = {});
  if (
    /\.xlsx?$/i.test(f.name) ||
    (($("bigFile").checked || f.size > 16000000) &&
      /\.(csv|ndjson|jsonl)$/i.test(f.name))
  )
    return (await import("/volume.js")).previewFile(
      f,
      aliases,
      () => ticket === upload,
    );
  const input = {
    ...(await encode(f)),
    format: f.name.split(".").pop().toLowerCase(),
  };
  if (ticket !== upload || !$("preview")) return;
  return showMapping(input);
}
async function showMapping(input) {
  upload = input;
  const d = await api("upload", input);
  if (input !== upload || !$("preview")) return;
  if (d.tables) {
    $("preview").innerHTML =
      '<label>只读快照中的数据表<select id="dbtable"></select></label><button id="showTable">读取字段</button>';
    $("dbtable").replaceChildren(
      ...d.tables.map((name) => new Option(name, name)),
    );
    $("showTable").onclick = () =>
      showMapping({ ...input, table: $("dbtable").value });
    return;
  }
  $("preview").innerHTML =
    `<b>共 ${d.count} 条 · 前三行预览</b><div class="scroll"><table>${[d.columns, ...d.rows].map((row) => "<tr>" + row.map((c) => "<td>" + esc(c) + "</td>").join("") + "</tr>").join("")}</table></div><p>平台、原帖 ID、标题或正文必填。评论行用原帖 ID 关联，评论 ID 留空表示主帖。情感可空或填 -1 / 0 / 1。全部原始字段保存在本机，可下载 JSON；未映射字段不会自动进入 GPT 包。</p><div class="grid">${Object.entries(
      aliases,
    )
      .map(
        ([k, v]) =>
          `<label>${v.split("|")[0]}<select id="${k}"><option value="">仅本地保留</option>${d.columns.map((c) => `<option ${[k, ...v.split("|")].includes(c) ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>`,
      )
      .join("")}</div><button class="dark" onclick="save()">确认入库</button>`;
}
async function save() {
  const mapping = Object.fromEntries(
    Object.keys(aliases).map((k) => [k, $(k).value]),
  );
  const id = await api("upload", {
    ...upload,
    mapping,
    name: $("name").value,
  });
  await load();
  detail(id);
}
async function detail(id, version) {
  if (!allowModalExit()) return;
  if (items.find((i) => i.id === id)?.large)
    return (await import("/volume.js")).summary(id);
  const i = items.find((i) => i.id === id),
    run = version ?? i.run ?? 0;
  modal(
    i.name,
    `<p>批次 #${id} · ${i.count} 条 · 此批次的原始记录始终保留 ${i.archive ? '<a href="/original?id=' + id + '">原字段与映射 JSON ↓</a> <button onclick="openPivot(' + id + ')">自定义字段统计</button>' : ""}</p>
<article><b>情感分析</b><p>只处理未决和有风险的记录，保留最新版本的人工判断。</p><button id="routeSentiment" class="dark">选择分析方式</button></article>
<article><b>01　导出 GPT 分析包</b><p>解压后核对 01 数据，去除敏感内容。仅将允许上传的数据、02 提示词和 03 模板交给 GPT。分析其他品牌时请先替换 SOINLOVE。</p><a href="/package?id=${id}">下载 ZIP ↓</a></article>
<article><b>02　回传与校验</b><p>选择按模板生成的 CSV。保留行号，review 填 0 或 1。系统核对证据和标签，成功后创建新版本。</p><input aria-label="回传 CSV" type="file" accept=".csv" onchange="review(${id},this)"></article>
<article><b>03　复核与交付</b><p><select aria-label="结果版本" onchange="detail(${id},+this.value)"><option value="0">原始标签</option>${(
      i.versions || ""
    )
      .split(",")
      .filter(Boolean)
      .map(
        (v) =>
          `<option value="${v}" ${+v === run ? "selected" : ""}>${esc(i.providers?.[v] || "GPT 回传")} #${v}</option>`,
      )
      .join(
        "",
      )}</select></p><div class="group"><button onclick="openReview(${id},${run})">人工复核</button><span id="report" class="group"></span></div><p id="notice" role="status">正在核对版本…</p></article>`,
  );
  $("routeSentiment").onclick = async () =>
    (await import("/sentiment.js")).startReview(i);
  const notice = $("notice");
  try {
    const status = await api("review-status", { sid: id, run });
    if (!notice.isConnected) return;
    const v = status.manual || 0;
    const q = `?id=${id}&run=${run}&v=${v}`;
    const ready = !status.pending && status.eligible > 0;
    $("report").innerHTML =
      `<a href="/csv${q}">${v ? "复核明细 CSV" : "下载明细 CSV"}</a>` +
      (v ? `<a href="/audit${q}">审计记录</a>` : "") +
      (ready
        ? `<a target="_blank" rel="noopener" href="/dashboard${q}">看板 ↗</a> <a href="/deck${q}">PPTX ↓</a>`
        : "");
    notice.textContent =
      (v ? `人工复核 #${v} · ` : "") +
      `纳入 ${status.eligible} 条 · 排除 ${status.excluded} 条 · ` +
      (status.pending
        ? `还有 ${status.pending} 条待复核，完成后可出报告。`
        : ready
          ? "看板和 PPT 使用此版本。"
          : "全部已排除，请核对复核记录。");
  } catch (error) {
    if (notice.isConnected) notice.textContent = error.message;
  }
}
async function openPivot(id) {
  const { fields } = await api("pivot", { sid: id });
  modal(
    "自定义字段统计 · 批次 #" + id,
    `<p>按原始输入行计算，包含评论和重复记录。未映射字段也可使用。指标忽略空值和非数字。</p>
      <div class="group"><label>分组列<select id="dimension"></select></label><label>数值列<select id="metric"><option value="">仅计数</option></select></label>
      <button class="dark" id="pivotGo">统计</button><button onclick="detail(${id})">返回批次</button></div>
      <div id="pivotOutput"></div>`,
  );
  for (const key of fields) {
    $("dimension").add(new Option(key, key));
    $("metric").add(new Option(key, key));
  }
  $("pivotGo").onclick = async () => {
    const metric = $("metric").value;
    const result = await api("pivot", {
      sid: id,
      dimension: $("dimension").value,
      metric,
    });
    const cols = ["分组", "输入行数", "有效数值", "合计", "均值"];
    const n = metric ? 5 : 2;
    $("pivotOutput").innerHTML =
      `<p>${result.count} 行 / ${result.groups} 组 · 展示前 200 组</p>` +
      table(
        cols.slice(0, n),
        result.data.map((r) => r.slice(0, n)),
      );
  };
}
async function review(id, input) {
  input.disabled = true;
  try {
    await api("upload", { ...(await encode(input.files[0])), sid: id });
    await load();
    detail(id);
    $("error").textContent = "校验通过，已保存新版本。";
  } finally {
    input.disabled = false;
    input.value = "";
  }
}
async function check() {
  await api("check", {});
  message("数据库完整性检查通过");
}
async function backup() {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(await api("backup", {}));
  a.download = "research-" + Date.now() + ".db";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
function prices(force = false) {
  const requests = [];
  for (const [key, name, code, source, unit] of [
    ["au", "国内黄金 · 收盘", "Au99.99", "上海黄金交易所", "元 / 克"],
    ["xau", "国际黄金", "XAU/USD", "Gold API", "美元 / 盎司"],
    ["fx", "美元兑人民币", "USD/CNY", "Frankfurter", "人民币"],
  ]) {
    let card = $(key);
    card.innerHTML = `<div class="row">${name}<b>${code}</b></div><div></div>`;
    let output = card.lastChild;
    if (!force) {
      output.textContent = "未联网 · 点击刷新获取报价";
      continue;
    }
    output.textContent = "更新中…";
    requests.push(
      api("quote?key=" + key + (force ? "&refresh=1" : ""))
        .catch(() => ({}))
        .then(
          (v) =>
            (output.innerHTML = v.price
              ? `<strong>${v.price.toFixed(key === "fx" ? 4 : 2)} <em>${unit}</em></strong><small><a target="_blank" rel="noreferrer" href="${esc(v.url)}">${source} ↗</a> · ${v.stamp.replace("T", " ").replace("+00:00", " UTC")}${v.offline ? " · 离线缓存" : ""}</small>`
              : `<strong>—</strong><small>${source} · 暂无行情</small>`),
        ),
    );
  }
  return Promise.all(requests);
}
$("date").textContent = new Date().toLocaleDateString("zh-CN", {
  year: "numeric",
  month: "long",
  day: "numeric",
  weekday: "long",
});
let loadedOnce = false;
const landing = location.hash;
view({ "#sources": 3, "#warehouse": 2, "#projects": 1 }[landing] ?? 0);
load().then(() => resumeTool(false));
prices();
$("refreshPrices").onclick = async () => {
  await prices(true);
  if ($("radar").open) await (await import("/radar.js")).draw();
};
$("startStudy").onclick = () => start();
$("startCollect").onclick = collectPanel;
$("practice").onclick = async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  try {
    const sample = await api("upload", { demo: "tracker" });
    localStorage.lastProject = sample.name;
    sessionStorage.practiceSid = sample.sid;
    location.assign("/lab#charts");
  } finally {
    button.disabled = false;
  }
};
function collectPanel() {
  modal(
    "采集 · 小红书与抖音",
    `
<article id="guideBox">
<div class="tag">官网登录 · 自动归档</div>
<h2>登录后，交给 Studio</h2>
<p>按顺序打开专用窗口。请在官网扫码或登录，完成后窗口自动关闭。无需复制 Cookie 或安装扩展。</p>
<fieldset id="guideForm">
<label>研究项目<input id="guideName" value="SOINLOVE" maxlength="120"></label>
<label>采集内容<select id="guideMode"><option value="search">关键词搜索 · 当前加载的作品</option><option value="post">单篇复采 · 可见评论</option></select></label>
<div id="guideSearch"><label>搜索词<input id="guideTerm" value="SOINLOVE" maxlength="80"></label>
<div class="group"><label><input type="checkbox" checked value="小红书"> 小红书</label><label><input type="checkbox" checked value="抖音"> 抖音</label></div></div>
<label id="guidePost" hidden>小红书或抖音作品完整链接<input id="guideUrl" placeholder="https://www.xiaohongshu.com/explore/…"></label>
<label><input type="checkbox" id="guideKeep"> 在这台私人电脑上记住登录状态</label>
</fieldset>
<small>默认关闭窗口即结束会话。勾选后由专用浏览器在本机保留登录状态，过期时需重新登录。遇安全验证会停止。</small>
<div class="group"><button id="guideStart" class="dark">打开官网并采集</button><button id="guideNext" hidden>我已登录，继续</button><button id="guideStop" hidden>停止任务</button></div>
<div id="guideStatus" role="status"></div><div id="guideLinks" class="group"></div>
</article>
<details id="manualCapture"><summary>更多方式 · 扩展、批量任务与历史文件</summary>
<article><div class="tag">01　选择来源</div><div class="group"><input id="keyword" value="SOINLOVE" aria-label="关键词"><button onclick="searchSite(0)">小红书 ↗</button><button onclick="searchSite(1)">抖音 ↗</button></div>
<p>解压后在 Chrome 扩展管理页面用「加载已解压的扩展程序」安装。小红书搜索结果页可启动「批量采集与历史回补」。单篇也可手动读取和识别封面。出现登录或验证要求时请停止。</p><a href="/collector.zip">下载采集扩展 ↓</a> <a href="/trial" target="_blank" rel="noopener">离线核对表 ↗</a></article>
<article><div class="tag">02　核对作品</div><input style="width:100%" id="projectName" aria-label="项目名称" placeholder="研究项目名称">
<label class="drop">选择作品、批量任务和评论 JSON，可跨批次多选<input id="historyFiles" type="file" multiple accept=".json" onchange="cards(this.files)"></label>
<p>历史归档会处理所选文件中的所有记录，忽略下方手动勾选。无文案的编号单独留存。缺发布时间的评论不参与时间窗口统计。</p>
<button onclick="archiveFiles(this)">批量归档全部文件</button><p id="historyResult"></p>
<div id="cards"></div></article>
<div class="row"><small>没有可用搜索结果？使用 双平台合成样本测试。</small><button onclick="capture('archive',this)">回放 421 条模拟记录</button></div></details>`,
  );
  setupGuide();
}
function searchSite(i) {
  const term = encodeURIComponent($("keyword").value.trim());
  if (term)
    window.open(
      (i
        ? "https://www.douyin.com/search/"
        : "https://www.xiaohongshu.com/search_result?keyword=") + term,
      "_blank",
      "noopener,noreferrer",
    );
}
let incoming = [];
async function archiveFiles(button) {
  const files = Array.from($("historyFiles").files);
  const name = $("projectName").value.trim(),
    keyword = $("keyword").value.trim();
  const status = $("historyResult");
  if (!files.length || !name) {
    status.textContent = "请填写项目名称并选择文件";
    return;
  }
  button.disabled = true;
  const counts = { works: 0, empty: 0, comments: 0, duplicates: 0, undated: 0 },
    failures = [];
  try {
    for (const [i, f] of files.entries()) {
      status.textContent = "正在归档 " + (i + 1) + " / " + files.length;
      try {
        if (f.size > 20000000) throw Error("单文件超过 20 MB");
        const payload = JSON.parse(await f.text());
        const jobs =
          payload.schema === "studio.runs.1" ? payload.runs : [payload];
        if (!Array.isArray(jobs) || !jobs.length)
          throw Error("未找到可归档任务");
        for (const [index, file] of jobs.entries()) {
          status.textContent =
            f.name + " · 归档第 " + (index + 1) + " / " + jobs.length + " 轮";
          const result = await api("history", { name, keyword, file });
          for (const k in counts) counts[k] += result[k];
        }
      } catch (e) {
        failures.push(f.name + " · " + e.message);
      }
    }
    status.textContent = `已归档 ${files.length - failures.length}/${files.length} 份 · 有文案 ${counts.works} 行 · 待补文案 ${counts.empty} 行 · 新增评论快照 ${counts.comments} · 重复 ${counts.duplicates} · 输入缺时间 ${counts.undated}。 ${failures.join(" / ")}`;
    await load();
  } finally {
    button.disabled = false;
  }
}
async function cards(files) {
  incoming = [];
  $("historyResult").textContent = "";
  $("cards").replaceChildren();
  $("error").textContent = "";
  const all = [];
  if (files.length > 10) {
    $("cards").textContent = "多文件请用批量归档";
    return;
  }
  for (const f of files) {
    if (f.size > 5000000) {
      $("cards").textContent = "大文件请用批量归档";
      return;
    }
    const data = JSON.parse(await f.text());
    if (
      data.schema === "studio.runs.1" ||
      data.schema === "studio.comments.1" ||
      data.threads
    ) {
      $("cards").textContent = "已选择含评论的文件，请用批量归档";
      return;
    }
    if (
      !["studio.capture.1", "studio.capture.2"].includes(data.schema) ||
      !Array.isArray(data.rows)
    )
      throw Error("请选择 Studio 采集文件");
    all.push(...data.rows);
  }
  if (!all.length || all.length > 500) {
    $("cards").textContent = "请用批量归档";
    return;
  }
  incoming = all;
  $("cards").innerHTML =
    `<p>共 ${all.length} 条。未核实日期可留空，标为未知。无文案的作品请在扩展里补录后再导入。</p><div class="scroll">${all.map((r, i) => `<div class="cardrow"><input type="checkbox" id="pick${i}" aria-label="选择第 ${i + 1} 条" ${r.content ? "checked" : "disabled"}><span><small>${esc(r.url)}</small><br>${esc(r.content || "空标题 · 需先补录文字")}<small>${esc([r.date_raw, r.cover_text ? "含封面文字" : "", r.tags?.join(" ")].filter(Boolean).join(" · "))}</small></span><input id="when${i}" type="date" aria-label="发布日期" value="${esc(r.pub_time)}"></div>`).join("")}</div><button class="dark" onclick="capture('browser',this)">将所选作品入库</button>`;
}
async function capture(mode, btn) {
  btn.disabled = true;
  try {
    const rows =
      mode === "archive"
        ? []
        : incoming.flatMap((r, i) =>
            $("pick" + i).checked
              ? [
                  {
                    ...r,
                    pub_time: $("when" + i).value,
                    date_corrected:
                      r.date_corrected || r.pub_time !== $("when" + i).value,
                  },
                ]
              : [],
          );
    const res = await api("collect", {
      mode,
      name: $("projectName").value,
      allow_undated: true,
      keyword: $("keyword").value,
      rows,
    });
    await load();
    closeModal();
    view(2);
    message(
      "批次 #" +
        res.id +
        " · " +
        res.count +
        " 条有效作品，批内去重 " +
        res.duplicates +
        " 条",
    );
  } finally {
    btn.disabled = false;
  }
}
async function inventory() {
  const s = await api("stats");
  $("assets").innerHTML =
    `<div class="grid">${s.platforms.map((p) => `<div class="card"><div class="row">${esc(p.name)}<b>平台资产</b></div><strong>${p.items} <em>件作品</em></strong><small>${p.revisions} 个文本版本 · ${p.batches} 个批次</small></div>`).join("")}<div class="card"><b>人工复核</b><strong>${s.reviews} <em>次判断</em></strong><small>保留每次修改与理由</small></div></div>
 <article><h2>采集记录</h2><div class="scroll"><table><tr><th>来源</th><th>批次 / 项目</th><th>检索词</th><th>收到 → 批内唯一</th><th>入库时间 UTC</th></tr>
 ${s.log.map((t) => `<tr><td>${t.mode === "archive" ? "历史回放" : "浏览器文件"}</td><td>#${t.sample_id} · ${esc(t.name)}</td><td>${esc(t.keyword)}</td><td>${t.received} → ${t.accepted}</td><td>${t.created}</td></tr>`).join("")}</table></div><small>最近 20 次。相同项目重复导入同一份数据会复用批次。</small></article>`;
}
let desk,
  operator = "";
const words = {
  "-1": "负面",
  0: "中性",
  1: "正面",
  exclude: "排除",
  pending: "待复核",
  "": "无标签",
};
async function openReview(sid, run, prior) {
  const q = await api("queue", { sid, run });
  if (!allowModalExit()) return;
  desk = { ...q, sid, run };
  const pending = q.rows.findIndex((r) => r.verdict === "pending");
  modal(
    "人工复核 · 批次 #" + sid,
    `<div class="row"><small>${run ? "分析 #" + run : "原始标签"}　/　共 ${q.rows.length} 条　/　待复核 ${q.rows.filter((r) => r.verdict === "pending").length} 条　/　排除 ${q.rows.filter((r) => r.verdict === "exclude").length} 条</small><label>复核人<input id="who" value="${esc(operator)}" placeholder="请署名" oninput="operator=this.value"></label></div>
 <article><b>消费者口径</b>　已纳入 ${q.rows.filter((r) => !["pending", "exclude"].includes(r.verdict)).length} 条　·　来源待核 ${q.rows.filter((r) => r.source_hold && r.verdict === "pending").length} 条　·　账号隔离 ${q.rows.filter((r) => r.auto_isolate && r.verdict === "exclude").length} 条
 <p>品牌同名和疑似门店账号默认隔离，可在下方改判。活动话题、推广措辞只提示复核。未见线索不代表已核实消费者身份。</p>
 <div class="group">${q.rows
   .map((r, i) =>
     r.source_hold
       ? `<button onclick="focusRow(${i})">#${i + 1} ${esc(r.source_signal)} · ${words[r.verdict]}</button>`
       : "",
   )
   .filter(Boolean)
   .slice(0, 30)
   .join("")}</div></article>
 <div id="case"></div><div id="outputs" class="group"></div>`,
  );
  const next =
    prior === undefined
      ? pending < 0
        ? 0
        : pending
      : q.rows.findIndex((r, i) => i > prior && r.verdict === "pending");
  focusRow(next < 0 ? (pending < 0 ? prior : pending) : next);
  if (q.version) {
    const url = `?id=${sid}&run=${run}&v=${q.version}`;
    const ready = pending < 0 && q.rows.some((r) => r.verdict !== "exclude");
    $("outputs").innerHTML =
      `<small>复核 #${q.version}</small><a href="/csv${url}">复核明细</a><a href="/audit${url}">审计记录</a>${ready ? `<a target="_blank" rel="noopener" href="/dashboard${url}">复核看板 ↗</a><a href="/deck${url}">复核 PPTX ↓</a>` : "<small>完成待复核记录后可出报告</small>"}`;
  }
}
function focusRow(index) {
  const r = desk.rows[index];
  desk.index = index;
  $("error").textContent = "";
  const log = desk.history.filter((v) => v.row_id === r.row_id);
  $("case").innerHTML =
    `<article><div class="row"><span class="tag">${esc(r.source)}　·　${esc(r.pub_time.slice(0, 10) || r.date_raw || "日期未知")}</span><span class="pill">${words[r.verdict]}</span></div>
 <p>${esc(r.record_kind || "主帖")}　<b>${esc(r.source_signal)}</b>　${esc(r.source_evidence || "")}　${r.auto_isolate ? "" : esc(r.account_signal || "无账号信息")}</p>
 ${r.signal_note ? `<p><b>语义与经营线索</b>　${esc(r.signal_note)}<br>命中　${esc(r.signal_evidence)}</p>` : ""}
 <div class="quote" id="quote">${esc([r.headline, r.content].filter(Boolean).join("\n"))}</div>
 <small>原始 · ${words[r.original]}　${r.label ? "分析 · " + esc(r.label) + "　" + esc(r.reason) : ""}</small>
 ${r.label ? `<p>模型证据　${esc([r.positive_quote, r.negative_quote].filter(Boolean).join(" / ") || "无")}</p>` : ""}
 <div class="group"><button onclick="focusRow(${index - 1})" ${index === 0 ? "disabled" : ""}>上一条</button><small>${index + 1} / ${desk.rows.length}</small><button onclick="focusRow(${index + 1})" ${index === desk.rows.length - 1 ? "disabled" : ""}>下一条</button><button onclick="jump()">下一条待复核</button></div></article>
 <div class="group" style="margin-bottom:12px">${["1", "0", "-1", "exclude", "pending"].map((v) => `<label class="vote"><input type="radio" name="vote" value="${v}" ${v === r.verdict ? "checked" : ""}>${words[v]}</label>`).join("")}</div>
 <label>原文证据 · 在上文划选即可带入<input id="span" value="${esc(r.evidence)}" placeholder="正负判断需连续原文"></label>
 <label>判断理由<input id="why" placeholder="记录依据，方便回看"></label>
 <div class="row" style="margin:14px 0"><details><summary>本条历史 · ${log.length}</summary>${log.map((v) => `<p>#${v.id}　${esc(v.reviewer)} · ${words[v.verdict]} · ${esc(v.reason)} · ${esc(v.evidence)}</p>`).join("")}</details><button class="dark" onclick="decide(this)">保存判断并继续</button></div>`;
  $("quote").onmouseup = () => {
    const text = window.getSelection().toString().trim();
    if (text) $("span").value = text;
  };
}
function jump() {
  for (let n = 1; n <= desk.rows.length; n++) {
    const i = (desk.index + n) % desk.rows.length;
    if (desk.rows[i].verdict === "pending") return focusRow(i);
  }
  message("没有剩余待复核记录");
}
async function decide(btn) {
  const { sid, run, version, rows, index } = desk;
  btn.disabled = true;
  try {
    await api("decision", {
      sid,
      run,
      version,
      row_id: rows[index].row_id,
      reviewer: $("who").value,
      evidence: $("span").value,
      reason: $("why").value,
      verdict: document.querySelector("input[name=vote]:checked").value,
    });
    await load();
    if (page === 2) await inventory();
    await openReview(sid, run, index);
  } catch (e) {
    message(e.message);
  } finally {
    btn.disabled = false;
  }
}
function tool(t, target) {
  for (const name of ["sql", "audit", "thread", "insight", "network"])
    $(name).hidden = t !== name;
  if (t === "thread") pulseOpen(target);
  if (t === "network") {
    $("graphProject").replaceChildren(
      ...[
        ...new Map(items.filter((i) => !i.large).map((i) => [i.name, i.id])),
      ].map(([name, id]) => new Option(name, id)),
    );
    $("graphProject").onchange = () => {
      $("graphKind").value = "auto";
      $("graphSeed").value = "";
      exploreGraph();
    };
    exploreGraph();
  }
  if (t === "insight") {
    $("projectPick").replaceChildren(
      ...[
        ...new Map(items.filter((i) => !i.large).map((i) => [i.name, i.id])),
      ].map(([name, id]) => new Option(name, id)),
    );
    $("insights").textContent = items.length ? "" : "请先归档作品";
  }
  if (t === "sql" && !$("sqlText").value) preset(0);
  if (t === "audit") auditHistory();
}
function table(columns, rows) {
  return (
    '<div class="scroll"><table><thead><tr>' +
    columns.map((c) => "<th>" + esc(c) + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" +
          row.map((v) => "<td>" + esc(v ?? "—") + "</td>").join("") +
          "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
const sqlPresets = [
  "SELECT p.name AS 平台, count(i.id) AS 独立作品 FROM platform p JOIN item i ON p.id=i.platform_id GROUP BY p.id",
  `WITH latest AS (
 SELECT comment_id, max(captured) AS captured FROM comment_snapshot GROUP BY comment_id
)
SELECT p.name, i.external_id, substr(c.published,1,10) AS day, count(*) AS total,
 count(s.sentiment) AS scored, sum(s.sentiment=1) AS positive, sum(s.sentiment=-1) AS negative
FROM comment c JOIN item i ON i.id=c.item_id JOIN platform p ON p.id=i.platform_id
JOIN comment_snapshot s ON s.comment_id=c.id JOIN latest USING(comment_id,captured)
WHERE c.published<>'' GROUP BY c.item_id, day ORDER BY day DESC`,
  "SELECT platform,keyword,captured_at,exported,counts FROM field_test ORDER BY checked_at DESC",
  `SELECT o.sample_id, p.name, i.external_id, o.original, o.url, r.headline
FROM observation o JOIN revision r ON o.revision_id=r.id JOIN item i ON i.id=r.item_id
JOIN platform p ON i.platform_id=p.id ORDER BY o.sample_id DESC`,
];
function stressTest() {
  const fields = ["goldDelta", "saleDelta", "exposed", "grams"].map($);
  if (fields.some((e) => e.value === "" || !e.checkValidity())) {
    $("riskResult").textContent =
      "请完整填写数值，未对冲比例应在 0 至 100 之间";
    return;
  }
  const [cost, price, share, weight] = fields.map((e) => Number(e.value));
  const delta = (cost * share) / 100 - price;
  $("riskResult").textContent =
    "每克补货压力 " +
    delta.toFixed(2) +
    " 元 · 同量合计 " +
    (delta * weight).toFixed(2) +
    " 元";
}
async function exploreGraph() {
  const result = $("graphOutput"),
    sid = $("graphProject").value;
  if (!sid) {
    result.textContent = "请先导入数据";
    return;
  }
  const kind = $("graphKind").value,
    seed = $("graphSeed").value;
  result.textContent = "检查关联记录…";
  $("signalOutput").textContent = "";
  try {
    const d = await api("discover", {
      sid,
      kind,
      seed,
      depth: $("graphDepth").value,
    });
    if (sid !== $("graphProject").value) return;
    result.innerHTML = `<p>已访问 ${d.links.length} / ${d.total} 个节点 · ${d.capped ? "本次达到 250 个节点上限" : "按最短路径去重"}</p>
        <div class="group" id="seedChoices"></div>
        <p><small>推荐分按关联内容逐条累加，每条取 1 加互动量与已采评论数的较大值。编号只在本项目内可比。活动名可复制到扩展继续检索。</small></p>
        ${
          d.links.length
            ? table(
                ["层", "类型", "节点", "内容摘录", "关系", "来自"],
                d.links.map((l) => l.slice(0, 6)),
              )
            : "<p>没有可用起点，请选择「检索」并输入内容关键词。</p>"
        }`;
    for (const [type, id, label, n, weight] of d.leaders) {
      const b = document.createElement("button");
      b.textContent =
        type + " · " + label + "　" + n + " 条 / " + weight + " 分";
      b.onclick = () => {
        $("graphKind").value = type;
        $("graphSeed").value = id;
        exploreGraph();
      };
      $("seedChoices").append(b);
    }
    $("signalOutput").innerHTML =
      `<p>检查 ${d.inspected} 条，提示 ${d.flagged} 条，最多展示 200 条。此处筛查整个项目，不受上方遍历层数限制。</p>` +
      table(
        ["记录与原文", "措辞和语气", "态度与需求", "风险与确定性", "规则证据"],
        d.signals.map((r) => [
          r.group + " · " + r.key + "　" + r.text,
          r.surface + " · " + r.tone,
          r.stance + " · " + r.demand,
          r.risk + " · " + r.status,
          r.evidence.join(" / "),
        ]),
      );
  } catch (e) {
    result.textContent = e.message;
  }
}
async function exploreProject() {
  const target = $("insights");
  target.textContent = "正在按作品和评论编号去重…";
  const terms = $("terms")
    .value.split(/[,，、\n]/)
    .map((x) => x.trim())
    .filter(Boolean);
  try {
    const d = await api("research", {
      sid: $("projectPick").value,
      group_limit: +$("groupLimit").value,
      pair_limit: +$("pairLimit").value,
      terms,
    });
    const pct = (k, n) => (n ? ((100 * k) / n).toFixed(1) + "%" : "—");
    const labels = [
      "全部命中主帖",
      "排除品牌和门店账号",
      "再排除疑似推广",
      "按复核决定纳入",
    ];
    const matrix = d.scenarios.map(([n, p, z, m], i) => {
      const k = p + z + m;
      return [
        labels[i],
        n,
        k,
        p + " · " + pct(p, k),
        z + " · " + pct(z, k),
        m + " · " + pct(m, k),
      ];
    });
    target.innerHTML = `<div class="grid">${[
      ["已归档作品", d.works],
      ["主帖命中", d.direct],
      ["评论命中", d.hits + " / " + d.comments],
      ["仅评论命中的作品", d.extra],
    ]
      .map(
        ([k, n]) => `<div class="card"><b>${k}</b><strong>${n}</strong></div>`,
      )
      .join("")}</div>
        <article><h2>营销影响敏感性</h2>
        <p>仅统计主帖文字中命中品牌词的作品。仅在评论出现的线索另行核对。前三行用同一批原始或分析标签比较筛选影响，最后一行按当前复核状态计算。百分比分母为有三分类标签的作品数。</p>
        ${table(["范围", "作品", "已标注", "正面", "中性", "负面"], matrix)}
        <small>第三行同时剔除活动话题等弱线索，可能误伤普通消费者。仅用于观察统计对筛选口径的敏感程度。</small></article>
        <article><h2>评论里的新增线索</h2><p>共 ${d.unknown} 篇缺少可对照的主帖文字。使用项目内作品对应的全库最新评论快照（${d.indexed ? "本地全文索引" : "逐条匹配"}），每条评论仅计一次。评论提及不代表主帖作者评价了品牌。</p>
        ${table(["命中位置", "场景", "作品", "评论编号", "评论摘录"], d.examples)}</article>
        <article><h2>账号历史 · ${d.account_count} 个账号</h2>
        <p>${d.linked} 篇可关联账号，${d.dated} 篇有完整日期。只反映本项目样本。周均仅使用有日期的作品，按首尾日期之间的天数折算。</p>
        ${table(
          [
            "本机编号",
            "作品",
            "品牌提及",
            "有日期",
            "周均",
            "重复素材作品",
            "推广线索",
          ],
          d.accounts.map(([id, n, h, t, w, r, s]) => [
            id,
            n,
            h + " · " + pct(h, n),
            t,
            w ?? "—",
            r,
            s,
          ]),
        )}</article>
        <article><h2>同日集中发布</h2><p>按主帖显示的完整日期汇总，至少两个不同账号提到品牌才列出。日期缺少年份或仅有编辑时间时不计入。</p>
        ${table(["发布日期", "不同账号", "品牌作品", "有来源线索"], d.bursts)}</article>
        <article><h2>跨账号相似作品 · ${d.pair_count} 对</h2>
        <p>${d.assets} 篇有封面资源编号。去掉话题，按四字片段比较，重合度至少 72% 或同封面资源入选，优先显示相隔两天内的作品。相似不证明协同投放。</p>
        ${table(
          ["作品 A", "作品 B", "文案相似", "相同封面资源", "发布间隔"],
          d.pairs.map(([a, b, v, img, days]) => [
            a,
            b,
            v === null ? "—" : v + "%",
            img ? "是" : "—",
            days === null ? "未知" : days + " 天",
          ]),
        )}
        <small>明细各展示前 200 条。${d.capped ? "相似度候选达到处理上限，可能漏配。" : ""}</small></article>`;
  } catch (e) {
    target.textContent = e.message;
  }
}
function preset(i) {
  $("sqlText").value = sqlPresets[i];
  $("result").replaceChildren();
}
async function query() {
  $("result").textContent = "查询中…";
  try {
    const d = await api("query", { sql: $("sqlText").value });
    $("result").innerHTML =
      "<p>" +
      d.rows.length +
      " 行" +
      (d.truncated ? " · 仅展示前 200 行" : "") +
      "</p>" +
      table(d.columns, d.rows);
  } catch (e) {
    $("result").textContent = e.message;
  }
}
async function readJson(file) {
  if (!file || file.size > 5000000) throw Error("请选择 5 MB 以内的 JSON");
  return JSON.parse(await file.text());
}
async function auditFile(f) {
  await api("quality", await readJson(f));
  message("核对记录已保存");
  await auditHistory();
}
async function auditHistory() {
  const data = await api("query", { sql: sqlPresets[2] });
  const rate = ([n, d]) =>
    d ? ((100 * n) / d).toFixed(1) + "% (" + n + "/" + d + ")" : "—";
  $("auditLog").innerHTML = table(
    [
      "平台",
      "检索词",
      "采集时间",
      "样本",
      "相关命中",
      "编号正确",
      "文案正确",
      "日期正确",
      "缺日期",
      "缺文案",
      "参照找回",
    ],
    data.rows.map(([p, k, t, n, v]) => {
      const s = JSON.parse(v);
      return [
        p,
        k,
        t.slice(0, 16),
        n,
        ...[
          "relevance",
          "id",
          "content",
          "pub_time",
          "date_missing",
          "text_missing",
          "recall",
        ].map((f) => rate(s[f])),
      ];
    }),
  );
}
let threadData;
async function threadFile(f) {
  $("threadPreview").replaceChildren();
  $("trend").replaceChildren();
  const d = await readJson(f);
  if (
    d.schema !== "studio.comments.1" ||
    !Array.isArray(d.rows) ||
    !d.rows.length ||
    d.rows.length > 500
  )
    throw Error("请使用详情页评论快照");
  threadData = d;
  $("threadUrl").value = d.url;
  $("threadPreview").innerHTML =
    `<small>采集于 ${esc(d.captured_at)} · ${d.rows.length} 条 · 跳过 ${esc(d.skipped ?? 0)} 个节点</small><div class="scroll">${d.rows.map((r, i) => `<div class="cardrow"><input type="checkbox" aria-label="选择评论 ${i + 1}" id="c${i}" ${r.published ? "checked" : ""}><span><small>${esc(r.comment_id)} ${r.parent ? "↪ " + esc(r.parent) : ""}</small><br>${esc(r.content)}</span><input id="t${i}" aria-label="时间 ${i + 1}" value="${esc(r.published)}" placeholder="YYYY-MM-DD HH:mm"><select id="s${i}" aria-label="情感 ${i + 1}">${["", "1", "0", "-1"].map((v) => '<option value="' + v + '" ' + (String(r.sentiment ?? "") === v ? "selected" : "") + ">" + words[v] + "</option>").join("")}</select></div>`).join("")}</div><button onclick="saveThread()">保存所选评论</button>`;
}
async function saveThread() {
  const d = threadData;
  if (d.url !== $("threadUrl").value) throw Error("链接已变，请重新载入快照");
  const rows = d.rows.flatMap((r, i) =>
    $("c" + i).checked
      ? [{ ...r, published: $("t" + i).value, sentiment: $("s" + i).value }]
      : [],
  );
  const count = await api("comments", {
    project: $("pulseProject").value,
    url: d.url,
    captured_at: d.captured_at,
    rows,
  });
  message(
    "新增快照 " + count.inserted + " 条 · 跳过重复 " + count.duplicates + " 条",
  );
  pulseShow();
}
async function compare() {
  $("trend").replaceChildren();
  const [before, after] = await api("timeline", {
    url: $("threadUrl").value,
    event: $("eventTime").value,
    asof: $("asof").value,
    days: $("days").value,
  });
  let delta =
    before.positive_rate === null || after.positive_rate === null
      ? "缺少可比标签"
      : ((after.positive_rate - before.positive_rate) * 100).toFixed(1) +
        " 个百分点";
  $("trend").innerHTML =
    "<h2>正面占比变化　" +
    delta +
    "</h2>" +
    table(
      [
        "时段",
        "起始（含）",
        "截至（不含）",
        "评论",
        "已知回复",
        "正面",
        "中性",
        "负面",
        "未标",
        "正面占比",
      ],
      [before, after].map((w, i) => [
        (i ? "活动后" : "活动前") + (w.partial ? " · 窗口未满" : ""),
        w.start.slice(0, 16),
        w.end.slice(0, 16),
        w.total,
        w.replies,
        w.positive,
        w.neutral,
        w.negative,
        w.unlabeled,
        w.positive_rate === null
          ? "—"
          : (100 * w.positive_rate).toFixed(1) + "%",
      ]),
    ) +
    "<p>按发布时间分组，每条评论使用截至回看时间可见的最近快照，未标不进分母。公开可见样本的变化不能证明促销或公关导致，也不能证明跟风。</p>";
}
$("indexSync").onclick = async () =>
  message(
    (await api("research-index", {}))
      ? "全文索引已更新"
      : "当前 SQLite 使用扫描检索",
  );
$("radar").ontoggle = async () => {
  if ($("radar").open) await (await import("/radar.js")).draw();
};
