// ΑΠΟΛΛΩΝ
// The drawn glass cursor + the bottom-left widget, in one closed-off shadow root. pointer-events: none everywhere
// except the widget itself, so Alex's own mouse keeps working on Kraken. Look: tools/supercomputer/design-ref-cursor.png
// (6 states) and design-ref-widget.png (bar + clean-profit card), both approved by Alex.
import { fmtUsd } from "../lib/parse.js";

const CSS = `
:host{all:initial}
*{box-sizing:border-box;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Inter","Segoe UI",Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.layer{position:fixed;inset:0;pointer-events:none;z-index:2147483646}
.cur{position:fixed;left:0;top:0;width:26px;height:30px;transform:translate(-100px,-100px);transition:opacity .25s,filter .25s;will-change:transform;filter:drop-shadow(0 0 8px rgba(10,132,255,.55)) drop-shadow(0 2px 6px rgba(0,0,0,.5))}
.cur.paused{filter:grayscale(1) drop-shadow(0 2px 6px rgba(0,0,0,.5));opacity:.55}
.cur.hidden{opacity:0}
.trail{position:fixed;left:0;top:0;height:2px;transform-origin:0 50%;border-radius:2px;background:linear-gradient(90deg,rgba(10,132,255,0),rgba(10,132,255,.75));opacity:0;transition:opacity .35s}
.trail.on{opacity:1}
.pill{position:fixed;left:0;top:0;display:flex;align-items:center;gap:6px;white-space:nowrap;padding:5px 10px;border-radius:999px;font-size:11.5px;font-weight:600;letter-spacing:.01em;color:#eef2f7;
 background:rgba(22,24,30,.72);border:1px solid rgba(255,255,255,.10);backdrop-filter:blur(14px) saturate(160%);-webkit-backdrop-filter:blur(14px) saturate(160%);box-shadow:0 6px 22px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.06);
 opacity:0;transition:opacity .25s, transform .25s}
.pill.on{opacity:1}
.pill .dot{width:6px;height:6px;border-radius:50%;background:#0A84FF;box-shadow:0 0 6px #0A84FF}
.pill .g{color:#34d67b}.pill .r{color:#ff5a64}.pill .b{color:#5aa9ff}.pill .p{color:#c58bff}.pill .m{color:#8b93a1;font-weight:500}
.pill.long{border-color:rgba(52,214,123,.45)}.pill.short{border-color:rgba(255,90,100,.45)}.pill.bad{border-color:rgba(255,90,100,.55)}
.pill .ok{width:13px;height:13px;border-radius:50%;background:#34d67b;color:#0b1a10;font-size:9px;display:grid;place-items:center;font-weight:900}
.paused .dot,.pill.paused .dot{background:#9aa1ad;box-shadow:none}
.ring{position:fixed;left:0;top:0;width:20px;height:20px;margin:-10px 0 0 -10px;border-radius:50%;border:1.5px solid rgba(52,214,123,.75);opacity:0}
.ring.go{animation:ring .9s cubic-bezier(.2,.7,.3,1) forwards}.ring.r2.go{animation-delay:.12s}
.ring.sell{border-color:rgba(255,90,100,.75)}
@keyframes ring{0%{opacity:.95;transform:scale(.6)}100%{opacity:0;transform:scale(4.2)}}
.halo{position:fixed;left:0;top:0;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:radial-gradient(circle,rgba(52,214,123,.35),rgba(52,214,123,0) 70%);opacity:0;transition:opacity .2s}
.halo.on{opacity:1}.halo.sell{background:radial-gradient(circle,rgba(255,90,100,.35),rgba(255,90,100,0) 70%)}
/* widget */
.bar{position:fixed;left:16px;bottom:16px;display:flex;align-items:center;gap:10px;height:34px;padding:0 6px 0 12px;border-radius:12px;pointer-events:auto;user-select:none;color:#e9edf3;font-size:12px;font-weight:600;
 background:rgba(20,22,28,.74);border:1px solid rgba(255,255,255,.09);backdrop-filter:blur(18px) saturate(170%);-webkit-backdrop-filter:blur(18px) saturate(170%);box-shadow:0 10px 30px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.06);z-index:2147483647}
.bar .ap{display:flex;align-items:center;gap:7px}.bar .ap .dot{width:7px;height:7px;border-radius:50%;background:#2ee07a;box-shadow:0 0 8px #2ee07a}
.bar.paused .ap .dot{background:#f5b63c;box-shadow:0 0 6px #f5b63c}.bar.stopped .ap .dot{background:#6b7280;box-shadow:none}
.bar button{all:unset;cursor:pointer;width:24px;height:24px;border-radius:7px;display:grid;place-items:center;color:#c9ced6}
.bar button:hover{background:rgba(255,255,255,.08)}
.bar .pause svg,.bar .play svg{width:11px;height:11px}
.bar .stop i{width:8px;height:8px;border-radius:2px;background:#ff5a64;display:block}
.bar .sep{width:1px;height:16px;background:rgba(255,255,255,.12)}
.bar .np{all:unset;cursor:pointer;display:flex;gap:6px;align-items:center;padding:4px 6px;border-radius:7px;color:#aab1bc;font-weight:500}
.bar .np:hover{background:rgba(255,255,255,.06)}.bar .np b{font-weight:700;color:#34d67b}.bar .np b.neg{color:#ff5a64}
.bar .esc{display:flex;gap:5px;align-items:center;color:#8b93a1;font-weight:500;padding-right:6px}
.bar kbd{font:600 10px/1 -apple-system,Helvetica,Arial;padding:3px 5px;border-radius:5px;border:1px solid rgba(255,255,255,.18);color:#cfd5de;background:rgba(255,255,255,.04)}
.bar .upd{all:unset;cursor:pointer;color:#5aa9ff;font-weight:600;padding:0 6px}
.bar .upd[hidden]{display:none}
.card{position:fixed;left:16px;bottom:58px;width:300px;padding:14px 16px 12px;border-radius:16px;pointer-events:auto;color:#e9edf3;z-index:2147483647;
 background:radial-gradient(120% 90% at 85% 80%,rgba(255,80,90,.10),rgba(0,0,0,0) 60%),radial-gradient(90% 80% at 20% 10%,rgba(52,214,123,.10),rgba(0,0,0,0) 60%),rgba(20,22,28,.80);
 border:1px solid rgba(255,255,255,.10);backdrop-filter:blur(22px) saturate(170%);-webkit-backdrop-filter:blur(22px) saturate(170%);box-shadow:0 18px 50px rgba(0,0,0,.55),inset 0 1px 0 rgba(255,255,255,.07);
 opacity:0;transform:translateY(6px) scale(.98);transition:opacity .18s,transform .18s;visibility:hidden}
.card.on{opacity:1;transform:none;visibility:visible}
.card .t{font-size:11.5px;color:#aab1bc;font-weight:500}
.card .big{font-size:30px;font-weight:750;letter-spacing:-.02em;color:#34d67b;margin:4px 0 2px}.card .big.neg{color:#ff5a64}
.card .sub{font-size:11.5px;color:#9aa1ad;padding-bottom:10px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:8px}
.card .row{display:flex;justify-content:space-between;font-size:12px;color:#aab1bc;padding:4px 0}.card .row b{color:#e9edf3;font-weight:650}
.card .row.net{color:#e9edf3;font-weight:700}.card .row.net b{color:#34d67b}.card .row.net b.neg{color:#ff5a64}
.card a.wd{display:block;text-align:center;margin:10px 0 8px;padding:9px;border-radius:11px;background:rgba(52,214,123,.16);border:1px solid rgba(52,214,123,.28);color:#5be08f;font-weight:700;font-size:12.5px;text-decoration:none}
.card a.wd:hover{background:rgba(52,214,123,.24)}
.card .fine{font-size:10.5px;color:#7d8592}.card .build{font-size:10px;color:#5d6470;margin-top:6px;display:flex;justify-content:space-between}
.menu{position:fixed;left:96px;bottom:56px;padding:6px;border-radius:12px;pointer-events:auto;z-index:2147483647;display:none;flex-direction:column;gap:2px;min-width:150px;
 background:rgba(20,22,28,.86);border:1px solid rgba(255,255,255,.10);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);box-shadow:0 14px 40px rgba(0,0,0,.5)}
.menu.on{display:flex}
.menu button{all:unset;cursor:pointer;padding:8px 10px;border-radius:8px;font-size:12px;font-weight:600;color:#e9edf3}
.menu button:hover{background:rgba(255,255,255,.08)}.menu button.close{color:#ff7a82}
`;

