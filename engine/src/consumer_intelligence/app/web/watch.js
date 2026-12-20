export function watchDesk() {
  const current = data.events?.find((e) => e.id === data.eid);
  const rulesKey = "watch-rule-" + data.eid + "-" + current?.created;
  let rule = [10, 30, 10];
  try {
    rule = JSON.parse(localStorage.getItem(rulesKey)) || rule;
  } catch {}
  $("signals").innerHTML =
    `<article><div class="row spread"><h2>事件窗口预警</h2><button id="recheck">刷新数据</button></div>
 <p>按当前活动逐日检查。停留在本页时每 15 分钟刷新，历史事件仅供回放。提醒只在工作台内显示。</p>
 <div id="limits" class="fields">${["严格声量至少 / 条", "已判负面率至少 / %", "负面率最少已判数"].map((label, i) => "<label>" + label + '<input type="number" required min="' + (i === 1 ? 0 : 1) + '" max="' + (i === 1 ? 100 : 1000000) + '" step="1" value="' + esc(rule[i]) + '"></label>').join("")}</div>
 <div id="alarms" aria-live="polite"></div></article><article><h2>采集来源构成</h2><p>当前窗口全量命中，按导入标记分组。可区分关键词、账号和具体页面。账号角色由数据提供方确认，不推断身份。</p>
 ${current ? table(["采集方式", "账号类型", "识别来源", "条数"], data.sources) : "请选择活动"}</article>`;
  $("recheck").onclick = () => load();
  const check = () => {
    if (!current) {
      $("alarms").textContent = "请先在事件复盘中登记活动";
      return;
    }
    let controls = [...document.querySelectorAll("#limits input")];
    if (!controls.every((n) => n.checkValidity())) {
      $("alarms").textContent = "请检查阈值";
      return;
    }
    const [min, pct, n] = controls.map((x) => x.valueAsNumber);
    try {
      localStorage.setItem(rulesKey, JSON.stringify([min, pct, n]));
    } catch {}
    let alerts = [],
      eligible = 0;
    for (const [day, p, mid, neg, u] of data.daily) {
      const total = p + mid + neg,
        all = total + u,
        flags = [];
      if (all >= min) flags.push("声量");
      if (total >= n) {
        eligible++;
        if ((100 * neg) / total >= pct) flags.push("负面率");
      }
      if (flags.length) {
        let date = new Date(current.time.slice(0, 10) + "T00:00:00Z");
        date.setUTCDate(date.getUTCDate() + day);
        alerts.push([
          date.toISOString().slice(0, 10),
          flags.join(" + "),
          all,
          total,
          neg,
          total ? round((100 * neg) / total) + "%" : "—",
        ]);
      }
    }
    $("alarms").innerHTML =
      "<p>触发 " +
      alerts.length +
      " 天 · " +
      eligible +
      " 天满足负面率计算门槛 · 未达门槛的日期无法判断风险</p>" +
      table(
        ["日期", "触发项", "严格声量", "已判", "负面", "负面率"],
        alerts.reverse(),
      );
  };
  $("limits").oninput = check;
  check();
}
setInterval(() => {
  if (tab === 7 && !document.hidden) load();
}, 900000);
