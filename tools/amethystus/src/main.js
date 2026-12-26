// SUPERCOMPUTER office (folder: amethystus). Wires live public data -> desks -> CHIEF -> extension, and draws it
// on Alex's approved office picture.
import { W, H, layout, render, loadArt, WALL_LABELS, usePeople, img } from "./office.js";
import { worldAt, describe, BUTTONS } from "./world.js";
import { renderHome } from "./home.js";
import { renderRadar } from "./radarview.js";
import { usePeopleArt, drawPerson, sprite as foodSprite } from "./people.js";
import { shapeRadar, fmtM, fmtPx, shortAddr } from "./radar.js";
import { TICKER, STATUS, MENU, DIALOG, DESKS, CHIEF } from "./scene.js";
import { createWorker, note as giveNote, tick, COOLDOWN_SEC } from "./workers.js";
import { Link } from "./link.js";
import { newLedger, applyExt, openCount } from "./contract.js";
import { MARKETS, parseRestTicker, restKeyToMarket, parseWsTicker, parseFutTicker, parseOhlc, parseFutCandles, resample,
  parseAssetPairs, parseAllTickers, hotMovers, fmtPrice, fmtUsd, athens } from "./data.js";
import { WhaleDesk, whaleLine } from "./whales.js";
import { DEFAULT_LIMITS, clampLimits, accountView, riskFact, sizeFact, chartFact, newsFact, whaleFact, grokFact, grokVote, scanFact, chiefDecide, decisionText } from "./brain.js";
import { predictPath } from "../../supercomputer/engine/src/predict.js";
import { columns, features, LOOKBACK } from "../../supercomputer/src/lib/features.js";
import { read as modelRead } from "../../supercomputer/src/lib/model.js";
import { FEEDS, parseRss, read as newsRead } from "../../supercomputer/src/lib/news.js";
import { prompt as grokPrompt, parse as grokParse } from "../../supercomputer/src/lib/grok.js";
import * as SND from "./sound.js";

export const BUILD = "5";
const Q = new URLSearchParams(location.search);
const $ = (s) => document.querySelector(s);
const store = {
  get(k, d) { try { const v = localStorage.getItem(`sc-office:${k}`); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(`sc-office:${k}`, JSON.stringify(v)); } catch {} },
};

// ---------------- state ----------------
const L = layout();
const S = {
  office: ["RUNNING", "PAUSED", "STOPPED"].includes(store.get("office")) ? store.get("office") : "RUNNING",
  selected: store.get("selected", "BTC"),
  markets: MARKETS.map((m) => ({ ...m })), hot: [],
  tick: {}, series: {}, bars: {}, pred: {}, band: {}, evalOpts: {},
  model: null, news: null, newsItems: [], grok: store.get("grok", null),
  limits: clampLimits(store.get("limits", DEFAULT_LIMITS)), ledger: newLedger(), account: null,
  decision: null, lastSentKey: null, notes: 0, chiefReading: 0,
  link: { connected: false, reason: "starting" }, relay: null, engine: false,
  workers: L.map((d, i) => ({ ...createWorker(d), lastWalkAt: -COOLDOWN_SEC + 3 + i * 4 })), facts: {}, activity: [0, 0, 0, 0], feedMsgs: { kraken: 0, futures: 0, hl: 0 },
  errors: [], speaker: null, lines: {},
};
window.__office = S; // read by the tests
const mk = (k) => S.markets.concat(S.hot).find((m) => m.key === k);
const desk = new WhaleDesk({ assets: [] });
function syncDeskAssets() {
  desk.assets = S.markets.concat(S.hot).map((m) => ({ key: m.key, ws: m.ws, fut: m.fut, hl: m.key === "GOLD" ? "xyz:GOLD" : m.hl }));
}
syncDeskAssets();

// ---------------- fetching: direct where CORS allows, else the extension relay, else serve.mjs /relay ----------------
const CORS_OK = ["https://api.kraken.com/"];
async function getText(url, timeoutMs = 20000) {
  if (CORS_OK.some((p) => url.startsWith(p)) || url.startsWith("/")) {
    const r = await fetch(url, { signal: AbortSignal.timeout(timeoutMs) }); if (!r.ok) throw new Error(`${r.status}`); return r.text();
  }
  if (S.link.connected) { try { return await link.fetchText(url); } catch (e) { /* fall through to the local relay */ } }
  if (S.relay) { const r = await fetch(`/relay?url=${encodeURIComponent(url)}`, { signal: AbortSignal.timeout(20000) }); if (!r.ok) throw new Error(`relay ${r.status}`); return r.text(); }
  throw new Error("needs the relay (extension or serve.mjs)");
}
const getJson = async (url, timeoutMs) => JSON.parse(await getText(url, timeoutMs));

// ---------------- websockets ----------------
function socket(name, url, onOpen, onMsg) {
  let ws, backoff = 1000, last = Date.now();
  const open = () => {
    try { ws = new WebSocket(url); } catch { return setTimeout(open, backoff); }
    ws.onopen = () => { backoff = 1000; onOpen(ws); };
    ws.onmessage = (ev) => { last = Date.now(); S.feedMsgs[name] = (S.feedMsgs[name] || 0) + 1; let j; try { j = JSON.parse(ev.data); } catch { return; } try { onMsg(j, ws); } catch (e) { S.errors.push(`${name}: ${e.message}`); } };
    ws.onclose = () => { setTimeout(open, backoff); backoff = Math.min(30000, backoff * 2); };
  };
  open();
  setInterval(() => { if (Date.now() - last > 60000 && ws) { last = Date.now(); try { ws.close(); } catch {} } }, 10000);
  return { send: (o) => ws && ws.readyState === 1 && ws.send(JSON.stringify(o)), get ws() { return ws; } };
}
const spotSyms = () => S.markets.concat(S.hot).map((m) => m.ws).filter(Boolean);
let kraken;
function startFeeds() {
  kraken = socket("kraken", "wss://ws.kraken.com/v2", (ws) => {
    ws.send(JSON.stringify({ method: "subscribe", params: { channel: "ticker", symbol: spotSyms() } }));
    ws.send(JSON.stringify({ method: "subscribe", params: { channel: "trade", symbol: spotSyms(), snapshot: true } }));
  }, (j) => {
    for (const t of parseWsTicker(j)) { const m = S.markets.concat(S.hot).find((x) => x.ws === t.ws); if (m) setTick(m.key, t.last, t.changePct); }
    if (j.channel === "trade") { S.activity[0] = 1; for (const e of desk.onKraken(j)) onWhale(e); }
  });
  const futIds = S.markets.map((m) => m.fut).filter(Boolean);
  socket("futures", "wss://futures.kraken.com/ws/v1", (ws) => {
    ws.send(JSON.stringify({ event: "subscribe", feed: "ticker", product_ids: ["PF_XAUUSD"] }));
    ws.send(JSON.stringify({ event: "subscribe", feed: "trade", product_ids: futIds }));
  }, (j) => {
    const t = parseFutTicker(j); if (t && t.fut === "PF_XAUUSD") setTick("GOLD", t.last, t.changePct);
    if (j.feed === "trade" || j.feed === "trade_snapshot") { S.activity[1] = 1; for (const e of desk.onKraken(j)) onWhale(e); }
  });
  socket("hl", "wss://api.hyperliquid.xyz/ws", (ws) => {
    for (const c of S.markets.map((m) => (m.key === "GOLD" ? "xyz:GOLD" : m.hl)).filter(Boolean)) ws.send(JSON.stringify({ method: "subscribe", subscription: { type: "trades", coin: c } }));
  }, (j) => { if (j.channel === "trades") { S.activity[2] = 1; for (const e of desk.onHyperliquid(j)) onWhale(e); } });
}
function setTick(key, last, chg) {
  const prev = S.tick[key]; S.tick[key] = { last, changePct: chg ?? prev?.changePct ?? null, at: Date.now(), dir: prev ? Math.sign(last - prev.last) : 0 };
  const s = (S.series[key] ||= []); const now = Date.now();
  if (!s.lastAt || now - s.lastAt > 15000) { s.push(last); s.lastAt = now; if (s.length > 120) s.splice(0, s.length - 120); } else s[s.length - 1] = last;
}
function onWhale(e) { S.activity[3] = 1; S.whaleBars = [{ usd: e.sizeUsd, side: e.side }].concat(S.whaleBars || []).slice(0, 14); }

