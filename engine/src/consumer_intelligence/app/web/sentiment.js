// Deliberately loaded only when opening the batch wizard.
export async function startReview(item) {
  const sid = item.id;
  if (
    !modal(
      "情感分析 · 批次 #" + sid,
      `
 <p>按最新版本处理。有人工记录的行不再送审。混合、无法判断和高风险结果留给你核对。</p>
 <label>这次要评价哪个品牌或产品？<input id="sentTarget" maxlength="100" value="${esc(item.target || "SOINLOVE")}" ${item.target ? "readonly" : ""}></label>
 <p id="sentStats" role="status">正在初筛…</p>
 <div class="grid sentWays">
 <button id="sentExternal"><b>GPT / Gemini</b><small>先下载，检查后手动上传</small></button>
 <button id="sentLocal"><b>本机精判</b><small>仅在本机运行</small></button>
 <button id="sentHuman"><b>我自己判断</b><small>直接看原文与证据</small></button>
 </div>
 <article id="sentFiles">
 <b>第一步 · 下载待复验行</b><p>已遮盖常见号码、账号和链接。正文仍可能含姓名等信息。解压后检查每个 01 文件，未经许可请勿外传。</p>
 <div class="group"><label>每份行数<input id="sentSize" type="number" min="1" max="200" value="50"></label><button id="sentPack">下载分块 ZIP</button><button id="sentCopy">复制提示词</button></div>
 <p>在获准使用的对话中，每次附上一份 01、同一份 03 模板，再粘贴提示词。也可打开包里的 02 文件。</p>
 <b>第二步 · 回到这里合并</b><p>只选返回的 18 列 CSV，可多选或分次交回。原批次的完整包请用原来的回传入口。</p>
 <div class="group"><select id="sentSource" aria-label="回传来源"><option>GPT</option><option>Gemini</option><option>Skill</option></select><input id="sentCSV" type="file" accept=".csv" multiple><button id="sentMerge">校验并合并</button></div></article>
 <article id="sentModel" hidden><label>本机服务地址（可选）<input id="sentBase" placeholder="http://127.0.0.1:1234/v1"></label><button id="sentProbe">检测本机模型</button><p id="sentFound"></p>
 <select id="sentPick" aria-label="选择本机模型"></select><button id="sentRun" disabled>开始本机精判</button><button id="sentStop" hidden>本组结束后停止</button>
 <p id="sentETA" role="status"></p><small>仅连接本机服务。请确认所选模型没有把请求转发到云端。先跑 1 行估时，再每组最多 10 行保存一次。</small></article>
 <p id="sentTip" role="status"></p>
 <div class="group"><button id="sentBack">回到批次</button><button id="sentAudit">下载判断记录（含原始信息）</button><button id="sentML" hidden>保存初筛结果</button></div>`,
    )
  )
    return;
  const badge = document.createElement("button");
  badge.id = "sentSaveNow";
  badge.className = "saveStatus";
  badge.setAttribute("aria-live", "polite");
  badge.hidden = true;
  $("caption").after(badge);
  let dirty = false,
    saving = false;
  function indicate() {
    badge.hidden = !dirty && !saving && !preview?.run;
    badge.textContent = saving
      ? "保存中…"
      : dirty
        ? "初筛未保存 · 点击保存"
        : "已保存 · v" + preview?.run;
    badge.disabled = !dirty || busy;
    badge.dataset.pending = String(dirty);
  }
  function protect(event) {
    if (!dirty && !saving) return;
    event.preventDefault();
    event.returnValue = true;
  }
  window.addEventListener("beforeunload", protect);
  leaveModal = () => {
    if (saving) {
      tip.textContent = "正在保存，请稍候";
      return false;
    }
    if (dirty && !confirm("初筛结果尚未保存。离开后需要重新计算，确定离开吗？"))
      return false;
    stop = true;
    badge.remove();
    window.removeEventListener("beforeunload", protect);
    return true;
  };
  const stats = $("sentStats"),
    tip = $("sentTip"),
    target = $("sentTarget");
  const call = async (action, extra = {}) => {
    const write = ["screen", "merge", "local"].includes(action);
    if (write) {
      saving = true;
      indicate();
    }
    try {
      const result = await api("sentiment", {
        sid,
        target: target.value,
        action,
        ...extra,
      });
      if (write) {
        dirty = false;
        preview.run = result.run;
        $("sentML").hidden = true;
      }
      return result;
    } finally {
      if (write) {
        saving = false;
        indicate();
      }
    }
  };
  let preview,
    servers = [],
    stop = false,
    busy = false;
  async function requestFile(action) {
    const r = await fetch("/sentiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action,
        sid,
        target: target.value,
        size: +$("sentSize").value,
      }),
    });
    if (!r.ok) throw Error((await r.json()).error);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await r.blob());
    link.download =
      "batch-" + sid + (action === "trace" ? "-trace.json" : "-review.zip");
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  function select(local) {
    $("sentFiles").hidden = local;
    $("sentModel").hidden = !local;
    $("sentLocal").classList.toggle("dark", local);
    $("sentExternal").classList.toggle("dark", !local);
  }
  async function probe() {
    const base = $("sentBase").value.trim();
    servers = (await call("probe", { base })).servers;
    if (!stats.isConnected) return;
    $("sentFound").textContent = servers.length
      ? "已列出本机模型，首条返回后估时。"
      : "未检测到模型，可用 GPT / Gemini 分块复验或自己判断。";
    $("sentPick").replaceChildren(
      ...servers.map((s, i) => new Option(s.model + " · " + s.base, i)),
    );
  }
  async function refresh() {
    preview = await call("preview");
    if (!stats.isConnected) return;
    const r = preview.report;
    stats.textContent =
      "共 " +
      preview.total +
      " 条 · 可送审 " +
      preview.count +
      " 条 · 本机待判 " +
      preview.local +
      " 条。" +
      Object.entries(preview.reasons)
        .map(([k, n]) => k + " " + n)
        .join(" / ") +
      (r
        ? " ｜ 独立测试 " +
          r.sizes[2] +
          " 条 · 一致率 " +
          (r.agreement * 100).toFixed(1) +
          "% · 宏 F1 " +
          r.macro_f1.toFixed(3)
        : " ｜ 使用原始标签与规则，未加载金标准模型。");
    dirty = !!r && !preview.run && preview.screenable !== false;
    $("sentML").hidden = !dirty;
    indicate();
    target.readOnly =
      !!preview.run && !!items.find((i) => i.id === sid)?.target;
  }
  async function guard(fn) {
    if (busy) return;
    busy = true;
    tip.textContent = "处理中…";
    const controls = [
      ...$("form").querySelectorAll("button,input,select"),
    ].filter((x) => x.id !== "sentStop");
    controls.forEach((c) => (c.disabled = true));
    try {
      await fn();
      if (tip.textContent === "处理中…") tip.textContent = "";
    } catch (e) {
      tip.textContent = e.message || "请重新打开批次";
      if (!stats.isConnected) message(tip.textContent);
    } finally {
      busy = false;
      controls.forEach((c) => (c.disabled = false));
      if (stats.isConnected) {
        indicate();
        $("sentRun").disabled = !servers.length || !preview?.local;
        $("sentPack").disabled = !preview?.count;
      }
    }
  }
  const bind = (id, fn) => ($(id).onclick = () => guard(fn));
  bind("sentBack", () => detail(sid));
  bind("sentHuman", () => openReview(sid, preview?.run ?? item.run ?? 0));
  bind("sentExternal", () => select(false));
  bind("sentLocal", () => select(true));
  bind("sentProbe", probe);
  bind("sentCopy", async () => {
    await navigator.clipboard.writeText((await call("preview")).prompt);
    tip.textContent = "已复制。也可以直接使用 ZIP 内的 02 提示词。";
  });
  bind("sentPack", () => requestFile("export"));
  bind("sentAudit", () => requestFile("trace"));
  badge.onclick = () => $("sentML").click();
  bind("sentML", async () => {
    await call("screen");
    await load();
    await refresh();
  });
  bind("sentMerge", async () => {
    const files = await Promise.all(
      [...$("sentCSV").files].map(async (f) => (await encode(f)).file),
    );
    const result = await call("merge", {
      files,
      provider: $("sentSource").value,
    });
    $("sentCSV").value = "";
    await load();
    await refresh();
    tip.textContent =
      "已合并 " +
      result.done +
      " 条，新版本 #" +
      result.run +
      "。可继续合并其他文件或点「我自己判断」。";
  });
  $("sentStop").onclick = () => {
    stop = true;
  };
  bind("sentRun", async () => {
    const server = servers[+$("sentPick").value],
      eta = $("sentETA"),
      cancel = $("sentStop");
    stop = false;
    cancel.hidden = false;
    eta.textContent = "等待本机首条有效结果…";
    let done = 0,
      elapsed = 0;
    try {
      while (!stop && stats.isConnected && $("modal").open && preview.local) {
        const r = await call("local", { ...server, limit: done ? 10 : 1 });
        done += r.done;
        elapsed += r.seconds;
        await load();
        if (!stats.isConnected) break;
        await refresh();
        eta.textContent =
          "已保存 " +
          done +
          " 条 · 剩余 " +
          preview.local +
          " 条 · 估计还需 " +
          Math.ceil((elapsed / done) * preview.local) +
          " 秒";
      }
    } finally {
      cancel.hidden = true;
    }
  });
  target.oninput = () => {
    preview = null;
    badge.disabled = true;
    $("sentML").hidden = true;
    $("sentPack").disabled = true;
    $("sentRun").disabled = true;
  };
  target.onchange = () => guard(refresh);
  select(false);
  await guard(async () => {
    await Promise.all([probe(), refresh()]);
    if (stats.isConnected) select(servers.length > 0);
  });
}
