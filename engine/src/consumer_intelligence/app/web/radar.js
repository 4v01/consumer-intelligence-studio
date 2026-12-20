const lanes = ["灵感 / 假设", "采集中", "分析中", "已沉淀"];
const opt = (v, t) => '<option value="' + esc(v) + '">' + esc(t) + "</option>";
function editor(d, c = {}) {
  const fields = {
    title: "研究问题",
    stage: "阶段",
    project_id: "项目",
    sample_id: "批次",
    signal_ref: "信号快照",
    note: "验证方法与结论",
    report_path: "本机报告路径（仅记录）",
  };
  const lists = {
    stage: lanes.map((v, i) => [i, v]),
    project_id: d.projects,
    sample_id: items.map((i) => [i.id, "#" + i.id + " " + i.name]),
    signal_ref: d.signals.flatMap((s) =>
      s.items.map((v, i) => [
        s.id + "-" + i,
        "#" + s.id + " " + v.title + " · " + new Date(s.stamp).toLocaleString(),
      ]),
    ),
  };
  modal(
    "研究卡片",
    Object.entries(fields)
      .map(
        ([k, v]) =>
          "<label>" +
          v +
          (lists[k]
            ? '<select id="bc' +
              k +
              '">' +
              (k === "stage" ? "" : opt("", "未关联")) +
              lists[k].map((r) => opt(...r)).join("") +
              "</select>"
            : k === "note"
              ? '<textarea id="bcnote"></textarea>'
              : '<input id="bc' + k + '">') +
          "</label>",
      )
      .join("") + '<button class="dark" id="saveCard">保存卡片</button>',
  );
  for (const k of Object.keys(fields))
    $("bc" + k).value = c[k] ?? (k === "stage" ? 0 : "");
  if (c.signal_ref)
    $("bcsignal_ref").value = c.signal_ref + "-" + c.signal_item;
  $("saveCard").onclick = async () => {
    const body = Object.fromEntries(
      Object.keys(fields).map((k) => [k, $("bc" + k).value]),
    );
    [body.signal_ref, body.signal_item] = body.signal_ref.split("-");
    await draw({ ...body, id: c.id, action: c.id ? "edit" : "add" });
    closeModal();
  };
}
export async function draw(req = { action: "list" }) {
  const d = await api("signals", req);
  const board = $("board");
  const vals = d.signals.flatMap((s) =>
    s.items.map((x, i) => ({ ...x, s, i })),
  );
  const group = lanes
    .map(
      (name, i) =>
        "<section><strong>" +
        name +
        "</strong>" +
        d.cards
          .filter((c) => c.stage === i)
          .map(
            (c) =>
              "<article><b>" +
              esc(c.title) +
              "</b><p>" +
              esc(c.note) +
              "</p><small>" +
              esc(
                [
                  d.projects.find(([id]) => id === c.project_id)?.[1],
                  c.sample_id && "批次 #" + c.sample_id,
                  c.report_path,
                ]
                  .filter(Boolean)
                  .join(" · "),
              ) +
              "</small>" +
              (c.signal_ref
                ? '<a href="#snap' +
                  c.signal_ref +
                  "-" +
                  c.signal_item +
                  '">查看快照 #' +
                  c.signal_ref +
                  "</a>"
                : "") +
              '<select aria-label="卡片阶段" data-move="' +
              c.id +
              '">' +
              lanes.map((l, k) => opt(k, l)).join("") +
              '</select><button data-edit="' +
              c.id +
              '">编辑关联</button></article>',
          )
          .join("") +
        "</section>",
    )
    .join("");
  board.innerHTML =
    '<div class="row"><small>仅作研究背景，不计入评论情感。手动查询将发送关键词或城市坐标。</small><button id="offline">' +
    (d.offline ? "恢复雷达联网" : "关闭雷达联网") +
    '</button></div><div class="group"><input id="topic" aria-label="预测市场关键词" placeholder="gold / Fed / LNG" value="' +
    esc(req.kind === "gamma" ? req.key : "gold") +
    '"><button id="gamma">查预测市场</button><select id="city" aria-label="城市">' +
    d.cities.map((v) => opt(v, v)).join("") +
    '</select><button id="weather">比同期天气</button><button class="dark" id="cardAdd">＋ 新假设</button></div><p role="status" id="notice"></p><div class="lanes">' +
    group +
    '</div><div class="observations">' +
    vals
      .map(
        (v, i) =>
          "<article " +
          ('id="snap' + v.s.id + "-" + v.i + '"') +
          "><small>#" +
          v.s.id +
          " · " +
          esc(v.s.kind) +
          " · " +
          esc(new Date(v.s.stamp).toLocaleString()) +
          "</small><h3>" +
          esc(v.title) +
          "</h3><p>" +
          esc(v.detail) +
          "</p>" +
          (v.rules
            ? '<details><summary title="报价反映市场对结果的估计，受流动性影响，不能保证成真">' +
              (v.s.kind === "gamma"
                ? "市场隐含概率与结算规则"
                : "天气比较口径") +
              "</summary>" +
              (v.s.kind === "gamma"
                ? "报价反映市场预期，受流动性影响，不能保证成真。 "
                : "") +
              esc(v.rules) +
              "</details>"
            : "") +
          '<a href="' +
          esc(v.url) +
          '" target="_blank" rel="noreferrer">来源 ↗</a> <button data-idea="' +
          i +
          '">转研究卡片</button></article>',
      )
      .join("") +
    "</div>";
  $("notice").textContent = d.notice;
  $("offline").onclick = () => draw({ action: "offline", value: !d.offline });
  $("cardAdd").onclick = () => editor(d);
  if (req.kind === "weather") $("city").value = req.key;
  for (const kind of ["weather", "gamma"]) {
    $(kind).disabled = d.offline;
    $(kind).onclick = async () => {
      $("notice").textContent = "查询中…";
      await draw({
        action: "refresh",
        kind,
        key: $(kind === "gamma" ? "topic" : "city").value,
      });
    };
  }
  for (const el of board.querySelectorAll("[data-idea]"))
    el.onclick = () => {
      const v = vals[el.dataset.idea];
      return draw({
        action: "add",
        title: v.title,
        signal_ref: v.s.id,
        signal_item: v.i,
        note: v.detail,
      });
    };
  for (const el of board.querySelectorAll("[data-edit]"))
    el.onclick = () =>
      editor(
        d,
        d.cards.find((c) => c.id === +el.dataset.edit),
      );
  for (const el of board.querySelectorAll("[data-move]")) {
    const c = d.cards.find((c) => c.id === +el.dataset.move);
    el.value = c.stage;
    el.onchange = () => draw({ ...c, stage: +el.value, action: "edit" });
  }
}