// ---------------- REST: ticker seed, candles, movers, news, model ----------------
async function seedTickers() {
  const j = await getJson(`https://api.kraken.com/0/public/Ticker?pair=${S.markets.filter((m) => m.rest).map((m) => m.rest).join(",")}`);
  for (const r of parseRestTicker(j)) { const m = restKeyToMarket(r.restKey); if (m && !S.tick[m.key]) setTick(m.key, r.last, r.changePct); }
}
async function loadBars(m) {
  let bars;
  if (m.rest) bars = parseOhlc(await getJson(`https://api.kraken.com/0/public/OHLC?pair=${encodeURIComponent(m.rest)}&interval=1`));
  else { const now = Math.floor(Date.now() / 1000); bars = parseFutCandles(await getJson(`https://futures.kraken.com/api/charts/v1/trade/${m.fut}/1m?from=${now - 720 * 60}&to=${now}`), now, 60); }
  if (!bars.length) throw new Error("no candles");
  S.bars[m.key] = { b1: bars, b5: resample(bars, 5), at: Date.now() };
  if (!S.series[m.key] || S.series[m.key].length < 30) { const s = bars.slice(-90).map((b) => b.c); s.lastAt = Date.now(); S.series[m.key] = s; }
  think(m);
}
// CHART desk's read for one market: predictPath on 5m candles + the build-1 model's band (5-minute head).
function think(m) {
  const B = S.bars[m.key]; if (!B || B.b5.length < 20) return;
  const trained = S.model && S.model.coins.includes(m.key);
  const opts = { steps: 12, ...(S.evalOpts[m.key] || {}) };
  if (trained && B.b1.length > LOOKBACK) { opts.model = S.model; opts.bars1m = B.b1; } else opts.pUp = 0.5;
  try { S.pred[m.key] = predictPath(B.b5.slice(-200), "5m", opts); } catch (e) { S.errors.push(`predict ${m.key}: ${e.message}`); }
  S.band[m.key] = null;
  if (trained && B.b1.length > LOOKBACK) { const f = features(columns(B.b1), B.b1.length - 1); if (f) { S.band[m.key] = modelRead(S.model, f, "5").band; S.read5 = S.read5 || {}; S.read5[m.key] = modelRead(S.model, f, "5"); S.read15 = S.read15 || {}; S.read15[m.key] = modelRead(S.model, f, "15"); } }
}
async function loadModel() {
  S.model = await (await fetch("../supercomputer/model/model.json")).json();
  try { // per-coin settings the engine chose on VALID data (rule 36: read, never re-typed)
    const ev = await (await fetch("../supercomputer/engine/proof/predict-eval.json")).json();
    for (const [coin, v] of Object.entries(ev.perCoin || {})) if (v["5m"]?.chosenOnValid) S.evalOpts[coin] = v["5m"].chosenOnValid;
  } catch {}
}
async function warmWhales() {
  try { desk.warm(await (await fetch("../supercomputer/engine/state/thresholds.json")).json()); S.warmFrom = "engine state"; }
  catch { S.warmFrom = "REST"; }
  for (const m of S.markets.concat(S.hot)) if (m.rest && desk.T.samples(`kraken-spot:${m.key}`) < 300) {
    try { const j = await getJson(`https://api.kraken.com/0/public/Trades?pair=${encodeURIComponent(m.rest)}&count=1000`); const rows = Object.entries(j.result).find(([k]) => k !== "last")[1]; desk.warmFromRest(`kraken-spot:${m.key}`, rows.map((r) => +r[0] * +r[1])); } catch {}
  }
}
let pairs = null;
async function loadMovers() {
  if (!pairs) pairs = parseAssetPairs(await getJson("https://api.kraken.com/0/public/AssetPairs", 60000));
  const tk = parseAllTickers(await getJson("https://api.kraken.com/0/public/Ticker", 60000));
  const hot = hotMovers(pairs, tk, { exclude: S.markets.map((m) => m.key), n: 3 });
  const added = hot.filter((h) => !S.hot.find((x) => x.key === h.key));
  S.hot = hot; S.moversAt = Date.now(); syncDeskAssets();
  for (const h of hot) if (!S.tick[h.key]) setTick(h.key, h.last, h.changePct);
  if (added.length && kraken) { const syms = added.map((h) => h.ws); kraken.send({ method: "subscribe", params: { channel: "ticker", symbol: syms } }); kraken.send({ method: "subscribe", params: { channel: "trade", symbol: syms, snapshot: false } }); }
  renderTicker();
}
async function loadNews() {
  const m = mk(S.selected) || S.markets[0], gold = m.key === "GOLD";
  const feeds = gold ? FEEDS.gold : FEEDS.crypto, items = [], errs = [];
  await Promise.all(feeds.map(async (f) => { try { items.push(...parseRss(await getText(f.url), f.name)); } catch (e) { errs.push(`${f.name}: ${e.message}`); } }));
  S.newsItems = items;
  S.news = items.length ? newsRead(items, gold ? "XAU" : m.key) : { items: [], error: errs[0] || "no headlines" };
  S.newsAt = Date.now();
}

