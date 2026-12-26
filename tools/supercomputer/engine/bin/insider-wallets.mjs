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
//     module=account&action=tokentx|txlist|txlistinternal&address&page=1&offset=5000&sort=desc&endblock -> {message, result:[{timeStamp,
//       blockNumber,from,to,value,contractAddress,tokenSymbol,tokenDecimal,hash (internal rows: transactionHash + index),isError}]}.
//       page x offset must be <= 10000, so paging is by endblock. tokentx rows carry no log index. Wallets receive spam tokens with real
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
import { series, closeBefore, outcome, THRESH, fillEvents, dailyEvents, transferEvents, independent, score, bp, summarize, verdict } from "../src/strategy/insiderWallets.js";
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
// Blockscout refuses page x offset > 10000 ("Result window is too large"), so page by block instead: always page 1, newest
// first, endblock = the oldest block of the previous page (inclusive; repeats de-duplicated).
async function bsPages(action, a, maxPages) {
  const out = [], seen = new Set(); let pages = 0, truncated = false, end = 99999999;
  for (let p = 1; p <= maxPages; p++) {
    const j = await getJson(`${BS}?module=account&action=${action}&address=${a}&page=1&offset=5000&sort=desc&startblock=0&endblock=${end}`);
    if (!Array.isArray(j.result)) { if (/no (transactions|token transfers)|not found/i.test(j.message || "")) break; throw new Error(`${action} ${a}: ${JSON.stringify(j).slice(0, 200)}`); }
    pages++;
    for (const x of j.result) { const k = `${x.hash ?? x.transactionHash}|${x.index ?? ""}|${x.contractAddress}|${x.from}|${x.to}|${x.value}`; if (!seen.has(k)) { seen.add(k); out.push(x); } }
    if (j.result.length < 5000) break;
    const last = j.result[j.result.length - 1];
    if (+last.timeStamp * 1000 < START_MS) break;
    if (p === maxPages) { truncated = true; break; }
    end = +last.blockNumber < end ? +last.blockNumber : end - 1;
  }
  out.sort((x, y) => +y.timeStamp - +x.timeStamp);
  return { rows: out, pages, truncated };
}
async function fetchEVM(w) {
  const a = w.address, f = `evm-${a}.json`; if (load(f)) return log(`evm ${w.id}: cached`);
  const tok = await bsPages("tokentx", a, 8), tx = await bsPages("txlist", a, 4), itx = await bsPages("txlistinternal", a, 8);
  const lower = a.toLowerCase(), keep = (x) => +x.timeStamp * 1000 >= START_MS && (x.from?.toLowerCase() === lower || x.to?.toLowerCase() === lower) && x.from?.toLowerCase() !== x.to?.toLowerCase();
  const tokens = tok.rows.filter(keep).map((x) => ({ t: +x.timeStamp, c: x.contractAddress.toLowerCase(), sym: x.tokenSymbol, dec: +x.tokenDecimal, v: x.value, from: x.from.toLowerCase(), to: x.to.toLowerCase(), h: x.hash }));
  const eth = [...tx.rows, ...itx.rows].filter((x) => keep(x) && x.isError !== "1" && x.value !== "0").map((x) => ({ t: +x.timeStamp, c: "eth", sym: "ETH", dec: 18, v: x.value, from: x.from.toLowerCase(), to: x.to.toLowerCase(), h: x.hash ?? x.transactionHash }));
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
const unitOf = (S_) => (S_.startsWith("1000000") ? 1e6 : S_.startsWith("1000") ? 1e3 : 1);
async function bnLastClose(S_) { // close of the newest published daily 5m file (yesterday or the day before)
  const all = load("bn-last.json") || {}; if (all[S_] !== undefined) return all[S_];
  let last = null;
  for (const back of [1, 2, 3]) { const d = day(NOW_S - back * 86400); if (await zipLines(`https://data.binance.vision/data/futures/um/daily/klines/${S_}/5m/${S_}-5m-${d}.zip`, (line) => { last = +line.split(",")[4]; })) break; }
  all[S_] = last; save("bn-last.json", all); return last;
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
    if (med != null && med < 0.03) hlMap.set(f.coin, sym); else { hlMap.set(f.coin, null); dropped.push(`${f.coin}->${sym} (${med == null ? "no candles at its fill times" : "median price gap " + (med * 100).toFixed(1) + "%"})`); }
  }
  // the same check for ERC-20s: Binance's close of the last published day against blockscout's exchange_rate (both are "now";
  // 1000PEPEUSDT quotes 1000 tokens, so the Binance price is divided by that unit)
  for (const [c, m] of metaOk) {
    if (c === "eth") continue; const last = await bnLastClose(m.S), unit = unitOf(m.S);
    if (!last || Math.abs(last / unit / m.px - 1) > 0.15) { dropped.push(`${m.sym}(${c.slice(0, 10)})->${m.S} (binance ${last == null ? "n/a" : last / unit} vs blockscout ${m.px})`); metaOk.delete(c); }
  }
  if (dropped.length) log(`markets left out: ${dropped.join("; ")}`);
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
      const pxOf = (S_, t) => { const p = S.get(S_) ? closeBefore(S.get(S_), t) : null; return p == null ? null : p / unitOf(S_); }; // USD per token
      for (const min of THRESH) runs.push(["transfers", min, transferEvents(w, d.transfers, tokOk, pxOf, min)]);
    }
    const so = (coin) => (w.chain === "hyperliquid" ? hlSeries(coin) : S.get(coin) || null);
    // The wallet is on this list BECAUSE of one famous trade. Counting that trade proves only that it was picked well, so every
    // verdict and the ranking use the events OUTSIDE the famous window ("exFamous"); "famous" shows the trade itself.
    const fw = w.famous ? [Date.parse(w.famous.from) / 1000, Date.parse(w.famous.to) / 1000 + 86400] : null, inF = (e) => fw && e.t >= fw[0] && e.t < fw[1] + 86400;
    for (const [src, min, ev0] of runs) {
      const sc0 = score(ev0, so), sc = sc0.filter((e) => !inF(e)), key = `${src}>=${min / 1e6}M`;
      r.bySource[key] = { famous: summarize(sc0.filter(inF)), exFamous: summarize(sc), add: summarize(sc.filter((e) => e.kind === "add" || e.kind === "in")), cut: summarize(sc.filter((e) => e.kind === "cut" || e.kind === "out")),
        markets: Object.fromEntries([...new Set(sc.map((e) => e.coin))].map((c) => [c, sc.filter((e) => e.coin === c).length])),
        biggest: [...sc0].sort((a, b) => b.usd - a.usd).slice(0, 5).map((e) => ({ t: new Date(e.t * 1000).toISOString().slice(0, 16), coin: e.coin, dir: e.dir > 0 ? "up" : "down", kind: e.kind, usdM: +(e.usd / 1e6).toFixed(1), r1hBp: bp(e.r[0]), r4hBp: bp(e.r[1]), r24hBp: bp(e.r[2]) })) };
      const g = w.category.startsWith("hyperliquid") || w.category === "exchange-or-team-insider" ? "hyperliquid-flagged" : w.category === "market-maker" || w.category === "fund" ? "market-makers-funds" : "trump-linked-and-politicians";
      const pk = `${g}|${key}`; (pooled[pk] ||= []).push(...sc);
      if (min === 1e6 && src !== "daily") for (const e of sc) if (e.kind === "add" || e.kind === "in") forCopy.push({ ...e, sym: w.chain === "hyperliquid" ? (e.coin.startsWith("xyz:") ? null : bnSymbol(e.coin, symSet)) : e.coin });
    }
    const main = r.bySource[w.chain === "hyperliquid" ? "fills>=1M" : "transfers>=1M"], alt = w.chain === "hyperliquid" ? r.bySource["daily>=1M"] : null;
    r.verdict = { main: verdict(main?.exFamous), daily: alt ? verdict(alt.exFamous) : undefined };
    results[w.id] = r; log(`${w.id}: ${JSON.stringify(Object.fromEntries(Object.entries(r.bySource).map(([k, v]) => [k, [v.exFamous.events, v.exFamous.independent, v.exFamous.h["24h"]?.excessIndBp, v.exFamous.h["24h"]?.tInd, "famous", v.famous.events, v.famous.h["24h"]?.avgBp]])))}`);
  }
  const pooledOut = Object.fromEntries(Object.entries(pooled).map(([k, sc]) => [k, { all: summarize(sc), add: summarize(sc.filter((e) => e.kind === "add" || e.kind === "in")) }]));
  // ranking: by independent large moves (>= $1M) and whether they came before price moves (24h excess t on independent events)
  const ranking = wallets.filter((w) => results[w.id]).map((w) => {
    const r = results[w.id], cands = Object.entries(r.bySource).filter(([k]) => k.endsWith(">=1M"));
    const best = cands.map(([k, v]) => ({ k, s: v.exFamous, f: v.famous })).sort((a, b) => b.s.independent - a.s.independent)[0];
    const c = best?.s.h["24h"] || {}, c4 = best?.s.h["4h"] || {}, c1 = best?.s.h["1h"] || {};
    return { id: w.id, address: w.address, label: w.label, source: best?.k, events: best?.s.events || 0, independent: best?.s.independent || 0, excess1hBp: c1.excessIndBp ?? null, t1h: c1.tInd ?? null, excess4hBp: c4.excessIndBp ?? null, t4h: c4.tInd ?? null, excess24hBp: c.excessIndBp ?? null, t24h: c.tInd ?? null, hit24h: c.hit ?? null, baseHit24h: c.baseHit ?? null, famousEvents: best?.f.events || 0, famous24hBp: best?.f.h["24h"]?.avgBp ?? null, verdict: verdict(best?.s) };
  }).sort((a, b) => ({ EDGE: 0, WEAK: 1, NONE: 2, "TOO FEW": 3 }[a.verdict] - { EDGE: 0, WEAK: 1, NONE: 2, "TOO FEW": 3 }[b.verdict]) || (b.t24h ?? -99) - (a.t24h ?? -99) || b.independent - a.independent);
  const copy = await copyTest(forCopy);
  for (const w of LIST.wallets) if (results[w.id]) w.study = results[w.id];
  LIST.officeCopy = copy;
  LIST.pooled = pooledOut; LIST.ranking = ranking; LIST.droppedMarkets = dropped; LIST.studyRun = new Date().toISOString();
  fs.writeFileSync(listFile, JSON.stringify(LIST, null, 1));
  log("\nRANKING"); for (const x of ranking) log(`${x.verdict.padEnd(8)} ${x.id.padEnd(34)} ${String(x.source).padEnd(16)} ev ${String(x.events).padStart(5)} ind ${String(x.independent).padStart(4)} | 1h ${x.excess1hBp} (t ${x.t1h}) 4h ${x.excess4hBp} (t ${x.t4h}) 24h ${x.excess24hBp} (t ${x.t24h}) hit ${x.hit24h} vs ${x.baseHit24h}`);
  log(`\nOFFICE COPY (lab.js, ${copy.bracket}): ${JSON.stringify(copy.copy)} | random ${JSON.stringify(copy.random)}`);
  log("\nPOOLED"); for (const [k, v] of Object.entries(pooledOut)) log(`${k.padEnd(46)} ev ${v.all.events} ind ${v.all.independent} | ${["1h", "4h", "24h"].map((h) => `${h} ${v.all.h[h]?.excessIndBp}bp t ${v.all.h[h]?.tInd}`).join(" | ")} | add-only 24h ${v.add.h["24h"]?.excessIndBp}bp t ${v.add.h["24h"]?.tInd}`);
}

