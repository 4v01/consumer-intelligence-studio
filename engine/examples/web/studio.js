// A self-contained practice round. Real campaign forecasts never enter the game.
function playLink() {
  $("toGame")?.remove();
  let b = document.createElement("button");
  b.className = "violet";
  b.id = "toGame";
  b.textContent = "去星愿预测局练习 →";
  b.onclick = () => go(6);
  return b;
}
const sky = `<svg viewBox="0 0 360 300" aria-hidden="true">
<defs><linearGradient id="opal" x2=".8" y2="1"><stop stop-color="#fff6d6"/><stop offset=".5" stop-color="#f7adbf"/><stop offset="1" stop-color="#8c66ec"/></linearGradient>
<path id="spark" d="M0-14 Q2-2 12 0Q2 2 0 14Q-2 2-12 0Q-2-2 0-14" fill="#fff2bf"/></defs>
<g fill="none" stroke="#dfcdfa" opacity=".55"><circle cx="180" cy="150" r="134" stroke-dasharray="2 9"/><circle cx="180" cy="150" r="114"/><ellipse cx="180" cy="150" rx="168" ry="58" transform="rotate(-23 180 150)"/></g>
<g class="gem"><path d="M85 128L130 75H230L275 128L180 234Z" fill="url(#opal)"/><path d="M85 128H275L217 138L180 234L141 138Z" fill="#d497fc"/><path d="M85 128L141 138L130 75M230 75L217 138L275 128" fill="#ffcaa2"/><path d="M141 138L180 75L217 138Z" fill="#fff3d3"/><path d="M141 138L180 234L217 138" fill="#ffc6dc"/><path d="M85 128L141 138H217L275 128M130 75L141 138L180 75L217 138L230 75M141 138L180 234L217 138" stroke="#fff" opacity=".8" fill="none"/></g>
<use href="#spark" x="81" y="78"/><use href="#spark" x="244" y="207"/><use href="#spark" x="220" y="72"/><circle cx="44" cy="227" r="7" fill="#97e0bd"/><circle cx="313" cy="74" r="5" fill="#fdb688"/></svg>`;
let rounds = [],
  best = 0;
try {
  best = Number(localStorage.getItem("star-best")) || 0;
} catch {}
function game() {
  if ($("play").childElementCount) return;
  nextRound();
}
function nextRound() {
  const index = rounds.length,
    score = rounds.reduce((a, r) => a + r[4], 0);
  const subjects = [
    "七夕限定会提前售罄吗？",
    "新品收藏率会超过 8% 吗？",
    "周末到店数会翻倍吗？",
    "金价波动会带动咨询量吗？",
    "返场首日会完成目标吗？",
  ];
  const yes = 2 + Math.floor(Math.random() * 7);
  const bag = Array.from({ length: 10 }, (_, i) => Number(i < yes));
  for (let i = 9; i > 0; i--) {
    let j = Math.floor(Math.random() * (i + 1));
    [bag[i], bag[j]] = [bag[j], bag[i]];
  }
  const known = bag.slice(0, 4),
    expected = (yes - known.reduce((a, b) => a + b, 0)) / 6;
  const end = index === 5;
  if (end && score > best) {
    best = score;
    try {
      localStorage.setItem("star-best", best);
    } catch {}
  }
  $("play").innerHTML =
    `<div class="board"><div class="sky"><span class="eyebrow">STUDIO　✦　FORECAST CLUB</span><strong>星愿预测局</strong>${sky}<div>本局 ${score} / 500　 ·　最佳 ${best}</div></div>
 <div class="round reveal"><div class="row spread"><b>${end ? "本局成绩" : "第 " + (index + 1) + " / 5 轮"}</b><small>模拟练习 · 不写入项目</small></div>
 ${
   end
     ? `<h2>${score} 分 · ${score >= 375 ? "超过每轮都猜 50% 的成绩".replace("超过", score === 375 ? "追平" : "超过") : "下次再试试！"}</h2>
 ${table(["轮次", "你的预测", "剩余胜率", "揭晓", "积分"], rounds)}
 <p>每轮按 100 × [1 − (预测概率 − 实际结果)²] 四舍五入计分。单轮有运气成分，长期按真实概率作答的期望得分最高。</p>
 <button id="again">再来一局</button>`
     : `
 <h2>${subjects[index]}</h2><p>10 张模拟结果卡中，${yes} 张「是」、${10 - yes} 张「否」。已随机翻开 4 张，不放回。下一张是「是」的概率有多大？</p>
 <div class="beads">${bag.map((v, i) => (i < 4 ? '<span class="' + (v ? "yes" : "no") + '">' + (v ? "是" : "否") + "</span>" : "<span>?</span>")).join("")}</div>
 <div class="row spread"><label for="chance">你的判断</label><output id="guess">50%</output></div>
 <input type="range" min="0" max="100" value="50" id="chance"><div class="row spread"><small>肯定不会</small><small>一定会</small></div>
 <div id="answer" aria-live="polite"></div><button id="draw">锁定概率，翻开一张</button>`
 }</div></div>
 <p>练习用卡组随机生成，与真实市场无关。<button onclick="go(2)">查看项目预测 →</button></p>`;
  if (end) {
    $("again").onclick = () => {
      rounds = [];
      nextRound();
    };
    return;
  }
  $("chance").oninput = () => {
    $("guess").value = $("chance").value + "%";
  };
  $("draw").onclick = () => {
    let p = +$("chance").value / 100,
      y = bag[4],
      pts = Math.round(100 * (1 - (p - y) ** 2)),
      truth = (expected * 100).toFixed(1) + "%";
    rounds.push([
      index + 1,
      $("chance").value + "%",
      truth,
      y ? "是" : "否",
      pts,
    ]);
    $("chance").disabled = true;
    const chip = document.querySelectorAll(".beads span")[4];
    chip.className = "draw " + (y ? "yes" : "no");
    chip.textContent = y ? "是" : "否";
    $("answer").textContent =
      `揭晓「${chip.textContent}」 · +${pts} 分。翻牌前剩余 6 张中有 ${Math.round(expected * 6)} 张「是」，概率为 ${truth}。`;
    $("draw").textContent = index === 4 ? "查看成绩 →" : "下一轮 →";
    $("draw").onclick = nextRound;
  };
}
const palette = [
    "#187861",
    "#f58b59",
    "#8571cc",
    "#eac65e",
    "#5aaac8",
    "#d56b94",
  ],
  [green, orange, violet] = palette;
const round = (x) => Math.round(x * 100) / 100;
const fmt = (n) =>
  Number.isFinite(n) ? round(n).toLocaleString("zh-CN") : "—";
const axis = {
  type: "value",
  splitLine: { lineStyle: { color: "#ebefee" } },
  axisLabel: { color: "#526863" },
};
const grid = { left: 56, right: 32, bottom: 43, top: 55, containLabel: true };
function cart(labels, series, horizontal = false) {
  const cat = {
    type: "category",
    data: labels,
    axisLabel: { color: "#38544e", width: 110, overflow: "truncate" },
  };
  return {
    grid,
    legend: { type: "scroll" },
    xAxis: horizontal ? axis : cat,
    yAxis: horizontal ? cat : axis,
    series,
    tooltip: { trigger: "axis" },
  };
}
function heat(x, y, points, red = false) {
  let values = points.map((p) => p[2]),
    lo = Math.min(...values),
    hi = Math.max(...values);
  return {
    grid: { ...grid, bottom: 65, top: 25 },
    xAxis: { type: "category", data: x },
    yAxis: { type: "category", data: y },
    visualMap: {
      min: lo,
      max: hi === lo ? hi + 1 : hi,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      inRange: {
        color: red
          ? ["#f4aa97", "#fff2ce", "#75d2ae"]
          : ["#eef7ef", "#9ed7bd", "#52ac96"],
      },
    },
    series: [
      {
        type: "heatmap",
        data: points,
        label: {
          show: true,
          color: "#16312b",
          formatter: (p) => fmt(p.value[2]),
        },
      },
    ],
  };
}
const bar = (name, data) => ({
  name,
  type: "bar",
  data,
  barMaxWidth: 48,
  itemStyle: { borderRadius: 4 },
});
const line = (name, data) => ({
  name,
  type: "line",
  data,
  symbolSize: 7,
  lineStyle: { width: 3 },
});
const pct = (n) => round(n * 100) + "%";
let chart,
  charts = [],
  selected = "",
  carton = [],
  snapshot = "",
  scope = "",
  inputs = [1000, 80, 1000, 100, 180, 70, 70];
