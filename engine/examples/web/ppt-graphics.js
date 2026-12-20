// Freeze rendered ECharts coordinates, never executable formatters, in the draft.
// Positions are inches relative to the same 12 x 4.8 frame as the PNG.
const pptGraphics = (() => {
  const round = (n) => Math.round(n * 10000) / 10000;
  function paint(value, opacity = 1) {
    if (value?.colorStops) value = value.colorStops[0]?.color;
    const rgba = typeof value === "string" && echarts.color.parse(value);
    if (!rgba || !rgba[3] || !opacity) return { transparency: 100 };
    return {
      color: rgba
        .slice(0, 3)
        .map((v) => Math.round(v).toString(16).padStart(2, "0"))
        .join(""),
      transparency: Math.round(100 * (1 - opacity * rgba[3])),
    };
  }
  function capture(chart) {
    const scale = 12 / chart.getWidth(),
      sy = 4.8 / chart.getHeight(),
      shapes = [];
    let count = 0;
    for (const el of chart.getZr().storage.getDisplayList(true)) {
      const s = el.style;
      if (el.ignore || el.invisible || !s || s.opacity === 0 || s.text === "")
        continue;
      const [a, b, c, d, e, f] = el.getComputedTransform() || [
        1, 0, 0, 1, 0, 0,
      ];
      const xy = (x, y) => [
        round((a * x + c * y + e) * scale),
        round((b * x + d * y + f) * sy),
      ];
      const fill = paint(s.fill, (s.opacity ?? 1) * (s.fillOpacity ?? 1));
      if (el.type === "tspan") {
        if (!fill.color) continue;
        const r = el.getBoundingRect(),
          [x, y] = xy(r.x + r.width / 2, r.y + r.height / 2);
        const size = parseFloat(s.font?.match(/[\d.]+px/)?.[0]) || 12;
        const w = Math.max(0.08, r.width * scale * Math.hypot(a, b) * 1.09);
        const h = Math.max(0.08, size * sy * 1.35);
        shapes.push({
          text: String(s.text),
          x,
          y,
          w,
          h,
          size: round(size * sy * 72),
          rotate: round((Math.atan2(b, a) * 180) / Math.PI),
          bold: /bold|[6-9]00/.test(s.font),
          fill,
        });
      } else if (el.getUpdatedPathProxy) {
        const line = paint(s.stroke, (s.opacity ?? 1) * (s.strokeOpacity ?? 1));
        if (!fill.color && !line.color) continue;
        const path = [];
        const ctx = {
          moveTo(x, y) {
            path.push(["M", ...xy(x, y)]);
          },
          lineTo(x, y) {
            path.push(["L", ...xy(x, y)]);
          },
          bezierCurveTo(x, y, u, v, i, j) {
            path.push(["C", ...xy(x, y), ...xy(u, v), ...xy(i, j)]);
          },
          quadraticCurveTo(x, y, i, j) {
            path.push(["Q", ...xy(x, y), ...xy(i, j)]);
          },
          closePath() {
            path.push(["Z"]);
          },
          rect(x, y, w, h) {
            this.moveTo(x, y);
            this.lineTo(x + w, y);
            this.lineTo(x + w, y + h);
            this.lineTo(x, y + h);
            this.closePath();
          },
          arc(x, y, r, start, end, ccw) {
            this.ellipse(x, y, r, r, 0, start, end, ccw);
          },
          ellipse(x, y, rx, ry, angle, start, end, ccw) {
            let span = end - start;
            if (Math.abs(span) >= Math.PI * 2 - 1e-6)
              span = (ccw ? -2 : 2) * Math.PI;
            else if (ccw && span > 0) span -= 2 * Math.PI;
            else if (!ccw && span < 0) span += 2 * Math.PI;
            const n = Math.max(2, Math.ceil(Math.abs(span) * 6));
            for (let j = 0; j <= n; j++) {
              const t = start + (j * span) / n,
                u = rx * Math.cos(t),
                v = ry * Math.sin(t);
              this[path.length ? "lineTo" : "moveTo"](
                x + u * Math.cos(angle) - v * Math.sin(angle),
                y + u * Math.sin(angle) + v * Math.cos(angle),
              );
            }
          },
        };
        el.getUpdatedPathProxy().rebuildPath(ctx, 1);
        if (path.length < 2) continue;
        count += path.length;
        shapes.push({
          path,
          fill,
          line,
          width: round(Math.min(10, (s.lineWidth || 1) * scale * 72)),
          dash: !!s.lineDash,
        });
      } else return;
      if (shapes.length > 1200 || count > 24000) return;
    }
    return shapes.length ? shapes : undefined;
  }
  function draw(slide, deck, shapes, top) {
    for (const s of shapes) {
      if (s.text != null) {
        if (s.frame)
          slide.addShape(
            s.frame.dash ? deck.ShapeType.ellipse : deck.ShapeType.rect,
            {
              x: 0.66 + s.x - s.w / 2,
              y: top + s.y - s.h / 2,
              w: s.w,
              h: s.h,
              fill: { transparency: 100 },
              line: {
                color: s.frame.color,
                width: s.frame.width,
                dashType: s.frame.dash ? "dash" : "solid",
              },
            },
          );
        slide.addText(s.text, {
          x: 0.66 + s.x - s.w / 2,
          y: top + s.y - s.h / 2,
          w: s.w,
          h: s.h,
          rotate: (s.rotate + 360) % 360,
          align: "center",
          valign: "middle",
          margin: 0,
          wrap: false,
          fit: "shrink",
          fontFace: "PingFang SC",
          fontSize: s.size,
          bold: s.bold,
          color: s.fill.color,
          transparency: s.fill.transparency,
        });
        continue;
      }
      let x = Infinity,
        y = Infinity,
        r = -Infinity,
        b = -Infinity;
      for (const p of s.path)
        for (let i = 1; i < p.length; i += 2) {
          x = Math.min(x, p[i]);
          y = Math.min(y, p[i + 1]);
          r = Math.max(r, p[i]);
          b = Math.max(b, p[i + 1]);
        }
      const points = s.path.map(([op, u, v, i, j, k, l]) => {
        if (op === "Z") return { close: true };
        if (op === "C")
          return {
            x: k - x,
            y: l - y,
            curve: {
              type: "cubic",
              x1: u - x,
              y1: v - y,
              x2: i - x,
              y2: j - y,
            },
          };
        if (op === "Q")
          return {
            x: i - x,
            y: j - y,
            curve: { type: "quadratic", x1: u - x, y1: v - y },
          };
        return { x: u - x, y: v - y, moveTo: op === "M" };
      });
      slide.addShape(deck.ShapeType.custGeom, {
        x: 0.66 + x,
        y: top + y,
        w: Math.max(0.001, r - x),
        h: Math.max(0.001, b - y),
        points,
        fill: { ...s.fill },
        line: {
          ...s.line,
          width: s.width,
          dashType: s.dash ? "dash" : "solid",
        },
      });
    }
  }
  function xySpec(opt, headers) {
    const s = opt.series?.[0];
    if (
      opt.series?.length !== 1 ||
      s?.type !== "scatter" ||
      !s.data?.length ||
      s.data.length > 500 ||
      [opt.xAxis, opt.yAxis].some((a) => a?.type !== "value")
    )
      return;
    const bubble = typeof s.symbolSize === "function";
    const points = s.data.map((d) => (d.value || d).slice(0, bubble ? 3 : 2));
    if (
      points.some(
        (p) =>
          p.length !== (bubble ? 3 : 2) ||
          !p.every(Number.isFinite) ||
          (bubble && p[2] < 0),
      )
    )
      return;
    const offset = typeof s.data[0].name === "string" ? 1 : 0;
    return {
      points,
      names: s.data.map((d) => String(d.name || "")),
      axes: [
        opt.xAxis.name || headers[offset] || "X",
        opt.yAxis.name || headers[offset + 1] || "Y",
      ],
      bubble,
    };
  }
  function xyChart(slide, deck, s, top, t) {
    const data = s.axes.map((name, i) => ({
      name,
      values: s.points.map((p) => (p[i] === 0 ? "0" : p[i])),
    }));
    if (s.bubble)
      data[1].sizes = s.points.map((p) => (p[2] === 0 ? "0" : p[2]));
    slide.addChart(deck.ChartType[s.bubble ? "bubble" : "scatter"], data, {
      x: 0.66,
      y: top,
      w: 12,
      h: 4.8,
      chartColors: t.colors,
      showLegend: false,
      showCatAxisTitle: true,
      catAxisTitle: s.axes[0],
      showValAxisTitle: true,
      valAxisTitle: s.axes[1],
      lineSize: 0,
      lineDataSymbol: "circle",
      lineDataSymbolSize: 8,
      valGridLine: { color: "E6E7EA" },
      catGridLine: { color: "E6E7EA" },
    });
  }
  function matrix(slide, table, top, t) {
    const max = Math.max(1, ...table.rows.flatMap((r) => r.slice(1)));
    const rows = [
      table.columns.map((v) => v.split("（")[0]),
      ...table.rows,
    ].map((r, i) =>
      r.map((v, j) => {
        const header = !i || !j,
          base = i === 3 && j === 3;
        const fill = header ? t.colors[0] : base ? t.colors[1] : t.colors[0];
        return {
          text:
            v == null
              ? "—"
              : typeof v === "number"
                ? v.toLocaleString("zh-CN", { maximumFractionDigits: 2 })
                : String(v),
          options: {
            fill: {
              color: fill,
              transparency:
                header || base ? 0 : 94 - Math.round((42 * (v || 0)) / max),
            },
            color: header || base ? "FFFFFF" : t.ink || "193431",
            bold: header || base,
          },
        };
      }),
    );
    slide.addTable(rows, {
      x: 0.66,
      y: top,
      w: 12,
      h: 4.68,
      rowH: 0.78,
      margin: 0.04,
      align: "center",
      valign: "middle",
      fontSize: 13,
      fontFace: "PingFang SC",
      border: { color: "FFFFFF", pt: 2 },
      autoPage: false,
    });
  }
  // Use native rich-text point labels. The sheet still owns X, Y and size.
  function pointLabels(xml, names) {
    const labels = (names || [])
      .map((name, i) => {
        if (!name) return "";
        const label = new XMLSerializer().serializeToString(
          document.createTextNode(name),
        );
        return (
          '<c:dLbl><c:idx val="' +
          i +
          '"/><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr sz="1000"/><a:t>' +
          label +
          '</a:t></a:r></a:p></c:rich></c:tx><c:showVal val="0"/></c:dLbl>'
        );
      })
      .join("");
    return xml.replace("<c:dLbls>", () => "<c:dLbls>" + labels);
  }
  return { capture, draw, xySpec, xyChart, matrix, pointLabels };
})();
