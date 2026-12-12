// A stand-in GMGN token page for the degen simulation. It copies what the cursor code reads on the real page (memetrade.py /
// degen/gmgn.py, GMGN facts in the meme-scalp skill, read live 23 Nov): the trade panel on the right (x > 1360) with "Buy" and
// "Sell" tabs 80-110 px wide, the real page's preset chips (< 80 px: 0.12 / 0.1 / 0.16 / 0.5, read 25 Nov) and the Amount box (input, x 1633), the Buy button with the amount
// rounded and a live $ value that changes every 1.5 s ("Buy 0.052 ($7.28)"), the holder panel ("Top 10 12.5%", "DEV 0%",
// "Holders 463", "Snipers 0%", "Insiders 0%", "Phishing 2.1%", each < 90 px wide, loading a second after the page), the Sell
// tab with the holding one row under the tabs (x > 1560) and 10/25/50/100% chips, and a Sell button with a live $ value.
// Every Buy/Sell press is recorded on the server (/api/orders) with the coin, the amount and the time.
import http from "node:http";
export function gmgnStandin({ meta = {}, solUsd = 140 } = {}) {
  const orders = [];
  const page = (ca) => `<!doctype html><html><head><meta charset="utf-8"><title>GMGN stand-in ${ca ? ca.slice(0, 8) : "trenches"}</title></head>
<body style="margin:0;width:1920px;height:1080px;font:13px sans-serif;background:#0d0f12;color:#ddd;overflow:hidden">
<div style="position:absolute;left:0;top:0;width:1340px;height:1080px;background:#111">chart ${ca || "trenches"}</div><div id="panel"></div>
<script>
let CA = ${JSON.stringify(ca)}; const SOLUSD = ${solUsd}; let mode = "Buy", custom = null, preset = null, pct = null, held = 0, meta = null, tick = 0, wallet = null;
const panel = document.getElementById("panel");
const fmt = (x) => String(+x.toFixed(3));
const ftok = (x) => x >= 1e6 ? (x / 1e6).toFixed(2) + "M" : x >= 1e3 ? (x / 1e3).toFixed(1) + "K" : String(Math.round(x));
function el(text, x, y, w, h, on) { const d = document.createElement("div"); d.textContent = text;
  d.style.cssText = "position:absolute;left:" + x + "px;top:" + y + "px;width:" + w + "px;height:" + h + "px;line-height:" + h + "px;overflow:hidden;white-space:nowrap;cursor:pointer;background:#1c2026;border-radius:4px;text-align:center";
  if (on) d.onclick = on; panel.appendChild(d); return d; }
async function order(side, usd) { const r = await (await fetch("/api/order", { method: "POST", body: JSON.stringify({ ca: CA, side, sol: preset, pct, usd }) })).json(); held = r.held; meta.cost = r.cost; wallet = r.wallet; render(); }
// GMGN is a React app: its panel is drawn on animation frames, and Chrome gives a tab in the background NO frames (24 Nov: the
// real page "did not load" in a background tab). The stand-in draws the same way, so a background tab without help stays blank.
let queued = false;
function render() { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; draw(); }); }
function draw() {
  panel.innerHTML = ""; if (!CA) { el("Trenches", 1400, 100, 200, 30); return; }
  el("Buy", 1400, 200, 90, 30, () => { mode = "Buy"; render(); }); el("Sell", 1500, 200, 90, 30, () => { mode = "Sell"; render(); });
  if (meta && tick > 0) { const M = meta.metrics; ["Top 10", "DEV", "Holders", "Snipers", "Insiders", "Phishing"].forEach((k, i) => el(k + " " + M[k] + (k === "Holders" ? "" : "%"), 1400 + (i % 3) * 170, 640 + Math.floor(i / 3) * 30, 85, 22)); }
  const usd = (n) => "$" + (n * SOLUSD * (1 + 0.01 * (tick % 7))).toFixed(2);
  if (mode === "Buy") {
    el(String(+wallet.toFixed(4)) + " SOL", 1600, 235, 100, 20);
    meta.presets.forEach((p, i) => el(String(p), 1400 + i * 70, 262, 60, 26, () => { preset = p; render(); }));
    { const inp = document.createElement("input"); inp.type = "text"; inp.value = custom != null ? String(custom) : ""; const lab = document.createElement("div"); lab.textContent = "Amount";
      const box = document.createElement("div"); box.style.cssText = "position:absolute;left:1633px;top:404px;width:178px;height:40px"; inp.style.cssText = "width:178px;height:40px";
      inp.oninput = () => { const v = parseFloat(inp.value); custom = isFinite(v) ? v : null; preset = custom; render(); }; box.appendChild(lab); box.appendChild(inp); panel.appendChild(box); }
    if (preset != null) { const u = usd(preset); el("Buy " + fmt(preset) + " (" + u + ")", 1400, 320, 400, 36, () => order("buy", +u.slice(1))); }
  } else {
    el(ftok(held), 1600, 235, 100, 20);
    ["10%", "25%", "50%", "100%"].forEach((p, i) => el(p, 1400 + i * 70, 262, 60, 26, () => { pct = parseInt(p); render(); }));
    if (pct != null) { const u = "$" + ((meta.cost || 0) * (1 + (meta.pnl || 0)) * pct / 100 * (1 + 0.002 * (tick % 3))).toFixed(2); el("Sell " + ftok(held * pct / 100) + " (" + u + ")", 1400, 320, 400, 36, () => order("sell", +u.slice(1))); }
  }
}
// GMGN is a Next.js app: a coin switch inside the page goes through window.next.router.push (no reload), like the real page
window.next = { router: { push: async (path) => { history.pushState({}, "", path); CA = path.split("/").pop(); mode = "Buy"; preset = null; custom = null; pct = null;
  meta = await (await fetch("/api/meta/" + CA)).json(); held = meta.held; wallet = meta.wallet; document.title = "GMGN stand-in " + CA.slice(0, 8); render(); } } };
(async () => { meta = await (await fetch("/api/meta/" + (CA || "none"))).json(); held = meta.held; wallet = meta.wallet; render(); setInterval(async () => { tick++; if (CA) { try { const m = await (await fetch("/api/meta/" + CA)).json(); held = m.held; wallet = m.wallet; meta.cost = m.cost; } catch (e) {} } render(); }, 1500); })();
</script></body></html>`;
  const held = {}, cost = {}; let wallet = 1.234; // the wallet moves with every order: buy = SOL + 0.0005 fee out, sell = $/SOLUSD less 1% and 0.0005 in // cost: the $ shown on the Buy pressed; the Sell shows it x (1 + meta[ca].pnl), the coin's move set by the test
  const srv = http.createServer(async (q, r) => {
    const u = new URL(q.url, "http://x"); const J = (o) => { r.setHeader("content-type", "application/json"); r.end(JSON.stringify(o)); };
    if (u.pathname.startsWith("/api/meta/")) { const ca = u.pathname.slice(10);
      return J({ held: held[ca] || 0, cost: cost[ca] || 0, wallet, pnl: (meta[ca] || {}).pnl || 0, presets: [0.12, 0.1, 0.16, 0.5], metrics: { "Top 10": 18.2, DEV: 0, Holders: 312, Snipers: 1.1, Insiders: 0.5, Phishing: 1.2, ...(meta[ca] || {}) } }); }
    if (u.pathname === "/api/order") { let b = ""; for await (const ch of q) b += ch; const o = JSON.parse(b);
      const K = meta[o.ca] || {};
      if (o.side === "buy") { const land = () => { held[o.ca] = (held[o.ca] || 0) + o.sol * 7.1e6; cost[o.ca] = (cost[o.ca] || 0) + o.usd; wallet -= o.sol + 0.0005; };
        if (K.fillDelay) setTimeout(land, K.fillDelay); else land(); }
      else if (K.sellFail > 0) { K.sellFail--; o.failed = true; }  // the sell transaction did not land: nothing changes
      else { held[o.ca] = (held[o.ca] || 0) * (1 - (o.pct || 100) / 100); if (!held[o.ca]) cost[o.ca] = 0; wallet += o.usd / solUsd * 0.99 - 0.0005; }
      orders.push({ ...o, at: Date.now(), held: held[o.ca], wallet }); return J({ held: held[o.ca], cost: cost[o.ca] || 0, wallet }); }
    if (u.pathname === "/api/orders") return J(orders);
    if (u.pathname === "/api/set") { let b = ""; for await (const ch of q) b += ch; const o = JSON.parse(b); meta[o.ca] = { ...(meta[o.ca] || {}), ...o }; delete meta[o.ca].ca; return J(meta[o.ca]); }
    if (u.pathname.startsWith("/youtube")) { r.setHeader("content-type", "text/html"); return r.end("<title>youtube</title><h1>YouTube (stand-in)</h1><video></video>"); }
    r.setHeader("content-type", "text/html"); r.end(page(u.pathname.startsWith("/sol/token/") ? u.pathname.slice(11) : null));
  }).listen(0, "127.0.0.1");
  return { srv, orders, ready: new Promise((z) => srv.once("listening", () => z(srv.address().port))) };
}