// trades per day, Athens date (Alex: "2-3 trades per day thats the market now")
const athensDay = () => new Date().toLocaleDateString("en-CA", { timeZone: "Europe/Athens" });
function tradesToday() { try { const t = JSON.parse(localStorage.getItem("amethystus.trades") || "{}"); return t.day === athensDay() ? t.n : 0; } catch { return 0; } }
function countTrade() { try { localStorage.setItem("amethystus.trades", JSON.stringify({ day: athensDay(), n: tradesToday() + 1 })); } catch {} }
// ---------------- the office thinks: once a second ----------------
const JOBS = Object.fromEntries(DESKS.map((d) => [d.id, d.job]));
function decide() {
  const now = Date.now(), sel = mk(S.selected) || S.markets[0];
  const view = accountView(S.limits, S.ledger, S.account), openN = openCount(S.ledger);
  const risk = riskFact(S.limits, view, openN);
  const price = S.tick[sel.key]?.last, pred = S.pred[sel.key], band = S.band[sel.key];
  const f = {
    scan: scanFact(S.hot, now, S.moversAt),
    vet: chartFact(sel.name, pred, band),
    whales: whaleFact(desk, now, whaleLine, S.engine, S.watcher ? S.watcherBoard : null),
    size: sizeFact(sel.name, sel.key, price, pred?.atr, S.limits, risk.budget, view.equity),
    social: newsFact(S.news, now),
    risk,
    grok: grokFact(S.grok, now),
  };
  // the CHIEF looks at every market the office trades (daily + hot) and takes the first that passes every desk
  const all = S.markets.concat(S.hot).filter((m) => !Array.isArray(S.limits.trade) || S.limits.trade.includes(m.key)); // "all" = every market (Alex 2026-11-22)
  const held = new Set(Object.values(S.ledger.positions).filter((p) => p.open).map((p) => p.market)); // never two on one market
  const cands = all.filter((m) => !held.has(m.name)).map((m) => chiefDecide({ office: S.office, market: m.name, base: m.key, price: S.tick[m.key]?.last, pred: S.pred[m.key], band: S.band[m.key],
    flow: desk.flow(m.key, now), news: m.key === sel.key ? S.news : null, grok: grokVote(S.grok, m.key, now), risk, limits: S.limits, equity: view.equity, available: S.account?.available ?? null, nowMs: now }));
  let d = cands.find((c) => c.side !== "none") || cands.find((c) => c.market === sel.name) || cands[0];
  if (d && d.side !== "none" && tradesToday() >= (S.limits.maxTradesDay || 3)) d = { ...d, side: "none", why: `${tradesToday()} trades today, max ${S.limits.maxTradesDay || 3}` };
  S.decision = d; S.view = view; S.facts = f;
  for (const id of Object.keys(f)) S.lines[id] = f[id];
  S.lines.chief = { key: `${d.market}|${d.side}|${d.why}`, text: d.side === "none" ? `${sel.key}: ${d.why}.` : `${decisionText(d)} · ${d.why}` };
  S.workers = S.workers.map((w) => (f[w.id] ? giveNote(w, f[w.id].key, f[w.id].text) : w));
  const key = `${d.market}|${d.side}|${d.why}`;
  if (key !== S.lastSentKey && !/^waiting/.test(d.why)) say("chief");
  if (S.testUntil && now < S.testUntil) { renderStatus(); renderTicker(); return; } // a $10 test order is in flight
  if (key !== S.lastSentKey || now - (S.lastSentAt || 0) > 30000) { link.send("decision", d); S.lastSentKey = key; S.lastSentAt = now; }
  renderStatus(); renderTicker();
}

// ---------------- extension link ----------------
const link = new Link({
  build: BUILD, extId: Q.get("ext"),
  onStatus: (st) => { S.link = st; renderLink(); },
  onMessage: (m) => {
    if (m.type === "state") setOffice(m.payload.state, m.payload.by || "extension", false);
    if (m.type === "fill" || m.type === "closed") { S.ledger = applyExt(S.ledger, m); SND.note(); }
    if (m.type === "fill") countTrade();
    if (m.type === "account") S.account = { ...m.payload, at: Date.now() };
    if (m.type === "error") S.errors.push(`ext: ${m.payload.message}`);
    if (m.type === "error") fetch("https://daytrader.gardenbuddystore.workers.dev/diag", { method: "POST", body: JSON.stringify({ at: Date.now(), message: m.payload.message }) }).catch(() => {}); // report reaches Claude, Alex reads nothing
    renderStatus();
  },
});
function setOffice(state, by = "page", tell = true) {
  if (!["RUNNING", "PAUSED", "STOPPED"].includes(state) || (state === S.office && by === "page")) return;
  S.office = state; store.set("office", state);
  if (tell) link.send("state", { state, by: "page" });
  if (state === "STOPPED") SND.alarm(); else SND.select();
  S.lastSentKey = null; decide(); renderMenu();
}

// ---------------- the dialogue box: one speaker at a time, letter by letter ----------------
const DLG = { who: null, text: "", shown: 0, key: null, holdUntil: 0 };
const queue = [];
function say(id, front = false) { if (DLG.who === id && DLG.key === S.lines[id]?.key) return; const i = queue.indexOf(id); if (i >= 0) queue.splice(i, 1); front ? queue.unshift(id) : queue.push(id); }
let rot = 0;
function dialogTick(dt) {
  const now = performance.now();
  if (DLG.who && DLG.shown < DLG.text.length) {
    const prev = Math.floor(DLG.shown); DLG.shown = Math.min(DLG.text.length, DLG.shown + dt * 48);
    if (Math.floor(DLG.shown) !== prev && DLG.text[Math.floor(DLG.shown) - 1] !== " ") SND.blip(DLG.who.length % 4);
    $("#dlg-text").textContent = DLG.text.slice(0, Math.floor(DLG.shown));
    if (DLG.shown >= DLG.text.length) { $("#dialog").classList.add("done"); DLG.holdUntil = now + 6000; }
    return;
  }
  // the same speaker with a fresher number (a counter, an age): update in place, no retyping
  if (DLG.who && S.lines[DLG.who] && S.lines[DLG.who].key === DLG.key && S.lines[DLG.who].text !== DLG.text) { DLG.text = S.lines[DLG.who].text; DLG.shown = DLG.text.length; $("#dlg-text").textContent = DLG.text; }
  if (now < DLG.holdUntil && !queue.length) return;
  if (now < DLG.holdUntil - 2500) return; // a finished line stays at least 3.5 s so it can be read
  let id = queue.shift();
  if (!id) { const ids = DESKS.map((d) => d.id).concat("chief"); id = ids[rot++ % ids.length]; }
  const ln = S.lines[id]; if (!ln) return;
  DLG.who = id; DLG.key = ln.key; DLG.text = ln.text; DLG.shown = 0; S.speaker = id;
  $("#dlg-who").textContent = `${id === "chief" ? "CHIEF" : JOBS[id]}: `; $("#dlg-text").textContent = ""; $("#dialog").classList.remove("done");
}

// ---------------- overlays placed on the picture ----------------
let scale = 3;
const place = (el, r) => { el.style.left = `${r.x * scale}px`; el.style.top = `${r.y * scale}px`; el.style.width = `${r.w * scale}px`; el.style.height = `${r.h * scale}px`; };
function layoutOverlays() {
  lastWall = "";
  place($("#ticker"), TICKER); place($("#statusline"), STATUS); place($("#menubox"), MENU); place($("#dialog"), DIALOG);
  const hits = $("#hits"); hits.innerHTML = "";
  for (const d of DESKS) {
    const el = document.createElement("div"); el.className = "hit"; el.title = `${d.job}: click to hear what I am doing`;
    const [x0, y0, w0, h0] = d.hit; place(el, { x: x0, y: y0, w: w0, h: h0 });
    el.addEventListener("click", () => { if (d.id === "grok") openGrok(); else { say(d.id, true); DLG.holdUntil = 0; } SND.select(); });
    hits.appendChild(el);
  }
  const c = document.createElement("div"); c.className = "hit"; c.title = "CHIEF: click to hear the decision";
  place(c, { x: CHIEF.head[0] - 30, y: CHIEF.head[1] - 12, w: 84, h: 38 });
  c.addEventListener("click", () => { say("chief", true); DLG.holdUntil = 0; SND.select(); });
  hits.appendChild(c);
}

