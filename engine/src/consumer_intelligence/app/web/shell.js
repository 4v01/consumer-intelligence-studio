// One icon set for both views. Labels remain text for keyboard and screen readers.
const paths = {
  home: "M3 10 12 3l9 7v11h-7v-7h-4v7H3Z",
  folder:
    "M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1ZM3 11h18",
  db: "M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
  radar: "M21 12a9 9 0 1 1-9-9m0 4a5 5 0 1 0 5 5m-5 0 9-9m-1 4V4h-3",
  chart: "M3 3v18h18M7 16l4-5 4 2 6-8M17 5h4v4",
  game: "M4 17c-3-2 0-12 3-12h10c3 0 6 10 3 12-1 1-2 1-5-2H9c-3 3-4 3-5 2ZM6 10h4M8 8v4m7-1h.1M17 9h.1",
  lens: "M4 8V4h4m8 0h4v4m0 8v4h-4m-8 0H4v-4m0-4h16",
  timer: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 7v5l3 2",
  panel: "M3 4h18v13H3zM8 21l4-4 4 4M8 13v-2m4 2V8m4 5V9",
  check: "M4 5h16v15H4ZM8 12l3 3 5-6",
  star: "M12 2l3 7 7 3-7 3-3 7-3-7-7-3 7-3Z",
  bell: "M5 11q0-7 7-7t7 7v3l2 3H3l2-3ZM10 20q2 2 4 0",
  coin: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM9 8l3 4 3-4m-6 5h6m-6 3h6m-3-4v6",
  arrow: "M5 19 19 5M6 5h13v13",
};
const icon = (k) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  paths[k] +
  '"/></svg>';
const homeLinks = [
  ["home", "工作台", "/"],
  ["folder", "研究项目", "/#projects"],
  ["db", "数据仓库", "/#warehouse"],
  ["radar", "来源中心", "/#sources"],
];
const labLinks = [
  ["chart", "活动研究 · MKT", "/lab"],
  ["panel", "图表与报告", "/lab#charts"],
  ["timer", "后台采集", "/lab#jobs"],
  ["lens", "媒体 OCR", "/lab#media"],
  ["bell", "预警与来源", "/lab#signals"],
  ["game", "星愿预测局", "/lab#game"],
];
function shell(lab) {
  const rail = document.createElement("aside");
  rail.className = "rail";
  document.body.classList.add(lab ? "studioLab" : "studioHome");
  const link = ([k, name, href]) =>
    '<a href="' + href + '">' + icon(k) + "<span>" + name + "</span></a>";
  rail.innerHTML = `<a href="/" class="wordmark"><svg width="35" height="35" viewBox="0 0 40 40" aria-hidden="true"><path fill="#6649df" d="M2 20 20 2l9 9L11 29Z"/><path fill="#ff866d" d="m11 29 9-9 9 9-9 9Z"/><path fill="#a396ff" d="m22 18 9-9 7 11-7 7Z"/></svg>Studio</a>
 <div class="railScroll"><div class="railLabel">工作空间</div><div id="primaryNav"></div><div class="railLabel">分析与交付</div><div id="labNav"></div></div>
 <div class="identity"><i>S</i><div>Studio<small>本地工作空间</small></div></div>`;
  const star = document.createElement("button");
  star.className = "petiteEtoile";
  star.setAttribute("aria-label", "今日塔罗");
  star.title = "Une petite étoile";
  star.textContent = "✧";
  star.onclick = async () => {
    star.disabled = true;
    try {
      const { draw } = await import("/atelier/draw.js");
      await draw();
    } catch {
      alert("星星暂时没亮起来，请检查本地工作台是否还在运行。");
    } finally {
      star.disabled = false;
    }
  };
  rail.append(star);
  document.body.prepend(rail);
  installJump(rail, lab);
  themeControl(rail);
  const menu = document.createElement("button");
  menu.className = "switchNav";
  menu.textContent = "全部功能";
  menu.setAttribute("aria-expanded", "false");
  menu.onclick = () => {
    const expanded = rail.classList.toggle("expanded");
    menu.setAttribute("aria-expanded", String(expanded));
    menu.textContent = expanded ? "收起" : "全部功能";
  };
  rail.prepend(menu);
  rail.querySelector(".railScroll").addEventListener("click", (event) => {
    if (event.target.closest("button,a") && rail.classList.contains("expanded"))
      menu.click();
  });
  const nav = document.querySelector("nav");
  const primary = rail.querySelector("#primaryNav"),
    analytics = rail.querySelector("#labNav");
  if (lab) primary.innerHTML = homeLinks.map(link).join("");
  else analytics.innerHTML = labLinks.map(link).join("");
  (lab ? analytics : primary).append(nav);
  const keys = lab
    ? [
        "chart",
        "check",
        "star",
        "coin",
        "timer",
        "panel",
        "game",
        "bell",
        "lens",
      ]
    : homeLinks.map((x) => x[0]);
  nav.querySelectorAll("button").forEach((b, i) => {
    b.insertAdjacentHTML("afterbegin", icon(keys[i]));
  });
}

