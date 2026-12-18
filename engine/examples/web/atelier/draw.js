import { cards } from "./cards.js";

const tau = Math.PI * 2;
const key = "studio.clair.v1";
const numerals =
  "0 I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI".split(
    " ",
  );
let memory;
function today() {
  const d = new Date();
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()]
    .map((n) => String(n).padStart(2, "0"))
    .join("-");
}
function saved(day) {
  let item = memory;
  try {
    item = JSON.parse(localStorage.getItem(key)) ?? memory;
  } catch {}
  return item?.day === day && Number.isInteger(item.index) && cards[item.index]
    ? item
    : null;
}
function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  return c.getContext("2d");
}
function star(c, x, y, r) {
  c.beginPath();
  c.moveTo(x, y - r);
  for (let i = 0; i < 4; i++) {
    const a = (i * tau) / 4;
    c.quadraticCurveTo(x, y, x + r * Math.cos(a), y + r * Math.sin(a));
  }
  c.fill();
}
function frame(c, d, r = 25) {
  c.beginPath();
  c.roundRect(d, d, 600 - 2 * d, 1000 - 2 * d, r);
}
function gild(c) {
  const g = c.createLinearGradient(0, 0, 500, 980);
  ["#cc9862", "#fff6be", "#cd995d", "#ffefbb", "#bc8951"].forEach((v, i) =>
    g.addColorStop(i / 4, v),
  );
  c.strokeStyle = c.fillStyle = g;
}
function back() {
  const c = canvas(600, 1000);
  frame(c, 4, 34);
  c.clip();
  const sky = c.createLinearGradient(0, 0, 600, 1000);
  sky.addColorStop(0, "#142343");
  sky.addColorStop(0.55, "#333967");
  sky.addColorStop(1, "#152848");
  c.fillStyle = sky;
  c.fillRect(0, 0, 600, 1000);
  gild(c);
  for (const d of [7, 24, 34]) {
    frame(c, d);
    c.lineWidth = d === 7 ? 9 : 2;
    c.stroke();
  }
  c.translate(300, 500);
  c.lineWidth = 2;
  for (let i = 0; i < 2; i++) {
    c.beginPath();
    c.arc(0, -429, 212, 0.18, Math.PI - 0.18);
    c.stroke();
    c.beginPath();
    c.arc(0, -445, 212, 0.18, Math.PI - 0.18);
    c.stroke();
    for (let j = -2; j <= 2; j++)
      star(c, j * 96, -387 + 13 * j * j, j === 0 ? 35 : 14);
    for (const side of [-1, 1]) {
      c.save();
      c.scale(side, 1);
      c.beginPath();
      c.moveTo(238, -407);
      c.bezierCurveTo(120, -328, 234, -262, 116, -176);
      c.stroke();
      for (let j = 0; j < 6; j++) {
        c.beginPath();
        c.ellipse(
          174 + 13 * Math.sin(j),
          -365 + 31 * j,
          9,
          26,
          j % 2 ? 0.95 : -0.95,
          0,
          tau,
        );
        c.stroke();
      }
      c.restore();
    }
    c.rotate(Math.PI);
  }
  for (let i = 0; i < 72; i++) {
    c.rotate(tau / 72);
    c.beginPath();
    c.moveTo(0, 122);
    c.lineTo(0, i % 3 ? 159 : 181);
    c.stroke();
  }
  for (const r of [108, 116, 194, 203]) {
    c.beginPath();
    c.arc(0, 0, r, 0, tau);
    c.stroke();
  }
  star(c, 0, 0, 97);
  c.rotate(Math.PI / 4);
  star(c, 0, 0, 61);
  return c.canvas;
}
async function front(index) {
  const [id, , title] = cards[index];
  const c = canvas(600, 1000);
  const img = new Image();
  img.src = "/atelier/" + id + ".jpg";
  frame(c, 4, 34);
  c.clip();
  c.fillStyle = "#fff2d6";
  c.fillRect(0, 0, 600, 1000);
  c.save();
  c.beginPath();
  c.roundRect(30, 32, 540, 815, [245, 245, 8, 8]);
  c.clip();
  try {
    await img.decode();
    const scale = Math.max(540 / img.width, 815 / img.height);
    const w = img.width * scale,
      h = img.height * scale;
    c.drawImage(img, 300 - w / 2, 440 - h / 2, w, h);
  } catch {
    c.drawImage(back(), 0, -60);
  }
  c.restore();
  gild(c);
  c.lineWidth = 7;
  frame(c, 9);
  c.stroke();
  c.lineWidth = 3;
  frame(c, 21);
  c.stroke();
  c.beginPath();
  c.arc(300, 845, 44, 0, tau);
  c.fillStyle = "#222946";
  c.fill();
  c.stroke();
  c.textAlign = "center";
  c.fillStyle = "#ffe7ae";
  c.font = "32px Georgia";
  c.fillText(numerals[index], 300, 856);
  c.font = "italic 53px Georgia,serif";
  c.fillStyle = "#242846";
  c.fillText(title, 300, 952, 508);
  return c.canvas;
}

