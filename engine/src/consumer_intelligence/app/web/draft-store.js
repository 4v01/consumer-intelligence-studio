// Shared by the chart tray and the two assembly entry points.
const deckStore = (() => {
  let connection;
  function open() {
    return (connection ??= new Promise((resolve, reject) => {
      const request = indexedDB.open("studio-rescue", 1);
      request.onupgradeneeded = () => {
        request.result
          .createObjectStore("drafts", { keyPath: "id" })
          .createIndex("scope", "scope");
        request.result.createObjectStore("images");
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = request.onblocked = () =>
        reject(Error("本地暂存不可用"));
    }));
  }
  async function transaction(fn) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(["drafts", "images"], "readwrite");
      tx.onabort = () => reject(tx.error);
      try {
        const request = fn(tx.objectStore("drafts"), tx.objectStore("images"));
        tx.oncomplete = () => resolve(request.result);
      } catch (e) {
        tx.abort();
        reject(e);
      }
    });
  }
  // Each session owns its files. Metadata and image changes commit together.
  function erase(store, images, id) {
    images.delete(IDBKeyRange.bound([id], [id, []]));
    return store.delete(id);
  }
  const remove = (id) =>
    transaction((store, images) => erase(store, images, id)).catch(() => {});
  function mirror(doc, body) {
    const refs = new Map();
    const pages = body.pages.map((p) => {
      const page = { ...p };
      for (const k of ["img", "underlay"]) {
        if (!(k in page)) continue;
        const data = page[k];
        const key =
          refs.get(data) ?? doc.localImages.get(data) ?? crypto.randomUUID();
        refs.set(data, key);
        page[k] = key;
      }
      return page;
    });
    doc.localImages = refs;
    const record = {
      id: doc.id,
      scope: doc.scope,
      project: doc.project,
      baseVersion: doc.version,
      updatedAt: Date.now(),
      body: { ...body, pages },
      keys: [...refs.values()],
    };
    return transaction((store, images) => {
      const previous = store.get(doc.id);
      previous.onsuccess = () => {
        const old = previous.result?.keys ?? [];
        for (const [data, key] of refs)
          if (!old.includes(key)) images.put(data, [doc.id, key]);
        for (const key of old)
          if (!record.keys.includes(key)) images.delete([doc.id, key]);
        if (doc.recovered) erase(store, images, doc.recovered);
        store.put(record);
      };
      return previous;
    }).then(
      () => true,
      () => false,
    );
  }
  async function expand(record) {
    const pairs = await Promise.all(
      record.keys.map(async (key) => [
        key,
        await transaction((store, images) => images.get([record.id, key])),
      ]),
    );
    const files = new Map(pairs);
    for (const p of record.body.pages)
      for (const k of ["img", "underlay"]) {
        if (!(k in p)) continue;
        if (!files.get(p[k])) return false;
        p[k] = files.get(p[k]);
      }
    return true;
  }
  function session(doc) {
    // An active tab owns its mirror. A crashed page releases its Web Lock.
    const id = crypto.randomUUID();
    const owner = {
      ...doc,
      id,
      recovered: null,
      release: null,
      localImages: new Map(),
    };
    if (navigator.locks)
      navigator.locks
        .request(id, () => new Promise((resolve) => (owner.release = resolve)))
        .catch(() => {});
    return owner;
  }
  function choice(title, message, actions) {
    const box = document.createElement("dialog");
    box.className = "saveChoice";
    const head = document.createElement("h3"),
      note = document.createElement("p");
    head.textContent = title;
    note.textContent = message;
    box.append(head, note);
    return new Promise((resolve) => {
      box.oncancel = (e) => e.preventDefault();
      for (const [text, value] of actions) {
        const b = document.createElement("button");
        b.textContent = text;
        b.onclick = async () => {
          if (typeof value === "function") {
            try {
              await value();
            } catch (e) {
              note.textContent = studioError(e);
            }
            return;
          }
          box.close();
          box.remove();
          resolve(value);
        };
        box.append(b);
      }
      document.body.append(box);
      box.showModal();
    });
  }
  function backup(project, body) {
    const link = document.createElement("a");
    link.download = "Studio-" + project + "-backup.json";
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify({ project, body })], {
        type: "application/json",
      }),
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  async function read(project) {
    const d = await api("draft", { project, resources: true });
    const scope = d.workspace + ":" + project;
    const doc = session({
      project,
      scope,
      version: d.version,
      known: new Set(d.known),
      body: d.body,
    });
    const records = await transaction((s) =>
      s.index("scope").getAll(scope),
    ).catch(() => []);
    for (const r of records.sort((a, b) => b.updatedAt - a.updatedAt)) {
      if (
        navigator.locks &&
        (await navigator.locks
          .request(r.id, { ifAvailable: true }, (lock) => !lock)
          .catch(() => false))
      )
        continue;
      if (!(await expand(r).catch(() => false))) continue;
      if (JSON.stringify(r.body) === JSON.stringify(d.body)) {
        await remove(r.id);
        continue;
      }
      const stale = r.baseVersion !== d.version;
      const restore = await choice(
        "发现未保存的 Deck · 项目 " + project,
        new Date(r.updatedAt).toLocaleString() +
          " · " +
          r.body.pages.length +
          " 页 · 基于 v" +
          r.baseVersion +
          "，当前 v" +
          d.version +
          (stale
            ? "。版本已变化，恢复后可导出，不能覆盖新版。"
            : "。恢复后请检查并点保存。"),
        [
          ["恢复未保存草稿", true],
          ["先导出本页备份", () => backup(project, r.body)],
          ["丢弃并加载最新", false],
        ],
      );
      if (!restore) {
        await remove(r.id);
        continue;
      }
      doc.body = r.body;
      doc.version = r.baseVersion;
      doc.recovered = r.id;
      break;
    }
    return doc;
  }
  async function post(path, body) {
    const response = await fetch("/" + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    if (!response.ok)
      throw Object.assign(Error(data.error || "保存失败"), {
        latest: data.latest,
      });
    return data;
  }
  async function hash(data) {
    const bytes = Uint8Array.from(
      atob(data.slice(data.indexOf(",") + 1)),
      (c) => c.charCodeAt(0),
    );
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    return (
      "png:" +
      Array.from(new Uint8Array(digest), (v) =>
        v.toString(16).padStart(2, "0"),
      ).join("")
    );
  }
  async function write(doc, body) {
    const { project, version } = doc;
    const images = new Map(),
      pages = [];
    for (const p of body.pages) {
      const slide = { ...p };
      for (const field of ["img", "underlay"]) {
        if (!(field in slide)) continue;
        const data = slide[field];
        if (!images.has(data))
          images.set(data, doc.images?.get(data) ?? (await hash(data)));
        slide[field] = images.get(data);
      }
      pages.push(slide);
    }
    // Reuse successful uploads if the metadata request fails. Staging has a 24h TTL.
    if (Date.now() - (doc.uploadedAt || 0) > 23 * 3600000) {
      doc.staged = new Set();
      doc.uploadedAt = Date.now();
    }
    for (const [data, id] of images) {
      if (doc.known.has(id) || doc.staged.has(id)) continue;
      await post("draft-assets", { project, version, id, data });
      doc.staged.add(id);
    }
    const result = await post("draft", {
      project,
      version,
      body: { ...body, pages },
    });
    doc.staged.clear();
    doc.images = images;
    doc.known = new Set(images.values());
    doc.version = result.version;
    return result;
  }
  async function conflict(doc, body, error) {
    const reload = await choice(
      "其他窗口已保存 · v" + error.latest,
      "本次没有覆盖新版。可先下载含原文和图片的 JSON 备份，或导出 PPT。刷新会丢弃本窗口的修改。",
      [
        ["先导出本页备份", () => backup(doc.project, body)],
        ...(body.pages.length
          ? [
              [
                "导出 PPT",
                () => exportChartPages(body.pages, "Studio-backup.pptx"),
              ],
            ]
          : []),
        ["刷新加载最新", true],
        ["留在本页", false],
      ],
    );
    if (reload) {
      await clear(doc);
      doc.discard = true;
      location.reload();
    }
  }
  async function clear(doc) {
    doc.localImages.clear();
    await remove(doc.id);
    if (doc.recovered) await remove(doc.recovered);
  }
  return { read, write, mirror, clear, session, conflict };
})();
