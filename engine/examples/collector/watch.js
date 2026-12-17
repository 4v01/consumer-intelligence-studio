const el = (id) => document.getElementById(id);
const local = chrome.storage.local;
function readPlan() {
  const plan = {
    hops: Number(el("hops").value),
    expand: el("expand").checked,
    newOnly: el("newOnly").checked,
    linkAuthors: el("linkAuthors").checked,
  };
  for (const k of ["seeds", "terms"])
    plan[k] = [
      ...new Set(
        el(k)
          .value.split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
      ),
    ];
  for (const k of ["perSeed", "hours", "depth", "scrolls"])
    plan[k] = Number(el(k).value);
  plan.seeds = [...new Set(plan.seeds.map(seedValue))];
  return validatePlan(plan);
}
function button(label, action) {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = action;
  return b;
}
async function render(init = false) {
  const data = await local.get(null);
  const alarm = await chrome.alarms.get("studio-watch");
  el("notice").textContent = data.watchNotice || "尚未运行";
  const plan = data.watchPlan;
  el("next").textContent =
    alarm && plan
      ? "下次运行 " +
        new Date(alarm.scheduledTime).toLocaleString() +
        " · " +
        plan.seeds.join(" / ") +
        " → " +
        plan.terms.join(" / ")
      : "定时未启用";
  if (init && plan) {
    for (const k of ["seeds", "terms"]) el(k).value = plan[k].join("\n");
    for (const k of ["perSeed", "hours", "depth", "scrolls"])
      el(k).value = plan[k];
    el("linkAuthors").checked = plan.linkAuthors;
    el("hops").value = plan.hops || 0;
    el("expand").checked = !!plan.expand;
    el("newOnly").checked = !!plan.newOnly;
  }
  const completed = Object.entries(data)
    .filter(
      ([id, j]) =>
        id.startsWith("watchRun-") && j.status === "完成" && j.rows.length,
    )
    .map(([, j]) => j)
    .sort((a, b) => a.captured_at.localeCompare(b.captured_at));
  el("bundle").disabled = !completed.length;
  el("bundle").textContent = "合并导出已完成的轮次（" + completed.length + "）";
  el("bundle").onclick = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify({ schema: "studio.runs.1", runs: completed })], {
        type: "application/json",
      }),
    );
    a.download = "studio-runs-" + Date.now() + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  };
  el("runs").replaceChildren();
  for (const id of Object.keys(data)
    .filter((k) => k.startsWith("watchRun-"))
    .sort()
    .reverse()) {
    const job = data[id],
      d = job.diag;
    const section = document.createElement("section");
    const title = document.createElement("b");
    title.textContent =
      new Date(job.captured_at).toLocaleString() +
      " · " +
      job.status +
      " · " +
      job.keyword;
    const p = document.createElement("p");
    p.textContent =
      "品牌 " +
      job.terms.join(" / ") +
      "　完成 " +
      d.completed +
      "/" +
      d.unique_ids +
      " 篇　主帖命中 " +
      d.direct +
      " 篇　评论命中 " +
      d.hits +
      "/" +
      d.comments +
      " 条　仅评论命中 " +
      d.extra +
      " 篇 " +
      (job.reason || "");
    const breakdown = document.createElement("p");
    breakdown.textContent = job.coverage
      .map((c) => {
        const results = job.rows.filter((r) => r.search_seed === c.seed);
        return (
          "第 " +
          (c.level ?? 0) +
          " 层 · " +
          c.seed +
          " · " +
          c.found +
          " 篇，评论新增 " +
          results.filter((r) => r.discovery === "仅评论命中").length +
          " 篇"
        );
      })
      .join("　/　");
    section.append(title, p, breakdown);
    if (job.rows.length)
      section.append(
        button("导出 JSON", () => {
          const a = document.createElement("a");
          a.href = URL.createObjectURL(
            new Blob([JSON.stringify(job)], { type: "application/json" }),
          );
          a.download = "studio-" + id + ".json";
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 10000);
        }),
      );
    if (data.watchActive !== id)
      section.append(
        button("清理本轮", async () => {
          if (confirm("已导出此轮数据？清理后无法恢复。"))
            await local.remove(id);
        }),
      );
    el("runs").append(section);
  }
}
for (const action of ["now", "schedule", "stop"])
  el(action).onclick = async () => {
    try {
      const plan = action === "stop" ? null : readPlan();
      if (plan && !(await chrome.permissions.request(sites)))
        throw Error("未授权，未启动任务");
      const response = await chrome.runtime.sendMessage({ action, plan });
      if (response.error) throw Error(response.error);
      await render();
    } catch (e) {
      el("notice").textContent = e.message;
    }
  };
chrome.storage.onChanged.addListener((changes) => {
  if (Object.keys(changes).some((k) => k.startsWith("watch"))) render();
});
render(true);