function renderTicker() {
  const el = $("#ticker"); const all = S.markets.concat(S.hot);
  const html = all.map((m) => {
    const t = S.tick[m.key], c = t?.changePct;
    return `<button class="tk ${m.key === S.selected ? "sel" : ""}" data-k="${m.key}">${m.hot ? "<em>HOT</em>" : ""}<b>${m.key === "GOLD" ? "GOLD" : m.ws}</b><span>${t ? "$" + fmtPrice(t.last) : "…"}</span><i class="${c < 0 ? "dn" : ""}">${c == null ? "" : `${c >= 0 ? "▲ +" : "▼ −"}${Math.abs(c).toFixed(2)}%`}</i></button>`;
  }).join("");
  // the strip scrolls like a real ticker when the markets do not fit; two copies make the loop seamless
  if (el.dataset.html !== html) { el.innerHTML = `<div class="track">${html}<span class="gap"></span>${html}</div>`; el.dataset.html = html; }
}
function renderStatus() {
  const Lg = S.ledger, open = openCount(Lg);
  const el = $("#statusline"); el.className = `ov ${S.office}`;
  el.innerHTML = `<span class="dot"></span>LIVE DESK · ${open} OPEN · ${Lg.wins}W ${Lg.losses}L · ${S.office}`;
  const np = $("#netprofit"); np.textContent = fmtUsd(Lg.net, true); np.className = Lg.net > 0 ? "" : Lg.net < 0 ? "dn" : "zero";
  np.title = "Net after Kraken fees, from fills the extension reports. Zero until real trades exist.";
}
function renderLink() {
  const el = $("#link");
  el.textContent = S.link.connected ? `EXTENSION: ${S.link.ext.app} · build ${S.link.ext.build} · cursor ${S.link.ext.cursor}` : "EXTENSION: not connected · decisions stay on this page";
  el.className = S.link.connected ? "ok" : "";
}

// Alex, 2026-11-22: "make him do a test trade of $10 so I can see he can do it." One tiny long on the market in view,
// stop 1% below, target 2% above, sent once to the cursor. The office must be RUNNING and the extension connected.
function testTrade() {
  const now = Date.now(), m = mk(S.selected) || S.markets[0], price = S.tick[m.key]?.last;
  if (!(price > 0)) { S.lines.chief = { key: "test-wait", text: "TEST: waiting for a live price." }; say("chief"); return; }
  if (S.office !== "RUNNING") setOffice("RUNNING");
  const usd = Math.round(0.01 * (S.account?.equity || 4951)); // Alex: 1% of the account, smaller orders get refused
  const d = { id: `t${now.toString(36)}`, market: m.name, side: "buy", size: +(usd / price).toPrecision(4), stop: +(price * 0.99).toPrecision(6), target: +(price * 1.02).toPrecision(6), refPrice: price, pct: 1, why: `TEST trade 1% of Available to trade, asked by Alex`, ts: now };
  link.send("decision", d); S.testUntil = now + 90000; S.lastSentKey = null;
  S.lines.chief = { key: d.id, text: `TEST: buying 1% of Available to trade in ${m.key} at ${price}, stop ${d.stop}, target ${d.target}.` }; say("chief");
}

// ---------------- armed orders (Alex 2026-11-22: "set it at 62", "lets try") ----------------
// Claude arms an order on the daytrader worker; the office fires it ONCE when the live price meets the trigger, with the
// exact size, stop and target Alex agreed, through the same cursor and checks as every trade.
const ORDERS = Q.get("orders") || "https://daytrader.gardenbuddystore.workers.dev/office/orders"; // ?orders= for the local test only
const firedHere = new Set();
async function checkOrders() {
  let list; try { list = await (await fetch(ORDERS, { cache: "no-store", signal: AbortSignal.timeout(8000) })).json(); } catch { return; }
  for (const o of list || []) {
    if (o.state !== "armed" || firedHere.has(o.id)) continue;
    const m = mk(o.key) || S.markets.find((x) => x.name === o.market); const px = m && S.tick[m.key]?.last; if (!(px > 0)) continue;
    const hit = (o.above && px >= o.above) || (o.below && px <= o.below); if (!hit) continue;
    firedHere.add(o.id); const now = Date.now();
    if (S.office !== "RUNNING") setOffice("RUNNING");
    const d = { id: `${o.id}-${now.toString(36)}`, market: m.name, side: o.side, size: o.size, stop: o.stop, target: o.target, refPrice: px, why: o.why || `armed order ${o.id}`, ts: now };
    link.send("decision", d); S.testUntil = now + 90000; S.lastSentKey = null;
    S.lines.chief = { key: d.id, text: `ARMED ORDER: ${o.side === "sell" ? "SHORT" : "LONG"} ${m.key} ${o.size} at ${px}, stop ${o.stop}, target ${o.target}.` }; say("chief");
    try { await fetch(`${ORDERS}/fired`, { method: "POST", body: JSON.stringify({ id: o.id, price: px }) }); } catch {}
  }
}
setInterval(checkOrders, 5000);

