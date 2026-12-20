function trackerCharts(add) {
  const t = data.tracker;
  if (!t?.months.length) return;
  const put = (...args) => add("季度追踪", ...args);
  const mh = ["月份", "主帖", "已知互动总量", "有互动字段的主帖", "篇均互动"];
  const ms = t.months,
    labels = ms.map((r) => r[0]);
  const peak = ms.reduce((a, b) => (a[1] >= b[1] ? a : b));
  const combo = cart(labels, [
    bar(
      "主帖 · 左",
      ms.map((r) => r[1]),
    ),
    {
      ...line(
        "已知互动 · 右",
        ms.map((r) => r[2]),
      ),
      yAxisIndex: 1,
    },
  ]);
  combo.yAxis = [axis, { ...axis, splitLine: { show: false } }];
  put(
    "月度声量与互动",
    `展示期内 ${peak[0]} 主帖最多，计 ${peak[1]} 篇。互动按发帖月归集最新快照，缺数据留空。`,
    mh,
    ms,
    combo,
  );
  put(
    "篇均互动趋势",
    "仅以有互动数据的主帖为分母，包含已知零值。覆盖篇数见底表。",
    mh,
    ms,
    cart(labels, [
      line(
        "篇均互动",
        ms.map((r) => r[4]),
      ),
    ]),
  );
  const ps = t.platforms,
    qs = [...new Set(ps.map((r) => r[0]))],
    sources = [...new Set(ps.map((r) => r[1]))];
  for (const k of [3, 4]) {
    const series = sources.map((s) => {
      const vals = qs.map(
        (q) => ps.find((r) => r[0] === q && r[1] === s)?.[k] ?? null,
      );
      return k === 3 ? { ...bar(s, vals), stack: "share" } : line(s, vals);
    });
    if (k === 4 && !ps.some((r) => r[4] != null)) continue;
    put(
      k === 3 ? "季度平台份额" : "平台声量同比",
      k === 3
        ? "各平台发帖数占当季样本比重，含未完季度。"
        : "仅比较两年均有三个月样本的已结束同季。样本覆盖不代表全量。",
      [
        "季度",
        "平台",
        "主帖",
        "份额 %",
        "同比 %",
        "覆盖月数",
        "已结束且三月均有样本",
      ],
      ps,
      {
        ...cart(qs, series),
        yAxis: { ...axis, axisLabel: { formatter: "{value}%" } },
      },
    );
  }
  const latest = t.topics.at(-1)?.[0];
  const ranking = t.topics.filter((r) => r[0] === latest).reverse();
  if (!ranking.length) return;
  const rh = [
    "季度",
    "话题",
    "主帖",
    "名次",
    "较上季升位",
    "同比 %",
    "去年同期",
  ];
  put(
    latest + " · 话题榜",
    "按话题标签及活动字段计帖，一帖可命中多个话题。↑ 表示较上季升位，缺基准不标。",
    rh,
    ranking,
    cart(
      ranking.map(
        (r) => r[1] + (r[4] ? (r[4] > 0 ? " ↑" : " ↓") + Math.abs(r[4]) : ""),
      ),
      [
        bar(
          "主帖",
          ranking.map((r) => r[2]),
        ),
      ],
      true,
    ),
  );
  const growth = t.topics.filter((r) => r[5] != null);
  if (growth.length) {
    const q = growth.at(-1)[0],
      rs = growth.filter((r) => r[0] === q);
    put(
      q + " · 增长机会",
      "当季前 15 话题中有可比基数的样本。横轴为主帖数，纵轴为同比，虚线为零增长。",
      rh,
      rs,
      {
        grid,
        xAxis: { ...axis, name: "篇" },
        yAxis: { ...axis, name: "同比 %" },
        series: [
          {
            type: "scatter",
            symbolSize: 17,
            label: { show: true, formatter: "{b}", position: "top" },
            labelLayout: { hideOverlap: true },
            markLine: { symbol: "none", data: [{ yAxis: 0 }] },
            data: rs.map((r) => ({ name: r[1], value: [r[2], r[5]] })),
          },
        ],
      },
    );
  }
}
