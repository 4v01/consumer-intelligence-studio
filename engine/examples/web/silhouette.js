// Compact binary silhouette; neither the filename nor the source pixels enter a draft.
function cloudShape({
  q,
  el,
  model,
  save,
  sync,
  status,
  box,
  freePack,
  intersects,
}) {
  const bar = el("div");
  bar.className = "mtLine";
  bar.id = "shapeBar";
  bar.innerHTML = `<b>剪影</b><select id="shKind" aria-label="轮廓"><option value="">自由布局</option><option value="heart">心形</option><option value="gem">钻石</option><option value="photo">产品图</option></select>
 <button id="shLoad">导入产品图</button><input id="shFile" hidden type="file" accept="image/png,image/jpeg,image/webp">
 <select aria-label="前景提取" id="shMode"><option value="auto">自动提取</option><option value="alpha">透明背景</option><option value="dark">浅底深物</option><option value="light">深底浅物</option></select>
 <label>阈值<input id="shCut" type="range" min="1" max="254" value="210"></label>
 <label><input type="checkbox" id="shTint" checked> 保留淡底</label><button id="shApply">应用轮廓</button>`;
  q("wcCanvas").closest(".wcWork").before(bar);
  const W = 400,
    H = 160,
    S = W + 1;
  let photo = null,
    cache;
  const kind = q("shKind"),
    mode = q("shMode"),
    cut = q("shCut"),
    tint = q("shTint");
  function bitmap(w, h) {
    const c = el("canvas");
    c.width = w;
    c.height = h;
    return c.getContext("2d", { willReadFrequently: true });
  }
  function encode() {
    const work = bitmap(W, H);
    if (kind.value === "photo") {
      if (!photo) throw Error("请先导入 PNG、JPEG 或 WebP 产品图");
      const { width, height } = photo;
      const raw = photo.getContext("2d").getImageData(0, 0, width, height).data;
      const corners = [0, width - 1, (height - 1) * width, width * height - 1];
      const dark =
        corners.filter(
          (i) => raw[4 * i] + raw[4 * i + 1] + raw[4 * i + 2] < 384,
        ).length >= 3;
      const auto = raw.some((v, i) => i % 4 === 3 && v < 32)
        ? "alpha"
        : dark
          ? "light"
          : "dark";
      const type = mode.value === "auto" ? auto : mode.value;
      const pixels = bitmap(width, height),
        mask = pixels.createImageData(width, height);
      let left = width,
        top = height,
        right = -1,
        bottom = -1;
      for (let y = 0; y < height; y++)
        for (let x = 0; x < width; x++) {
          const i = (y * width + x) * 4,
            a = raw[i + 3],
            l = 0.2126 * raw[i] + 0.7152 * raw[i + 1] + 0.0722 * raw[i + 2];
          if (
            type === "alpha"
              ? a > +cut.value
              : a > 20 &&
                (type === "dark"
                  ? l < +cut.value
                  : l > (mode.value === "auto" ? 255 - cut.value : +cut.value))
          ) {
            mask.data[i + 3] = 255;
            left = Math.min(left, x);
            right = Math.max(right, x);
            top = Math.min(top, y);
            bottom = Math.max(bottom, y);
          }
        }
      if (right < left) throw Error("未找到前景，请更换提取方式或调整阈值");
      pixels.putImageData(mask, 0, 0);
      const w = right - left + 1,
        h = bottom - top + 1,
        k = Math.min((W - 10) / w, (H - 8) / h);
      work.drawImage(
        pixels.canvas,
        left,
        top,
        w,
        h,
        (W - w * k) / 2,
        (H - h * k) / 2,
        w * k,
        h * k,
      );
    } else {
      const path =
        kind.value === "gem"
          ? "M50 48 L120 6 H280 L350 48 L200 155 Z"
          : "M200 156 C174 140 80 96 88 46 C94 -2 159 -11 200 32 C241 -11 306 -2 312 46 C320 96 226 140 200 156 Z";
      work.fill(new Path2D(path));
    }
    const data = work.getImageData(0, 0, W, H).data,
      bytes = new Uint8Array((W * H) / 8);
    for (let i = 0; i < W * H; i++)
      if (data[4 * i + 3] >= 128) bytes[i >> 3] |= 1 << (i % 8);
    return {
      bits: btoa(String.fromCharCode(...bytes)),
      kind: kind.value,
      tint: tint.checked,
    };
  }
  function geometry(shape) {
    if (cache?.bits === shape.bits) return cache;
    const bytes = atob(shape.bits),
      sum = new Int32Array(S * (H + 1)),
      points = [],
      bg = bitmap(W, H);
    const pixels = bg.createImageData(W, H);
    for (let i = 0; i < W * H; i++) {
      const x = i % W,
        y = Math.floor(i / W),
        j = (y + 1) * S + x + 1,
        on = (bytes.charCodeAt(i >> 3) >> (i % 8)) & 1;
      sum[j] = on + sum[j - 1] + sum[j - S] - sum[j - S - 1];
      if (on) {
        points.push([x * 4 + 2, y * 4 + 2]);
        pixels.data[4 * i + 3] = 255;
      }
    }
    bg.putImageData(pixels, 0, 0);
    if (points.length < 120) throw Error("可用轮廓太小，请使用更清晰的剪影");
    function fits(x, y, b) {
      const l = Math.floor((x - b.width / 2 - 2) / 4),
        r = Math.ceil((x + b.width / 2 + 2) / 4),
        u = Math.floor((y - b.height / 2 - 2) / 4),
        d = Math.ceil((y + b.height / 2 + 2) / 4);
      return (
        l >= 0 &&
        r <= W &&
        u >= 0 &&
        d <= H &&
        sum[d * S + r] - sum[d * S + l] - sum[u * S + r] + sum[u * S + l] ===
          (r - l) * (d - u)
      );
    }
    cache = { bits: shape.bits, points, bg, fits };
    return cache;
  }
  function layout(words, shape) {
    const { points, fits } = geometry(shape);
    const taken = [];
    for (const w of words.filter((w) => w.lock)) {
      const b = box(w);
      if (!fits(w.x, w.y, b))
        throw Error("锁定词「" + w.term + "」超出剪影，请先解锁");
      taken.push({ ...b, x: w.x, y: w.y });
    }
    const movable = words
      .filter((w) => !w.lock)
      .sort((a, b) => (b.preferred || b.size) - (a.preferred || a.size));
    const area = movable.reduce((s, w) => {
      const b = box({ ...w, size: w.preferred || w.size });
      return s + b.width * b.height;
    }, 0);
    const ratio = Math.min(
      1,
      Math.sqrt((points.length * 16 * 0.59) / (area || 1)),
    );
    for (const [i, w] of movable.entries()) {
      w.preferred ??= w.size;
      w.size = Math.max(10, Math.floor(w.preferred * ratio));
      let placed = false;
      while (!placed) {
        const b = box(w);
        let best,
          score = -Infinity;
        for (let j = 0; j < Math.min(9000, points.length); j++) {
          const [x, y] =
            points[
              (Math.floor(((j * 0.61803398875) % 1) * points.length) +
                i * 137) %
                points.length
            ];
          if (!fits(x, y, b)) continue;
          const a = { x, y, ...b };
          if (taken.some((o) => intersects(a, o))) continue;
          const merit =
            i === 0
              ? -Math.hypot(x - 800, y - 320)
              : Math.min(...taken.map((o) => Math.hypot(x - o.x, y - o.y)));
          if (merit > score) {
            score = merit;
            best = a;
          }
          if (j > 350 && best) break;
        }
        if (best) {
          w.x = best.x;
          w.y = best.y;
          taken.push(best);
          placed = true;
        } else if (w.size <= 10)
          throw Error("剪影装不下全部词，请减少词数、放宽阈值或使用较厚的轮廓");
        else w.size = Math.max(10, Math.floor(w.size * 0.89));
      }
    }
  }
  function render(ctx, clean) {
    const shape = model().shape;
    if (!shape) return;
    const { bg } = geometry(shape);
    if (!shape.tint && clean) return;
    bg.globalCompositeOperation = "source-in";
    bg.fillStyle = model().color;
    bg.fillRect(0, 0, W, H);
    ctx.save();
    ctx.globalAlpha = shape.tint ? 0.105 : 0.055;
    ctx.drawImage(bg.canvas, 0, 0, 1600, 640);
    ctx.restore();
  }
  function apply() {
    try {
      const m = model(),
        shape = kind.value ? encode() : null;
      const words = structuredClone(m.words);
      if (shape) layout(words, shape);
      else {
        for (const w of words) {
          w.size = w.preferred || w.size;
          delete w.preferred;
        }
        freePack(words);
      }
      save();
      m.shape = shape;
      m.words = words;
      sync();
    } catch (e) {
      kind.value = model().shape?.kind || "";
      status(e.message);
    }
  }
  q("shLoad").onclick = () => q("shFile").click();
  q("shFile").onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    try {
      if (
        !["image/png", "image/webp", "image/jpeg"].includes(file.type) ||
        file.size > 16 * 1024 * 1024
      )
        throw Error("请使用 16 MB 内的 PNG、JPEG 或 WebP");
      const img = await createImageBitmap(file);
      const k = Math.min(1, 1500 / Math.max(img.width, img.height));
      const buf = bitmap(
        Math.max(1, Math.round(img.width * k)),
        Math.max(1, Math.round(img.height * k)),
      );
      buf.drawImage(img, 0, 0, buf.canvas.width, buf.canvas.height);
      img.close();
      photo = buf.canvas;
      kind.value = "photo";
      apply();
    } catch (e) {
      kind.value = model().shape?.kind || "";
      status(e.message);
    }
  };
  kind.onchange = () => {
    if (kind.value === "photo" && !photo) {
      kind.value = model().shape?.kind || "";
      q("shFile").click();
    } else apply();
  };
  q("shApply").onclick = apply;
  tint.onchange = () => {
    if (model().shape) {
      save();
      model().shape.tint = tint.checked;
      sync();
    }
  };
  return {
    render,
    layout,
    reset() {
      kind.value = model().shape?.kind || "";
      tint.checked = model().shape?.tint ?? true;
    },
    inside(b) {
      return !model().shape || geometry(model().shape).fits(b.x, b.y, b);
    },
  };
}
