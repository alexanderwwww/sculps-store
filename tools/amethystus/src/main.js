// SUPERCOMPUTER office (folder: amethystus). Wires live public data -> desks -> CHIEF -> extension, and draws it.
import { W, H, layout, render, CHIEF_BUBBLE } from "./office.js";
import { createWorker, note as giveNote, tick, COOLDOWN_SEC } from "./workers.js";
import { Link } from "./link.js";
import { newLedger, applyExt, openCount } from "./contract.js";
import { MARKETS, parseRestTicker, restKeyToMarket, parseWsTicker, parseFutTicker, parseOhlc, parseFutCandles, resample,
  parseAssetPairs, parseAllTickers, hotMovers, fmtPrice, fmtUsd, athens } from "./data.js";
import { WhaleDesk, whaleLine } from "./whales.js";
import { DEFAULT_LIMITS, clampLimits, accountView, riskFact, sizeFact, chartFact, newsFact, whaleFact, grokFact, grokVote, chiefDecide, decisionText } from "./brain.js";
import { predictPath } from "../../supercomputer/engine/src/predict.js";
import { columns, features, LOOKBACK } from "../../supercomputer/src/lib/features.js";
import { read as modelRead } from "../../supercomputer/src/lib/model.js";
import { FEEDS, parseRss, read as newsRead } from "../../supercomputer/src/lib/news.js";
import { prompt as grokPrompt, parse as grokParse } from "../../supercomputer/src/lib/grok.js";
import * as SND from "./sound.js";

export const BUILD = "1";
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
  workers: L.map((d, i) => ({ ...createWorker(d), lastWalkAt: -COOLDOWN_SEC + 4 + i * 5 })), facts: {}, activity: [0, 0, 0, 0], feedMsgs: { kraken: 0, futures: 0, hl: 0 },
  errors: [],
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
    for (const c of ["BTC", "ETH", "SOL", "XRP", "xyz:GOLD"]) ws.send(JSON.stringify({ method: "subscribe", subscription: { type: "trades", coin: c } }));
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

// ---------------- the office thinks: once a second ----------------
function decide() {
  const now = Date.now(), sel = mk(S.selected) || S.markets[0];
  const view = accountView(S.limits, S.ledger, S.account), openN = openCount(S.ledger);
  const risk = riskFact(S.limits, view, openN);
  const price = S.tick[sel.key]?.last, pred = S.pred[sel.key], band = S.band[sel.key];
  const f = {
    whales: whaleFact(desk, now, whaleLine, S.engine),
    news: newsFact(S.news, now),
    chart: chartFact(sel.name, pred, band),
    risk,
    size: sizeFact(sel.name, sel.key, price, pred?.atr, S.limits, risk.budget, view.equity),
    grok: grokFact(S.grok, now),
  };
  // the CHIEF looks at every market the office trades and picks the first that passes; else reports the selected one
  const cands = S.markets.concat(S.hot).map((m) => chiefDecide({ office: S.office, market: m.name, base: m.key, price: S.tick[m.key]?.last, pred: S.pred[m.key], band: S.band[m.key],
    flow: desk.flow(m.key, now), news: m.key === sel.key ? S.news : null, grok: grokVote(S.grok, m.key, now), risk, limits: S.limits, equity: view.equity, nowMs: now }));
  const d = cands.find((c) => c.side !== "none") || cands[S.markets.concat(S.hot).indexOf(sel)] || cands[0];
  S.decision = d; S.view = view; S.facts = f;
  // a desk with a new fact walks it over to the chief (workers.js decides when)
  S.workers = S.workers.map((w) => (f[w.id] ? giveNote(w, f[w.id].key, f[w.id].text) : w));
  // tell the extension when the decision changes, and every 30 s as a heartbeat
  const key = `${d.market}|${d.side}|${d.why}`;
  if (key !== S.lastSentKey || now - (S.lastSentAt || 0) > 30000) { link.send("decision", d); S.lastSentKey = key; S.lastSentAt = now; }
  setBubble("chief", "CHIEF", d.side === "none" ? `${d.why}` : `${decisionText(d)} · ${d.why}`, `${d.market}|${d.side}|${d.why}`);
  for (const w of L) setBubble(w.id, w.job, f[w.id]?.text || "…", f[w.id]?.key);
  renderStatus(); renderTicker();
}