function installJump(rail, lab) {
  const trigger = document.createElement("button"),
    panel = document.createElement("dialog");
  trigger.className = "quickJump";
  trigger.innerHTML = icon("lens") + " 快速跳转 <kbd>⌘ K</kbd>";
  rail.querySelector(".railScroll").before(trigger);
  panel.className = "jumpBox";
  panel.setAttribute("aria-label", "快速跳转");
  panel.innerHTML =
    '<div><input type="search" placeholder="搜索功能，例如 季报、采集、OCR" aria-label="搜索功能"><button>关闭</button></div><section></section><small>↑ ↓ 选择　↵ 前往　Esc 退出</small>';
  const query = panel.querySelector("input"),
    list = panel.querySelector("section");
  const links = [
    ...homeLinks,
    ...labLinks,
    ["check", "来源复核", "/lab#review"],
    ["coin", "投放试算", "/lab#calc"],
    ["star", "预期记录", "/lab#forecast"],
    ["db", "高赞变化 · 评论风向 · 项目体检", "/#warehouse", "thread"],
    ["db", "SQL 快查", "/#warehouse", "sql"],
    ["db", "评论搜索 · 营销分析", "/#warehouse", "insight"],
    ["db", "关联探索与经营风险", "/#warehouse", "network"],
    ...[
      "转化漏斗",
      "增量利润瀑布",
      "投放敏感性热力图",
      "盈亏平衡曲线",
      "A/B 转化率区间",
      "复购与获客回本",
    ].map((t) => ["chart", t, "/lab#charts", t]),
  ];
  let pos = 0;
  function filter() {
    pos = 0;
    list.replaceChildren();
    const extra =
      lab && query.value.trim() && typeof charts !== "undefined"
        ? charts
            .filter((c) => !links.some((r) => r[1] === c.title))
            .map((c) => ["panel", c.title, "/lab#charts", c.title])
        : [];
    for (const [k, title, url, action] of [...links, ...extra]) {
      const alias =
        {
          panel: "季度追踪 季报 PPT 同比",
          timer: "定时任务 增量复采 数据质量",
          radar: "平台",
          lens: "图片 视频",
        }[k] || "";
      if (!fuzzyTool(title + " " + alias, query.value)) continue;
      const b = document.createElement("button");
      b.innerHTML = icon(k);
      b.append(title);
      b.insertAdjacentHTML("beforeend", "<span>↗</span>");
      b.onclick = () => {
        panel.close();
        if (action) {
          if (lab !== url.startsWith("/lab")) {
            sessionStorage.studioAction = action;
            location.href = url;
          } else runTool(action, lab);
          return;
        }
        const hash = url.split("#")[1] || "";
        if (lab !== url.startsWith("/lab")) location.href = url;
        else if (lab)
          go(
            [
              "",
              "review",
              "forecast",
              "calc",
              "jobs",
              "charts",
              "game",
              "signals",
              "media",
            ].indexOf(hash),
          );
        else view(homeLinks.findIndex((r) => r[2] === url));
      };
      list.append(b);
    }
    if (!list.children.length) list.textContent = "没有匹配的功能";
    list.firstElementChild?.classList.add("chosen");
  }
  panel.querySelector("button").onclick = () => panel.close();
  query.oninput = filter;
  panel.onclose = () => {
    if (!panel.open) {
      panel.remove();
      list.replaceChildren();
    }
  };
  trigger.onclick = () => {
    document.body.append(panel);
    query.value = "";
    filter();
    panel.showModal();
    query.focus();
  };
  document.addEventListener("keydown", (e) => {
    if (document.querySelector(".clair[open]")) return;
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      panel.open ? panel.close() : trigger.click();
    }
  });
  query.onkeydown = (e) => {
    const n = list.children.length;
    if (!n) return;
    if (e.key === "Enter") {
      e.preventDefault();
      list.children[pos].click();
    }
    if (["ArrowDown", "ArrowUp"].includes(e.key)) {
      e.preventDefault();
      list.children[pos].classList.remove("chosen");
      pos = (pos + (e.key === "ArrowDown" ? 1 : -1) + n) % n;
      list.children[pos].classList.add("chosen");
      list.children[pos].scrollIntoView({ block: "nearest" });
    }
  };
}
function fuzzyTool(text, q) {
  const clean = (s) =>
    s
      .normalize("NFKC")
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]/gu, "");
  const hints = [
    ["利润", "ROI 投资回报"],
    ["回本", "LTV CAC 留存"],
    ["盈亏", "break even"],
    ["敏感", "热力 sensitivity"],
    ["同比", "YoY"],
    ["份额", "SOV"],
    ["风向", "情感 高赞 复采"],
    ["转化率", "AB test 实验"],
    ["体检", "去重 异常 血缘"],
    ["声量", "buzz"],
    ["互动", "engagement"],
  ];
  const target = clean(
    text +
      " " +
      hints
        .filter(([k]) => text.includes(k))
        .map((r) => r[1])
        .join(" "),
  );
  return q
    .trim()
    .split(/\s+/)
    .every((word) => {
      let i = 0;
      for (const c of clean(word)) {
        i = target.indexOf(c, i) + 1;
        if (!i) return false;
      }
      return true;
    });
}
function runTool(action, lab) {
  if (lab) {
    go(5);
    if (charts.some((c) => c.title === action)) {
      selected = action;
      drawPlot();
    } else $("error").textContent = "请先补齐试算参数";
  } else {
    view(2);
    $("advanced").open = true;
    tool(action);
    $("advanced").scrollIntoView();
  }
}
function resumeTool(lab) {
  const a = sessionStorage.studioAction;
  if (!a) return;
  sessionStorage.removeItem("studioAction");
  if (lab || ["thread", "network", "sql", "insight"].includes(a))
    runTool(a, lab);
}

