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
  ["panel", "图表与 Deck", "/lab#charts"],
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
 <div class="identity"><i>W</i><div>Winnie<small>本地工作空间</small></div></div>`;
  document.body.prepend(rail);
  installJump(rail, lab);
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

async function exportChartPages(pages, fileName) {
  const deck = new PptxGenJS();
  deck.layout = "LAYOUT_WIDE";
  deck.author = "Consumer Intelligence Studio";
  pages.forEach((c, i) => {
    const slide = deck.addSlide();
    slide.addNotes(c.notes);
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
      "STUDIO     /     INSIGHTS                                         " +
        String(i + 1).padStart(2, "0"),
      0.65,
      0.2,
      12,
      0.28,
      11,
      "197761",
      true,
    );
    text(c.title, 0.65, 0.53, 12, 0.52, 25, "163B35", true);
    text(c.source, 0.65, 1.07, 12, 0.34, 11, "49605F");
    slide.addImage({
      data: c.img,
      x: 0.66,
      y: 1.48,
      w: 12,
      h: 4.8,
      altText: c.title,
    });
    slide.addShape(deck.ShapeType.roundRect, {
      x: 0.6,
      y: 6.35,
      w: 12.1,
      h: 0.91,
      fill: { color: "E9F6F0" },
      line: { transparency: 100 },
      radius: 0.12,
    });
    text(c.caption, 0.86, 6.39, 11.55, 0.82, 14, "174A3F", true);
  });
  await deck.writeFile({ fileName });
}