// ---------------- extension link ----------------
const link = new Link({
  build: BUILD, extId: Q.get("ext"),
  onStatus: (st) => { S.link = st; renderLink(); },
  onMessage: (m) => {
    if (m.type === "state") setOffice(m.payload.state, m.payload.by || "extension", false);
    if (m.type === "fill" || m.type === "closed") { S.ledger = applyExt(S.ledger, m); SND.note(); }
    if (m.type === "account") S.account = { ...m.payload, at: Date.now() };
    if (m.type === "error") S.errors.push(`ext: ${m.payload.message}`);
    renderStatus();
  },
});
function setOffice(state, by = "page", tell = true) {
  if (!["RUNNING", "PAUSED", "STOPPED"].includes(state) || state === S.office && by === "page") return;
  S.office = state; store.set("office", state);
  if (tell) link.send("state", { state, by: "page" });
  if (state === "STOPPED") SND.alarm(); else SND.select();
  S.lastSentKey = null; decide(); renderMenu();
}

// ---------------- UI: dialogue boxes ----------------
const overlay = $("#overlay");
const bubbles = {};
function setBubble(id, name, text, key = text) {
  let b = bubbles[id];
  if (!b) {
    const el = document.createElement("div"); el.className = `dlg bubble ${id === "chief" ? "chief" : ""}`; el.dataset.id = id;
    el.innerHTML = `<span class="tag"></span><p></p><i class="more">▼</i>`;
    overlay.appendChild(el); b = bubbles[id] = { el, text: "", shown: 0 };
    el.querySelector(".tag").textContent = name;
    if (id === "grok") { el.classList.add("clickable"); el.title = "Copy Grok's prompt / paste his answer"; el.addEventListener("click", openGrok); }
  }
  // a new fact types out letter by letter; the same fact with a fresher number (a counter, an age) updates in place
  if (b.key !== key) { b.key = key; b.text = text; b.shown = 0; b.el.classList.remove("done"); }
  else if (b.text !== text) { b.text = text; if (b.shown >= b.text.length || b.el.classList.contains("done")) { b.shown = text.length; b.el.querySelector("p").textContent = text; } }
  if (!b.placed) { b.placed = true; placeBubbles(); }
}
function typeBubbles(dt) {
  for (const b of Object.values(bubbles)) {
    if (b.shown >= b.text.length) continue;
    const prev = Math.floor(b.shown); b.shown = Math.min(b.text.length, b.shown + dt * 55);
    if (Math.floor(b.shown) !== prev && b.text[Math.floor(b.shown) - 1] !== " ") SND.blip(b.el.dataset.id.length % 4);
    b.el.querySelector("p").textContent = b.text.slice(0, Math.floor(b.shown));
    if (b.shown >= b.text.length) b.el.classList.add("done");
  }
}
let scale = 3;
function placeBubbles() {
  for (const d of L) { const b = bubbles[d.id]; if (!b) continue; b.el.style.left = `${d.bubble.x * scale}px`; b.el.style.top = `${d.bubble.y * scale}px`; }
  if (bubbles.chief) { bubbles.chief.el.style.left = `${CHIEF_BUBBLE.x * scale}px`; bubbles.chief.el.style.top = `${CHIEF_BUBBLE.y * scale}px`; }
}

// ---------------- UI: ticker, status, link ----------------
function renderTicker() {
  const el = $("#ticker"); const all = S.markets.concat(S.hot);
  const html = all.map((m) => {
    const t = S.tick[m.key], c = t?.changePct;
    return `<button class="tk ${m.key === S.selected ? "sel" : ""} ${m.hot ? "hot" : ""}" data-k="${m.key}">${m.hot ? `<em>HOT</em>` : ""}<b>${m.label}</b> <span>${t ? fmtPrice(t.last) : "…"}</span> <i class="${c > 0 ? "up" : c < 0 ? "dn" : ""}">${c == null ? "" : `${c > 0 ? "▲" : c < 0 ? "▼" : ""}${Math.abs(c).toFixed(2)}%`}</i></button>`;
  }).join("");
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
}
function renderStatus() {
  const Lg = S.ledger, open = openCount(Lg);
  $("#status").innerHTML = `<b>LIVE DESK</b> · ${open} open · ${Lg.wins}W ${Lg.losses}L · net <span class="${Lg.net > 0 ? "up" : Lg.net < 0 ? "dn" : ""}">${fmtUsd(Lg.net, true)}</span> · <span class="st st-${S.office}">${S.office}</span>`;
  $("#status").title = "Trades and profit come only from fills the extension reports. Zero until real ones exist.";
}
function renderLink() {
  const el = $("#link");
  if (S.link.connected) el.innerHTML = `<b>EXTENSION</b> ${S.link.ext.app} · build ${S.link.ext.build} · cursor ${S.link.ext.cursor}`;
  else el.innerHTML = `<b>EXTENSION</b> not connected · decisions stay on this page`;
  el.classList.toggle("ok", !!S.link.connected);
}

