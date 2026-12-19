#!/usr/bin/env node
// Held-out test of predictPath: does the one forward line land closer to the real future closes than a flat line?
// Data: Coinbase Exchange public 1-minute candles, last 30 days, BTC ETH SOL XRP (inside the build-1 model's TEST
// period, never used to fit it). First half = VALID (pick gain and swing size), second half = TEST (report).
// node bin/eval-predict.mjs [days=30]  -> proof/predict-eval.json
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const { predictPath, TF_SEC } = await import("../src/predict.js");
const { fillGaps } = await import("../../src/lib/indicators.js");
const { columns, features, LOOKBACK } = await import("../../src/lib/features.js");
const { read } = await import("../../src/lib/model.js");

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const days = +(process.argv[2] || 30), COINS = ["BTC", "ETH", "SOL", "XRP"], STEPS = 12;
const model = JSON.parse(fs.readFileSync(path.join(dir, "..", "model", "model.json"), "utf8"));
const cacheDir = path.join(dir, ".cache"); fs.mkdirSync(cacheDir, { recursive: true });
const end = Math.floor(Date.now() / 60000) * 60 - 60, start = end - days * 86400;

async function bars(coin) {
  const f = path.join(cacheDir, `${coin}-${start}-${end}.json`);
  if (fs.existsSync(f)) return JSON.parse(fs.readFileSync(f, "utf8"));
  const out = [];
  for (let s = start; s < end; s += 300 * 60) {
    const e = Math.min(end, s + 299 * 60);
    const u = `https://api.exchange.coinbase.com/products/${coin}-USD/candles?granularity=60&start=${new Date(s * 1000).toISOString()}&end=${new Date(e * 1000).toISOString()}`;
    for (let tries = 0; ; tries++) {
      const r = await fetch(u); if (r.ok) { for (const [t, lo, hi, op, cl, v] of await r.json()) out.push({ t, o: op, h: hi, l: lo, c: cl, v }); break; } // Coinbase: [time, low, high, open, close, volume]
      if (tries > 4) throw new Error(`${u} ${r.status}`); await new Promise((r2) => setTimeout(r2, 1000 * (tries + 1)));
    }
    await new Promise((r2) => setTimeout(r2, 120));
  }
  const b = fillGaps(out.sort((a, b2) => a.t - b2.t));
  fs.writeFileSync(f, JSON.stringify(b)); return b;
}
function agg(b1, tf) {
  const k = TF_SEC[tf] / 60, out = [];
  for (let i = 0; i < b1.length; i++) {
    const b = b1[i], bt = Math.floor(b.t / TF_SEC[tf]) * TF_SEC[tf], last = out[out.length - 1];
    if (last && last.t === bt) { last.h = Math.max(last.h, b.h); last.l = Math.min(last.l, b.l); last.c = b.c; last.v += b.v; last.i1 = i; }
    else out.push({ t: bt, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v, i1: i });
  }
  return out.filter((x, j) => j < out.length - 1 || x.i1 - (out[j - 1]?.i1 ?? -1) === k); // drop an unfinished last candle
}

