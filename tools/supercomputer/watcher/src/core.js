// The online whale watcher's brain: the engine's own parsers, thresholds, registry, price book and scorer
// (tools/supercomputer/engine/src), wired to sockets that a Durable Object keeps open, with everything that must
// survive a restart kept in SQLite (store.js). Runtime-neutral: the Durable Object passes `connect` and the SQL
// function, the tests pass fakes.
import { makeEvent, direction } from "../../engine/src/events.js";
import { Thresholds } from "../../engine/src/thresholds.js";
import { Registry } from "../../engine/src/registry.js";
import { PriceBook } from "../../engine/src/prices.js";
import { Scorer } from "../../engine/src/scoring.js";
import { postJson as netPost, getJson as netGet } from "../../engine/src/net.js";
import { discoverMarkets as netDiscover, mergeSettings } from "../../engine/src/markets.js";
import * as HL from "../../engine/src/sources/hyperliquid.js";
import * as KR from "../../engine/src/sources/kraken.js";
import { btcMove, xrpMove, ethMoves, erc20Move, ETH_TOKENS, TRANSFER_TOPIC } from "../../engine/src/sources/chains.js";
import { Feed, Poller, spotRestPrints, futRestPrints } from "./feed.js";
import { HCOL } from "./store.js";

const HBIT = { 60: 1, 300: 2, 900: 4, 3600: 8 };

export class WatchCore {
  constructor({ settings, store, connect, labels = {}, seed = {}, log = () => {}, now = () => Date.now(), timer, http = {}, build = "dev" }) {
    this.S = settings; this.store = store; this.connect = connect; this.log = log; this.now = now; this.timer = timer; this.build = build;
    this.labels = { btc: labels.btc || new Map(), xrp: labels.xrp || new Map(), eth: labels.eth || new Map() };
    this.seed = seed;
    this.getJson = http.getJson || netGet; this.postJson = http.postJson || netPost; this.discover = http.discoverMarkets || netDiscover;
    this.feeds = []; this.subs = new Set(); this.seen = new Set();
    this.dirtyWallets = new Set(); this.dirtyStats = new Set(); this.pendingDirty = false;
    this.sizeQ = new Map(); this.sizedAt = new Map(); this.lastPriceSec = {}; this.lastSlow = 0; this.lastThrSave = 0;
    this.counts = {}; this.errors = []; this.ticks = 0; this.started = false;
  }

  // ---------- boot: state from SQLite (or the engine's seed on the very first run), markets discovered live ----------
  async start() {
    const S = this.S, st = this.store, t = this.now();
    this.startedAt = t;
    st.set("restarts", (st.get("restarts", -1) || 0) + 1);
    if (!st.get("firstStart")) st.set("firstStart", t);
    const wallets = st.wallets();
    if (wallets.length) this.R = new Registry({ wallets: Object.fromEntries(wallets.map((w) => [w.address, w])), next: st.get("next", wallets.length + 1) });
    else { // first run: the engine's registry, so Whale #N means the same wallet here and in the Node engine
      this.R = new Registry(this.seed.registry || {});
      for (const r of this.R.w.values()) st.putWallet(r);
      st.set("next", this.R.next); st.set("seededFrom", this.seed.registry ? "engine/state/registry.json" : "empty");
    }
    this.T = new Thresholds(S.thresholds);
    const thr = st.thresholds();
    this.T.load(Object.keys(thr).length ? thr : this.seed.thresholds || {});
    this.P = new PriceBook({ keepSec: S.watcher.priceKeepSec });
    for (const r of st.prices(Math.floor(t / 1000) - S.watcher.priceKeepSec)) this.P.set(r.asset, r.price, r.sec * 1000);
    const sc = st.get("scorer", null) || { pending: st.get("pending", []), settled: st.get("settled", 0), expired: st.get("expired", 0) };
    this.SC = new Scorer({ horizonsSec: S.scoring.horizonsSec, prices: this.P, state: { ...sc, stats: st.stats() } });

    const { assets, missing } = await this.discover(S.assets, (m) => this.log(m));
    // a venue whose list could not be read at all keeps the configured names (the socket will tell if they are wrong)
    for (const k of ["hl", "krakenSpot", "krakenFut"]) if (!Object.values(assets).some((a) => a[k])) for (const [a, cfg] of Object.entries(S.assets)) if (cfg[k]) { assets[a][k] = cfg[k]; this.errors.push(`discover ${k} failed: using settings`); }
    this.assets = assets; this.missing = missing;
    this.hlDexes = [...new Set(Object.values(assets).map((a) => a.hl).filter((c) => c && c.includes(":")).map((c) => c.split(":")[0]))];
    if (S.sources.kraken) await this.#krakenBootstrap();
    this.#buildFeeds();
    for (const f of this.feeds) f.open();
    this.started = true;
    this.log(`watcher up: ${this.feeds.map((f) => f.name).join(", ")}; registry ${this.R.size}; missing ${missing.join(", ") || "none"}`);
  }