// ---------------- UI: the menu window (▶ cursor, arrows + Enter, mouse) ----------------
const MENU = () => [
  { id: "pause", label: S.office === "RUNNING" ? "PAUSE" : "RESUME", big: true, run: () => setOffice(S.office === "RUNNING" ? "PAUSED" : "RUNNING") },
  { id: "stop", label: "STOP", big: true, danger: true, run: () => setOffice("STOPPED") },
  { id: "limits", label: "LIMITS", run: openLimits },
  { id: "grok", label: "GROK", run: openGrok },
  { id: "sound", label: `SOUND ${SND.soundOn() ? "ON" : "OFF"}`, run: () => { SND.setSound(!SND.soundOn()); SND.select(); renderMenu(); } },
];
let cursor = 0;
function renderMenu() {
  const items = MENU(), el = $("#menu");
  el.innerHTML = items.map((it, i) => `<button class="mi ${it.big ? "big" : ""} ${it.danger ? "danger" : ""} ${i === cursor ? "on" : ""} ${it.id === "pause" ? `st-${S.office}` : ""}" data-i="${i}"><span class="arrow">▶</span>${it.label}</button>`).join("");
}
$("#menu").addEventListener("click", (e) => { const b = e.target.closest(".mi"); if (!b) return; cursor = +b.dataset.i; MENU()[cursor].run(); renderMenu(); });
$("#menu").addEventListener("mouseover", (e) => { const b = e.target.closest(".mi"); if (b && +b.dataset.i !== cursor) { cursor = +b.dataset.i; renderMenu(); } });
document.addEventListener("keydown", (e) => {
  if ($("dialog[open]")) return;
  if (e.key === "Escape") { setOffice(S.office === "RUNNING" ? "PAUSED" : "RUNNING"); return; }
  const n = MENU().length;
  if (e.key === "ArrowRight" || e.key === "ArrowDown") { cursor = (cursor + 1) % n; renderMenu(); SND.blip(2); }
  if (e.key === "ArrowLeft" || e.key === "ArrowUp") { cursor = (cursor + n - 1) % n; renderMenu(); SND.blip(2); }
  if (e.key === "Enter") { MENU()[cursor].run(); renderMenu(); }
});
$("#ticker").addEventListener("click", (e) => {
  const b = e.target.closest(".tk"); if (!b) return;
  S.selected = b.dataset.k; store.set("selected", S.selected); SND.select();
  const m = mk(S.selected); if (m && (!S.bars[m.key] || Date.now() - S.bars[m.key].at > 30000)) loadBars(m).catch((er) => S.errors.push(`bars ${m.key}: ${er.message}`));
  loadNews().catch(() => {}); decide();
});

// ---------------- dialogs: LIMITS and GROK ----------------
const FIELDS = [["riskUsd", "Risk per trade (fees in), $10-15"], ["dayStopUsd", "Stop for the day at -$"], ["officeFloor", "Never below equity $"], ["startBalance", "Start balance $"],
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
  S.limits = clampLimits(next); store.set("limits", S.limits); decide();
});
function openGrok() {
  const m = mk(S.selected) || S.markets[0], price = S.tick[m.key]?.last;
  const txt = grokPrompt({ coin: m.key === "GOLD" ? "GOLD" : m.key, price, atAthens: athens(Date.now()), r5: S.read5?.[m.key] || null, r15: S.read15?.[m.key] || null, f: null })
    + `\nAlso: what are the biggest accounts on X saying about ${m.key} in the last hour? Put the X sentiment in "note".`;
  $("#grok-prompt").value = txt; $("#grok-paste").value = ""; $("#grok-msg").textContent = S.grok ? `Last call: ${grokFact(S.grok, Date.now()).text}` : "No call yet.";
  $("#dlg-grok").showModal();
}
$("#grok-copy").addEventListener("click", async (e) => {
  e.preventDefault(); const t = $("#grok-prompt"); t.select();
  try { await navigator.clipboard.writeText(t.value); $("#grok-msg").textContent = "Copied. Paste it into Grok, then paste his whole answer below."; } catch { document.execCommand && document.execCommand("copy"); $("#grok-msg").textContent = "Selected: press Cmd+C."; }
});
$("#grok-paste").addEventListener("input", () => {
  const c = grokParse($("#grok-paste").value);
  $("#grok-msg").textContent = c ? `Read: ${c.coin || ""} 5m ${c.h5 || "?"} ${c.p5 ? Math.round(c.p5 * 100) + "%" : ""} · ${c.note}` : "Waiting for the line that starts with GROK {…}";
  if (c) { S.grok = { ...c, at: Date.now() }; store.set("grok", S.grok); decide(); }
});

