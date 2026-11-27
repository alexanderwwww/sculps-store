// tri (build 1) — a liquid-glass isosceles triangle over any page. Clear inside, glass rim.
// Drag the rim to move it; corner dot = size, top dot = height (apex angle), ring above = rotate (Shift: 15° steps).
// Draw mode: drag inside to draw lines; each line shows its angle on screen. Toolbar: draw, undo, clear, flip, 0°, close.
(() => {
  const BUILD = 1;
  const ID = "__tri_host";
  const old = document.getElementById(ID);
  if (old) { old.__triSave && old.__triSave(); old.remove(); return; }   // toolbar press again = hide

  const KEY = "tri:" + location.host;
  const S = { x: Math.round(innerWidth / 2 - 160), y: Math.round(innerHeight / 2 - 150), w: 320, h: 280, rot: 0, fx: 1, fy: 1, lines: [], draw: false };
  const RIM = 11;              // glass rim thickness in px
  const NS = "http://www.w3.org/2000/svg";

  const host = document.createElement("div");
  host.id = ID;
  host.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:2147483646;";
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
<style>
  :host{all:initial}
  .box{position:fixed;left:0;top:0;transform-origin:50% 50%;pointer-events:none}
  .rim{position:absolute;inset:0;pointer-events:none;
       -webkit-backdrop-filter:blur(24px) saturate(1.7);backdrop-filter:blur(24px) saturate(1.7);
       background:rgba(255,255,255,.06)}
  svg{position:absolute;left:0;top:0;overflow:visible}
  .hit{fill:transparent;pointer-events:visibleFill;cursor:move}
  .draw .hit-in{pointer-events:visibleFill;cursor:crosshair}
  .hit-in{fill:transparent;pointer-events:none}
  .h{pointer-events:all;fill:rgba(255,255,255,.92);stroke:rgba(20,40,80,.55);stroke-width:1.2;opacity:0;transition:opacity .15s}
  .box:hover .h,.box.act .h{opacity:1}
  .stem{pointer-events:none;opacity:0;transition:opacity .15s}.box:hover .stem,.box.act .stem{opacity:1}
  .h.r{cursor:grab}.h.s{cursor:nwse-resize}.h.a{cursor:ns-resize}
  .ln{stroke:#0a84ff;stroke-width:2;stroke-linecap:round;fill:none}
  .ln.live{stroke-dasharray:6 5}
  .bar{position:fixed;display:flex;gap:4px;align-items:center;pointer-events:auto;padding:5px 7px;border-radius:999px;
       font:600 11px/1 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",system-ui,sans-serif;color:#0b1a2e;
       -webkit-backdrop-filter:blur(24px) saturate(1.7);backdrop-filter:blur(24px) saturate(1.7);background:rgba(255,255,255,.55);
       box-shadow:inset 0 1.6px 0 rgba(255,255,255,.35),inset 0 -8px 12px -8px rgba(0,0,0,.16),0 4px 24px rgba(0,0,0,.12);
       user-select:none;white-space:nowrap}
  .bar button{all:unset;cursor:pointer;padding:5px 8px;border-radius:999px;font-size:12px}
  .bar button:hover{background:rgba(255,255,255,.7)}
  .bar button.on{background:#0a84ff;color:#fff}
  .bar .rd{padding:0 6px;opacity:.75;font-variant-numeric:tabular-nums}
  .tag{position:fixed;pointer-events:none;transform:translate(-50%,-140%);padding:3px 7px;border-radius:999px;
       font:700 11px/1 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",system-ui,sans-serif;color:#fff;background:rgba(10,132,255,.92);
       box-shadow:0 2px 8px rgba(0,0,0,.18);font-variant-numeric:tabular-nums}
</style>
<div class="box"><div class="rim"></div><svg></svg></div>
<div class="bar">
  <button data-k="draw" title="Draw lines inside (D)">✎ Lines</button>
  <button data-k="undo" title="Undo last line">↶</button>
  <button data-k="clear" title="Clear lines">⌫</button>
  <button data-k="fx" title="Flip left/right">⇋</button>
  <button data-k="fy" title="Flip upside down">⇵</button>
  <button data-k="zero" title="Rotation back to 0°">0°</button>
  <span class="rd"></span>
  <button data-k="close" title="Hide (toolbar button again shows it)">✕</button>
</div>
<div class="tags"></div>`;
  const box = root.querySelector(".box"), rim = root.querySelector(".rim"), svg = root.querySelector("svg");
  const bar = root.querySelector(".bar"), rd = root.querySelector(".rd"), tags = root.querySelector(".tags");

  const el = (n, a = {}, p = svg) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); p && p.appendChild(e); return e; };
  const defs = el("defs");
  defs.innerHTML = `
    <linearGradient id="lit" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".55" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity=".12"/></linearGradient>
    <linearGradient id="spec" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <filter id="sh" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="8"/></filter>
    <clipPath id="clipT"><polygon class="cT"/></clipPath>`;
  const shadow = el("polygon", { fill: "none", stroke: "rgba(0,0,0,.12)", "stroke-width": 10, filter: "url(#sh)", transform: "translate(0,4)" });
  const hair = el("polygon", { fill: "none", stroke: "rgba(0,0,0,.22)", "stroke-width": 0.8 });             // hairline so the edge reads on white charts
  const outer = el("polygon", { fill: "none", stroke: "url(#lit)", "stroke-width": 1.6 });              // rim light, brightest at the top
  const inner = el("polygon", { fill: "none", stroke: "rgba(0,0,0,.16)", "stroke-width": 1.2 });         // inner edge: thickness
  const spec = el("polygon", { fill: "url(#spec)", opacity: .55, "pointer-events": "none" });           // a soft sheen on the rim only
  const lineG = el("g", { "clip-path": "url(#clipT)" });
  const live = el("line", { class: "ln live" }, null);
  const hitRing = el("path", { class: "hit", "fill-rule": "evenodd" });
  const hitIn = el("polygon", { class: "hit-in" });
  const hR = el("circle", { class: "h r", r: 7 }), hS = el("circle", { class: "h s", r: 7 }), hA = el("circle", { class: "h a", r: 6 });
  const stem = el("line", { stroke: "rgba(255,255,255,.8)", "stroke-width": 1.2, class: "stem" });

  // geometry --------------------------------------------------------------------------------------------------------
  const tri = () => [[S.w / 2, 0], [S.w, S.h], [0, S.h]];
  function innerTri() {                                    // the outer triangle shrunk toward its incenter by RIM px
    const [A, B, C] = tri(), a = Math.hypot(B[0] - C[0], B[1] - C[1]), b = Math.hypot(A[0] - C[0], A[1] - C[1]), c = Math.hypot(A[0] - B[0], A[1] - B[1]);
    const p = a + b + c, I = [(a * A[0] + b * B[0] + c * C[0]) / p, (a * A[1] + b * B[1] + c * C[1]) / p];
    const area = Math.abs((B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])) / 2, r = 2 * area / p;
    const k = Math.max(0.05, (r - RIM) / r);
    return [A, B, C].map(([x, y]) => [I[0] + (x - I[0]) * k, I[1] + (y - I[1]) * k]);
  }
  const pts = (P) => P.map((q) => q.map((v) => v.toFixed(2)).join(",")).join(" ");
  const pathOf = (P) => "M" + P.map((q) => q.join(",")).join("L") + "Z";
  const apexDeg = () => 2 * Math.atan2(S.w / 2, S.h) * 180 / Math.PI;
  const toLocal = (e) => { const m = svg.getScreenCTM().inverse(), p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m); return [p.x, p.y]; };
  const toScreen = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM());

  function render() {
    const T = tri(), I = innerTri();
    box.style.width = S.w + "px"; box.style.height = S.h + "px";
    box.style.transform = `translate(${S.x}px,${S.y}px) rotate(${S.rot}deg) scale(${S.fx},${S.fy})`;
    box.classList.toggle("draw", S.draw);
    svg.setAttribute("width", S.w); svg.setAttribute("height", S.h);
    rim.style.clipPath = `path(evenodd,"${pathOf(T)} ${pathOf(I)}")`;
    [shadow, hair, outer].forEach((p) => p.setAttribute("points", pts(T)));
    inner.setAttribute("points", pts(I));
    spec.setAttribute("points", pts(T)); spec.style.clipPath = `path(evenodd,"${pathOf(T)} ${pathOf(I)}")`;
    root.querySelector(".cT").setAttribute("points", pts(T));
    hitRing.setAttribute("d", pathOf(T) + " " + pathOf(I));
    hitIn.setAttribute("points", pts(I));
    hR.setAttribute("cx", S.w / 2); hR.setAttribute("cy", -30);
    stem.setAttribute("x1", S.w / 2); stem.setAttribute("y1", -23); stem.setAttribute("x2", S.w / 2); stem.setAttribute("y2", 0);
    hA.setAttribute("cx", S.w / 2); hA.setAttribute("cy", 0);
    hS.setAttribute("cx", S.w); hS.setAttribute("cy", S.h);
    lineG.replaceChildren(...S.lines.map((L) => el("line", { class: "ln", x1: L[0] * S.w, y1: L[1] * S.h, x2: L[2] * S.w, y2: L[3] * S.h }, null)));
    if (live.isConnected) lineG.appendChild(live);
    // upright tags with each line's angle on screen (chart angle: 0° flat, + rising, - falling)
    tags.replaceChildren();
    const all = S.lines.map((L) => [L[0] * S.w, L[1] * S.h, L[2] * S.w, L[3] * S.h]);
    if (live.isConnected) all.push(["x1", "y1", "x2", "y2"].map((k) => +live.getAttribute(k)));
    for (const [x1, y1, x2, y2] of all) {
      const a = toScreen(x1, y1), b = toScreen(x2, y2);
      let deg = Math.atan2(-(b.y - a.y), b.x - a.x) * 180 / Math.PI;
      if (deg > 90) deg -= 180; if (deg <= -90) deg += 180;
      const t = document.createElement("div"); t.className = "tag";
      t.textContent = (deg >= 0 ? "↗ " : "↘ ") + Math.abs(deg).toFixed(1) + "°";
      t.style.left = a.x + (b.x - a.x) * 0.8 + "px"; t.style.top = a.y + (b.y - a.y) * 0.8 + "px";  // near the end, so crossing lines do not stack
      tags.appendChild(t);
    }
    const ap = apexDeg(), rot = ((S.rot % 360) + 540) % 360 - 180;
    rd.textContent = `rot ${rot.toFixed(1)}° · apex ${ap.toFixed(1)}° · base ${((180 - ap) / 2).toFixed(1)}° · b${BUILD}`;
    root.querySelector('[data-k="draw"]').classList.toggle("on", S.draw);
    // toolbar sits above the triangle's screen box, never rotated
    const r = box.getBoundingClientRect();
    const bw = bar.offsetWidth || 420;
    bar.style.left = Math.max(8, Math.min(innerWidth - bw - 8, r.left + r.width / 2 - bw / 2)) + "px";
    bar.style.top = Math.max(8, r.top - 62) + "px";
  }

  // pointer handling -------------------------------------------------------------------------------------------------
  let drag = null;
  const start = (kind) => (e) => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    box.classList.add("act");
    const r = box.getBoundingClientRect(), c = [r.left + r.width / 2, r.top + r.height / 2];
    drag = { kind, sx: e.clientX, sy: e.clientY, x: S.x, y: S.y, rot: S.rot, a0: Math.atan2(e.clientY - c[1], e.clientX - c[0]), c };
    if (kind === "line") { const p = toLocal(e); drag.p = p; for (const k of ["x1", "x2"]) live.setAttribute(k, p[0]); for (const k of ["y1", "y2"]) live.setAttribute(k, p[1]); lineG.appendChild(live); }
    e.target.setPointerCapture?.(e.pointerId);
  };
  hitRing.addEventListener("pointerdown", start("move"));
  hitIn.addEventListener("pointerdown", start("line"));
  hR.addEventListener("pointerdown", start("rot"));
  hS.addEventListener("pointerdown", start("size"));
  hA.addEventListener("pointerdown", start("apex"));
  addEventListener("pointermove", (e) => {
    if (!drag) return;
    const d = drag;
    if (d.kind === "move") { S.x = d.x + e.clientX - d.sx; S.y = d.y + e.clientY - d.sy; }
    else if (d.kind === "rot") {
      let r = d.rot + (Math.atan2(e.clientY - d.c[1], e.clientX - d.c[0]) - d.a0) * 180 / Math.PI;
      if (e.shiftKey) r = Math.round(r / 15) * 15;
      S.rot = r;
    } else if (d.kind === "size" || d.kind === "apex") {
      const [lx, ly] = toLocal(e), cx = S.w / 2, cy = S.h / 2;     // keep the center where it is
      const nw = d.kind === "size" ? Math.max(40, 2 * Math.abs(lx - cx)) : S.w, nh = Math.max(40, 2 * Math.abs(ly - cy));
      S.x += (S.w - nw) / 2; S.y += (S.h - nh) / 2; S.w = nw; S.h = nh;
    } else if (d.kind === "line") {
      let [x, y] = toLocal(e);
      if (e.shiftKey) {                                            // snap the line to 15° on screen
        const a = toScreen(...d.p), b = toScreen(x, y), len = Math.hypot(b.x - a.x, b.y - a.y);
        const ang = Math.round(Math.atan2(b.y - a.y, b.x - a.x) / (Math.PI / 12)) * (Math.PI / 12);
        const s = new DOMPoint(a.x + len * Math.cos(ang), a.y + len * Math.sin(ang)).matrixTransform(svg.getScreenCTM().inverse());
        x = s.x; y = s.y;
      }
      live.setAttribute("x2", x); live.setAttribute("y2", y);
    }
    render();
  }, true);
  addEventListener("pointerup", () => {
    if (!drag) return;
    if (drag.kind === "line") {
      const L = ["x1", "y1", "x2", "y2"].map((k) => +live.getAttribute(k));
      live.remove();
      if (Math.hypot(L[2] - L[0], L[3] - L[1]) > 6) S.lines.push([L[0] / S.w, L[1] / S.h, L[2] / S.w, L[3] / S.h]);
    }
    drag = null; box.classList.remove("act"); render(); save();
  }, true);

  bar.addEventListener("pointerdown", (e) => e.stopPropagation());
  bar.addEventListener("click", (e) => {
    const k = e.target.closest("button")?.dataset.k; if (!k) return;
    if (k === "draw") S.draw = !S.draw;
    if (k === "undo") S.lines.pop();
    if (k === "clear") S.lines = [];
    if (k === "fx") S.fx *= -1;
    if (k === "fy") S.fy *= -1;
    if (k === "zero") S.rot = 0;
    if (k === "close") { save(); host.remove(); return; }
    render(); save();
  });
  let hover = false;
  box.addEventListener("pointerenter", () => (hover = true));
  box.addEventListener("pointerleave", () => (hover = false));
  addEventListener("keydown", (e) => {
    if (!host.isConnected) return;
    if (e.key === "Escape" && S.draw) { S.draw = false; render(); save(); }
    if (!hover) return;                                             // keys only while the mouse is on the triangle
    if (e.key === "[" || e.key === "]") { S.rot += (e.key === "]" ? 1 : -1) * (e.shiftKey ? 0.1 : 1); e.preventDefault(); render(); save(); }
    if (e.key.toLowerCase() === "d") { S.draw = !S.draw; e.preventDefault(); render(); save(); }
  }, true);
  addEventListener("resize", () => render());

  // remember it per site -----------------------------------------------------------------------------------------------
  function save() { try { chrome.storage?.local.set({ [KEY]: { ...S, draw: false } }); } catch {} }
  host.__triSave = save;
  (document.body || document.documentElement).appendChild(host);
  try {
    chrome.storage.local.get(KEY, (o) => { if (o && o[KEY]) Object.assign(S, o[KEY]); S.x = Math.min(Math.max(S.x, -S.w / 2), innerWidth - S.w / 2); S.y = Math.min(Math.max(S.y, 0), innerHeight - 40); render(); });
  } catch { render(); }
  render();
})();
