const el = (id) => document.getElementById(id);
let batch, thread, tab;
const show = (msg) => (el("status").textContent = msg);
function bind(node, fn) {
  node.onclick = async () => {
    node.disabled = true;
    try {
      await fn();
    } catch (e) {
      show(e.message);
    } finally {
      node.disabled = false;
    }
  };
}
async function read(fn, args = []) {
  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: fn,
    args,
  });
  if (!result || result.error) throw Error(result?.error || "未读取到内容");
  return result;
}
function refresh(row) {
  row.content = [
    ...new Set([row.headline, row.body, row.cover_text].filter(Boolean)),
  ].join("\n");
}
function mergeNote(data, detail) {
  if (data.platform !== detail.platform)
    throw Error("平台不匹配，请下载当前批次后清空暂存。");
  const note = detail.rows[0];
  const entry = data.rows.find((r) => r.id === note.id);
  if (!entry)
    throw Error("当前笔记不在本批次。请先保存并清空旧批次，再单独读取。");
  const headline = note.headline || entry.headline;
  const date = note.pub_time || entry.pub_time;
  const dateRaw = note.date_raw || entry.date_raw;
  Object.assign(entry, note, {
    headline,
    pub_time: date,
    date_raw: dateRaw,
    date_kind: date ? "day" : note.date_raw ? note.date_kind : entry.date_kind,
  });
  refresh(entry);
}
async function persist() {
  if (batch) {
    batch.diag.empty_text = batch.rows.filter((r) => !r.content).length;
    batch.diag.missing_date = batch.rows.filter((r) => !r.pub_time).length;
    batch.diag.empty_headlines = batch.rows.filter((r) => !r.headline).length;
  }
  await chrome.storage.session.set({
    batch: batch || null,
    thread: thread || null,
  });
  render();
}
function download(data, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data)], { type: "application/json" }),
  );
  a.download = "studio-" + name + "-" + Date.now() + ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
function editCover(li, row, ocr) {
  li.querySelector("section")?.remove();
  const box = document.createElement("section");
  const input = document.createElement("textarea");
  input.placeholder = "校正识别结果，或直接输入封面原文";
  input.value = row.cover_text || "";
  const accept = document.createElement("button");
  accept.textContent = "确认封面文字";
  let source = "manual";
  bind(accept, async () => {
    row.cover_text = input.value.trim();
    row.cover_method = row.cover_text ? source : "";
    refresh(row);
    await persist();
    show("已保存，标题与封面文字分别保留。");
  });
  box.append(input, accept);
  li.append(box);
  if (!ocr) return;
  return (async () => {
    accept.disabled = true;
    try {
      show("正在本机识别，请保持弹窗开启…");
      const canvas = await cropCover(tab, row.id);
      box.prepend(canvas);
      const text = await recognizeCover(canvas);
      if (text) {
        input.value = text;
        source = "ocr_confirmed";
      }
      show(
        text
          ? "请对照图片校正，点击确认后采用。"
          : "没有识别到文字，请手动录入。",
      );
    } finally {
      accept.disabled = false;
    }
  })();
}
function render(focus) {
  el("items").replaceChildren();
  el("save").hidden = !batch;
  el("exportComments").hidden = !thread?.rows?.length;
  el("stats").textContent = batch
    ? batch.platform +
      " · " +
      batch.rows.length +
      " 条 · 空标题 " +
      batch.diag.empty_headlines +
      " · 待补文字 " +
      batch.diag.empty_text +
      " · 缺完整日期 " +
      batch.diag.missing_date
    : "";
  if (thread)
    el("stats").textContent += " · 最近一篇评论 " + thread.rows.length + " 条";
  for (const row of batch?.rows || []) {
    const li = document.createElement("li");
    const title = document.createElement("b");
    title.textContent = row.headline || "空标题 · " + row.id.slice(-8);
    li.append(title);
    for (const value of [
      row.body,
      row.cover_text && "封面：" + row.cover_text,
      row.tags?.join(" "),
      row.pub_time || row.date_raw || "未显示日期",
    ]) {
      if (value) {
        const s = document.createElement("small");
        s.textContent = value.slice(0, 180);
        li.append(s);
      }
    }
    if (!row.pub_time || row.date_corrected) {
      const input = document.createElement("input");
      input.type = "date";
      input.value = row.pub_time;
      input.title = "仅在核对发布日期后填写，不要使用编辑日期";
      input.onchange = async () => {
        row.pub_time = input.value;
        row.date_corrected = Boolean(input.value);
        await persist();
      };
      li.append(input);
    }
    if (batch.platform === "小红书") {
      for (const [label, ocr] of [
        ["识别可见封面", true],
        ["手填封面", false],
      ]) {
        const btn = document.createElement("button");
        btn.textContent = label;
        bind(btn, () => editCover(li, row, ocr));
        li.append(btn);
      }
    }
    el("items").append(li);
    if (focus === row.id) li.scrollIntoView();
  }
}
async function init() {
  ({ batch, thread } = await chrome.storage.session.get(["batch", "thread"]));
  [tab] = await chrome.tabs.query({ currentWindow: true, active: true });
  render();
  bind(el("save"), () => download(batch, batch.platform));
  bind(el("exportComments"), () => download(thread, "comments"));
  bind(el("reset"), async () => {
    batch = null;
    thread = null;
    await persist();
    show("已清空");
  });
  for (const mode of ["collect", "detail", "thread"]) {
    bind(el(mode), async () => {
      if (!/^https:\/\/(www\.)?(douyin|xiaohongshu)\.com\//.test(tab.url))
        throw Error("请在平台页面读取");
      if (mode === "collect") {
        const result = await read(readCards);
        if (!result.rows.length && batch?.rows.length)
          throw Error("未匹配到作品，已保留旧批次。");
        if (
          batch?.rows.length &&
          !confirm("新搜索会替换暂存的作品与评论。确认已下载上一批？")
        )
          return;
        batch = result;
        thread = null;
        await persist();
        show("已保留空标题作品。请在对应作品可见时识别封面。");
      } else if (mode === "detail") {
        const detail = await read(readCards, ["detail"]);
        if (!batch?.rows.length) batch = detail;
        else mergeNote(batch, detail);
        await persist();
        render(detail.rows[0].id);
        show("已补入详情。评论请点「读取详情页评论」并单独下载。");
      } else {
        const result = await read(readThread);
        if (thread && !confirm("将替换上一份评论快照，确认已下载？")) return;
        thread = result;
        await persist();
        show(
          "已读取 " +
            thread.rows.length +
            " 条评论，跳过 " +
            thread.skipped +
            " 项。请单独下载，留在本机。",
        );
      }
    });
  }
}
init().catch((e) => show(e.message));