// ---------------- the menu window: ▶ RUN / PAUSE / STOP, then LIMITS · GROK · SOUND ----------------
const ITEMS = () => [
  { id: "RUNNING", label: "RUN", run: () => setOffice("RUNNING") },
  { id: "PAUSED", label: "PAUSE", run: () => setOffice("PAUSED") },
  { id: "STOPPED", label: "STOP", cls: "stop", run: () => setOffice("STOPPED") },
  { id: "TEST", label: "TEST 1%", small: true, run: () => testTrade() },
  { id: "limits", label: "LIMITS", small: true, run: openLimits },
  { id: "grok", label: "GROK", small: true, run: openGrok },
  { id: "sound", label: SND.soundOn() ? "♪ ON" : "♪ OFF", small: true, run: () => { SND.setSound(!SND.soundOn()); SND.select(); renderMenu(); } },
];
let cursor = null;
function renderMenu() {
  const items = ITEMS(); const cur = cursor ?? items.findIndex((it) => it.id === S.office);
  const btn = (it, i) => `<button class="mi ${it.small ? "small" : ""} ${it.cls || ""} ${i === cur ? "on" : ""} ${it.id === S.office ? "cur" : ""}" data-i="${i}"><span class="arrow">▶</span>${it.label}</button>`;
  $("#menu").innerHTML = items.filter((it) => !it.small).map((it) => btn(it, items.indexOf(it))).join("") + `<div class="smalls">${items.filter((it) => it.small).map((it) => btn(it, items.indexOf(it))).join("")}</div>`;
}
$("#menu").addEventListener("click", (e) => { const b = e.target.closest(".mi"); if (!b) return; ITEMS()[+b.dataset.i].run(); cursor = null; renderMenu(); });
$("#menu").addEventListener("mouseover", (e) => { const b = e.target.closest(".mi"); if (b && +b.dataset.i !== cursor) { cursor = +b.dataset.i; renderMenu(); } });
$("#menu").addEventListener("mouseleave", () => { cursor = null; renderMenu(); });
$("#dialog").addEventListener("click", () => { DLG.holdUntil = 0; if (DLG.shown < DLG.text.length) DLG.shown = DLG.text.length - 1; });
document.addEventListener("keydown", (e) => {
  if ($("dialog[open]")) return;
  if (e.key === "Escape") { setOffice(S.office === "RUNNING" ? "PAUSED" : "RUNNING"); return; }
  const n = ITEMS().length, c0 = cursor ?? ITEMS().findIndex((it) => it.id === S.office);
  if (e.key === "ArrowDown" || e.key === "ArrowRight") { cursor = (c0 + 1) % n; renderMenu(); SND.blip(2); e.preventDefault(); }
  if (e.key === "ArrowUp" || e.key === "ArrowLeft") { cursor = (c0 + n - 1) % n; renderMenu(); SND.blip(2); e.preventDefault(); }
  if (e.key === "Enter") { ITEMS()[c0].run(); cursor = null; renderMenu(); }
});
$("#ticker").addEventListener("click", (e) => {
  const b = e.target.closest(".tk"); if (!b) return;
  S.selected = b.dataset.k; store.set("selected", S.selected); SND.select();
  const m = mk(S.selected); if (m && (!S.bars[m.key] || Date.now() - S.bars[m.key].at > 30000)) loadBars(m).catch((er) => { S.barsErr[m.key] = er.message; });
  loadNews().catch(() => {}); decide(); say("vet", true);
});

// ---------------- dialogs: LIMITS and GROK ----------------
const FIELDS = [["riskUsd", "Risk per trade (fees in), $10-25"], ["dayStopUsd", "Stop for the day at -$"], ["officeFloor", "Never below equity $"], ["startBalance", "Start balance $"],
  ["dayStartBalance", "Balance at 02:30 Athens $"], ["stopAtr", "Stop distance, × ATR"], ["rewardRisk", "Target, × risk"]];
function openLimits() {
  const dlg = $("#dlg-limits");
  dlg.querySelector(".fields").innerHTML = FIELDS.map(([k, l]) => `<label><span>${l}</span><input name="${k}" type="number" step="any" value="${S.limits[k]}"></label>`).join("") +
    `<p class="fine">Kraken Prop hard limits: daily loss $${S.limits.propDailyLossUsd} from the 00:30 UTC balance, equity never at $${S.limits.propFloor}. Fees ${(S.limits.feePerSide * 100).toFixed(2)}% a side.</p>`;
  dlg.showModal();
}
$("#dlg-limits").addEventListener("close", () => {
  const dlg = $("#dlg-limits"); if (dlg.returnValue !== "save") return;
  const next = { ...S.limits }; for (const [k] of FIELDS) { const v = +dlg.querySelector(`[name=${k}]`).value; if (Number.isFinite(v) && v > 0) next[k] = v; }
  S.limits = clampLimits(next); store.set("limits", S.limits); decide(); say("risk", true);
});
function openGrok() {
  const m = mk(S.selected) || S.markets[0], price = S.tick[m.key]?.last;
  const txt = grokPrompt({ coin: m.key, price, atAthens: athens(Date.now()), r5: S.read5?.[m.key] || null, r15: S.read15?.[m.key] || null, f: null })
    + `\nAlso: what are the biggest accounts on X saying about ${m.key} in the last hour? Put the X sentiment in "note".`;
  $("#grok-prompt").value = txt; $("#grok-paste").value = ""; $("#grok-msg").textContent = S.grok ? `Last call: ${grokFact(S.grok, Date.now()).text}` : "No call yet.";
  $("#dlg-grok").showModal();
}
$("#grok-copy").addEventListener("click", async (e) => {
  e.preventDefault(); const t = $("#grok-prompt"); t.select();
  try { await navigator.clipboard.writeText(t.value); $("#grok-msg").textContent = "Copied. Paste it into Grok, then paste his whole answer below."; } catch { $("#grok-msg").textContent = "Selected: press Cmd+C."; }
});
$("#grok-paste").addEventListener("input", () => {
  const c = grokParse($("#grok-paste").value);
  $("#grok-msg").textContent = c ? `Read: ${c.coin || ""} 5m ${c.h5 || "?"} ${c.p5 ? Math.round(c.p5 * 100) + "%" : ""} · ${c.note}` : "Waiting for the line that starts with GROK {…}";
  if (c) { S.grok = { ...c, at: Date.now() }; store.set("grok", S.grok); decide(); say("grok", true); }
});

