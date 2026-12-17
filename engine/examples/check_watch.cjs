// Simulate Chrome scheduling, duplicate searches and a login interruption. No network.
const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  vm = require("node:vm"),
  path = require("node:path");
const db = {},
  alarms = {},
  calls = [],
  events = {};
let url,
  blocked = false,
  allowed = false;
const on = (name) => ({ addListener: (fn) => (events[name] = fn) });
const base = "https://www.xiaohongshu.com";
const chrome = {
  runtime: {
    id: "test",
    getURL: (x) => x,
    onMessage: on("message"),
    onStartup: on("startup"),
    onInstalled: on("installed"),
  },
  permissions: { contains: async () => allowed },
  storage: {
    local: {
      get: async (key) => structuredClone(db),
      set: async (o) => Object.assign(db, structuredClone(o)),
      remove: async (k) => delete db[k],
      getBytesInUse: async () => 0,
    },
  },
  alarms: {
    onAlarm: on("alarm"),
    clear: async (name) => delete alarms[name],
    create: async (n, x) => (alarms[n] = x),
    get: async (n) => alarms[n],
  },
  tabs: {
    create: async (opts) => {
      url = new URL(opts.url);
      return { id: 1 };
    },
    update: async (id, opts) => {
      url = new URL(opts.url);
      calls.push(url.pathname);
    },
    remove: async () => {},
  },
  scripting: {
    executeScript: async ({ func, args }) => {
      const id = url.pathname.split("/").pop(),
        keyword = url.searchParams.get("keyword");
      let result;
      if (func.name === "inspect")
        result = { path: url.pathname, keyword, blocked };
      else if (func.name === "readThread")
        result = {
          url: base + url.pathname,
          rows: [{ comment_id: "123", content: "看看 Soin Love #星光季" }],
        };
      else if (args[0] === "discover")
        result = {
          diag: { matched_links: 2 },
          rows: (keyword === "星光季"
            ? ["c"]
            : keyword === "七夕"
              ? ["a"]
              : ["a", "b"]
          ).map((x) => ({
            id: x.repeat(24),
            url: base + "/explore/" + x.repeat(24),
            visit: base + "/explore/" + x.repeat(24) + "?temporary=secret",
            headline: "礼物",
            transientAuthor: "user-secret",
            transientAsset: "asset-secret",
          })),
        };
      else
        result = {
          platform: "小红书",
          rows: [{ id, body: id.startsWith("a") ? "送什么" : "SOINLOVE 新品" }],
        };
      return [{ result }];
    },
  },
};
const ctx = vm.createContext({
  chrome,
  URL,
  crypto,
  TextEncoder,
  console,
  navigator: { locks: { request: async (n, o, fn) => fn(true) } },
  setTimeout: (f) => f(),
});
const run = (file) =>
  vm.runInContext(
    fs.readFileSync(path.join(__dirname, "collector", file), "utf8"),
    ctx,
    { filename: file },
  );
ctx.importScripts = (...files) => files.forEach(run);
run("worker.js");
const plan = {
  terms: ["soinlove"],
  seeds: ["七夕", "生日"],
  perSeed: 2,
  hours: 12,
  depth: 1,
  scrolls: 0,
  linkAuthors: true,
};
const send = (action, settings = plan) =>
  new Promise((resolve) =>
    events.message(
      { action, plan: settings },
      { id: "test", url: "watch.html" },
      resolve,
    ),
  );
(async () => {
  assert((await send("schedule")).error);
  allowed = true;
  assert((await send("schedule", { ...plan, hours: 0 })).error);
  assert((await send("schedule")).ok);
  assert.equal(alarms["studio-watch"].periodInMinutes, 720);
  await events.alarm({ name: "studio-watch" });
  let job = Object.values(db).find((r) => r?.schema);
  assert.equal(job.status, "完成", job.reason);
  assert.equal(job.diag.extra, 1);
  assert.equal(job.diag.direct, 1);
  assert.equal(job.diag.hits, 2);
  assert.equal(job.diag.comments, 2);
  assert.equal(calls.filter((s) => s.startsWith("/explore")).length, 2);
  assert.equal(job.rows[0].author_key.length, 32);
  assert.equal(job.rows[0].author_key, job.rows[1].author_key);
  assert(!JSON.stringify(db).includes("secret"));
  await send("now", { ...plan, newOnly: true });
  await events.alarm({ name: "studio-once" });
  assert.equal(calls.filter((s) => s.startsWith("/explore")).length, 2);
  await send("now", {
    ...plan,
    seeds: ["@" + "1".repeat(24), "七夕"],
    hops: 2,
  });
  await events.alarm({ name: "studio-once" });
  const bfs = Object.values(db).find((j) => j?.rows?.length === 3);
  assert.equal(bfs.status, "完成");
  assert.equal(bfs.rows[2].search_level, 1);
  assert.equal(bfs.rows[2].search_seed, "星光季");
  assert.equal(bfs.rows[2].search_parent, "a".repeat(24));
  assert(!JSON.stringify(bfs).includes("1".repeat(24)));
  await send("stop");
  assert(!alarms["studio-watch"]);
  await send("schedule");
  blocked = true;
  await events.alarm({ name: "studio-watch" });
  assert(!alarms["studio-watch"]);
  assert(!db.watchPlan);
  assert(db.watchNotice.includes("验证"));
  console.log(
    "schedule, overlap deduplication, keyed IDs, comment expansion, stop and verification OK",
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