let survey = [],
  wave = "",
  focusBrand = "",
  surveyName = "";
function brandCharts(add) {
  if (!survey.length) return;
  const rows = survey.filter((r) => r[0] === wave),
    all = rows.filter((r) => r[2] === "总体");
  const brands = [...new Set(all.map((r) => r[1]))],
    waves = [...new Set(survey.map((r) => r[0]))].sort();
  const map = new Map(survey.map((r) => [JSON.stringify(r.slice(0, 4)), r]));
  const get = (b, m, g = "总体", t = wave) =>
    map.get(JSON.stringify([t, b, g, m]));
  const fields = (r) => (r ? [r[5], r[4]] : [null, null]);
  const make = (...args) => add("品牌问卷", ...args);
  const aware = ["第一提及", "无提示认知", "提示认知"],
    stages = ["提示认知", "熟悉", "考虑", "偏好", "主要使用"];
  const section = (name, note, labels, ms, query, trend = false) => {
    const valid = ms.filter((m) => labels.some((x) => query(x, m)));
    if (!valid.length) return;
    const rr = labels.map((x) => [
      x,
      ...valid.flatMap((m) => fields(query(x, m))),
    ]);
    const series = valid.map((m, i) =>
      (trend ? line : bar)(
        m,
        rr.map((r) => r[i * 2 + 1]),
      ),
    );
    const o = cart(labels, series);
    o.yAxis = {
      ...axis,
      min: 0,
      max: 100,
      axisLabel: { formatter: "{value}%" },
    };
    make(
      name,
      note,
      [
        trend ? "波次" : name === "人群第一提及对比" ? "人群" : "品牌",
        ...valid.flatMap((m) => [m + " %", m + " n"]),
      ],
      rr,
      o,
    );
  };
  section(
    "品牌认知层级",
    "总体样本。第一提及、无提示和提示认知可能嵌套，不能相加。",
    brands,
    aware,
    (b, m) => get(b, m),
  );
  section(
    "认知跨期追踪",
    focusBrand + " · 各波总体样本。波次按文本排序，缺测断开。",
    waves,
    aware,
    (t, m) => get(focusBrand, m, "总体", t),
    true,
  );
  section(
    "多品牌购买漏斗",
    "各阶段占总体比例，不假设同一批人依次转化。主要使用为现状指标。",
    brands,
    stages,
    (b, m) => get(b, m),
  );
  const groups = [
    ...new Set(
      rows
        .filter((r) => r[2] !== "总体" && r[3] === "第一提及")
        .map((r) => r[2]),
    ),
  ];
  section(
    "人群第一提及对比",
    "各细分人群独立作分母。人群可能重叠。",
    groups,
    brands,
    (g, b) => get(b, "第一提及", g),
  );
  const reasons = all
    .filter((r) => r[1] === focusBrand && r[3].startsWith("障碍/"))
    .sort((a, b) => a[5] - b[5]);
  if (reasons.length)
    make(
      "不考虑原因排行",
      focusBrand + " · 知晓但不考虑者，多选比例不可相加。",
      ["原因", "选择 %", "基数"],
      reasons.map((r) => [r[3].slice(3), ...fields(r)]),
      cart(
        reasons.map((r) => r[3].slice(3)),
        [
          {
            ...bar(
              "选择率 %",
              reasons.map((r) => r[5]),
            ),
            label: { show: true, position: "right", formatter: "{c}%" },
          },
        ],
        true,
      ),
    );
  const attrs = [
    ...new Set(all.filter((r) => r[3].startsWith("形象/")).map((r) => r[3])),
  ];
  if (attrs.length) {
    const points = attrs.flatMap((m, j) =>
      brands.flatMap((b, i) => (get(b, m) ? [[i, j, get(b, m)[5]]] : [])),
    );
    make(
      "品牌形象联想矩阵",
      "各品牌知晓者中选择相应属性的比例 %。缺测不按零处理。",
      ["品牌", "属性", "联想 %", "基数"],
      points.map(([i, j, v]) => [
        brands[i],
        attrs[j].slice(3),
        v,
        get(brands[i], attrs[j])[4],
      ]),
      heat(
        brands,
        attrs.map((m) => m.slice(3)),
        points,
      ),
    );
    const dots = attrs
      .map((m) => {
        const peers = brands
            .filter((b) => b !== focusBrand && get(b, m))
            .map((b) => get(b, m)[5]),
          v = get(focusBrand, m);
        return v && peers.length
          ? [
              m.slice(3),
              v[5],
              round(v[5] - peers.reduce((a, b) => a + b, 0) / peers.length),
              v[4],
            ]
          : null;
      })
      .filter(Boolean);
    if (dots.length)
      make(
        "形象优势定位",
        focusBrand +
          " · 横轴为知晓者联想率 %，纵轴为较其余品牌简单平均高出的百分点。虚线为持平位置。",
        ["形象", "联想率 %", "优势 pp", "知晓者 n"],
        dots,
        {
          grid,
          xAxis: { ...axis, min: 0, max: 100 },
          yAxis: axis,
          series: [
            {
              type: "scatter",
              symbolSize: 16,
              labelLayout: { hideOverlap: true },
              data: dots.map(([name, ...value]) => ({ name, value })),
              label: { show: true, formatter: "{b}", position: "right" },
              markLine: { symbol: "none", data: [{ yAxis: 0 }] },
            },
          ],
        },
      );
  }
  const bubbles = brands
    .map((b) => [
      b,
      ...["提示认知", "考虑", "偏好"].map((m) => get(b, m)?.[5]),
      get(b, "提示认知")?.[4],
    ])
    .filter((r) => r.every((x) => x != null));
  if (bubbles.length) {
    const mean = (i) =>
      round(bubbles.reduce((a, r) => a + r[i], 0) / bubbles.length);
    make(
      "品牌机会象限",
      "横轴为提示认知 %，纵轴为考虑率 %，气泡大小随偏好率增大。虚线为品牌简单均值。",
      ["品牌", "认知 %", "考虑 %", "偏好 %", "认知 n"],
      bubbles,
      {
        grid,
        xAxis: { ...axis, scale: true, boundaryGap: ["25%", "25%"] },
        yAxis: { ...axis, scale: true, boundaryGap: ["30%", "35%"] },
        series: [
          {
            type: "scatter",
            symbolSize: (v) => 10 + Math.sqrt(v[2]) * 10,
            label: {
              show: true,
              formatter: "{b}",
              position: "top",
              fontWeight: 650,
            },
            labelLayout: { hideOverlap: true },
            data: bubbles.map(([name, ...value], i) => ({
              name,
              value,
              itemStyle: {
                color: palette[i % 6],
                opacity: 0.85,
                borderColor: "#fff",
                borderWidth: 2,
                shadowBlur: 10,
                shadowColor: "#143c4022",
              },
            })),
            markLine: {
              silent: true,
              symbol: "none",
              lineStyle: { color: "#788b95" },
              data: [{ xAxis: mean(1) }, { yAxis: mean(2) }],
            },
          },
        ],
      },
    );
  }
}
async function importSurvey(file) {
  let body = { demo: true };
  if (file) {
    if (file.size > 16000000) throw Error("文件请控制在 16 MB 内");
    let encoded = await new Promise((ok, bad) => {
      let r = new FileReader();
      r.onload = () => ok(r.result.split(",")[1]);
      r.onerror = bad;
      r.readAsDataURL(file);
    });
    body = { file: encoded, format: file.name.split(".").pop().toLowerCase() };
  }
  survey = await api("brand", body);
  surveyName = file ? "导入问卷" : "模拟问卷";
  wave = [...new Set(survey.filter((r) => r[2] === "总体").map((r) => r[0]))]
    .sort()
    .pop();
  focusBrand = survey.find((r) => r[0] === wave && r[2] === "总体")[1];
  selected = "品牌机会象限";
  gallery();
}
function surveyControls() {
  const controls = document.createElement("article");
  controls.innerHTML =
    '<div class="row"><b>品牌问卷</b><button id="demoSurvey">载入模拟问卷</button><a href="/brand-demo.csv">下载模板</a><label>导入汇总表 <input type="file" id="surveyFile" accept=".csv,.xlsx" style="width:180px"></label></div><div class="row" id="surveyChoices"></div>';
  $("plots").prepend(controls);
  $("demoSurvey").onclick = () => importSurvey();
  $("surveyFile").onchange = (e) =>
    e.target.files[0] && importSurvey(e.target.files[0]);
  if (!survey.length) return;
  $("surveyChoices").textContent = surveyName + " · 本页临时数据";
  function choice(arr, v, name, fn) {
    let sel = document.createElement("select");
    sel.setAttribute("aria-label", name);
    for (let x of new Set(arr)) sel.add(new Option(x, x));
    sel.value = v;
    sel.onchange = () => {
      fn(sel.value);
      gallery();
    };
    $("surveyChoices").append(sel);
  }
  choice(
    survey
      .filter((r) => r[2] === "总体")
      .map((r) => r[0])
      .sort(),
    wave,
    "波次",
    (v) => {
      wave = v;
      focusBrand = survey.find((r) => r[0] === wave && r[2] === "总体")[1];
    },
  );
  choice(
    survey.filter((r) => r[0] === wave && r[2] === "总体").map((r) => r[1]),
    focusBrand,
    "品牌",
    (v) => (focusBrand = v),
  );
  let clear = document.createElement("button");
  clear.textContent = "卸载问卷";
  clear.onclick = () => {
    survey = [];
    gallery();
  };
  $("surveyChoices").append(clear);
}