const reportStyles = [
  { label: "自由编排", color: "197761", parts: [] },
  {
    label: "Bain 参考 · 品类策略",
    color: "A33243",
    tint: "FCF1F1",
    lead: true,
    parts: [
      [
        "市场概览",
        /总览|规模|趋势|声量|月度/,
        "本期最值得管理层关注的变化是什么？",
      ],
      [
        "品类与渠道",
        /平台|品类|区域|份额|排名|排行/,
        "哪些渠道或品类贡献了差异？",
      ],
      ["消费信号", /情感|需求|评论|口碑|净值/, "哪些消费诉求值得跟进？"],
    ],
  },
  {
    label: "BCG 参考 · 增长诊断",
    color: "007B62",
    parts: [
      ["市场规模", /规模|总览|月度|份额/, "市场基数和观察窗口是什么？"],
      [
        "增长来源",
        /同比|环比|增速|贡献|变化|事件/,
        "增长来自哪些分组？有没有低基数效应？",
      ],
      [
        "机会优先级",
        /机会|矩阵|气泡|潜力|优先/,
        "规模与增速同时支持哪些机会？",
      ],
    ],
  },
  {
    label: "McKinsey 参考 · 分群研究",
    color: "1646A2",
    tint: "EAF1FF",
    footnote: true,
    parts: [
      ["研究口径", /样本|质量|缺失|覆盖|偏差/, "样本如何选取？有哪些局限？"],
      [
        "分组对比",
        /对比|分组|分布|渠道|平台|结构|队列/,
        "各组的分母和时间窗可比吗？",
      ],
      [
        "行为与影响",
        /评论|情感|需求|事件|转化|互动/,
        "哪些证据支持判断？还有哪些解释？",
      ],
    ],
  },
];
function reportStyle(page) {
  return reportStyles.find((s) => s.label === page?.layout) || reportStyles[0];
}