  async #krakenBootstrap() {
    for (const [asset, a] of Object.entries(this.assets)) {
      if (a.krakenSpot && this.T.samples(`kraken-spot:${asset}`) < this.S.thresholds.minSamples) try {
        const j = await this.getJson(`https://api.kraken.com/0/public/Trades?pair=${encodeURIComponent(a.krakenSpot)}&count=1000`);
        const rows = Object.entries(j.result || {}).find(([k]) => k !== "last")?.[1] || [];
        for (const r of rows) this.T.add(`kraken-spot:${asset}`, +r[0] * +r[1]);
      } catch (e) { this.log(`bootstrap kraken spot ${a.krakenSpot}: ${e.message}`); }
      if (a.krakenFut && this.T.samples(`kraken-futures:${asset}`) < this.S.thresholds.minSamples) try {
        const j = await this.getJson(`https://futures.kraken.com/derivatives/api/v3/history?symbol=${a.krakenFut}`);
        for (const h of j.history || []) if (!h.type || h.type === "fill") this.T.add(`kraken-futures:${asset}`, +h.price * +h.size);
      } catch (e) { this.log(`bootstrap kraken futures ${a.krakenFut}: ${e.message}`); }
    }
  }

  #feed(o) { const f = new Feed({ connect: this.connect, log: (m) => this.log(m), now: this.now, ...(this.timer ? { timer: this.timer } : {}), ...o }); this.feeds.push(f); return f; }

  #buildFeeds() {
    const S = this.S, A = this.assets, ref = S.priceRef;
    const hlCoins = Object.entries(A).filter(([, a]) => a.hl).map(([asset, a]) => ({ asset, coin: a.hl }));
    if (S.sources.hyperliquid && hlCoins.length) this.#feed({ name: "hyperliquid", url: HL.HL_WS, silenceSec: 90, pingSec: 30, ping: { method: "ping" },
      onOpen: (f) => { for (const c of hlCoins) f.send(HL.subscribeTrades(c.coin)); },
      onMessage: (j) => this.onHyperliquid(j) });
    const krSpot = Object.entries(A).filter(([, a]) => a.krakenSpot).map(([asset, a]) => ({ asset, sym: a.krakenSpot }));
    const krFut = Object.entries(A).filter(([, a]) => a.krakenFut).map(([asset, a]) => ({ asset, sym: a.krakenFut }));
    this.krSpot = krSpot; this.krFut = krFut;
    if (S.sources.kraken && krSpot.length) this.#feed({ name: "kraken-spot", url: KR.SPOT_WS, silenceSec: 120, pingSec: 30, ping: { method: "ping" },
      onOpen: (f) => f.send(KR.spotSubscribe(krSpot.map((x) => x.sym))), onMessage: (j) => this.onPrints(KR.parseSpot(j)) });
    if (S.sources.kraken && krFut.length) this.#feed({ name: "kraken-futures", url: KR.FUT_WS, silenceSec: 120,
      onOpen: (f) => f.send(KR.futSubscribe(krFut.map((x) => x.sym))), onMessage: (j) => this.onPrints(KR.parseFutures(j)) });
    if (S.sources.bitcoin) this.#feed({ name: "bitcoin", url: "wss://mempool.space/api/v1/ws", silenceSec: 120,
      onOpen: (f) => f.send({ "track-mempool": true }),
      onMessage: (j) => { const mt = j["mempool-transactions"]; if (!mt) return; for (const tx of mt.added || []) { const m = btcMove(tx, this.labels.btc); if (m) this.onMove(m, "bitcoin", 0.6); } } });
    if (S.sources.xrpl) this.#feed({ name: "xrpl", url: S.xrpl.url, silenceSec: 60,
      onOpen: (f) => f.send({ id: 1, command: "subscribe", streams: ["transactions"] }),
      onMessage: (j) => { const m = xrpMove(j, this.labels.xrp); if (m) this.onMove(m, "xrpl", 0.6); } });
    if (S.sources.ethereum) {
      let rid = 100;
      this.#feed({ name: "ethereum", url: S.ethereum.url, silenceSec: 90,
        onOpen: (f) => { f.subs = {}; f.send({ jsonrpc: "2.0", id: 1, method: "eth_subscribe", params: ["newHeads"] });
          f.send({ jsonrpc: "2.0", id: 2, method: "eth_subscribe", params: ["logs", { address: Object.keys(ETH_TOKENS), topics: [TRANSFER_TOPIC] }] }); },
        onMessage: (j, f) => {
          if (j.id === 1 || j.id === 2) { f.subs[j.result] = j.id === 1 ? "heads" : "logs"; return; }
          if (j.method === "eth_subscription") {
            const kind = f.subs[j.params.subscription], r = j.params.result;
            if (kind === "heads") f.send({ jsonrpc: "2.0", id: ++rid, method: "eth_getBlockByNumber", params: [r.number, true] });
            else if (kind === "logs") { const m = erc20Move(r, this.labels.eth); if (m) this.onMove(m, "ethereum", 0.6); }
            return;
          }
          if (j.id > 100 && j.result && j.result.transactions) for (const m of ethMoves(j.result, this.labels.eth)) this.onMove(m, "ethereum", 0.6);
        } });
    }
  }

  // Kraken's WebSocket refused the Durable Object (HTTP 429 spot, 526 futures, seen 2026-11-21). If a Kraken socket has
  // never opened after 3 tries, the same prints are read from Kraken's public REST trades instead (setting watcher.kraken:
  // "auto" | "ws" | "rest"). The first REST page only sets the cursor, so old trades never fire.
  #krakenFallback(force = this.S.watcher.kraken === "rest") {
    if (this.S.watcher.kraken === "ws") return;
    for (const [name, list, make] of [["kraken-spot", this.krSpot, (c) => this.#spotPoll(c)], ["kraken-futures", this.krFut, (c) => this.#futPoll(c)]]) {
      const i = this.feeds.findIndex((f) => f.name === name && f instanceof Feed);
      if (i < 0 || !list?.length) continue;
      const f = this.feeds[i];
      if (!force && !(f.opens === 0 && f.errors >= 3)) continue;
      f.stop();
      this.feeds[i] = new Poller({ name, url: name === "kraken-spot" ? "https://api.kraken.com/0/public/Trades" : "https://futures.kraken.com/derivatives/api/v3/history",
        everySec: this.S.watcher.krakenPollSec, now: this.now, log: (m) => this.log(m), poll: make, onItems: (items) => this.onPrints(items) });
      this.feeds[i].wsRefused = f.lastClose?.why || "forced by setting";
      this.log(`${name}: WebSocket refused (${this.feeds[i].wsRefused}), reading Kraken REST trades every ${this.S.watcher.krakenPollSec}s`);
    }
  }
  async #spotPoll(cur) {
    const c = { ...(cur || {}) }, items = []; let bytes = 0, fails = 0;
    const skip = (this.restSkip ||= new Set()); // NVDAx/USD answers "Unknown asset pair" on REST (SOURCES.md): WS-only market
    for (const { sym } of this.krSpot.filter((x) => !skip.has(x.sym))) {
      try {
        const j = await this.getJson(`https://api.kraken.com/0/public/Trades?pair=${encodeURIComponent(sym)}${c[sym] ? `&since=${c[sym]}` : "&count=1"}`);
        if (j.error?.length) throw new Error(j.error.join(","));
        const first = !c[sym], rows = spotRestPrints(j, sym); bytes += rows.length * 60;
        if (j.result?.last) c[sym] = j.result.last;
        if (!first) items.push(...rows); // the first page only sets the cursor (the size cut was warmed at boot)
      } catch (e) { fails++; if (/Unknown asset pair|Invalid arguments/.test(e.message)) skip.add(sym); this.log(`kraken-spot rest ${sym}: ${e.message}${skip.has(sym) ? " (skipped from now on)" : ""}`); }
    }
    if (fails && fails >= this.krSpot.length - skip.size) throw new Error("every pair failed");
    return { items, cursor: c, bytes };
  }
  async #futPoll(cur) {
    const c = { ...(cur || {}) }, items = []; let bytes = 0, fails = 0;
    for (const { sym } of this.krFut) {
      try {
        const rows = futRestPrints(await this.getJson(`https://futures.kraken.com/derivatives/api/v3/history?symbol=${sym}`), sym); bytes += rows.length * 120;
        const first = c[sym] == null, after = c[sym] || 0, seen = new Set(c[`${sym}#ids`] || []);
        const fresh = rows.filter((r) => r.ts > after || (r.ts === after && !seen.has(r.id)));
        if (rows.length) { const top = Math.max(...rows.map((r) => r.ts)); c[sym] = top; c[`${sym}#ids`] = rows.filter((r) => r.ts === top).map((r) => r.id); }
        if (!first) items.push(...fresh);
      } catch (e) { fails++; this.log(`kraken-futures rest ${sym}: ${e.message}`); }
    }
    if (fails === this.krFut.length) throw new Error("every symbol failed");
    return { items, cursor: c, bytes };
  }

  // ---------- the same handlers as engine.js startEngine ----------
  onHyperliquid(j) {
    if (j.channel !== "trades" || !Array.isArray(j.data) || !j.data.length) return;
    const coin = j.data[0].coin, asset = HL.assetOf(coin, this.S.assets) || coin, key = `hyperliquid:${asset}`;
    const lastT = j.data[j.data.length - 1];
    if (this.S.priceRef[asset] === `hl:${coin}`) this.P.set(asset, +lastT.px, lastT.time);
    for (const fl of HL.walletFlows(j.data)) {
      this.T.add(key, fl.usd);
      if (!this.T.isBig(key, fl.usd)) continue;
      this.emit({ ts: fl.time, asset, side: fl.side, sizeCoin: fl.sz, sizeUsd: fl.usd, price: fl.px, wallet: fl.wallet, source: "hyperliquid",
        confidence: fl.taker ? 0.9 : 0.7, raw: { chain: "hyperliquid", coin, role: fl.taker ? "taker" : "maker", fills: fl.fills, hashes: fl.hashes, tids: fl.tids, cutUsd: this.T.cut(key), id: `${fl.time}:${fl.tids[0]}` } });
      this.sizeLater("hyperliquid", fl.wallet);
    }
  }
  onPrints(prints) {
    for (const p of KR.mergePrints(prints)) {
      const asset = (p.venue === "kraken-spot" ? this.krSpot : this.krFut).find((x) => x.sym === p.market)?.asset; if (!asset) continue;
      const key = `${p.venue}:${asset}`;
      if (this.S.priceRef[asset] === `${p.venue}:${p.market}`) this.P.set(asset, p.price, p.ts);
      this.T.add(key, p.usd);
      if (p.snapshot || !this.T.isBig(key, p.usd)) continue;
      this.emit({ ts: p.ts, asset, side: p.side, sizeCoin: p.qty, sizeUsd: p.usd, price: p.price, wallet: null, source: p.venue, confidence: 0.5,
        raw: { market: p.market, parts: p.parts, kind: p.kind || p.ordType, ids: p.ids.slice(0, 5), id: String(p.ids[0]), cutUsd: this.T.cut(key) } });
    }
  }
  priceNow(asset) { return asset === "USDC" || asset === "USDT" ? 1 : this.P.last(asset)?.price ?? null; }
  onMove(m, source, conf) {
    const pn = this.priceNow(m.asset);
    const usd = m.asset === "USDC" || m.asset === "USDT" ? m.amount : m.swapPrice ? m.amount * m.swapPrice : pn != null ? m.amount * pn : null;
    if (usd == null) return;
    const key = `${source}:${m.asset}`;
    this.T.add(key, usd);
    const labeled = m.fromLabel || m.toLabel;
    if (!this.T.isBig(key, usd)) return;
    if (m.internal && !this.S.onchain.emitInternal) return;
    this.emit({ ts: m.ts || this.now(), asset: m.asset, side: m.side, sizeCoin: m.amount, sizeUsd: usd, price: m.swapPrice || (m.asset === "USDC" || m.asset === "USDT" ? 1 : pn),
      wallet: m.wallet, source, confidence: labeled || m.kind === "swap" ? conf + 0.1 : conf,
      raw: { chain: m.chain, id: m.id, from: m.from, to: m.to, fromLabel: m.fromLabel || null, toLabel: m.toLabel || null, why: m.why || null, kind: m.kind || null,
        label: m.side === "buy" || m.side === "sell" ? (m.toLabel || m.fromLabel || null) : null, cutUsd: this.T.cut(key), ...(m.destinationTag != null ? { destinationTag: m.destinationTag } : {}) } });
    this.sizeLater(m.chain, m.wallet);
  }

  emit(o) {
    const k = `${o.source}|${o.raw?.id || ""}|${o.wallet || ""}|${o.side}`;
    if (o.raw?.id && this.seen.has(k)) return null;
    if (o.raw?.id) { this.seen.add(k); if (this.seen.size > 50000) this.seen.clear(); }
    if (o.wallet) {
      o.wallet = this.R.key(o.wallet);
      const before = this.R.next;
      this.R.upsert(o.wallet, { chain: o.raw?.chain, label: o.raw?.label, source: o.source, ts: o.ts });
      this.R.noteMove(o.wallet, o.sizeUsd, o.ts); this.R.noteAssetMove(o.wallet, o.asset, o.sizeUsd);
      const r = this.R.get(o.wallet); o.nickname = r.nickname; o.walletSizeUsd = r.sizeUsd;
      this.dirtyWallets.add(o.wallet); if (this.R.next !== before) this.nextDirty = true;
    }
    const e = makeEvent(o);
    const c = (this.counts[e.source] ||= { events: 0, usd: 0 }); c.events++; c.usd += e.sizeUsd || 0;
    const dir = direction(e.side), p0 = e.price ?? this.priceNow(e.asset);
    e.id = this.store.addEvent(e, dir, p0);
    if (this.S.priceRef[e.asset]) {
      const n = this.SC.track(e, p0);
      if (n) { for (const ch of this.SC.pending.slice(-n)) ch.ev = e.id; this.pendingDirty = true; }
    }
    if (e.wallet) e.score = this.SC.report(`wallet:${e.wallet}`);
    for (const fn of this.subs) try { fn(e); } catch {}
    return e;
  }

  // ---------- wallet sizing: queued, a few calls per alarm (keeps each invocation's subrequests small) ----------
  sizeLater(chain, addr) {
    if (!addr || !this.S.sizing.enabled) return;
    const k = `${chain}:${addr}`;
    if (this.now() - (this.sizedAt.get(k) || 0) < this.S.sizing.refreshSec * 1000) return;
    this.sizedAt.set(k, this.now());
    if (this.sizeQ.size < 500) this.sizeQ.set(k, { chain, addr });
  }
  async #sizeOne({ chain, addr }) {
    if (chain === "hyperliquid") {
      const states = [await this.postJson(HL.HL_INFO, { type: "clearinghouseState", user: addr })];
      for (const d of this.hlDexes) states.push(await this.postJson(HL.HL_INFO, { type: "clearinghouseState", user: addr, dex: d }));
      const s = HL.walletState(states, this.S.assets);
      this.R.upsert(addr, { chain, sizeUsd: s.accountValue, positions: s.positions, ts: this.now() });
    } else {
      let usd = 0;
      if (chain === "bitcoin") { const j = await this.getJson(`https://mempool.space/api/address/${addr}`); usd = ((j.chain_stats.funded_txo_sum - j.chain_stats.spent_txo_sum) / 1e8) * (this.priceNow("BTC") || 0); }
      else if (chain === "xrpl") { const j = await this.postJson("https://xrplcluster.com/", { method: "account_info", params: [{ account: addr, ledger_index: "validated" }] }); usd = (+j.result?.account_data?.Balance / 1e6 || 0) * (this.priceNow("XRP") || 0); }
      else if (chain === "ethereum") { const j = await this.postJson(this.S.watcher.ethHttp, { jsonrpc: "2.0", id: 1, method: "eth_getBalance", params: [addr, "latest"] }); usd = (Number(BigInt(j.result) / 10n ** 12n) / 1e6) * (this.priceNow("ETH") || 0); }
      else return;
      if (usd > 0) this.R.upsert(addr, { chain, sizeUsd: usd, ts: this.now() });
    }
    this.dirtyWallets.add(this.R.key(addr));
  }

  // ---------- the alarm body: keep sockets alive, settle outcomes, size wallets, persist, prune ----------
  async tick() {
    const S = this.S, st = this.store, t = this.now(); this.ticks++; this.lastTick = t;
    this.#krakenFallback();
    for (const f of this.feeds) await f.check();
    this.settle(t);
    let n = 0;
    for (const [k, job] of this.sizeQ) {
      if (n++ >= S.watcher.sizingPerTick) break;
      this.sizeQ.delete(k);
      try { await this.#sizeOne(job); } catch (e) { this.log(`size ${k}: ${e.message}`); }
    }
    this.persist(t);
    if (t - this.lastSlow > S.watcher.slowEverySec * 1000) {
      this.lastSlow = t;
      st.prune({ maxRows: S.watcher.retention.maxEvents, maxDays: S.watcher.retention.maxDays, now: t });
      st.prunePrices(Math.floor(t / 1000) - S.watcher.priceKeepSec);
    }
    if (t - this.lastThrSave > S.watcher.thresholdsSaveSec * 1000) { this.lastThrSave = t; for (const [k, arr] of Object.entries(this.T.toJSON())) st.putThreshold(k, arr.map((x) => Math.round(x))); }
  }
  // Scorer.tick settles what is due (engine code); each settled check also writes its outcome onto its event row.
  settle(t) {
    const due = this.SC.pending.filter((c) => c.due <= t);
    if (!due.length) return;
    this.SC.tick(t);
    const left = new Set(this.SC.pending);
    for (const c of due) {
      if (left.has(c)) continue;
      this.pendingDirty = true;
      const p1 = this.P.at(c.asset, c.due, this.SC.maxAgeSec);
      if (p1 == null) continue; // expired: no price near the due time, never guessed
      if (c.ev) this.store.setOutcome(c.ev, c.h, c.dir * Math.log(p1 / c.p0) * 1e4, HBIT[c.h] || 0);
      for (const k of c.keys) this.dirtyStats.add(k);
    }
  }
  persist(t = this.now()) {
    const st = this.store;
    for (const a of this.dirtyWallets) { const r = this.R.get(a); if (r) st.putWallet(r); } this.dirtyWallets.clear();
    if (this.nextDirty) { st.set("next", this.R.next); this.nextDirty = false; }
    for (const k of this.dirtyStats) st.putStat(k, this.SC.stats[k]); this.dirtyStats.clear();
    if (this.pendingDirty) { st.set("scorer", { pending: this.SC.pending, settled: this.SC.settled, expired: this.SC.expired }); this.pendingDirty = false; } // one row (rows written are billed)
    const every = this.S.watcher.priceEverySec;
    for (const asset of Object.keys(this.S.priceRef)) {
      const l = this.P.last(asset); if (!l) continue;
      const sec = Math.floor(l.ts / 1000);
      if (sec - (this.lastPriceSec[asset] || 0) >= every) { st.putPrice(asset, sec, l.price); this.lastPriceSec[asset] = sec; }
    }
  }

  // ---------- reads ----------
  health() {
    const t = this.now(), st = this.store;
    return { ok: this.started && this.feeds.some((f) => f.state === "open"), build: this.build, now: t,
      uptimeSec: Math.round((t - this.startedAt) / 1000), firstStart: st.get("firstStart"), restarts: st.get("restarts", 0),
      lastTickAgoSec: this.lastTick ? Math.round((t - this.lastTick) / 1000) : null, ticks: this.ticks,
      feeds: Object.fromEntries(this.feeds.map((f) => [f.name, f.stats()])),
      events: { total: st.totalEvents(), lastHour: st.countsBySource(t - 3600e3), allStored: st.countsBySource(0), thisInstance: this.counts },
      outcomesSettled: st.settledCounts(),
      registry: { wallets: this.R.size, next: this.R.next, seededFrom: st.get("seededFrom") },
      scoring: { pending: this.SC.pending.length, settled: this.SC.settled, expired: this.SC.expired, walletsScored: Object.keys(this.SC.stats).filter((k) => k.startsWith("wallet:")).length },
      prices: Object.fromEntries(Object.keys(this.S.priceRef).map((a) => [a, this.P.last(a)])),
      markets: this.assets, missing: this.missing, sizingQueue: this.sizeQ.size, streamClients: this.subs.size,
      thresholds: this.T.snapshot(), errors: this.errors.slice(-10) };
  }
  // Ranked wallets: scored ones first (Wilson 95% lower bound at horizon h, enough moves first), then by size.
  whales({ asset = null, h = 900, limit = 50, sort = "score" } = {}) {
    const H = this.S.scoring.horizonsSec, minN = this.S.scoring.goodMinN; h = H.includes(+h) ? +h : 900;
    const A = asset ? String(asset).toUpperCase() : null;
    const rows = [];
    for (const r of this.R.w.values()) {
      if (A && !(r.positions?.[A] || r.movedByAsset?.[A])) continue;
      const rep = this.SC.report(`wallet:${r.address}`), x = rep[h];
      rows.push({ nickname: r.nickname, address: r.address, chain: r.chain, label: r.label, sizeUsd: r.sizeUsd, moves: r.moves, movedUsd: Math.round(r.movedUsd || 0), lastSeen: r.lastSeen,
        position: A ? r.positions?.[A] || null : undefined, scores: rep, rankScore: x.n >= minN ? x.lowerBound : null, n: x.n, hitRate: x.hitRate, avgRetBps: x.avgRetBps });
    }
    const by = { score: (a, b) => (b.rankScore ?? -1) - (a.rankScore ?? -1) || b.n - a.n || (b.hitRate ?? -1) - (a.hitRate ?? -1) || (b.sizeUsd || 0) - (a.sizeUsd || 0),
      size: (a, b) => (b.sizeUsd || 0) - (a.sizeUsd || 0), moves: (a, b) => b.moves - a.moves || (b.movedUsd - a.movedUsd), recent: (a, b) => (b.lastSeen || 0) - (a.lastSeen || 0) }[sort] || null;
    const list = (sort === "score" ? rows.filter((r) => r.n > 0) : rows).sort(by || undefined).slice(0, Math.min(500, limit));
    const sources = Object.fromEntries(Object.keys(this.SC.stats).filter((k) => k.startsWith("source:")).map((k) => [k.slice(7), this.SC.report(k)]));
    return { h, minN, sort, asset: A, total: this.R.size, scored: rows.filter((r) => r.n > 0).length,
      good: this.SC.good({ h, minN, minLower: this.S.scoring.goodMinLower }).map((g) => ({ ...g, nickname: this.R.get(g.wallet)?.nickname || null })),
      whales: list, sources };
  }
  subscribe(fn) { this.subs.add(fn); return () => this.subs.delete(fn); }
  feed(name) { return this.feeds.find((f) => f.name === name) || null; }
}

export function watcherSettings(engineDefaults, watcherOver) { return mergeSettings(engineDefaults, watcherOver); }
export { HCOL };
