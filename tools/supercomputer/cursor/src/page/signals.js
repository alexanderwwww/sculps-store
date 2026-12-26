// ΑΠΟΛΛΩΝ
// Whale signals on Alex's Kraken page (Alex 2026-11-22: "show me when they enter, like dev buy / dev sell on Pump Fun …
// when their position pops up I want a small square to open when I press it with the exact size").
// Reads GET daytrader /signals (Ninja + Tier S/A/B/C wallets, their exact Hyperliquid fills). Information only: it never
// touches the order form or the pilot. Apple-style: frosted glass, SF font, soft shadow.
const FEED = "https://daytrader.gardenbuddystore.workers.dev/signals";
const money = (v) => (Math.abs(v) >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : `$${Math.round(v / 1e3)}K`);
const num = (v, d = 0) => Number(v).toLocaleString("en-US", { maximumFractionDigits: d });
const athens = (ms) => new Date(ms).toLocaleTimeString("en-GB", { timeZone: "Europe/Athens", hour: "2-digit", minute: "2-digit" });

// what a fill means in plain words: "SHORT" (opened/added short), "CLOSED SHORT", "LONG", "CLOSED LONG"
export function verb(dir) {
  const d = String(dir || "").toLowerCase();
  if (d.includes("open short")) return { word: "SHORT", side: "short", open: true };
  if (d.includes("close short")) return { word: "CLOSED SHORT", side: "short", open: false };
  if (d.includes("open long")) return { word: "LONG", side: "long", open: true };
  if (d.includes("close long")) return { word: "CLOSED LONG", side: "long", open: false };
  if (d.includes("long > short")) return { word: "FLIP SHORT", side: "short", open: true };
  if (d.includes("short > long")) return { word: "FLIP LONG", side: "long", open: true };
  return { word: d.toUpperCase() || "TRADE", side: "short", open: true };
}
export function headline(s) {
  const v = verb(s.dir);
  return `${s.name} ${v.word} ${num(s.sz, s.sz < 10 ? 2 : 0)} ${s.coin} @ ${num(s.px, s.px < 10 ? 4 : 0)}`;
}
export function details(s) {
  const v = verb(s.dir), rows = [
    ["Wallet", s.name], ["Did", `${v.word} ${s.coin}`], ["Size", `${num(s.sz, 4)} ${s.coin}`], ["Value", money(s.usd)],
    ["Price", num(s.px, 2)], ["Time", `${athens(s.at)} Athens`],
  ];
  if (!v.open && s.pnl) rows.push(["Closed PnL", `${s.pnl >= 0 ? "+" : "−"}${money(Math.abs(s.pnl))}`]);
  if (s.now) rows.push(["Holds now", `${s.now.side.toUpperCase()} ${num(s.now.sz, 2)} ${s.now.coin} (${money(s.now.usd)})`], ["Entry", num(s.now.entry, 2)], ["Wiped out at", s.now.liq ? num(s.now.liq, 0) : "—"]);
  return rows;
}

const CSS = `
:host{all:initial}
.wrap{position:fixed;top:72px;right:16px;z-index:2147483600;display:flex;flex-direction:column;gap:8px;width:300px;font:13px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",sans-serif;pointer-events:none}
.t{pointer-events:auto;cursor:pointer;background:rgba(28,28,30,.72);backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);border:1px solid rgba(255,255,255,.12);border-radius:14px;padding:10px 12px;color:#f5f5f7;box-shadow:0 8px 30px rgba(0,0,0,.35);transform:translateX(0);transition:opacity .4s,transform .4s}
.t.in{animation:slide .35s ease-out}
@keyframes slide{from{opacity:0;transform:translateX(30px)}to{opacity:1;transform:none}}
.t .h{display:flex;align-items:center;gap:8px;font-weight:600}
.dot{width:9px;height:9px;border-radius:50%;flex:none}
.short{background:#ff453a}.long{background:#30d158}
.t .s{color:rgba(245,245,247,.6);font-size:12px;margin-top:2px}
.t .card{display:none;margin-top:8px;border-top:1px solid rgba(255,255,255,.1);padding-top:8px}
.t.open .card{display:grid;grid-template-columns:auto 1fr;gap:3px 12px}
.card b{color:rgba(245,245,247,.55);font-weight:500}.card span{text-align:right;font-variant-numeric:tabular-nums}
.strip{pointer-events:auto;display:flex;gap:5px;justify-content:flex-end}
.sq{width:16px;height:16px;border-radius:5px;cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,.4);border:1px solid rgba(255,255,255,.25)}
.sq.closed{opacity:.55}
`;

