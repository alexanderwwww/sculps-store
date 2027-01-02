/* lens on the page: the liquid-glass square. Clear in the middle (his candles stay sharp under it), a thick frosted rim that bends the
   chart at its edge, a lit specular border. Drag it by the rim, resize it from any corner, close with ✕ or Esc. The reading and drawing
   happen in a sandboxed page inside it (panel.html) that sees no clicks: the chart under the glass keeps working. */
(() => {
  if (window.__lensShell) return; window.__lensShell = true;
  let host = null, frame = null, memBuf = null, pending = null, rect = null, pane = null, timer = 0, fullTimer = 0, lastBar = null, busy = false;
  const SPRING = "cubic-bezier(.22,1,.36,1)", R = 28, EDGE = 16, MINW = 180, MINH = 140;
  const css = `
    #lens-root{position:fixed;z-index:2147483646;pointer-events:none;border-radius:${R}px;transition:opacity .45s ${SPRING},transform .55s ${SPRING};opacity:0;transform:scale(.96)}
    #lens-root.on{opacity:1;transform:none}
    #lens-root .lg{position:absolute;inset:0;border-radius:inherit;overflow:hidden;pointer-events:none;
      box-shadow:0 0 0 .5px rgba(0,0,0,.22),0 6px 28px rgba(0,0,0,.16),0 1px 3px rgba(0,0,0,.10),inset 0 -12px 24px -12px rgba(0,0,0,.16)}
    #lens-root .rim{position:absolute;inset:0;border-radius:inherit;background:linear-gradient(180deg,rgba(255,255,255,.52) 0,rgba(255,255,255,0) 6%,rgba(255,255,255,0) 94%,rgba(255,255,255,.30) 100%);mix-blend-mode:screen}
    #lens-root .ring{position:absolute;inset:0;border-radius:inherit;padding:1.5px;background:linear-gradient(150deg,rgba(255,255,255,.95),rgba(255,255,255,.35) 25%,rgba(255,255,255,.10) 55%,rgba(255,255,255,.6));
      -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;filter:drop-shadow(0 0 .6px rgba(0,0,0,.45))}
    #lens-root .spec{position:absolute;inset:0;border-radius:inherit;background:linear-gradient(45deg,transparent 0%,transparent 40%,rgba(255,255,255,.13) 50%,transparent 60%,transparent 100%);
      background-size:300% 300%;animation:lensSpec 7.5s cubic-bezier(.45,0,.55,1) infinite}
    @keyframes lensSpec{from{background-position:110% 110%}to{background-position:-10% -10%}}
    #lens-root iframe{position:absolute;inset:0;width:100%;height:100%;border:0;background:transparent;pointer-events:none;color-scheme:light;border-radius:inherit}
    #lens-root .mv{position:absolute;pointer-events:auto;cursor:grab}
    #lens-root .mv:active{cursor:grabbing}
    #lens-root .rs{position:absolute;width:26px;height:26px;pointer-events:auto;z-index:3}
    #lens-root .x{position:absolute;top:3px;right:${R - 6}px;width:22px;height:12px;border:0;padding:0;background:none;pointer-events:auto;cursor:pointer;z-index:4;
      color:rgba(255,255,255,.95);font:600 11px/12px -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",system-ui,sans-serif;text-shadow:0 0 3px rgba(0,0,0,.55)}
    #lens-root .info{position:absolute;bottom:1px;right:${R + 6}px;width:30px;height:14px;border:0;padding:0;border-radius:7px;background:rgba(255,255,255,.88);pointer-events:auto;cursor:pointer;z-index:4;
      color:#0a84ff;font:700 10px/14px -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",system-ui,sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.25)}
    #lens-root .info.on{background:#0a84ff;color:#fff}
    #lens-root .grab{position:absolute;top:5px;left:50%;width:38px;height:4px;margin-left:-19px;border-radius:2px;background:rgba(255,255,255,.85);box-shadow:0 0 0 .5px rgba(0,0,0,.25);pointer-events:none;z-index:4}`;

  function place() { if (!host || !rect) return; Object.assign(host.style, { left: rect.x + "px", top: rect.y + "px", width: rect.w + "px", height: rect.h + "px" }); }
  function post(m, t) { if (frame && frame.contentWindow) frame.contentWindow.postMessage({ ...m, lens: true }, "*", t || []); }
  const rpc = (method, args) => chrome.runtime.sendMessage({ type: "rpc", method, args }).then(r => { if (!r || !r.ok) throw new Error(r ? r.e : "no answer"); return r.v; });

  /* where the square starts: over the last candles and the empty space right of them, centred on the last price */
  function startRect(page) {
    const tv = page.tv && !page.tv.error ? page.tv : null;
    pane = tv && tv.pane && tv.pane.width > 200 ? { ...tv.pane } : page.plot && page.plot.width > 200 ? { ...page.plot } : { left: 0, top: 0, width: innerWidth, height: innerHeight };
    const P = pane, w = Math.max(300, Math.min(760, P.width * 0.5)), h = Math.max(220, Math.min(560, P.height * 0.7));
    let lx = null;
    if (tv && Array.isArray(tv.times) && tv.barSpacing > 0) { const i = tv.times.findIndex(r => r[1] === tv.lastBar); if (i >= 0) lx = P.left + (tv.times[i][0] + (tv.times[i + 1] ? tv.times[i + 1][0] : tv.times[i][0] + tv.barSpacing)) / 2; }
    // the last candle at 55% of the glass: its right 45% is the empty chart where the path goes
    const x = lx != null ? lx + (tv.barSpacing || 0) - w * 0.55 : P.left + P.width - w - 8;
    let cy = P.top + P.height / 2; if (tv && tv.price && tv.lastClose > 0) cy = P.top + (tv.price.to - tv.lastClose) / (tv.price.to - tv.price.from) * P.height;
    return clampRect({ x, y: cy - h / 2, w, h });
  }
  function clampRect(r) {
    const P = pane || { left: 0, top: 0, width: innerWidth, height: innerHeight }, L = Math.max(4, P.left + 2), T = Math.max(4, P.top + 2), Rr = Math.min(innerWidth - 4, P.left + P.width - 2), B = Math.min(innerHeight - 4, P.top + P.height - 2);
    const w = Math.max(MINW, Math.min(r.w, Rr - L)), h = Math.max(MINH, Math.min(r.h, B - T));
    return { x: Math.max(L, Math.min(r.x, Rr - w)), y: Math.max(T, Math.min(r.y, B - h)), w, h };
  }
  async function mem() {
    if (memBuf) return memBuf;
    const [bin, meta] = await Promise.all([fetch(chrome.runtime.getURL("memory/mem.bin")).then(r => r.arrayBuffer()), fetch(chrome.runtime.getURL("memory/mem.json")).then(r => r.json())]);
    memBuf = { bin, meta }; return memBuf;
  }
  function close() {
    clearInterval(timer); clearInterval(fullTimer); timer = fullTimer = 0;
    if (!host) return; const h = host; host = frame = null; h.classList.remove("on"); setTimeout(() => h.remove(), 450);
  }
  function handles() {
    const add = (cls, style, kind, cursor) => { const e = document.createElement("div"); e.className = cls; e.style.cssText = style + (cursor ? `;cursor:${cursor}` : ""); e.dataset.k = kind; host.appendChild(e); return e; };
    // the rim moves it (top, bottom, left, right bands); the four corners resize it
    add("mv", `left:${R}px;right:${R}px;top:0;height:${EDGE}px`, "move"); add("mv", `left:${R}px;right:${R}px;bottom:0;height:${EDGE}px`, "move");
    add("mv", `top:${R}px;bottom:${R}px;left:0;width:${EDGE}px`, "move"); add("mv", `top:${R}px;bottom:${R}px;right:0;width:${EDGE}px`, "move");
    add("rs", "left:0;top:0", "nw", "nwse-resize"); add("rs", "right:0;top:0", "ne", "nesw-resize"); add("rs", "left:0;bottom:0", "sw", "nesw-resize"); add("rs", "right:0;bottom:0", "se", "nwse-resize");
    const g = document.createElement("div"); g.className = "grab"; host.appendChild(g);
    const x = document.createElement("button"); x.className = "x"; x.textContent = "✕"; x.title = "Close lens (Esc)"; x.onclick = e => { e.stopPropagation(); close(); }; host.appendChild(x);
    // ⓘ on the bottom rim: hover shows the details (why, the measured numbers, the whales), a click keeps them open
    const info = document.createElement("button"); info.className = "info"; info.textContent = "ⓘ"; info.title = "Details: why, the measured numbers, the whales"; host.appendChild(info);
    let pinned = false; const show = on => post({ type: "details", on });
    info.addEventListener("pointerenter", () => show(true)); info.addEventListener("pointerleave", () => { if (!pinned) show(false); });
    info.onclick = e => { e.stopPropagation(); pinned = !pinned; info.classList.toggle("on", pinned); show(pinned); };
    let drag = null;
    host.addEventListener("pointerdown", e => {
      const k = e.target && e.target.dataset && e.target.dataset.k; if (!k) return;
      e.preventDefault(); e.target.setPointerCapture(e.pointerId); drag = { k, x: e.clientX, y: e.clientY, r: { ...rect }, el: e.target };
      host.dataset.moving = "1"; post({ type: "moving", on: true });
    });
    host.addEventListener("pointermove", e => {
      if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y, r = { ...drag.r };
      if (drag.k === "move") { r.x += dx; r.y += dy; }
      else { if (/w/.test(drag.k)) { r.x += dx; r.w -= dx; } if (/e/.test(drag.k)) r.w += dx; if (/n/.test(drag.k)) { r.y += dy; r.h -= dy; } if (/s/.test(drag.k)) r.h += dy;
        if (r.w < MINW) { if (/w/.test(drag.k)) r.x -= MINW - r.w; r.w = MINW; } if (r.h < MINH) { if (/n/.test(drag.k)) r.y -= MINH - r.h; r.h = MINH; } }
      rect = clampRect(r); place(); post({ type: "rect", rect, live: true });
    });
    const end = e => { if (!drag) return; try { drag.el.releasePointerCapture(e.pointerId); } catch (_) {} drag = null; delete host.dataset.moving; rect = clampRect(rect); place();
      post({ type: "rect", rect }); post({ type: "moving", on: false }); refresh(false); };
    host.addEventListener("pointerup", end); host.addEventListener("pointercancel", end);
  }
  /* keep the drawing on his candles: the chart's geometry every 2.5 s (scroll, zoom, a new candle); a full read when a candle closes */
  async function refresh(lite) {
    if (!host || busy || document.hidden) return; busy = true;
    try { const page = await rpc("page", { lite }); if (!host) return;
      const lb = page.tv && page.tv.lastBar;
      if (lite && lb && lastBar && lb !== lastBar) { lastBar = lb; busy = false; return refresh(false); }
      if (lb) lastBar = lb;
      if (page.tv && page.tv.pane && page.tv.pane.width > 200) { pane = { ...page.tv.pane }; const c = clampRect(rect); if (c.x !== rect.x || c.y !== rect.y || c.w !== rect.w || c.h !== rect.h) { rect = c; place(); } }
      post({ type: lite ? "geom" : "page", page, rect });
    } catch (_) {} finally { busy = false; }
  }
  function open(msg) {
    if (host) { host.remove(); host = frame = null; }
    if (!document.getElementById("lens-style")) { const s = document.createElement("style"); s.id = "lens-style"; s.textContent = css; document.documentElement.appendChild(s); }
    rect = startRect(msg.page); lastBar = msg.page.tv && msg.page.tv.lastBar || null;
    host = document.createElement("div"); host.id = "lens-root";
    const lg = document.createElement("div"); lg.className = "lg";
    for (const c of ["rim", "ring", "spec"]) { const e = document.createElement("div"); e.className = c; lg.appendChild(e); }
    frame = document.createElement("iframe"); frame.src = chrome.runtime.getURL("panel.html"); frame.allowTransparency = true;
    host.append(lg, frame); handles(); place(); document.documentElement.appendChild(host);
    pending = { ...msg, rect };
    requestAnimationFrame(() => requestAnimationFrame(() => { if (host) host.classList.add("on"); }));
    clearInterval(timer); clearInterval(fullTimer);
    timer = setInterval(() => refresh(true), 2500); fullTimer = setInterval(() => refresh(false), 60e3);
  }
  addEventListener("resize", () => { if (host) { rect = clampRect(rect); place(); post({ type: "rect", rect }); } });
  window.addEventListener("message", async e => {
    if (!frame || e.source !== frame.contentWindow || !e.data || !e.data.lens) return;
    const d = e.data;
    if (d.type === "ready" && pending) {
      const m = await mem().catch(() => null), copy = m ? { bin: m.bin.slice(0), meta: m.meta } : null;
      post({ ...pending, type: "init", mem: copy }, copy ? [copy.bin] : []); pending = null; return;
    }
    if (d.type === "rpc") {
      if (d.method === "close") { close(); return; }
      if (d.method === "rect") { return post({ type: "rpc-reply", id: d.id, ok: true, v: rect }); }
      const res = await chrome.runtime.sendMessage({ type: "rpc", method: d.method, args: d.args }).catch(err => ({ ok: false, e: String(err) }));
      post({ ...res, type: "rpc-reply", id: d.id });
    }
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && host) close(); }, true);
  chrome.runtime.onMessage.addListener((msg, _s, reply) => {
    if (msg.type === "open") { open(msg); reply(true); return; }
    if (msg.type === "close") { close(); reply(true); }
  });
  window.__lensApi = { get rect() { return rect; }, set rect(r) { rect = clampRect(r); place(); post({ type: "rect", rect }); refresh(false); }, close, refresh };
})();
