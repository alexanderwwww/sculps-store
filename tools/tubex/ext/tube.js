/* tube X (Alex, 26 Dec 2026): the thermal tube without the colours, drawn on Vest and Kraken charts.
   Bollinger 20/2 tube (walls + middle), Fibonacci 0.236 .382 .618 .786 inside it, Fib time zones from the lowest low.
   Reads the chart's OWN candles (TradingView charting library on the page), so it follows every symbol and timeframe.
   Runs in the page (world MAIN) of every frame; draws on a see-through canvas over the price pane of the frame it is in. */
(() => {
  if (window.__tubeX) return; window.__tubeX = true;
  const BUILD = 1;
  const DEF = { wall: "#000000", mid: "#000000", fib: "#434651", tz: "#434651", fibOn: true, tzOn: true, len: 20, mult: 2, tzLook: 100, on: true };
  let S = DEF; try { S = Object.assign({}, DEF, JSON.parse(localStorage.getItem("tubeX") || "{}")); } catch (_) {}
  const save = () => { try { localStorage.setItem("tubeX", JSON.stringify(S)); } catch (_) {} };
  const FIB = [0.236, 0.382, 0.618, 0.786], LAB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1], TZ = [0, 1, 2, 3, 5, 8, 13, 21, 34, 55];

  const findApi = () => { for (const k of ["tradingViewApi", "TradingViewApi"]) { try { const a = window[k]; if (a && typeof a.activeChart === "function") return a; } catch (_) {} } return null; };
  let cv = null, ctx = null, pill = null, box = null, xmapKey = "", xmap = null;

  function ui(rect) {
    if (!cv) {
      cv = document.createElement("canvas");
      cv.style.cssText = "position:fixed;pointer-events:none;z-index:50;";
      document.body.appendChild(cv); ctx = cv.getContext("2d");
      pill = document.createElement("div");
      pill.textContent = "◢ tube"; pill.title = "tube X build " + BUILD + ": click for settings";
      pill.style.cssText = "position:fixed;z-index:51;font:11px -apple-system,Segoe UI,sans-serif;padding:2px 7px;border-radius:9px;background:rgba(7,11,20,.75);color:#e6edf3;cursor:pointer;user-select:none;";
      pill.onclick = () => { box.style.display = box.style.display === "none" ? "block" : "none"; };
      document.body.appendChild(pill);
      box = document.createElement("div");
      box.style.cssText = "position:fixed;z-index:52;display:none;font:12px -apple-system,Segoe UI,sans-serif;background:#0b111c;color:#e6edf3;border:1px solid rgba(0,229,255,.4);border-radius:8px;padding:10px;width:190px;";
      const row = (lab, html) => `<label style="display:flex;justify-content:space-between;align-items:center;margin:4px 0">${lab}${html}</label>`;
      box.innerHTML = `<div style="opacity:.6;margin-bottom:6px">tube X · build ${BUILD}</div>` +
        row("Tube on", `<input type=checkbox data-k=on>`) + row("Walls", `<input type=color data-k=wall>`) + row("Middle", `<input type=color data-k=mid>`) +
        row("Fibonacci", `<input type=checkbox data-k=fibOn>`) + row("Fib colour", `<input type=color data-k=fib>`) +
        row("Time zones", `<input type=checkbox data-k=tzOn>`) + row("Zone colour", `<input type=color data-k=tz>`) +
        row("Length", `<input type=number min=5 max=200 style="width:52px;background:#16202e;color:#e6edf3;border:1px solid #2a3a50;border-radius:4px" data-k=len>`) + row("Width", `<input type=number step=0.1 min=0.5 max=5 style="width:52px;background:#16202e;color:#e6edf3;border:1px solid #2a3a50;border-radius:4px" data-k=mult>`) +
        `<div style="text-align:right;margin-top:6px"><a href="#" data-reset style="color:#7fe0ff">reset</a></div>`;
      box.querySelectorAll("[data-k]").forEach(el => {
        const k = el.dataset.k;
        if (el.type === "checkbox") el.checked = !!S[k]; else el.value = S[k];
        el.oninput = () => { S[k] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value; save(); };
      });
      box.querySelector("[data-reset]").onclick = e => { e.preventDefault(); S = Object.assign({}, DEF); save(); box.remove(); pill.remove(); cv.remove(); cv = null; };
      document.body.appendChild(box);
    }
    const dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(rect.width * dpr) || cv.height !== Math.round(rect.height * dpr)) { cv.width = Math.round(rect.width * dpr); cv.height = Math.round(rect.height * dpr); }
    cv.style.left = rect.left + "px"; cv.style.top = rect.top + "px"; cv.style.width = rect.width + "px"; cv.style.height = rect.height + "px";
    pill.style.left = rect.right - 70 + "px"; pill.style.top = rect.top + 6 + "px";
    box.style.left = rect.right - 210 + "px"; box.style.top = rect.top + 30 + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, rect.width, rect.height);
  }

  function draw() {
    const api = findApi(); if (!api) return;
    const pane = document.querySelector(".chart-markup-table.pane"); if (!pane) return;
    const c = api.activeChart(), rect = pane.getBoundingClientRect(); if (rect.width < 50) return;
    ui(rect); if (!S.on) return;
    const bars = []; c.getSeries().data().each((i, v) => { if (v && v[0] > 0 && v[4] > 0) bars.push(v); return false; });
    const n = bars.length, L = Math.max(2, S.len | 0); if (n < L + 2) return;
    const ts = c.getTimeScale(), W = ts.width(), bs = ts.barSpacing(), ro = ts.rightOffset();
    // x of every visible candle: the chart's own time under each pixel (exact over closed sessions), rebuilt when the view moves
    const key = [n, bs, ro, W, bars[n - 1][0], bars[0][0]].join("|");
    if (key !== xmapKey) {
      xmap = new Map(); let prev = null, x0 = 0; const step = Math.max(0.5, Math.min(1, bs / 4));
      for (let x = 0; x <= W; x += step) { let t = null; try { t = ts.coordinateToTime(x); } catch (_) {}
        if (t !== prev) { if (prev != null) xmap.set(prev, (x0 + x - step) / 2); prev = t; x0 = x; } }
      if (prev != null) xmap.set(prev, (x0 + W) / 2);
      xmapKey = key;
    }
    let pr; try { pr = c.getPanes()[0].getMainSourcePriceScale().getVisiblePriceRange(); } catch (_) { return; }
    if (!pr || !(pr.to > pr.from)) return;
    const H = rect.height, Y = p => (pr.to - p) / (pr.to - pr.from) * H;
    // Bollinger tube (population stdev, like TradingView's ta.stdev)
    const up = new Array(n).fill(NaN), dn = new Array(n).fill(NaN), md = new Array(n).fill(NaN);
    let s = 0, s2 = 0;
    for (let i = 0; i < n; i++) { const v = bars[i][4]; s += v; s2 += v * v;
      if (i >= L) { const o = bars[i - L][4]; s -= o; s2 -= o * o; }
      if (i >= L - 1) { const m = s / L, sd = Math.sqrt(Math.max(0, s2 / L - m * m)); md[i] = m; up[i] = m + S.mult * sd; dn[i] = m - S.mult * sd; } }
    const pts = []; for (let i = 0; i < n; i++) { const x = xmap.get(bars[i][0]); if (x != null && !isNaN(up[i])) pts.push([i, x]); }
    if (pts.length < 2) return;
    const line = (arr, col, w) => { ctx.beginPath(); ctx.strokeStyle = col; ctx.lineWidth = w; pts.forEach(([i, x], k) => { const y = Y(arr(i)); k ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.stroke(); };
    line(i => up[i], S.wall, 2); line(i => dn[i], S.wall, 2); line(i => md[i], S.mid, 2);
    const last = pts[pts.length - 1];
    ctx.font = "11px -apple-system,Segoe UI,sans-serif"; ctx.textBaseline = "middle";
    if (S.fibOn) {
      ctx.fillStyle = S.fib; const r = Math.max(0.8, Math.min(1.6, bs / 6));
      for (const f of FIB) for (const [i, x] of pts) { const y = Y(dn[i] + f * (up[i] - dn[i])); ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill(); }
      for (const f of LAB) { const i = last[0]; ctx.fillText(String(f), last[1] + 8, Y(dn[i] + f * (up[i] - dn[i]))); }
    }
    if (S.tzOn) {
      let lo = n - 1; for (let i = Math.max(0, n - S.tzLook); i < n; i++) if (bars[i][3] < bars[lo][3]) lo = i;
      ctx.strokeStyle = S.tz; ctx.fillStyle = S.tz; ctx.lineWidth = 1; ctx.setLineDash([2, 3]); ctx.textAlign = "center";
      for (const z of TZ) { const i = lo + z; if (i >= n || isNaN(up[i])) continue; const x = xmap.get(bars[i][0]); if (x == null) continue;
        ctx.beginPath(); ctx.moveTo(x, Y(up[i])); ctx.lineTo(x, Y(dn[i])); ctx.stroke(); ctx.fillText(String(z), x, Y(up[i]) - 8); }
      ctx.setLineDash([]); ctx.textAlign = "left";
    }
  }
  const loop = () => { try { draw(); } catch (_) {} setTimeout(() => requestAnimationFrame(loop), 120); };
  loop();
  window.__tubeXDebug = () => ({ build: BUILD, api: !!findApi(), pane: !!document.querySelector(".chart-markup-table.pane"), xmap: xmap ? xmap.size : 0 });
})();