async function exportChartPages(pages, fileName) {
  const deck = new PptxGenJS();
  deck.layout = "LAYOUT_WIDE";
  deck.author = "Consumer Intelligence Studio";
  const { refs, warnings } = delivery.review(pages),
    master = delivery.master(deck, pages[0]),
    t = delivery.theme(pages[0]);
  pages.forEach((c, i) => {
    const slide = deck.addSlide(master);
    const style = { ...reportStyle(c) };
    if (master) Object.assign(style, { color: t.colors[0], tint: t.tint });
    slide.addNotes(
      [
        c.notes,
        ...refs[i].map((j) => "依据 p." + j + " · " + pages[j - 1].title),
        ...warnings.filter((w) => w.startsWith("第 " + (i + 1) + " 页")),
      ].join("\n"),
    );
    if (!master && style.parts.length)
      slide.addShape(deck.ShapeType.rect, {
        x: 0,
        y: 0,
        w: 13.333,
        h: 0.07,
        fill: { color: style.color },
        line: { transparency: 100 },
      });
    function text(value, x, y, w, h, size, color, bold = false) {
      slide.addText(String(value), {
        x,
        y,
        w,
        h,
        fontFace: "PingFang SC",
        fontSize: size,
        bold,
        color,
        margin: 0,
        fit: "shrink",
        breakLine: false,
      });
    }
    text(
      (c.chapter || "STUDIO     /     INSIGHTS") +
        "     /     " +
        String(i + 1).padStart(2, "0") +
        (refs[i].length
          ? "      /      依据  " + refs[i].map((j) => "P" + j).join(" · ")
          : ""),
      0.65,
      0.2,
      8.3,
      0.28,
      11,
      style.color,
      true,
    );
    text(c.title, 0.65, 0.53, 12, 0.52, 25, t.ink || "163B35", true);
    text(c.source, 0.65, style.footnote ? 6.94 : 1.07, 12, 0.34, 11, "49605F");
    const top = style.lead ? 2.45 : style.footnote ? 1.18 : 1.48;
    if (c.kind) briefing.ppt(c, slide, deck, top);
    else if (c.matrix && !c.asImage) pptGraphics.matrix(slide, c.table, top, t);
    else if (c.xy && !c.asImage && (c.useXY || !c.graphics))
      pptGraphics.xyChart(slide, deck, c.xy, top, t);
    else if (c.graphics && !c.asImage) {
      if (c.underlay)
        slide.addImage({
          data: c.underlay,
          x: 0.66,
          y: top,
          w: 12,
          h: 4.8,
          altText: "词云底色与剪影",
        });
      pptGraphics.draw(slide, deck, c.graphics, top);
    } else if (c.native && !c.asImage) delivery.chart(slide, deck, c, top, t);
    else
      slide.addImage({
        data: c.img,
        x: 0.66,
        y: top,
        w: 12,
        h: 4.8,
        altText: c.title,
      });
    slide.addShape(deck.ShapeType.roundRect, {
      x: 0.6,
      y: style.lead ? 1.48 : style.footnote ? 6 : 6.35,
      w: 12.1,
      h: 0.91,
      fill: { color: style.tint || "E9F6F0" },
      line: { transparency: 100 },
      radius: 0.12,
    });
    text(
      c.xy &&
        !c.asImage &&
        (c.useXY || !c.graphics) &&
        c.caption === c.defaultCaption
        ? c.caption.replace(/虚线为[^。]*。/g, "")
        : c.caption,
      0.86,
      style.lead ? 1.52 : style.footnote ? 6.04 : 6.39,
      11.55,
      0.82,
      14,
      style.tint ? style.color : "174A3F",
      true,
    );
  });
  await delivery.write(deck, fileName, pages);
}

