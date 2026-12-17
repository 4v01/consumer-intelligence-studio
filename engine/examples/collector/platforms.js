// Injected on explicit user action. Read only the current detail page.
function readPublicPage() {
  const u = new URL(location.href),
    h = u.hostname,
    p = u.pathname;
  const fail = (error) => ({ error });
  if (
    u.protocol !== "https:" ||
    /安全验证|访问验证|访问异常|验证码|登录后查看/.test(document.title)
  )
    return fail("遇到验证或访问受限，请停止读取");
  let source,
    external_id,
    headline = "",
    content = "",
    stamp = "",
    url = u.origin + p;
  const get = (selector, root = document) => {
    const e = root.querySelector(selector);
    return (e?.innerText || e?.content || "").trim();
  };
  if (h === "mp.weixin.qq.com" && /^\/s(?:\/|$)/.test(p)) {
    source = "微信公众号";
    external_id = p.match(/^\/s\/([\w-]+)\/?$/)?.[1];
    if (!external_id) {
      const keys = ["__biz", "mid", "idx"];
      if (keys.every((k) => u.searchParams.get(k))) {
        const args = new URLSearchParams(
          keys.map((k) => [k, u.searchParams.get(k)]),
        );
        external_id = args.toString();
        url += "?" + external_id;
      }
    }
    headline = get("#activity-name");
    content = get("#js_content");
    stamp = get("#publish_time");
  } else if (/^(www\.)?weibo\.com$/.test(h)) {
    source = "微博";
    external_id = p.match(/^\/(?:detail|\d+)\/([a-zA-Z0-9]+)\/?$/)?.[1];
    const post = document.querySelector(
      "article, [data-testid='weibo-detail']",
    );
    if (post) {
      content = get(
        '[class*="detail_wbtext"],[data-testid="weibo-text"]',
        post,
      );
      stamp =
        post.querySelector("time")?.dateTime ||
        post.querySelector('a[class*="head-info_time"]')?.title;
    }
  } else if (h === "www.zhihu.com" || h === "zhuanlan.zhihu.com") {
    source = "知乎";
    const a = p.match(/^\/question\/\d+\/answer\/(\d+)\/?$/),
      b = p.match(/^\/p\/(\d+)\/?$/);
    external_id = a ? "answer:" + a[1] : b ? "p:" + b[1] : null;
    const root = a
      ? document.querySelector(
          ".QuestionAnswer-content .AnswerItem, .AnswerItem",
        )
      : document.querySelector("article");
    if (root) {
      headline = get("h1");
      content = get(".RichText", root);
      stamp =
        root.querySelector('[itemprop="datePublished"]')?.content ||
        root.querySelector("time")?.dateTime;
    }
  } else if (h === "www.bilibili.com") {
    source = "B站";
    external_id = p.match(/^\/video\/(BV[\w]+|av\d+)\/?$/)?.[1];
    headline = get("h1.video-title, h1[data-title]");
    content = get("#v_desc .desc-info-text,.basic-desc-info");
    stamp = get(".pubdate-text");
  }
  if (!external_id || (!content && !(headline && source === "B站")))
    return fail("未定位公开正文或稳定编号，请打开单篇详情并等待加载");
  const date = stamp
    ?.replace(/年|月/g, "-")
    .replace("日", "")
    .match(
      /\d{4}-\d{1,2}-\d{1,2}(?:[ T]\d\d?:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?/,
    )?.[0];
  return [
    {
      source,
      external_id,
      url,
      headline,
      content,
      pub_time: date || "",
      collection_method: "指定页面",
      captured_at: new Date().toISOString(),
    },
  ];
}