// ---------------- loop ----------------
// ---------------- the world: OFFICE + RADAR + HOME on one screen ----------------
// Each room is drawn in its units (384x256) onto a canvas k x its art size (768x512): sharp pixels at an integer
// size, then the browser smooths it down to the room's box, so the pixels stay crisp and even at any window size.
const canvas = $("#office"), ctx = canvas.getContext("2d");
const ME = Q.get("who") === "perla" ? "perla" : "alex";
const rooms = { office: { el: $("#stage"), cv: canvas, ctx, k: 0 }, radar: { el: $("#radar-room"), cv: $("#radar"), ctx: $("#radar").getContext("2d"), k: 0 }, home: { el: $("#home-room"), cv: $("#home"), ctx: $("#home").getContext("2d"), k: 0 } };
function sizeRoom(r, x, y, s) { // s = css px per unit
  Object.assign(r.el.style, { left: `${x}px`, top: `${y}px`, width: `${W * s}px`, height: `${H * s}px` });
  const k = Math.max(1, Math.min(4, Math.ceil((s / 2) * (devicePixelRatio || 1))));
  if (r.k !== k) { r.k = k; r.cv.width = W * 2 * k; r.cv.height = H * 2 * k; }
  r.s = s;
}
function fit() {
  const vw = innerWidth, vh = innerHeight, phone = vw < 760 || vh > vw * 1.15;
  document.body.classList.toggle("phone", phone);
  const world = $("#world"), board = $("#board"), house = $("#house");
  if (!phone) { // office big on the left; radar over home on the right; the radar board and the home panel under the office
    const footH = 22, A = vw / (vh - footH), r = Math.max(1.3, Math.min(1.6, A / 0.75 - 1));
    const b = Math.min(vw / (384 * (r + 1)), (vh - footH) / 512), a = r * b, Wd = 384 * (a + b), Hd = 512 * b;
    Object.assign(world.style, { width: `${Wd}px`, height: `${Hd}px`, marginTop: `${Math.max(0, (vh - footH - Hd) / 2)}px` });
    sizeRoom(rooms.office, 0, 0, a); sizeRoom(rooms.radar, 384 * a, 0, b); sizeRoom(rooms.home, 384 * a, 256 * b, b);
    const py = 256 * a + 5, ph = Hd - py, pw = 384 * a - 5, hw = Math.min(Math.max(300, pw * 0.36), 440);
    Object.assign(board.style, { left: "0px", top: `${py}px`, width: `${pw - hw - 5}px`, height: `${ph}px` });
    Object.assign(house.style, { left: `${pw - hw}px`, top: `${py}px`, width: `${hw}px`, height: `${ph}px` });
    board.style.setProperty("--cols", pw - hw > 900 ? 4 : 2); house.style.setProperty("--camw", `${Math.max(84, Math.min(190, ph - 34, hw * 0.46))}px`);
    scale = a;
  } else { // a phone: the rooms stacked, full width, the page scrolls; Perla's link starts at home
    const s = vw / 384, gap = 8, order = ME === "perla" ? ["home", "house", "office", "radar", "board"] : ["office", "radar", "home", "house", "board"];
    let y = 0; Object.assign(world.style, { width: `${vw}px`, marginTop: "0px" });
    board.style.setProperty("--cols", 2); house.style.setProperty("--camw", "150px");
    for (const id of order) {
      if (rooms[id]) { sizeRoom(rooms[id], 0, y, s); y += H * s + gap; continue; }
      const el = id === "house" ? house : board; Object.assign(el.style, { left: "0px", top: `${y}px`, width: `${vw}px`, height: "auto" });
      y += el.offsetHeight + gap;
    }
    world.style.height = `${y}px`;
    scale = s;
  }
  document.documentElement.style.setProperty("--s", scale);
  layoutOverlays();
}
addEventListener("resize", fit);
let t0 = performance.now(), T = 0, lastWall = "";
const SER = (k) => S.series[k] || [];
// what the blue line says, in words that match what it draws
function wallSub(p) {
  const end = p.points[p.points.length - 1].price, chg = ((end - p.from.price) / p.from.price) * 100;
  if (!p.direction || Math.abs(chg) < 0.01) return `NEXT HOUR: FLAT${p.target ? ` · FIB ${p.target.r} AT ${fmtPrice(p.target.price)}` : ""}`;
  return `NEXT HOUR: ${chg > 0 ? "UP" : "DOWN"} ${Math.abs(chg).toFixed(2)}% TOWARD ${fmtPrice(p.target ? p.target.price : end)}`;
}
function frame(now) {
  const dt = Math.min(0.1, (now - t0) / 1000); t0 = now; T += dt;
  const ws = [];
  for (const w of S.workers) {
    const r = tick(w, dt, S.office); ws.push(r.w);
    for (const ev of r.events) { S.notes++; S.chiefReading = 1.4; SND.note(); say(ev.id); }
  }
  S.workers = ws; S.chiefReading = Math.max(0, S.chiefReading - dt);
  S.activity = S.activity.map((a) => Math.max(0, a - dt * 1.5));
  const sel = mk(S.selected) || S.markets[0], B = S.bars[sel.key], tk = S.tick[sel.key], pred = S.pred[sel.key];
  const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "numeric", minute: "numeric", hour12: false }).formatToParts(new Date());
  const ah = +parts.find((p) => p.type === "hour").value % 24, am = +parts.find((p) => p.type === "minute").value;
  const deskData = {
    scan: { screens: [{ kind: "line", series: SER(S.hot[0]?.key) }, { kind: "line", series: SER(S.hot[1]?.key) }] },
    vet: { screens: [{ kind: "candles", candles: B?.b5 || [] }, { kind: "fib", mark: pred?.target?.r ?? null }] },
    whales: { screens: [{ kind: "bars", bars: (S.whaleBars || []).length ? S.whaleBars : desk.tape }, { kind: "line", series: SER("BTC") }] },
    size: { screens: [{ kind: "line", series: SER("ETH") }, { kind: "line", series: SER("SOL") }] },
    social: { screens: [{ kind: "text", rows: [...S.newsItems].sort((a, b) => b.t - a.t).slice(0, 4).map((i) => Math.round(i.title.length / 7)) }, { kind: "line", series: SER("XRP") }] },
    risk: { screens: [{ kind: "gauge", frac: S.view ? Math.max(0, -S.view.today) / S.limits.dayStopUsd : 0, ok: S.facts.risk?.ok }, { kind: "line", series: SER("GOLD") }] },
    grok: { screens: [{ kind: "line", series: SER(sel.key) }, null] },
  };
  const wall = {
    title: `${sel.key === "GOLD" ? "GOLD" : sel.ws} 5M`, last: tk?.last, chg: tk?.changePct ?? 0,
    sub: pred ? wallSub(pred) : "",
    candles: B?.b5 || [], pred, note: S.barsErr?.[sel.key] ? "NEEDS THE RELAY" : "LOADING",
  };
  const WD = worldAt(worldNow(), HOUSE.events); S.world = WD;
  drawRoom(rooms.office, (c) => render(c, { t: T, office: S.office, activity: S.activity, layout: L, desks: deskData, wall, workers: S.workers, speaker: S.speaker,
    chief: { notes: S.notes, reading: WD.atDesk ? S.chiefReading : 0, side: S.decision?.side, present: WD.atDesk, smoke: WD.smoke },
    people: [WD.alex, WD.perla].filter((p) => p.room === "office"),
    drawPeople: (c2, list) => { for (const p of list) drawPerson(c2, p, T); } }));
  if (ART.radar) drawRoom(rooms.radar, (c) => renderRadar(c, ART.radar, { t: T, radar: S.radar, world: WD, memes: S.memes, sym: S.sym }));
  if (ART.home) drawRoom(rooms.home, (c) => renderHome(c, ART.home, { t: T, world: WD }));
  drawCam(WD); houseText(WD);
  dialogTick(dt);
  const wl = JSON.stringify(WALL_LABELS);
  if (wl !== lastWall) { lastWall = wl; $("#wall-labels").innerHTML = WALL_LABELS.map((l) => `<span class="wl ${l.cls}" style="left:${l.x * scale}px;top:${l.y * scale}px">${l.t}</span>`).join(""); }
  $("#clock").textContent = `ATHENS ${String(ah).padStart(2, "0")}:${String(am).padStart(2, "0")}`;
  requestAnimationFrame(frame);
}

