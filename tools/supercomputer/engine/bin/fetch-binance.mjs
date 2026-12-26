#!/usr/bin/env node
// Binance USD-M perpetuals history from the public archive data.binance.vision (the REST API answers 451 "restricted
// location" from this sandbox; the archive answers 200). node bin/fetch-binance.mjs [days=180] [what=klines,metrics,funding,big]
// Files and columns, read from the real files on 2026-11-22 (never guessed):
//   klines  futures/um/{monthly|daily}/klines/<S>/1m/<S>-1m-<YYYY-MM[-DD]>.zip
//           open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore
//   metrics futures/um/daily/metrics/<S>/<S>-metrics-<YYYY-MM-DD>.zip (5-minute rows, NOT sorted inside the file)
//           create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,
//           sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio
//   funding futures/um/monthly/fundingRate/<S>/<S>-fundingRate-<YYYY-MM>.zip   calc_time,funding_interval_hours,last_funding_rate
//   aggTrades futures/um/daily/aggTrades/<S>/<S>-aggTrades-<YYYY-MM-DD>.zip
//           agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker
//   is_buyer_maker=true means the SELLER was the taker (the buyer's order rested). Consecutive aggTrades with the same
//   transact_time and the same is_buyer_maker are summed into one taker print (one market order sweeping several prices).
// Output (engine/.cache, gitignored): bn-<COIN>-1m.json bars {t,o,h,l,c,v,tb} (tb = taker buy base volume, gap-filled),
// bn-<COIN>-metrics.json [{t,oi,oiv,topAcc,topPos,glAcc,takerRatio}], bn-<COIN>-funding.json [{t,rate,hours}],
// bn-<COIN>-big.json {cuts:[usd...], m:{minute:[buyUsd>=cut0, sellUsd>=cut0, buyUsd>=cut1, ...]}}.
import fs from "node:fs";
import path from "node:path";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import readline from "node:readline";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const cache = path.join(dir, ".cache"), tmp = path.join(cache, "tmp"); fs.mkdirSync(tmp, { recursive: true });
const days = +(process.argv[2] || 180), what = (process.argv[3] || "klines,metrics,funding,big").split(",");
// Window: whole UTC days ending at 00:00 UTC of yesterday (the archive publishes a day after it ends).
export const END = Math.floor(Date.now() / 86400000) * 86400 - 86400, START = END - days * 86400;
export const ALL_COINS = { BTC: "BTCUSDT", ETH: "ETHUSDT", SOL: "SOLUSDT", XRP: "XRPUSDT", GOLD: "XAUUSDT", ADA: "ADAUSDT", AVAX: "AVAXUSDT", DOGE: "DOGEUSDT", LINK: "LINKUSDT", LTC: "LTCUSDT", SUI: "SUIUSDT" };
// argv[4] = comma list of coins (default: all of them)
export const COINS = Object.fromEntries(Object.entries(ALL_COINS).filter(([k]) => !process.argv[4] || process.argv[4].split(",").includes(k)));
const BIG_COINS = ["BTC", "ETH", "SOL"].filter((k) => k in COINS), CUTS = [100e3, 250e3, 500e3, 1e6, 2.5e6];
const BASE = "https://data.binance.vision/data/futures/um";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ymd = (t) => new Date(t * 1000).toISOString().slice(0, 10);
const dayList = () => { const o = []; for (let t = START; t < END; t += 86400) o.push(ymd(t)); return o; };
const monthList = () => [...new Set(dayList().map((d) => d.slice(0, 7)))];
const thisMonth = ymd(END).slice(0, 7); // the month that is not complete: daily files for it

async function download(url, file) {
  for (let k = 0; k < 6; k++) {
    try { const r = await fetch(url); if (r.status === 404) return false; if (r.ok) { fs.writeFileSync(file, Buffer.from(await r.arrayBuffer())); return true; } } catch {}
    await sleep(1000 * (k + 1));
  }
  throw new Error(`download failed ${url}`);
}
// Streams every CSV line of a zip (skips the header line when it starts with a letter).
async function eachLine(zip, fn) {
  const p = spawn("unzip", ["-p", zip]), rl = readline.createInterface({ input: p.stdout, crlfDelay: Infinity });
  for await (const line of rl) { if (!line || /^[a-z_]/i.test(line)) continue; fn(line); }
  await new Promise((r) => p.on("close", r));
}
async function zipLines(url, fn) { const f = path.join(tmp, path.basename(url)); if (!(await download(url, f))) return false; await eachLine(f, fn); fs.unlinkSync(f); return true; }

