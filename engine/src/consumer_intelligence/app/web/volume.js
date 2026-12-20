function table(rows) {
  return (
    '<div class="scroll"><table>' +
    rows
      .map(
        (row) =>
          "<tr>" +
          row.map((v) => "<td>" + esc(v ?? 0) + "</td>").join("") +
          "</tr>",
      )
      .join("") +
    "</table></div>"
  );
}
export async function previewFile(file, aliases, current) {
  const r = await fetch(
    "/volume-file?ext=" + encodeURIComponent(file.name.split(".").pop()),
    {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: file,
    },
  );
  const { ticket, sheets, error } = await r.json();
  if (!r.ok) throw Error(error);
  const discard = () => api("volume", { ticket, discard: true });
  if (!current() || !$("modal").open || !$("preview")) return discard();
  $("modal").addEventListener("close", discard, { once: true });
  $("preview").innerHTML =
    "<p>按列名合并选中表。请核对平台、原帖 ID、文字和评论 ID（空值按主帖处理）。情感填 -1 / 0 / 1 或留空。同项目只新增及更新变化行，扩展列保存在本机。</p>" +
    sheets
      .map((s, i) => {
        const skip =
          s.error ||
          (s.hidden ? "隐藏，跳过" : !s.rows.length ? "空表，跳过" : "");
        if (skip) return "<p>" + esc(s.name) + " · " + esc(skip) + "</p>";
        return (
          '<article><label><input type="checkbox" checked data-sheet="' +
          i +
          '"> ' +
          esc(s.name) +
          " · " +
          (s.estimate ? "约 " + s.estimate + " 行" : "行数待核算") +
          "</label>" +
          table([s.columns, ...s.rows]) +
          '<details open><summary>核对映射</summary><div class="grid">' +
          Object.entries(aliases)
            .map(
              ([k, v]) =>
                "<label>" +
                v.split("|")[0] +
                '<select data-key="' +
                k +
                '"><option value="">不映射</option>' +
                s.columns
                  .map(
                    (c) =>
                      "<option " +
                      ([k, ...v.split("|")].includes(c) ? "selected" : "") +
                      ">" +
                      esc(c) +
                      "</option>",
                  )
                  .join("") +
                "</select></label>",
            )
            .join("") +
          "</div></details></article>"
        );
      })
      .join("") +
    '<button id="publish" class="dark">合并所选工作表</button>';
  const btn = $("publish");
  btn.onclick = async () => {
    const choices = Object.fromEntries(
      [...$("preview").querySelectorAll("[data-sheet]:checked")].map((el) => [
        sheets[el.dataset.sheet].name,
        Object.fromEntries(
          [...el.closest("article").querySelectorAll("select")].map((sel) => [
            sel.dataset.key,
            sel.value,
          ]),
        ),
      ]),
    );
    btn.disabled = true;
    btn.textContent = "正在校验并写入，请保持窗口打开…";
    try {
      const out = await api("volume", {
        name: $("name").value,
        ticket,
        choices,
      });
      await load();
      if (current()) closeModal();
      message(
        "读取 " +
          out.total +
          " 行 · 入库 " +
          out.added +
          " 行（含更新 " +
          out.changed +
          "） · 跳过重复 " +
          (out.total - out.added),
      );
    } finally {
      btn.disabled = false;
      btn.textContent = "合并所选工作表";
    }
  };
}
export async function summary(id, offset = 0) {
  const d = await api("volume-summary?id=" + id + "&offset=" + offset);
  modal(
    "批次 #" + id + " · 平台与月份",
    "<p>仅统计本批次入库行的原始标签。大表项目可用数仓 SQL 快查，或按关键词随机抽样另建项目再复核、制图。抽样不代表全量。</p><div class=group><input id=filterTerm placeholder=标题或正文关键词（可空）><input aria-label=抽样上限 type=number min=1 max=5000 value=500 id=sampleCount><button id=sampleGo>抽样建项目</button></div>" +
      table([
        ["平台", "发布月", "合计", "正向", "中性", "负向", "未标注"],
        ...d.rows,
      ]) +
      '<div class="group"><button id="prevPage">上一页</button><button id="nextPage">下一页</button><a href="/volume.csv?id=' +
      id +
      '">标准 CSV</a>' +
      (d.raw
        ? '<a href="/volume.jsonl?id=' + id + '">含扩展列 JSONL</a>'
        : "") +
      "</div>",
  );
  $("sampleGo").onclick = async () => {
    const sid = await api("subset", {
      sid: id,
      size: +$("sampleCount").value,
      term: $("filterTerm").value,
    });
    await load();
    await detail(sid);
  };
  $("prevPage").disabled = !offset;
  $("nextPage").disabled = !d.more;
  $("prevPage").onclick = () => summary(id, offset - 100);
  $("nextPage").onclick = () => summary(id, offset + 100);
}