// ---------------- loop ----------------
const canvas = $("#office"), ctx = canvas.getContext("2d");
canvas.width = W; canvas.height = H;
function fit() {
  const top = $("header").offsetHeight, bot = $("footer").offsetHeight;
  const availW = innerWidth - 16, availH = innerHeight - top - bot - 8;
  scale = Math.max(1, Math.floor(Math.min(availW / W, availH / H)));
  if (Math.min(availW / W, availH / H) < 1) scale = Math.min(availW / W, availH / H);
  const st = $("#stage"); st.style.width = `${W * scale}px`; st.style.height = `${H * scale}px`;
  canvas.style.width = `${W * scale}px`; canvas.style.height = `${H * scale}px`;
  document.documentElement.style.setProperty("--s", scale);
  placeBubbles();
}
addEventListener("resize", fit);
let t0 = performance.now(), T = 0;
function frame(now) {
  const dt = Math.min(0.1, (now - t0) / 1000); t0 = now; T += dt;
  const ws = [];
  for (const w of S.workers) {
    const r = tick(w, dt, S.office); ws.push(r.w);
    for (const ev of r.events) { S.notes++; S.chiefReading = 1.2; SND.note(); }
  }
  S.workers = ws; S.chiefReading = Math.max(0, S.chiefReading - dt);
  S.activity = S.activity.map((a) => Math.max(0, a - dt * 1.5));
  const sel = mk(S.selected) || S.markets[0], B = S.bars[sel.key], tk = S.tick[sel.key], pred = S.pred[sel.key];
  const athensParts = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", hour: "numeric", minute: "numeric", hour12: false }).formatToParts(new Date());
  const ah = +athensParts.find((p) => p.type === "hour").value % 24, am = +athensParts.find((p) => p.type === "minute").value;
  const deskData = {
    whales: { screens: [{ kind: "bars", bars: S.whaleBars || [] }, { kind: "line", series: S.series.BTC }] },
    news: { screens: [{ kind: "text", rows: (S.news?.items || S.newsItems.slice(0, 5)).slice(0, 5).map((i) => Math.round(i.title.length / 3)) }, { kind: "line", series: S.series.ETH }] },
    chart: { screens: [{ kind: "candles", candles: B?.b5 || [], dir: pred?.direction || 0 }, { kind: "fib", mark: pred?.target?.r ?? null }] },
    risk: { screens: [{ kind: "gauge", frac: S.view ? Math.max(0, -S.view.today) / S.limits.dayStopUsd : 0, ok: S.facts.risk?.ok, label: S.facts.risk?.ok ? "OK" : "NO" }, { kind: "line", series: S.series.SOL }] },
    size: { screens: [{ kind: "line", series: S.series.XRP }, { kind: "line", series: S.series.GOLD }] },
    grok: { screens: [{ kind: "x", vote: grokVote(S.grok, S.selected, Date.now()) }, { kind: "line", series: S.series[S.hot[0]?.key] || [] }] },
  };
  const wall = {
    title: `${sel.name.replace(" (PF_XAUUSD)", "")} 5M`, price: tk ? fmtPrice(tk.last) : "", chg: tk?.changePct ?? 0,
    sub: pred ? `NEXT HOUR ${pred.direction > 0 ? "UP" : pred.direction < 0 ? "DOWN" : "FLAT"}${pred.target && pred.direction ? ` TO ${fmtPrice(pred.target.price)} (FIB ${pred.target.r})` : ""}` : "",
    candles: B?.b5 || [], pred, note: S.barsErr?.[sel.key] ? "NEEDS RELAY" : "LOADING",
  };
  render(ctx, { t: T, office: S.office, athensH: ah, athensM: am, activity: S.activity, layout: L, desks: deskData, wall, workers: S.workers,
    chief: { notes: S.notes, reading: S.chiefReading, side: S.decision?.side } });
  typeBubbles(dt);
  $("#clock").textContent = `ATHENS ${String(ah).padStart(2, "0")}:${String(am).padStart(2, "0")}`;
  requestAnimationFrame(frame);
}

// ---------------- boot ----------------
async function boot() {
  $("#build").textContent = `build ${BUILD}`;
  if (Q.get("harness") === "1") document.body.classList.add("harness");
  renderMenu(); renderStatus(); renderLink(); renderTicker(); fit();
  link.start();
  try { const r = await fetch("/relay/health"); if (r.ok) { const j = await r.json(); S.relay = true; if (j.engine) startEngineStream(); } } catch {}
  requestAnimationFrame(frame);
  await Promise.allSettled([loadModel(), seedTickers()]);
  startFeeds(); decide(); setInterval(decide, 1000);
  warmWhales();
  S.barsErr = {};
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
// Full Node engine over server-sent events (serve.mjs --engine): adds on-chain whales with names.
function startEngineStream() {
  const es = new EventSource("/engine/events");
  es.addEventListener("hello", () => { S.engine = true; });
  es.addEventListener("whale", (ev) => { try { const e = desk.onEngine(JSON.parse(ev.data)); if (e) onWhale(e); } catch {} });
  es.onerror = () => { S.engine = false; };
}
boot();
