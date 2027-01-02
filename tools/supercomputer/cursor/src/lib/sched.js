// The trading windows (GTA timer) in Athens time, from tools/supercomputer/schedule.py (baked into schedule.json at build
// time by build.mjs). Same rules as schedule.py now(): Mon-Fri, a window that ends past midnight belongs to the day it
// started. Self-contained on purpose: the daytrader worker embeds this function's source into the phone page (/pad).
//   windows(MK, NQ, ms) -> [{market, on, name, size, left | in, nq}]   left/in in seconds
export function windows(MK, NQ, ms) {
  const p = {}; for (const x of new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", weekday: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }).formatToParts(new Date(ms))) p[x.type] = x.value;
  const M = (s) => { const [h, m] = s.split(":").map(Number); return h * 60 + m; };
  const WEEK = 7 * 86400, t = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 }[p.weekday] * 86400 + (+p.hour) * 3600 + (+p.minute) * 60 + (+p.second);
  const out = [];
  for (const market of Object.keys(MK)) {
    let cur = null, next = null;
    for (let d = 0; d < 5; d++) for (const [a, e, name, size] of MK[market]) {
      const s0 = d * 86400 + M(a) * 60; let e0 = d * 86400 + M(e) * 60; if (e0 <= s0) e0 += 86400;
      for (const o of [0, WEEK, -WEEK]) { const s = s0 + o, en = e0 + o;
        if (t >= s && t < en) cur = { name, size, left: en - t };
        if (s > t && (!next || s - t < next.in)) next = { name, size, in: s - t }; }
    }
    const day = t % 86400, wd = Math.floor(t / 86400);
    const nq = market === "NASDAQ" && !!NQ && wd < 5 && day >= M(NQ[0]) * 60 && day < M(NQ[1]) * 60;
    out.push(cur ? { market, on: true, name: cur.name, size: cur.size, left: cur.left, nq } : { market, on: false, name: next ? next.name : "NO TRADES", size: 0, in: next ? next.in : null, nq: false });
  }
  return out;
}
// 1:05:09 / 05:09
export function hms(x) { x = Math.max(0, Math.floor(x)); const h = Math.floor(x / 3600), m = Math.floor((x % 3600) / 60), s = x % 60; return (h ? h + ":" : "") + String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0"); }
