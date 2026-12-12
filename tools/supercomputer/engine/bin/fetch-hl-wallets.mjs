#!/usr/bin/env node
// Hyperliquid wallet history for the smart-money test. node bin/fetch-hl-wallets.mjs [days=180] [pool=900] [top=150]
// Every request shape and limit read from the docs and the real responses on 2026-11-22:
//   GET  stats-data.hyperliquid.xyz/Mainnet/leaderboard -> {leaderboardRows:[{ethAddress, accountValue, windowPerformances:[[win,{pnl,roi,vlm}]], displayName}]}
//   POST api.hyperliquid.xyz/info {"type":"portfolio","user"} -> [[window,{accountValueHistory:[[ms,"usd"]], pnlHistory:[[ms,"usd"]], vlm}]]
//        windows day/week/month/allTime/perpDay/perpWeek/perpMonth/perpAllTime; perpAllTime has ~100 points over the account's life.
//   POST info {"type":"userFillsByTime","user","startTime","aggregateByTime":true} -> fills [{coin,px,sz,side,time,startPosition,dir,closedPnl,fee,oid,crossed,...}]
//        docs: "at most 2000 fills per response and only the 10000 most recent fills are available"; spot coins look like "@107".
//   Weights (docs, rate-limits page): 1200 per minute per IP; portfolio 20; userFillsByTime 20 + 1 per 20 items returned.
// No look-ahead in the pool: the pool is drawn at random (fixed seed) from every leaderboard wallet with >= $100M lifetime
// volume, NOT from the PnL ranking (that ranking includes the test half). The first-half PnL ranking is done later from
// the portfolio history cut at the split date (bin/backtest-smart-wallets.mjs).
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const cache = path.join(dir, ".cache"), fdir = path.join(cache, "hl-fills"); fs.mkdirSync(fdir, { recursive: true });
const days = +(process.argv[2] || 180), POOL = +(process.argv[3] || 900), TOP = +(process.argv[4] || 150);
const END = Math.floor(Date.now() / 86400000) * 86400 - 86400, START = END - days * 86400, SPLIT = START + Math.floor(days / 2) * 86400;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const INFO = "https://api.hyperliquid.xyz/info";
// weight-paced POST: keeps the rolling 60 s weight under 1000 (docs limit 1200)
const spent = [];
async function info(body, weightOf) {
  for (let k = 0; ; k++) {
    const now = Date.now(); while (spent.length && now - spent[0].t > 60000) spent.shift();
    const used = spent.reduce((s, x) => s + x.w, 0);
    if (used > 1000) { await sleep(1000); continue; }
    try {
      const r = await fetch(INFO, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      if (r.status === 429) { spent.push({ t: Date.now(), w: 200 }); await sleep(5000 * (k + 1)); continue; }
      if (!r.ok) throw new Error(`${r.status}`);
      const j = await r.json(); spent.push({ t: Date.now(), w: weightOf(j) }); return j;
    } catch (e) { if (k > 5) throw e; await sleep(2000 * (k + 1)); }
  }
}
function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// 1. leaderboard
const lbFile = path.join(cache, "hl-leaderboard.json");
if (!fs.existsSync(lbFile)) { const r = await fetch("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"); fs.writeFileSync(lbFile, Buffer.from(await r.arrayBuffer())); }
const rows = JSON.parse(fs.readFileSync(lbFile, "utf8")).leaderboardRows;
const win = (r, k) => Object.fromEntries(r.windowPerformances)[k];
const eligible = rows.filter((r) => +win(r, "allTime").vlm >= 1e8).map((r) => r.ethAddress.toLowerCase()).sort();
const rand = rng(20261122); for (let i = eligible.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [eligible[i], eligible[j]] = [eligible[j], eligible[i]]; }
const pool = eligible.slice(0, POOL);
console.log(`leaderboard ${rows.length} rows, ${eligible.length} with >= $100M lifetime volume, pool ${pool.length}`);

// 2. portfolio (perpAllTime pnl + account value) for the pool
const pfFile = path.join(cache, "hl-portfolio.json");
const pf = fs.existsSync(pfFile) ? JSON.parse(fs.readFileSync(pfFile, "utf8")) : {};
let n = 0;
for (const a of pool) {
  if (pf[a]) continue;
  const j = await info({ type: "portfolio", user: a }, () => 20);
  const w = Object.fromEntries(j || []), p = w.perpAllTime || {};
  pf[a] = { pnl: (p.pnlHistory || []).map(([t, v]) => [Math.round(t / 1000), +v]), av: (p.accountValueHistory || []).map(([t, v]) => [Math.round(t / 1000), +v]), vlm: +(p.vlm || 0) };
  if (++n % 50 === 0) { fs.writeFileSync(pfFile, JSON.stringify(pf)); console.log(`portfolio ${Object.keys(pf).length}`); }
}
fs.writeFileSync(pfFile, JSON.stringify(pf));

// 3. first-half ranking, causal: perp PnL between START and SPLIT from the history points at or before each date.
const at = (h, t) => { let v = null; for (const [x, y] of h) { if (x <= t) v = y; else break; } return v; };
const ranked = pool.map((a) => { const h = pf[a].pnl; if (!h.length || h[0][0] > START) return null; const p0 = at(h, START), p1 = at(h, SPLIT); return p0 == null || p1 == null ? null : { a, isPnl: p1 - p0 }; })
  .filter(Boolean).sort((x, y) => y.isPnl - x.isPnl);
const top = ranked.filter((x) => x.isPnl > 0).slice(0, TOP);
console.log(`ranked ${ranked.length} (existed before ${new Date(START * 1000).toISOString().slice(0, 10)}), ${ranked.filter((x) => x.isPnl > 0).length} positive in the first half, fetching fills for ${top.length}`);
fs.writeFileSync(path.join(cache, "hl-ranked.json"), JSON.stringify({ START, SPLIT, END, ranked }));

// 4. fills for the top first-half wallets (perp fills only; spot "@n" dropped)
for (const { a } of top) {
  const f = path.join(fdir, `${a}.json`); if (fs.existsSync(f)) continue;
  const out = []; let t0 = START * 1000, pages = 0, total = 0, truncated = false;
  for (;;) {
    const j = await info({ type: "userFillsByTime", user: a, startTime: t0, endTime: END * 1000, aggregateByTime: true }, (x) => 20 + Math.ceil((x?.length || 0) / 20));
    pages++; total += j.length;
    for (const x of j) if (!String(x.coin).startsWith("@")) out.push({ coin: x.coin, px: +x.px, sz: +x.sz, side: x.side, t: x.time, sp: +x.startPosition, dir: x.dir, pnl: +x.closedPnl, fee: +x.fee, oid: x.oid, crossed: x.crossed });
    if (j.length < 2000 || total >= 10000) { truncated = j.length >= 2000; break; }
    // the 10000-fill cap: a first page that already starts after the split means no first-half history at all, so the
    // wallet cannot be chosen on the first half; stop paging (saves 4 x 120 weight) and keep no fills for it
    if (pages === 1 && j[0].time > SPLIT * 1000) { truncated = true; out.length = 0; break; }
    t0 = j[j.length - 1].time + 1;
  }
  const first = out.length ? out[0].t : null;
  fs.writeFileSync(f, JSON.stringify({ a, total, pages, truncated, firstMs: first, fills: out }));
  console.log(`${a} fills ${total} perp ${out.length} pages ${pages}${truncated ? " TRUNCATED" : ""} from ${first ? new Date(first).toISOString().slice(0, 10) : "-"}`);
}
console.log("done");
