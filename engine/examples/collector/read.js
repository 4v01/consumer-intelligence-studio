// Executed only on the active tab, after an explicit user gesture.
function readCards() {
  const host = location.hostname;
  const xhs = ["www.xiaohongshu.com", "xiaohongshu.com"].includes(host);
  if (!xhs && !["www.douyin.com", "douyin.com"].includes(host))
    return { error: "请先打开小红书或抖音作品搜索页。" };
  if (
    /验证码中间页|安全验证/.test(document.title) ||
    /请完成验证|登录后查看搜索结果|请进行安全验证/.test(document.body.innerText)
  )
    return { error: "页面要求验证，已停止。" };
  const platform = xhs ? "小红书" : "抖音";
  const captured_at = new Date().toISOString();
  const rows = new Map();
  const diag = {
    matched_links: 0,
    unique_ids: 0,
    empty_text: 0,
    missing_date: 0,
    truncated: false,
  };
  const seen = new Set();
  const pattern = xhs
    ? /^\/(?:explore|search_result|discovery\/item)\/([a-f0-9]{24})\/?$/
    : /^\/(?:video|note)\/(\d{15,22})\/?$/;
  for (const a of document.querySelectorAll("a[href]")) {
    if (a.hostname !== host || a.protocol !== "https:") continue;
    const match = a.pathname.match(pattern);
    if (!match) continue;
    const card =
      a.closest(
        xhs
          ? "section.note-item, .note-item, article"
          : 'li, [data-e2e="search-card-video"], [data-e2e="search-card-live"], article',
      ) || a;
    if (
      !card.getClientRects().length ||
      getComputedStyle(card).visibility !== "visible"
    )
      continue;
    diag.matched_links++;
    seen.add(match[1]);
    const text =
      card
        .querySelector(
          xhs
            ? ".title, .note-title, h2"
            : '[data-e2e="video-desc"], [data-e2e="search-card-desc"], h2, h3',
        )
        ?.innerText?.trim() || a.innerText.trim();
    if (!text || text.length > 3000) continue;
    const d = (
      card.querySelector('time,.date,[data-e2e="video-publish-time"]')
        ?.innerText || ""
    ).match(/(20\d\d)[年.\/-](\d{1,2})[月.\/-](\d{1,2})/);
    rows.set(match[1], {
      url: a.origin + a.pathname,
      content: text,
      pub_time: d
        ? [d[1], d[2].padStart(2, "0"), d[3].padStart(2, "0")].join("-")
        : "",
    });
    if (rows.size === 100) {
      diag.truncated = true;
      break;
    }
  }
  diag.unique_ids = seen.size;
  diag.empty_text = seen.size - rows.size;
  diag.missing_date = [...rows.values()].filter((r) => !r.pub_time).length;
  return {
    schema: "studio.capture.1",
    platform,
    captured_at,
    diag,
    rows: [...rows.values()],
  };
}
