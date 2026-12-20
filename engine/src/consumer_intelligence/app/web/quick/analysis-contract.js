// Quick Delivery filters, CSV projection and exchange validation. Inlined for offline use.
const sessionView = {
  response: null,
  lastRequest: null,
  explorerView: "pivot",
  pivot: null,
  notice: "",
};
const sentimentOf = (p, basis = state.sentiment_basis) =>
  String(
    basis === "sentiment_c"
      ? (p.sentiment_c ?? p.original_sentiment)
      : p.revised_sentiment,
  );
const otherBasis = (basis = state.sentiment_basis) =>
  basis === "sentiment_c" ? "revised_sentiment" : "sentiment_c";
function issueMatch(issue, f) {
  const subs = issue.subtopics?.length ? issue.subtopics : ["未细分"];
  return (
    (!f.topic || issue.topic === f.topic) &&
    (!f.subtopic || subs.includes(f.subtopic)) &&
    (!f.evidence || (issue.has_span ? "span" : "historical") === f.evidence)
  );
}
function filteredPosts(source = D.posts, f = state, issues = D.issues) {
  const basis = f.sentiment_basis || "revised_sentiment";
  const eligible = [f.topic, f.subtopic, f.evidence].some(Boolean)
    ? new Set(issues.filter((i) => issueMatch(i, f)).map((i) => +i.post_id))
    : null;
  return source.filter(
    (p) =>
      (!f.date || p.date === f.date) &&
      (!f.platform || p.platform === f.platform) &&
      (!f.sentiment || sentimentOf(p, basis) === f.sentiment) &&
      (!f.other_sentiment ||
        sentimentOf(p, otherBasis(basis)) === f.other_sentiment) &&
      (!f.q ||
        `${p.headline} ${p.content}`
          .toLowerCase()
          .includes(f.q.toLowerCase())) &&
      (!eligible || eligible.has(+p.id)),
  );
}
function filteredIssues(ids, f = state) {
  return D.issues.filter((i) => ids.has(+i.post_id) && issueMatch(i, f));
}
function filteredAspects(ids) {
  return D.aspects.filter((a) => ids.has(+a.post_id));
}
function scopeFor(source, filters) {
  const ps = filteredPosts(source, filters);
  const ids = new Set(ps.map((p) => +p.id));
  return { ps, is: filteredIssues(ids, filters), as: filteredAspects(ids) };
}
function sentimentCode(value, raw = false) {
  if (typeof value !== "number" && typeof value !== "string") return "";
  const codes = raw ? ["-1", "0", "1"] : ["-1", "0", "1", "2", "9"];
  return codes.includes(String(value)) ? Number(value) : "";
}
function exportRows(posts, raw, basis) {
  return [
    [
      "id",
      "date",
      "platform",
      "sentiment_c",
      "revised_sentiment",
      "active_sentiment",
      "sentiment_basis",
      "historical_tu",
      "sentiment_source",
      "headline",
      "content",
      "url",
    ],
    ...posts.map((p) => [
      p.id,
      p.date,
      p.platform,
      sentimentCode(p.sentiment_c ?? p.original_sentiment, true),
      raw ? "" : sentimentCode(p.revised_sentiment),
      sentimentCode(sentimentOf(p, basis), basis === "sentiment_c"),
      basis || "revised_sentiment",
      raw ? "" : sentimentCode(p.historical_sentiment ?? p.revised_sentiment),
      p.sentiment_source,
      p.headline,
      p.content,
      p.url,
    ]),
  ];
}
function requestObj() {
  return {
    ...(reviewDesk.applied.length ? { reviews: reviewDesk.applied } : {}),
    schema: D.exchange_schema,
    kind: "analysis_request",
    snapshot_sha256: D.snapshot_sha256,
    request_id: "ui-" + Date.now() + "-" + Math.random().toString(36).slice(2),
    filters: Object.fromEntries(FILTER_KEYS.map((k) => [k, state[k]])),
    pivot: { row: state.row, col: state.col, metric: state.metric },
  };
}
function validateExchange(r) {
  if (
    !r ||
    r.schema !== D.exchange_schema ||
    r.snapshot_sha256 !== D.snapshot_sha256 ||
    !["analysis_request", "analysis_response"].includes(r.kind)
  )
    throw Error("协议或数据快照不匹配");
  if (!reviewDesk.matchesApplied(r.reviews ?? []))
    throw Error("复核版本不同，请在人工复核页应用相同草稿后导入");
  if (
    r.filters?.sentiment_basis &&
    !["sentiment_c", "revised_sentiment"].includes(r.filters.sentiment_basis)
  )
    throw Error("情感口径不合法");
  if (
    typeof r.request_id !== "string" ||
    !r.filters ||
    typeof r.filters !== "object" ||
    Array.isArray(r.filters) ||
    Object.keys(r.filters).some(
      (k) => !FILTER_KEYS.includes(k) || typeof r.filters[k] !== "string",
    )
  )
    throw Error("筛选字段不合法");
  const mode = r.filters.sentiment_basis || "revised_sentiment";
  if (
    D.raw_only &&
    (mode !== "sentiment_c" ||
      ["topic", "subtopic", "evidence", "other_sentiment"].some(
        (k) => r.filters[k],
      ))
  )
    throw Error("原始模式不含模型标注");
  if (
    r.filters.sentiment &&
    !(
      mode === "sentiment_c" ? ["-1", "0", "1"] : ["-1", "0", "1", "2", "9"]
    ).includes(r.filters.sentiment)
  )
    throw Error("情感标签不合法");
  if (
    r.filters.other_sentiment &&
    !(
      mode === "sentiment_c" ? ["-1", "0", "1", "2", "9"] : ["-1", "0", "1"]
    ).includes(r.filters.other_sentiment)
  )
    throw Error("对照标签不合法");
  if (
    D.raw_only &&
    r.pivot &&
    [r.pivot.row, r.pivot.col].some((k) =>
      ["topic", "revised_sentiment"].includes(k),
    )
  )
    throw Error("原始模式不含模型维度");
  if (
    !r.pivot ||
    ![
      "date",
      "platform",
      "sentiment",
      "topic",
      "sentiment_c",
      "revised_sentiment",
    ].includes(r.pivot.row) ||
    ![
      "date",
      "platform",
      "sentiment",
      "topic",
      "sentiment_c",
      "revised_sentiment",
    ].includes(r.pivot.col) ||
    !["count", "neg", "rate"].includes(r.pivot.metric)
  )
    throw Error("透视配置不合法");
  if (r.kind === "analysis_response") {
    if (
      !sessionView.lastRequest ||
      r.request_id !== sessionView.lastRequest.request_id ||
      FILTER_KEYS.some(
        (k) =>
          (r.filters[k] || "") !== (sessionView.lastRequest.filters[k] || ""),
      ) ||
      ["row", "col", "metric"].some(
        (k) => r.pivot[k] !== sessionView.lastRequest.pivot[k],
      )
    )
      throw Error("响应与当前请求不匹配");
    const { ps, is, as } = scopeFor(D.posts, r.filters);
    const expected = ps.map((p) => +p.id).sort((a, b) => a - b);
    if (
      !Array.isArray(r.post_ids) ||
      JSON.stringify(expected) !== JSON.stringify(r.post_ids)
    )
      throw Error("响应帖子范围不一致");
    const totals = {
      buzz: ps.length,
      negative: ps.filter(
        (p) =>
          sentimentOf(p, r.filters.sentiment_basis || "revised_sentiment") ===
          "-1",
      ).length,
      issue_posts: new Set(is.map((i) => +i.post_id)).size,
      issue_units: is.length,
      aspect_observations: as.length,
    };
    if (
      !r.summary ||
      Object.entries(totals).some(([k, v]) => r.summary[k] !== v)
    )
      throw Error("响应指标不一致");
    const t = counts(is, (i) => i.topic);
    if (
      !r.summary.topic_counts ||
      Object.keys(t).length !== Object.keys(r.summary.topic_counts).length ||
      Object.entries(t).some(([k, v]) => r.summary.topic_counts[k] !== v)
    )
      throw Error("问题分布不一致");
    if (r.channel_profile !== undefined) {
      const profile = r.channel_profile;
      const { association, rows } = channelComparison(
        ps,
        r.filters.sentiment_basis || "revised_sentiment",
      );
      const near = (a, b) =>
        typeof a === "number" && Number.isFinite(a) && Math.abs(a - b) < 1e-9;
      if (
        !profile ||
        profile.n !== ps.length ||
        !Array.isArray(profile.channels) ||
        rows.length !== profile.channels.length ||
        (association === null
          ? profile.corrected_cramers_v !== null
          : !near(profile.corrected_cramers_v, association))
      )
        throw Error("渠道分析口径不一致");
      const channels = new Map(profile.channels.map((x) => [x.platform, x]));
      for (const [name, row] of rows) {
        const x = channels.get(name);
        if (
          !x ||
          x.buzz !== row.buzz ||
          x.negative !== row.negative ||
          !near(x.negative_rate, row.negative / row.buzz)
        )
          throw Error("平台计数不一致");
        if (
          x.wilson_95 !== undefined &&
          (!Array.isArray(x.wilson_95) ||
            x.wilson_95.length !== 2 ||
            !row.interval.every((v, i) => near(x.wilson_95[i], v)))
        )
          throw Error("渠道区间不一致");
      }
    }
    const member = issueTopics;
    const values = (p, k) =>
      k === "topic"
        ? [...(member.get(+p.id) || new Set(["未编码"]))]
        : [
            k === "sentiment"
              ? sentimentOf(p, r.filters.sentiment_basis || "revised_sentiment")
              : k === "sentiment_c"
                ? String(p.sentiment_c)
                : p[k],
          ];
    const rr = unique(ps.flatMap((p) => values(p, r.pivot.row))).sort(),
      cc = unique(ps.flatMap((p) => values(p, r.pivot.col))).sort();
    const ag = new Map();
    for (const p of ps)
      for (const x of values(p, r.pivot.row))
        for (const y of values(p, r.pivot.col)) {
          const k = JSON.stringify([x, y]),
            v = ag.get(k) || [0, 0];
          v[0]++;
          v[1] +=
            sentimentOf(p, r.filters.sentiment_basis || "revised_sentiment") ===
            "-1";
          ag.set(k, v);
        }
    if (
      !r.matrix ||
      JSON.stringify(r.matrix.rows) !== JSON.stringify(rr) ||
      JSON.stringify(r.matrix.columns) !== JSON.stringify(cc) ||
      !Array.isArray(r.matrix.values) ||
      r.matrix.values.length !== rr.length ||
      r.matrix.values.some(
        (v, i) =>
          !Array.isArray(v) ||
          v.length !== cc.length ||
          v.some((x, j) => {
            const [n, m] = ag.get(JSON.stringify([rr[i], cc[j]])) || [0, 0];
            const e =
              r.pivot.metric === "count"
                ? n
                : r.pivot.metric === "neg"
                  ? m
                  : n
                    ? m / n
                    : null;
            return e === null
              ? x !== null
              : !Number.isFinite(x) || Math.abs(e - x) > 1e-9;
          }),
      )
    )
      throw Error("透视矩阵不一致");
  }
}

