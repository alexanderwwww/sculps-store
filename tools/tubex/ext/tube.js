/* tube X build 2 (Alex, 26 Dec 2026): BTC only, on Vest and Kraken charts.
   - Tube without colours: Bollinger 20/2 walls + middle, Fibonacci .236 .382 .618 .786 inside, Fib time zones.
   - FVG heatmap: every open fair value gap glows, hotter = bigger and fresher, shrinks as price fills it, gone when filled.
   - Liquidity heatmap: unswept swing highs (buy-side, above) and lows (sell-side, below); equal highs/lows and big volume glow hotter.
   - 12 gates panel from LIVE BTC candles (Binance BTCUSDT): 1m 3m 5m 10m / 15m 30m 45m 1h 2h 4h / 8h 12h + DAY.
   Every part can be switched on/off and recoloured from the "◢ tube" button. Draws from the chart's own candles. */
(() => {
  if (window.__tubeX) return; window.__tubeX = true;
  const BUILD = 2;
  const DEF = { on: true, tube: true, wall: "#000000", mid: "#000000", fibOn: true, fib: "#434651", tzOn: true, tz: "#434651",
    fvgOn: true, fvgUp: "#ffb000", fvgDn: "#00e5ff", liqOn: true, liqUp: "#ff3d71", liqDn: "#2979ff", gatesOn: true, len: 20, mult: 2, tzLook: 100 };
  let S = DEF; try { S = Object.assign({}, DEF, JSON.parse(localStorage.getItem("tubeX") || "{}")); } catch (_) {}
  const save = () => { try { localStorage.setItem("tubeX", JSON.stringify(S)); } catch (_) {} };
  const FIB = [0.236, 0.382, 0.618, 0.786], LAB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1], TZ = [0, 1, 2, 3, 5, 8, 13, 21, 34, 55];
  const rgba = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
  const findApi = () => { for (const k of ["tradingViewApi", "TradingViewApi"]) { try { const a = window[k]; if (a && typeof a.activeChart === "function") return a; } catch (_) {} } return null; };
  let cv = null, ctx = null, pill = null, box = null, hud = null;

  // ---------- live BTC gates ----------
  const GT = [["1m", "1m", 1], ["3m", "3m", 1], ["5m", "5m", 1], ["10m", "5m", 2], ["15m", "15m", 1], ["30m", "30m", 1], ["45m", "15m", 3],
    ["1h", "1h", 1], ["2h", "2h", 1], ["4h", "4h", 1], ["8h", "8h", 1], ["12h", "12h", 1], ["DAY", "1d", 1]];
  const gates = {}; let reqId = 0; const pend = {};
  window.addEventListener("message", ev => { const m = ev.data; if (ev.source !== window || !m || m.tubeX !== "res" || !pend[m.id]) return; pend[m.id](m.r); delete pend[m.id]; });
  const klines = (interval, limit) => new Promise(res => { const id = ++reqId; pend[id] = res; window.postMessage({ tubeX: "req", id, interval, limit }, "*"); setTimeout(() => { if (pend[id]) { delete pend[id]; res({ ok: false }); } }, 8000); });
  const stateOf = rows => { let st = 0; for (let k = 1; k < rows.length; k++) { if (rows[k][3] > rows[k - 1][1]) st = 1; else if (rows[k][3] < rows[k - 1][2]) st = -1; } return st; }; // rows [t,h,l,c]
  async function refreshGate(g) {
    const [name, iv, mult] = g; const r = await klines(iv, Math.min(1000, 60 * mult + mult)); if (!r || !r.ok || !Array.isArray(r.d)) return;
    let rows = r.d.slice(0, -1).map(k => [k[0], +k[2], +k[3], +k[4]]);          // finished candles only
    if (mult > 1) { const ms = { "5m": 3e5, "15m": 9e5 }[iv] * mult, grp = new Map();
      for (const x of r.d.map(k => [k[0], +k[2], +k[3], +k[4], k[6]])) { const b = Math.floor(x[0] / ms) * ms, o = grp.get(b);
        grp.set(b, o ? [b, Math.max(o[1], x[1]), Math.min(o[2], x[2]), x[3], x[4]] : x.slice()); }
      const now = Date.now(); rows = [...grp.values()].filter(x => x[0] + ms <= now).map(x => x.slice(0, 4)); }
    gates[name] = stateOf(rows);
  }
  let gi = 0; setInterval(() => { if (S.gatesOn && isBTC) refreshGate(GT[gi++ % GT.length]); }, 1500);
  let isBTC = false;

  // ---------- settings ----------
  function ui(rect) {
    if (!cv) {
      cv = document.createElement("canvas"); cv.style.cssText = "position:fixed;pointer-events:none;z-index:50;"; document.body.appendChild(cv); ctx = cv.getContext("2d");
      pill = document.createElement("div"); pill.textContent = "◢ tube"; pill.title = "tube X build " + BUILD;
      pill.style.cssText = "position:fixed;z-index:52;font:11px -apple-system,Segoe UI,sans-serif;padding:2px 7px;border-radius:9px;background:rgba(7,11,20,.8);color:#e6edf3;cursor:pointer;user-select:none;";
      pill.onclick = () => { box.style.display = box.style.display === "none" ? "block" : "none"; }; document.body.appendChild(pill);
      box = document.createElement("div");
      box.style.cssText = "position:fixed;z-index:53;display:none;font:12px -apple-system,Segoe UI,sans-serif;background:#0b111c;color:#e6edf3;border:1px solid rgba(0,229,255,.4);border-radius:8px;padding:10px;width:210px;max-height:80vh;overflow:auto;";
      const inp = "background:#16202e;color:#e6edf3;border:1px solid #2a3a50;border-radius:4px;width:52px";
      const row = (lab, k, t, extra = "") => `<label style="display:flex;justify-content:space-between;align-items:center;margin:4px 0">${lab}<input type=${t} data-k=${k} ${extra} ${t === "number" ? `style="${inp}"` : ""}></label>`;
      const hd = t => `<div style="margin:9px 0 2px;color:#7fe0ff;font-size:11px;letter-spacing:.5px">${t}</div>`;
      box.innerHTML = `<div style="opacity:.6">tube X · build ${BUILD} · BTC only</div>` + row("Everything on", "on", "checkbox") +
        hd("TUBE") + row("Tube", "tube", "checkbox") + row("Walls", "wall", "color") + row("Middle", "mid", "color") + row("Length", "len", "number", "min=5 max=200") + row("Width", "mult", "number", "step=0.1 min=0.5 max=5") +
        row("Fibonacci", "fibOn", "checkbox") + row("Fib colour", "fib", "color") + row("Time zones", "tzOn", "checkbox") + row("Zone colour", "tz", "color") +
        hd("FVG HEATMAP") + row("FVG heatmap", "fvgOn", "checkbox") + row("Bullish gaps", "fvgUp", "color") + row("Bearish gaps", "fvgDn", "color") +
        hd("LIQUIDITY HEATMAP") + row("Liquidity", "liqOn", "checkbox") + row("Buy-side (above)", "liqUp", "color") + row("Sell-side (below)", "liqDn", "color") +
        hd("12 GATES (live BTC)") + row("12 gates panel", "gatesOn", "checkbox") +
        `<div style="text-align:right;margin-top:8px"><a href="#" data-reset style="color:#7fe0ff">reset all</a></div>`;
      box.querySelectorAll("[data-k]").forEach(el => { const k = el.dataset.k; if (el.type === "checkbox") el.checked = !!S[k]; else el.value = S[k];
        el.oninput = () => { S[k] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value; save(); cache.key = ""; }; });
      box.querySelector("[data-reset]").onclick = e => { e.preventDefault(); S = Object.assign({}, DEF); save(); box.querySelectorAll("[data-k]").forEach(el => { const k = el.dataset.k; if (el.type === "checkbox") el.checked = !!S[k]; else el.value = S[k]; }); cache.key = ""; };
      document.body.appendChild(box);
      hud = document.createElement("div"); hud.style.cssText = "position:fixed;z-index:51;pointer-events:none;font:11px -apple-system,Segoe UI,sans-serif;background:rgba(7,11,20,.85);color:#e6edf3;border:1px solid rgba(0,229,255,.35);border-radius:6px;padding:5px 7px;";
      document.body.appendChild(hud);
    }
    const dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(rect.width * dpr) || cv.height !== Math.round(rect.height * dpr)) { cv.width = Math.round(rect.width * dpr); cv.height = Math.round(rect.height * dpr); }
    Object.assign(cv.style, { left: rect.left + "px", top: rect.top + "px", width: rect.width + "px", height: rect.height + "px" });
    pill.style.left = rect.right - 70 + "px"; pill.style.top = rect.top + 6 + "px";
    box.style.left = rect.right - 230 + "px"; box.style.top = rect.top + 30 + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, rect.width, rect.height);
  }

  // ---------- heavy calculations, redone only when the candles change ----------
  const cache = { key: "" };
  function calc(bars) {
    const n = bars.length, L = Math.max(2, S.len | 0);
    const up = new Float64Array(n).fill(NaN), dn = new Float64Array(n).fill(NaN), md = new Float64Array(n).fill(NaN), atr = new Float64Array(n);
    let s = 0, s2 = 0, a = 0;
    for (let i = 0; i < n; i++) { const v = bars[i][4]; s += v; s2 += v * v; if (i >= L) { const o = bars[i - L][4]; s -= o; s2 -= o * o; }
      if (i >= L - 1) { const m = s / L, sd = Math.sqrt(Math.max(0, s2 / L - m * m)); md[i] = m; up[i] = m + S.mult * sd; dn[i] = m - S.mult * sd; }
      const tr = i ? Math.max(bars[i][2] - bars[i][3], Math.abs(bars[i][2] - bars[i - 1][4]), Math.abs(bars[i][3] - bars[i - 1][4])) : bars[i][2] - bars[i][3];
      a = i < 14 ? (a * i + tr) / (i + 1) : (a * 13 + tr) / 14; atr[i] = a; }
    // FVGs: open ones shrink as price fills them, removed when filled
    let gaps = [];
    for (let i = 2; i < n; i++) {
      for (const g of gaps) { if (g.dir > 0 && bars[i][3] < g.top) g.top = Math.max(bars[i][3], g.bot); if (g.dir < 0 && bars[i][2] > g.bot) g.bot = Math.min(bars[i][2], g.top); }
      gaps = gaps.filter(g => g.top - g.bot > 0);
      const mn = 0.2 * atr[i];
      if (bars[i][3] > bars[i - 2][2] && bars[i][3] - bars[i - 2][2] >= mn) gaps.push({ i0: i - 2, dir: 1, top: bars[i][3], bot: bars[i - 2][2], o: bars[i][3] - bars[i - 2][2], atr: atr[i] });
      if (bars[i][2] < bars[i - 2][3] && bars[i - 2][3] - bars[i][2] >= mn) gaps.push({ i0: i - 2, dir: -1, top: bars[i - 2][3], bot: bars[i][2], o: bars[i - 2][3] - bars[i][2], atr: atr[i] });
      if (gaps.length > 60) gaps.shift();
    }
    // liquidity: unswept swing highs / lows (3 candles each side) in the last 600 candles
    const liq = [], P = 3, lastC = bars[n - 1][4];
    let vavg = 0; for (let i = Math.max(0, n - 200); i < n; i++) vavg += bars[i][5] || 0; vavg /= Math.min(200, n) || 1;
    for (let i = Math.max(P, n - 600); i < n - P; i++) {
      let hi = true, lo = true;
      for (let k = 1; k <= P; k++) { if (bars[i - k][2] >= bars[i][2] || bars[i + k][2] > bars[i][2]) hi = false; if (bars[i - k][3] <= bars[i][3] || bars[i + k][3] < bars[i][3]) lo = false; }
      if (hi) { let swept = false; for (let j = i + 1; j < n; j++) if (bars[j][2] > bars[i][2]) { swept = true; break; } if (!swept) liq.push({ i0: i, dir: 1, p: bars[i][2], v: bars[i][5] || 0 }); }
      if (lo) { let swept = false; for (let j = i + 1; j < n; j++) if (bars[j][3] < bars[i][3]) { swept = true; break; } if (!swept) liq.push({ i0: i, dir: -1, p: bars[i][3], v: bars[i][5] || 0 }); }
    }
    const tol = 0.15 * atr[n - 1];
    for (const q of liq) { let eq = 0; for (const r of liq) if (r !== q && r.dir === q.dir && Math.abs(r.p - q.p) <= tol) eq++;
      const age = (n - q.i0) / 600; q.score = (1 + eq) * (0.6 + 0.4 * Math.min(3, vavg ? q.v / vavg : 1)) * (1 - 0.5 * age); }
    const mx = Math.max(1e-9, ...liq.map(q => q.score)); liq.forEach(q => q.heat = q.score / mx);
    return { up, dn, md, atr, gaps, liq, tol };
  }

  function draw() {
    const api = findApi(); if (!api) return;
    const pane = document.querySelector(".chart-markup-table.pane"); if (!pane) return;
    const c = api.activeChart(), rect = pane.getBoundingClientRect(); if (rect.width < 50) return;
    let sym = ""; try { sym = String(c.symbol() || ""); } catch (_) {}
    isBTC = /BTC|XBT/i.test(sym);
    ui(rect);
    const show = S.on && isBTC;
    pill.style.display = isBTC ? "block" : "none"; hud.style.display = show && S.gatesOn ? "block" : "none";
    if (!show) { if (!isBTC) box.style.display = "none"; return; }
    const bars = []; c.getSeries().data().each((i, v) => { if (v && v[0] > 0 && v[4] > 0) bars.push(v); return false; });
    const n = bars.length; if (n < Math.max(30, S.len + 2)) return;
    const key = [n, bars[n - 1][0], bars[n - 1][2], bars[n - 1][3], bars[n - 1][4], S.len, S.mult].join("|");
    if (key !== cache.key) { cache.d = calc(bars); cache.key = key; }
    const D = cache.d, ts = c.getTimeScale(), bs = ts.barSpacing(), W = rect.width;
    // x by candle index: one visible candle's x from the chart, then even spacing (TradingView spaces candles by index)
    let ref = null; for (let x = W - 2; x > 0 && !ref; x -= Math.max(1, bs)) { let t = null; try { t = ts.coordinateToTime(x); } catch (_) {}
      if (t != null) { let lo = 0, hi = n - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (bars[m][0] <= t) lo = m; else hi = m - 1; } if (bars[lo][0] === t) { let x0 = x; while (x0 > 0) { let t2 = null; try { t2 = ts.coordinateToTime(x0 - 0.5); } catch (_) {} if (t2 !== t) break; x0 -= 0.5; } ref = [lo, x0 + bs / 2]; } } }
    if (!ref) return;
    const X = i => ref[1] + (i - ref[0]) * bs;
    let pr; try { pr = c.getPanes()[0].getMainSourcePriceScale().getVisiblePriceRange(); } catch (_) { return; }
    if (!pr || !(pr.to > pr.from)) return;
    const H = rect.height, Y = p => (pr.to - p) / (pr.to - pr.from) * H;
    const i0 = Math.max(0, Math.floor(ref[0] - (ref[1] + bs) / bs)), i1 = Math.min(n - 1, Math.ceil(ref[0] + (W - ref[1]) / bs));
    const xEnd = Math.min(W, X(n - 1) + 8 * bs);
    // liquidity heatmap (under everything)
    if (S.liqOn) for (const q of D.liq) { const x0 = Math.max(0, X(q.i0)), y = Y(q.p), h = Math.max(3, Y(q.p - D.tol) - y) * (0.8 + q.heat);
      if (x0 > W || y < -20 || y > H + 20) continue; const col = q.dir > 0 ? S.liqUp : S.liqDn;
      const g = ctx.createLinearGradient(0, y - h, 0, y + h); g.addColorStop(0, rgba(col, 0)); g.addColorStop(0.5, rgba(col, 0.12 + 0.5 * q.heat)); g.addColorStop(1, rgba(col, 0));
      ctx.fillStyle = g; ctx.fillRect(x0, y - h, xEnd - x0, 2 * h);
      if (q.heat > 0.45) { ctx.fillStyle = rgba(col, 0.9); ctx.font = "10px -apple-system,Segoe UI,sans-serif"; ctx.textAlign = "right"; ctx.textBaseline = "middle"; ctx.fillText((q.dir > 0 ? "liquidity ▲ " : "liquidity ▼ ") + Math.round(q.heat * 100), xEnd - 2, y); ctx.textAlign = "left"; } }
    // FVG heatmap
    if (S.fvgOn) for (const g of D.gaps) { const x0 = Math.max(0, X(g.i0)); if (x0 > W) continue; const yt = Y(g.top), yb = Y(g.bot); if (yb < 0 || yt > H) continue;
      const fresh = Math.max(0.25, 1 - (n - g.i0) / 300), big = Math.min(1, g.o / (2 * g.atr)), heat = 0.15 + 0.55 * fresh * (0.4 + 0.6 * big), col = g.dir > 0 ? S.fvgUp : S.fvgDn;
      const gr = ctx.createLinearGradient(x0, 0, xEnd, 0); gr.addColorStop(0, rgba(col, heat)); gr.addColorStop(1, rgba(col, heat * 0.35));
      ctx.fillStyle = gr; ctx.fillRect(x0, yt, xEnd - x0, Math.max(1, yb - yt));
      if (yb - yt > 9) { ctx.fillStyle = rgba(col, 1); ctx.font = "10px -apple-system,Segoe UI,sans-serif"; ctx.textAlign = "right"; ctx.textBaseline = "middle"; ctx.fillText("FVG " + (g.dir > 0 ? "▲ " : "▼ ") + Math.round(100 * (g.top - g.bot) / g.o) + "%", xEnd - 2, (yt + yb) / 2); ctx.textAlign = "left"; } }
    // tube
    if (S.tube) {
      const line = (arr, col, w) => { ctx.beginPath(); ctx.strokeStyle = col; ctx.lineWidth = w; let f = true; for (let i = i0; i <= i1; i++) { if (isNaN(arr[i])) continue; const x = X(i), y = Y(arr[i]); f ? ctx.moveTo(x, y) : ctx.lineTo(x, y); f = false; } ctx.stroke(); };
      line(D.up, S.wall, 2); line(D.dn, S.wall, 2); line(D.md, S.mid, 2);
      const li = Math.min(i1, n - 1);
      if (S.fibOn) { ctx.fillStyle = S.fib; const r = Math.max(0.8, Math.min(1.6, bs / 6));
        for (const f of FIB) for (let i = i0; i <= i1; i++) { if (isNaN(D.up[i])) continue; ctx.beginPath(); ctx.arc(X(i), Y(D.dn[i] + f * (D.up[i] - D.dn[i])), r, 0, 6.283); ctx.fill(); }
        ctx.font = "11px -apple-system,Segoe UI,sans-serif"; ctx.textBaseline = "middle"; for (const f of LAB) ctx.fillText(String(f), X(li) + 8, Y(D.dn[li] + f * (D.up[li] - D.dn[li]))); }
      if (S.tzOn) { let lo = n - 1; for (let i = Math.max(0, n - S.tzLook); i < n; i++) if (bars[i][3] < bars[lo][3]) lo = i;
        ctx.strokeStyle = S.tz; ctx.fillStyle = S.tz; ctx.lineWidth = 1; ctx.setLineDash([2, 3]); ctx.textAlign = "center"; ctx.font = "11px -apple-system,Segoe UI,sans-serif";
        for (const z of TZ) { const i = lo + z; if (i >= n || isNaN(D.up[i])) continue; const x = X(i); ctx.beginPath(); ctx.moveTo(x, Y(D.up[i])); ctx.lineTo(x, Y(D.dn[i])); ctx.stroke(); ctx.fillText(String(z), x, Y(D.up[i]) - 8); }
        ctx.setLineDash([]); ctx.textAlign = "left"; }
    }
    // 12 gates panel
    if (S.gatesOn) {
      hud.style.left = rect.left + rect.width / 2 - 170 + "px"; hud.style.top = rect.top + 6 + "px";
      const cell = nm => { const v = gates[nm]; const col = v === 1 ? "#ffb000" : v === -1 ? "#00e5ff" : "#5c6773"; return `<span style="display:inline-block;min-width:38px;margin:1px;padding:1px 4px;border-radius:3px;color:${col};background:${col}22">${nm} ${v === 1 ? "▲" : v === -1 ? "▼" : "·"}</span>`; };
      const rowH = (t, names) => `<div><span style="display:inline-block;width:44px;opacity:.55">${t}</span>${names.map(cell).join("")}</div>`;
      const all = GT.slice(0, 12).map(g => gates[g[0]]), nu = all.filter(v => v === 1).length, nd = all.filter(v => v === -1).length, d = nu >= nd ? 1 : -1, nn = Math.max(nu, nd);
      const chk = ["1m", "3m", "5m", "10m"].filter(k => gates[k] === d).length, col = d > 0 ? "#ffb000" : "#00e5ff";
      hud.innerHTML = `<div style="opacity:.8;margin-bottom:2px">◢ 12 GATES · BTC live</div>` + rowH("CHECK", ["1m", "3m", "5m", "10m"]) + rowH("MAIN", ["15m", "30m", "45m", "1h", "2h", "4h"]) + rowH("TREND", ["8h", "12h", "DAY"]) +
        `<div style="color:${col};margin-top:3px">${d > 0 ? "▲ UP" : "▼ DOWN"} &nbsp;${all.map(v => v === d ? "▰" : "▱").join("")} &nbsp;${nn}/12 · check ${chk}/4</div>`;
    }
  }
  const loop = () => { try { draw(); } catch (e) { window.__tubeXErr = String(e && e.stack || e); } setTimeout(() => requestAnimationFrame(loop), 120); };
  loop();
  window.__tubeXDebug = () => ({ build: BUILD, api: !!findApi(), btc: isBTC, gates: Object.assign({}, gates), gaps: cache.d ? cache.d.gaps.length : 0, liq: cache.d ? cache.d.liq.length : 0, err: window.__tubeXErr || null });
})();
