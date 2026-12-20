// Serializable chart data and evidence links live with the frozen project draft.
const delivery = (() => {
  const themes = {
    studio: {
      name: "Studio",
      colors: ["197761", "5354B0", "BC6941", "783F70", "2D7896", "BE4552"],
    },
    rose: {
      name: "SOINLOVE",
      colors: ["8A3556", "B07936", "405D75", "BD5360", "657354", "735994"],
      ink: "492036",
      tint: "FAEFF1",
      fills: ["F9EBF0", "FCF4E6", "EBF1F6"],
    },
    jade: {
      name: "SOINLOVE",
      colors: ["145851", "B48136", "53567B", "B5575B", "508496", "66345A"],
      ink: "123D39",
      tint: "E7F3F0",
      fills: ["E7F3F0", "FCF4E6", "EFEEFA"],
    },
  };
  function theme(p) {
    return themes[p?.theme] || themes.studio;
  }
  function brand(p) {
    return String(p?.brand || theme(p).name)
      .trim()
      .slice(0, 32);
  }
  function master(deck, p) {
    const t = theme(p);
    if (t === themes.studio) return;
    const objects = [
      {
        rect: {
          x: 0,
          y: 0,
          w: 13.333,
          h: 0.055,
          fill: { color: t.colors[0] },
          line: { transparency: 100 },
        },
      },
      {
        rect: {
          x: 0.32,
          y: 0.23,
          w: 0.13,
          h: 0.13,
          rotate: 45,
          fill: { color: t.colors[1] },
          line: { transparency: 100 },
        },
      },
      {
        text: {
          text: brand(p),
          options: {
            x: 9.25,
            y: 0.13,
            w: 3.4,
            h: 0.34,
            fontFace: "Georgia",
            fontSize: 14,
            bold: true,
            align: "right",
            color: t.colors[0],
            margin: 0,
            fit: "shrink",
          },
        },
      },
    ];
    deck.defineSlideMaster({
      title: "BRAND",
      background: { color: "FFFEFC" },
      objects,
    });
    return { masterName: "BRAND" };
  }
  function nativeSpec(opt) {
    if (!opt) return;
    const horizontal = opt.yAxis?.type === "category",
      cat = horizontal ? opt.yAxis : opt.xAxis;
    const axes = [horizontal ? opt.xAxis : opt.yAxis].flat(),
      ss = opt.series;
    if (
      cat?.type !== "category" ||
      !cat.data?.length ||
      cat.data.length > 80 ||
      !Array.isArray(ss) ||
      !ss.length ||
      ss.length > 8 ||
      axes.some((a) => a?.inverse || a?.type === "log") ||
      opt.visualMap ||
      opt.dataZoom
    )
      return;
    const labels = cat.data.map(String);
    const series = [];
    for (const s of ss) {
      if (
        !["bar", "line"].includes(s.type) ||
        !s.name ||
        s.markLine ||
        s.markArea ||
        s.markPoint ||
        s.step ||
        (s.stack && s.type !== "bar") ||
        s.itemStyle?.opacity === 0 ||
        s.data?.length !== labels.length ||
        s.data.some((x) => x !== null && !Number.isFinite(x))
      )
        return;
      series.push({
        type: s.areaStyle ? "area" : s.type,
        name: String(s.name),
        values: s.data.slice(),
        stack: s.stack || "",
        right: s.yAxisIndex === 1,
      });
    }

    const bars = series.filter((s) => s.type === "bar"),
      mixed = bars.length && bars.length !== series.length;
    if (
      new Set(bars.map((s) => s.stack)).size > 1 ||
      (mixed &&
        (horizontal ||
          (series.some((s) => s.right) &&
            series.some((s) => s.right !== (s.type === "line"))))) ||
      (!mixed && series.some((s) => s.right))
    )
      return;
    return {
      horizontal,
      labels,
      series,
      percent: axes.map((a) => String(a?.axisLabel?.formatter).includes("%")),
    };
  }
  function chart(slide, deck, p, top, t) {
    const { labels, series, horizontal, percent } = p.native;
    const fmt = (i) => (percent[i] ? '0.##"%"' : "#,##0.##");
    const options = {
      x: 0.66,
      y: top,
      w: 12,
      h: 4.8,
      showLegend: true,
      legendPos: "b",
      legendFontSize: 11,
      legendColor: t.ink || "334451",
      chartColors: t.colors.slice(0, series.length),
      catAxisLabelFontSize: 10,
      valAxisLabelFontSize: 10,
      catAxisLabelRotate: !horizontal && labels.length > 12 ? -45 : 0,
      catAxisLabelFrequency: Math.ceil(labels.length / 24),
      catAxisOrientation: horizontal ? "maxMin" : "minMax",
      valAxisLabelFormatCode: fmt(0),
      showCatName: false,
      showValue: false,
      barDir: horizontal ? "bar" : "col",
      barGrouping: series.some((s) => s.stack) ? "stacked" : "clustered",
      barOverlapPct: series.some((s) => s.stack) ? 100 : 0,
      lineSize: 2.5,
      lineDataSymbol: "circle",
      lineDataSymbolSize: 4,
      lineSmooth: false,
      displayBlanksAs: "gap",
      valGridLine: { color: "E6E7EA", size: 0.65 },
    };
    if (
      p.tool === "sizing" &&
      series.every((s) => s.values.every((v) => v >= 0))
    ) {
      options.valAxisMinVal = 0;
      options.valAxisLabelFormatCode = "#,##0";
      if (labels.length <= 5)
        Object.assign(options, {
          showValue: true,
          dataLabelPosition: "outEnd",
          dataLabelFormatCode: "#,##0",
          dataLabelColor: t.ink || "334451",
          dataLabelFormatBold: true,
        });
    }
    const data = (s) => ({
      name: s.name,
      labels: [...labels],
      values: s.values.map((v) => (v === 0 ? "0" : v)),
    });
    if (series.some((s) => s.right)) {
      const left = series.filter((s) => !s.right),
        right = series.filter((s) => s.right);
      options.valAxes = [
        { valAxisLabelFormatCode: fmt(0) },
        {
          valAxisLabelFormatCode: fmt(1),
          valAxisPos: "r",
          valGridLine: { style: "none" },
        },
      ];
      options.catAxes = [
        { catAxisPos: "b" },
        { catAxisPos: "t", catAxisHidden: true },
      ];
      slide.addChart(
        [
          {
            type: deck.ChartType.bar,
            data: left.map(data),
            options: { chartColors: t.colors.slice(0, left.length) },
          },
          {
            type: deck.ChartType.line,
            data: right.map(data),
            options: {
              secondaryValAxis: true,
              secondaryCatAxis: true,
              chartColors: t.colors.slice(
                left.length,
                left.length + right.length,
              ),
            },
          },
        ],
        options,
      );
    } else if (new Set(series.map((s) => s.type)).size > 1) {
      slide.addChart(
        series.map((s, i) => ({
          type: deck.ChartType[s.type],
          data: [data(s)],
          options: { chartColors: [t.colors[i % t.colors.length]] },
        })),
        options,
      );
    } else
      slide.addChart(deck.ChartType[series[0].type], series.map(data), options);
  }
  // PptxGenJS 4 emits empty numeric cache entries. Keep blank cells as gaps.
  async function write(deck, fileName, pages) {
    const coordinates = pages.filter(
      (p) => p.xy && !p.asImage && (p.useXY || !p.graphics),
    );
    if (
      !coordinates.length &&
      !pages.some(
        (p) =>
          p.native &&
          !p.asImage &&
          p.native.series.some((s) => s.values.includes(null)),
      )
    )
      return deck.writeFile({ fileName });
    const zip = await JSZip.loadAsync(
      await deck.write({ outputType: "arraybuffer" }),
    );
    const charts = zip
      .file(/^ppt\/charts\/chart\d+\.xml$/)
      .sort((a, b) => a.name.localeCompare(b.name, "en", { numeric: true }));
    for (const file of charts) {
      let xml = await file.async("string");
      if (/<c:(scatter|bubble)Chart>/.test(xml))
        xml = pptGraphics.pointLabels(xml, coordinates.shift()?.xy.names);
      zip.file(
        file.name,
        xml.replace(/<c:pt idx="\d+"><c:v><\/c:v><\/c:pt>/g, ""),
      );
    }
    const a = document.createElement("a");
    a.download = fileName;
    a.href = URL.createObjectURL(
      await zip.generateAsync({
        type: "blob",
        mimeType:
          "application/vnd.openxmlformats-officedocument.presentationml.presentation",
      }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  function headline(p) {
    const n = p.native;
    if (p.kind === "summary" || p.kind === "evidence") {
      const fact = p.fields[0].split("。")[0];
      if (/\d/.test(fact) && !fact.includes("待补") && fact.length <= 52)
        return fact;
    }
    if (p.kind === "bridge") {
      const entries = p.fields[0]
        .split("\n")
        .map((s) => Number(s.trim().split(/\s+/).at(-1)));
      const change = +entries
        .slice(1)
        .reduce((a, b) => a + b, 0)
        .toFixed(5);
      return (
        "从 " +
        entries[0] +
        " 到 " +
        +(entries[0] + change).toFixed(5) +
        "，净变动 " +
        (change > 0 ? "+" : "") +
        change
      );
    }
    if (!n) return "";
    const { labels, series } = n;
    const last = labels.length - 1;
    if (["季度平台份额", "平台声量同比"].includes(p.chartName)) {
      const values = series
        .map((s) => [s.name, s.values[last]])
        .filter((r) => r[1] != null)
        .sort((a, b) => b[1] - a[1]);
      if (values.length) {
        const [name, v] = values[0];
        return (
          labels[last] +
          " · " +
          name +
          (p.chartName === "季度平台份额"
            ? "占样本主帖的 " + v + "%"
            : "主帖同比" +
              (v === 0
                ? "持平"
                : (v > 0 ? "增长 " : "下降 ") + Math.abs(v) + "%"))
        );
      }
    }
    if (["月度声量与互动", "篇均互动趋势"].includes(p.chartName)) {
      const vals = series[0].values,
        known = vals.filter(Number.isFinite);
      if (known.length) {
        const max = Math.max(...known),
          i = vals.indexOf(max);
        return (
          labels[i] +
          " " +
          (p.chartName === "月度声量与互动"
            ? "主帖 " + max + " 篇"
            : "篇均互动 " + max) +
          "，为观察期内已知最高值"
        );
      }
    }
    if (
      series.length === 1 &&
      series[0].values.every(Number.isFinite) &&
      labels.length > 1
    ) {
      const s = series[0],
        max = Math.max(...s.values),
        label = labels[s.values.indexOf(max)];
      if (label.length < 22)
        return (
          label +
          " · " +
          s.name +
          "为 " +
          max +
          (n.percent[0] ? "%" : "") +
          "，为图中最高值"
        );
    }
    return "";
  }
  function identify(p) {
    return { ...p, uid: p.uid || crypto.randomUUID() };
  }
  function connect(pages) {
    const list = pages.map(identify);
    const facts = list.filter((p) => !p.kind || p.kind === "bridge"),
      analysis = list.filter((p) => ["evidence", "compare"].includes(p.kind));
    for (const p of list) {
      if (p.generated) {
        const links =
          p.kind === "action" && analysis.length
            ? analysis
            : p.kind === "bridge"
              ? facts.filter(
                  (f) =>
                    f.chartName === "季度平台份额" ||
                    f.chartName === "平台声量同比",
                )
              : facts;
        p.links = links.filter((f) => f !== p).map((f) => f.uid);
      }
      const h = headline(p);
      if (h && (p.generated || p.title === p.chartName))
        p.title =
          (p.kind === "summary"
            ? "管理层摘要 · "
            : p.kind === "bridge"
              ? "瀑布归因 · "
              : "") + h;
    }
    return list;
  }
  function review(list) {
    const ids = new Map(list.map((p, i) => [p.uid, i]));
    const warnings = [];
    const refs = list.map((p, i) => {
      const links = p.links || [];
      const indexes = links
        .map((id) => ids.get(id))
        .filter(Number.isInteger)
        .sort((a, b) => a - b);
      const warn = (s) => warnings.push("第 " + (i + 1) + " 页" + s);
      if (p.kind === "summary" && i) warn("摘要未置首");
      if (p.kind === "action" && i !== list.length - 1) warn("建议后仍有内容");
      if (indexes.length < links.length) warn("引用页已移除");
      if (
        !links.length &&
        ["summary", "evidence", "compare", "action"].includes(p.kind)
      )
        warn("尚未关联依据");
      if (p.kind !== "summary" && indexes.some((j) => j >= i))
        warn("依据排在本页之后");
      if (
        p.kind === "action" &&
        p.fields.some((v) => !v.trim() || /待(指定|填|补)/.test(v))
      )
        warn("责任人或指标待补");
      if (!p.source.trim()) warn("缺少来源");
      return indexes.map((j) => j + 1);
    });
    return { refs, warnings };
  }
  return {
    theme,
    brand,
    master,
    nativeSpec,
    chart,
    write,
    headline,
    identify,
    connect,
    review,
  };
})();
