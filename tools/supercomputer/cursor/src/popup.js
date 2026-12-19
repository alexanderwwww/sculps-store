// The toolbar popup (build 857): trading first (the windows from schedule.py, the P&L the feeder reads off his tabs, the
// autopilot's own money), then the machine (line, quiet, auto-update, page agent) and the phone controller.
import { windows, hms } from "./lib/sched.js";
const $ = (id) => document.getElementById(id);
const money = (n) => (n == null ? "—" : (n < 0 ? "−" : "+") + "$" + Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const cls = (n) => (n == null ? "" : n >= 0 ? "up" : "dn");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
let st = null, pnl = null;

function drawWindows() {
  if (!st) return;
  $("win").innerHTML = windows(st.sched.MARKETS, st.sched.NQ, Date.now()).map((w) => w.on
    ? `<div class="row" data-m="${w.market}"><span><i class="dot on"></i>${esc(w.nq ? "NASDAQ 9:45 CANDLE" : w.name)}${w.size < 1 ? " · half size" : ""}</span><b class="t up">${hms(w.left)} left</b></div>`
    : `<div class="row" data-m="${w.market}"><span><i class="dot" style="background:#3a3f55;color:transparent"></i>${w.market} in</span><b class="t ${w.in != null && w.in <= 900 ? "soon" : ""}">${w.in == null ? "—" : hms(w.in)}</b></div>`).join("");
}
function drawPnl() {
  const rows = [];
  if (pnl && pnl.tv && pnl.tv.equity != null) {
    const total = pnl.tv.equity - 100000;
    rows.push(`<div class="row"><span>TradingView P&amp;L</span><b class="big ${cls(total)}">${money(total)}</b></div>`);
    if (pnl.tv.positions && pnl.tv.positions.length) rows.push(`<div class="row"><span>Open</span><b class="${cls(pnl.tv.unrealized)}">${esc(pnl.tv.positions.join(" · "))} ${money(pnl.tv.unrealized)}</b></div>`);
  }
  if (pnl && pnl.kraken && pnl.kraken.equity != null) {
    const open = pnl.kraken.balance != null && pnl.kraken.positions && pnl.kraken.positions.length ? pnl.kraken.equity - pnl.kraken.balance : null;
    rows.push(`<div class="row"><span>Kraken equity</span><b class="t">$${pnl.kraken.equity.toLocaleString("en-US", { minimumFractionDigits: 2 })}</b></div>`);
    if (open != null) rows.push(`<div class="row"><span>Trade running</span><b class="${cls(open)}">${money(open)}</b></div>`);
  }
  if (st && st.ledger && (st.ledger.fills || st.state === "RUNNING")) rows.push(`<div class="row"><span>Autopilot net</span><b class="${cls(st.ledger.net)}">${money(st.ledger.net)}</b></div>`);
  if (pnl && pnl.at && Date.now() - pnl.at > 180e3) rows.push(`<div class="fine">P&amp;L last read ${Math.round((Date.now() - pnl.at) / 60e3)} min ago</div>`);
  $("pnl").innerHTML = rows.join("");
}
function drawMachine() {
  $("build").textContent = `build ${st.build}`;
  $("lineDot").className = "dot" + (st.line ? " on" : ""); $("lineTxt").textContent = st.line ? "connected" : "offline"; $("lineTxt").className = st.line ? "up" : "dn";
  $("quiet").checked = !!st.quiet; $("chart").checked = st.chart !== false;
  const u = st.update || {};
  $("upd").textContent = u.helper ? "on" : u.helper === false ? "off" : "…"; $("upd").className = u.helper ? "up" : "";
  $("agent").textContent = st.agent && st.agent.v != null ? `v${st.agent.v}` : "—";
  $("pad").href = `${st.site}/pad`;
  const notes = [];
  if (u.helper === false) notes.push("Auto-update is off: double-click “Install auto-update.bat” in the extension folder once.");
  if (u.lastUpdate && u.lastUpdate.ok && Date.now() - u.lastUpdate.at < 3600e3) notes.push(`Updated by itself from build ${esc(u.lastUpdate.from)}.`);
  if (u.error && u.helper) notes.push(esc(u.error));
  $("fine").innerHTML = notes.join("<br>");
}
async function refresh() {
  try { st = await chrome.runtime.sendMessage({ t: "status" }); drawMachine(); drawWindows(); drawPnl(); } catch {}
  try { pnl = await (await fetch(`${st.site}/pnl`, { cache: "no-store" })).json(); drawPnl(); } catch {}
}
$("quiet").addEventListener("change", async (e) => { try { st = await chrome.runtime.sendMessage({ t: "setQuiet", on: e.target.checked }); drawMachine(); } catch {} });
$("chart").addEventListener("change", async (e) => { try { st = await chrome.runtime.sendMessage({ t: "setChart", on: e.target.checked }); drawMachine(); } catch {} });
refresh(); setInterval(drawWindows, 1000); setInterval(refresh, 5000);
