// Keep pixels in the controller tab only; never include them in a checkpoint.
const previews = new Map();
async function scanCover(row) {
  check();
  const task = await chrome.tabs.getCurrent();
  const active = async () =>
    (await chrome.tabs.query({ windowId: task.windowId, active: true }))[0]?.id;
  if ((await active()) !== task.id)
    throw Error("识别需要任务页在前台，请切回后继续。");
  await guard();
  const tab = await chrome.tabs.update(source, { active: true });
  let canvas, pos;
  try {
    pos = await inject(readCards, "center", row.id);
    if (pos.error) throw Error(pos.error);
    await wait(800);
    await guard();
    check();
    canvas = await cropCover(tab, row.id);
  } catch (e) {
    check();
    if (e.message.includes("停止")) throw e;
    row.ocr_state = "识别失败";
    row.ocr_error = "封面未完整显示或页面已切换";
  } finally {
    if (Number.isFinite(pos?.y)) {
      await chrome.scripting.executeScript({
        target: { tabId: source },
        func: (y) => {
          if (location.pathname === "/search_result")
            window.scrollTo({ top: y, behavior: "instant" });
        },
        args: [pos.y],
      });
    }
    if ((await active()) === source)
      await chrome.tabs.update(task.id, { active: true });
  }
  if (!canvas) return;
  const thumb = document.createElement("canvas");
  thumb.width = 200;
  thumb.height = Math.min(
    400,
    Math.round((200 * canvas.height) / canvas.width),
  );
  thumb.getContext("2d").drawImage(canvas, 0, 0, thumb.width, thumb.height);
  previews.set(row.id, thumb);
  try {
    const text = await recognizeCover(canvas);
    row.cover_candidate = text.slice(0, 3000);
    row.ocr_state = text ? "待确认" : "未识别";
  } catch {
    row.ocr_state = "识别失败";
    row.ocr_error = "本机 OCR 引擎未能完成识别";
  }
}
function renderCovers(rows) {
  const list = rows.filter((r) => r.ocr_state);
  $("ocrCounts").textContent =
    "封面 " +
    list.length +
    "　待确认 " +
    list.filter((r) => r.ocr_state === "待确认").length +
    "　已采用 " +
    list.filter((r) => r.cover_text).length +
    "　未读出 " +
    list.filter((r) => ["识别失败", "未识别"].includes(r.ocr_state)).length;
  const box = $("covers");
  box.textContent = running
    ? "任务暂停或结束后可逐条校正"
    : list.length
      ? ""
      : "暂无封面记录";
  if (running) return;
  for (const row of list) {
    const section = document.createElement("section");
    const title = document.createElement("p");
    title.textContent = [row.ocr_state, row.ocr_error, row.headline || row.id]
      .filter(Boolean)
      .join(" · ");
    section.append(title);
    const image = previews.get(row.id);
    if (image) section.append(image);
    const field = document.createElement("textarea");
    field.style = "width:55%;min-height:92px;margin:10px;font:inherit";
    field.value = row.cover_text || row.cover_candidate || "";
    field.placeholder = "无文字可忽略，也可手填";
    section.append(field);
    for (const accept of [true, false]) {
      const b = document.createElement("button");
      b.textContent = accept ? "确认采用" : "忽略";
      b.onclick = async () => {
        const value = accept ? field.value.trim() : "";
        if (accept && !value) return show("请补录封面文字或选择忽略");
        await navigator.locks.request(
          "studio-collector",
          { ifAvailable: true },
          async (lock) => {
            const saved = (await chrome.storage.local.get("researchJob"))
              .researchJob;
            if (
              !lock ||
              saved?.captured_at !== job.captured_at ||
              saved?.revision !== job.revision
            )
              return show("任务已改变，请刷新后操作。");
            row.cover_text = value;
            row.cover_method = value
              ? row.cover_candidate
                ? "ocr_confirmed"
                : "manual"
              : "";
            row.ocr_state = value ? "已采用" : "已忽略";
            delete row.ocr_error;
            refresh(row);
            await checkpoint();
            show("已保存。请重新导出任务。");
          },
        );
      };
      section.append(b);
    }
    box.append(section);
  }
}
