// Original canvas studies. All geometry and brush marks are generated locally.
export const places = [
  ["蒙马特的清晨", "沿着石阶走到下一个转角。今天给一个没试过的念头十分钟。"],
  [
    "卢浮宫玻璃金字塔",
    "同一束光穿过不同的玻璃。把手边两件旧东西组合起来试试。",
  ],
  [
    "圣礼拜堂的玫瑰窗",
    "让彩色的光慢慢落下来。安静片刻，听听自己还没说出口的答案。",
  ],
  ["卢森堡公园的花圃", "花期各不相同。给你正在照料的事物多一点时间。"],
  [
    "星形广场凯旋门",
    "拱门有了支点，才留得出通道。今天把一条重要的边界说清楚。",
  ],
  [
    "西岱岛巴黎圣母院",
    "钟声里有几代人的经验。向一位信任的前辈请教一个具体问题。",
  ],
  ["艺术桥上的两把伞", "两把伞可以向彼此靠近。把想说的那句话说得简单一点。"],
  ["圣拉扎尔车站", "站台上有许多方向。先选一趟车，再去看沿途的风景。"],
  ["巴黎司法宫", "数一数石阶，慢一点下结论。给不同的声音同样的时间。"],
  ["圣马丁运河的孤灯", "一盏灯只需照亮脚边的路。今晚给自己留一段独处的时间。"],
  ["杜乐丽花园摩天轮", "当车厢升高，刚才的难题也换了角度。试试换个位置再看。"],
  ["亚历山大三世桥的金翼", "金色的羽翼也要落在坚实的桥墩上。温和地坚持一次。"],
  ["新桥倒影", "水里的巴黎上下颠倒。把问题反过来问一次。"],
  [
    "拉雪兹神父公墓的秋天",
    "旧叶落下，路又露了出来。为一件已经完成的事认真道别。",
  ],
  ["塞纳河双岸", "两岸不同，河水却向同一个方向流。给忙碌和休息各留一点空间。"],
  ["红磨坊的霓虹", "灯光越亮，越要看看是谁在牵着节奏。今晚有一件事可以不做。"],
  ["雷雨中的埃菲尔铁塔", "闪电照亮了铁架的缝隙。重新看一眼你最笃定的假设。"],
  ["星空下的战神广场", "把目光放远一点，挑一颗星，给那个愿望写下第一步。"],
  ["月下圣心堂", "月光只照亮了一面。把看见的和猜测的分开记下来。"],
  [
    "特罗卡德罗日出",
    "太阳从铁塔背后升起。把今天第一件开心的小事告诉喜欢的人。",
  ],
  [
    "晨钟里的巴黎圣母院",
    "新一天的钟声响起。带上昨天的经验，给自己一次重新选择的机会。",
  ],
  [
    "巴黎万国博览会之夜",
    "一程走完，在河边回望。把最想带去下一程的东西记下来。",
  ],
];

