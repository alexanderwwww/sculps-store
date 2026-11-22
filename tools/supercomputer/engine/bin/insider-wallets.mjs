#!/usr/bin/env node
// Insider-wallet event study (2026-11-22). node bin/insider-wallets.mjs [fetch|prices|study|all]   (default all)
// Question: do publicly labeled "insider" wallets make big moves BEFORE big price moves, often enough to use as a signal or a veto?
// Wallet list (with the public source of every label): proof/insider-wallets.json. This script writes the results back into it.
//
// Every request shape below was read from the real response on 2026-11-22 before any parser was written (rule 15):
//   Hyperliquid POST api.hyperliquid.xyz/info
//     userFillsByTime {user,startTime,aggregateByTime:true} -> [{coin,px,sz,side:"B"|"A",time,startPosition,dir,closedPnl,fee,oid,tid,...}]
//       at most 2000 a response. Only about the 10,000 most recent fills of a wallet are served: 0xb317 (the 10 Oct 2025 whale)
//       starts at 2025-10-20 although its first deposit was 2025-10-09, so its famous trade is NOT in its fills.
//     userFunding {user,startTime} -> [{time, delta:{type:"funding",coin,usdc,szi,fundingRate,nSamples}}], at most 500 a response.
//       Recent rows are hourly (nSamples null, szi = position at that hour). Older rows are DAILY (time 00:00 UTC, nSamples = hours
//       held that day, szi = the AVERAGE position over those hours). No cap found: 0xb317's rows start 2025-10-09. So funding gives
//       every wallet's daily position for its whole life, which the fills cap cannot.
//     userNonFundingLedgerUpdates {user,startTime} -> [{time, delta:{type:"deposit"|"withdraw"|..., usdc}}]
//     portfolio {user} -> [[window,{accountValueHistory,pnlHistory,vlm}]]; clearinghouseState {user} -> {marginSummary, assetPositions}
//     candleSnapshot {req:{coin,interval,startTime,endTime}} -> [{t,T,s,i,o,c,h,l,v,n}], only the 5000 most recent candles
//       (xyz:XYZ100 1h starts 2026-04-27). Used only for the HIP-3 markets (xyz:*), which Binance does not list.
//   Blockscout eth.blockscout.com/api (Etherscan-compatible, no key; api.etherscan.io answers "Missing/Invalid API Key")
//     module=account&action=tokentx|txlist|txlistinternal&address&page&offset=5000&sort=desc -> {message:"OK", result:[{timeStamp,
//       from,to,value,contractAddress,tokenSymbol,tokenDecimal,hash,isError?}]}. Page 2 works. Wallets receive spam tokens with real
//       names ("TESLA AI", fake "LINK"), so a token counts only if eth.blockscout.com/api/v2/tokens/<contract> gives it a market cap
//       >= $100M and its Binance price agrees with blockscout's exchange_rate within 15%.
//   Binance archive data.binance.vision/data/futures/um/{monthly|daily}/klines/<S>/5m/<S>-5m-<YYYY-MM[-DD]>.zip
//     open_time,open,high,low,close,volume,... (header line in newer files). Symbol list from the S3 listing of the same prefix.
//
// Method (fixed before looking at any result):
//   - Event, fills: per wallet and market, fills closer than 30 min form one burst; inside a burst the position change is summed and
//     an event fires the moment it reaches the size threshold (then the count restarts from the current position). Time = that
//     fill + 60 s (what a live poller would see). Direction = the sign of the change (buying = up, selling/shorting = down).
//     kind "add" = the position got bigger, "cut" = it got smaller or closed.
//   - Event, daily positions (funding): change of the day's average position x that day's close >= threshold. Time = 00:00 UTC of
//     the next day (when the day's average is known). Covers the famous trades the fills cap hides.
//   - Event, transfers (Ethereum): per wallet and token, same-direction transfers closer than 1 h are summed; inflow = up, outflow =
//     down; >= threshold in USD at the Binance price. Time = block time + 60 s.
//   - Outcome: price from the next 5m open (1h bar for xyz:*) to +1h, +4h, +24h, times the direction. Fee note: a round trip costs
//     ~8 bp (0.04%/side), so an edge has to clear that.
//   - Random baseline per event: 100 random times within +-15 days of it, same market, same direction, same horizon. Excess = event
//     outcome minus its own baseline mean (removes trend: a wallet that is short in a down month gets no credit for the month).
//   - Independent count: in each market, events less than 24 h after the last kept one are dropped (overlapping 24h windows are one
//     bet). t-stats are reported on the independent events. Chronological halves of the independent events check the sign holds.
//   - Verdict per wallet: EDGE = >= 30 independent events, t >= 3 (many wallets x horizons are tested, so 2 is not enough), and the
//     same sign in both halves; WEAK = t >= 2; NONE = otherwise; TOO FEW = < 20 independent events.
import fs from "node:fs";
import path from "node:path";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import readline from "node:readline";
import { rng } from "../src/strategy/firstCandle.js";
import * as L from "../src/strategy/lab.js";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const cache = path.join(dir, ".cache", "insider"), tmp = path.join(cache, "tmp"); fs.mkdirSync(tmp, { recursive: true });
const listFile = path.join(dir, "proof", "insider-wallets.json");
const LIST = JSON.parse(fs.readFileSync(listFile, "utf8"));
const stage = process.argv[2] || "all";
const START_MS = Date.UTC(2024, 10, 1); // 2024-11-01: wallets are read from here on
const NOW_S = Math.floor(Date.now() / 1000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const day = (s) => new Date(s * 1000).toISOString().slice(0, 10);
const log = (...a) => console.log(...a);
const save = (f, o) => fs.writeFileSync(path.join(cache, f), JSON.stringify(o));
const load = (f) => { const p = path.join(cache, f); return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, "utf8")) : null; };

