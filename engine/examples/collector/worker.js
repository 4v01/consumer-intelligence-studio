importScripts("read.js", "comments.js", "merge.js", "watch-core.js");
const store = chrome.storage.local;
const alarmName = "studio-watch";
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function stop(reason) {
  await chrome.alarms.clear(alarmName);
  await chrome.alarms.clear("studio-once");
  await store.remove("watchOnce");
  await store.set({ watchPlan: null, watchNotice: reason });
}
async function schedule(plan) {
  if (!plan) return;
  const when = Date.now() + plan.hours * 3600000;
  await chrome.alarms.create(alarmName, {
    when,
    periodInMinutes: plan.hours * 60,
  });
}
async function fire(plan) {
  await navigator.locks.request(
    "studio-collector",
    { ifAvailable: true },
    async (lock) => {
      if (!lock) {
        await store.set({ watchNotice: "已有采集任务，本轮跳过" });
        return;
      }
      const id =
        "watchRun-" + Date.now() + "-" + crypto.randomUUID().slice(0, 8);
      const job = {
        schema: "studio.capture.2",
        platform: "小红书",
        captured_at: new Date().toISOString(),
        keyword: plan.seeds.map(seedLabel).join(" / "),
        expand: plan.expand === true,
        terms: plan.terms,
        depth: plan.depth,
        links: 0,
        coverage: [],
        rows: [],
        threads: [],
        status: "进行中",
      };
      let tab, lastURL;
      const save = async () => {
        measure(job);
        await store.set({ [id]: job });
      };
      const check = async () => {
        if ((await store.get("watchCancel")).watchCancel === id)
          throw Error("已停止");
      };
      const inject = async (func, ...args) => {
        await check();
        const [out] = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func,
          args,
        });
        if (!out?.result) throw Error("页面不可用");
        return out.result;
      };
      const guard = async (move = "") => {
        const state = await inject(inspect, move);
        if (state.blocked)
          throw Error("出现登录、验证或访问限制，已停用定时任务");
        return state;
      };
      const visit = async (url) => {
        await check();
        if (tab) {
          const loc = await guard();
          if (
            loc.path !== lastURL.pathname ||
            (loc.path === "/search_result" &&
              loc.keyword !== lastURL.searchParams.get("keyword"))
          )
            throw Error("采集标签页已改变");
          await chrome.tabs.update(tab.id, { url });
        } else tab = await chrome.tabs.create({ url, active: false });
        lastURL = new URL(url);
      };
      try {
        if (!(await chrome.permissions.contains(sites)))
          throw Error("小红书访问权限未授权");
        if ((await store.getBytesInUse(null)) > 7500000)
          throw Error("本机空间不足，请导出并清理旧任务");
        await store.set({
          watchActive: id,
          watchNotice: "正在采集",
          watchCancel: null,
        });
        await save();
        const previous = plan.newOnly
          ? Object.entries(await store.get(null))
              .filter(([k]) => k.startsWith("watchRun-"))
              .flatMap(([, j]) =>
                j.rows.filter((r) => r.complete).map((r) => r.id),
              )
          : [];
        await collectScenes(plan, job, {
          visit,
          inject,
          guard,
          wait,
          save,
          previous,
        });
        await check();
        job.status = "完成";
        await save();
        await store.set({ watchNotice: "本轮完成" });
        try {
          const loc = await guard();
          if (loc.path === lastURL.pathname && loc.path !== "/search_result")
            await chrome.tabs.remove(tab.id);
          else if (
            loc.path === "/search_result" &&
            loc.keyword === lastURL.searchParams.get("keyword")
          )
            await chrome.tabs.remove(tab.id);
        } catch {}
      } catch (e) {
        job.status = "中断";
        job.reason = /^[\u4e00-\u9fff]/.test(e.message)
          ? e.message.slice(0, 90)
          : "页面无法访问、任务被关闭或存储空间不足，请检查原标签页及剩余空间";
        await stop(job.reason);
        try {
          await save();
        } catch {}
      } finally {
        await store.remove("watchActive");
      }
    },
  );
}
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (
    sender.id !== chrome.runtime.id ||
    sender.url !== chrome.runtime.getURL("watch.html")
  )
    return;
  (async () => {
    if (m.action === "stop") {
      await stop("已停用定时任务");
      const { watchActive } = await store.get("watchActive");
      if (watchActive) await store.set({ watchCancel: watchActive });
      return;
    }
    const plan = validatePlan(m.plan);
    if (!(await chrome.permissions.contains(sites)))
      throw Error("未获得小红书访问权限");
    if (m.action === "schedule") {
      await store.set({ watchPlan: plan, watchNotice: "定时任务已启用" });
      await schedule(plan);
    } else if (m.action === "now") {
      await store.set({ watchOnce: plan, watchNotice: "即将开始" });
      await chrome.alarms.create("studio-once", { when: Date.now() + 1000 });
    }
  })()
    .then(() => reply({ ok: true }))
    .catch((e) => reply({ error: e.message }));
  return true;
});
chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (![alarmName, "studio-once"].includes(alarm.name)) return;
  const key = alarm.name === alarmName ? "watchPlan" : "watchOnce";
  const plan = (await store.get(key))[key];
  if (key === "watchOnce") await store.remove(key);
  if (plan) await fire(validatePlan(plan));
});
async function restore() {
  const { watchActive, watchPlan } = await store.get([
    "watchActive",
    "watchPlan",
  ]);
  if (watchActive) {
    const job = (await store.get(watchActive))[watchActive];
    if (job?.status === "进行中") {
      job.status = "中断";
      job.reason = "浏览器在运行中关闭";
      await store.set({ [watchActive]: job });
    }
    await store.remove("watchActive");
    await stop("上次运行中断，请检查后重新启用");
  } else if (watchPlan && !(await chrome.alarms.get(alarmName)))
    await schedule(watchPlan);
}
chrome.runtime.onStartup.addListener(restore);
chrome.runtime.onInstalled.addListener(restore);