export function startSignals({ doc = document, fetchJson = (u) => fetch(u, { cache: "no-store" }).then((r) => r.json()), pollMs = 5000, toastMs = 25000 } = {}) {
  const host = doc.createElement("div"); host.id = "sc-signals"; doc.documentElement.appendChild(host);
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `<style>${CSS}</style><div class="wrap"><div class="strip"></div></div>`;
  const wrap = root.querySelector(".wrap"), strip = root.querySelector(".strip");
  const seen = new Set(), recent = [];
  let after = Date.now() - 6 * 3600e3, first = true;

  function card(s, keep) {
    const v = verb(s.dir), el = doc.createElement("div");
    el.className = "t in";
    el.innerHTML = `<div class="h"><span class="dot ${v.side}"></span><span></span></div><div class="s"></div><div class="card"></div>`;
    el.querySelector(".h span:last-child").textContent = s.text || headline(s);
    el.querySelector(".s").textContent = s.text ? `Claude · ${athens(s.at)}` : `${money(s.usd)} · ${athens(s.at)} · tap for details`;
    if (s.text) el.querySelector(".dot").className = "dot long";
    const c = el.querySelector(".card");
    if (!s.text) for (const [k, val] of details(s)) { const b = doc.createElement("b"), sp = doc.createElement("span"); b.textContent = k; sp.textContent = val; c.append(b, sp); }
    el.addEventListener("click", () => el.classList.toggle("open"));
    wrap.appendChild(el);
    const live = [...wrap.querySelectorAll(".t:not(.pinned)")]; if (live.length > 3) live.slice(0, live.length - 3).forEach((x) => x.remove()); // at most 3 cards at once
    if (!keep) setTimeout(() => { if (!el.classList.contains("open")) { el.style.opacity = "0"; setTimeout(() => el.remove(), 450); } }, toastMs);
    return el;
  }
  function drawStrip() {
    strip.textContent = "";
    for (const s of recent.slice(0, 10)) {
      const v = verb(s.dir), q = doc.createElement("div");
      q.className = `sq ${v.side}${v.open ? "" : " closed"}`; q.title = headline(s);
      q.addEventListener("click", () => { const open = [...wrap.querySelectorAll(".t.pinned")]; open.forEach((x) => x.remove()); const el = card(s, true); el.classList.add("open", "pinned"); el.addEventListener("click", () => el.remove()); });
      strip.appendChild(q);
    }
  }
  async function tick() {
    try {
      const j = await fetchJson(`${FEED}?after=${after}`);
      const list = (j.signals || []).filter((s) => !seen.has(`${s.a}|${s.at}|${s.dir}`)).sort((x, y) => x.at - y.at);
      for (const s of list) {
        seen.add(`${s.a}|${s.at}|${s.dir}`); after = Math.max(after, s.at); recent.unshift(s);
        if (!first) card(s, false);
      }
      if (list.length) { recent.splice(30); drawStrip(); }
    } catch {}
    first = false;
  }
  tick(); const timer = setInterval(tick, pollMs);
  return { say: (text) => card({ name: "", dir: "", coin: "", sz: 0, px: 0, usd: 0, at: Date.now(), now: null, text }, false), stop: () => { clearInterval(timer); host.remove(); }, root, recent };
}
