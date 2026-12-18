// Local research rules. Only draw from the selected project's data and pinned snapshots.
const briefing = (() => {
  const formats = {
    summary: ["管理层摘要", "核心发现", "证据边界", "下一步"],
    bridge: ["瀑布图归因", "起点和各项变动，每行填写 名称 数值"],
    compare: ["双栏对照", "左侧观察", "右侧观察"],
    evidence: ["证据卡片", "观察", "来源与口径", "限制与反例"],
    action: ["行动建议", "行动", "负责人和时间", "验证指标"],
  };
  const routes = [
    [
      /评论|风评|口碑|负面|舆情|情感|热评/,
      "口碑诊断",
      [
        ["头部评论", "排名迁移", "按评论 ID 匹配两个观测时点"],
        ["营销敏感性", "风评与营销", "核对人工标签覆盖和营销排除口径"],
        ["事件窗口", "事件与突变", "补充事件时点和前后多次快照"],
      ],
    ],
    [
      /活动|campaign|促销|公关|事件/i,
      "活动复盘",
      [
        ["自然讨论", "声量与营销筛选", "比较剔除营销前后的声量"],
        ["异常响应", "累计异常声量", "补齐事件前基线和事件后观察窗"],
        ["口碑风险", "情感混合堆积与负面率", "核查情感标注分母"],
      ],
    ],
    [
      /预算|投放|利润|roi/i,
      "投放试算",
      [
        ["利润拆解", "增量利润瀑布", "核对增量销量、毛利和投放成本"],
        ["风险区间", "投放敏感性热力图", "核对试算范围，不能当作实际回报"],
      ],
    ],
    [
      /人群|认知|问卷|分群/,
      "人群研究",
      [
        ["认知趋势", "认知跨期追踪", "补充可比问卷波次"],
        ["分群差异", "人群第一提及对比", "核对分组基数及样本重叠"],
      ],
    ],
    [
      /增长|同比|贡献|归因|增速|驱动/,
      "增长诊断",
      [
        ["市场规模", "月度声量与互动", "检查缺月和互动字段覆盖"],
        ["渠道结构", "季度平台份额", "统一平台和时间范围"],
        ["同期增速", "平台声量同比", "补齐去年同期及当季三个自然月"],
      ],
    ],
    [
      /.*/,
      "探索性概览",
      [
        ["声量趋势", "月度声量与互动", "检查缺月及缺日期记录"],
        ["渠道结构", "季度平台份额", "核对渠道覆盖"],
        ["互动质量", "篇均互动趋势", "核对有效互动样本量"],
      ],
    ],
  ];
  function bridge(tracker) {
    const q = tracker?.summary;
    if (q?.yoy == null) return;
    const prev = String(Number(q.quarter.slice(0, 4)) - 1) + q.quarter.slice(4);
    const rows = (t) => tracker.platforms.filter((r) => r[0] === t);
    const a = rows(prev),
      b = rows(q.quarter);
    if (!a.length || a.length !== b.length || ![...a, ...b].every((r) => r[6]))
      return;
    const deltas = [],
      channels = [];
    for (const r of b) {
      const old = a.find((v) => v[1] === r[1]);
      if (!old) return;
      deltas.push([r[1], r[2] - old[2]]);
      channels.push({
        name: r[1],
        before: old[2],
        after: r[2],
        delta: r[2] - old[2],
      });
    }
    deltas.sort((x, y) => Math.abs(y[1]) - Math.abs(x[1]));
    const start = a.reduce((n, v) => n + v[2], 0);
    if (start + deltas.reduce((n, v) => n + v[1], 0) !== q.total) return;
    const visible = deltas.slice(0, 5);
    if (deltas.length > 5)
      visible.push(["其余合计", deltas.slice(5).reduce((n, v) => n + v[1], 0)]);
    const comparison = channels
      .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta))
      .slice(0, 2)
      .map(
        (r) =>
          r.name +
          "\n" +
          prev +
          " · " +
          r.before +
          " 篇\n" +
          q.quarter +
          " · " +
          r.after +
          " 篇\n同比变动 " +
          (r.delta > 0 ? "+" : "") +
          r.delta +
          " 篇",
      );
    const lead = deltas[0];
    return {
      comparison,
      finding:
        q.quarter +
        " 主帖同比" +
        (q.total > start
          ? "增加 "
          : q.total < start
            ? "减少 "
            : "持平，变动 ") +
        Math.abs(q.total - start) +
        " 篇。" +
        (lead[1]
          ? lead[0] +
            "变动幅度最大，" +
            (lead[1] > 0 ? "增加 " : "减少 ") +
            Math.abs(lead[1]) +
            " 篇。"
          : "各平台均持平。"),
      fields: [[prev, start], ...visible].map((r) => r.join(" ")).join("\n"),
      note:
        prev +
        " → " +
        q.quarter +
        " · 去重主帖 " +
        start +
        " → " +
        q.total +
        " 篇，仅分解样本变化，不能据此判断因果。",
      detail: JSON.stringify(deltas),
    };
  }
  function parse(value) {
    const rows = value
      .trim()
      .split(/\n/)
      .map((line) => {
        const m = line.trim().match(/^(.{1,25})\s+([+-]?\d+(?:\.\d+)?)$/);
        if (!m || Math.abs(+m[2]) > 1e12)
          throw Error("每行填写名称和数值，如 小红书 -12");
        return [m[1], +m[2]];
      });
    if (rows.length < 2 || rows.length > 7)
      throw Error("请输入一个起点和 1 至 6 项变动");
    return rows;
  }
  // One layout in a 1200 × 480 grid for preview and editable PowerPoint shapes.
  function layout(p, rect, text) {
    const theme = delivery.theme(p);
    const ink = theme.ink || "172D41",
      green = theme.fills ? theme.colors[0] : "08765F",
      blue = theme.fills ? theme.colors[1] : "3652A3",
      red = "B34158";
    if (p.kind === "bridge") {
      const rows = parse(p.fields[0]);
      const totals = [0];
      for (const [, v] of rows) totals.push(totals.at(-1) + v);
      const max = Math.max(...totals),
        min = Math.min(...totals),
        y = (n) => 382 - (300 * (n - min)) / (max - min || 1);
      const w = 1160 / (rows.length + 1);
      rect(20, y(0), 1160, 2, "B4BECA");
      [...rows, ["期末", totals.at(-1)]].forEach(([name, v], i) => {
        const end = i === rows.length,
          edge = !i || end,
          x = 20 + i * w;
        const a = y(edge ? 0 : totals[i]),
          b = y(end ? v : totals[i + 1]);
        if (!end) rect(x + w * 0.8, b, w * 0.4, 2, "A4B3C4");
        rect(
          x + w * 0.2,
          Math.min(a, b),
          w * 0.6,
          Math.max(2, Math.abs(b - a)),
          edge ? blue : v < 0 ? red : green,
        );
        text(
          (!edge && v > 0 ? "+" : "") +
            v.toLocaleString("zh-CN", { maximumFractionDigits: 5 }),
          x,
          Math.min(a, b) - 42,
          w,
          38,
          24,
          ink,
          true,
        );
        text(name, x, 398, w, 65, 21, ink, true);
      });
      return;
    }
    const names = formats[p.kind].slice(1);
    const action = p.kind === "action",
      w = 1160 / names.length;
    names.forEach((name, i) => {
      const x = action ? 22 : 22 + i * w,
        y = action ? 12 + i * 153 : 22,
        color = (theme.fills ? theme.colors : [green, blue, "78529E"])[i];
      rect(
        x,
        y,
        action ? 1156 : w - 14,
        action ? 140 : 432,
        (theme.fills || ["EAF6F2", "EFF3FC", "F6F1FA"])[i],
      );
      rect(x, y, action ? 7 : w - 14, action ? 140 : 7, color);
      text(
        "0" + (i + 1) + "   " + name,
        x + 22,
        y + 34,
        action ? 265 : w - 54,
        54,
        25,
        color,
        true,
      );
      text(
        p.fields[i] || "待补充",
        x + (action ? 290 : 22),
        y + (action ? 8 : 108),
        action ? 840 : w - 60,
        action ? 120 : 300,
        26,
        ink,
        false,
      );
    });
  }
  function thumbnail(p) {
    const c = document.createElement("canvas");
    c.width = 1200;
    c.height = 480;
    const ctx = c.getContext("2d");
    layout(
      p,
      (x, y, w, h, color) => {
        ctx.fillStyle = "#" + color;
        ctx.fillRect(x, y, w, h);
      },
      (s, x, y, w, h, size, color, bold) => {
        ctx.fillStyle = "#" + color;
        ctx.textBaseline = "middle";
        let lines;
        do {
          ctx.font = (bold ? "bold " : "") + size + "px sans-serif";
          lines = [""];
          for (const ch of s) {
            if (ch === "\n" || ctx.measureText(lines.at(-1) + ch).width > w)
              lines.push("");
            if (ch !== "\n") lines[lines.length - 1] += ch;
          }
          if (lines.length * size * 1.35 <= h || size <= 10) break;
          size--;
        } while (true);
        lines.forEach((l, i) =>
          ctx.fillText(
            l,
            x,
            y + h / 2 + (i - (lines.length - 1) / 2) * size * 1.35,
            w,
          ),
        );
      },
    );
    return c.toDataURL();
  }
  function ppt(p, slide, deck, top) {
    const pos = (x, y, w, h) => ({
      x: 0.66 + x / 100,
      y: top + y / 100,
      w: w / 100,
      h: h / 100,
    });
    layout(
      p,
      (x, y, w, h, color) =>
        slide.addShape(deck.ShapeType.rect, {
          ...pos(x, y, w, h),
          fill: { color },
          line: { transparency: 100 },
        }),
      (s, x, y, w, h, size, color, bold) =>
        slide.addText(s || "待补充", {
          ...pos(x, y, w, h),
          fontFace: "PingFang SC",
          fontSize: size * 0.72,
          bold,
          color,
          margin: 0,
          fit: "shrink",
          valign: "middle",
        }),
    );
  }
  function page(kind, fields, source, caption = "", notes = "") {
    const p = {
      kind,
      fields,
      source,
      caption,
      notes,
      title: formats[kind][0],
      chapter: formats[kind][0],
    };
    p.img = thumbnail(p);
    return p;
  }
  function recommend(question, list, library) {
    const [, topic, steps] = routes.find((r) => r[0].test(question));
    const matches = steps.map(([chapter, name, method]) => {
      const pinned = list.findLast(
        (p) => !p.kind && (p.chartName || p.title) === name,
      );
      const plot = library.charts?.find(
        (c) => c.title === name && (c.img || c.rows?.length),
      );
      return { chapter, name, method, pinned, plot };
    });
    const growth = topic === "增长诊断";
    const waterfall = growth ? bridge(library.tracker) : null;
    const gaps = matches.filter((m) => !m.pinned && !m.plot).map((m) => m.name);
    if (topic === "投放试算") gaps.push("默认参数需替换为实际投放数据");
    if (growth && !waterfall)
      gaps.push("归因需两年同季结束且各平台三个月均有样本");
    if (
      matches.some(
        (m) =>
          m.pinned && m.pinned !== m.plot && !library.fresh?.has(m.pinned.img),
      )
    )
      gaps.push("已选图为固定快照，请核对是否与当前批次一致");
    if (library.tracker?.missing && ["增长诊断", "探索性概览"].includes(topic))
      gaps.push("缺日期主帖 " + library.tracker.missing + " 篇");
    return { topic, matches, gaps, waterfall };
  }
  function arrange(question, list, library) {
    const { topic, matches, gaps, waterfall } = recommend(
      question,
      list,
      library,
    );
    const used = new Set(),
      selected = [];
    for (const m of matches) {
      if (!m.pinned && !m.plot) continue;
      const p = m.pinned || library.snapshot(m.plot);
      used.add(p);
      if (!m.pinned) library.fresh?.add(p.img);
      selected.push({ ...p, chapter: m.chapter });
    }
    const info =
      selected
        .map((p) => p.source)
        .filter((v, i, a) => a.indexOf(v) === i)
        .join(" / ") || "尚无匹配证据";
    const boundary = gaps.length
      ? "待补 · " + gaps.join("、")
      : "核对各图采样范围与分母，相关性不代表因果。";
    const next = gaps.length
      ? "补齐缺失证据并复核口径"
      : "回查原始样本，验证变化是否集中在少数来源";
    const summary = page(
      "summary",
      [
        waterfall?.finding || selected[0]?.caption || "待补充观察",
        boundary,
        next,
      ],
      info,
      question,
      question,
    );
    summary.title = topic + " · 管理层摘要";
    const pages = [summary, ...selected];
    if (waterfall)
      pages.push(
        page(
          "bridge",
          [waterfall.fields],
          library.source,
          waterfall.note,
          waterfall.detail,
        ),
      );
    if (waterfall?.comparison.length === 2)
      pages.push(
        page(
          "compare",
          waterfall.comparison,
          library.source,
          "按主帖变动绝对值选取前两个平台。",
          waterfall.detail,
        ),
      );
    else if (selected.length >= 2)
      pages.push(
        page(
          "compare",
          selected.slice(0, 2).map((p) => p.title + "\n" + p.caption),
          info,
          "对照两个指标时请核对时间范围和分母。",
        ),
      );
    if (waterfall)
      pages.push(
        page(
          "evidence",
          [
            waterfall.finding,
            waterfall.note,
            "去重主帖不能代表销量。平台覆盖与投放量变化都可能影响样本。",
          ],
          library.source,
          "建议对品牌自发、营销账号和普通用户分别复算。",
          waterfall.detail,
        ),
      );
    else if (selected.length)
      pages.push(
        page(
          "evidence",
          [selected[0].caption, selected[0].source, boundary],
          selected[0].source,
          selected[0].title,
          selected[0].notes,
        ),
      );
    pages.push(...list.filter((p) => !used.has(p) && !p.generated));
    pages.push(
      page(
        "action",
        [next, "待指定负责人和复盘日期", "待填写基线、目标及观察窗口"],
        "研究建议 · 待确认",
        question,
      ),
    );
    if (pages.length > 32) throw Error("编排后超过 32 页，请先移除部分页面");
    return pages.map((p) => ({
      ...p,
      question,
      generated: !!p.kind && !list.includes(p),
    }));
  }
  return { formats, thumbnail, ppt, page, arrange, recommend, bridge };
})();
