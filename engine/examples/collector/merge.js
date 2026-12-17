function refresh(row) {
  row.content = [
    ...new Set([row.headline, row.body, row.cover_text].filter(Boolean)),
  ].join("\n");
}
function mergeNote(data, detail) {
  if (data.platform !== detail.platform)
    throw Error("平台不匹配，请下载当前批次后清空暂存。");
  const note = detail.rows[0];
  const entry = data.rows.find((r) => r.id === note.id);
  if (!entry)
    throw Error("当前笔记不在本批次。请先保存并清空旧批次，再单独读取。");
  const headline = note.headline || entry.headline;
  const date = note.pub_time || entry.pub_time;
  const dateRaw = note.date_raw || entry.date_raw;
  const signals = [entry.account_signal, note.account_signal];
  const account_signal = [
    "品牌同名",
    "疑似门店销售",
    "未见账号线索",
    "未读到昵称",
  ].find((s) => signals.includes(s));
  Object.assign(entry, note, {
    account_signal,
    headline,
    pub_time: date,
    date_raw: dateRaw,
    date_kind: date ? "day" : note.date_raw ? note.date_kind : entry.date_kind,
  });
  refresh(entry);
}
