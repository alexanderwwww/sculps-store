// The whale engine: connects every keyless source, turns each into normalized events, names the wallets, sizes them,
// and scores whether price followed them. No UI. Use:
//   const eng = await startEngine({ dir, settings, onEvent }); ... eng.stop();
import fs from "node:fs";
import path from "node:path";
import { EventEmitter } from "node:events";
import { makeEvent, direction } from "./events.js";
import { Thresholds } from "./thresholds.js";
import { Registry } from "./registry.js";
import { PriceBook } from "./prices.js";
import { Scorer } from "./scoring.js";
import { Feed, Limiter, postJson, getJson } from "./net.js";
import { loadLabels } from "./labels.js";
import * as HL from "./sources/hyperliquid.js";
import * as KR from "./sources/kraken.js";
import { btcMove, xrpMove, ethMoves, erc20Move, solMoves, ETH_TOKENS, TRANSFER_TOPIC } from "./sources/chains.js";

export const DEFAULTS = JSON.parse(fs.readFileSync(new URL("../settings.json", import.meta.url), "utf8"));

export function mergeSettings(base, over) {
  if (!over || typeof over !== "object" || Array.isArray(over)) return over === undefined ? base : over;
  const out = { ...base };
  for (const [k, v] of Object.entries(over)) out[k] = base && typeof base[k] === "object" && !Array.isArray(base[k]) ? mergeSettings(base[k], v) : v;
  return out;
}

