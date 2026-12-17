// Self-contained because Chrome injects this function into the active tab.
function readCards(mode = "search", selectedId = "", linkAuthors = false) {
  const xhs = ["www.xiaohongshu.com", "xiaohongshu.com"].includes(
    location.hostname,
  );
  if (!xhs && !["www.douyin.com", "douyin.com"].includes(location.hostname))
    return { error: "请打开小红书或抖音。" };
  if (
    /验证码中间页|安全验证/.test(document.title) ||
    /请完成验证|登录后查看搜索结果|请进行安全验证/.test(document.body.innerText)
  )
    return { error: "页面要求验证，已停止。" };
  const pattern = xhs
    ? /^\/(?:explore|search_result|discovery\/item|user\/profile\/[a-f0-9]{24})\/([a-f0-9]{24})\/?$/
    : /^\/(?:video|note)\/(\d{15,22})\/?$/;
  const captured_at = new Date().toISOString();
  const platform = xhs ? "小红书" : "抖音";
  function visible(el) {
    return (
      el &&
      el.getClientRects().length &&
      getComputedStyle(el).visibility === "visible"
    );
  }
  function find(root, selector) {
    return [...root.querySelectorAll(selector)].find(visible);
  }
  function text(root, selector) {
    return find(root, selector)?.innerText?.trim() || "";
  }
  // Only the signal leaves the page. A nickname is not verified identity.
  function account(root, detail = false) {
    const selector = detail
      ? ".author-container .username, .author-wrapper .username, .author .name"
      : ".author-wrapper .name, .author .name, .author-wrapper .username, .author-name, a[href*='/user/profile/'] .name";
    const name = text(root, selector)
      .normalize("NFKC")
      .replace(/[\s·_\-]/g, "")
      .toLowerCase();
    if (!name) return "未读到昵称";
    if (
      /^(周大福)?(soinlove|周大福|chowtaifook)(官方账号|官方旗舰店|官方|珠宝|品牌官方账号)?$/.test(
        name,
      )
    )
      return "品牌同名";
    if (
      /周大福|soinlove|chowtaifook/.test(name) &&
      /柜姐|柜哥|导购|店长|专柜|门店|旗舰店|直营店|分店|顾问|销售|商场|广场|中心店|路(?!人|过)|街|大道|商厦|百货|珠宝店|店$/.test(
        name,
      )
    )
      return "疑似门店销售";
    return "未见账号线索";
  }
  function dateFields(root, selector) {
    const node = find(root, selector);
    const raw = (node?.innerText?.trim() || "").slice(0, 90);
    const edited = /编辑|修改/.test(raw);
    const full = (node?.getAttribute("datetime") || raw).match(
      /(20\d\d)[年.\/-](\d{1,2})[月.\/-](\d{1,2})/,
    );
    const value = full
      ? [full[1], full[2].padStart(2, "0"), full[3].padStart(2, "0")].join("-")
      : "";
    const valid =
      value &&
      Number.isFinite(Date.parse(value)) &&
      new Date(value).toISOString().startsWith(value);
    return {
      date_raw: raw,
      pub_time: valid && !edited ? value : "",
      date_kind: edited
        ? "edited"
        : valid
          ? "day"
          : raw
            ? "partial"
            : "unknown",
    };
  }
  function provenance(card) {
    const profile = card.querySelector('a[href*="/user/profile/"]');
    const author =
      profile?.hostname === location.hostname
        ? profile.pathname.match(/^\/user\/profile\/([a-f0-9]{24})\/?$/)?.[1]
        : "";
    const img = card.querySelector("a.cover img, .cover img, img.cover");
    let asset = "";
    try {
      const u = new URL(img?.currentSrc || img?.src);
      if (u.protocol === "https:" && u.hostname.endsWith(".xhscdn.com")) {
        const file = u.pathname.split("/").pop().split("!")[0];
        if (file.length >= 16 && !/default|loading|placeholder/i.test(file))
          asset = file;
      }
    } catch {}
    return { transientAuthor: author || "", transientAsset: asset };
  }
  const rows = new Map();
  let links = 0;
  function finish() {
    const data = [...rows.values()];
    return {
      schema: "studio.capture.2",
      platform,
      captured_at,
      rows: data,
      diag: {
        matched_links: links,
        unique_ids: data.length,
        empty_text: data.filter((r) => !r.content).length,
        missing_date: data.filter((r) => !r.pub_time).length,
        truncated: data.length === 100,
      },
    };
  }
  if (mode === "detail") {
    const id = location.pathname.match(pattern)?.[1];
    if (!xhs || !id)
      return { error: "请点击小红书笔记，等地址栏出现作品编号后重试。" };
    const root =
      find(
        document,
        "#noteContainer, .note-container, .note-scroller, article.note-detail",
      ) || document;
    const info = find(root, ".note-content") || root;
    const title =
      text(info, "#detail-title") ||
      (info !== document ? text(info, ".title") : "");
    const body =
      text(info, "#detail-desc") ||
      (info !== document ? text(info, ".desc") : "");
    if (
      !title &&
      !body &&
      !find(root, ".note-content, .interact-container, #detail-desc")
    )
      return { error: "未找到详情内容，请确认笔记已打开。" };
    const topics = [...info.querySelectorAll("#detail-desc a, .desc a, a.tag")]
      .filter(visible)
      .map((a) => a.innerText.trim())
      .filter((s) => s.startsWith("#"));
    const tags = [
      ...new Set([...topics, ...(body.match(/#[^#\s，。！？、]+/gu) || [])]),
    ];
    const date = dateFields(
      info === document
        ? find(document, "#detail-desc")?.parentElement || root
        : info,
      ".bottom-container .date, .date, time, .publish-time",
    );
    rows.set(id, {
      id,
      url: "https://www.xiaohongshu.com/explore/" + id,
      headline: title,
      body,
      tags,
      content: [title, body].filter(Boolean).join("\n"),
      ...date,
      detail_at: captured_at,
      account_signal: account(root, true),
    });
    return finish();
  }
  for (const a of document.querySelectorAll("a[href]")) {
    if (a.hostname !== location.hostname || a.protocol !== "https:") continue;
    const id = a.pathname.match(pattern)?.[1];
    if (!id || (selectedId && id !== selectedId)) continue;
    const card =
      a.closest(
        xhs
          ? "section.note-item, .note-item, article"
          : 'li, [data-e2e="search-card-video"], article',
      ) || a;
    if (!visible(card)) continue;
    if (mode === "cover" || mode === "center") {
      const image =
        find(card, "a.cover img, .cover img, img.cover, img[data-xhs-img]") ||
        find(card, "a.cover") ||
        find(card, "img");
      if (!image) continue;
      if (mode === "center") {
        const y = window.scrollY;
        image.scrollIntoView({ block: "center", behavior: "instant" });
        return { y };
      }
      if (image.tagName === "IMG" && image.currentSrc && !image.naturalWidth)
        continue;
      const r = image.getBoundingClientRect();
      if (
        r.width < 80 ||
        r.height < 80 ||
        r.left < 0 ||
        r.top < 0 ||
        r.right > innerWidth ||
        r.bottom > innerHeight
      )
        continue;
      const top = document.elementFromPoint(
        r.left + r.width / 2,
        r.top + r.height / 2,
      );
      if (!top || !card.contains(top)) continue;
      return {
        x: r.x,
        y: r.y,
        w: r.width,
        h: r.height,
        vw: innerWidth,
        vh: innerHeight,
      };
    }
    links++;
    const label = xhs
      ? text(card, ".title, .note-title, h2")
      : text(
          card,
          '[data-e2e="video-desc"], [data-e2e="search-card-desc"], h2, h3',
        ) || a.innerText.trim();
    const headline = label.length <= 3000 ? label : "";
    const date = dateFields(
      card,
      'time,.date,.time,.publish-time,[data-e2e="video-publish-time"]',
    );
    const old = rows.get(id);
    if (!old)
      rows.set(id, {
        id,
        url: xhs
          ? "https://www.xiaohongshu.com/explore/" + id
          : a.origin + a.pathname,
        ...(mode === "discover"
          ? { visit: a.href, ...(xhs && linkAuthors ? provenance(card) : {}) }
          : {}),
        headline,
        ...(xhs ? { account_signal: account(card) } : {}),
        content: headline,
        ...date,
      });
    else {
      if (mode === "discover" && a.search && !new URL(old.visit).search)
        old.visit = a.href;
      if (!old.content && headline) old.content = old.headline = headline;
      if (!old.pub_time && date.pub_time) Object.assign(old, date);
    }
    if (rows.size >= (mode === "discover" ? 2000 : 100)) break;
  }
  if (mode === "cover" || mode === "center")
    return {
      error: "请让这张封面完整显示在屏幕内，重新读取搜索页，或手动录入。",
    };
  return finish();
}