// ---------- HTTP ----------
async function getJson(url, init, tries = 6) {
  let last;
  for (let k = 0; k < tries; k++) {
    try {
      const r = await fetch(url, init); const txt = await r.text();
      if (r.status === 429) { await sleep(5000 * (k + 1)); continue; }
      if (!r.ok) throw new Error(`${r.status} ${txt.slice(0, 200)}`);
      return JSON.parse(txt);
    } catch (e) { last = e; await sleep(1500 * (k + 1)); }
  }
  throw new Error(`${url}: ${last?.message}`);
}
const spent = [];
async function info(body, w = 20) { // weight-paced: rolling 60 s under 1000 (docs: 1200)
  for (;;) { const now = Date.now(); while (spent.length && now - spent[0].t > 60000) spent.shift(); if (spent.reduce((s, x) => s + x.w, 0) < 1000) break; await sleep(1000); }
  const j = await getJson("https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  spent.push({ t: Date.now(), w: typeof w === "function" ? w(j) : w }); return j;
}

// ---------- fetch: Hyperliquid ----------
async function pageByTime(type, user, per, extra = {}) {
  const out = [], seen = new Set(); let t0 = START_MS;
  for (;;) {
    const j = await info({ type, user, startTime: t0, ...extra }, (x) => 20 + Math.ceil((x?.length || 0) / 20));
    if (!Array.isArray(j)) throw new Error(`${type} ${user}: not an array: ${JSON.stringify(j).slice(0, 200)}`);
    // key includes the whole delta: ledger rows can share time and hash (14 withdrawals in one tx)
    for (const x of j) { const k = `${x.time}|${x.tid ?? ""}|${x.oid ?? ""}|${JSON.stringify(x.delta ?? "")}|${x.hash}`; if (!seen.has(k)) { seen.add(k); out.push(x); } }
    if (j.length < per) break;
    const lt = j[j.length - 1].time; t0 = lt > t0 ? lt : t0 + 1; // inclusive restart, de-duplicated (rows share a timestamp)
  }
  return out.sort((a, b) => a.time - b.time);
}
async function fetchHL(w) {
  const a = w.address, f = `hl-${a}.json`; if (load(f)) return log(`hl ${w.id}: cached`);
  const fills = await pageByTime("userFillsByTime", a, 2000, { aggregateByTime: true });
  const funding = await pageByTime("userFunding", a, 500);
  const ledger = await pageByTime("userNonFundingLedgerUpdates", a, 500);
  const pf = Object.fromEntries((await info({ type: "portfolio", user: a })) || []);
  const ch = await info({ type: "clearinghouseState", user: a }, 2);
  save(f, { a, fetched: new Date().toISOString(), fills: fills.map((x) => ({ coin: x.coin, px: +x.px, sz: +x.sz, side: x.side, t: x.time, sp: +x.startPosition, dir: x.dir, pnl: +x.closedPnl })),
    funding: funding.filter((x) => x.delta?.type === "funding").map((x) => ({ t: x.time, coin: x.delta.coin, szi: +x.delta.szi, n: x.delta.nSamples == null ? null : +x.delta.nSamples })),
    ledger: ledger.map((x) => ({ t: x.time, type: x.delta?.type, usdc: x.delta?.usdc != null ? +x.delta.usdc : null })),
    pnl: (pf.perpAllTime?.pnlHistory || []).map(([t, v]) => [t, +v]), vlm: +(pf.perpAllTime?.vlm || 0), now: { av: +(ch?.marginSummary?.accountValue || 0), positions: (ch?.assetPositions || []).map((p) => p.position) } });
  const fc = fills.length ? `${day(fills[0].time / 1000)}..${day(fills[fills.length - 1].time / 1000)}` : "-";
  log(`hl ${w.id}: fills ${fills.length} (${fc}), funding rows ${funding.length} from ${funding.length ? day(funding[0].time / 1000) : "-"}, ledger ${ledger.length}`);
}

// ---------- fetch: Ethereum via Blockscout ----------
const BS = "https://eth.blockscout.com/api";
async function bsPages(action, a, maxPages) {
  const out = []; let pages = 0, truncated = false;
  for (let p = 1; p <= maxPages; p++) {
    const j = await getJson(`${BS}?module=account&action=${action}&address=${a}&page=${p}&offset=5000&sort=desc`);
    if (!Array.isArray(j.result)) { if (/no (transactions|token transfers)/i.test(j.message || "")) break; throw new Error(`${action} ${a}: ${JSON.stringify(j).slice(0, 200)}`); }
    pages++; out.push(...j.result);
    if (j.result.length < 5000) break;
    if (+j.result[j.result.length - 1].timeStamp * 1000 < START_MS) break;
    if (p === maxPages) truncated = true;
  }
  return { rows: out, pages, truncated };
}
async function fetchEVM(w) {
  const a = w.address, f = `evm-${a}.json`; if (load(f)) return log(`evm ${w.id}: cached`);
  const tok = await bsPages("tokentx", a, 8), tx = await bsPages("txlist", a, 4), itx = await bsPages("txlistinternal", a, 4);
  const lower = a.toLowerCase(), keep = (x) => +x.timeStamp * 1000 >= START_MS && (x.from?.toLowerCase() === lower || x.to?.toLowerCase() === lower) && x.from?.toLowerCase() !== x.to?.toLowerCase();
  const tokens = tok.rows.filter(keep).map((x) => ({ t: +x.timeStamp, c: x.contractAddress.toLowerCase(), sym: x.tokenSymbol, dec: +x.tokenDecimal, v: x.value, from: x.from.toLowerCase(), to: x.to.toLowerCase(), h: x.hash }));
  const eth = [...tx.rows, ...itx.rows].filter((x) => keep(x) && x.isError !== "1" && x.value !== "0").map((x) => ({ t: +x.timeStamp, c: "eth", sym: "ETH", dec: 18, v: x.value, from: x.from.toLowerCase(), to: x.to.toLowerCase(), h: x.hash }));
  const span = (r) => (r.length ? `${day(+r[r.length - 1].timeStamp)}..${day(+r[0].timeStamp)}` : "-");
  save(f, { a, fetched: new Date().toISOString(), coverage: { tokentx: { n: tok.rows.length, span: span(tok.rows), truncated: tok.truncated }, txlist: { n: tx.rows.length, span: span(tx.rows), truncated: tx.truncated }, internal: { n: itx.rows.length, span: span(itx.rows), truncated: itx.truncated } }, transfers: [...tokens, ...eth].sort((x, y) => x.t - y.t) });
  log(`evm ${w.id}: tokentx ${tok.rows.length} ${span(tok.rows)}${tok.truncated ? " TRUNCATED" : ""}, txlist ${tx.rows.length}, internal ${itx.rows.length}, kept ${tokens.length + eth.length} since ${day(START_MS / 1000)}`);
}

// ---------- symbols and prices ----------
async function binanceSymbols() {
  const c = load("bn-symbols.json"); if (c) return new Set(c);
  const out = []; let marker = "";
  for (;;) {
    const r = await fetch(`https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/monthly/klines/${marker ? `&marker=${encodeURIComponent(marker)}` : ""}`);
    const x = await r.text(); if (!r.ok) throw new Error(`s3 listing ${r.status}`);
    for (const m of x.matchAll(/<Prefix>data\/futures\/um\/monthly\/klines\/([A-Z0-9]+)\/<\/Prefix>/g)) out.push(m[1]);
    const nm = x.match(/<NextMarker>([^<]+)<\/NextMarker>/); if (!/<IsTruncated>true/.test(x) || !nm) break; marker = nm[1];
  }
  save("bn-symbols.json", out); log(`binance futures symbols: ${out.length}`); return new Set(out);
}
const ALIAS = { WETH: "ETH", WBTC: "BTC", CBBTC: "BTC", TBTC: "BTC", RNDR: "RENDER", MATIC: "POL" };
function bnSymbol(sym, set) {
  if (!sym) return null; let s = String(sym).toUpperCase();
  if (s.startsWith("XYZ:") || s.startsWith("@")) return null;
  if (/^K[A-Z]+$/.test(sym) && sym[0] === "k") s = "1000" + s.slice(1); // Hyperliquid kPEPE = 1000 PEPE
  s = ALIAS[s] || s;
  for (const c of [`${s}USDT`, `1000${s}USDT`, `1000000${s}USDT`]) if (set.has(c)) return c;
  return null;
}
async function download(url, file) {
  for (let k = 0; k < 6; k++) { try { const r = await fetch(url); if (r.status === 404) return false; if (r.ok) { fs.writeFileSync(file, Buffer.from(await r.arrayBuffer())); return true; } } catch {} await sleep(1000 * (k + 1)); }
  throw new Error(`download failed ${url}`);
}
async function zipLines(url, fn) {
  const f = path.join(tmp, path.basename(url)); if (!(await download(url, f))) return false;
  const p = spawn("unzip", ["-p", f]), rl = readline.createInterface({ input: p.stdout, crlfDelay: Infinity });
  for await (const line of rl) { if (!line || /^[a-z_]/i.test(line)) continue; fn(line); }
  await new Promise((r) => p.on("close", r)); fs.unlinkSync(f); return true;
}
// 5m bars of one Binance perp for the given months ("YYYY-MM"). Cached per symbol; missing months are added.
async function bnBars(S, months) {
  const f = `px-${S}.json`, c = load(f) || { months: [], bars: [] };
  const have = new Set(c.months), need = [...months].filter((m) => !have.has(m)).sort();
  if (!need.length) return c;
  const thisMonth = day(NOW_S).slice(0, 7), map = new Map(c.bars.map((b) => [b[0], b]));
  const add = (line) => { const x = line.split(","); map.set(+x[0] / 1000, [+x[0] / 1000, +x[1], +x[4]]); };
  for (const m of need) {
    if (m === thisMonth) { for (let t = Date.UTC(+m.slice(0, 4), +m.slice(5) - 1, 1) / 1000; t < NOW_S - 86400; t += 86400) await zipLines(`https://data.binance.vision/data/futures/um/daily/klines/${S}/5m/${S}-5m-${day(t)}.zip`, add); }
    else await zipLines(`https://data.binance.vision/data/futures/um/monthly/klines/${S}/5m/${S}-5m-${m}.zip`, add);
    if (m !== thisMonth) c.months.push(m);
  }
  c.bars = [...map.values()].sort((x, y) => x[0] - y[0]); save(f, c); log(`px ${S}: ${c.bars.length} 5m bars, months ${c.months.length}`); return c;
}
async function hlBars(coin) {
  const f = `px-HL-${coin.replace(/[^a-zA-Z0-9]/g, "_")}.json`, c = load(f); if (c) return c;
  const j = await info({ type: "candleSnapshot", req: { coin, interval: "1h", startTime: START_MS, endTime: Date.now() } }, 20);
  if (!Array.isArray(j)) throw new Error(`candles ${coin}: ${JSON.stringify(j).slice(0, 200)}`);
  const o = { bars: j.map((b) => [b.t / 1000, +b.o, +b.c]), step: 3600 }; save(f, o); log(`px HL ${coin}: ${o.bars.length} 1h bars from ${o.bars.length ? day(o.bars[0][0]) : "-"}`); return o;
}
async function tokenMeta(c) {
  const all = load("token-meta.json") || {}; if (all[c] !== undefined) return all[c];
  const j = await getJson(`https://eth.blockscout.com/api/v2/tokens/${c}`).catch(() => null);
  all[c] = j ? { sym: j.symbol, cap: j.circulating_market_cap == null ? null : +j.circulating_market_cap, px: j.exchange_rate == null ? null : +j.exchange_rate, holders: +j.holders_count || 0 } : null;
  save("token-meta.json", all); return all[c];
}

// ---------- price series ----------
function series(bars, step) { const t = new Float64Array(bars.length), o = new Float64Array(bars.length), c = new Float64Array(bars.length); bars.forEach((b, i) => { t[i] = b[0]; o[i] = b[1]; c[i] = b[2]; }); return { t, o, c, step }; }
function idxAtOrAfter(s, x) { let lo = 0, hi = s.t.length; while (lo < hi) { const m = (lo + hi) >> 1; if (s.t[m] < x) lo = m + 1; else hi = m; } return lo; }
function openAt(s, x) { const i = idxAtOrAfter(s, x); if (i >= s.t.length || s.t[i] - x > 2 * s.step) return null; return { t: s.t[i], px: s.o[i] }; }
function closeBefore(s, x) { const i = idxAtOrAfter(s, x) - 1; if (i < 0 || x - s.t[i] > 2 * s.step + s.step) return null; return s.c[i]; }
const H = [3600, 4 * 3600, 86400];
function outcome(s, tSec, dir) {
  const e = openAt(s, tSec); if (!e) return null; const r = [];
  for (const h of H) { const x = openAt(s, e.t + h); r.push(x ? dir * (x.px / e.px - 1) : null); }
  const p = closeBefore(s, tSec - 4 * 3600 + 1), pre = p ? dir * (e.px / p - 1) : null;
  return { entryT: e.t, entry: e.px, r, pre };
}

// ---------- events ----------
const THRESH = [1e6, 5e6, 25e6];
function fillEvents(w, fills, coinOk, min) {
  const by = new Map(); for (const f of fills) { if (!coinOk(f.coin)) continue; if (!by.has(f.coin)) by.set(f.coin, []); by.get(f.coin).push(f); }
  const ev = [];
  for (const [coin, fs_] of by) {
    let lastT = -Infinity, base = 0, pos = 0, peak = 0;
    for (const f of fs_) {
      if (f.t - lastT > 30 * 60000) { base = f.sp; peak = 0; }
      pos = f.sp + (f.side === "B" ? f.sz : -f.sz); lastT = f.t;
      const d = pos - base, usd = Math.abs(d) * f.px;
      if (usd >= min) { ev.push({ w: w.id, coin, src: "fills", t: Math.round(f.t / 1000) + 60, dir: Math.sign(d), usd, kind: Math.abs(pos) > Math.abs(base) && Math.sign(pos) === Math.sign(d) ? "add" : "cut" }); base = pos; }
    }
  }
  return ev;
}
function dailyEvents(w, funding, coinOk, closeOf, min) {
  const by = new Map(); // coin -> Map(daySec -> time-weighted average position)
  for (const r of funding) { if (!coinOk(r.coin)) continue; const d = Math.floor(r.t / 86400000) * 86400; if (!by.has(r.coin)) by.set(r.coin, new Map()); const m = by.get(r.coin); m.set(d, (m.get(d) || 0) + r.szi * (r.n ?? 1) / 24); }
  const ev = [];
  for (const [coin, m] of by) {
    const days = [...m.keys()].sort((a, b) => a - b); if (!days.length) continue;
    for (let d = days[0]; d <= days[days.length - 1] + 86400; d += 86400) {
      const p0 = m.get(d - 86400) || 0, p1 = m.get(d) || 0, dlt = p1 - p0; if (!dlt) continue;
      const px = closeOf(coin, d + 86400); if (!px) continue;
      const usd = Math.abs(dlt) * px; if (usd < min) continue;
      ev.push({ w: w.id, coin, src: "daily", t: d + 86400, dir: Math.sign(dlt), usd, kind: Math.abs(p1) > Math.abs(p0) && Math.sign(p1) === Math.sign(dlt) ? "add" : "cut" });
    }
  }
  return ev;
}
function transferEvents(w, transfers, tokOk, pxOf, min) {
  const by = new Map(); for (const x of transfers) { const k = tokOk(x); if (!k) continue; if (!by.has(k)) by.set(k, []); by.get(k).push(x); }
  const a = w.address.toLowerCase(), ev = [];
  for (const [coin, xs] of by) {
    let lastT = -Infinity, lastDir = 0, cum = 0;
    for (const x of xs) {
      const dir = x.to === a ? 1 : -1, amt = Number(BigInt(x.v)) / 10 ** x.dec, px = pxOf(coin, x.t); if (!px) continue;
      if (x.t - lastT > 3600 || dir !== lastDir) cum = 0;
      cum += amt * px; lastT = x.t; lastDir = dir;
      if (cum >= min) { ev.push({ w: w.id, coin, src: "transfers", t: x.t + 60, dir, usd: cum, kind: dir > 0 ? "in" : "out" }); cum = 0; }
    }
  }
  return ev;
}

// ---------- the study ----------
function mean(a) { return a.length ? a.reduce((s, x) => s + x, 0) / a.length : null; }
function tstat(a) { const n = a.length; if (n < 3) return null; const m = mean(a), sd = Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (n - 1)); return sd ? m / (sd / Math.sqrt(n)) : null; }
function independent(ev) { const last = new Map(), out = []; for (const e of [...ev].sort((x, y) => x.t - y.t)) { const l = last.get(e.coin); if (l != null && e.t - l < 86400) continue; last.set(e.coin, e.t); out.push(e); } return out; }
function score(ev, seriesOf) {
  const R = rng(20261122), done = [];
  for (const e of ev) {
    const s = seriesOf(e.coin); if (!s) continue; const o = outcome(s, e.t, e.dir); if (!o || o.r.every((x) => x == null)) continue;
    const base = H.map(() => []);
    for (let k = 0; k < 100; k++) { const u = e.t + Math.round((R() * 2 - 1) * 15 * 86400); const b = outcome(s, u, e.dir); if (b) b.r.forEach((x, i) => x != null && base[i].push(x)); }
    done.push({ ...e, entry: o.entry, r: o.r, pre: o.pre, base: base.map((b) => (b.length >= 20 ? mean(b) : null)), baseHit: base.map((b) => (b.length >= 20 ? b.filter((x) => x > 0).length / b.length : null)) });
  }
  return done;
}
const bp = (x) => (x == null ? null : Math.round(x * 1e5) / 10); // fraction -> basis points, 0.1 bp
function summarize(sc) {
  const ind = independent(sc), out = { events: sc.length, independent: ind.length, from: sc.length ? day(Math.min(...sc.map((e) => e.t))) : null, to: sc.length ? day(Math.max(...sc.map((e) => e.t))) : null, h: {} };
  H.forEach((h, i) => {
    const ok = (e) => e.r[i] != null && e.base[i] != null, all = sc.filter(ok), ii = ind.filter(ok), x = ii.map((e) => e.r[i] - e.base[i]);
    const half = Math.floor(ii.length / 2), x1 = x.slice(0, half), x2 = x.slice(half);
    out.h[`${h / 3600}h`] = { n: all.length, nInd: ii.length, hit: all.length ? +(all.filter((e) => e.r[i] > 0).length / all.length).toFixed(3) : null, baseHit: all.length ? +mean(all.map((e) => e.baseHit[i])).toFixed(3) : null,
      avgBp: bp(mean(all.map((e) => e.r[i]))), baseBp: bp(mean(all.map((e) => e.base[i]))), excessBp: bp(mean(all.map((e) => e.r[i] - e.base[i]))), excessIndBp: bp(mean(x)), tInd: tstat(x) == null ? null : +tstat(x).toFixed(2),
      half1Bp: bp(mean(x1)), half2Bp: bp(mean(x2)) };
  });
  out.preMove4hBp = bp(mean(sc.filter((e) => e.pre != null).map((e) => e.pre)));
  return out;
}
function verdict(s) {
  if (!s || s.independent < 20) return "TOO FEW";
  const cells = Object.values(s.h).filter((c) => c.nInd >= 20 && c.tInd != null);
  if (cells.some((c) => c.nInd >= 30 && c.tInd >= 3 && c.half1Bp > 0 && c.half2Bp > 0)) return "EDGE";
  if (cells.some((c) => c.tInd >= 2)) return "WEAK";
  return "NONE";
}