function channelComparison(posts, basis = state.sentiment_basis) {
  const channels = new Map(),
    labels = new Map(),
    n = posts.length;
  for (const p of posts) {
    const label = sentimentOf(p, basis);
    if (!channels.has(p.platform))
      channels.set(p.platform, { buzz: 0, negative: 0, cells: new Map() });
    const row = channels.get(p.platform);
    row.buzz++;
    if (label === "-1") row.negative++;
    row.cells.set(label, (row.cells.get(label) || 0) + 1);
    labels.set(label, (labels.get(label) || 0) + 1);
  }
  let chi2 = 0;
  for (const row of channels.values())
    for (const [label, total] of labels) {
      const expected = (row.buzz * total) / n;
      chi2 += ((row.cells.get(label) || 0) - expected) ** 2 / expected;
    }
  const r = channels.size - 1,
    c = labels.size - 1;
  const denominator =
    n > 1 ? Math.min(r - (r * r) / (n - 1), c - (c * c) / (n - 1)) : 0;
  const association =
    denominator > 0
      ? Math.sqrt(Math.max(0, chi2 / n - (r * c) / (n - 1)) / denominator)
      : null;
  for (const row of channels.values()) {
    const n = row.buzz,
      rate = row.negative / n,
      z = 1.959963984540054;
    const denominator = 1 + (z * z) / n,
      center = rate + (z * z) / (2 * n);
    const radius =
      z * Math.sqrt((rate * (1 - rate)) / n + (z * z) / (4 * n * n));
    row.interval = [
      row.negative === 0 ? 0 : (center - radius) / denominator,
      row.negative === n ? 1 : (center + radius) / denominator,
    ];
  }
  const rows = [...channels].sort(
    ([a, x], [b, y]) => y.buzz - x.buzz || (a < b ? -1 : a > b ? 1 : 0),
  );
  return { association, rows };
}