// Work on a private copy until the server accepts the draft version.
function openAssembly(pages, save, library = {}) {
  library.fresh = new Set();
  const box = document.createElement("dialog");
  box.className = "assembly";
  box.setAttribute("aria-label", "组装报告");
  box.innerHTML = `<header><strong>组装报告</strong><small></small><select id="asmTheme" aria-label="品牌母版"><option value="studio">Studio · 默认</option><option value="rose">玫瑰金 · SOINLOVE</option><option value="jade">墨绿金 · SOINLOVE</option></select><input id="asmBrand" maxlength="32" aria-label="母版品牌名称" placeholder="SOINLOVE"><button id="asmClose">关闭</button></header>
 <div class="asmTools"><select aria-label="报告模板" id="asmStyle"></select><button id="asmApply">套用并排序</button><small id="asmPlan"></small><button id="asmCharts">＋ 插入图表</button><button id="asmToolEdit">编辑工具页</button></div>
 <div class="researchBar"><div><input id="asmQuestion" aria-label="研究问题" maxlength="150" placeholder="研究问题 · 例如 本季声量增长由哪些平台驱动？"><button id="asmBuild">自动编排</button><select id="asmFormat" aria-label="新增页面母版"></select><button id="asmInsert">插入页</button></div><details id="asmAdvice"><summary></summary><div></div></details></div>
 <details id="asmStory"><summary></summary><div></div></details>
 <section><nav aria-label="报告页"></nav><div class="asmPage">
 <div class="asmTools"><select id="asmPart" aria-label="当前章节"></select><small id="asmHint"></small></div>
 <div id="asmMeta"><b></b><span></span><button id="asmNative"></button><button id="asmXY"></button><button id="asmSuggest">套用结论标题</button></div>
 <input aria-label="页标题" id="asmTitle" placeholder="填写页标题"><small id="asmSource"></small>
 <img alt="图表快照"><div id="asmFields"></div><textarea aria-label="结论" rows="3" placeholder="写下这一页的核心结论"></textarea>
 <div><button id="asmUp">上移</button> <button id="asmDown">下移</button> <button id="asmCopy">复制页</button> <button id="asmDelete">移除</button> <button id="asmUndo">撤销操作</button></div>
 </div></section><footer><small role="status">草稿仅在保存后更新，PPT 备注含原始研究信息</small><button id="asmExcel">Excel 与选列</button><button id="asmExport">导出 PPT</button><button id="asmSave">保存到项目</button></footer>`;
  document.body.append(box);
  const q = (s) => box.querySelector(s),
    nav = q("nav"),
    title = q("#asmTitle"),
    caption = q("textarea"),
    status = q("footer small");
  let list = pages.map(delivery.identify),
    at = Math.max(0, pages.length - 1),
    busy = false,
    dirty = false;
  const theme = q("#asmTheme"),
    brand = q("#asmBrand");
  theme.value = list[0]?.theme || "studio";
  brand.value = list[0]?.brand || "";
  function applyBrand(p) {
    p.theme = theme.value;
    p.brand = brand.value.trim();
    if (p.kind) p.img = briefing.thumbnail(p);
    return p;
  }
  theme.onchange = () => {
    if (!validFields()) {
      theme.value = list[0]?.theme || "studio";
      return;
    }
    edit(() => list.forEach(applyBrand));
  };
  brand.oninput = () => {
    list.forEach((p) => (p.brand = brand.value.trim()));
    q("#asmMeta b").textContent = delivery.brand(list[at]);
    changed();
  };
  q("#asmXY").onclick = () =>
    edit(() => {
      list[at].useXY = !list[at].useXY;
      list[at].asImage = false;
    });
  q("#asmNative").onclick = () =>
    edit(() => (list[at].asImage = !list[at].asImage));
  q("#asmSuggest").onclick = () =>
    edit(() => (list[at].title = delivery.headline(list[at])));
  function story() {
    const p = list[at],
      t = delivery.theme({ theme: theme.value }),
      report = delivery.review(list),
      d = q("#asmStory");
    brand.hidden = theme.value === "studio";
    box.style.setProperty("--ink", "#" + t.colors[0]);
    box.style.setProperty("--paper", "#" + (t.tint || "edf5f2"));
    d.querySelector("summary").textContent =
      "跨页核对 · " +
      (report.warnings.length
        ? report.warnings.length + " 项待核对"
        : "未见结构问题") +
      (report.refs[at]?.length
        ? "　 /　 本页依据 " + report.refs[at].map((i) => "P" + i).join("、")
        : "");
    const content = d.querySelector("div");
    content.replaceChildren();
    const msg = document.createElement("p");
    msg.textContent =
      report.warnings.join("　 ·　 ") ||
      "请选择支撑当前结论的图页，调整顺序后页码自动更新。";
    content.append(msg);
    list.forEach((other, i) => {
      if (i === at) return;
      const label = document.createElement("label"),
        check = document.createElement("input");
      check.type = "checkbox";
      check.checked = p.links?.includes(other.uid) || false;
      check.onchange = () =>
        edit(() => {
          p.links = list
            .filter((x) =>
              x === other ? check.checked : p.links?.includes(x.uid),
            )
            .map((x) => x.uid);
        });
      label.append(check, " P" + (i + 1) + " · " + other.title);
      content.append(label);
    });
    if (p?.links?.some((id) => !list.some((x) => x.uid === id))) {
      const b = document.createElement("button");
      b.textContent = "清理本页失效引用";
      b.onclick = () =>
        edit(
          () =>
            (p.links = p.links.filter((id) => list.some((x) => x.uid === id))),
        );
      content.append(b);
    }
    const meta = q("#asmMeta");
    meta.hidden = !p;
    if (!p) return;
    meta.querySelector("b").textContent = delivery.brand(p);
    const xy = p.xy && (p.useXY || !p.graphics);
    meta.querySelector("span").textContent = p.kind
      ? "可编辑形状"
      : p.asImage
        ? "图表快照"
        : p.matrix
          ? "原生可编辑表格"
          : p.native || xy
            ? "原生图表 · 含 Excel"
            : p.graphics
              ? "可编辑图形与文字"
              : "图表快照";
    q("#asmNative").hidden = !(p.native || p.graphics || p.xy || p.matrix);
    q("#asmNative").textContent = p.asImage ? "恢复可编辑版" : "保留原图";
    q("#asmXY").hidden = !(p.xy && p.graphics);
    q("#asmXY").textContent = xy ? "恢复标注版" : "改用 Excel 坐标图";
    q("#asmXY").title = "坐标图保留数值，均线等标注请使用图形版";
    const h = delivery.headline(p);
    q("#asmSuggest").disabled = !h || h === p.title;
    q("#asmSuggest").title = h || "当前页没有足够的结构化数据";
  }
  const question = q("#asmQuestion"),
    format = q("#asmFormat"),
    advice = q("#asmAdvice");
  question.value = pages.find((p) => p.question)?.question || "";
  for (const [key, [label]] of Object.entries(briefing.formats))
    format.add(new Option(label, key));
  function advise() {
    const r = briefing.recommend(question.value, list, library);
    advice.querySelector("summary").textContent =
      r.topic +
      "  ·  " +
      r.matches.map((m) => m.chapter).join(" → ") +
      "  ·  " +
      (r.gaps.length
        ? "待核对 " + r.gaps.length + " 项"
        : "已匹配图表，需核对口径");
    const el = advice.querySelector("div");
    el.replaceChildren();
    for (const m of r.matches) {
      const row = document.createElement("div");
      row.textContent = [
        m.pinned ? "已选" : m.plot ? "可加入" : "缺图",
        m.name,
        m.method,
      ].join("  ·  ");
      el.append(row);
    }
    if (r.gaps.length) el.append("待补或核对 · " + r.gaps.join("、"));
  }
  question.oninput = () => {
    advise();
    advice.open = true;
  };
  q("#asmBuild").onclick = () => {
    if (!validFields()) return;
    if (!question.value.trim()) {
      question.focus();
      status.textContent = "请先填写研究问题";
      return;
    }
    if (
      list.some((p) => p.generated) &&
      !confirm(
        "重新编排将替换上次自动生成的文字页和归因页。保留已选图表和手动插入页，继续吗？",
      )
    )
      return;
    try {
      const next = delivery
        .connect(briefing.arrange(question.value.trim(), list, library))
        .map(applyBrand);
      for (const p of next) p.layout = reportStyles[picker.selectedIndex].label;
      edit(() => {
        list = next;
        at = 0;
        advice.open = false;
      });
    } catch (e) {
      status.textContent = e.message;
    }
  };
  function launchTool(page = null, tool = "") {
    if (!validFields()) return;
    openMarketing({
      library,
      pages: list,
      theme: theme.value,
      page,
      tool,
      commit: (result) => {
        edit(() => {
          if (page) {
            list[at] = applyBrand({
              ...page,
              ...result,
              caption:
                page.caption === page.autoCaption
                  ? result.caption
                  : page.caption,
            });
          } else {
            if (list.length) at++;
            list.splice(at, 0, applyBrand(delivery.identify(result)));
          }
        });
      },
    });
  }
  q("#asmCharts").onclick = () => launchTool();
  q("#asmToolEdit").onclick = () => launchTool(list[at], list[at].tool);
  q("#asmInsert").onclick = () =>
    edit(() => {
      const kind = format.value;
      const current = list[at],
        other = list[at + 1] || list[at - 1];
      const water = kind === "bridge" && briefing.bridge(library.tracker);
      const fields = {
        summary: [current?.caption || "", current?.source || "", ""],
        action: ["", "", ""],
        compare: [current?.caption || "", other?.caption || ""],
        evidence: [current?.caption || "", current?.source || "", ""],
        bridge: [water?.fields || "期初 0\n变动 0"],
      }[kind];
      const p = briefing.page(
        kind,
        fields,
        water
          ? library.source
          : kind === "bridge"
            ? "手工输入 · 请填入同口径数据"
            : kind === "compare"
              ? [current?.source, other?.source].filter(Boolean).join(" / ")
              : current?.source || "手工填写",
        water?.note || "",
        water?.detail || current?.notes || "",
      );
      p.layout = reportStyles[picker.selectedIndex].label;
      if (list.length) at++;
      list.splice(at, 0, applyBrand(delivery.identify(p)));
    });
  function fields(p) {
    const el = q("#asmFields");
    el.replaceChildren();
    if (!p?.kind) return;
    const labels = briefing.formats[p.kind].slice(1);
    for (const [i, label] of [...labels, "资料来源"].entries()) {
      const l = document.createElement("label"),
        t = document.createElement("textarea");
      t.value = i === labels.length ? p.source : p.fields[i];
      t.rows = p.kind === "bridge" && !i ? 4 : 2;
      t.placeholder = "待补充";
      l.append(label, t);
      el.append(l);
      t.oninput = () => {
        if (i === labels.length) {
          p.source = t.value;
          q("#asmSource").textContent = p.source;
        } else {
          const values = p.fields.slice();
          values[i] = t.value;
          try {
            const img = briefing.thumbnail({ ...p, fields: values });
            p.fields = values;
            p.img = img;
            t.setCustomValidity("");
            if (p.kind === "bridge") {
              p.notes = values[0];
              p.source = "手工调整 · 请核对来源";
              q("#asmSource").textContent = p.source;
              el.lastChild.lastChild.value = p.source;
              caption.value = p.caption = "";
            }
            q(".asmPage img").src = img;
            nav.children[at].firstChild.src = img;
          } catch (e) {
            t.setCustomValidity(e.message);
            status.textContent = e.message;
            return;
          }
        }
        changed();
      };
    }
  }
  const undo = [];
  const picker = q("#asmStyle"),
    part = q("#asmPart");
  reportStyles.forEach((s) => picker.add(new Option(s.label)));
  picker.selectedIndex = reportStyles.indexOf(reportStyle(list[0]));
  picker.onchange = () => {
    q("#asmPlan").textContent =
      reportStyles[picker.selectedIndex].parts.map((p) => p[0]).join(" → ") ||
      "保留当前顺序，清除章节";
  };
  picker.onchange();
  q("#asmApply").onclick = () =>
    edit(() => {
      const style = reportStyles[picker.selectedIndex];
      for (const page of list) {
        if (page.kind) {
          page.layout = style.label;
          continue;
        }
        const match = style.parts.find((p) => p[1].test(page.title));
        page.layout = style.label;
        page.chapter = match?.[0] || (style.parts.length ? "补充证据" : "");
      }
      const order = style.parts.map((p) => p[0]).concat("补充证据");
      const rank = (p) =>
        p.kind === "summary"
          ? -1
          : p.kind === "action"
            ? order.length + 1
            : p.kind
              ? order.length
              : order.indexOf(p.chapter);
      if (style.parts.length) list.sort((a, b) => rank(a) - rank(b));
      at = 0;
    });
  part.onchange = () =>
    edit(() => {
      list[at].chapter = part.value;
    });
  function paint() {
    story();
    advise();
    fields(list[at]);
    q("#asmInsert").disabled = list.length >= 32;
    q("#asmCharts").disabled = list.length >= 32;
    q("#asmToolEdit").hidden = !list[at]?.tool;
    nav.replaceChildren();
    q("header small").textContent = list.length + " / 32 页";
    list.forEach((p, i) => {
      const b = document.createElement("button"),
        img = new Image(),
        label = document.createElement("span");
      img.src = p.img;
      img.alt = "";
      label.textContent =
        i +
        1 +
        "  " +
        (p.chapter && p.chapter !== p.title ? p.chapter + " · " : "") +
        p.title;
      b.append(img, label);
      b.setAttribute("aria-current", String(i === at));
      b.onclick = () => {
        if (!validFields()) return;
        at = i;
        paint();
      };
      nav.append(b);
    });
    nav.children[at]?.scrollIntoView({ block: "nearest" });
    const p = list[at];
    const style = reportStyle(p);
    part.replaceChildren();
    part.parentNode.hidden = !style.parts.length || !!p?.kind;
    for (const name of [...style.parts.map((x) => x[0]), "补充证据"])
      part.add(new Option(name));
    part.value = p?.chapter || "";
    q("#asmHint").textContent =
      style.parts.find((x) => x[0] === p?.chapter)?.[2] ||
      "请核对本页章节和证据";
    caption.style.setProperty(
      "--caption-tint",
      delivery.theme(p).tint || style.tint || "#eaf8f2",
    );
    q(".asmPage img").style.gridRow = !p?.kind && style.lead ? "5" : "auto";
    q("#asmSource").style.gridRow = !p?.kind && style.footnote ? "5" : "auto";
    box.style.setProperty(
      "--accent",
      "#" + (delivery.theme(p).ink || style.color),
    );
    q("#asmApply").disabled = !p;
    title.value = p?.title || "";
    caption.value = p?.caption || "";
    q("#asmSource").textContent = p
      ? p.source
      : "先输入问题自动编排，也可从右上角插入页面。";
    const img = q(".asmPage img");
    img.hidden = !p;
    if (p) img.src = p.img;
    for (const el of [title, caption, q("#asmDelete"), q("#asmExport")])
      el.disabled = !p;
    q("#asmUp").disabled = !at;
    q("#asmDown").disabled = at >= list.length - 1;
    q("#asmCopy").disabled = !p || list.length >= 32;
    q("#asmUndo").disabled = !undo.length;
  }
  // Keep private edits recoverable without publishing them before explicit Save.
  const rescue = deckStore.session(library.doc);
  let editNumber = 0;
  function changed() {
    story();
    dirty = true;
    const n = ++editNumber;
    status.textContent = "待保存…";
    deckStore
      .mirror(rescue, { pages: list, inputs: library.inputs })
      .then((ok) => {
        if (n === editNumber && !busy)
          status.textContent = ok
            ? "未保存（本地已暂存）"
            : "未保存 · 本地暂存不可用";
      });
  }
  title.oninput = () => {
    list[at].title = title.value;
    nav.children[at].lastChild.textContent =
      at +
      1 +
      "  " +
      (list[at].chapter ? list[at].chapter + " · " : "") +
      title.value;
    changed();
  };
  caption.oninput = () => {
    list[at].caption = caption.value;
    changed();
  };
  function validFields() {
    const invalid = q("#asmFields :invalid");
    if (invalid) invalid.reportValidity();
    return !invalid;
  }
  function edit(fn) {
    if (!validFields()) return;
    undo.push([
      list.map((p) => ({ ...p })),
      at,
      list[0]?.theme || theme.value,
      list[0]?.brand || brand.value,
    ]);
    if (undo.length > 32) undo.shift();
    fn();
    changed();
    paint();
  }
  for (const [id, delta] of [
    ["Up", -1],
    ["Down", 1],
  ])
    q("#asm" + id).onclick = () =>
      edit(() => {
        const [p] = list.splice(at, 1);
        at += delta;
        list.splice(at, 0, applyBrand(delivery.identify(p)));
      });
  q("#asmCopy").onclick = () =>
    edit(() => {
      list.splice(at + 1, 0, {
        ...list[at],
        uid: crypto.randomUUID(),
        generated: false,
      });
      at++;
    });
  q("#asmDelete").onclick = () =>
    edit(() => {
      list.splice(at, 1);
      at = Math.max(0, Math.min(at, list.length - 1));
    });
  q("#asmUndo").onclick = () => {
    [list, at, theme.value, brand.value] = undo.pop();
    changed();
    paint();
  };
  async function run(write) {
    if (busy || !validFields()) return;
    const invalid = list.findIndex((p) => !p.title.trim());
    if (invalid >= 0) {
      at = invalid;
      paint();
      title.focus();
      status.textContent = "请填写标题";
      return;
    }
    busy = true;
    box.inert = true;
    try {
      if (write) {
        status.textContent = "保存中…";
        await save(list);
        dirty = false;
        box.close();
      } else await exportChartPages(list, "Studio-Report.pptx");
    } catch (e) {
      status.textContent = e.message;
      if (e.latest !== undefined) {
        busy = false;
        await deckStore.conflict(
          rescue,
          { pages: list, inputs: library.inputs },
          e,
        );
      }
    } finally {
      busy = false;
      box.inert = false;
    }
  }
  q("#asmSave").onclick = () => run(true);
  q("#asmExcel").onclick = () =>
    openWorkbook({
      project: library.project,
      pages: list,
      at,
      theme: theme.value,
    });
  q("#asmExport").onclick = () => run(false);
  box.oncancel = (e) => {
    if (busy || (dirty && !confirm("放弃本次编辑？"))) e.preventDefault();
  };
  q("#asmClose").onclick = () => {
    if (!busy && (!dirty || confirm("放弃本次编辑？"))) box.close();
  };
  function preventLoss(event) {
    if ((dirty || busy) && !rescue.discard) {
      event.preventDefault();
      event.returnValue = true;
    }
  }
  window.addEventListener("beforeunload", preventLoss);
  box.onclose = () => {
    deckStore.clear(rescue);
    rescue.release?.();
    if (library.appended) library.doc.release?.();
    window.removeEventListener("beforeunload", preventLoss);
    box.remove();
  };
  box.showModal();
  paint();
}