function buildPlots() {
  const list = [];
  function add(group, title, note, head, rows, opt) {
    list.push({ group, title, note, head, rows, opt });
  }
  lensPlots(data.lens, add);
  brandCharts(add);
  trackerCharts(add);
  if (data.eid) {
    const t = data.timeline,
      b = data.baseline,
      ds = t.map((r) => (r[0] > 0 ? "+" + r[0] : String(r[0])));
    const event = data.events.find((e) => e.id === data.eid),
      phase = ["事件前", "事件后"];
    const eventAdd = (...args) => add("活动诊断", ...args);
    const combo = (series) => {
      let o = cart(ds, series);
      o.yAxis = [
        { ...axis, minInterval: 1 },
        {
          type: "value",
          min: 0,
          max: 100,
          axisLabel: { formatter: "{value}%" },
          splitLine: { show: false },
        },
      ];
      return o;
    };
    const stacked = (names, rows) =>
      names.map((s, i) => ({
        ...bar(
          s,
          rows.map((r) => r[i + 1]),
        ),
        stack: "volume",
        itemStyle: { color: [green, "#9dacc4", "#db6049", "#e3dfd8"][i] },
      }));
    const rate = (name, values) => ({
      ...line(name, values),
      yAxisIndex: 1,
      itemStyle: { color: "#563495" },
    });
    let net = 0;
    const day = data.daily.map(([d, p, n, m, u], i) => {
      if (!t[i][1]) return [d, ...Array(7).fill(null)];
      net += p - m;
      return [
        d,
        p,
        n,
        m,
        u,
        p + n + m ? round((100 * m) / (p + n + m)) : null,
        p - m,
        p + n + m ? net : null,
      ];
    });
    eventAdd(
      "情感混合堆积与负面率",
      "严格口径。左轴为每日条数，右轴为已判记录中的负面占比。无已判记录时折线断开。",
      ["相对天", "正面", "中性", "负面", "未判", "负面率 %"],
      day.map((r) => r.slice(0, 6)),
      combo([
        ...stacked(["正面", "中性", "负面", "未判"], day),
        rate(
          "负面率",
          day.map((r) => r[5]),
        ),
      ]),
    );
    eventAdd(
      "累计净情感变化",
      "严格口径已判记录，正面 +1、负面 −1、中性 0。从窗口起点累加，未判不计，空白日跳过。易受声量影响。",
      ["相对天", "每日净值", "累计净值"],
      day.map((r) => [r[0], r[7] == null ? null : r[6], r[7]]),
      cart(ds, [
        {
          ...bar(
            "当日净情感",
            day.map((r) => (r[7] == null ? null : r[6])),
          ),
          itemStyle: { color: (p) => (p.value < 0 ? "#db6049" : green) },
        },
        {
          ...line(
            "累计净情感",
            day.map((r) => r[7]),
          ),
          areaStyle: { opacity: 0.13 },
          itemStyle: { color: violet },
        },
      ]),
    );
    eventAdd(
      "全量与严格留存率",
      "左轴为全量及严格口径提及，右轴为筛选后保留比例和已排除比例。未命中时比例留空。",
      ["相对天", "全量", "严格", "留存 %", "剔除 %"],
      t.map(([d, n, k, m, s]) => [
        d,
        n ? k : null,
        n ? s : null,
        k ? round((100 * s) / k) : null,
        k ? round((100 * (k - s)) / k) : null,
      ]),
      combo([
        bar(
          "全量",
          t.map((r) => (r[1] ? r[2] : null)),
        ),
        bar(
          "严格",
          t.map((r) => (r[1] ? r[4] : null)),
        ),
        rate(
          "留存率",
          t.map((r) => (r[2] ? round((100 * r[4]) / r[2]) : null)),
        ),
        {
          ...rate(
            "剔除率",
            t.map((r) => (r[2] ? round(100 * (1 - r[4] / r[2])) : null)),
          ),
          itemStyle: { color: "#2376a3" },
        },
      ]),
    );
    let strict = line(
      "严格口径",
      t.map((r) => (r[1] === 0 ? null : r[4])),
    );
    strict.markLine = {
      silent: true,
      symbol: "none",
      label: { formatter: "事件日", position: "insideEndTop" },
      data: [{ xAxis: "0" }],
    };
    eventAdd(
      "声量与营销筛选",
      "全量与两级筛选对照。横轴为相对天数，项目无记录的日期留空。",
      ["相对天", "全量", "剔除已知", "严格"],
      t.map((r) => [r[0], ...r.slice(2, 5).map((n) => (r[1] ? n : null))]),
      cart(ds, [
        bar(
          "全量",
          t.map((r) => (r[1] ? r[2] : null)),
        ),
        line(
          "剔除已知",
          t.map((r) => (r[1] ? r[3] : null)),
        ),
        strict,
      ]),
    );
    let shares = t.map(([d, n, k, , , c]) =>
      [
        d,
        n ? (k / n) * 100 : null,
        n && event.control ? (c / n) * 100 : null,
      ].map((x) => (x === null ? null : round(x))),
    );
    eventAdd(
      "提及率对照",
      event.control
        ? "目标与「" +
            event.control +
            "」各自占当日已采记录的百分比，允许同时命中。"
        : "目标占当日已采记录的百分比。当前事件未设置对照词。",
      ["相对天", "目标 %", "对照 %"],
      shares,
      cart(ds, [
        line(
          "目标 %",
          shares.map((r) => r[1]),
        ),
        ...(event.control
          ? [
              line(
                "对照 %",
                shares.map((r) => r[2]),
              ),
            ]
          : []),
      ]),
    );
    if (b.some((r) => r[5] != null)) {
      let excess = 0,
        rows = b.map((r) => [
          r[0],
          r[3],
          r[4],
          r[5],
          r[5] == null ? null : round((excess += r[5])),
        ]);
      eventAdd(
        "累计异常声量",
        "偏差为当日全量减同星期预期。累计只计可估算日，缺采与历史不足留空。",
        ["相对天", "实际", "预期", "偏差", "累计"],
        rows,
        cart(
          b.map((r) => String(r[0])),
          [
            bar(
              "每日偏差",
              rows.map((r) => r[3]),
            ),
            line(
              "累计偏差",
              rows.map((r) => r[4]),
            ),
          ],
        ),
      );
    }
    if (data.flows.length) {
      let nodes = [...new Set(data.flows.flatMap((r) => r.slice(0, 2)))].map(
        (name) => ({ name }),
      );
      eventAdd(
        "来源筛选桑基图",
        "全窗口内目标提及去向。左侧为内容类型，右侧为互斥筛选结果。",
        ["内容", "分组", "数量"],
        data.flows,
        {
          series: [
            {
              type: "sankey",
              data: nodes,
              links: data.flows.map(([source, target, value]) => ({
                source,
                target,
                value,
              })),
              left: "15%",
              right: "20%",
              top: 32,
              bottom: 32,
              nodeWidth: 20,
              nodeGap: 24,
              draggable: false,
              lineStyle: { color: "gradient", opacity: 0.38 },
              label: { formatter: "{b}  {c}", fontSize: 14 },
            },
          ],
        },
      );
      const cats = ["正面", "中性", "负面", "未判"];
      eventAdd(
        "情感结构分解",
        "严格样本计数。未判单列，包含尚未完成复核或没有可用情感值的记录。",
        ["窗口", ...cats],
        data.sentiment.map((v, i) => [phase[i], ...v]),
        cart(
          phase,
          cats.map((name, i) => ({
            ...bar(
              name,
              data.sentiment.map((r) => r[i]),
            ),
            stack: "s",
          })),
          true,
        ),
      );
      const ch = data.channels.slice(0, 12);
      eventAdd(
        "平台前后比较",
        "按两期全量合计选择前 12 个平台，柱长仅统计严格口径提及。",
        ["平台", "前期", "后期"],
        ch.map((r) => [r[0], r[3], r[4]]),
        cart(
          ch.map((r) => r[0]),
          [
            bar(
              "前期",
              ch.map((r) => r[3]),
            ),
            bar(
              "后期",
              ch.map((r) => r[4]),
            ),
          ],
          true,
        ),
      );
      let sources = ch
        .filter((r) => r[4])
        .map((r) => [r[0], round((r[5] / r[4]) * 100), r[4] - r[3], r[4]]);
      if (sources.length)
        eventAdd(
          "平台机会气泡图",
          "横轴为后期评论占比 %，纵轴为严格声量增量，气泡面积近似表示后期声量。",
          ["平台", "评论占比 %", "增量", "后期"],
          sources,
          {
            grid,
            xAxis: { ...axis, min: 0, max: 100 },
            yAxis: axis,
            series: [
              {
                type: "scatter",
                data: sources.map(([name, ...value]) => ({ name, value })),
                label: { show: true, formatter: "{b}", position: "top" },
                symbolSize: (a) => Math.min(74, 10 + Math.sqrt(a[2]) * 4),
              },
            ],
          },
        );
    }
    if (data.rank.length) {
      let rows = data.rank
        .slice(0, 10)
        .map((r) => [
          r[0].startsWith("账号/") ? "账号 · " + r[0].slice(-6) : r[0],
          r[5],
          r[3],
          r[4],
        ])
        .reverse();
      eventAdd(
        "增长线索排行",
        "按严格口径增量排序，账号显示摘要末六位。作者数及平台覆盖见数据表。",
        ["线索", "增量", "作者", "平台"],
        rows,
        cart(
          rows.map((r) => r[0]),
          [
            {
              ...bar(
                "新增提及",
                rows.map((r) => r[1]),
              ),
              label: { show: true, position: "right" },
            },
          ],
          true,
        ),
      );
    }
    const phases = [t.slice(0, event.days), t.slice(event.days)].map((rr) =>
      rr
        .filter((r) => r[1])
        .map((r) => r[2])
        .sort((a, b) => a - b),
    );
    if (phases.every((x) => x.length >= 4)) {
      const box = phases.map((a) =>
        [0, 0.25, 0.5, 0.75, 1].map((q) => {
          let i = q * (a.length - 1),
            j = Math.floor(i);
          return round(a[j] + (a[Math.ceil(i)] - a[j]) * (i - j));
        }),
      );
      eventAdd(
        "日声量箱线图",
        "仅纳入有采样的日期。须线为最小和最大值，箱体为四分位范围。",
        ["时段", "最小", "Q1", "中位数", "Q3", "最大"],
        box.map((r, i) => [phase[i], ...r]),
        cart(phase, [
          {
            name: "每日全量提及",
            type: "boxplot",
            data: box,
            itemStyle: { color: "#bae7d6", borderColor: green },
          },
        ]),
      );
    }
  }
  const vals = [...$("numbers").querySelectorAll("input")].map(
    (v) => v.valueAsNumber,
  );
  const [fee, views, clicks, orders, price, m, refund, share] = vals;
  const mkt = (...args) => add("投放与预算", ...args);
  if (
    vals.every((x) => Number.isFinite(x) && x >= 0 && x <= 1e12) &&
    Math.max(m, refund, share) <= 100 &&
    views >= clicks &&
    clicks >= orders
  ) {
    const gross = price * orders,
      net = gross * (1 - refund / 100),
      profit = (net * m) / 100,
      inc = (profit * share) / 100;
    let funnel = [
      ["曝光", views],
      ["点击", clicks],
      ["支付", orders],
      ["预计留存订单", round(orders * (1 - refund / 100))],
    ];
    if (views)
      mkt(
        "转化漏斗",
        "投放试算 · 分阶段转化。宽度使用对数压缩以保留小体量阶段，标签为实际输入与估算值。",
        ["阶段", "数量", "阶段转化"],
        funnel.map(([s, v], i) => [
          s,
          v,
          i && funnel[i - 1][1] ? pct(v / funnel[i - 1][1]) : "—",
        ]),
        {
          tooltip: { show: false },
          series: [
            {
              type: "funnel",
              width: "82%",
              left: "9%",
              top: 18,
              bottom: 20,
              gap: 5,
              minSize: "20%",
              sort: "none",
              label: {
                position: "inside",
                formatter: "{b}",
                color: "#fff",
                fontSize: 14,
              },
              color: [green, "#247c86", "#4c699c", "#7253a7"],
              data: funnel.map(([s, v]) => ({
                name: s + "   " + fmt(v),
                value: Math.log1p(v),
              })),
            },
          ],
        },
      );
    let cls = ["销售额", "退款", "变动成本", "非增量", "投放费", "净贡献"],
      steps = [gross, net - gross, profit - net, inc - profit, -fee, inc - fee],
      running = 0;
    const wf = steps.map((n, i) => {
      let start = i === 5 ? 0 : running;
      running = start + n;
      return [i, round(start), round(running), round(n)];
    });
    mkt(
      "增量利润瀑布",
      "单位为元。销售额逐步扣除退款、变动成本、非增量贡献及投放费，末列为净额。",
      ["项目", "变动 / 末列净额", "余额"],
      wf.map(([i, a, b, n]) => [cls[i], n, b]),
      cart(cls, [
        {
          type: "custom",
          name: "贡献拆解",
          data: wf,
          encode: { x: 0, y: [1, 2] },
          renderItem: (p, a) => {
            let i = a.value(0),
              s = a.coord([i, a.value(1)]),
              e = a.coord([i, a.value(2)]),
              w = a.size([1, 0])[0] * 0.56;
            return {
              type: "group",
              children: [
                {
                  type: "rect",
                  shape: {
                    x: s[0] - w / 2,
                    y: Math.min(s[1], e[1]),
                    width: w,
                    height: Math.max(1, Math.abs(e[1] - s[1])),
                  },
                  style: {
                    fill: i === 5 ? violet : a.value(3) < 0 ? orange : green,
                  },
                },
                {
                  type: "text",
                  style: {
                    x: s[0],
                    y: Math.min(s[1], e[1]) - 8,
                    text: fmt(a.value(3)),
                    fill: "#2c4550",
                    align: "center",
                    verticalAlign: "bottom",
                  },
                },
              ],
            };
          },
        },
      ]),
    );
    const levels = [0, 20, 40, 60, 80, 100],
      rates = [0, 10, 20, 30, 40],
      cells = rates.flatMap((r, j) =>
        levels.map((s, i) => [
          i,
          j,
          round((((gross * m) / 100) * (1 - r / 100) * s) / 100 - fee),
        ]),
      );
    mkt(
      "投放敏感性热力图",
      "横轴为增量占比，纵轴为退款率。单元格为扣投放后的增量贡献净额，单位元。",
      ["增量占比 %", "退款率 %", "净贡献"],
      cells.map(([i, j, v]) => [levels[i], rates[j], v]),
      heat(
        levels.map((n) => n + "%"),
        rates.map((n) => n + "%"),
        cells,
        true,
      ),
    );
    let unit = (((price * (1 - refund / 100) * m) / 100) * share) / 100,
      max = Math.max(
        10,
        Math.ceil(orders * 1.5),
        unit ? Math.ceil((fee / unit) * 1.25) : 0,
      );
    let curve = Array.from({ length: 11 }, (_, i) =>
      Math.round((i * max) / 10),
    ).map((n) => [n, round(unit * n), fee]);
    mkt(
      "盈亏平衡曲线",
      "横轴为支付订单数，纵轴为元。" +
        (unit
          ? "按当前假设需 " + Math.ceil(fee / unit) + " 单覆盖投放费。"
          : "每单无增量贡献。"),
      ["支付订单", "增量贡献", "投放费"],
      curve,
      cart(
        curve.map((r) => String(r[0])),
        [
          line(
            "增量贡献",
            curve.map((r) => r[1]),
          ),
          line(
            "投放费",
            curve.map((r) => r[2]),
          ),
        ],
      ),
    );
  }
  const [a, k, b2, l, cac, pay, retain] = inputs;
  if (
    [a, k, b2, l].every(Number.isSafeInteger) &&
    a > 0 &&
    b2 > 0 &&
    k >= 0 &&
    l >= 0 &&
    k <= a &&
    l <= b2
  ) {
    const wilson = (n, x) => {
      let p = x / n,
        z = 1.96,
        d = 1 + (z * z) / n,
        mid = (p + (z * z) / (2 * n)) / d,
        h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
      return [p, mid - h, mid + h];
    };
    let ab = [wilson(a, k), wilson(b2, l)],
      diff = ab[1][0] - ab[0][0],
      low = diff - Math.hypot(ab[1][0] - ab[1][1], ab[0][2] - ab[0][0]),
      high = diff + Math.hypot(ab[1][2] - ab[1][0], ab[0][0] - ab[0][1]);
    let rows = ab.map((r, i) => [
      i ? "B" : "A",
      i ? b2 : a,
      i ? l : k,
      ...r.map((x) => round(x * 100)),
    ]);
    add(
      "实验与留存",
      "A/B 转化率区间",
      "独立随机分组假设。点为转化率，线为 Wilson 95% 区间。B − A 为 " +
        round(diff * 100) +
        " 个百分点，Newcombe 区间 [" +
        round(low * 100) +
        ", " +
        round(high * 100) +
        "]。",
      ["组别", "人数", "转化", "转化 %", "下限 %", "上限 %"],
      rows,
      {
        grid,
        xAxis: { ...axis, min: 0, axisLabel: { formatter: "{value}%" } },
        yAxis: { type: "category", data: ["A", "B"] },
        series: [
          {
            type: "custom",
            encode: { x: [1, 2, 3], y: 0 },
            data: rows.map((r, i) => [i, ...r.slice(3)]),
            renderItem: (p, api) => {
              const i = api.value(0),
                [x, y] = api.coord([api.value(1), i]),
                x1 = api.coord([api.value(2), i])[0],
                x2 = api.coord([api.value(3), i])[0],
                fill = i ? violet : green;
              return {
                type: "group",
                children: [
                  {
                    type: "line",
                    shape: { x1, y1: y, x2, y2: y },
                    style: { stroke: fill, lineWidth: 4 },
                  },
                  {
                    type: "circle",
                    shape: { cx: x, cy: y, r: 10 },
                    style: { fill, stroke: "white", lineWidth: 2 },
                  },
                  {
                    type: "text",
                    style: {
                      text: api.value(1) + "%",
                      x,
                      y: y - 36,
                      align: "center",
                      font: "bold 16px sans-serif",
                      fill,
                    },
                  },
                ],
              };
            },
          },
        ],
      },
    );
  }
  if (
    [cac, pay, retain].every((n) => Number.isFinite(n) && n >= 0 && n <= 1e9) &&
    retain <= 100
  ) {
    let sum = 0,
      rows = Array.from({ length: 12 }, (_, i) => {
        let v = pay * (retain / 100) ** i;
        sum += v;
        return [i + 1, round(v), round(sum), cac, round(sum - cac)];
      }),
      month = rows.find((r) => r[4] >= 0);
    add(
      "实验与留存",
      "复购与获客回本",
      "按月留存率固定、每活跃月等额贡献模拟。" +
        (month
          ? "预计第 " + month[0] + " 月覆盖获客成本。"
          : "12 个月内尚未回本。") +
        " 未折现，非真实队列。",
      ["月份", "当月贡献", "累计贡献", "CAC", "净额"],
      rows,
      cart(
        rows.map((r) => r[0] + "月"),
        [
          bar(
            "当月贡献",
            rows.map((r) => r[1]),
          ),
          line(
            "累计贡献",
            rows.map((r) => r[2]),
          ),
          line(
            "获客成本",
            rows.map((r) => r[3]),
          ),
        ],
      ),
    );
  }
  const settled = (data.events || []).filter((e) => e.outcome != null);
  if (settled.length) {
    let bins = Array.from({ length: 5 }, (_, i) =>
      settled.filter((e) => Math.min(4, Math.floor(e.prob * 5)) === i),
    )
      .filter((r) => r.length)
      .map((rr) => [
        ...["prob", "outcome"].map((k) =>
          round((100 * rr.reduce((n, r) => n + r[k], 0)) / rr.length),
        ),
        rr.length,
      ]);
    add(
      "实验与留存",
      "预测校准曲线",
      "项目已结算预测按 20 个百分点分组。横轴为平均预测概率，纵轴为实际发生率。小样本仅供参考。",
      ["平均预测 %", "发生率 %", "数量"],
      bins,
      {
        grid,
        xAxis: { ...axis, max: 100, min: 0 },
        yAxis: { ...axis, max: 100, min: 0 },
        series: [
          line("理想校准", [
            [0, 0],
            [100, 100],
          ]),
          {
            type: "scatter",
            data: bins,
            symbolSize: 18,
            label: {
              show: true,
              formatter: (p) => "n=" + p.value[2],
              position: "top",
            },
          },
        ],
      },
    );
  }
  return list;
}
function clearPlot() {
  chart?.dispose();
  chart = null;
}
function active() {
  return charts.find((c) => c.title === selected) || charts[0];
}
function gallery() {
  clearPlot();
  const project = $("sid").selectedOptions[0]?.text || "独立试算",
    e = data.events?.find((e) => e.id === data.eid);
  const key = JSON.stringify([project, data.eid]);
  if (key !== scope) {
    selected = "";
    scope = key;
  }
  snapshot =
    project +
    (e
      ? "  /  " +
        e.title +
        " · " +
        e.time.slice(0, 10) +
        " · " +
        e.brand +
        " ±" +
        e.days +
        " 天"
      : "");
  charts = buildPlots();
  $("plots").innerHTML = `<article id="lensPanel" class="lensPanel">
 <div class="row"><strong>研究图谱</strong><select id="lensScope" aria-label="图谱样本范围"><option>全部</option><option>主帖</option><option>评论</option></select>
 <label>后期起点 <input type="date" id="lensSplit"></label>
 <label>主题数 <input type="number" id="lensK" value="4" min="2" max="8" style="width:64px"></label>
 <label><input type="checkbox" id="lensMap"> UMAP 投影（首次较慢）</label>
 <button id="runLens" class="violet">分析分布与主题</button><select id="lensHistory" aria-label="历史图谱" hidden><option value="">历史图谱</option></select></div>
 <small id="lensStatus" role="status">全项目去重 · 排除公众号主帖 · 按发布日期切分，留空取日历中点。主题分析仅在本机运行。</small>
 </article><div class="workbench"><div style="min-width:0"><div class="plotFilters"><input id="findPlot" type="search" aria-label="搜索图表和营销工具" placeholder="搜索图表 · ROI / 增瀑"><select id="plotGroup" aria-label="按用途筛选"></select><small id="plotCount" role="status"></small></div><aside id="chartList"></aside></div><div style="min-width:0">
 <article><div class="row spread"><span class="eyebrow">CHART ATELIER　 /　${charts.length} 张可用图表</span><button onclick="go(3)">调整投放参数 ↗</button></div>
 <h2 id="chartTitle"></h2><label>幻灯片标题<input maxlength="62" id="slideHeadline"></label><small id="context"></small>
 <div id="viz" role="img"></div><p id="insight"></p>
 <details><summary>查看底表与计算结果</summary><div id="rawData"></div></details>
 <label>汇报结论 · 可编辑，添加到 Deck 时保留<input id="caption" maxlength="120"></label>
 <div class="row"><button id="pin" class="primary">＋ 加入 Deck</button><select id="pptMode" aria-label="散点和气泡图导出方式" hidden><option value="graphics">可编辑标注版</option><option value="xy">Excel 坐标图</option></select><button id="singlePpt">单图 PPTX</button><button id="png">高清 PNG</button><button id="svg">矢量 SVG</button><button id="wbChart">底表 Excel</button><button id="csv">底表 CSV</button></div>
 </article>
 <article><div class="row spread"><h2>报告组装</h2><button id="excelReport">Excel 报告</button><button id="assemble">组装报告</button><button id="ppt" class="violet">导出 PowerPoint</button></div>
 <small>按加入顺序生成，底表写入演讲者备注。点击 × 移除。按项目保存快照，复采不改变已加入的图。<b id="draftState" role="status"></b></small><div id="tray" class="row" aria-live="polite"></div></article>
 <article><h2>实验与留存 · 情景参数</h2><div id="assumptions" class="fields"></div><p>转化数不能超过人数。每人仅计一次。留存模型从首月开始计算。</p><button id="simulate">重新试算</button></article></div></div>`;
  surveyControls();
  const q = data.tracker?.summary;
  if (q) {
    const strip = document.createElement("div");
    strip.className = "quarterStrip";
    strip.innerHTML = `<div><small>最新样本季度 · ${q.months} / 3 月有样本</small><strong>${q.quarter}</strong></div>
      <div><small>去重主帖</small><strong>${fmt(q.total)} 篇</strong></div>
      <div title="本季与去年同季均需结束且各有三个月样本"><small>样本量同比</small><strong>${q.yoy == null ? "暂无可比数据" : (q.yoy > 0 ? "+" : "") + q.yoy + "%"}</strong></div>
      <div><small>互动字段覆盖 · ${q.measured} / ${q.total}</small><strong>${pct(q.measured / q.total)}</strong></div>`;
    $("plots").prepend(strip);
  }
  $("assumptions").innerHTML = [
    "A 组人数",
    "A 组转化",
    "B 组人数",
    "B 组转化",
    "获客成本 / 元",
    "每活跃月贡献 / 元",
    "月留存率 %",
  ]
    .map(
      (s, i) =>
        "<label>" +
        s +
        '<input type="number" min="0" step="' +
        (i < 4 ? "1" : "any") +
        '" max="' +
        (i === 6 ? 100 : 1e9) +
        '" required value="' +
        inputs[i] +
        '"></label>',
    )
    .join("");
  $("simulate").onclick = () => {
    const nodes = [...$("assumptions").querySelectorAll("input")],
      vals = nodes.map((x) => x.valueAsNumber);
    if (
      nodes.some((n) => !n.reportValidity()) ||
      !vals[0] ||
      !vals[2] ||
      vals[1] > vals[0] ||
      vals[3] > vals[2]
    ) {
      $("error").textContent = "请核对人数、转化数与留存率";
      return;
    }
    $("error").textContent = "";
    selected = vals.slice(0, 4).some((v, i) => v !== inputs[i])
      ? "A/B 转化率区间"
      : "复购与获客回本";
    inputs = vals;
    saveDraft();
    gallery();
    $("plots").scrollIntoView();
  };
  let last = "";
  if (!e && !data.tracker?.months.length)
    $("chartList").innerHTML =
      "<p>登记事件后可使用项目图表。当前为独立试算。</p>";
  for (const c of charts) {
    if (c.group !== last) {
      last = c.group;
      let h = document.createElement("h3");
      h.textContent = c.group;
      $("chartList").append(h);
    }
    let btn = document.createElement("button");
    btn.textContent = c.title;
    btn.onclick = () => {
      selected = c.title;
      drawPlot();
    };
    $("chartList").append(btn);
  }
  bindLens();
  const groups = [...new Set(charts.map((c) => c.group))];
  $("plotGroup").replaceChildren(
    new Option("全部图表与工具", ""),
    ...groups.map((g) => new Option(g, g)),
  );
  function filterPlots() {
    const buttons = [...$("chartList").querySelectorAll("button")];
    const matching = charts.filter((c, i) => {
      const ok =
        (!$("plotGroup").value || c.group === $("plotGroup").value) &&
        fuzzyTool(c.group + " " + c.title, $("findPlot").value);
      buttons[i].hidden = !ok;
      return ok;
    });
    $("chartList")
      .querySelectorAll("h3")
      .forEach(
        (h) => (h.hidden = !matching.some((c) => c.group === h.textContent)),
      );
    $("plotCount").textContent = matching.length
      ? matching.length + " 项 · 回车打开首项"
      : "无匹配，试试其他词或分类";
  }
  $("plotGroup").onchange = filterPlots;
  $("findPlot").oninput = filterPlots;
  $("findPlot").onkeydown = (e) => {
    if (e.key === "Enter")
      $("chartList").querySelector("button:not([hidden])")?.click();
  };
  filterPlots();
  $("excelReport").onclick = () =>
    openWorkbook({ project: draft?.project, pages: carton });
  $("assemble").onclick = async () => {
    await pendingSave;
    const current = draft;
    openAssembly(
      carton,
      async (pages) => {
        const result = await api("draft", {
          project: current.project,
          version: current.version,
          body: { pages, inputs },
        });
        current.version = result.version;
        current.dirty = false;
        current.status = "已保存 · v" + result.version;
        if (current === draft) {
          carton = pages;
          renderTray();
        }
      },
      {
        project: current.project,
        charts,
        tracker: data.tracker,
        source: $("sid").selectedOptions[0]?.text + " · 季度去重主帖",
        snapshot: chartSnapshot,
      },
    );
  };
  $("ppt").onclick = writePpt;
  renderTray();
  drawPlot();
}
function options(c, motion = false) {
  return {
    animation:
      motion && !matchMedia("(prefers-reduced-motion: reduce)").matches,
    animationDuration: 430,
    color: palette,
    backgroundColor: "#ffffff",
    textStyle: {
      fontSize: motion ? 12 : 16,
      fontFamily: "system-ui, sans-serif",
      color: "#27423f",
    },
    ...c.opt,
    tooltip: { ...c.opt.tooltip, renderMode: "richText", confine: true },
  };
}
function context(c) {
  if (c.group === lensGroup) return lensSource(data.lens);
  if (c.group === "季度追踪")
    return (
      $("sid").selectedOptions[0].text +
      " · 全项目去重主帖 · 排除公众号锚点及 " +
      data.tracker.missing +
      " 条无日期主帖"
    );
  if (c.group === "品牌问卷") {
    let ns = c.head
        .map((h, i) => (/ n$|基数/.test(h) ? i : -1))
        .filter((i) => i >= 0),
      bases = c.rows
        .flatMap((r) => ns.map((i) => r[i]))
        .filter((x) => x != null);
    return (
      surveyName +
      " · " +
      (c.title === "认知跨期追踪" ? "跨波次" : wave) +
      " · n=" +
      Math.min(...bases) +
      (Math.max(...bases) !== Math.min(...bases)
        ? "–" + Math.max(...bases)
        : "")
    );
  }
  if (c.group === "投放与预算") {
    const [a, b, d, f, g, h, i, j] = [
      ...$("numbers").querySelectorAll("input"),
    ].map((n) => n.value);
    return (
      "投放试算 · 费用 " +
      a +
      " 元 · 曝光 " +
      b +
      " · 点击 " +
      d +
      " · 订单 " +
      f +
      " · 客单 " +
      g +
      " · 毛利 " +
      h +
      "% · 退款 " +
      i +
      "% · 增量 " +
      j +
      "%"
    );
  }
  if (c.title.startsWith("复购"))
    return (
      "情景模拟 · CAC " +
      inputs[4] +
      " 元 · 月贡献 " +
      inputs[5] +
      " 元 · 月留存 " +
      inputs[6] +
      "%"
    );
  if (c.title.startsWith("A/B"))
    return (
      "实验试算 · A 组 " +
      inputs[1] +
      " / " +
      inputs[0] +
      " · B 组 " +
      inputs[3] +
      " / " +
      inputs[2]
    );
  if (c.title === "预测校准曲线")
    return $("sid").selectedOptions[0]?.text + " · 项目已结算记录";
  return snapshot;
}
function drawPlot() {
  const c = active();
  if (!c) return;
  clearPlot();
  selected = c.title;
  $("chartList")
    .querySelectorAll("button")
    .forEach((b) => b.classList.toggle("selected", b.textContent === c.title));
  $("chartTitle").textContent = $("slideHeadline").value = c.title;
  $("context").textContent = context(c);
  $("insight").textContent = $("caption").value = c.note;
  $("rawData").innerHTML = table(c.head, c.rows);
  $("viz").setAttribute("aria-label", c.title + "。" + c.note);
  chart = echarts.init($("viz"), null, { renderer: "svg" });
  chart.setOption(options(c, true));
  $("wbChart").onclick = () =>
    openWorkbook({
      pages: [
        {
          project: draft?.project,
          title: c.title,
          table: { columns: c.head, rows: c.rows },
        },
      ],
    });
  $("pptMode").hidden = !pptGraphics.xySpec(c.opt, c.head);
  $("pptMode").value = "graphics";
  const currentSlide = () => ({
    useXY: $("pptMode").value === "xy",
    ...chartSnapshot(c),
    title: $("slideHeadline").value.trim() || c.title,
    caption: $("caption").value,
  });
  $("singlePpt").onclick = async () => {
    try {
      await exportChartPages([currentSlide()], c.title + ".pptx");
    } catch (err) {
      $("error").textContent = "导出失败 · " + err.message;
    }
  };
  $("pin").onclick = () => {
    if (carton.length >= 32) {
      $("error").textContent = "每份 Deck 最多 32 页";
      return;
    }
    carton.push(currentSlide());
    saveDraft();
    renderTray();
    $("pin").textContent = "已加入 · " + carton.length + " 页";
  };
  $("pin").textContent = "＋ 加入 Deck";
  for (const type of ["svg", "png", "csv"])
    $(type).onclick = () => {
      let a = document.createElement("a");
      if (type === "csv") {
        const quote = (v) =>
          '"' +
          String(v ?? "")
            .replace(/"/g, '""')
            .replace(typeof v === "string" ? /^(?=\s*[=+@-])/ : /$^/, "'") +
          '"';
        let csv = [c.head, ...c.rows]
          .map((row) => row.map(quote).join(","))
          .join("\r\n");
        a.href = URL.createObjectURL(
          new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }),
        );
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      } else a.href = imageFor(c, type);
      a.download = c.title + "." + type;
      a.click();
    };
}
function chartSnapshot(c) {
  const native = delivery.nativeSpec(c.opt);
  const extra = {};
  const img = imageFor(c, "png", native ? null : extra);
  return {
    ...extra,
    xy: pptGraphics.xySpec(c.opt, c.head),
    defaultCaption: c.note,
    title: c.title,
    chartName: c.title,
    table: { columns: c.head, rows: c.rows },
    native,
    caption: c.note,
    source: context(c),
    notes: [c.head, ...c.rows]
      .map((row) => row.map((x) => x ?? "—").join(" | "))
      .join("\n"),
    img,
  };
}
function imageFor(c, type, extra) {
  const el = document.createElement("div");
  const out = echarts.init(el, null, {
    renderer: type === "svg" ? "svg" : "canvas",
    width: 1120,
    height: 448,
    devicePixelRatio: 2,
  });
  try {
    out.setOption(options(c));
    if (extra) extra.graphics = pptGraphics.capture(out);
    return out.getDataURL({ type, pixelRatio: 2, backgroundColor: "#fff" });
  } finally {
    out.dispose();
  }
}
window.addEventListener("resize", () => chart?.resize());
function renderTray() {
  $("draftState").textContent = draft?.status || "正在读取…";
  $("pin").disabled = !draft;
  $("assemble").disabled = !draft;
  $("ppt").disabled = !carton.length;
  $("tray").replaceChildren();
  carton.forEach((c, i) => {
    let chip = document.createElement("span"),
      x = document.createElement("button");
    chip.className = "reveal";
    chip.textContent = i + 1 + "　" + c.title;
    x.textContent = "×";
    x.setAttribute("aria-label", "移除" + c.title);
    x.onclick = () => {
      carton.splice(i, 1);
      saveDraft();
      renderTray();
      $("pin").textContent = "＋ 加入 Deck";
    };
    if (i) {
      const up = document.createElement("button");
      up.textContent = "↑";
      up.setAttribute("aria-label", "上移" + c.title);
      up.onclick = () => {
        carton.splice(i - 1, 0, ...carton.splice(i, 1));
        saveDraft();
        renderTray();
      };
      chip.append(up);
    }
    chip.append(x);
    $("tray").append(chip);
  });
}
function writePpt() {
  return exportChartPages(carton, "Studio-Insights.pptx");
}
function watchDesk() {
  const current = data.events?.find((e) => e.id === data.eid);
  const rulesKey = "watch-rule-" + data.eid + "-" + current?.created;
  let rule = [10, 30, 10];
  try {
    rule = JSON.parse(localStorage.getItem(rulesKey)) || rule;
  } catch {}
  $("signals").innerHTML =
    `<article><div class="row spread"><h2>事件窗口预警</h2><button id="recheck">刷新数据</button></div>
 <p>按当前活动逐日检查。停留在本页时每 15 分钟刷新，历史事件仅供回放。提醒只在工作台内显示。</p>
 <div id="limits" class="fields">${["严格声量至少 / 条", "已判负面率至少 / %", "负面率最少已判数"].map((label, i) => "<label>" + label + '<input type="number" required min="' + (i === 1 ? 0 : 1) + '" max="' + (i === 1 ? 100 : 1000000) + '" step="1" value="' + esc(rule[i]) + '"></label>').join("")}</div>
 <div id="alarms" aria-live="polite"></div></article><article><h2>采集来源构成</h2><p>当前窗口全量命中，按导入标记分组。可区分关键词、账号和具体页面。账号角色由数据提供方确认，不推断身份。</p>
 ${current ? table(["采集方式", "账号类型", "识别来源", "条数"], data.sources) : "请选择活动"}</article>`;
  $("recheck").onclick = () => load();
  const check = () => {
    if (!current) {
      $("alarms").textContent = "请先在事件复盘中登记活动";
      return;
    }
    let controls = [...document.querySelectorAll("#limits input")];
    if (!controls.every((n) => n.checkValidity())) {
      $("alarms").textContent = "请检查阈值";
      return;
    }
    const [min, pct, n] = controls.map((x) => x.valueAsNumber);
    try {
      localStorage.setItem(rulesKey, JSON.stringify([min, pct, n]));
    } catch {}
    let alerts = [],
      eligible = 0;
    for (const [day, p, mid, neg, u] of data.daily) {
      const total = p + mid + neg,
        all = total + u,
        flags = [];
      if (all >= min) flags.push("声量");
      if (total >= n) {
        eligible++;
        if ((100 * neg) / total >= pct) flags.push("负面率");
      }
      if (flags.length) {
        let date = new Date(current.time.slice(0, 10) + "T00:00:00Z");
        date.setUTCDate(date.getUTCDate() + day);
        alerts.push([
          date.toISOString().slice(0, 10),
          flags.join(" + "),
          all,
          total,
          neg,
          total ? round((100 * neg) / total) + "%" : "—",
        ]);
      }
    }
    $("alarms").innerHTML =
      "<p>触发 " +
      alerts.length +
      " 天 · " +
      eligible +
      " 天满足负面率计算门槛 · 未达门槛的日期无法判断风险</p>" +
      table(
        ["日期", "触发项", "严格声量", "已判", "负面", "负面率"],
        alerts.reverse(),
      );
  };
  $("limits").oninput = check;
  check();
}
setInterval(() => {
  if (tab === 7 && !document.hidden) load();
}, 900000);
function mediaDesk() {
  $("media").innerHTML =
    `<article><h2>图片与视频画面文字</h2><p>本机中英文 OCR。视频按时间等距抽帧，最多 12 帧。只读取画面中的可见文字，不转录音频。识别后请先核对原文。</p>
 <div class="fields"><label>选择图片或视频<input id="mediaFile" type="file" accept="image/*,video/*"></label><label>视频抽帧数<input id="frames" type="number" value="5" min="1" max="12" required></label><label>平台<input id="platformName" value="本地素材"></label></div>
 <div class="row" style="margin:16px 0"><button id="readMedia" class="primary">开始识别</button><button id="stopMedia" disabled>停止</button><button id="saveMedia" disabled>导出已核对的 JSONL</button><small id="mediaStatus" role="status"></small></div>
 <div id="mediaRows"></div></article>`;
  let worker,
    cancel = false;
  $("stopMedia").onclick = () => {
    cancel = true;
    $("mediaStatus").textContent = "当前帧完成后停止";
  };
  $("readMedia").onclick = async () => {
    const file = $("mediaFile").files[0];
    if (!file || !$("frames").reportValidity()) return;
    const video = file.type.startsWith("video/"),
      url = URL.createObjectURL(file),
      el = document.createElement(video ? "video" : "img"),
      say = (s) => ($("mediaStatus").textContent = s);
    const wait = (event) =>
      new Promise((resolve, reject) => {
        let id = setTimeout(() => reject(Error("媒体读取超时")), 15000);
        el["on" + event] = () => {
          clearTimeout(id);
          resolve();
        };
        el.onerror = () => {
          clearTimeout(id);
          reject(Error("请换用浏览器可播放的本地文件"));
        };
      });
    $("mediaRows").replaceChildren();
    $("readMedia").disabled = $("saveMedia").disabled = true;
    $("stopMedia").disabled = false;
    cancel = false;
    say("加载本地引擎…");
    const results = [];
    try {
      const ready = wait(video ? "loadeddata" : "load");
      el.muted = true;
      el.src = url;
      await ready;
      if (video && (!Number.isFinite(el.duration) || !el.duration))
        throw Error("无法确定视频时长");
      const w = video ? el.videoWidth : el.naturalWidth,
        h = video ? el.videoHeight : el.naturalHeight,
        scale = Math.min(video ? 1 : 2, 1600 / Math.max(w, h));
      const count = video ? +$("frames").value : 1;
      if (!window.Tesseract)
        await new Promise((ok, bad) => {
          let s = document.createElement("script");
          s.onload = ok;
          s.onerror = () => bad(Error("本地 OCR 组件缺失"));
          s.src = "/ocr/tesseract.min.js";
          document.head.append(s);
        });
      const root = location.origin + "/ocr/";
      worker = await Tesseract.createWorker(["chi_sim", "eng"], 1, {
        workerPath: root + "worker.min.js",
        workerBlobURL: false,
        corePath: root + "tesseract-core-lstm.wasm.js",
        langPath: root,
        cacheMethod: "none",
      });
      await worker.setParameters({ tessedit_pageseg_mode: "11" });
      for (let i = 0; i < count && !cancel; i++) {
        const time = video ? (el.duration * (i + 0.5)) / count : 0;
        if (video) {
          let seek = wait("seeked");
          el.currentTime = time;
          await seek;
        }
        say("识别中 " + (i + 1) + " / " + count);
        let canvas = document.createElement("canvas");
        canvas.width = w * scale;
        canvas.height = h * scale;
        let ctx = canvas.getContext("2d");
        ctx.fillStyle = "white";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(el, 0, 0, canvas.width, canvas.height);
        let out = await worker.recognize(canvas);
        let label = document.createElement("label"),
          area = document.createElement("textarea");
        label.textContent =
          (video ? time.toFixed(2) + " 秒" : "图片") +
          " · 引擎置信分 " +
          out.data.confidence;
        area.rows = 4;
        area.style = "display:block;width:100%;padding:12px;font:inherit";
        area.value = out.data.text
          .trim()
          .replace(/(?<=\p{Script=Han})[ \t]+(?=\p{Script=Han})/gu, "");
        canvas.style = "width:100%;max-height:240px;object-fit:contain";
        let card = document.createElement("article");
        card.className = "grid";
        label.append(area);
        card.append(canvas, label);
        $("mediaRows").append(card);
        results.push({ seconds: time, area });
      }
      say(cancel ? "已停止" : "请核对后导出，视频多帧合并成一条记录。");
    } catch (e) {
      say(e.message);
    } finally {
      if (worker) await worker.terminate();
      worker = null;
      URL.revokeObjectURL(url);
      $("readMedia").disabled = false;
      $("stopMedia").disabled = true;
      $("saveMedia").disabled = !results.length;
    }
    const id = crypto.randomUUID();
    $("saveMedia").onclick = () => {
      const frames = results.map((r) => ({
          seconds: r.seconds,
          text: r.area.value.trim(),
        })),
        content = [...new Set(frames.map((r) => r.text).filter(Boolean))].join(
          "\n",
        );
      if (!content) {
        say("没有有效文字，请手动校对");
        return;
      }
      const rec = {
        source: $("platformName").value.trim() || "本地素材",
        external_id: id,
        content,
        ocr_type: video ? "视频画面" : "图片文字",
        frames,
      };
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(rec) + "\n"]));
      a.download = "media.jsonl";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
  };
}

