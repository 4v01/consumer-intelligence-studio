// No screenshots leave this popup. Only the selected rectangle reaches the local OCR worker.
async function cropCover(tab, id) {
  const bounds = async () =>
    (
      await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: readCards,
        args: ["cover", id],
      })
    )[0].result;
  const rect = await bounds();
  if (rect.error) throw Error(rect.error);
  const [active] = await chrome.tabs.query({
    active: true,
    currentWindow: true,
  });
  if (active.id !== tab.id) throw Error("页面已经切换，请重试");
  const snap = await chrome.tabs.captureVisibleTab(tab.windowId, {
    format: "png",
  });
  const [stillActive] = await chrome.tabs.query({
    active: true,
    windowId: tab.windowId,
  });
  if (stillActive?.id !== tab.id) throw Error("页面已切换");
  if (JSON.stringify(await bounds()) !== JSON.stringify(rect))
    throw Error("页面已移动，请重新识别");
  const image = new Image();
  image.src = snap;
  await image.decode();
  const sx = image.width / rect.vw,
    sy = image.height / rect.vh;
  const canvas = document.createElement("canvas");
  const scale = Math.min(2, 1400 / Math.max(rect.w, rect.h));
  canvas.width = Math.round(rect.w * scale);
  canvas.height = Math.round(rect.h * scale);
  canvas
    .getContext("2d")
    .drawImage(
      image,
      rect.x * sx,
      rect.y * sy,
      rect.w * sx,
      rect.h * sy,
      0,
      0,
      canvas.width,
      canvas.height,
    );
  return canvas;
}
async function recognizeCover(canvas) {
  if (!globalThis.Tesseract) throw Error("此包没有离线 OCR 引擎，可手动录入。");
  const asset = (file) => chrome.runtime.getURL("ocr/" + file);
  const worker = await Tesseract.createWorker(["chi_sim", "eng"], 1, {
    workerPath: asset("worker.min.js"),
    workerBlobURL: false,
    corePath: asset("tesseract-core-lstm.wasm.js"),
    langPath: asset(""),
    cacheMethod: "none",
  });
  try {
    await worker.setParameters({ tessedit_pageseg_mode: "11" });
    const { data } = await worker.recognize(canvas);
    return data.text
      .trim()
      .replace(/(?<=\p{Script=Han})[ \t]+(?=\p{Script=Han})/gu, "")
      .replace(/\n{2,}/g, "\n");
  } finally {
    await worker.terminate();
  }
}