const ARROW = `<svg viewBox="0 0 26 30" width="26" height="30"><defs>
<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#9fd0ff" stop-opacity=".95"/><stop offset=".55" stop-color="#2f8fff" stop-opacity=".78"/><stop offset="1" stop-color="#0A63d6" stop-opacity=".85"/></linearGradient>
<linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#cfe6ff" stop-opacity=".6"/></linearGradient></defs>
<path d="M3 2 L3 23 L8.6 17.6 L12.4 26.4 L16.2 24.8 L12.5 16.2 L20.2 16.2 Z" fill="url(#g)" stroke="url(#s)" stroke-width="1.4" stroke-linejoin="round"/>
<path d="M4.6 5 L4.6 14 L9 10.2" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="1.1" stroke-linecap="round"/></svg>`;
const PAUSE = `<svg viewBox="0 0 12 12"><rect x="2" y="1.5" width="2.6" height="9" rx=".8" fill="currentColor"/><rect x="7.4" y="1.5" width="2.6" height="9" rx=".8" fill="currentColor"/></svg>`;
const PLAY = `<svg viewBox="0 0 12 12"><path d="M3 1.6 L10.2 6 L3 10.4 Z" fill="currentColor"/></svg>`;

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export class Overlay {
  constructor({ build, onPause, onResume, onStop, onStopClose, withdrawUrl }) {
    Object.assign(this, { build, onPause, onResume, onStop, onStopClose, withdrawUrl });
    this.host = document.createElement("div"); this.host.id = "sc-autopilot-root";
    this.root = this.host.attachShadow({ mode: "open" });
    this.root.innerHTML = `<style>${CSS}</style>
<div class="layer"><div class="trail"></div><div class="halo"></div><div class="ring"></div><div class="ring r2"></div><div class="cur hidden">${ARROW}</div><div class="pill"></div></div>
<div class="card"><div class="t">Clean profit, ready to withdraw</div><div class="big">+$0.00</div><div class="sub">Since you started · 0 trades, 0 won</div>
<div class="row"><span>Gross profit</span><b class="gross">$0.00</b></div><div class="row"><span>Kraken fees</span><b class="fees">$0.00</b></div><div class="row net"><span>Net</span><b class="net">$0.00</b></div>
<a class="wd" href="#" target="_blank" rel="noopener">Withdraw on Kraken</a><div class="fine">Before tax. Withdrawing is always done by you.</div><div class="build"><span class="bn"></span><span class="note"></span></div></div>
<div class="menu"><button class="s1">Stop</button><button class="s2 close">Stop and close</button></div>
<div class="bar stopped"><span class="ap"><span class="dot"></span>Supercomputer X</span><button class="pp play" title="Start">${PLAY}</button><button class="stop" title="Stop"><i></i></button><span class="sep"></span>
<button class="np">Net profit <b>+$0.00</b></button><span class="esc"><kbd>esc</kbd>stops</span><button class="upd" hidden></button></div>`;
    const $ = (s) => this.root.querySelector(s); this.$ = $;
    this.cur = $(".cur"); this.pill = $(".pill"); this.trail = $(".trail"); this.halo = $(".halo"); this.rings = [...this.root.querySelectorAll(".ring")];
    this.pos = { x: innerWidth * 0.62, y: innerHeight * 0.42 }; this.place(this.pos);
    $(".pp").addEventListener("click", () => (this.state === "RUNNING" ? this.onPause() : this.onResume()));
    $(".stop").addEventListener("click", (e) => { e.stopPropagation(); $(".menu").classList.toggle("on"); $(".card").classList.remove("on"); });
    $(".s1").addEventListener("click", () => { $(".menu").classList.remove("on"); this.onStop(); });
    $(".s2").addEventListener("click", () => { $(".menu").classList.remove("on"); this.onStopClose(); });
    $(".np").addEventListener("click", (e) => { e.stopPropagation(); $(".card").classList.toggle("on"); $(".menu").classList.remove("on"); });
    $(".wd").addEventListener("click", (e) => { e.preventDefault(); window.open(this.withdrawUrl(), "_blank", "noopener"); }); // only opens Kraken's page
    $(".upd").addEventListener("click", () => this.onUpdate && this.onUpdate());
    document.addEventListener("click", (e) => { if (!this.host.contains(e.target)) { $(".card").classList.remove("on"); $(".menu").classList.remove("on"); } }, true);
    $(".bn").textContent = `build ${build}`;
    (document.body || document.documentElement).appendChild(this.host);
    this.setState("STOPPED");
  }
  place(p) {
    this.cur.style.transform = `translate(${p.x - 3}px, ${p.y - 2}px)`;
    this.halo.style.transform = this.rings[0].style.transform = this.rings[1].style.transform = `translate(${p.x}px, ${p.y}px)`;
    if (this.pillAt) this.layoutPill();
  }
  // glide to (x,y) along a soft curve; resolves early (rejects) on halt
  // Chrome stops animation frames in a tab that is not in front, so a glide waiting on them never ended there and every
  // command after it froze until Alex looked at the tab (2026-11-22, Hyperliquid). In a hidden tab the cursor jumps; and a
  // glide always ends by its own clock even if frames stop half-way.
  moveTo(x, y, { ms, isHalted } = {}) {
    const from = { ...this.pos }; const d = Math.hypot(x - from.x, y - from.y);
    const dur = ms ?? Math.min(900, 260 + d * 0.9); const bend = Math.min(60, d * 0.18);
    const nx = -(y - from.y) / (d || 1), ny = (x - from.x) / (d || 1);
    this.cur.classList.remove("hidden");
    if (typeof document !== "undefined" && document.hidden) { if (isHalted && isHalted()) return Promise.reject(Object.assign(new Error("halted"), { halted: true })); this.pos = { x, y }; this.place(this.pos); return Promise.resolve(); }
    this.showTrail(from, { x, y });
    return new Promise((res, rej) => {
      const t0 = performance.now(); let done = false;
      const end = (err) => { if (done) return; done = true; clearTimeout(guard); this.trail.classList.remove("on"); if (err) return rej(err); this.pos = { x, y }; this.place(this.pos); res(); };
      const halted = () => isHalted && isHalted() && end(Object.assign(new Error("halted"), { halted: true }));
      const guard = setTimeout(() => { if (!halted()) end(); }, dur + 400);
      const f = (t) => {
        if (done || halted()) return;
        const k = Math.min(1, (t - t0) / dur); const e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
        const arc = Math.sin(Math.PI * e) * bend;
        this.pos = { x: from.x + (x - from.x) * e + nx * arc, y: from.y + (y - from.y) * e + ny * arc }; this.place(this.pos);
        if (k < 1) requestAnimationFrame(f); else setTimeout(() => end(), 120);
      };
      requestAnimationFrame(f);
    });
  }
  showTrail(a, b) {
    const L = Math.hypot(b.x - a.x, b.y - a.y); if (L < 30) return;
    this.trail.style.width = `${L}px`; this.trail.style.transform = `translate(${a.x}px, ${a.y}px) rotate(${Math.atan2(b.y - a.y, b.x - a.x)}rad)`;
    this.trail.classList.add("on");
  }
  // label pill beside the cursor (or at a fixed point to the left of an element, as in the design's states 4-6)
  say(html, { kind = "", at = null } = {}) {
    this.pill.className = `pill on ${kind}`; this.pill.innerHTML = html; this.pillAt = at || "cursor"; this.layoutPill();
  }
  quiet() { this.pill.classList.remove("on"); }
  layoutPill() {
    const r = this.pill.getBoundingClientRect(); let x, y;
    if (this.pillAt === "cursor") { x = this.pos.x - r.width - 14; y = this.pos.y + 14; if (x < 8) x = this.pos.x + 22; }
    else { x = this.pillAt.x - r.width - 10; y = this.pillAt.y - r.height / 2; if (x < 8) x = 8; }
    this.pill.style.transform = `translate(${Math.round(x)}px, ${Math.round(Math.max(8, y))}px)`;
  }
  ripple(side) {
    this.halo.className = `halo on ${side === "sell" ? "sell" : ""}`;
    for (const r of this.rings) { r.className = `ring ${r.classList.contains("r2") ? "r2" : ""} ${side === "sell" ? "sell" : ""}`; void r.offsetWidth; r.classList.add("go"); }
    setTimeout(() => this.halo.classList.remove("on"), 900);
  }
  setState(state) {
    this.state = state; const bar = this.$(".bar"); const pp = this.$(".pp");
    bar.classList.toggle("paused", state === "PAUSED"); bar.classList.toggle("stopped", state === "STOPPED");
    this.cur.classList.toggle("paused", state !== "RUNNING");
    pp.innerHTML = state === "RUNNING" ? PAUSE : PLAY; pp.className = `pp ${state === "RUNNING" ? "pause" : "play"}`;
    pp.title = state === "RUNNING" ? "Pause" : state === "PAUSED" ? "Continue" : "Start";
    if (state === "STOPPED") { this.cur.classList.add("hidden"); this.quiet(); }
    else this.cur.classList.remove("hidden");
  }
  setLedger(L) {
    const net = L ? L.net : 0, gross = L ? L.gross : 0, fees = L ? L.fees : 0; const closed = L ? L.wins + L.losses : 0;
    const np = this.$(".np b"); np.textContent = fmtUsd(net, true); np.classList.toggle("neg", net < 0);
    const big = this.$(".big"); big.textContent = fmtUsd(net, true); big.classList.toggle("neg", net < 0);
    this.$(".sub").textContent = `Since you started · ${closed} trade${closed === 1 ? "" : "s"}, ${L ? L.wins : 0} won`;
    this.$(".gross").textContent = fmtUsd(gross, true); this.$(".fees").textContent = fmtUsd(-fees, true);
    const n = this.$(".row.net b"); n.textContent = fmtUsd(net, true); n.classList.toggle("neg", net < 0);
  }
  setUpdate(u) {
    const b = this.$(".upd"); if (!u || !u.ready) { b.hidden = true; this.$(".note").textContent = ""; return; }
    b.hidden = false; b.textContent = `Update ready · build ${u.build}`; this.$(".note").textContent = `build ${u.build} published`;
  }
  remove() { this.host.remove(); }
}
export { esc };
