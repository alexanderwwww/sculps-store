// GTA money pop on TradingView the moment a position closes (Alex 15 Dec 2026: "I don't see my profit right when I close the
// order … exactly like GTA … and sound … money up with money rack appearing too, green or red lost").
// Runs in the page (served inside the page agent, tools/daytrader/src/x.mjs). Reads the account panel's Realized P&L (falls
// back to Balance when the panel shows no Realized line) four times a second; when it moves, the exact change pops in the
// middle of the screen in Pricedown, with falling cash (green on a win, red on a loss) and a ka-ching / falling-note sound.
// Read only: it never clicks or types. The account panel at the bottom of TradingView must be open for it to see the number.
export function pnlPop(X) {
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
      const A = AC(); A.resume(); const t0 = A.currentTime;
      const tone = (f, d, len, type, vol) => { const o = A.createOscillator(), g = A.createGain(); o.type = type; o.frequency.value = f; g.gain.setValueAtTime(0.0001, t0 + d); g.gain.exponentialRampToValueAtTime(vol, t0 + d + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t0 + d + len); o.connect(g).connect(A.destination); o.start(t0 + d); o.stop(t0 + d + len + 0.05); };
      if (win) {
        const b = A.createBuffer(1, A.sampleRate * 0.08, A.sampleRate), ch = b.getChannelData(0); for (let i = 0; i < ch.length; i++) ch[i] = (Math.random() * 2 - 1) * (1 - i / ch.length);
        const s = A.createBufferSource(), g = A.createGain(); s.buffer = b; g.gain.value = 0.25; s.connect(g).connect(A.destination); s.start(t0);
        tone(2093, 0.06, 0.5, "triangle", 0.3); tone(2637, 0.12, 0.6, "triangle", 0.25); tone(3136, 0.2, 0.7, "sine", 0.18);
      } else { tone(330, 0, 0.4, "sawtooth", 0.2); tone(196, 0.25, 0.6, "sawtooth", 0.2); }
    } catch (e) {}
  };
  const css = () => {
    if (document.getElementById("sc-pnlpop-css")) return;
    const s = document.createElement("style"); s.id = "sc-pnlpop-css";
    s.textContent = "#sc-pnlpop{position:fixed;z-index:2147483646;pointer-events:none;transform:translate(-50%,-100%);display:flex;flex-direction:column;align-items:center;animation:scUp 3.4s cubic-bezier(.2,.8,.3,1) forwards}" +
      "#sc-pnlpop .amt{font-family:Pricedown,Impact,sans-serif!important;font-size:64px;line-height:1;-webkit-text-stroke:3px #000;paint-order:stroke fill;text-shadow:4px 4px 0 #000;white-space:nowrap;animation:scPop .3s cubic-bezier(.2,1.7,.4,1) both}" +
      "#sc-pnlpop img{width:150px;margin-top:-6px;filter:drop-shadow(3px 5px 0 rgba(0,0,0,.55));animation:scPop .35s cubic-bezier(.2,1.7,.4,1) .08s both}" +
      "@keyframes scPop{0%{transform:scale(.2);opacity:0}100%{transform:scale(1);opacity:1}}" +
      "@keyframes scUp{0%{margin-top:0;opacity:1}75%{opacity:1}100%{margin-top:-90px;opacity:0}}";
    document.head.appendChild(s);
  };
  // where: right above the spot he just clicked to close (the close button or the position line), else above the account panel
  const where = () => {
    if (st.click && Date.now() - st.click.t < 15000) return { x: Math.min(Math.max(st.click.x, 120), innerWidth - 120), y: Math.max(st.click.y - 14, 200) };
    const r = st.labelEl && st.labelEl.getBoundingClientRect();
    return { x: innerWidth / 2, y: r && r.top > 200 ? r.top - 20 : innerHeight * 0.6 };
  };
  const pop = (d) => {
    css(); const win = d >= 0, col = win ? "#5fd35f" : "#ff4d5e";
    const old = document.getElementById("sc-pnlpop"); if (old) old.remove();
    const w = document.createElement("div"); w.id = "sc-pnlpop"; const at = where();
    w.style.left = at.x + "px"; w.style.top = at.y + "px";
    const f = (x) => Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    w.innerHTML = `<div class="amt" style="color:${col}">${win ? "+" : "\u2212"}$${f(d)}</div>` +
      (X.stack ? `<img src="${X.stack}" style="${win ? "" : "filter:hue-rotate(-75deg) saturate(2.2) brightness(.9) drop-shadow(3px 5px 0 rgba(0,0,0,.55))"}">` : "");
    (document.fullscreenElement || document.body).appendChild(w); sound(win);
    clearTimeout(st.rm); st.rm = setTimeout(() => w.remove(), 3600);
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
    if (st.last == null || st.last.src !== r.src) { st.last = r; return; }       // first read or the source changed: baseline only
    const d = Math.round((r.v - st.last.v) * 100) / 100; st.last = r;
    if (Math.abs(d) < 0.01) return;
    if (r.src === 0 && r.v === 0) return;                                        // new session reset to 0: not a trade
    pop(d);
  };
  st.timer = setInterval(tick, 250); tick();
  window.__scPnlPop = pop; // for a manual test from the console: __scPnlPop(425) / __scPnlPop(-180)
  window.__scPnlStop = () => { st.stopped = true; clearInterval(st.timer); window.removeEventListener("pointerdown", unlock, true); window.removeEventListener("keydown", unlock, true); const w = document.getElementById("sc-pnlpop"); if (w) w.remove(); const b = document.getElementById("sc-pnlbadge"); if (b) b.remove(); };
  return "pnlpop on";
}