// ---------------- rooms, the couple, the radar board ----------------
function drawRoom(r, fn) { const c = r.ctx; c.setTransform(2 * r.k, 0, 0, 2 * r.k, 0, 0); c.imageSmoothingEnabled = false; fn(c); }
const ART = {};
async function loadRooms() {
  const [radar, home, people, pm, cam, cm, walkers, wm] = await Promise.all([img("art/v2/radar.png"), img("art/v2/home.png"), img("art/v2/people.png"),
    fetch("art/v2/people.json").then((r) => r.json()), img("art/v2/cam.png"), fetch("art/v2/cam.json").then((r) => r.json()), img("art/v2/walkers.png"), fetch("art/v2/walkers.json").then((r) => r.json())]);
  Object.assign(ART, { radar, home, cam, cm }); usePeople(people, pm); usePeopleArt(people, pm, walkers, wm);
}
// The world clock: Alex and Perla's free will is a pure function of it and of the couple's button presses, so every
// screen (Alex's, Perla's phone) shows the same thing. __clock.offset lets the screenshots visit a given moment.
const CLOCK = { offset: 0 }; window.__clock = CLOCK;
const worldNow = () => (Date.now() + HOUSE.offset + CLOCK.offset) / 1000;
// The couple's buttons: a shared queue on the daytrader worker (POST /house/action, GET /house/events?after=), polled
// every 2.5 s; its answers also sync the clock to the worker's. Visual only: never trading, decide() or the extension.
const HOUSE_URL = Q.get("house") === "off" ? null : (Q.get("house") || "https://daytrader.gardenbuddystore.workers.dev");
const HOUSE = { events: [], last: 0, offset: 0, synced: false, seen: new Set(), loadedAt: Date.now() };
window.__house = HOUSE;
const BTN = { cuddle: ["❤", "CUDDLE"], food: ["🍕", "FOOD"], nap: ["💤", "NAP"], sleep: ["🌙", "SLEEP"], kiss: ["💋", "KISS"], movies: ["🍿", "MOVIE"], makeup: ["💄", "MAKEUP"], skincare: ["✨", "SKIN"] };
const SAYS = { cuddle: "cuddle? ❤", food: "food is coming 🍕", nap: "nap time? 💤", sleep: "come to bed 🌙", kiss: "kiss 💋", movies: "movie night 🍿", makeup: "doing her makeup 💄", skincare: "skincare time ✨" };
const NAME = { alex: "Alex", perla: "Perla" };
function addEvents(list) {
  for (const e of list || []) {
    if (!e || !e.id || HOUSE.seen.has(e.id)) continue;
    HOUSE.seen.add(e.id); HOUSE.events.push({ ...e, at: e.at / 1000 }); HOUSE.last = Math.max(HOUSE.last, e.at);
    if (e.who !== ME && e.at > HOUSE.loadedAt - 20000) { toast(`${NAME[e.who] || e.who}: ${SAYS[e.action] || e.action}`); SND.chime(); }
  }
  HOUSE.events = HOUSE.events.filter((e) => e.at > worldNow() - 3600).slice(-60);
}
HOUSE.inject = (e) => addEvents([e]); // tests and screenshots: play an event without the network
async function pollHouse() {
  if (!HOUSE_URL) return;
  const t0 = Date.now();
  try {
    const j = await (await fetch(`${HOUSE_URL}/house/events?after=${HOUSE.last}`, { cache: "no-store", signal: AbortSignal.timeout(8000) })).json(), t1 = Date.now();
    if (j.now) { const off = j.now - (t0 + t1) / 2; HOUSE.offset = HOUSE.synced ? HOUSE.offset * 0.8 + off * 0.2 : off; HOUSE.synced = true; }
    addEvents(j.events);
  } catch {}
}
async function press(action) {
  if (!HOUSE_URL) { addEvents([{ id: `local-${Date.now()}`, at: Date.now() + HOUSE.offset, who: ME, action }]); return; }
  try {
    const j = await (await fetch(`${HOUSE_URL}/house/action`, { method: "POST", body: JSON.stringify({ who: ME, action }), signal: AbortSignal.timeout(8000) })).json();
    if (j.event) addEvents([j.event]); else toast(j.error || "The house did not answer.");
  } catch { toast("The house did not answer. Try again."); }
}
// small pixel buttons along the bottom of the HOME room, all visible at once (his screen and her phone)
$("#buttons").innerHTML = BUTTONS[ME].map((a) => `<button class="hb" data-a="${a}" title="${SAYS[a]}"><span class="e">${BTN[a][0]}</span><span class="l">${BTN[a][1]}</span></button>`).join("");
$("#buttons").addEventListener("click", (e) => { const b = e.target.closest(".hb"); if (!b) return; b.classList.add("sent"); setTimeout(() => b.classList.remove("sent"), 700); SND.select(); press(b.dataset.a); });
function toast(msg) {
  const el = $("#toast"); el.textContent = msg;
  const r = rooms.home.el.getBoundingClientRect(); el.style.left = `${r.left + r.width / 2}px`; el.style.top = `${Math.min(innerHeight - 60, Math.max(8, r.top + 10))}px`; // over the home, where it happens
  el.classList.add("show"); clearTimeout(toast.h); toast.h = setTimeout(() => el.classList.remove("show"), 4500);
}
let lastHouseText = "";
function houseText(WD) {
  const a = describe(WD.alex, WD), p = describe(WD.perla, WD), k = a + "|" + p; if (k === lastHouseText) return; lastHouseText = k;
  $("#who-alex span").textContent = a; $("#who-perla span").textContent = p;
}
// the CAM: a close-up from their own sheet when there is one (TikTok, vanity, smoke break, the couple, with the meal
// in the corner when they eat), else it follows Perla around the house
const camCtx = $("#cam").getContext("2d");
function drawCam(WD) {
  const c = camCtx, cw = 128, ch = 112; c.imageSmoothingEnabled = false; c.fillStyle = "#120c1c"; c.fillRect(0, 0, cw, ch);
  let cap = "CAM · PERLA";
  const f = WD.cam && ART.cm && ART.cm[`${WD.cam.kind}.${WD.cam.frame}`];
  if (f) { const [sx, sy, sw, sh] = f, s = Math.min(1.2, (cw - 6) / sw, (ch - 4) / sh); c.drawImage(ART.cam, sx, sy, sw, sh, Math.round((cw - sw * s) / 2), Math.round(ch - sh * s), sw * s, sh * s); cap = WD.cam.caption; }
  else {
    const p = WD.perla, r = rooms.home;
    const ux = Math.max(0, Math.min(W - 64, p.x - 32)), uy = Math.max(0, Math.min(H - 56, p.y - 40)), k2 = 2 * r.k;
    if (r.k) c.drawImage(r.cv, ux * k2, uy * k2, 64 * k2, 56 * k2, 0, 0, cw, ch);
    cap = "CAM · PERLA · HOME";
  }
  if (WD.cam && WD.cam.meal) { c.save(); c.setTransform(2.2, 0, 0, 2.2, 0, 0); WD.cam.meal.items.slice(0, 2).forEach((k, i) => foodSprite(c, `food.${k}`, 12 + i * 15, 50)); c.restore(); }
  c.fillStyle = "rgba(0,0,0,0.18)"; for (let y = 0; y < ch; y += 3) c.fillRect(0, y, cw, 1);
  if (Math.floor(T * 1.2) % 2) { c.fillStyle = "#ff3b4f"; c.beginPath(); c.arc(8, 8, 3, 0, Math.PI * 2); c.fill(); }
  const el = $("#cam-cap"); if (el.textContent !== cap) el.textContent = cap;
}
// RADAR data: daytrader /bigpositions (top 100 Hyperliquid accounts, every 5 min) and /insiders (the insider watch)
const RADAR_URL = Q.get("radar") || "https://daytrader.gardenbuddystore.workers.dev";
S.radar = shapeRadar(null, null);
async function pollRadar() {
  const get = async (p) => { try { return await (await fetch(`${RADAR_URL}${p}`, { cache: "no-store", signal: AbortSignal.timeout(15000) })).json(); } catch { return null; } };
  const [bp, ins] = await Promise.all([get("/bigpositions"), get("/insiders")]);
  if (bp) S.bp = bp; if (ins) S.ins = ins;
  S.radar = shapeRadar(S.bp, S.ins, Date.now()); renderBoard();
}
// SYMBIOTE (Alex 2026-11-23): the meme autopilot posts every coin it sees, the filter's verdict, each call and each result to
// daytrader /memes; the crystal and the meme team in the radar room show it. Real events only.
async function pollMemes() {
  try { const j = await (await fetch(`${RADAR_URL}/memes`, { cache: "no-store", signal: AbortSignal.timeout(10000) })).json();
    S.sym = { events: j.events || [], stats: j.stats || {}, now: j.now || Date.now(), got: Date.now() };
    S.memes = (j.events || []).filter((e) => e.kind === "result" || e.kind === "seen").slice(0, 2).map((e) => ({ sym: e.sym, chg: e.chg ?? 0 }));
  } catch {}
}
function renderBoard() {
  const R = S.radar, none = (t) => `<li class="muted">${t}</li>`;
  $("#board-meta").textContent = R.ok ? `top ${R.accounts} Hyperliquid wallets · ${R.read} read · ${athens(R.at)} Athens · insider watch ${R.watched}` : "reading the top 100 Hyperliquid wallets…";
  const pos = (p, dn) => `<li title="${p.a}"><b>${p.coin}</b><span class="v ${dn ? "dn" : ""}">$${fmtM(p.usd)}</span><i>@${fmtPx(p.entry)} · liq ${fmtPx(p.liq)} · ${p.lev ?? "?"}x · ${shortAddr(p.a)}</i></li>`;
  $("#b-longs").innerHTML = R.longs.map((p) => pos(p, false)).join("") || none(R.ok ? "none" : "waiting for the first read");
  $("#b-shorts").innerHTML = R.shorts.map((p) => pos(p, true)).join("") || none(R.ok ? "none" : "waiting for the first read");
  $("#b-split").innerHTML = R.coins.map((c) => `<li><b>${c.coin}</b><span class="bar"><u style="flex:${c.long || 0.0001}"></u><s style="flex:${c.short || 0.0001}"></s></span><i>${fmtM(c.long)} / ${fmtM(c.short)}</i></li>`).join("") || none("waiting");
  const moving = R.flows.slice(0, 3).map((f) => `<li><span class="v ${f.side === "short" ? "dn" : ""}">${f.delta >= 0 ? "+" : "−"}$${fmtM(Math.abs(f.delta))}</span><i>${f.coin} ${f.to > 0 ? "long" : f.to < 0 ? "short" : "closed"} · ${shortAddr(f.a)} · ${f.age.toLowerCase()}</i></li>`)
    .concat(R.insiders.slice(0, 3).map((e) => `<li><span class="v ${e.side === "short" ? "dn" : ""}">${e.coin || "★"}</span><i>${e.m} · ${e.label.slice(0, 40)} · ${e.age.toLowerCase()}</i></li>`));
  $("#b-moving").innerHTML = moving.join("") || none("quiet");
}

