export function mediaDesk() {
  $("media").innerHTML =
    `<article><h2>图片与视频画面文字</h2><p>本机中英文 OCR。视频按时间等距抽帧，最多 12 帧。只读取画面中的可见文字，不转录音频。识别后请先核对原文。</p>
 <div class="fields"><label>选择图片或视频<input id="mediaFile" type="file" accept="image/*,video/*"></label><label>视频抽帧数<input id="frames" type="number" value="5" min="1" max="12" required></label><label>平台<input id="platformName" value="本地素材"></label></div>
 <div class="row" style="margin:16px 0"><button id="readMedia" class="primary">开始识别</button><button id="stopMedia" disabled>停止</button><button id="saveMedia" disabled>导出已核对的 JSONL</button><small id="mediaStatus" role="status"></small></div>
 <div id="mediaRows"></div></article>`;
  let worker,
    cancel = false;
  $("stopMedia").onclick = () => {
    cancel = true;
    $("mediaStatus").textContent = "当前帧完成后停止";
  };
  $("readMedia").onclick = async () => {
    const file = $("mediaFile").files[0];
    if (!file || !$("frames").reportValidity()) return;
    const video = file.type.startsWith("video/"),
      url = URL.createObjectURL(file),
      el = document.createElement(video ? "video" : "img"),
      say = (s) => ($("mediaStatus").textContent = s);
    const wait = (event) =>
      new Promise((resolve, reject) => {
        let id = setTimeout(() => reject(Error("媒体读取超时")), 15000);
        el["on" + event] = () => {
          clearTimeout(id);
          resolve();
        };
        el.onerror = () => {
          clearTimeout(id);
          reject(Error("请换用浏览器可播放的本地文件"));
        };
      });
    $("mediaRows").replaceChildren();
    $("readMedia").disabled = $("saveMedia").disabled = true;
    $("stopMedia").disabled = false;
    cancel = false;
    say("加载本地引擎…");
    const results = [];
    try {
      const ready = wait(video ? "loadeddata" : "load");
      el.muted = true;
      el.src = url;
      await ready;
      if (video && (!Number.isFinite(el.duration) || !el.duration))
        throw Error("无法确定视频时长");
      const w = video ? el.videoWidth : el.naturalWidth,
        h = video ? el.videoHeight : el.naturalHeight,
        scale = Math.min(video ? 1 : 2, 1600 / Math.max(w, h));
      const count = video ? +$("frames").value : 1;
      if (!window.Tesseract)
        await new Promise((ok, bad) => {
          let s = document.createElement("script");
          s.onload = ok;
          s.onerror = () => bad(Error("本地 OCR 组件缺失"));
          s.src = "/ocr/tesseract.min.js";
          document.head.append(s);
        });
      const root = location.origin + "/ocr/";
      worker = await Tesseract.createWorker(["chi_sim", "eng"], 1, {
        workerPath: root + "worker.min.js",
        workerBlobURL: false,
        corePath: root + "tesseract-core-lstm.wasm.js",
        langPath: root,
        cacheMethod: "none",
      });
      await worker.setParameters({ tessedit_pageseg_mode: "11" });
      for (let i = 0; i < count && !cancel; i++) {
        const time = video ? (el.duration * (i + 0.5)) / count : 0;
        if (video) {
          let seek = wait("seeked");
          el.currentTime = time;
          await seek;
        }
        say("识别中 " + (i + 1) + " / " + count);
        let canvas = document.createElement("canvas");
        canvas.width = w * scale;
        canvas.height = h * scale;
        let ctx = canvas.getContext("2d");
        ctx.fillStyle = "white";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(el, 0, 0, canvas.width, canvas.height);
        let out = await worker.recognize(canvas);
        let label = document.createElement("label"),
          area = document.createElement("textarea");
        label.textContent =
          (video ? time.toFixed(2) + " 秒" : "图片") +
          " · 引擎置信分 " +
          out.data.confidence;
        area.rows = 4;
        area.style = "display:block;width:100%;padding:12px;font:inherit";
        area.value = out.data.text
          .trim()
          .replace(/(?<=\p{Script=Han})[ \t]+(?=\p{Script=Han})/gu, "");
        canvas.style = "width:100%;max-height:240px;object-fit:contain";
        let card = document.createElement("article");
        card.className = "grid";
        label.append(area);
        card.append(canvas, label);
        $("mediaRows").append(card);
        results.push({ seconds: time, area });
      }
      say(cancel ? "已停止" : "请核对后导出，视频多帧合并成一条记录。");
    } catch (e) {
      say(e.message);
    } finally {
      if (worker) await worker.terminate();
      worker = null;
      URL.revokeObjectURL(url);
      $("readMedia").disabled = false;
      $("stopMedia").disabled = true;
      $("saveMedia").disabled = !results.length;
    }
    const id = crypto.randomUUID();
    $("saveMedia").onclick = () => {
      const frames = results.map((r) => ({
          seconds: r.seconds,
          text: r.area.value.trim(),
        })),
        content = [...new Set(frames.map((r) => r.text).filter(Boolean))].join(
          "\n",
        );
      if (!content) {
        say("没有有效文字，请手动校对");
        return;
      }
      const rec = {
        source: $("platformName").value.trim() || "本地素材",
        external_id: id,
        content,
        ocr_type: video ? "视频画面" : "图片文字",
        frames,
      };
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(rec) + "\n"]));
      a.download = "media.jsonl";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
  };
}