// Transparent render target. Buttons provide keyboard and pointer interaction.
async function scene(stage, reverse) {
  const T = await import("/three.module.min.js");
  const surface = document.createElement("canvas");
  const context = surface.getContext("webgl2", {
    alpha: true,
    antialias: true,
  });
  if (!context) return null;
  const renderer = new T.WebGLRenderer({
    canvas: surface,
    context,
    alpha: true,
    antialias: true,
  });
  renderer.setSize(1548, 900, false);
  stage.prepend(surface);
  const world = new T.Scene();
  const camera = new T.PerspectiveCamera(30, 1.72, 1, 100);
  camera.position.z = 5 / Math.tan(Math.PI / 12);
  const geo = new T.BoxGeometry(4.32, 7.2, 0.055);
  const edge = new T.MeshBasicMaterial({ color: 0xe6bd82 });
  function material(image) {
    const map = new T.CanvasTexture(image);
    map.colorSpace = T.SRGBColorSpace;
    return new T.MeshBasicMaterial({ map, transparent: true, alphaTest: 0.2 });
  }
  const cover = material(reverse);
  const meshes = [-1, 0, 1].map((x) => {
    const m = new T.Mesh(geo, [edge, edge, edge, edge, cover, cover]);
    world.add(m);
    return m;
  });
  let face, raf;
  function paint(slot = -1, t = 0) {
    meshes.forEach((m, i) => {
      const x = i - 1;
      const chosen = i === slot;
      const rest = chosen ? 1 - t : 1;
      m.position.set(
        x * 5.25 * rest,
        -0.32 * x * x * rest,
        chosen ? 1.2 * Math.sin(Math.PI * t) : 0,
      );
      m.rotation.set(
        chosen ? -0.16 * Math.sin(Math.PI * t) : 0,
        chosen ? t * Math.PI : 0,
        -x * 0.105 * rest,
      );
      m.scale.setScalar(chosen ? 1 + 0.24 * t : Math.max(0.001, 1 - 2 * t));
      m.visible = chosen || t < 0.5;
    });
    renderer.render(world, camera);
  }
  paint();
  return {
    hover(slot) {
      if (face) return;
      paint();
      if (slot < 0) return;
      meshes[slot].position.y += 0.2;
      meshes[slot].rotation.y = -0.12;
      meshes[slot].scale.setScalar(1.035);
      renderer.render(world, camera);
    },
    turn(slot, image, animate, done) {
      face = material(image);
      meshes[slot].material[5] = face;
      const start = performance.now();
      function step(now) {
        const t = animate ? Math.min(1, (now - start) / 1050) : 1;
        paint(slot, t * t * (3 - 2 * t));
        if (t < 1) raf = requestAnimationFrame(step);
        else done();
      }
      step(start);
    },
    dispose() {
      cancelAnimationFrame(raf);
      for (const m of [edge, cover, face]) {
        m?.map?.dispose();
        m?.dispose();
      }
      geo.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}

export async function draw() {
  if (document.querySelector(".clair")) return;
  const box = document.createElement("dialog");
  box.className = "clair";
  box.setAttribute("aria-labelledby", "clairTitle");
  box.innerHTML = `<button class="auRevoir" aria-label="关闭塔罗">×</button>
    <div class="jour">LE TAROT <b>✧</b> DE GIVERNY</div>
    <h2 id="clairTitle">今天，哪一张在等你？</h2>
    <div class="tableau"></div>
    <div class="verse" aria-live="polite">想着一件小事，选一张牌。</div>
    <div class="sign"></div>`;
  document.body.append(box);
  const stage = box.querySelector(".tableau"),
    verse = box.querySelector(".verse"),
    sign = box.querySelector(".sign");
  sign.textContent = today().replaceAll("-", "  ·  ") + "　✧　每日一签";
  box.querySelector("button").onclick = () => box.close();
  let view;
  box.onclose = () => {
    view?.dispose();
    box.remove();
  };
  box.showModal();
  const dust = canvas(1200, 698);
  dust.canvas.className = "dust";
  dust.fillStyle = "#ffdf9d";
  for (let i = 0; i < 142; i++) {
    dust.globalAlpha = 0.2 + Math.random() * 0.7;
    star(
      dust,
      Math.random() * 1200,
      Math.random() * 698,
      Math.random() * 6 + 1,
    );
  }
  stage.append(dust.canvas);
  const reverse = back();
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    view = await scene(stage, reverse).catch(() => null);
  }
  if (!box.open) {
    view?.dispose();
    return;
  }
  const buttons = [];
  let busy = false;
  // Deal three distinct faces before the visitor picks a card.
  const deck = cards.map((_, i) => i);
  const deal = Array.from(
    crypto.getRandomValues(new Uint32Array(3)),
    (seed) => deck.splice(seed % deck.length, 1)[0],
  );
  function paper(image, x) {
    const img = document.createElement("img");
    img.alt = "";
    img.className = "paper";
    img.src = image.toDataURL();
    img.style.left = 50 + x * 30.5 + "%";
    img.style.transform = "translate(-50%,-50%) rotate(" + x * 6 + "deg)";
    if (!x && stage.classList.contains("read")) img.style.height = "89%";
    stage.append(img);
  }
  async function reveal(slot, previous) {
    if (busy) return;
    busy = true;
    buttons.forEach((b) => b.remove());
    const day = today();
    const choose = () => {
      const existing = saved(day);
      if (existing) return existing;
      memory = { day, index: deal[slot] };
      try {
        localStorage.setItem(key, JSON.stringify(memory));
      } catch {}
      return memory;
    };
    const item =
      previous ||
      (await (navigator.locks
        ? navigator.locks.request(key, choose)
        : choose()));
    const image = await front(item.index);
    if (!box.open) return;
    const [, name, , art, text] = cards[item.index];
    const finish = () => {
      stage.classList.add("read");
      box.querySelector("h2").textContent = name;
      verse.textContent = text;
      const date = document.createElement("span");
      date.textContent = item.day;
      sign.replaceChildren("Claude Monet　·　" + art + "　✧　", date);
    };
    if (view) view.turn(slot, image, !previous, finish);
    else {
      stage.querySelectorAll(".paper").forEach((i) => i.remove());
      finish();
      paper(image, 0);
    }
  }
  const prior = saved(today());
  if (prior) return reveal(1, prior);
  [-1, 0, 1].forEach((x, i) => {
    if (!view) paper(reverse, x);
    const button = document.createElement("button");
    button.className = "pick";
    button.setAttribute("aria-label", "选第" + (i + 1) + "张牌");
    button.style.left = 35.5 + 30.5 * x + "%";
    button.style.transform = "rotate(" + x * 6 + "deg)";
    button.onfocus = button.onpointerenter = () => view?.hover(i);
    button.onblur = button.onpointerleave = () => view?.hover(-1);
    button.onclick = () => reveal(i);
    stage.append(button);
    buttons.push(button);
  });
}
