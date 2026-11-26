/* chartread on the page: (1) the screenshot-tool selection (frozen frame, dim, crosshair, drag a rectangle),
   (2) the slide-in liquid-glass panel. The panel itself is a sandboxed extension page (panel.html). */
(() => {
  if (window.__chartreadShell) return; window.__chartreadShell = true;
  let host = null, frame = null, memBuf = null, pending = null, picker = null;
  const SPRING = "cubic-bezier(.22,1,.36,1)";
  // glass numbers from flip-ui (approved): blur 24, saturate 1.7, tint <= 6% white, top rim 1.6px at 35% white,
  // inner shadow 12px at 16% black bottom-weighted, outer shadow 24px at 12% black 4px down, specular white 13% max.
  const GLASS = `position:fixed;top:12px;right:12px;bottom:12px;width:432px;max-width:calc(100vw - 24px);z-index:2147483647;border-radius:30px;overflow:hidden;
    background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.03));backdrop-filter:blur(24px) saturate(1.7);-webkit-backdrop-filter:blur(24px) saturate(1.7);
    box-shadow:inset 0 1.6px 0 rgba(255,255,255,.35),inset 0 -1px 0 rgba(255,255,255,.30),inset 0 -12px 24px -12px rgba(0,0,0,.16),0 4px 24px rgba(0,0,0,.12),0 30px 80px rgba(0,0,0,.16);
    border:1px solid rgba(255,255,255,.28);transform:translateX(calc(100% + 40px)) scale(.98);transition:transform .7s ${SPRING};color-scheme:light`;

  /* refraction at the rim: the page behind the glass bends at its edge like a thick lens. Chromium's backdrop-filter cannot take an
     SVG displacement (tried 26 Nov: it blurred the panel's own content), so the lens is drawn from the frame captured at the press:
     that frame, placed exactly under the panel, displaced along the edge normal by an SVG filter and shown only in a 22px edge band
     (squared ease, strongest at the rim). The middle stays the live native blur. Red/blue displaced a little more/less: a faint prism. */
  function refract(el, shot) {
    if (!shot) return;
    try {
      const W = Math.min(432, innerWidth - 24), H = innerHeight - 24, R = 30, B = 22;
      const map = document.createElement("canvas"), mask = document.createElement("canvas"); map.width = mask.width = W; map.height = mask.height = H;
      const g = map.getContext("2d"), gm = mask.getContext("2d"), im = g.createImageData(W, H), mm = gm.createImageData(W, H), d = im.data, md = mm.data;
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const qx = Math.max(R - x, 0, x - (W - 1 - R)), qy = Math.max(R - y, 0, y - (H - 1 - R));
        let dist, nx, ny;
        if (qx > 0 && qy > 0) { const l = Math.hypot(qx, qy); dist = R - l; nx = (x < R ? -1 : 1) * qx / l; ny = (y < R ? -1 : 1) * qy / l; }
        else { const dl = x, dr = W - 1 - x, dt = y, db = H - 1 - y, m = Math.min(dl, dr, dt, db); dist = m; nx = m === dl ? -1 : m === dr ? 1 : 0; ny = nx ? 0 : m === dt ? -1 : 1; }
        const k = (y * W + x) * 4, f = dist < B ? (1 - Math.max(0, dist) / B) ** 2 : 0;
        d[k] = 128 - nx * f * 127; d[k + 1] = 128 - ny * f * 127; d[k + 2] = 128; d[k + 3] = 255;
        md[k] = md[k + 1] = md[k + 2] = 0; md[k + 3] = dist < 0 ? 0 : Math.round(255 * Math.min(1, f * 1.6));
      }
      g.putImageData(im, 0, 0); gm.putImageData(mm, 0, 0);
      const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
      svg.setAttribute("width", "0"); svg.setAttribute("height", "0"); svg.style.cssText = "position:absolute;width:0;height:0";
      svg.innerHTML = `<filter id="chartread-lens" x="0" y="0" width="${W}" height="${H}" filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
        <feImage href="${map.toDataURL()}" x="0" y="0" width="${W}" height="${H}" preserveAspectRatio="none" result="map"/>
        <feDisplacementMap in="SourceGraphic" in2="map" scale="40" xChannelSelector="R" yChannelSelector="G" result="r"/>
        <feDisplacementMap in="SourceGraphic" in2="map" scale="34" xChannelSelector="R" yChannelSelector="G" result="g"/>
        <feDisplacementMap in="SourceGraphic" in2="map" scale="28" xChannelSelector="R" yChannelSelector="G" result="b"/>
        <feColorMatrix in="r" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="rr"/>
        <feColorMatrix in="g" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="gg"/>
        <feColorMatrix in="b" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="bb"/>
        <feBlend in="rr" in2="gg" mode="screen" result="rg"/><feBlend in="rg" in2="bb" mode="screen" result="lens"/><feGaussianBlur in="lens" stdDeviation="1.2"/></filter>`;
      const lens = document.createElement("div");
      lens.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px;pointer-events:none;z-index:0;overflow:hidden;filter:url(#chartread-lens) saturate(1.5) brightness(1.06);-webkit-mask:url(${mask.toDataURL()}) 0 0/100% 100%;mask:url(${mask.toDataURL()}) 0 0/100% 100%`;
      const img = document.createElement("img"); img.src = shot;
      img.style.cssText = `position:absolute;left:${-(innerWidth - 12 - W)}px;top:-12px;width:${innerWidth}px;height:${innerHeight}px;max-width:none`;
      lens.appendChild(img); el.append(svg, lens);
    } catch (_) { /* plain frosted glass */ }
  }

  async function mem() {
    if (memBuf) return memBuf;
    const [bin, meta] = await Promise.all([fetch(chrome.runtime.getURL("memory/mem.bin")).then(r => r.arrayBuffer()), fetch(chrome.runtime.getURL("memory/mem.json")).then(r => r.json())]);
    memBuf = { bin, meta }; return memBuf;
  }
  function close() {
    if (!host) return; const h = host; host = frame = null;
    h.style.transform = "translateX(calc(100% + 40px)) scale(.98)"; setTimeout(() => h.remove(), 700);
  }
  function open(msg) {
    if (host) { host.remove(); host = frame = null; }
    host = document.createElement("div"); host.id = "chartread-panel"; host.style.cssText = GLASS;
    // specular: one slow diagonal sweep of light when the glass arrives, then it rests (a looping sheen reads as a loading bar)
    const spec = document.createElement("div");
    spec.style.cssText = "position:absolute;inset:0;pointer-events:none;border-radius:inherit;z-index:2;background:linear-gradient(135deg,transparent 0%,transparent 38%,rgba(255,255,255,.13) 50%,transparent 62%,transparent 100%);background-size:300% 300%;background-position:100% 100%;transition:background-position 2.6s cubic-bezier(.45,0,.55,1)";
    const rim = document.createElement("div");   // the light edge: bright top, cool bottom, nothing across the middle
    rim.style.cssText = "position:absolute;inset:0;pointer-events:none;border-radius:inherit;z-index:2;background:linear-gradient(180deg,rgba(255,255,255,.52) 0,rgba(255,255,255,0) 6%,rgba(255,255,255,0) 94%,rgba(255,255,255,.30) 100%);mix-blend-mode:soft-light";
    const ring = document.createElement("div");   // the specular edge: a 1.5px lit border, brightest top-left, cooler bottom-right
    ring.style.cssText = "position:absolute;inset:0;pointer-events:none;border-radius:inherit;z-index:3;padding:1.5px;background:linear-gradient(150deg,rgba(255,255,255,.85),rgba(255,255,255,.18) 30%,rgba(255,255,255,.06) 60%,rgba(255,255,255,.45));-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude";
    refract(host, msg.full);
    frame = document.createElement("iframe"); frame.src = chrome.runtime.getURL("panel.html"); frame.allowTransparency = true;
    frame.style.cssText = "position:relative;z-index:1;border:0;width:100%;height:100%;background:transparent;color-scheme:light;display:block";
    host.append(frame, rim, ring, spec); document.documentElement.appendChild(host);
    pending = msg;
    requestAnimationFrame(() => requestAnimationFrame(() => { host.style.transform = "none"; spec.style.backgroundPosition = "0% 0%"; }));
  }

  /* the screenshot tool: the captured frame is frozen on screen, dimmed, and he drags the part he wants */
  function select(msg) {
    if (picker) picker.remove();
    const vw = innerWidth, vh = innerHeight;
    picker = document.createElement("div"); picker.id = "chartread-select";
    const sr = picker.attachShadow({ mode: "open" });
    sr.innerHTML = `<style>
      :host{all:initial}
      .root{position:fixed;inset:0;z-index:2147483647;cursor:crosshair;user-select:none;-webkit-user-select:none;font:13px -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif}
      .bg{position:absolute;inset:0;width:100%;height:100%;object-fit:fill}
      .dim{position:absolute;inset:0;background:rgba(0,0,0,.38);transition:opacity .25s}
      .box{position:absolute;display:none;border:1.5px solid rgba(255,255,255,.95);border-radius:6px;box-shadow:0 0 0 9999px rgba(0,0,0,.38),0 0 0 .5px rgba(0,0,0,.3),0 8px 30px rgba(0,0,0,.25)}
      .size{position:absolute;right:0;bottom:-28px;background:rgba(28,28,30,.72);backdrop-filter:blur(12px);color:#fff;font-size:11px;padding:3px 8px;border-radius:7px;white-space:nowrap}
      .hint{position:absolute;left:50%;top:22px;transform:translateX(-50%);display:flex;gap:14px;align-items:center;padding:10px 18px;border-radius:999px;color:#fff;
        background:rgba(28,28,30,.55);backdrop-filter:blur(24px) saturate(1.7);-webkit-backdrop-filter:blur(24px) saturate(1.7);box-shadow:inset 0 1px 0 rgba(255,255,255,.25),0 8px 30px rgba(0,0,0,.3);
        animation:drop .55s cubic-bezier(.22,1,.36,1) both;white-space:nowrap}
      .hint b{font-weight:600}.hint span{opacity:.75}.key{display:inline-block;border:1px solid rgba(255,255,255,.4);border-radius:5px;padding:0 5px;font-size:11px;margin:0 2px}
      .xh,.yh{position:absolute;background:rgba(255,255,255,.55);pointer-events:none}.xh{height:1px;left:0;right:0}.yh{width:1px;top:0;bottom:0}
      @keyframes drop{from{opacity:0;transform:translate(-50%,-14px)}to{opacity:1;transform:translate(-50%,0)}}
    </style><div class="root"><img class="bg" src="${msg.shot}"><div class="dim"></div><div class="xh"></div><div class="yh"></div><div class="box"><div class="size"></div></div>
      <div class="hint"><b>Drag over the chart</b><span>click or <span class="key">Enter</span> = whole screen</span><span><span class="key">Esc</span> to cancel</span></div></div>`;
    document.documentElement.appendChild(picker);
    const root = sr.querySelector(".root"), box = sr.querySelector(".box"), dim = sr.querySelector(".dim"), size = sr.querySelector(".size"), xh = sr.querySelector(".xh"), yh = sr.querySelector(".yh");
    let start = null, rect = null;
    const done = r => { cleanup(); finish(msg, r || { x: 0, y: 0, w: vw, h: vh, whole: true }, vw, vh); };
    const cancel = () => cleanup();
    function cleanup() { removeEventListener("keydown", onKey, true); if (picker) picker.remove(); picker = null; }
    function onKey(e) { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cancel(); } else if (e.key === "Enter") { e.preventDefault(); done(null); } }
    addEventListener("keydown", onKey, true);
    root.addEventListener("mousemove", e => {
      xh.style.top = e.clientY + "px"; yh.style.left = e.clientX + "px";
      if (!start) return;
      const x = Math.min(start.x, e.clientX), y = Math.min(start.y, e.clientY), w = Math.abs(e.clientX - start.x), h = Math.abs(e.clientY - start.y);
      rect = { x, y, w, h }; Object.assign(box.style, { display: "block", left: x + "px", top: y + "px", width: w + "px", height: h + "px" }); dim.style.opacity = "0";
      size.textContent = `${Math.round(w)} × ${Math.round(h)}`;
    });
    root.addEventListener("mousedown", e => { if (e.button === 0) { start = { x: e.clientX, y: e.clientY }; rect = null; xh.style.display = yh.style.display = "none"; } });
    root.addEventListener("mouseup", () => { if (!start) return; start = null; done(rect && rect.w >= 24 && rect.h >= 24 ? rect : null); });
  }

  async function finish(msg, r, vw, vh) {
    let crop = msg.shot;
    try {
      const img = new Image(); img.src = msg.shot; await img.decode();
      const sx = img.naturalWidth / vw, sy = img.naturalHeight / vh;      // device pixels per CSS pixel (devicePixelRatio, zoom)
      if (!r.whole) {
        const c = document.createElement("canvas"); c.width = Math.round(r.w * sx); c.height = Math.round(r.h * sy);
        c.getContext("2d").drawImage(img, Math.round(r.x * sx), Math.round(r.y * sy), c.width, c.height, 0, 0, c.width, c.height);
        crop = c.toDataURL("image/jpeg", 0.9);
      }
    } catch (e) { /* keep the whole frame */ }
    open({ ...msg, shot: crop, full: msg.shot, sel: { ...r, vw, vh } });   // the whole frame too: the panel reads the candles off it when no chart API answers
  }

  window.addEventListener("message", async e => {
    if (!frame || e.source !== frame.contentWindow || !e.data || !e.data.chartread) return;
    const d = e.data;
    if (d.type === "ready" && pending) {
      const m = await mem().catch(() => null);
      const copy = m ? { bin: m.bin.slice(0), meta: m.meta } : null;   // the panel gets its own copy, the cache stays for the next read
      frame.contentWindow.postMessage({ ...pending, chartread: true, type: "init", mem: copy }, "*", copy ? [copy.bin] : []);
      pending = null; return;
    }
    if (d.type === "rpc") {
      if (d.method === "close") { close(); return; }
      const res = await chrome.runtime.sendMessage({ type: "rpc", method: d.method, args: d.args }).catch(err => ({ ok: false, e: String(err) }));
      if (frame) frame.contentWindow.postMessage({ ...res, chartread: true, type: "rpc-reply", id: d.id }, "*");
    }
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && host && !picker) close(); }, true);
  chrome.runtime.onMessage.addListener((msg, _s, reply) => {
    if (msg.type === "hide") { if (host) { host.remove(); host = frame = null; } if (picker) { picker.remove(); picker = null; } reply(true); return; }
    if (msg.type === "select") { select(msg); reply(true); return; }
    if (msg.type === "open") { open(msg); reply(true); }
  });
})();