export function paintParis(ctx, id) {
  const c = document.createElement("canvas");
  c.width = 540;
  c.height = 816;
  const g = c.getContext("2d", { willReadFrequently: true });
  let seed = 1781 + id * 737;
  const rnd = () =>
    (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const pick = (a) => a[Math.floor(rnd() * a.length)];
  const palettes = [
    ["#619dbc", "#f5dcb0", "#ffb48b", "#4c5777", "#fff0bd", "#287585"],
    ["#323263", "#ac76a1", "#ffa77c", "#352f56", "#ffd894", "#545c98"],
    ["#0c214f", "#304a83", "#e79191", "#181c44", "#ffe6a2", "#224276"],
    ["#628f89", "#cfdeab", "#e9af72", "#254653", "#ffe6a5", "#42746d"],
    ["#292442", "#54507b", "#bb6470", "#211b39", "#f6ceb2", "#494372"],
  ];
  const phase = [
    0, 1, 2, 3, 0, 1, 1, 0, 3, 2, 1, 0, 3, 3, 0, 4, 4, 2, 2, 1, 0, 2,
  ][id];
  const [sky, mist, horizon, ink, gold, river] = palettes[phase];
  const night = phase === 2 || phase === 4;
  function rect(x, y, w, h, color) {
    g.fillStyle = color;
    g.fillRect(x, y, w, h);
  }
  function dot(x, y, r, color, h = r, angle = 0) {
    g.beginPath();
    g.ellipse(x, y, r, h, angle, 0, Math.PI * 2);
    g.fillStyle = color;
    g.fill();
  }
  function path(d, fill, stroke, w = 1) {
    const p = new Path2D(d);
    if (fill) {
      g.fillStyle = fill;
      g.fill(p);
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = w;
      g.stroke(p);
    }
  }
  const line = (x, y, u, v, color, w = 1) =>
    path("M" + x + " " + y + "L" + u + " " + v, null, color, w);
  function gradient(y, end, ...colors) {
    const grad = g.createLinearGradient(0, y, 0, end);
    colors.forEach((s, i) => grad.addColorStop(i / (colors.length - 1), s));
    return grad;
  }
  function around(x, y, n, fn) {
    g.save();
    g.translate(x, y);
    for (let i = 0; i < n; i++) {
      fn(i);
      g.rotate((2 * Math.PI) / n);
    }
    g.restore();
  }
  rect(0, 0, 540, 816, gradient(0, 495, sky, mist, horizon));
  if (![2, 7, 16].includes(id)) {
    const sx = id === 19 ? 270 : 175 + rnd() * 190,
      sy = id === 19 ? 353 : 135 + rnd() * 86;
    for (let r = 138; r > 52; r -= 7) dot(sx, sy, r, "#ffe49e0b");
    dot(sx, sy, id === 19 ? 104 : 53, gold);
  }
  for (let i = 0; i < 38; i++) {
    const x = rnd() * 540,
      y = rnd() * 430;
    for (let j = 0; j < 15; j++)
      dot(
        x + rnd() * 130 - 65,
        y + rnd() * 26,
        6 + rnd() * 52,
        pick([gold, mist, horizon]) + "24",
        2 + rnd() * 9,
        -0.1,
      );
  }
  if (night)
    for (let i = 0; i < 145; i++) {
      const x = rnd() * 540,
        y = rnd() * 420,
        r = rnd() * 2.6;
      dot(x, y, r, gold);
      if (i % 12 === 0) {
        line(x, y - 10, x, y + 10, gold, 2);
        line(x - 7, y, x + 7, y, gold, 2);
      }
    }
  function houses(base, size) {
    for (let x = -32; x < 540; ) {
      const w = (42 + rnd() * 61) * size,
        y = base - (65 + rnd() * 87) * size;
      rect(x, y, w, base - y, pick([mist, horizon, gold, ink]));
      rect(x, y, w, base - y, night ? "#171936b0" : "#45333624");
      path(`M${x - 2} ${y}l9 -21h${w - 15}l9 21z`, ink);
      rect(x + w * 0.69, y - 33, 8, 21, ink);
      for (let a = x + 7; a < x + w - 8; a += 16 * size)
        for (let b = y + 6; b < base - 7; b += 21 * size) {
          rect(
            a,
            b,
            7 * size,
            12 * size,
            rnd() < (night ? 0.55 : 0.12) ? gold : ink,
          );
          rect(a - 2, b + 11 * size, 11 * size, 2, "#eee2cc99");
        }
      x += w;
    }
  }
  houses(530, 0.7);
  function tower(x, y, scale) {
    g.save();
    g.translate(x, y);
    g.scale(scale, scale);
    path(
      "M-157 0Q-52 -114 -13 -359L-6 -483H6L13 -359Q52 -114 157 0H98C70 -106 -70 -106 -98 0ZM-55 -135H55L0 -340Z",
      ink,
    );
    line(0, -480, 0, -518, ink, 5);
    for (const [h, w] of [
      [-471, 19],
      [-266, 46],
      [-128, 92],
      [-114, 95],
    ]) {
      rect(-w, h, w * 2, 11, ink);
      rect(-w, h, w * 2, 3, gold);
    }
    for (const m of [-1, 1]) {
      for (let i = 0; i < 18; i++) {
        const a = i / 18,
          b = (i + 1) / 18;
        line(
          m * (6 + a * a * 137),
          -455 + a * 455,
          m * (6 + b * b * 91),
          -455 + b * 455,
          gold,
          2,
        );
        line(
          m * (6 + a * a * 91),
          -455 + a * 455,
          m * (6 + b * b * 137),
          -455 + b * 455,
          gold,
          1.3,
        );
      }
    }
    g.restore();
  }
  function windowRose(x, y, r) {
    dot(x, y, r, ink);
    around(x, y, 16, (i) => {
      dot(
        0,
        -r * 0.65,
        r * 0.093,
        [gold, "#ea6672", "#63b8cb", "#a29cde"][i % 4],
        r * 0.28,
      );
      dot(0, -r * 0.34, r * 0.065, gold);
    });
    dot(x, y, r * 0.23, horizon);
    dot(x, y, r * 0.12, gold);
  }
  function lamp(x, y, k) {
    g.save();
    g.translate(x, y);
    g.scale(k, k);
    rect(-6, -190, 12, 190, ink);
    rect(-14, -33, 28, 33, ink);
    for (let r = 63; r > 18; r -= 5) dot(0, -213, r, "#ffd64b12");
    path("M-15 -185L-24 -234H24L15 -185Z", gold, ink, 5);
    path("M-32 -234L0 -263L32 -234Z", ink);
    dot(0, -264, 5, ink);
    g.restore();
  }
  function tree(x, y, h, colors) {
    line(x, y, x + 6, y - h, ink, 9);
    for (let i = 0; i < 14; i++) {
      const xx = x + rnd() * h * 0.59 - h * 0.295,
        yy = y - h * (0.6 + 0.48 * rnd());
      line(x, y - h * 0.54, xx, yy, ink, 3);
      for (let j = 0; j < 90; j++)
        dot(
          xx + (rnd() - 0.5) * 64,
          yy + (rnd() - 0.5) * 53,
          2 + rnd() * 9,
          pick(colors),
          3 + rnd() * 5,
          rnd() * 2,
        );
    }
  }
  const leaves = [ink, river, "#586c57", "#9f9c54", "#e6bb64"];
  if ([16, 17, 19, 21, 14, 6, 9, 12].includes(id)) {
    if (id === 16)
      path("M388 36L295 145 333 132 270 221 292 158 253 170Z", "#fff6df");
    tower(
      [12, 6, 14].includes(id) ? 365 : 270,
      523,
      [12, 6, 14, 9].includes(id) ? 0.57 : 0.87,
    );
    if (id === 21)
      for (const [x, y] of [
        [123, 220],
        [410, 324],
        [300, 112],
      ])
        around(x, y, 32, () =>
          line(
            0,
            -22,
            0,
            -50 - rnd() * 56,
            pick([gold, horizon, "#f57683"]),
            2,
          ),
        );
  }
  if ([5, 20].includes(id)) {
    rect(104, 313, 332, 220, horizon);
    for (const x of [81, 345]) {
      rect(x, 198, 114, 343, gold);
      rect(x, 198, 23, 343, mist);
      for (let i = 0; i < 4; i++) rect(x + i * 33, 183, 11, 355, ink);
      for (let i = 0; i < 2; i++) dot(x + 35 + 40 * i, 254, 13, ink, 47);
    }
    windowRose(270, 366, 62);
    for (const x of [142, 270, 398])
      path(`M${x - 43} 540v-51q0 -38 43 -64q43 26 43 64v51Z`, ink, gold, 6);
    for (let i = 0; i < 21; i++) rect(81 + i * 18, 304, 8, 23, ink);
  }
  if ([0, 18].includes(id)) {
    for (const [x, y, r] of [
      [165, 328, 51],
      [375, 328, 51],
      [270, 231, 85],
    ]) {
      rect(x - r, y, r * 2, 526 - y, gold);
      dot(x, y, r, gold, r * 1.24);
      path(
        `M${x} ${y - 1.24 * r}Q${x + r} ${y - r} ${x + r} ${y}v${526 - y}h${-r * 0.57}V${y}Z`,
        mist,
      );
      line(x, y - 1.15 * r, x, y - 1.6 * r, ink, 4);
      line(x - 10, y - 1.46 * r, x + 10, y - 1.46 * r, ink, 4);
      for (let i = -1; i <= 1; i++)
        dot(x + i * r * 0.55, y + r * 0.34, r * 0.115, ink, r * 0.3);
    }
    windowRose(270, 398, 47);
    if (id === 0) houses(539, 1.15);
  }
  if ([3, 8, 11, 13].includes(id)) {
    rect(51, 339, 438, 200, gold);
    rect(51, 358, 438, 181, ink);
    for (let j = 0; j < 10; j++) rect(69 + j * 43, 355, 19, 186, horizon);
    path("M28 340L270 223L512 340Z", gold, ink, 8);
    path("M110 321L270 249L430 321Z", mist);
    if (id === 8) around(270, 299, 12, () => rect(-2, -28, 4, 16, gold));
    if (id === 11) {
      rect(221, 253, 98, 271, gold);
      rect(278, 253, 41, 271, horizon);
      path(
        "M257 263 Q236 203 125 175 Q158 175 196 187 L148 135Q222 152 251 205L276 138L308 147L291 170L294 202Q345 140 390 155L360 180L411 167Q372 220 315 233L318 257Z",
        gold,
        ink,
        4,
      );
    }
  }
  if (id === 4) {
    path("M84 533V164H455V533H343V382A73 73 0 0 0 197 382V533Z", gold, ink, 8);
    rect(80, 202, 380, 48, horizon);
    rect(73, 249, 395, 10, ink);
    for (let i = 0; i < 12; i++) rect(88 + i * 31, 170, 21, 23, mist);
    for (const x of [139, 400]) {
      rect(x - 35, 468, 70, 48, mist);
      for (let j = 0; j < 58; j++)
        dot(
          x + rnd() * 57 - 28,
          341 + rnd() * 122,
          8,
          pick([mist, horizon, ink]),
          16,
          rnd(),
        );
    }
  }
  if (id === 10) {
    dot(270, 312, 201, "#ffeed129");
    around(270, 312, 40, () => {
      line(0, 0, 0, -197, ink, 2);
      line(-16, -195, 16, -195, ink, 4);
      dot(0, -199, 8, gold, 10);
    });
    line(270, 312, 191, 536, ink, 15);
    line(270, 312, 349, 536, ink, 15);
    dot(270, 312, 18, gold);
  }
  if (id === 15) {
    path("M148 525L210 258H330L392 525Z", "#a02748", ink, 6);
    for (let i = 0; i < 9; i++)
      line(221 + i * 12, 275, 170 + i * 25, 514, "#fd7059", 6);
    g.save();
    g.translate(270, 278);
    g.rotate(0.58);
    around(0, 0, 4, () => {
      rect(-6, -209, 12, 213, ink);
      rect(2, -204, 39, 147, "#d74552");
      for (let i = 0; i < 9; i++) rect(4, -198 + i * 16, 36, 3, gold);
    });
    g.restore();
    dot(270, 278, 21, gold);
  }
  if (id === 1) {
    path("M19 541L262 211L532 541Z", river, ink, 5);
    path("M262 211L384 541H532Z", ink);
    g.save();
    g.clip(new Path2D("M19 541L262 211L532 541Z"));
    for (let i = -10; i < 16; i++)
      for (const dx of [-243, 243])
        line(262 + i * 35, 211, 262 + i * 35 + dx, 541, gold, 2);
    g.restore();
  }
  if (id === 2) {
    rect(0, 0, 540, 816, ink);
    for (let i = 0; i < 7; i++) {
      rect(14 + i * 74, 466, 64, 350, pick([sky, mist, river]));
      for (let j = 0; j < 17; j++)
        dot(46 + i * 74, 473 + j * 18, 10, pick([gold, horizon, "#81cccc"]), 8);
    }
    windowRose(270, 301, 253);
    windowRose(270, 301, 106);
  } else if ([0, 3, 4, 7, 8, 13, 15, 17, 18, 19].includes(id)) {
    rect(0, 528, 540, 292, gradient(528, 816, mist, river, ink));
    path("M245 529L295 529L562 816H-22Z", horizon);
    if (id === 0 || id === 18)
      for (let i = 0; i < 13; i++) {
        const y = 537 + i * i * 1.95;
        line(0, y, 540, y, ink, 3 + i * 0.5);
      }
    if (id === 7) {
      path("M0 328L270 92L540 328V0H0Z", ink);
      for (let i = 0; i < 6; i++)
        path(
          `M0 ${i * 40 + 300}L270 ${120 + i * 70}L540 ${i * 40 + 300}`,
          null,
          ink,
          7,
        );
      for (const x of [20, 460, 100, 380]) line(x, 260, x, 570, ink, 10);
      rect(140, 460, 210, 151, ink);
      dot(245, 514, 91, ink);
      dot(245, 514, 47, river);
      dot(245, 514, 24, gold);
      for (let i = 0; i < 75; i++)
        dot(205 + rnd() * 170, 160 + rnd() * 275, 35 + rnd() * 28, "#fff5e933");
    } else {
      for (const x of [16, 511])
        tree(
          x,
          686,
          id === 13 ? 489 : 326,
          id === 13 ? ["#a84142", "#dc6732", "#ee9957", gold] : leaves,
        );
      if (id === 3)
        for (let i = 0; i < 960; i++) {
          const x = rnd() * 540,
            y = 557 + rnd() * 260;
          if (Math.abs(x - 270) > 50)
            dot(
              x,
              y,
              rnd() * 10,
              pick([gold, "#cb4865", "#fd8994", ink]),
              6,
              rnd(),
            );
        }
      if (id === 13)
        for (let i = 0; i < 12; i++) {
          const x = pick([0, 364]) + rnd() * 143;
          rect(x, 560 + rnd() * 120, 39, 125, ink);
          dot(x + 19, 580, 19, ink, 27);
        }
    }
  } else {
    rect(0, 526, 540, 290, gradient(526, 816, mist, river, ink));
    g.save();
    g.translate(0, 1052);
    g.scale(1, -1);
    g.globalAlpha = 0.58;
    g.drawImage(c, 0, 0, 540, 526, 0, 0, 540, 526);
    g.restore();
    for (let i = 0; i < 1550; i++) {
      const x = rnd() * 540,
        y = 526 + rnd() * 290;
      rect(
        x,
        y,
        4 + rnd() * 42,
        1 + rnd() * 4,
        pick([gold, horizon, river, ink]) + "77",
      );
    }
    if ([6, 9, 11, 12, 14].includes(id)) {
      path("M-10 468H550V565Q402 444 276 565Q130 444 -10 565Z", ink);
      for (let x = 0; x < 545; x += 15) rect(x, 436, 4, 34, ink);
      rect(0, 435, 540, 4, ink);
      for (const x of [74, 468]) lamp(x, 467, 0.53);
      if (id === 6)
        for (const x of [234, 303]) {
          line(x, 404, x, 470, ink, 15);
          dot(x, 397, 12, ink);
          path(
            `M${x - 52} 389q52 -80 104 0Z`,
            x === 234 ? "#d2435b" : gold,
            ink,
            3,
          );
        }
    }
    if (id === 9) {
      path("M0 530L215 816H0Z", ink);
      lamp(86, 675, 1.53);
      tree(7, 570, 344, leaves);
    }
  }
  // Foreground motifs distinguish the same waterfront at different hours.
  if (id === 12) {
    for (let i = 0; i < 3; i++) {
      const x = 120 + 155 * i;
      dot(x, 527, 8, gold, 62);
      for (let j = 0; j < 26; j++)
        rect(x - 8 + rnd() * 18, 543 + rnd() * 174, 19, 2, gold + "bb");
    }
    path("M-5 461H545V564Q450 451 365 564Q268 451 180 564Q90 451 -5 564Z", ink);
    rect(0, 465, 540, 5, gold);
  }
  if (id === 14) {
    path("M74 662L410 662L366 701H121Z", ink);
    rect(143, 625, 197, 33, gold);
    rect(181, 602, 110, 25, horizon);
    for (let i = 0; i < 8; i++) rect(152 + i * 23, 630, 14, 17, river);
    for (let i = 0; i < 44; i++)
      rect(78 + rnd() * 277, 706 + rnd() * 86, rnd() * 49, 4, ink + "aa");
    for (let i = 0; i < 6; i++) {
      const x = rnd() * 250 + 40,
        y = 150 + rnd() * 145;
      path(`M${x} ${y}q15 -4 21 8q9 -16 23 -13`, null, ink, 3);
    }
  }
  if (id === 8) {
    line(270, 379, 270, 637, ink, 10);
    line(123, 391, 417, 391, ink, 8);
    for (const x of [132, 408]) {
      path(`M${x} 391l-53 119h106Z`, null, ink, 4);
      path(`M${x - 56} 508q56 91 112 0Z`, gold, ink, 4);
    }
    dot(270, 373, 19, gold);
    rect(222, 627, 96, 16, ink);
  }
  if (id === 3) {
    dot(270, 592, 162, river, 34);
    dot(270, 585, 158, mist, 23);
    line(270, 584, 270, 494, gold, 6);
    path("M261 494L206 563H261Z", gold);
    path("M278 508L322 563H278Z", "#bf5151");
    path("M191 568h153l-28 14h-98Z", ink);
  }
  if ([0, 4, 7, 15, 17, 18, 19].includes(id)) {
    const x = 208 + rnd() * 122;
    dot(x, 612, 12, ink);
    path(`M${x - 13} 627h26l12 62h-50Z`, ink);
    line(x - 8, 680, x - 15, 720, ink, 7);
    line(x + 8, 680, x + 16, 720, ink, 7);
    dot(x, 719, 40, ink + "77", 5);
    if (id === 0 || id === 15 || id === 18)
      path(`M${x - 60} 611q58 -84 121 0Z`, "#d3404d", ink, 3);
  }
  if (id === 20) {
    for (const x of [135, 402]) {
      path(
        `M${x - 49} 282q22 -11 21 -50q29 -41 56 0q-1 39 21 50Z`,
        gold,
        ink,
        4,
      );
      dot(x, 286, 9, gold);
    }
  }
  // Short, broken strokes follow the light and flatten into ripples on the Seine.
  const pixels = g.getImageData(0, 0, 540, 816).data;
  g.globalAlpha = 0.45;
  for (let i = 0; i < 29000; i++) {
    const x = Math.floor(rnd() * 540),
      y = Math.floor(rnd() * 816),
      j = (y * 540 + x) * 4;
    const v = Math.floor((rnd() - 0.5) * 45);
    const color =
      "rgb(" +
      (pixels[j] + v) +
      "," +
      (pixels[j + 1] + v) +
      "," +
      (pixels[j + 2] + v) +
      ")";
    dot(
      x + rnd() * 6 - 3,
      y + rnd() * 6 - 3,
      2 + rnd() * 7,
      color,
      1 + rnd() * 2,
      (y > 525 ? 0 : -0.54) + rnd() * 0.34,
    );
  }
  g.globalAlpha = 1;
  ctx.drawImage(c, 30, 32);
}
