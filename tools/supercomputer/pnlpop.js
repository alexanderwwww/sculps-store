// GTA money pop on TradingView the moment a position closes (Alex 15 Dec 2026: "I don't see my profit right when I close the
// order … exactly like GTA … and sound … money up with money rack appearing too, green or red lost").
// Runs in the page (served inside the page agent, tools/daytrader/src/x.mjs). Reads the account panel's Realized P&L (falls
// back to Balance when the panel shows no Realized line) four times a second; when it moves, the exact change pops in the
// middle of the screen in Pricedown, with falling cash (green on a win, red on a loss) and a ka-ching / falling-note sound.
// Read only: it never clicks or types. The account panel at the bottom of TradingView must be open for it to see the number.
export function pnlPop(X) {
  // one copy per tab: the extension (isolated world) and the page agent can both load it; the extension claims the tab and the agent stands aside
  const H = document.documentElement;
  if (X.agent) { if (H.dataset.scPnl === "ext") return "pnlpop: extension has it"; setTimeout(() => { if (H.dataset.scPnl === "ext" && window.__scPnlStop) window.__scPnlStop(); }, 4000); }
  H.dataset.scPnl = X.agent ? "agent" : "ext";
  if (window.__scPnlStop) { try { window.__scPnlStop(); } catch (e) {} }
  const st = { last: null, src: null, el: null, labelEl: null, stopped: false };
  // 0 Realized P&L (open account panel), 1 the account number in TradingView's collapsed Tradovate bar ("LDE0501016896000 02 49,534.30 USD",
  // Alex's screen 15 Dec: no Realized line there; the number next to the account id is the cash balance, which moves by the exact
  // realized result, fees included, the moment a position closes), 2 a "Balance" label
  const LABELS = [/(?<!un)realized\s*(p\s*&\s*l|pnl|profit)/i, /^\s*[A-Z]{2,}[A-Z0-9-]*\d{6,}\s*$/, /^\s*(account\s+)?balance\s*$/i];
  const NEAR = [LABELS[0], /[A-Z]{2,}[A-Z0-9-]*\d{6,}/, /(?<!\w)(account\s+)?balance/i]; // the same labels inside a row of text (no ^ $)
  const num = (s) => { const m = String(s).replace(/−/g, "-").match(/([+-])?\s*\$?\s*([\d,]+(?:\.\d+)?)/); if (!m) return null; const v = parseFloat(m[2].replace(/,/g, "")); return m[1] === "-" ? -v : v; };
  // find the label element (cached), then the first number next to it inside its row
  const find = (re) => {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, { acceptNode: (n) => re.test(n.nodeValue || "") && (n.nodeValue || "").length < 40 ? 1 : 3 });
    for (let n = w.nextNode(); n; n = w.nextNode()) { const e = n.parentElement; if (e && e.offsetParent !== null && !e.closest("#sc-pnlpop")) return e; }
    return null;
  };
  const valueNear = (lab, re) => {
    const cell = lab.closest("th,td,[role=columnheader],[role=cell],[role=gridcell]");
    if (cell && cell.parentElement) {
      const row = cell.parentElement, idx = [...row.children].indexOf(cell);
      let r = row.nextElementSibling || (row.parentElement && row.parentElement.nextElementSibling && row.parentElement.nextElementSibling.firstElementChild);
      for (let k = 0; r && k < 3; k++, r = r.nextElementSibling) { const c = r.children[idx]; const v = c && num(c.innerText || ""); if (v != null) return v; }
    }
    let a = lab;
    for (let i = 0; i < 4 && a; i++, a = a.parentElement) {
      const t = (a.innerText || "").replace(/\s+/g, " ");
      const k = t.search(re); if (k < 0) continue;
      const rest = t.slice(k).replace(re, "");
      const m = rest.match(/^[^\d−+\-$]*([−+\-]?\s*\$?\s*[\d,]+(?:\.\d+)?)/);
      if (m) return num(m[1]);
    }
    return null;
  };
  // open profit of the running position ("Profit -4.00" in the collapsed Tradovate bar, "Unrealized P&L" in the open panel)
  const PL = [/^\s*(profit|unrealized\s*(p\s*&\s*l|pnl|profit))\s*$/i], PN = [/(?<!take\s)(?<!un)profit|unrealized\s*(p\s*&\s*l|pnl|profit)/i];
  const readOpen = () => {
    if (!(st.openEl && document.contains(st.openEl) && st.openEl.offsetParent !== null)) st.openEl = find(PL[0]);
    if (!st.openEl) return null;
    const t = (st.openEl.innerText || "").trim(); const re = /unrealized/i.test(t) ? /unrealized\s*(p\s*&\s*l|pnl|profit)/i : PN[0];
    return valueNear(st.openEl, re);
  };
  const read = () => {
    for (let i = 0; i < LABELS.length; i++) {
      const re = LABELS[i];
      if (!(st.labelEl && st.src === i && document.contains(st.labelEl) && st.labelEl.offsetParent !== null)) { const e = find(re); if (!e) continue; st.labelEl = e; st.src = i; }
      const v = valueNear(st.labelEl, NEAR[i]);
      if (v != null) return { v, src: i };
    }
    st.labelEl = null; return null;
  };
  // sound: a cash-register ka-ching on a win, two falling low notes on a loss (WebAudio, no file)
  const AC = () => window.__scAC || (window.__scAC = new (window.AudioContext || window.webkitAudioContext)());
  const unlock = (e) => { try { AC().resume(); } catch (x) {} if (e && e.clientX != null) st.click = { x: e.clientX, y: e.clientY, t: Date.now() }; };
  window.addEventListener("pointerdown", unlock, true); window.addEventListener("keydown", unlock, true);
  const sound = (win) => {
    try {
      const A = AC(); A.resume(); const t0 = A.currentTime, out = A.createGain(); out.gain.value = 0.55; out.connect(A.destination);
      const ping = (f, d, len, vol, type) => { const o = A.createOscillator(), g = A.createGain(); o.type = type || "sine"; o.frequency.value = f; g.gain.setValueAtTime(0.0001, t0 + d); g.gain.exponentialRampToValueAtTime(vol, t0 + d + 0.004); g.gain.exponentialRampToValueAtTime(0.0001, t0 + d + len); o.connect(g).connect(out); o.start(t0 + d); o.stop(t0 + d + len + 0.05); };
      const clack = (d, f, vol) => { const n = Math.floor(A.sampleRate * 0.05), b = A.createBuffer(1, n, A.sampleRate), ch = b.getChannelData(0); for (let i = 0; i < n; i++) ch[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 4); const s = A.createBufferSource(), bp = A.createBiquadFilter(), g = A.createGain(); s.buffer = b; bp.type = "bandpass"; bp.frequency.value = f; bp.Q.value = 3; g.gain.value = vol; s.connect(bp).connect(g).connect(out); s.start(t0 + d); };
      if (win) {
        clack(0, 1800, 0.9);                                                      // the drawer "ka"
        [1, 2.76, 5.4, 8.93].forEach((m, i) => ping(1320 * m, 0.07, 0.9 / (i + 1), 0.22 / (i + 1)));  // the bell "ching" (inharmonic, like a real bell)
        for (let k = 0; k < 6; k++) ping(3400 + Math.random() * 2600, 0.16 + k * 0.045 + Math.random() * 0.02, 0.09, 0.06);  // coins
      } else { clack(0, 500, 0.6); ping(220, 0.02, 0.45, 0.16, "triangle"); ping(165, 0.2, 0.6, 0.14, "triangle"); }
    } catch (e) {}
  };
  const css = () => {
    if (document.getElementById("sc-pnlpop-css")) return;
    const s = document.createElement("style"); s.id = "sc-pnlpop-css";
    s.textContent = "#sc-pnlpop{position:fixed;z-index:2147483646;pointer-events:none;transform:translate(-50%,-100%);display:flex;align-items:center;gap:6px;animation:scIn 2.9s ease-out forwards}" +
      "#sc-pnlpop .amt{font-family:Pricedown,Impact,sans-serif!important;font-size:30px;line-height:1;letter-spacing:.5px;-webkit-text-stroke:2px #000;paint-order:stroke fill;text-shadow:2px 2px 0 rgba(0,0,0,.7);white-space:nowrap}" +
      "#sc-pnlpop img{width:46px;filter:drop-shadow(1px 2px 0 rgba(0,0,0,.6))}" +
      "@keyframes scIn{0%{opacity:0;margin-left:18px}8%{opacity:1;margin-left:0}80%{opacity:1;margin-top:0}100%{opacity:0;margin-top:-22px}}";
    document.head.appendChild(s);
  };
  // where: right above the spot he just clicked to close (the close button or the position line), else above the account panel
  const where = () => {
    if (st.click && Date.now() - st.click.t < 15000) return { x: Math.min(Math.max(st.click.x, 120), innerWidth - 120), y: Math.max(st.click.y - 14, 200) };
    const r = st.labelEl && st.labelEl.getBoundingClientRect();
    return { x: innerWidth / 2, y: r && r.top > 200 ? r.top - 20 : innerHeight * 0.6 };
  };
  const pop = (d) => {
    css(); const win = d >= 0, col = win ? "#72cc72" : "#e0322d";
    const old = document.getElementById("sc-pnlpop"); if (old) old.remove();
    const w = document.createElement("div"); w.id = "sc-pnlpop"; const at = where();
    w.style.left = at.x + "px"; w.style.top = at.y + "px";
    const f = (x) => Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    w.innerHTML = `<div class="amt" style="color:${col}">${win ? "+" : "\u2212"}$${f(0)}</div>` +
      (X.stack ? `<img src="${X.stack}" style="${win ? "" : "filter:hue-rotate(-75deg) saturate(2.2) brightness(.9) drop-shadow(3px 5px 0 rgba(0,0,0,.55))"}">` : "");
    (document.fullscreenElement || document.body).appendChild(w); sound(win);
    const amt = w.querySelector(".amt"), t0 = performance.now(), T = 450;          // the HUD counter rolls up to the amount
    const roll = (t) => { const k = Math.min(1, (t - t0) / T); amt.textContent = `${win ? "+" : "\u2212"}$${f(Math.abs(d) * (1 - Math.pow(1 - k, 3)))}`; if (k < 1 && w.isConnected) requestAnimationFrame(roll); };
    requestAnimationFrame(roll);
    clearTimeout(st.rm); st.rm = setTimeout(() => w.remove(), 3000);
  };
  const badge = (txt, ok) => {
    let b = document.getElementById("sc-pnlbadge");
    if (!b) { b = document.createElement("div"); b.id = "sc-pnlbadge"; b.style.cssText = "position:fixed;left:8px;bottom:8px;z-index:2147483645;pointer-events:none;font:600 11px -apple-system,sans-serif;padding:3px 7px;border-radius:6px;background:rgba(0,0,0,.65)"; document.body.appendChild(b); }
    if (b.textContent !== txt) b.textContent = txt; b.style.color = ok ? "#5fd35f" : "#ffb74d";
  };
  const tick = () => {
    if (st.stopped) return;
    const r = read();
    badge(r ? `$ GTA Money ${X.build || ""} · ${["Realized P&L", "Balance", "Balance"][r.src]} ${r.v.toLocaleString("en-US", { minimumFractionDigits: 2 })}` : `$ GTA Money ${X.build || ""} · account not found (open the Tradovate panel at the bottom)`, !!r); if (!r) { st.last = null; return; }                      // panel closed: start again from a fresh baseline
    // Alex 15 Dec: "only one time, when I close". The balance next to the account id moves with every tick while a position is open,
    // so it pops ONCE: when the open profit goes from something to 0 (the position is flat), the change in the balance since the
    // last flat moment is the trade's exact result, fees included.
    const o = readOpen(); const flat = o == null || Math.abs(o) < 0.005;
    if (st.last == null || st.last.src !== r.src) { st.last = r; st.base = flat ? r.v : null; st.wasOpen = !flat; return; }
    st.last = r;
    if (r.src === 0) {                                                            // a Realized P&L line only moves on a close
      if (st.base == null) { st.base = r.v; return; }
      const d = Math.round((r.v - st.base) * 100) / 100; st.base = r.v;
      if (Math.abs(d) >= 0.01 && r.v !== 0) pop(d);
      return;
    }
    if (!flat) { st.wasOpen = true; st.closeAt = null; return; }
    if (st.wasOpen) { if (!st.closeAt) st.closeAt = Date.now(); if (Date.now() - st.closeAt < 1200) return; }  // let the balance settle after the close
    if (st.wasOpen && st.base != null) { const d = Math.round((r.v - st.base) * 100) / 100; if (Math.abs(d) >= 0.01) pop(d); }
    st.wasOpen = false; st.closeAt = null; st.base = r.v;
  };
  st.timer = setInterval(tick, 250); tick();
  window.__scPnlPop = pop; // for a manual test from the console: __scPnlPop(425) / __scPnlPop(-180)
  window.__scPnlStop = () => { st.stopped = true; clearInterval(st.timer); window.removeEventListener("pointerdown", unlock, true); window.removeEventListener("keydown", unlock, true); const w = document.getElementById("sc-pnlpop"); if (w) w.remove(); const b = document.getElementById("sc-pnlbadge"); if (b) b.remove(); };
  return "pnlpop on";
}
