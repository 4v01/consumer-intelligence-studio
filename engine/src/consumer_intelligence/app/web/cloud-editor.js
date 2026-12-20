// Read data only from local projects. Never mount or execute an imported document.
function openCloudEditor({
  body,
  q,
  el,
  status,
  insert,
  api,
  project,
  page,
  mapping,
  theme,
}) {
  body.innerHTML = `<div class="mtLine"><h2>词云</h2><input id="wcTitle" aria-label="词云标题" value="讨论关键词" maxlength="70"><button id="wcUndo">撤销</button><button id="wcLayout">重新排布</button><button id="wcPNG">PNG</button><button id="wcDone" class="mtPrimary">应用到 Deck</button></div>
<div class="mtLine"><select id="wcSource" aria-label="提词来源"><option value="paste">粘贴文本</option><option value="posts">项目主帖</option><option value="comments">导入评论</option><option value="snapshots">评论观测</option><option value="list">词与权重</option></select><input id="wcStop" aria-label="停用词" placeholder="停用词，空格分隔" value="这个 一个 就是 还是 真的 可以 我们 他们 没有"><label><input type="checkbox" id="wcUnique">按文档去重</label><button id="wcGenerate">自动生成</button><button id="wcImport">导入 HTML / JSON</button><input id="wcFile" type="file" hidden accept=".html,.json"></div>
<textarea rows="2" id="wcText" placeholder="粘贴要分词的文本，或选择项目主帖、评论及词权重表"></textarea>
<div class="mtLine" id="mtMap"></div>
<div class="wcWork"><div><canvas id="wcCanvas" width="1600" height="640" tabindex="0" aria-label="词云画布，拖拽或用方向键移动"></canvas><div class="mtLine"><span id="wcInfo"></span><label>主色<input id="wcColor" type="color"></label><label>底色<input id="wcBg" type="color"></label></div></div>
<div class="wcSide"><strong>逐词调整</strong><select id="wcSelect" aria-label="选词"></select><label>字号<input id="wcSize" type="range" min="10" max="360"></label><select id="wcFrame" aria-label="标注"><option value="none">无框线</option><option value="orange">橙色框</option><option value="cyan">青色框</option><option value="dashed">虚线圈</option></select><label><input id="wcLock" type="checkbox"> 锁定位置</label><button id="wcDelete">删除选中词</button><input id="wcTerm" placeholder="手动补词" maxlength="24"><input id="wcWeight" type="number" min="0" placeholder="权重（可选）"><button id="wcAdd">添加词</button></div></div>`;
  const cv = q("wcCanvas"),
    ctx = cv.getContext("2d"),
    pick = q("wcSelect"),
    src = q("wcSource"),
    input = q("wcText");
  let model = structuredClone(
      page?.model || {
        words: [],
        color: { rose: "#903860", jade: "#12665d" }[theme] || "#444eac",
        bg: "#ffffff",
        source: "",
      },
    ),
    index = 0,
    drag,
    history = [],
    request = 0;
  const shapeTool = cloudShape({
    q,
    el,
    model: () => model,
    save,
    sync,
    status,
    box,
    freePack: (words) => pack(words, true),
    intersects: (a, b) => intersects(a, b),
  });
  if (page) q("wcTitle").value = page.title;
  if (!project)
    for (const opt of src.options)
      opt.disabled = !["paste", "list"].includes(opt.value);
  function source() {
    const manual = ["paste", "list"].includes(src.value);
    input.hidden = !manual;
    input.placeholder =
      src.value === "list"
        ? "每行一词，末尾用空格或制表符分隔权重"
        : "粘贴文本即可自动提词。也可从项目、底表或本地工程读取。";
    q("wcUnique").disabled = manual;
    q("wcStop").disabled = src.value === "list";
  }
  src.onchange = source;
  source();
  function save() {
    history.push([structuredClone(model), index]);
    if (history.length > 35) history.shift();
  }
  function box(w) {
    ctx.font =
      "900 " + w.size + "px 'PingFang SC','Noto Sans CJK SC',sans-serif";
    if (w.geometry)
      return {
        width: Math.min(1560, w.size * w.geometry[0]),
        height: Math.min(610, w.size * w.geometry[1]),
      };
    return {
      width: Math.min(1560, ctx.measureText(w.term).width + w.size * 0.17 + 16),
      height: w.size * 1.17 + 10,
    };
  }
  function bound(w) {
    const b = box(w);
    w.x = Math.max(b.width / 2 + 5, Math.min(1595 - b.width / 2, w.x));
    w.y = Math.max(b.height / 2 + 5, Math.min(635 - b.height / 2, w.y));
    return { ...b, x: w.x, y: w.y };
  }
  const intersects = (a, b) =>
    Math.abs(a.x - b.x) < (a.width + b.width) / 2 - 0.01 &&
    Math.abs(a.y - b.y) < (a.height + b.height) / 2 - 0.01;
  function pack(words, free = false) {
    if (!free && model.shape) return shapeTool.layout(words, model.shape);
    const occupied = words.filter((w) => w.lock).map(bound);
    for (const w of words
      .filter((w) => !w.lock)
      .sort((a, b) => b.size - a.size)) {
      let placed = false;
      while (!placed) {
        const b = box(w);
        for (let i = 0; i < 2100; i++) {
          const t = i * 0.48,
            r = 8 * Math.sqrt(i),
            x = 800 + r * 2.42 * Math.cos(t),
            y = 320 + r * Math.sin(t);
          if (
            x < b.width / 2 + 6 ||
            1600 - x < b.width / 2 + 6 ||
            y < b.height / 2 + 6 ||
            640 - y < b.height / 2 + 6
          )
            continue;
          const a = { x, y, ...b };
          if (!occupied.some((u) => intersects(a, u))) {
            w.x = x;
            w.y = y;
            occupied.push(a);
            placed = true;
            break;
          }
        }
        if (!placed) {
          if (w.size <= 12) throw Error("画布空间不足，请减少词数或解锁后重试");
          w.size = Math.max(12, Math.floor(w.size * 0.88));
        }
      }
    }
  }
  function replace(rows, source) {
    if (!rows.length) throw Error("没有可用词条");
    const list = rows.slice(0, 80);
    if (
      list.some(
        ([t, v]) => !t || t.length > 40 || !(v > 0) || !Number.isFinite(v),
      )
    )
      throw Error("词条最长 40 字，权重须为正数");
    const max = Math.max(...list.map((r) => r[1]));
    const words = list.map(([term, value], i) => ({
      term,
      value,
      size: Math.round(
        18 +
          Math.sqrt(value / max) * Math.min(178, 640 / Math.sqrt(list.length)),
      ),
      style: "none",
      lock: false,
    }));
    pack(words);
    save();
    model.words = words;
    model.source = source + (rows.length > 80 ? " · 前 80" : "");
    index = 0;
    sync();
  }
  function draw(clean = false) {
    ctx.fillStyle = model.bg;
    ctx.fillRect(0, 0, 1600, 640);
    shapeTool.render(ctx, clean);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    const boxes = [];
    let overlaps = 0;
    let outside = 0;
    model.words.forEach((w, i) => {
      const b = bound(w);
      if (!shapeTool.inside(b)) outside++;
      if (boxes.some((a) => intersects(a, b))) overlaps++;
      boxes.push(b);
      ctx.fillStyle = model.color;
      ctx.fillText(
        w.term,
        w.x,
        w.y,
        w.geometry ? b.width * 0.965 : b.width - 12,
      );
      const rect = () =>
        ctx.strokeRect(
          w.x - b.width / 2,
          w.y - b.height / 2,
          b.width,
          b.height,
        );
      ctx.lineWidth = model[w.style + "Width"] || 4;
      ctx.strokeStyle =
        model[w.style] ||
        { orange: "#ce7841", cyan: "#1babc2", dashed: "#272b36" }[w.style];
      if (w.style === "dashed") {
        ctx.setLineDash(model.dash || [14, 9]);
        ctx.beginPath();
        ctx.ellipse(w.x, w.y, b.width / 2, b.height / 2, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      if (["cyan", "orange"].includes(w.style)) rect();
      if (!clean && i === index) {
        ctx.lineWidth = 2;
        ctx.strokeStyle = "#9187ed";
        ctx.setLineDash([6, 4]);
        rect();
        ctx.setLineDash([]);
      }
    });
    if (!model.words.length) {
      ctx.font = "32px sans-serif";
      ctx.fillStyle = "#687493";
      ctx.fillText("从文本、底表或工程生成词云", 800, 320);
    }
    q("wcDone").disabled = q("wcPNG").disabled =
      !model.words.length || !!outside;
    if (outside) status("有词超出轮廓，请移回剪影内，或解锁后重新排布。");
    q("wcInfo").textContent =
      (outside ? outside + " 个词超出剪影 · " : "") +
      model.words.length +
      " 词　·　" +
      (overlaps ? overlaps + " 处可能重叠" : "无重叠") +
      "　" +
      model.source;
  }
  function sync() {
    shapeTool.reset();
    const w = model.words[index];
    pick.replaceChildren();
    model.words.forEach((w, i) =>
      pick.add(new Option(w.term + " · " + (w.value ?? "补词"), i)),
    );
    pick.selectedIndex = index;
    for (const id of [
      "wcDone",
      "wcPNG",
      "wcSize",
      "wcDelete",
      "wcFrame",
      "wcLock",
      "wcLayout",
    ])
      q(id).disabled = !w;
    q("wcUndo").disabled = !history.length;
    q("wcColor").value = model.color;
    q("wcBg").value = model.bg;
    if (w) {
      q("wcSize").value = w.size;
      q("wcFrame").value = w.style;
      q("wcLock").checked = w.lock;
    }
    status(
      "拖动或用方向键微调，Shift 加速。框线与字号只影响展示。手动补词单独标记。",
    );
    draw();
  }
  function attempt(fn) {
    try {
      fn();
    } catch (e) {
      status(e.message);
    }
  }
  mapping((rows, label) => replace(rows, label));
  q("wcGenerate").onclick = async () => {
    const id = ++request;
    try {
      if (src.value === "list") {
        const counts = new Map();
        for (const line of input.value.trim().split(/\r?\n/)) {
          const match = line.trim().match(/^(.+?)[\s,，]+([\d.]+)$/);
          if (!match) throw Error("请按「词语 权重」逐行输入");
          counts.set(match[1], (counts.get(match[1]) || 0) + Number(match[2]));
        }
        return replace(
          [...counts].sort((a, b) => b[1] - a[1]),
          "手工词表",
        );
      }
      status("本机分词中…");
      const res = await api({
        mode: "terms",
        project,
        source: src.value,
        text: input.value,
        stop: q("wcStop").value,
        unique: !input.hidden ? false : q("wcUnique").checked,
      });
      if (id === request && cv.isConnected) replace(res.words, res.source);
    } catch (e) {
      status(e.message);
    }
  };
  q("wcImport").onclick = () => q("wcFile").click();
  q("wcFile").onchange = async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    e.target.value = "";
    try {
      if (f.size > 3000000) throw Error("工程超过 3 MB");
      const raw = await f.text(),
        match = raw.match(
          /<script\b[^>]*\bid=["']project-data["'][^>]*>([\s\S]*?)<\/script>/i,
        );
      const p = JSON.parse(match ? match[1] : raw);
      if (
        !Array.isArray(p.words) ||
        !p.words.length ||
        p.words.length > 300 ||
        !(p.width > 0 && p.height > 0)
      )
        throw Error("不支持的工程结构");
      const scale = Math.min(1580 / p.width, 620 / p.height);
      const words = p.words.map((w) => {
        const ratio = w.fontSize / (w.baseSize || w.fontSize);
        const x =
            (w.x + ((w.baseWidth || w.w) * ratio) / 2 - p.width / 2) * scale +
            800,
          y =
            (w.y + ((w.baseHeight || w.h) * ratio) / 2 - p.height / 2) * scale +
            320;
        if (
          ![x, y, w.fontSize, scale].every(Number.isFinite) ||
          typeof w.term !== "string" ||
          !w.term ||
          w.term.length > 60
        )
          throw Error("词条数据不完整");
        const size = Math.min(
          360,
          Math.max(10, Math.round(w.fontSize * scale)),
        );
        if (
          !(
            w.fontSize > 0 &&
            (w.baseWidth || w.w) > 0 &&
            (w.baseHeight || w.h) > 0 &&
            ratio > 0
          )
        )
          throw Error("词框尺寸无效");
        return {
          geometry: [
            ((w.baseWidth || w.w) * ratio * scale) / size,
            ((w.baseHeight || w.h) * ratio * scale) / size,
          ],
          term: w.term,
          x,
          y,
          size,
          style: ["orange", "cyan", "dashed"].includes(w.style)
            ? w.style
            : "none",
          value: Number.isFinite(w.buzz) ? w.buzz : null,
          lock: !!w.locked,
          manual: !!w.derived,
        };
      });
      save();
      model = {
        words,
        color: "#444eac",
        bg: "#ffffff",
        source: "本地词云工程",
      };
      for (const [dst, key] of Object.entries({
        color: "textColor",
        bg: "background",
        orange: "orange",
        cyan: "cyan",
        dashed: "black",
      }))
        if (/^#[0-9a-f]{6}$/i.test(p[key])) model[dst] = p[key];
      for (const key of ["orangeWidth", "cyanWidth", "dashedWidth"])
        if (Number.isFinite(p[key]))
          model[key] = Math.max(1, Math.min(12, p[key] * scale));
      const dash = String(p.dashArray || "")
        .split(/[, ]+/)
        .map(Number);
      if (dash.length <= 8 && dash.every((x) => x > 0 && x <= 100))
        model.dash = dash.map((v) => v * scale);
      index = 0;
      sync();
    } catch (e) {
      status("导入失败 · " + e.message);
    }
  };
  pick.onchange = () => {
    index = pick.selectedIndex;
    sync();
  };
  q("wcUndo").onclick = () => {
    if (history.length) {
      [model, index] = history.pop();
      sync();
    }
  };
  q("wcLayout").onclick = () =>
    attempt(() => {
      const words = structuredClone(model.words);
      pack(words);
      save();
      model.words = words;
      sync();
    });
  q("wcAdd").onclick = () => {
    const term = q("wcTerm").value.trim(),
      n = q("wcWeight").value;
    if (
      !term ||
      model.words.length >= 300 ||
      model.words.some((w) => w.term === term) ||
      (n && !(Number(n) > 0))
    )
      return status("请检查重名、空词、数量上限和权重");
    save();
    index =
      model.words.push({
        term,
        value: n ? Number(n) : null,
        size: 47,
        x: 800,
        y: 320,
        style: "none",
        manual: true,
        lock: false,
      }) - 1;
    q("wcTerm").value = "";
    q("wcWeight").value = "";
    sync();
  };
  q("wcDelete").onclick = () => {
    save();
    model.words.splice(index, 1);
    index = Math.max(0, index - 1);
    sync();
  };
  for (const [id, key] of [
    ["wcFrame", "style"],
    ["wcLock", "lock"],
    ["wcSize", "size"],
    ["wcColor", "color"],
    ["wcBg", "bg"],
  ]) {
    q(id).oninput = (e) => {
      save();
      const obj = ["color", "bg"].includes(key) ? model : model.words[index];
      if (key === "size") delete obj.preferred;
      obj[key] =
        key === "size"
          ? +e.target.value
          : key === "lock"
            ? e.target.checked
            : e.target.value;
      draw();
      q("wcUndo").disabled = false;
    };
  }
  const point = (e) => [
    (e.offsetX * 1600) / cv.clientWidth,
    (e.offsetY * 640) / cv.clientHeight,
  ];
  cv.onpointerdown = (e) => {
    const [x, y] = point(e);
    const i = model.words.findLastIndex((w) => {
      const b = box(w);
      return (
        Math.abs(w.x - x) <= b.width / 2 && Math.abs(w.y - y) <= b.height / 2
      );
    });
    if (i < 0) return;
    index = i;
    sync();
    const w = model.words[i];
    if (!w.lock) {
      save();
      drag = [w.x - x, w.y - y];
      cv.setPointerCapture(e.pointerId);
    }
  };
  cv.onpointermove = (e) => {
    if (drag) {
      const [x, y] = point(e),
        w = model.words[index];
      w.x = x + drag[0];
      w.y = y + drag[1];
      draw();
    }
  };
  cv.onlostpointercapture = () => {
    drag = null;
    sync();
  };
  cv.onkeydown = (e) => {
    const w = model.words[index];
    if (!w || w.lock || !e.key.startsWith("Arrow")) return;
    e.preventDefault();
    save();
    const k = e.shiftKey ? 10 : 1;
    w.x += k * ((e.key === "ArrowRight") - (e.key === "ArrowLeft"));
    w.y += k * ((e.key === "ArrowDown") - (e.key === "ArrowUp"));
    sync();
  };
  function wordLayers() {
    ctx.fillStyle = model.bg;
    ctx.fillRect(0, 0, 1600, 640);
    shapeTool.render(ctx, true);
    const underlay = cv.toDataURL();
    const scale = 12 / 1600;
    const graphics = model.words.map((w) => {
      const b = bound(w);
      const stroke =
        model[w.style] ||
        { orange: "#ce7841", cyan: "#1babc2", dashed: "#272b36" }[w.style];
      const frame = stroke
        ? {
            color: stroke.slice(1),
            dash: w.style === "dashed",
            width: (model[w.style + "Width"] || 4) * scale * 72,
          }
        : undefined;
      return {
        text: w.term,
        x: w.x * scale,
        y: w.y * scale,
        w: b.width * scale,
        h: b.height * scale,
        size: w.size * scale * 72,
        bold: true,
        rotate: 0,
        fill: { color: model.color.slice(1), transparency: 0 },
        frame,
      };
    });
    draw();
    return { underlay, graphics };
  }
  function png() {
    draw(true);
    const data = cv.toDataURL();
    draw();
    return data;
  }
  q("wcPNG").onclick = () => {
    const a = el("a");
    a.href = png();
    a.download = "Studio-Cloud.png";
    a.click();
  };
  q("wcDone").onclick = () =>
    insert({
      tool: "cloud",
      model,
      title: q("wcTitle").value.trim() || "讨论关键词",
      chartName: "词云",
      caption: "共 " + model.words.length + " 个展示词，字号可人工调整。",
      source: model.source || "手动补词",
      img: png(),
      ...wordLayers(),
      table: {
        columns: ["词语", "权重", "性质", "字号", "标注"],
        rows: model.words.map((w) => [
          w.term,
          w.value,
          w.manual ? "补词" : "来源词",
          w.size,
          w.style,
        ]),
      },
    });
  sync();
}
