// Only rendered public comments with a stable ID can enter the timeline.
function readThread() {
  const xhs = /^(www\.)?xiaohongshu\.com$/.test(location.hostname);
  const pattern = xhs
    ? /^\/(explore|search_result|discovery\/item|user\/profile\/[a-f0-9]{24})\/[a-f0-9]{24}\/?$/
    : /^\/(video|note)\/\d{15,22}\/?$/;
  if (
    !pattern.test(location.pathname) ||
    (!xhs && !/^(www\.)?douyin\.com$/.test(location.hostname))
  )
    return { error: "请打开单篇作品的独立详情页。" };
  if (
    /验证码中间页|安全验证/.test(document.title) ||
    /请完成验证|登录后查看|请进行安全验证/.test(document.body.innerText)
  )
    return { error: "请停止采集，页面要求登录或验证。" };
  const target = xhs
    ? ".comment-item, [data-comment-id]"
    : '[data-e2e="comment-item"], [data-comment-id]';
  const rows = new Map();
  let skipped = 0;
  const idOf = (el) =>
    el?.getAttribute("data-comment-id") ||
    el?.id?.match(/^comment[-_]([0-9a-zA-Z_-]+)$/)?.[1];
  for (const el of document.querySelectorAll(target)) {
    if (
      !el.getClientRects().length ||
      getComputedStyle(el).visibility !== "visible"
    )
      continue;
    const own = (sel) =>
      [...el.querySelectorAll(sel)].find(
        (n) => n.closest(target) === el && n.getClientRects().length,
      );
    const comment_id = idOf(el);
    const content = own(
      xhs
        ? ".content .note-text,.comment-content,.content"
        : '[data-e2e="comment-level-1"],[data-e2e="comment-level-2"],.comment-content',
    )?.innerText.trim();
    if (!comment_id || !content || content.length > 5000) {
      skipped++;
      continue;
    }
    const raw = own('time,.date,[data-e2e="comment-time"]')?.innerText || "";
    const time = raw.match(
      /(20\d\d)[年.\/-](\d{1,2})[月.\/-](\d{1,2})日?\s+(\d{1,2}):(\d{2})/,
    );
    const published = time
      ? time[1] +
        "-" +
        time[2].padStart(2, "0") +
        "-" +
        time[3].padStart(2, "0") +
        "T" +
        time[4].padStart(2, "0") +
        ":" +
        time[5] +
        ":00+08:00"
      : "";
    const likeText = own(
      xhs
        ? ".like-wrapper .count,.like .count,[data-like-count]"
        : '[data-e2e="comment-like-count"],[data-like-count]',
    )?.innerText.trim();
    const likes = /^(?:\d{1,12}|\d{1,3}(?:,\d{3}){1,3})$/.test(likeText)
      ? Number(likeText.replaceAll(",", ""))
      : null;
    rows.set(comment_id, {
      likes,
      comment_id,
      parent:
        (el.getAttribute("data-parent-id") === "0"
          ? null
          : el.getAttribute("data-parent-id")) ||
        idOf(el.parentElement.closest(target)) ||
        "",
      content,
      published,
      date_raw: raw.trim().slice(0, 90),
      sentiment: "",
    });
    if (rows.size >= 100) break;
  }
  if (!rows.size)
    return {
      error: "没有匹配到同时包含稳定编号和正文的可见评论。不会推测编号。",
    };
  return {
    schema: "studio.comments.1",
    url: xhs
      ? "https://www.xiaohongshu.com/explore/" +
        location.pathname.split("/").filter(Boolean).pop()
      : location.origin + location.pathname,
    captured_at: new Date().toISOString(),
    skipped,
    rows: [...rows.values()],
  };
}
