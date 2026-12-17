const XHS = "https://www.xiaohongshu.com";
const sites = { origins: [XHS + "/*"] };
const normalizeTerm = (s) =>
  s
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "");
function seedValue(s) {
  if (!/^https?:/i.test(s)) return s;
  const u = new URL(s);
  const match = u.pathname.match(/^\/user\/profile\/([a-f0-9]{24})\/?$/);
  if (u.origin !== XHS || !match || u.username || u.password)
    throw Error("仅支持小红书公开博主主页链接");
  return "@" + match[1];
}
const profileSeed = (s) => /^@[0-9a-f]{24}$/.test(s);
const seedLabel = (s, i) => (profileSeed(s) ? "博主 " + (i + 1) : s);
function validatePlan(plan) {
  if (
    !Number.isInteger(plan.hops ?? 0) ||
    (plan.hops ?? 0) < 0 ||
    (plan.hops ?? 0) > 2
  )
    throw Error("扩展范围为 0 到 2 层");
  for (const [field, max] of [
    ["seeds", 8],
    ["terms", 12],
  ]) {
    const a = plan[field];
    if (
      !Array.isArray(a) ||
      !a.length ||
      a.length > max ||
      a.some((v) => typeof v !== "string" || !normalizeTerm(v) || v.length > 60)
    )
      throw Error("场景词限 1–8 个，品牌词限 1–12 个，每词最多 60 字");
  }
  for (const [field, low, high] of [
    ["perSeed", 1, 15],
    ["depth", 0, 8],
    ["scrolls", 0, 10],
    ["hours", 1, 168],
  ]) {
    if (
      !Number.isInteger(plan[field]) ||
      plan[field] < low ||
      plan[field] > high
    )
      throw Error("任务范围超出限制");
  }
  if (plan.perSeed * plan.seeds.length > 60)
    throw Error("单轮上限 60 篇，请减少场景或每词篇数");
  return plan;
}
function measure(job) {
  const terms = job.terms.map(normalizeTerm);
  const match = (text) => terms.some((t) => normalizeTerm(text).includes(t));
  const threads = new Map(
    job.threads.map((t) => [new URL(t.url).pathname.split("/").pop(), t.rows]),
  );
  const d = {
    matched_links: job.links || 0,
    unique_ids: job.rows.length,
    empty_text: 0,
    missing_date: 0,
    truncated: !!job.limited,
    hits: 0,
    extra: 0,
    direct: 0,
    comments: 0,
    completed: 0,
  };
  for (const r of job.rows) {
    if (!r.content) d.empty_text++;
    if (!r.pub_time) d.missing_date++;
    if (!r.complete) continue;
    d.completed++;
    const comments = threads.get(r.id) || [];
    d.comments += comments.length;
    r.comment_hits = comments.filter((c) => match(c.content)).length;
    d.hits += r.comment_hits;
    if (match(r.content)) {
      d.direct++;
      r.discovery = "主帖命中";
    } else if (!normalizeTerm(r.content.replace(/#[^#\s]+/gu, "")))
      r.discovery = "主帖待核";
    else if (r.comment_hits) {
      d.extra++;
      r.discovery = "仅评论命中";
    } else r.discovery = "未命中";
  }
  job.diag = d;
}
async function collectScenes(plan, job, driver) {
  const { visit, inject, guard, wait, save } = driver;
  const seen = new Set(driver.previous || []);
  const visitedCards = new Set();
  const targets = new Map();
  let frontier = plan.seeds.map((seed, i) => ({
    seed,
    label: seedLabel(seed, i),
    via: "",
  }));
  const searched = new Set(plan.seeds.map(normalizeTerm));
  for (let hop = 0; hop <= (plan.hops || 0) && frontier.length; hop++) {
    const queues = [];
    const candidates = new Map();
    for (const { seed, label, via } of frontier) {
      if (job.rows.length >= 60) break;
      const profile = profileSeed(seed);
      const path = profile
        ? "/user/profile/" + seed.slice(1)
        : "/search_result";
      const queue = [];
      queues.push(queue);
      await visit(
        XHS + path + (profile ? "" : "?keyword=" + encodeURIComponent(seed)),
      );
      await wait(3500);
      let stale = 0;
      for (let i = 0; i <= plan.scrolls; i++) {
        const loc = await guard();
        if (
          loc.path.replace(/\/$/, "") !== path ||
          (!profile && loc.keyword !== seed)
        )
          throw Error("未能核实搜索页面，请检查登录状态");
        const data = await inject(
          readCards,
          "discover",
          "",
          plan.linkAuthors === true,
        );
        if (data.error) throw Error("搜索页面需要人工检查");
        job.links += data.diag.matched_links;
        const before = visitedCards.size;
        for (const { visit: href, ...r } of data.rows) {
          if (queue.length >= plan.perSeed || job.rows.length >= 60) break;
          visitedCards.add(r.id);
          const url = new URL(href);
          if (
            url.origin !== XHS ||
            url.username ||
            url.password ||
            !/^\/(?:explore|search_result|discovery\/item|user\/profile\/[a-f0-9]{24})\/[0-9a-f]{24}$/.test(
              url.pathname,
            ) ||
            !url.pathname.endsWith("/" + r.id) ||
            seen.has(r.id)
          )
            continue;
          seen.add(r.id);
          targets.set(r.id, href);
          await protectKeys(r);
          r.search_seed = label;
          r.search_level = hop;
          r.search_parent = via;
          r.observed_at = job.captured_at;
          queue.push(r);
          job.rows.push(r);
        }
        stale = visitedCards.size === before ? stale + 1 : 0;
        if (queue.length >= plan.perSeed || job.rows.length >= 60) {
          job.limited = true;
          break;
        }
        if (i === plan.scrolls || stale >= 2) break;
        await guard("search");
        await wait(2200);
      }
      job.coverage.push({ seed: label, level: hop, via, found: queue.length });
      await save();
    }
    if (!job.rows.length && !visitedCards.size)
      throw Error("没有匹配到作品，请检查页面和搜索词");
    for (let i = 0; i < plan.perSeed; i++) {
      for (const q of queues) {
        const row = q[i];
        if (!row) continue;
        await visit(targets.get(row.id));
        await collectDetail(job, row, driver);
        if (hop < (plan.hops || 0)) {
          const thread = job.threads.at(-1);
          const texts = [row.body || "", ...(row.tags || [])];
          if (thread && new URL(thread.url).pathname.endsWith("/" + row.id))
            texts.push(...thread.rows.map((c) => c.content));
          const used = new Set();
          for (const text of texts)
            for (const match of text.matchAll(
              /#([\p{L}\p{N}]{2,24})(?![\p{L}\p{N}])/gu,
            )) {
              const term = match[1],
                key = normalizeTerm(term);
              if (searched.has(key) || used.has(key) || /\d{7,}/.test(key))
                continue;
              used.add(key);
              if (!candidates.has(key))
                candidates.set(key, {
                  seed: term,
                  label: term,
                  via: row.id,
                  votes: 0,
                });
              candidates.get(key).votes++;
            }
        }
        await save();
      }
    }

    frontier = [...candidates.values()]
      .sort((a, b) => b.votes - a.votes)
      .slice(0, 4);
    for (const item of frontier) searched.add(normalizeTerm(item.seed));
    if (job.rows.length >= 60) break;
  }
}