export const krakenV2Name = (ws) => String(ws || "").replace(/^XBT\//, "BTC/").replace(/^XDG\//, "DOGE/");

// Which of the configured markets really exist right now (rule 36: discovered live, not assumed).
export async function discoverMarkets(assets, log = () => {}) {
  const have = { hl: new Set(), krakenSpot: new Set(), krakenFut: new Set() };
  try {
    have.hl = new Set((await postJson(HL.HL_INFO, { type: "meta" })).universe.map((u) => u.name));
    const dexes = (await postJson(HL.HL_INFO, { type: "perpDexs" })).filter(Boolean).map((d) => d.name);
    for (const d of new Set(Object.values(assets).map((a) => a.hl).filter((c) => c && c.includes(":")).map((c) => c.split(":")[0]))) {
      if (!dexes.includes(d)) continue;
      for (const u of (await postJson(HL.HL_INFO, { type: "meta", dex: d })).universe) have.hl.add(u.name);
    }
  } catch (e) { log(`discover hyperliquid: ${e.message}`); }
  // AssetPairs names BTC "XBT/USD" (v1 wsname) while WS v2 takes "BTC/USD" (both read live); tokenized stocks
  // (NVDAx/USD) are only listed with aclass_base=tokenized_asset.
  for (const q of ["", "?aclass_base=tokenized_asset"]) {
    try { for (const p of Object.values((await getJson(`https://api.kraken.com/0/public/AssetPairs${q}`)).result || {})) have.krakenSpot.add(krakenV2Name(p.wsname)); }
    catch (e) { log(`discover kraken spot${q}: ${e.message}`); }
  }
  try { have.krakenFut = new Set((await getJson("https://futures.kraken.com/derivatives/api/v3/tickers")).tickers.map((t) => t.symbol)); } catch (e) { log(`discover kraken futures: ${e.message}`); }
  const out = {}, missing = [];
  for (const [a, cfg] of Object.entries(assets)) {
    out[a] = {};
    for (const k of ["hl", "krakenSpot", "krakenFut"]) if (cfg[k]) { if (have[k].has(cfg[k])) out[a][k] = cfg[k]; else missing.push(`${a}:${k}=${cfg[k]}`); }
  }
  return { assets: out, missing };
}

export async function startEngine({ dir, settings: over = {}, onEvent, log = () => {} } = {}) {
  const S = mergeSettings(DEFAULTS, over);
  const stateDir = path.join(dir, "state"), proofDir = path.join(dir, "proof");
  fs.mkdirSync(stateDir, { recursive: true }); fs.mkdirSync(proofDir, { recursive: true });
  const loadState = (f) => { try { return JSON.parse(fs.readFileSync(path.join(stateDir, f), "utf8")); } catch { return {}; } };
  const bus = new EventEmitter();
  const T = new Thresholds(S.thresholds); T.load(loadState("thresholds.json"));
  const R = new Registry(loadState("registry.json"));
  const P = new PriceBook();
  const SC = new Scorer({ horizonsSec: S.scoring.horizonsSec, prices: P, state: loadState("scores.json") });
  const counts = {}; const seen = new Set(); const feeds = []; const timers = [];
  let stopped = false;
  const startedAt = Date.now();
  const eventsFile = path.join(proofDir, S.proof.eventsFile || `events-${new Date().toISOString().slice(0, 10)}.jsonl`);
  const out = fs.createWriteStream(eventsFile, { flags: "a" });

  const { assets, missing } = await discoverMarkets(S.assets, log);
  if (missing.length) log(`not listed right now, skipped: ${missing.join(", ")}`);
  const ref = S.priceRef; // asset -> "hl:<coin>" | "kraken-spot:<sym>" | "kraken-futures:<sym>"
  const labels = await loadLabels(path.join(dir, "labels"), log);
  log(`labels: BTC ${labels.btc.size}, XRP ${labels.xrp.size}, ETH ${labels.eth.size}, SOL ${labels.sol.size}`);
  const priceNow = (asset) => (asset === "USDC" || asset === "USDT" ? 1 : P.last(asset)?.price ?? null);

  // ---------- emit ----------
  function emit(o) {
    const k = `${o.source}|${o.raw?.id || ""}|${o.wallet || ""}|${o.side}`;
    if (o.raw?.id && seen.has(k)) return null;
    if (o.raw?.id) { seen.add(k); if (seen.size > 200000) seen.clear(); }
    if (o.wallet) {
      R.upsert(o.wallet, { chain: o.raw?.chain, label: o.raw?.label, source: o.source, ts: o.ts });
      R.noteMove(o.wallet, o.sizeUsd, o.ts); R.noteAssetMove(o.wallet, o.asset, o.sizeUsd);
      const r = R.get(o.wallet); o.nickname = r.nickname; o.walletSizeUsd = r.sizeUsd;
    }
    const e = makeEvent(o);
    counts[e.source] = counts[e.source] || { events: 0, usd: 0, byAsset: {}, bySide: {} };
    const c = counts[e.source]; c.events++; c.usd += e.sizeUsd || 0; c.byAsset[e.asset] = (c.byAsset[e.asset] || 0) + 1; c.bySide[e.side] = (c.bySide[e.side] || 0) + 1;
    if (S.priceRef[e.asset]) SC.track(e, e.price ?? priceNow(e.asset));
    out.write(JSON.stringify(e) + "\n");
    bus.emit("event", e); onEvent && onEvent(e);
    return e;
  }

  // ---------- wallet sizing (lazy, rate-limited, cached) ----------
  const hlQ = new Limiter(S.hyperliquid.infoPerSec), chainQ = new Limiter(4), sizedAt = new Map();
  const hlDexes = [...new Set(Object.values(assets).map((a) => a.hl).filter((c) => c && c.includes(":")).map((c) => c.split(":")[0]))];
  async function sizeHl(addr) {
    const states = [await hlQ.run(() => postJson(HL.HL_INFO, { type: "clearinghouseState", user: addr }))];
    for (const d of hlDexes) states.push(await hlQ.run(() => postJson(HL.HL_INFO, { type: "clearinghouseState", user: addr, dex: d })));
    const st = HL.walletState(states, S.assets);
    R.upsert(addr, { chain: "hyperliquid", sizeUsd: st.accountValue, positions: st.positions, ts: Date.now() });
    return st;
  }
  const chainSizers = {
    bitcoin: async (a) => { const j = await getJson(`https://mempool.space/api/address/${a}`); return ((j.chain_stats.funded_txo_sum - j.chain_stats.spent_txo_sum) / 1e8) * (priceNow("BTC") || 0); },
    xrpl: async (a) => { const j = await postJson("https://xrplcluster.com/", { method: "account_info", params: [{ account: a, ledger_index: "validated" }] }); return (+j.result?.account_data?.Balance / 1e6 || 0) * (priceNow("XRP") || 0); },
    ethereum: async (a) => { const j = await postJson("https://ethereum-rpc.publicnode.com", { jsonrpc: "2.0", id: 1, method: "eth_getBalance", params: [a, "latest"] }); return (Number(BigInt(j.result) / 10n ** 12n) / 1e6) * (priceNow("ETH") || 0); },
    solana: async (a) => { const j = await postJson("https://solana-rpc.publicnode.com", { jsonrpc: "2.0", id: 1, method: "getBalance", params: [a] }); return (j.result.value / 1e9) * (priceNow("SOL") || 0); },
  };
  function sizeLater(chain, addr) {
    if (!addr || !S.sizing.enabled) return;
    const k = `${chain}:${addr}`, last = sizedAt.get(k) || 0;
    if (Date.now() - last < S.sizing.refreshSec * 1000) return;
    sizedAt.set(k, Date.now());
    if (chain === "hyperliquid") { if (hlQ.length < 200) sizeHl(addr).catch((e) => log(`size hl ${addr}: ${e.message}`)); return; }
    const f = chainSizers[chain]; if (!f || chainQ.length > 100) return;
    chainQ.run(() => f(addr)).then((usd) => { if (usd > 0) R.upsert(addr, { chain, sizeUsd: usd, ts: Date.now() }); }).catch((e) => log(`size ${chain} ${addr}: ${e.message}`));
  }

  // ---------- Hyperliquid ----------
  const hlCoins = Object.entries(assets).filter(([, a]) => a.hl).map(([asset, a]) => ({ asset, coin: a.hl }));
  if (S.sources.hyperliquid && hlCoins.length) {
    feeds.push(new Feed({ name: "hyperliquid", url: HL.HL_WS, log, silenceSec: 90,
      onOpen: (f) => { for (const c of hlCoins) f.send(HL.subscribeTrades(c.coin)); },
      onMessage: (j) => {
        if (j.channel !== "trades" || !Array.isArray(j.data) || !j.data.length) return;
        const coin = j.data[0].coin, asset = HL.assetOf(coin, S.assets) || coin, key = `hyperliquid:${asset}`;
        const lastT = j.data[j.data.length - 1];
        if (ref[asset] === `hl:${coin}`) P.set(asset, +lastT.px, lastT.time);
        for (const fl of HL.walletFlows(j.data)) {
          T.add(key, fl.usd);
          if (!T.isBig(key, fl.usd)) continue;
          emit({ ts: fl.time, asset, side: fl.side, sizeCoin: fl.sz, sizeUsd: fl.usd, price: fl.px, wallet: fl.wallet, source: "hyperliquid",
            confidence: fl.taker ? 0.9 : 0.7, raw: { chain: "hyperliquid", coin, role: fl.taker ? "taker" : "maker", fills: fl.fills, hashes: fl.hashes, tids: fl.tids, cutUsd: T.cut(key), id: `${fl.time}:${fl.tids[0]}` } });
          sizeLater("hyperliquid", fl.wallet);
        }
      } }));
    // Seed the registry with the biggest accounts (live state decides the rank, the leaderboard only proposes).
    // On the very first run nicknames are handed out in order of live account value, so Whale #1 is the biggest;
    // after that a nickname never changes and new wallets get the next number.
    const seed = (async () => {
      try {
        const lb = await getJson(HL.HL_LEADERBOARD, { timeoutMs: 90000 });
        const cands = HL.leaderboardCandidates(lb, S.registry.seed).filter((a) => !R.get(a));
        log(`hyperliquid leaderboard: ${lb.leaderboardRows?.length} rows, sizing ${cands.length} new candidates`);
        const got = [];
        for (const a of cands) {
          if (stopped) break;
          try {
            const states = [await hlQ.run(() => postJson(HL.HL_INFO, { type: "clearinghouseState", user: a }))];
            for (const d of hlDexes) states.push(await hlQ.run(() => postJson(HL.HL_INFO, { type: "clearinghouseState", user: a, dex: d })));
            got.push({ a, st: HL.walletState(states, S.assets) }); sizedAt.set(`hyperliquid:${a}`, Date.now());
          } catch (e) { log(`seed ${a}: ${e.message}`); }
          if (got.length % 50 === 0) log(`sized ${got.length}/${cands.length}`);
        }
        got.sort((x, y) => y.st.accountValue - x.st.accountValue);
        for (const { a, st } of got) if (st.accountValue > 0) R.upsert(a, { chain: "hyperliquid", sizeUsd: st.accountValue, positions: st.positions, source: "hyperliquid-seed", ts: Date.now() });
        log(`registry seeded: ${R.size} wallets`);
      } catch (e) { log(`leaderboard: ${e.message}`); }
    })();
    if (S.registry.seedBeforeFeeds && R.size === 0) { log("first run: sizing the biggest Hyperliquid accounts before any feed starts"); await seed; }
  }

  // Warm the Kraken thresholds from the last 1,000 spot / 100 futures trades (REST), so thin markets do not wait.
  async function krakenBootstrap() {
    for (const [asset, a] of Object.entries(assets)) {
      if (a.krakenSpot) try {
        const j = await getJson(`https://api.kraken.com/0/public/Trades?pair=${encodeURIComponent(a.krakenSpot)}&count=1000`);
        const rows = Object.entries(j.result || {}).find(([k]) => k !== "last")?.[1] || [];
        for (const r of rows) T.add(`kraken-spot:${asset}`, +r[0] * +r[1]);
      } catch (e) { log(`bootstrap kraken spot ${a.krakenSpot}: ${e.message}`); }
      if (a.krakenFut) try {
        const j = await getJson(`https://futures.kraken.com/derivatives/api/v3/history?symbol=${a.krakenFut}`);
        for (const h of j.history || []) if (!h.type || h.type === "fill") T.add(`kraken-futures:${asset}`, +h.price * +h.size);
      } catch (e) { log(`bootstrap kraken futures ${a.krakenFut}: ${e.message}`); }
    }
  }
  if (S.sources.kraken) await krakenBootstrap();

  // ---------- Kraken (anonymous large prints) ----------
  const krSpot = Object.entries(assets).filter(([, a]) => a.krakenSpot).map(([asset, a]) => ({ asset, sym: a.krakenSpot }));
  const krFut = Object.entries(assets).filter(([, a]) => a.krakenFut).map(([asset, a]) => ({ asset, sym: a.krakenFut }));
  const krAsset = (venue, sym) => (venue === "kraken-spot" ? krSpot : krFut).find((x) => x.sym === sym)?.asset;
  function onPrints(prints) {
    for (const p of KR.mergePrints(prints)) {
      const asset = krAsset(p.venue, p.market); if (!asset) continue;
      const key = `${p.venue}:${asset}`;
      if (ref[asset] === `${p.venue}:${p.market}`) P.set(asset, p.price, p.ts);
      T.add(key, p.usd);
      if (p.snapshot || !T.isBig(key, p.usd)) continue; // snapshot prints only warm the threshold
      emit({ ts: p.ts, asset, side: p.side, sizeCoin: p.qty, sizeUsd: p.usd, price: p.price, wallet: null, source: p.venue, confidence: 0.5,
        raw: { market: p.market, parts: p.parts, kind: p.kind || p.ordType, ids: p.ids.slice(0, 5), id: String(p.ids[0]), cutUsd: T.cut(key) } });
    }
  }
  if (S.sources.kraken && krSpot.length) feeds.push(new Feed({ name: "kraken-spot", url: KR.SPOT_WS, log,
    onOpen: (f) => f.send(KR.spotSubscribe(krSpot.map((x) => x.sym))), onMessage: (j) => onPrints(KR.parseSpot(j)) }));
  if (S.sources.kraken && krFut.length) feeds.push(new Feed({ name: "kraken-futures", url: KR.FUT_WS, log,
    onOpen: (f) => f.send(KR.futSubscribe(krFut.map((x) => x.sym))), onMessage: (j) => onPrints(KR.parseFutures(j)) }));

  // ---------- on-chain ----------
  function onMove(m, source, conf) {
    const usd = m.asset === "USDC" || m.asset === "USDT" ? m.amount : m.swapPrice ? m.amount * m.swapPrice : priceNow(m.asset) != null ? m.amount * priceNow(m.asset) : null;
    if (usd == null) return; // no price yet: cannot size it honestly
    const key = `${source}:${m.asset}`;
    T.add(key, usd);
    const labeled = m.fromLabel || m.toLabel;
    if (!T.isBig(key, usd)) return;
    if (m.internal && !S.onchain.emitInternal) return;
    emit({ ts: m.ts || Date.now(), asset: m.asset, side: m.side, sizeCoin: m.amount, sizeUsd: usd, price: m.swapPrice || (m.asset === "USDC" || m.asset === "USDT" ? 1 : priceNow(m.asset)),
      wallet: m.wallet, source, confidence: labeled || m.kind === "swap" ? conf + 0.1 : conf,
      raw: { chain: m.chain, id: m.id, from: m.from, to: m.to, fromLabel: m.fromLabel || null, toLabel: m.toLabel || null, why: m.why || null, kind: m.kind || null,
        label: m.side === "buy" || m.side === "sell" ? (m.toLabel || m.fromLabel || null) : null, cutUsd: T.cut(key), ...(m.destinationTag != null ? { destinationTag: m.destinationTag } : {}) } });
    sizeLater(m.chain, m.wallet);
  }
  if (S.sources.bitcoin) feeds.push(new Feed({ name: "bitcoin", url: "wss://mempool.space/api/v1/ws", log, silenceSec: 120,
    onOpen: (f) => f.send({ "track-mempool": true }),
    onMessage: (j) => { const mt = j["mempool-transactions"]; if (!mt) return; for (const tx of mt.added || []) { const m = btcMove(tx, labels.btc); if (m) onMove(m, "bitcoin", 0.6); } } }));
  if (S.sources.xrpl) feeds.push(new Feed({ name: "xrpl", url: S.xrpl.url, log,
    onOpen: (f) => f.send({ id: 1, command: "subscribe", streams: ["transactions"] }),
    onMessage: (j) => { const m = xrpMove(j, labels.xrp); if (m) onMove(m, "xrpl", 0.6); } }));
  if (S.sources.ethereum) {
    let rid = 100;
    feeds.push(new Feed({ name: "ethereum", url: S.ethereum.url, log, silenceSec: 90,
      onOpen: (f) => { f.send({ jsonrpc: "2.0", id: 1, method: "eth_subscribe", params: ["newHeads"] });
        f.send({ jsonrpc: "2.0", id: 2, method: "eth_subscribe", params: ["logs", { address: Object.keys(ETH_TOKENS), topics: [TRANSFER_TOPIC] }] }); f.subs = {}; },
      onMessage: (j, f) => {
        if (j.id === 1 || j.id === 2) { f.subs[j.result] = j.id === 1 ? "heads" : "logs"; return; }
        if (j.method === "eth_subscription") {
          const kind = f.subs[j.params.subscription], r = j.params.result;
          if (kind === "heads") f.send({ jsonrpc: "2.0", id: ++rid, method: "eth_getBlockByNumber", params: [r.number, true] });
          else if (kind === "logs") { const m = erc20Move(r, labels.eth); if (m) onMove(m, "ethereum", 0.6); }
          return;
        }
        if (j.id > 100 && j.result && j.result.transactions) for (const m of ethMoves(j.result, labels.eth)) onMove(m, "ethereum", 0.6);
      } }));
  }
  if (S.sources.solana && S.solana.enabled) {
    const sol = new Feed({ name: "solana", url: S.solana.url, log, silenceSec: 60,
      onOpen: (f) => f.send({ jsonrpc: "2.0", id: 1, method: "blockSubscribe", params: [S.solana.filter === "all" ? "all" : { mentionsAccountOrProgram: S.solana.filter },
        { commitment: "confirmed", encoding: "jsonParsed", transactionDetails: "accounts", showRewards: false, maxSupportedTransactionVersion: 1 }] }),
      onMessage: (j) => { const v = j.params?.result?.value; if (!v || !v.block) return; for (const m of solMoves(v.block, labels.sol)) onMove(m, "solana", m.kind === "swap" ? 0.7 : 0.5); } });
    feeds.push(sol);
    if (S.solana.maxMinutes > 0) timers.push(setTimeout(() => { log(`solana: stopping after ${S.solana.maxMinutes} min (bandwidth setting)`); sol.stop(); }, S.solana.maxMinutes * 60000));
  }

  // ---------- loops ----------
  for (const f of feeds) f.start();
  const save = () => {
    const w = (f, j) => { try { fs.writeFileSync(path.join(stateDir, f), JSON.stringify(j)); } catch (e) { log(`save ${f}: ${e.message}`); } };
    w("registry.json", R.toJSON()); w("scores.json", SC.toJSON()); w("thresholds.json", T.toJSON());
  };
  timers.push(setInterval(() => SC.tick(Date.now()), 1000));
  timers.push(setInterval(save, 60000));

  const api = {
    bus, settings: S, assets, registry: R, prices: P, scorer: SC, thresholds: T, counts, feeds, eventsFile, startedAt,
    feedStats: () => Object.fromEntries(feeds.map((f) => [f.name, f.stats()])),
    board: (n = S.registry.topN) => ({ overall: R.top(n).map((r) => ({ nickname: r.nickname, address: r.address, sizeUsd: r.sizeUsd, chain: r.chain })), byAsset: R.board(Object.keys(S.assets), n) }),
    stop: async () => { stopped = true; for (const f of feeds) f.stop(); for (const t of timers) { clearInterval(t); clearTimeout(t); } SC.tick(Date.now()); save(); await new Promise((r) => out.end(r)); },
  };
  return api;
}
export { direction };