function studioError(reason) {
  return (
    (typeof reason === "string" ? reason : reason?.message) ||
    "操作未完成，请检查本地工作台连接"
  );
}
function notifyStudio(message) {
  let queue = document.getElementById("toast");
  if (!queue) {
    queue = document.createElement("div");
    queue.id = "toast";
    queue.setAttribute("role", "status");
    document.body.append(queue);
  }
  queue.hidden = false;
  const row = document.createElement("div");
  const close = document.createElement("button");
  close.textContent = "×";
  close.setAttribute("aria-label", "关闭消息");
  const dismiss = () => {
    row.remove();
    queue.hidden = !queue.childElementCount;
  };
  close.onclick = dismiss;
  row.append(String(message), close);
  queue.append(row);
  setTimeout(dismiss, 8500);
}
function themeControl(rail) {
  const control = document.createElement("div");
  control.className = "themeSwitch";
  control.setAttribute("role", "group");
  control.setAttribute("aria-label", "工作台外观");
  const update = () => {
    const mode = document.documentElement.dataset.mode || "auto";
    for (const button of control.children)
      button.setAttribute("aria-pressed", button.dataset.choice === mode);
  };
  for (const [choice, text] of [
    ["light", "亮色"],
    ["auto", "默认"],
    ["dark", "暗色"],
  ]) {
    const button = document.createElement("button");
    button.textContent = text;
    button.dataset.choice = choice;
    button.onclick = () => {
      document.documentElement.dataset.mode = choice;
      try {
        localStorage.setItem("studio-mode", choice);
      } catch {}
      update();
    };
    control.append(button);
  }
  rail.querySelector(".identity").before(control);
  update();
}
try {
  document.documentElement.dataset.mode =
    localStorage.getItem("studio-mode") || "auto";
} catch {}