async function study() {
  const symSet = await binanceSymbols(), wallets = LIST.wallets.filter((w) => w.studied && w.address);
  const data = Object.fromEntries(wallets.map((w) => [w.id, load(w.chain === "hyperliquid" ? `hl-${w.address}.json` : `evm-${w.address}.json`)]));
  // markets the wallets touched, and the months around their activity (+-16 days for the baseline)
  const need = new Map(), hlNeed = new Set(), addM = (S, t) => { if (!need.has(S)) need.set(S, new Set()); for (const k of [-16, 0, 2]) need.get(S).add(day(t + k * 86400).slice(0, 7)); };
  const metaOk = new Map();
  for (const w of wallets) {
    const d = data[w.id]; if (!d) { log(`no data for ${w.id}: run fetch`); continue; }
    if (w.chain === "hyperliquid") {
      for (const f of d.fills) { if (f.coin.startsWith("xyz:")) hlNeed.add(f.coin); else { const S = bnSymbol(f.coin, symSet); if (S) addM(S, f.t / 1000); } }
      for (const r of d.funding) { if (r.coin.startsWith("xyz:")) hlNeed.add(r.coin); else { const S = bnSymbol(r.coin, symSet); if (S) addM(S, r.t / 1000); } }
    } else {
      const contracts = new Map(); for (const x of d.transfers) if (bnSymbol(x.sym, symSet)) contracts.set(x.c, x.sym);
      for (const [c, sym] of contracts) { if (c === "eth") { metaOk.set(c, { sym: "ETH", S: "ETHUSDT", px: null }); continue; } const m = await tokenMeta(c); if (m && m.cap >= 1e8 && m.px > 0 && !(Math.abs(m.px - 1) < 0.05)) metaOk.set(c, { sym, S: bnSymbol(sym, symSet), px: m.px }); }
      for (const x of d.transfers) { const m = metaOk.get(x.c); if (m) addM(m.S, x.t); }
    }
  }
  const S = new Map();
  for (const [sym, months] of need) S.set(sym, series((await bnBars(sym, months)).bars, 300));
  for (const coin of hlNeed) { const c = await hlBars(coin); S.set(coin, series(c.bars, 3600)); }
  // collision check: Binance must agree with Hyperliquid's own fill prices (an HL "LIT" is not necessarily Binance's LITUSDT)
  const hlMap = new Map(), dropped = [];
  for (const w of wallets.filter((x) => x.chain === "hyperliquid")) for (const f of data[w.id]?.fills || []) {
    if (hlMap.has(f.coin)) continue; const sym = f.coin.startsWith("xyz:") ? f.coin : bnSymbol(f.coin, symSet); if (!sym || !S.get(sym)) continue;
    const fs_ = (data[w.id].fills || []).filter((x) => x.coin === f.coin), devs = [];
    for (const x of fs_.filter((_, i) => i % Math.max(1, Math.floor(fs_.length / 50)) === 0)) { const p = closeBefore(S.get(sym), x.t / 1000 + 1); if (p) devs.push(Math.abs(p / x.px - 1)); }
    devs.sort((a, b) => a - b); const med = devs.length ? devs[Math.floor(devs.length / 2)] : null;
    if (med != null && med < 0.03) hlMap.set(f.coin, sym); else { hlMap.set(f.coin, null); dropped.push(`${f.coin}->${sym} (median price gap ${med == null ? "n/a" : (med * 100).toFixed(1) + "%"})`); }
  }
  // the same check for ERC-20s: Binance's last close against blockscout's exchange_rate
  for (const [c, m] of metaOk) { if (c === "eth") continue; const s = S.get(m.S); const last = s && s.c.length ? s.c[s.c.length - 1] : null; if (!last || Math.abs(last / m.px - 1) > 0.15) { dropped.push(`${m.sym}(${c.slice(0, 10)})->${m.S} (binance ${last} vs blockscout ${m.px})`); metaOk.delete(c); } }
  if (dropped.length) log(`markets dropped: ${dropped.join("; ")}`);
  // Hyperliquid coin -> its price series (xyz:* = HL's own 1h candles, the rest = Binance 5m after the collision check)
  const hlSeries = (coin) => { if (hlMap.has(coin) && hlMap.get(coin) == null) return null; return S.get(coin.startsWith("xyz:") ? coin : bnSymbol(coin, symSet)) || null; };

  const results = {}, pooled = {}, forCopy = [];
  for (const w of wallets) {
    const d = data[w.id]; if (!d) continue; const r = { coverage: {}, bySource: {} };
    const runs = [];
    if (w.chain === "hyperliquid") {
      r.coverage = { fills: d.fills.length, fillsFrom: d.fills.length ? day(d.fills[0].t / 1000) : null, fillsTo: d.fills.length ? day(d.fills[d.fills.length - 1].t / 1000) : null,
        fundingFrom: d.funding.length ? day(d.funding[0].t / 1000) : null, deposits: d.ledger.filter((x) => x.type === "deposit").length, lifetimePnl: d.pnl.length ? Math.round(d.pnl[d.pnl.length - 1][1]) : null, lifetimeVolume: Math.round(d.vlm), accountValueNow: d.now.av, openNow: d.now.positions.map((p) => ({ coin: p.coin, szi: +p.szi, usd: Math.round(+p.positionValue) })) };
      // a market counts when its price series exists and (if the wallet has fills in it) passed the collision check
      const dCoin = (c) => (hlMap.has(c) ? hlMap.get(c) != null : !!hlSeries(c));
      for (const min of THRESH) {
        runs.push(["fills", min, fillEvents(w, d.fills, (c) => hlMap.get(c) != null, min)]);
        runs.push(["daily", min, dailyEvents(w, d.funding, dCoin, (c, t) => (hlSeries(c) ? closeBefore(hlSeries(c), t) : null), min)]);
      }
    } else {
      const tokOk = (x) => metaOk.get(x.c)?.S || null;
      r.coverage = { ...d.coverage, tokensKept: [...new Set(d.transfers.map((x) => metaOk.get(x.c)?.S).filter(Boolean))] };
      const pxOf = (S_, t) => (S.get(S_) ? closeBefore(S.get(S_), t) : null);
      for (const min of THRESH) runs.push(["transfers", min, transferEvents(w, d.transfers, tokOk, pxOf, min)]);
    }
    const so = (coin) => (w.chain === "hyperliquid" ? hlSeries(coin) : S.get(coin) || null);
    for (const [src, min, ev] of runs) {
      const sc = score(ev, so), key = `${src}>=${min / 1e6}M`;
      r.bySource[key] = { all: summarize(sc), add: summarize(sc.filter((e) => e.kind === "add" || e.kind === "in")), cut: summarize(sc.filter((e) => e.kind === "cut" || e.kind === "out")),
        markets: Object.fromEntries([...new Set(sc.map((e) => e.coin))].map((c) => [c, sc.filter((e) => e.coin === c).length])),
        biggest: sc.sort((a, b) => b.usd - a.usd).slice(0, 5).map((e) => ({ t: new Date(e.t * 1000).toISOString().slice(0, 16), coin: e.coin, dir: e.dir > 0 ? "up" : "down", kind: e.kind, usdM: +(e.usd / 1e6).toFixed(1), r1hBp: bp(e.r[0]), r4hBp: bp(e.r[1]), r24hBp: bp(e.r[2]) })) };
      const g = w.category.startsWith("hyperliquid") || w.category === "exchange-or-team-insider" ? "hyperliquid-flagged" : w.category === "market-maker" || w.category === "fund" ? "market-makers-funds" : "trump-linked-and-politicians";
      const pk = `${g}|${key}`; (pooled[pk] ||= []).push(...sc);
      if (min === 1e6 && src !== "daily") for (const e of sc) if (e.kind === "add" || e.kind === "in") forCopy.push({ ...e, sym: w.chain === "hyperliquid" ? (e.coin.startsWith("xyz:") ? null : bnSymbol(e.coin, symSet)) : e.coin });
    }
    const main = r.bySource[w.chain === "hyperliquid" ? "fills>=1M" : "transfers>=1M"], alt = w.chain === "hyperliquid" ? r.bySource["daily>=1M"] : null;
    r.verdict = { main: verdict(main?.all), daily: alt ? verdict(alt.all) : undefined };
    results[w.id] = r; log(`${w.id}: ${JSON.stringify(Object.fromEntries(Object.entries(r.bySource).map(([k, v]) => [k, [v.all.events, v.all.independent, v.all.h["24h"]?.excessIndBp, v.all.h["24h"]?.tInd]])))}`);
  }
  const pooledOut = Object.fromEntries(Object.entries(pooled).map(([k, sc]) => [k, { all: summarize(sc), add: summarize(sc.filter((e) => e.kind === "add" || e.kind === "in")) }]));
  // ranking: by independent large moves (>= $1M) and whether they came before price moves (24h excess t on independent events)
  const ranking = wallets.filter((w) => results[w.id]).map((w) => {
    const r = results[w.id], cands = Object.entries(r.bySource).filter(([k]) => k.endsWith(">=1M"));
    const best = cands.map(([k, v]) => ({ k, s: v.all })).sort((a, b) => b.s.independent - a.s.independent)[0];
    const c = best?.s.h["24h"] || {}, c4 = best?.s.h["4h"] || {}, c1 = best?.s.h["1h"] || {};
    return { id: w.id, address: w.address, label: w.label, source: best?.k, events: best?.s.events || 0, independent: best?.s.independent || 0, excess1hBp: c1.excessIndBp ?? null, t1h: c1.tInd ?? null, excess4hBp: c4.excessIndBp ?? null, t4h: c4.tInd ?? null, excess24hBp: c.excessIndBp ?? null, t24h: c.tInd ?? null, hit24h: c.hit ?? null, baseHit24h: c.baseHit ?? null, verdict: verdict(best?.s) };
  }).sort((a, b) => ({ EDGE: 0, WEAK: 1, NONE: 2, "TOO FEW": 3 }[a.verdict] - { EDGE: 0, WEAK: 1, NONE: 2, "TOO FEW": 3 }[b.verdict]) || (b.t24h ?? -99) - (a.t24h ?? -99) || b.independent - a.independent);
  const copy = copyTest(forCopy);
  for (const w of LIST.wallets) if (results[w.id]) w.study = results[w.id];
  LIST.officeCopy = copy;
  LIST.pooled = pooledOut; LIST.ranking = ranking; LIST.droppedMarkets = dropped; LIST.studyRun = new Date().toISOString();
  fs.writeFileSync(listFile, JSON.stringify(LIST, null, 1));
  log("\nRANKING"); for (const x of ranking) log(`${x.verdict.padEnd(8)} ${x.id.padEnd(34)} ${String(x.source).padEnd(16)} ev ${String(x.events).padStart(5)} ind ${String(x.independent).padStart(4)} | 1h ${x.excess1hBp} (t ${x.t1h}) 4h ${x.excess4hBp} (t ${x.t4h}) 24h ${x.excess24hBp} (t ${x.t24h}) hit ${x.hit24h} vs ${x.baseHit24h}`);
  log(`\nOFFICE COPY (lab.js wide bracket, ${copy.window}): ${JSON.stringify(copy.copy)} | random ${JSON.stringify(copy.random)}`);
  log("\nPOOLED"); for (const [k, v] of Object.entries(pooledOut)) log(`${k.padEnd(46)} ev ${v.all.events} ind ${v.all.independent} | ${["1h", "4h", "24h"].map((h) => `${h} ${v.all.h[h]?.excessIndBp}bp t ${v.all.h[h]?.tInd}`).join(" | ")} | add-only 24h ${v.add.h["24h"]?.excessIndBp}bp t ${v.add.h["24h"]?.tInd}`);
}

