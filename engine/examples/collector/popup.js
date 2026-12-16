const el = (id) => document.getElementById(id);
el("collect").onclick = () => capture(false);
el("thread").onclick = () => capture(true);
async function capture(thread) {
  el("items").replaceChildren();
  el("save").hidden = true;
  try {
    const [tab] = await chrome.tabs.query({
      currentWindow: true,
      active: true,
    });
    if (!/^https:\/\/(www\.)?(douyin|xiaohongshu)\.com\//.test(tab.url))
      throw Error("请先打开小红书或抖音搜索结果。");
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: thread ? readThread : readCards,
    });
    if (result.error) throw Error(result.error);
    const rows = result.rows;
    for (const row of rows) {
      const li = document.createElement("li");
      li.textContent = row.content.slice(0, 90);
      el("items").append(li);
    }
    if (thread) {
      el("status").textContent =
        "已识别 " +
        rows.length +
        " 条评论，跳过 " +
        result.skipped +
        " 项。请在本机核对日期、回复关系和情感。";
      el("save").hidden = false;
      el("save").textContent = "下载本地评论快照";
    } else {
      el("status").textContent = rows.length
        ? "找到 " + rows.length + " 条，下载后在工作台「采集」核对。"
        : "未找到可读取作品。请确认结果已展示，遇到验证请停止。";
      el("save").hidden = false;
      el("save").textContent = rows.length ? "下载本地样本" : "下载空结果诊断";
      el("status").textContent +=
        " 识别 " +
        result.diag.unique_ids +
        " 个作品编号，其中 " +
        result.diag.empty_text +
        " 个无可用文案。" +
        result.diag.missing_date +
        " 条缺完整日期。";
    }
    el("save").onclick = () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(result)], {
          type: "application/json",
        }),
      );
      a.download =
        "studio-" +
        (result.platform || "comments") +
        "-" +
        Date.now() +
        ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    };
  } catch (e) {
    el("status").textContent = e.message;
  }
}
