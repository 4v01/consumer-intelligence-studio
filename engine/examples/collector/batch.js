const $ = (id) => document.getElementById(id);
const source = Number(location.hash.slice(1));
const show = (s) => ($("status").textContent = s);
let job,
  paused = false,
  running = false;
const visits = new Map();
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
function check() {
  if (paused)
    throw Error("已暂停。保持本页打开可直接继续，重开后请从原搜索页继续。");
}
function draw() {
  const rows = job?.rows || [],
    threads = job?.threads || [];
  const done = rows.filter((r) => r.complete).length;
  $("bar").max = rows.length || 1;
  $("bar").value = done;
  $("counts").textContent =
    "处理 " +
    done +
    " / " +
    rows.length +
    "　正文 " +
    rows.filter((r) => r.body).length +
    "　评论 " +
    threads.reduce((n, t) => n + t.rows.length, 0) +
    "　缺文案 " +
    rows.filter((r) => !r.content).length +
    "　未匹配旧编号 " +
    (job?.unmatched.length || 0) +
    "　品牌或门店线索 " +
    (job?.diag.brand_or_store || 0) +
    "　未读到昵称 " +
    (job?.diag.account_unread || 0) +
    "　仅话题 " +
    (job?.diag.tags_only || 0);
  $("ocrMode").disabled = running;
  renderCovers(rows);
  $("log").replaceChildren(
    ...rows.map((r) => {
      const p = document.createElement("div");
      p.textContent = (r.state || "待处理") + "　" + (r.headline || r.id);
      if (r.account_signal) p.textContent += " · " + r.account_signal;
      return p;
    }),
  );
  for (const k of ["start", "clear", "old", "limit", "scrolls", "depth"])
    $(k).disabled = running;
  $("save").disabled = (!rows.length && !job?.unmatched.length) || running;
  $("resume").disabled =
    running || !job || (!job.discovering && done === rows.length);
  $("stop").disabled = !running;
}
async function checkpoint() {
  job.revision = (job.revision || 0) + 1;
  const d = job.diag;
  d.ocr_candidates = job.rows.filter((r) => r.ocr_state === "待确认").length;
  d.ocr_confirmed = job.rows.filter((r) => r.cover_text).length;
  d.ocr_unread = job.rows.filter((r) =>
    ["未识别", "识别失败"].includes(r.ocr_state),
  ).length;
  d.account_unread = job.rows.filter(
    (r) => r.account_signal === "未读到昵称",
  ).length;
  d.brand_or_store = job.rows.filter((r) =>
    ["品牌同名", "疑似门店销售"].includes(r.account_signal),
  ).length;
  d.tags_only = job.rows.filter(
    (r) => r.content && !r.content.replace(/#[^#\s]+/gu, "").trim(),
  ).length;
  d.unique_ids = job.rows.length;
  d.empty_text = job.rows.filter((r) => !r.content).length;
  d.missing_date = job.rows.filter((r) => !r.pub_time).length;
  d.empty_headlines = job.rows.filter((r) => !r.headline).length;
  draw();
  await chrome.storage.local.set({ researchJob: job });
}
async function inject(func, ...args) {
  check();
  const [out] = await chrome.scripting.executeScript({
    target: { tabId: source },
    func,
    args,
  });
  if (!out?.result) throw Error("无法读取原标签页，请从搜索页重开任务。");
  return out.result;
}
function inspect(move) {
  if (
    location.hostname !== "www.xiaohongshu.com" ||
    location.protocol !== "https:"
  )
    return { blocked: true };
  if (
    /安全验证|请完成验证|访问频繁|操作频繁|访问受限|账号异常|登录后查看|请先登录|验证码中间页|访问异常/.test(
      document.title + " " + document.body.innerText,
    ) ||
    document
      .querySelector(".login-container, .login-modal, iframe[src*='captcha']")
      ?.getClientRects().length
  )
    return { blocked: true };
  if (move === "search" && location.pathname === "/search_result")
    window.scrollBy(0, innerHeight * 0.9);
  if (move === "comments") {
    const pane = document.querySelector(
      ".note-scroller, .comments-container, .comment-list",
    );
    if (pane) pane.scrollBy(0, Math.max(400, pane.clientHeight * 0.9));
  }
  return {
    path: location.pathname,
    keyword: new URLSearchParams(location.search).get("keyword") || "",
  };
}
async function guard(move = "") {
  const state = await inject(inspect, move);
  if (state.blocked) throw Error("页面要求登录、验证或限制访问，任务已停止。");
  return state;
}
async function discover() {
  let stale = 0;
  for (let i = 0; i <= job.scrolls; i++) {
    const info = await guard();
    if (info.path !== "/search_result" || info.keyword !== job.keyword)
      throw Error("请回原关键词的搜索页继续。");
    show("正在整理搜索结果 · 第 " + (i + 1) + " 屏");
    const data = await inject(readCards, "discover");
    if (data.error) throw Error(data.error);
    const before = visits.size;
    for (const { visit, ...row } of data.rows) {
      const link = new URL(visit);
      if (
        link.origin !== "https://www.xiaohongshu.com" ||
        link.username ||
        link.password ||
        !link.pathname.endsWith("/" + row.id)
      )
        continue;
      visits.set(row.id, visit);
      if (
        !job.discovering ||
        job.rows.length >= job.limit ||
        job.rows.some((r) => r.id === row.id)
      )
        continue;
      if (
        job.exclude.includes(row.id) ||
        (job.targets.length && !job.targets.includes(row.id))
      )
        continue;
      job.rows.push(row);
    }
    job.unmatched = job.targets.filter(
      (id) => !job.rows.some((r) => r.id === id),
    );
    job.diag.matched_links = data.diag.matched_links;
    job.diag.truncated = data.diag.truncated || job.rows.length === job.limit;
    await checkpoint();
    const onPage = new Set(data.rows.map((r) => r.id));
    if (job.ocrMode && job.ocrMode !== "off") {
      for (const r of job.rows) {
        if (
          !onPage.has(r.id) ||
          r.ocr_state ||
          r.cover_text ||
          (job.ocrMode === "empty" && r.headline)
        )
          continue;
        show("本机识别封面 " + r.id);
        await scanCover(r);
        await checkpoint();
      }
    }
    stale = visits.size === before ? stale + 1 : 0;
    if (
      i === job.scrolls ||
      stale >= 3 ||
      (job.discovering
        ? job.rows.length === job.limit ||
          (job.targets.length && !job.unmatched.length)
        : job.rows.every((r) => r.complete || visits.has(r.id)))
    )
      break;
    await guard("search");
    await wait(2200);
  }
  if (!job.rows.length) throw Error("未找到可用作品，请调整搜索范围。");
  job.discovering = false;
  await checkpoint();
}
async function capture(row) {
  const here = await guard();
  if (
    !(here.path === "/search_result" && here.keyword === job.keyword) &&
    !job.rows.some((r) => here.path.endsWith("/" + r.id))
  )
    throw Error("原标签页已切换，请回原搜索结果页继续。");
  check();
  await chrome.tabs.update(source, { url: visits.get(row.id) });
  let detail;
  for (let i = 0; i < 6; i++) {
    await wait(i === 0 ? 3500 : 1500);
    const info = await guard();
    if (!info.path.endsWith("/" + row.id)) continue;
    const data = await inject(readCards, "detail");
    if (data.rows?.[0]?.id === row.id) {
      detail = data;
      break;
    }
  }
  if (!detail) throw Error("未能核实详情页编号或内容，已暂停，请检查原页面。");
  mergeNote(job, detail);
  const comments = new Map();
  let latest;
  for (let i = 0; i <= job.depth; i++) {
    const info = await guard(i ? "comments" : "");
    if (!info.path.endsWith("/" + row.id))
      throw Error("原页面已改变，已停止。");
    if (i) await wait(1600);
    const t = await inject(readThread);
    if (t.error && t.error.includes("停止")) throw Error(t.error);
    if (!t.rows) continue;
    if (!new URL(t.url).pathname.endsWith("/" + row.id))
      throw Error("评论与作品不匹配。");
    latest = t;
    for (const c of t.rows)
      if (comments.size < 100) comments.set(c.comment_id, c);
    if (comments.size >= 100) break;
  }
  if (latest) job.threads.push({ ...latest, rows: [...comments.values()] });
  row.complete = true;
  row.state = comments.size ? comments.size + " 条评论" : "未读到评论";
  await checkpoint();
}
async function start(fresh) {
  if (fresh) {
    const opts = {};
    for (const k of ["limit", "scrolls", "depth"]) {
      if (!$(k).checkValidity() || !$(k).value) throw Error("请检查任务范围");
      opts[k] = Number($(k).value);
    }
    const info = await guard();
    if (info.path !== "/search_result" || !info.keyword)
      throw Error("请从小红书关键词搜索结果页打开批量任务。");
    const ids = new Set();
    for (const f of $("old").files) {
      const d = JSON.parse(await f.text());
      if (
        d.platform !== "小红书" ||
        !["studio.capture.1", "studio.capture.2"].includes(d.schema)
      )
        throw Error("请选择小红书作品 JSON");
      for (const r of d.rows) {
        const id = new URL(r.url).pathname.split("/").pop();
        if (!/^[a-f0-9]{24}$/.test(id)) throw Error("旧文件编号无效");
        ids.add(id);
      }
    }
    if (job && !confirm("将覆盖上次任务，请确认已导出。")) return;
    visits.clear();
    previews.clear();
    job = {
      ocrMode: $("ocrMode").value,
      ...opts,
      keyword: info.keyword,
      exclude: $("skipOld").checked ? [...ids] : [],
      targets: $("skipOld").checked ? [] : [...ids],
      unmatched: [...ids],
      discovering: true,
      schema: "studio.capture.2",
      platform: "小红书",
      captured_at: new Date().toISOString(),
      diag: {},
      rows: [],
      threads: [],
    };
  }
  if (!fresh && (await guard()).path === "/search_result") visits.clear();
  if (job.discovering || !visits.size) await discover();
  for (const row of job.rows) {
    if (row.complete || !visits.has(row.id)) continue;
    show("正在补采 " + row.id);
    await capture(row);
  }
  show(
    job.rows.every((r) => r.complete)
      ? "本轮结束。请导出并在工作台批量入库。"
      : "部分作品未重新匹配，请从原搜索结果页重新打开并继续。",
  );
}
function run(fresh) {
  return navigator.locks.request(
    "studio-collector",
    { ifAvailable: true },
    async (lock) => {
      if (!lock) return show("另一个批量任务正在进行。");
      running = true;
      paused = false;
      draw();
      try {
        const saved = (await chrome.storage.local.get("researchJob"))
          .researchJob;
        if (saved?.captured_at !== job?.captured_at) visits.clear();
        job = saved;
        if (!fresh && !job) return show("请先开始任务");
        await start(fresh);
      } catch (e) {
        show(
          /https?:|chrome:|permission|Cannot access/i.test(e.message)
            ? "页面不可访问，请回到搜索结果页，重新打开扩展并继续。"
            : e.message,
        );
      } finally {
        running = false;
        draw();
      }
    },
  );
}
$("start").onclick = () => run(true);
$("resume").onclick = () => run(false);
$("stop").onclick = () => {
  paused = true;
  show("正在暂停…");
};
$("clear").onclick = () =>
  navigator.locks.request(
    "studio-collector",
    { ifAvailable: true },
    async (lock) => {
      if (lock && confirm("清空本机批量任务？")) {
        await chrome.storage.local.remove("researchJob");
        job = null;
        previews.clear();
        visits.clear();
        draw();
        show("已清空");
      }
    },
  );
$("save").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(job)], { type: "application/json" }),
  );
  a.download = "studio-batch-" + Date.now() + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
};
chrome.storage.local.get("researchJob").then((data) => {
  job = data.researchJob;
  if (job?.ocrMode) $("ocrMode").value = job.ocrMode;
  draw();
});