async function klines(coin) {
  const S = COINS[coin], out = new Map(), add = (line) => { const x = line.split(","); const t = +x[0] / 1000; if (t >= START && t < END) out.set(t, { t, o: +x[1], h: +x[2], l: +x[3], c: +x[4], v: +x[5], tb: +x[9] }); };
  for (const m of monthList()) {
    if (m < thisMonth) { if (!(await zipLines(`${BASE}/monthly/klines/${S}/1m/${S}-1m-${m}.zip`, add))) console.log(`${coin} klines month ${m} missing`); }
    else for (const d of dayList().filter((x) => x.startsWith(m))) if (!(await zipLines(`${BASE}/daily/klines/${S}/1m/${S}-1m-${d}.zip`, add))) console.log(`${coin} klines ${d} missing`);
  }
  const raw = [...out.values()].sort((a, b) => a.t - b.t), bars = [];
  for (const b of raw) { const p = bars[bars.length - 1]; if (p) for (let t = p.t + 60; t < b.t; t += 60) bars.push({ t, o: p.c, h: p.c, l: p.c, c: p.c, v: 0, tb: 0 }); bars.push(b); }
  fs.writeFileSync(path.join(cache, `bn-${coin}-1m.json`), JSON.stringify(bars));
  console.log(`${coin} 1m: ${bars.length} bars (${raw.length} real) ${ymd(bars[0].t)}..${ymd(bars[bars.length - 1].t)}`);
}
async function metrics(coin) {
  const S = COINS[coin], rows = new Map(); let miss = 0;
  for (const d of dayList()) {
    const ok = await zipLines(`${BASE}/daily/metrics/${S}/${S}-metrics-${d}.zip`, (line) => {
      const x = line.split(","); const t = Date.parse(x[0].replace(" ", "T") + "Z") / 1000;
      rows.set(t, { t, oi: +x[2], oiv: +x[3], topAcc: +x[4], topPos: +x[5], glAcc: +x[6], takerRatio: +x[7] });
    });
    if (!ok) miss++;
  }
  const out = [...rows.values()].sort((a, b) => a.t - b.t);
  fs.writeFileSync(path.join(cache, `bn-${coin}-metrics.json`), JSON.stringify(out));
  console.log(`${coin} metrics: ${out.length} rows, ${miss} days missing`);
}
async function funding(coin) {
  const S = COINS[coin], out = [];
  for (const m of monthList()) {
    const ok = await zipLines(`${BASE}/monthly/fundingRate/${S}/${S}-fundingRate-${m}.zip`, (line) => { const x = line.split(","); out.push({ t: Math.round(+x[0] / 1000), hours: +x[1], rate: +x[2] }); });
    if (!ok) console.log(`${coin} funding ${m} missing (month not published yet)`);
  }
  out.sort((a, b) => a.t - b.t);
  fs.writeFileSync(path.join(cache, `bn-${coin}-funding.json`), JSON.stringify(out));
  console.log(`${coin} funding: ${out.length} rows ${out.length ? ymd(out[0].t) + ".." + ymd(out[out.length - 1].t) : ""}`);
}
async function big(coin) {
  const S = COINS[coin], f = path.join(cache, `bn-${coin}-big.json`);
  const prev = fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf8")) : { cuts: CUTS, m: {}, done: [] };
  const m = prev.m, done = new Set(prev.done || []);
  let run = null; // current taker print: {ms, buy, usd}
  const flush = () => { if (!run) return; const min = Math.floor(run.ms / 60000) * 60; let a = m[min];
    for (let k = 0; k < CUTS.length; k++) if (run.usd >= CUTS[k]) { a = a || (m[min] = new Array(CUTS.length * 2).fill(0)); a[2 * k + (run.buy ? 0 : 1)] += run.usd; }
    run = null; };
  for (const d of dayList()) {
    if (done.has(d)) continue;
    const ok = await zipLines(`${BASE}/daily/aggTrades/${S}/${S}-aggTrades-${d}.zip`, (line) => {
      const x = line.split(","), ms = +x[5], buy = x[6] === "false", usd = +x[1] * +x[2];
      if (run && run.ms === ms && run.buy === buy) run.usd += usd; else { flush(); run = { ms, buy, usd }; }
    });
    flush();
    if (ok) done.add(d); else console.log(`${coin} aggTrades ${d} missing`);
    if (done.size % 20 === 0) { fs.writeFileSync(f, JSON.stringify({ cuts: CUTS, m, done: [...done] })); console.log(`${coin} big: ${done.size} days`); }
  }
  fs.writeFileSync(f, JSON.stringify({ cuts: CUTS, m, done: [...done] }));
  console.log(`${coin} big prints: ${done.size} days, ${Object.keys(m).length} minutes with a print >= $${CUTS[0] / 1e3}K`);
}

console.log(`window ${ymd(START)} .. ${ymd(END - 86400)} (${days} days)`);
for (const coin of Object.keys(COINS)) {
  if (what.includes("klines")) await klines(coin);
  if (what.includes("metrics")) await metrics(coin);
  if (what.includes("funding")) await funding(coin);
}
if (what.includes("big")) for (const coin of BIG_COINS) await big(coin);