const GAINS = [0, 0.25, 0.5, 1, 2, 4], ZIGK = [2, 3, 5];
const res = {};
for (const coin of COINS) {
  const b1 = await bars(coin), col = columns(b1), pCache = new Map();
  const pAt = (i1, tf) => { const h = tf === "1m" || tf === "5m" ? "5" : "15", k = `${i1}:${h}`; if (!pCache.has(k)) { const f = features(col, i1); pCache.set(k, f ? read(model, f, h).p : null); } return pCache.get(k); };
  console.log(`${coin}: ${b1.length} 1m bars ${new Date(b1[0].t * 1000).toISOString()} .. ${new Date(b1[b1.length - 1].t * 1000).toISOString()}`);
  for (const tf of Object.keys(TF_SEC)) {
    const c = agg(b1, tf), every = tf === "1m" ? 5 : 1, mid = c[Math.floor(c.length / 2)].t;
    const acc = {}; // `${split}|${g}|${k}` -> {n, errPath, errFlat, dirN, dirHit}
    for (let j = 200; j + STEPS < c.length; j += every) {
      if (c[j].i1 < LOOKBACK + 1) continue;
      const p = pAt(c[j].i1, tf); if (p == null) continue;
      const win = c.slice(j - 199, j + 1), fut = c.slice(j + 1, j + 1 + STEPS), P = c[j].c, split = c[j].t < mid ? "valid" : "test";
      for (const zk of ZIGK) for (const g of GAINS) {
        const r = predictPath(win, tf, { pUp: p, steps: STEPS, gain: g, zigK: zk });
        let eP = 0, eF = 0; for (let s = 0; s < STEPS; s++) { eP += Math.abs(r.points[s].price - fut[s].c) / P; eF += Math.abs(P - fut[s].c) / P; }
        const a = (acc[`${split}|${g}|${zk}`] ||= { n: 0, errPath: 0, errFlat: 0, dirN: 0, dirHit: 0, endErrPath: 0, endErrFlat: 0, upN: 0, moveN: 0 });
        a.n++; a.errPath += eP / STEPS; a.errFlat += eF / STEPS;
        a.endErrPath += Math.abs(r.points[STEPS - 1].price - fut[STEPS - 1].c) / P; a.endErrFlat += Math.abs(P - fut[STEPS - 1].c) / P;
        if (fut[STEPS - 1].c !== P) { a.moveN++; if (fut[STEPS - 1].c > P) a.upN++; }
        const end = r.points[STEPS - 1].price; if (end !== P) { a.dirN++; if (Math.sign(end - P) === Math.sign(fut[STEPS - 1].c - P)) a.dirHit++; }
      }
    }
    const fin = (a) => ({ n: a.n, maeBpsPath: (a.errPath / a.n) * 1e4, maeBpsFlat: (a.errFlat / a.n) * 1e4, ratio: a.errPath / a.errFlat,
      endBpsPath: (a.endErrPath / a.n) * 1e4, endBpsFlat: (a.endErrFlat / a.n) * 1e4, dirN: a.dirN, dirHit: a.dirN ? a.dirHit / a.dirN : null, upShare: a.moveN ? a.upN / a.moveN : null });
    // pick on VALID (lowest ratio among gain > 0, so the line is never just flat by construction), report TEST
    let best = null;
    for (const zk of ZIGK) for (const g of GAINS.filter((x) => x > 0)) { const v = acc[`valid|${g}|${zk}`]; if (v && (!best || v.errPath / v.errFlat < best.r)) best = { g, zk, r: v.errPath / v.errFlat }; }
    (res[coin] ||= {})[tf] = { chosenOnValid: { gain: best.g, zigK: best.zk }, valid: fin(acc[`valid|${best.g}|${best.zk}`]), test: fin(acc[`test|${best.g}|${best.zk}`]),
      testDefault: fin(acc[`test|1|3`]), all: Object.fromEntries(Object.entries(acc).map(([k, v]) => [k, fin(v)])) };
    const t = res[coin][tf].test;
    console.log(`  ${tf}: TEST n=${t.n} line ${t.maeBpsPath.toFixed(2)} bps vs flat ${t.maeBpsFlat.toFixed(2)} bps (ratio ${t.ratio.toFixed(4)}), end-direction ${(t.dirHit * 100).toFixed(1)}% of ${t.dirN}  [gain ${best.g}, zigK ${best.zk}]`);
  }
}
// pooled over coins per timeframe
const pooled = {};
for (const tf of Object.keys(TF_SEC)) {
  let n = 0, p = 0, f = 0, dn = 0, dh = 0, up = 0;
  for (const coin of COINS) { const t = res[coin][tf].test; n += t.n; p += t.maeBpsPath * t.n; f += t.maeBpsFlat * t.n; dn += t.dirN; dh += (t.dirHit || 0) * t.dirN; up += t.upShare * t.n; }
  pooled[tf] = { n, maeBpsPath: p / n, maeBpsFlat: f / n, ratio: p / f, dirN: dn, dirHit: dh / dn, upShare: up / n, majorityBaseline: Math.max(up / n, 1 - up / n) };
  console.log(`POOLED ${tf}: line ${pooled[tf].maeBpsPath.toFixed(2)} vs flat ${pooled[tf].maeBpsFlat.toFixed(2)} bps (ratio ${pooled[tf].ratio.toFixed(4)}), direction ${(pooled[tf].dirHit * 100).toFixed(1)}% of ${dn} (always-majority-side baseline ${(pooled[tf].majorityBaseline * 100).toFixed(1)}%)`);
}
fs.writeFileSync(path.join(dir, "proof", "predict-eval.json"), JSON.stringify({ made: new Date().toISOString(), days, steps: STEPS, coins: COINS, window: { start: new Date(start * 1000).toISOString(), end: new Date(end * 1000).toISOString() }, pooled, perCoin: res }, null, 1));
