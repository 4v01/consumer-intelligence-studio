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
  const signals = [entry.account_signal, note.account_signal];
  const account_signal = [
    "品牌同名",
    "疑似门店销售",
    "未见账号线索",
    "未读到昵称",
  ].find((s) => signals.includes(s));
  Object.assign(entry, note, {
    account_signal,
    headline,
    pub_time: date,
    date_raw: dateRaw,
    date_kind: date ? "day" : note.date_raw ? note.date_kind : entry.date_kind,
  });
  refresh(entry);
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
  if (
    move === "search" &&
    (location.pathname === "/search_result" ||
      location.pathname.startsWith("/user/profile/"))
  )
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

function revealReplies() {
  const labels = document.querySelectorAll(
    ".comments-container .show-more, .comment-item .show-more, .comments-container .more-replies, .comments-container .expand-reply",
  );
  for (const el of labels) {
    if (
      el.closest("a,form") ||
      getComputedStyle(el).visibility !== "visible" ||
      !el.getClientRects().length ||
      !/^展开(?:更多|剩余)?\d*条?回复$/.test(el.innerText.replace(/\s/g, ""))
    )
      continue;
    el.click();
    return { clicked: true };
  }
  return { clicked: false };
}
async function collectDetail(job, row, { inject, guard, wait }) {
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
  let latest,
    expanded = 0;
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
    if (job.expand && expanded < 3 && (await inject(revealReplies)).clicked) {
      expanded++;
      await wait(1500);
      const state = await guard();
      if (!state.path.endsWith("/" + row.id)) throw Error("作品已改变");
      const replies = await inject(readThread);
      if (replies.error?.includes("停止")) throw Error(replies.error);
      if (
        replies.rows &&
        new URL(replies.url).pathname.endsWith("/" + row.id)
      ) {
        latest = replies;
        for (const c of replies.rows)
          if (comments.size < 100) comments.set(c.comment_id, c);
      }
    }
  }
  if (latest) job.threads.push({ ...latest, rows: [...comments.values()] });
  row.replies_opened = expanded;
  row.complete = true;
  row.state = comments.size ? comments.size + " 条评论" : "未读到评论";
}
// Raw profile and resource IDs are transient. Only a keyed digest enters the archive.
async function protectKeys(row) {
  const { transientAuthor, transientAsset } = row;
  delete row.transientAuthor;
  delete row.transientAsset;
  if (!transientAuthor && !transientAsset) return;
  let { linkSalt } = await chrome.storage.local.get("linkSalt");
  if (!linkSalt) {
    linkSalt = Array.from(crypto.getRandomValues(new Uint8Array(32)));
    await chrome.storage.local.set({ linkSalt });
  }
  const key = await crypto.subtle.importKey(
    "raw",
    new Uint8Array(linkSalt),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  for (const [field, value] of [
    ["author_key", transientAuthor],
    ["asset_key", transientAsset],
  ]) {
    if (!value) continue;
    const bytes = await crypto.subtle.sign(
      "HMAC",
      key,
      new TextEncoder().encode(field + "|" + value),
    );
    row[field] = Array.from(new Uint8Array(bytes).slice(0, 16), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }
}