// ---------- copy the "add" events with the office's own bench (src/strategy/lab.js) ----------
// Same fills, fees and random baseline as proof/smart-money-backtest.json: next 1m open after the event (already +60 s), fee
// 0.04%/side, the "wide" bracket every family pick ended on (stop 6 x ATR5m, 3R, 24 h), matched random entries (5 seeds, same
// UTC day). The 180-day 1m cache does not reach back to these wallets' big moves, so the 1m bars of the day before, the day of
// and the day after each event are read from the Binance archive (daily/klines/<S>/1m, same columns as the 5m files).
async function bn1m(S, days) {
  const f = `m1-${S}.json`, c = load(f) || { days: [], bars: [] }, have = new Set(c.days), map = new Map(c.bars.map((b) => [b.t, b]));
  let added = 0;
  for (const d of [...days].sort()) {
    if (have.has(d) || Date.parse(d) / 1000 > NOW_S - 2 * 86400) continue;
    await zipLines(`https://data.binance.vision/data/futures/um/daily/klines/${S}/1m/${S}-1m-${d}.zip`, (line) => { const x = line.split(","); const t = +x[0] / 1000; map.set(t, { t, o: +x[1], h: +x[2], l: +x[3], c: +x[4], v: +x[5] }); });
    c.days.push(d); added++;
  }
  if (added) { c.bars = [...map.values()].sort((x, y) => x.t - y.t); save(f, c); log(`1m ${S}: +${added} days, ${c.days.length} days cached`); }
  return c.bars;
}
async function copyTest(evs) {
  const byW = new Map(); for (const e of evs) { if (!e.sym) continue; if (!byW.has(e.w)) byW.set(e.w, []); byW.get(e.w).push(e); }
  const picks = [...byW.entries()].flatMap(([w, list]) => independent(list.map((e) => ({ ...e, coin: e.sym }))).map((e) => ({ ...e, wallet: w })));
  const need = new Map(); for (const e of picks) { if (!need.has(e.sym)) need.set(e.sym, new Set()); for (const k of [-1, 0, 1]) need.get(e.sym).add(day(e.t + k * 86400)); }
  const ctx = {}; for (const [S_, days] of need) { const b = await bn1m(S_, days); if (b.length) ctx[S_] = L.market(b, S_); }
  const trades = [];
  for (const e of picks) { const c = ctx[e.sym]; if (!c) continue; const t = L.trade(c, L.nextBar(e.t), e.dir, { stopAtr: 6, rr: 3, maxHoldMin: 1440 }); if (t) trades.push({ ...t, market: e.sym, wallet: e.wallet }); }
  log(`office copy: ${evs.length} add events >= $1M, ${picks.length} independent, ${trades.length} copied`);
  const span = trades.length ? (Math.max(...trades.map((t) => t.entryT)) - Math.min(...trades.map((t) => t.entryT))) / 86400 : 0, rnd = [];
  for (let s = 1; s <= 5; s++) rnd.push(...L.randomLike(ctx, trades, s * 7919));
  const perWallet = Object.fromEntries([...new Set(trades.map((t) => t.wallet))].map((w) => [w, L.summary(trades.filter((t) => t.wallet === w), span)]));
  return { bracket: "stop 6 x ATR5m, 3R, 24 h, fee 0.04%/side", events: picks.length, copy: L.summary(trades, span), random: L.summary(rnd, span * 5), perWallet };
}

if (stage === "fetch" || stage === "all") {
  for (const w of LIST.wallets.filter((x) => x.studied && x.chain === "hyperliquid")) await fetchHL(w);
  const evm = LIST.wallets.filter((x) => x.studied && x.chain === "ethereum");
  for (let i = 0; i < evm.length; i += 3) await Promise.all(evm.slice(i, i + 3).map((w) => fetchEVM(w).catch((e) => log(`evm ${w.id} failed: ${e.message}`))));
}
if (stage === "study" || stage === "prices" || stage === "all") await study();