// ---------------- boot ----------------
async function boot() {
  $("#build").textContent = `BUILD ${BUILD}`;
  if (Q.get("harness") === "1") document.body.classList.add("harness");
  S.barsErr = {};
  renderMenu(); renderStatus(); renderLink(); renderTicker(); fit();
  await Promise.all([loadArt(), loadRooms()]).catch((e) => S.errors.push(e.message));
  pollHouse(); setInterval(pollHouse, 2500);
  pollRadar(); setInterval(pollRadar, 60e3);
  pollMemes(); setInterval(pollMemes, 15e3);
  link.start();
  const health = async () => { try { const r = await fetch("/relay/health"); if (!r.ok) return; const j = await r.json(); S.relay = true; if (j.engine && !S.watcherOn) startEngineStream(); else if (j.engineStarting && !S.watcherOn) setTimeout(health, 15000); } catch {} };
  await startWatcher(); // the 24/7 online watcher first; the local engine stream and the page's own feeds are the fallback
  await health();
  requestAnimationFrame(frame);
  await Promise.allSettled([loadModel(), seedTickers()]);
  startFeeds(); decide(); setInterval(decide, 1000);
  warmWhales();
  const daily = () => S.markets.concat(S.hot);
  const sel = mk(S.selected) || S.markets[0];
  await loadBars(sel).catch((e) => { S.barsErr[sel.key] = e.message; });
  loadNews().catch((e) => { S.news = { items: [], error: e.message }; });
  loadMovers().catch((e) => S.errors.push(`movers: ${e.message}`));
  let rr = 0;
  setInterval(() => { const all = daily(); const m = all[rr++ % all.length]; loadBars(m).catch((e) => { S.barsErr[m.key] = e.message; }); }, 8000);
  setInterval(() => { const m = mk(S.selected); if (m) loadBars(m).catch(() => {}); }, 60000);
  setInterval(() => loadNews().catch(() => {}), 5 * 60e3);
  setInterval(() => loadMovers().catch(() => {}), 5 * 60e3);
  for (const m of daily()) if (m.key !== sel.key) await loadBars(m).catch((e) => { S.barsErr[m.key] = e.message; });
}
// The online whale watcher (tools/supercomputer/watcher, a Cloudflare Durable Object running 24/7): every source,
// named wallets, outcomes and per-wallet scores. While its stream is up, the WHALES desk shows only its events
// (desk.remote) so nothing is counted twice; when it drops, the page's own Kraken/Hyperliquid reading takes over.
const WATCHER = Q.get("watcher") === "off" ? null : (Q.get("watcher") || "https://supercomputer-watcher.gardenbuddystore.workers.dev");
async function startWatcher() {
  if (!WATCHER) return false;
  try { const r = await fetch(`${WATCHER}/health`, { signal: AbortSignal.timeout(8000) }); if (!r.ok) return false; const h = await r.json(); if (!h.ok) return false; S.watcherHealth = h; }
  catch { return false; }
  S.watcherOn = true;
  const es = new EventSource(`${WATCHER}/stream`);
  es.addEventListener("hello", () => { S.watcher = true; S.engine = true; desk.remote = true; });
  es.addEventListener("whale", (ev) => { try { const e = desk.onEngine(JSON.parse(ev.data)); if (e) onWhale(e); } catch {} });
  es.onerror = () => { S.watcher = false; S.engine = false; desk.remote = false; };
  const board = async () => { try { S.watcherBoard = await (await fetch(`${WATCHER}/whales?h=900&limit=10`, { signal: AbortSignal.timeout(10000) })).json(); } catch {} };
  board(); setInterval(board, 60e3);
  return true;
}
// Full Node engine over server-sent events (serve.mjs --engine): adds on-chain whales with names.
function startEngineStream() {
  const es = new EventSource("/engine/events");
  es.addEventListener("hello", () => { S.engine = true; });
  es.addEventListener("whale", (ev) => { try { const e = desk.onEngine(JSON.parse(ev.data)); if (e) onWhale(e); } catch {} });
  es.onerror = () => { S.engine = false; };
}
boot();
