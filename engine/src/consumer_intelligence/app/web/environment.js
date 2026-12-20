const byId = (id) => document.getElementById(id);
const panel = byId("connections");
const status = byId("sxStatus");
const submit = byId("sxApply");
const results = byId("sxResults");
const controls = panel.querySelectorAll("button,input,select");
let hits = [];
async function request(body) {
  const res = body
    ? await fetch("/searxng", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
    : await fetch("/health");
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "工作台无法连接");
  return data;
}
function display(data) {
  byId("healthSummary").textContent = data.sqlite
    ? "本地数仓已就绪"
    : "本地数仓不可用";
  const cards = byId("pluginCards");
  cards.replaceChildren();
  for (const [key, name, yes, no] of [
    ["sqlite", "本地数仓", "可读取", "检查目录权限"],
    ["playwright", "登录采集", "组件已安装，仍需浏览器", "可选 · 工具 1"],
    ["umap", "UMAP 投影", "已安装", "可选 · 工具 2"],
    ["ahocorasick_rs", "文本初筛", "Rust 已安装", "使用 Python · 工具 3"],
    [
      "sentence_transformers",
      "句向量",
      "组件已安装，模型另备",
      "可选 · 工具 4",
    ],
    ["searxng", "SearXNG", "已配置，搜索时验证", "未配置 · 可选"],
  ]) {
    const card = document.createElement("div");
    const detail = document.createElement("small");
    card.textContent = name;
    detail.textContent = data[key] ? yes : no;
    card.append(detail);
    if (!data[key] && key !== "sqlite") {
      const how = document.createElement("button");
      how.textContent = key === "searxng" ? "去配置" : "如何启用";
      how.onclick = () => {
        if (key === "searxng") {
          byId("sxBase").focus();
          return;
        }
        const help = byId("pluginHelp");
        const [code, extra] = {
          playwright: [1, "browser"],
          umap: [2, "projection"],
          ahocorasick_rs: [3, "fast"],
          sentence_transformers: [4, "embedding"],
        }[key];
        help.textContent =
          name +
          " · Mac 源码版双击 Studio-Tools.command，输入 " +
          code +
          " 并重启。其他源码环境在 engine 虚拟环境运行 python -m pip install -e '.[" +
          extra +
          "]'。桌面打包版不能直接加载源码环境的插件。";
      };
      card.append(how);
    }
    cards.append(card);
  }
}
function reset() {
  hits = [];
  results.replaceChildren();
  submit.hidden = true;
}
function show(rows) {
  hits = rows;
  for (const [i, row] of rows.entries()) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = i;
    const link = document.createElement("a");
    link.href = row.url;
    link.textContent = "查看 ↗";
    link.target = "_blank";
    link.rel = "noreferrer";
    const name = document.createElement("span");
    name.textContent = row.source + " · " + row.headline;
    label.append(input, name, link);
    results.append(label);
    const idea = document.createElement("button");
    idea.textContent = "转研究卡片";
    idea.onclick = () =>
      perform(async () => {
        await api("signals", { action: "search", row });
        status.textContent = "已保存到首页研究雷达";
        if ($("radar").open) await (await import("/radar.js")).draw();
      });
    results.append(idea);
  }
  submit.hidden = !rows.length;
}
async function perform(fn) {
  controls.forEach((el) => (el.disabled = true));
  try {
    await fn();
  } catch (e) {
    status.textContent = e?.message || "连接失败，请检查工作台是否仍在运行";
  } finally {
    controls.forEach((el) => (el.disabled = false));
  }
}
byId("sxSave").onclick = () =>
  perform(async () => {
    reset();
    const base = byId("sxBase").value.trim();
    display(await request({ action: "save", base }));
    byId("sxBase").value = "";
    status.textContent = base
      ? "已保存到本机。搜索时才会把关键词发给该实例。"
      : "已关闭搜索连接。";
  });
byId("sxFind").onclick = () =>
  perform(async () => {
    reset();
    if (byId("sxBase").value.trim()) throw Error("请先保存实例地址");
    status.textContent = "正在查询实例…";
    const { results: rows, unavailable } = await request({
      action: "search",
      category: byId("sxCategory").value,
      query: byId("sxQuery").value,
    });
    show(rows);
    status.textContent =
      "已连接 · " +
      rows.length +
      " 条候选，尚未写入。" +
      (unavailable ? unavailable + " 个上游引擎未响应，覆盖可能不完整。" : "");
  });
byId("sxQuery").oninput = byId("sxCategory").onchange = () => {
  reset();
  status.textContent = "";
};
submit.onclick = () =>
  perform(async () => {
    const selected = [...results.querySelectorAll("input:checked")].map(
      (el) => hits[Number(el.value)],
    );
    const data = await request({
      action: "enqueue",
      project: byId("sxProject").value,
      results: selected,
    });
    reset();
    status.textContent =
      "详情任务 " +
      data.queued +
      " · 网页线索 " +
      data.leads +
      " · 跳过重复 " +
      data.skipped +
      "。" +
      (data.queued ? "请在后台采集确认 Crawler 已运行。" : "");
    if (data.leads) await load();
  });
request()
  .then(display)
  .catch(() => (byId("healthSummary").textContent = "连接失败，请重新启动"));