let draft,
  pendingSave = Promise.resolve();
async function restoreDraft(project, seq) {
  if (draft?.project === project) return;
  await pendingSave;
  if (seq !== request) return;
  if (
    draft?.dirty &&
    !confirm("当前项目的 Deck 未保存。切换会丢失本次改动，仍要切换吗？")
  )
    throw Error("已保留当前项目。可先导出 PPT 备份，再刷新或切换项目。");
  const token = draft?.saveToken;
  const d = await api("draft", { project });
  if (seq !== request) return;
  if (token !== draft?.saveToken)
    throw Error("切换期间 Deck 有新改动，请确认保存状态后再切换。");
  draft = {
    project,
    version: d.version,
    status: d.version ? "已恢复 · v" + d.version : "尚未保存",
  };
  carton = d.body?.pages || [];
  inputs = d.body?.inputs || [1000, 80, 1000, 100, 180, 70, 70];
}
window.addEventListener("beforeunload", (event) => {
  if (!draft?.dirty) return;
  event.preventDefault();
  event.returnValue = true;
});
function saveDraft() {
  const current = draft,
    body = { pages: [...carton], inputs };
  current.dirty = true;
  const token = (current.saveToken = Symbol());
  current.status = "保存中…";
  pendingSave = pendingSave.then(async () => {
    try {
      const r = await api("draft", {
        project: current.project,
        version: current.version,
        body,
      });
      current.version = r.version;
      if (current.saveToken !== token) return;
      current.dirty = false;
      current.status = "已保存 · v" + r.version;
    } catch (e) {
      if (current.saveToken !== token) return;
      current.status = "未保存 · " + e.message;
    }
    if (current === draft && $("draftState"))
      $("draftState").textContent = current.status;
  });
}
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
