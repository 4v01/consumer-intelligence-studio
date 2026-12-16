const el = (id) => document.getElementById(id);
el("collect").onclick = async () => {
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
      func: readCards,
    });
    if (result.error) throw Error(result.error);
    const rows = result.rows;
    el("status").textContent = rows.length
      ? "找到 " + rows.length + " 条，下载后在工作台「采集」核对。"
      : "未找到可读取作品。请确认结果已展示，遇到验证请停止。";
    for (const row of rows) {
      const li = document.createElement("li");
      li.textContent = row.content.slice(0, 90);
      el("items").append(li);
    }
    el("save").hidden = !rows.length;
    el("save").onclick = () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify({ schema: "studio.capture.1", rows })], {
          type: "application/json",
        }),
      );
      a.download = "studio-" + Date.now() + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    };
  } catch (e) {
    el("status").textContent = e.message;
  }
};