// ---------- copy the "add" events with the office's own bench (src/strategy/lab.js), where the 1m cache covers them ----------
// Same fills, fees and random baseline as proof/smart-money-backtest.json: next 1m open after the event (already +60 s), fee
// 0.04%/side, the "wide" bracket every family pick ended on (stop 6 x ATR5m, 3R, 24 h), matched random entries (5 seeds).
// The 1m cache (bin/fetch-binance.mjs) holds 180 days of 11 markets, so only events inside that window can be copied.
function copyTest(evs) {
  const base = path.join(dir, ".cache"), ctx = {}, symOf = {};
  for (const f of fs.readdirSync(base)) { const m = f.match(/^bn-([A-Z]+)-1m\.json$/); if (!m) continue; symOf[m[1] === "GOLD" ? "XAUUSDT" : `${m[1]}USDT`] = m[1]; }
  const used = [...new Set(evs.map((e) => symOf[e.sym]).filter(Boolean))];
  for (const m of used) ctx[m] = L.market(JSON.parse(fs.readFileSync(path.join(base, `bn-${m}-1m.json`), "utf8")), m);
  const lo = Math.min(...Object.values(ctx).map((c) => c.b1[0].t)), hi = Math.max(...Object.values(ctx).map((c) => c.b1[c.b1.length - 1].t)) - 86400;
  const byW = new Map(); for (const e of evs) { const m = symOf[e.sym]; if (!m || e.t < lo || e.t > hi) continue; const k = e.w; if (!byW.has(k)) byW.set(k, []); byW.get(k).push({ ...e, coin: m }); }
  const trades = [];
  for (const [w, list] of byW) for (const e of independent(list)) { const t = L.trade(ctx[e.coin], L.nextBar(e.t), e.dir, { stopAtr: 6, rr: 3, maxHoldMin: 1440 }); if (t) trades.push({ ...t, market: e.coin, wallet: w }); }
  const days = (hi - lo) / 86400, rnd = []; for (let s = 1; s <= 5; s++) rnd.push(...L.randomLike(ctx, trades, s * 7919, { stopAtr: 6 }));
  const perWallet = Object.fromEntries([...new Set(trades.map((t) => t.wallet))].map((w) => [w, L.summary(trades.filter((t) => t.wallet === w), days)]));
  return { window: lo === Infinity ? "none" : `${day(lo)}..${day(hi)}`, markets: used, copy: L.summary(trades, days), random: L.summary(rnd, days * 5), perWallet };
}

if (stage === "fetch" || stage === "all") {
  for (const w of LIST.wallets.filter((x) => x.studied && x.chain === "hyperliquid")) await fetchHL(w);
  const evm = LIST.wallets.filter((x) => x.studied && x.chain === "ethereum");
  for (let i = 0; i < evm.length; i += 3) await Promise.all(evm.slice(i, i + 3).map((w) => fetchEVM(w).catch((e) => log(`evm ${w.id} failed: ${e.message}`))));
}
if (stage === "study" || stage === "prices" || stage === "all") await study();
