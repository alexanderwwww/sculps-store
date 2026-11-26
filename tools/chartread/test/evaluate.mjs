// The honest test of the call. Runs the FULL engine (evaluateChart: score, analysis, aligned matches, call) on thousands of
// past moments, exactly as the panel does at a candle close, and grades both a long and a short call with what came after.
//   node test/evaluate.mjs DATA_DIR MEM_DIR OUT.jsonl [workers=4] [old=450] [test=220]
// DATA_DIR: memory/evalprep.py output. MEM_DIR: memory/build2.py output (the same memory the extension ships).
// Matches are causal: a past chart counts only if it AND its 50 candles after ended before the moment being read.
// Split per market: the newest 20% of its time is "test" (judged); "old" is 40-80% of its time (all tuning happens there;
// the first 40% is skipped as queries because the causal memory before it is thin).
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const TFS = ["5m", "15m", "1h", "4h"];
const MARKETS = [
  ["BTC", "binance_BTCUSDT"], ["ETH", "binance_ETHUSDT"], ["SOL", "binance_SOLUSDT"],
  ["GOLD", "yahoo_GCF"], ["GOLD", "hl_xyz-GOLD"], ["NQ", "yahoo_NQF"], ["NQ", "hl_xyz-XYZ100"],
  ["STOCKS", "yahoo_AAPL"], ["STOCKS", "yahoo_NVDA"], ["STOCKS", "yahoo_TSLA"],
];

if (isMainThread) {
  const [, , DATA, MEM, OUT, W = "4", NOLD = "450", NTEST = "220"] = process.argv;
  const CR = require("../ext/engine.js"), files = new Set(fs.readdirSync(DATA).map(f => f.replace(/\.f64$/, "")));
  const jobs = [];
  for (const [group, base] of MARKETS) for (const tf of TFS) {
    const bars = loadSeries(DATA, files, base, tf, CR); if (!bars || bars.length < 600) { console.log("skip", base, tf, bars && bars.length); continue; }
    const t0 = bars[0].t, t1 = bars[bars.length - 1].t, cut = t0 + 0.8 * (t1 - t0);
    const ok = []; for (let e = 300; e < bars.length - 100; e++) ok.push(e);
    const old = ok.filter(e => bars[e].t < cut && bars[e].t >= t0 + 0.4 * (t1 - t0)), test = ok.filter(e => bars[e].t >= cut);
    const pick = (arr, k) => arr.length <= k ? arr : Array.from({ length: k }, (_, i) => arr[Math.floor(i * arr.length / k)]);
    for (const e of pick(old, +NOLD)) jobs.push({ group, base, tf, e, split: "old" });
    for (const e of pick(test, +NTEST)) jobs.push({ group, base, tf, e, split: "test" });
    console.log(base, tf, bars.length, "bars, old", old.length, "test", test.length, "cut", new Date(cut).toISOString().slice(0, 10));
  }
  console.log(jobs.length, "charts to read");
  const out = fs.createWriteStream(OUT); let done = 0, live = +W; const t0 = Date.now();
  for (let w = 0; w < +W; w++) {
    const wk = new Worker(new URL(import.meta.url), { workerData: { DATA, MEM, jobs: jobs.filter((_, i) => i % +W === w) } });
    wk.on("message", m => { out.write(JSON.stringify(m) + "\n"); if (++done % 500 === 0) console.log(done, "done", ((Date.now() - t0) / 1000).toFixed(0) + "s"); });
    wk.on("error", e => { console.error(e); process.exitCode = 1; });
    wk.on("exit", () => { if (--live === 0) { out.end(); console.log("finished", done, "in", ((Date.now() - t0) / 1000).toFixed(0) + "s"); } });
  }
} else {
  const CR = require("../ext/engine.js"), { DATA, MEM, jobs } = workerData;
  const files = new Set(fs.readdirSync(DATA).map(f => f.replace(/\.f64$/, "")));
  const b = fs.readFileSync(path.join(MEM, "mem.bin")), mem = { bin: b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), meta: JSON.parse(fs.readFileSync(path.join(MEM, "mem.json"))) };
  const ix = CR.memIndex(mem), cache = {};
  const series = (base, tf) => (cache[base + tf] ??= loadSeries(DATA, files, base, tf, CR));
  for (const j of jobs) {
    const all = series(j.base, j.tf), e = j.e, tfm = CR.TF_MS[j.tf], now = all[e].t + tfm;
    const bars = all.slice(Math.max(0, e - 999), e + 1);
    const htf = [...new Set(CR.HTF[j.tf])].filter(t => t !== j.tf).map(T => ({ tf: T, bars: htfBars(series(j.base, T), all, e, T, now, CR) }));
    const r = CR.evaluateChart({ bars, closed: bars, tf: j.tf, htf, ix, selN: 60, now, model: null });
    const a = r.analysis, fut = all.slice(e + 1, e + 101), grade = {};
    for (const side of ["LONG", "SHORT"]) { const lv = CR.levelsFor(side, a.lx); grade[side] = { res: CR.gradeCall({ ...lv, side, t: now }, fut, j.tf), r: lv.risk / a.atr, limit: lv.entryNote !== "at market" }; }
    const v1 = CR.makeCall(a.score, a.lx).side;
    const corr = r.found.matches.map(m => m.corr);
    parentPort.postMessage({ g: j.group, m: j.base, tf: j.tf, split: j.split, t: all[e].t, score: a.score, hsum: a.hsum, htfN: a.htf.length, locPts: a.locPts,
      rsi: a.rsi, macdDir: a.macdDir, ctx: r.ctx, votes: r.votes, nm: r.found.matches.length, scanned: r.found.scanned,
      corrMin: corr.length ? Math.min(...corr) : null, corrMean: corr.length ? corr.reduce((s, x) => s + x, 0) / corr.length : null,
      L: grade.LONG, S: grade.SHORT, v1 });
  }
}

/* the candles of one market on one timeframe: the raw file, or built from a finer one (Yahoo 4h from 1h, as the extension does) */
function loadSeries(DATA, files, base, tf, CR) {
  const read = n => { const b = fs.readFileSync(path.join(DATA, n + ".f64")), a = new Float64Array(b.buffer, b.byteOffset, b.byteLength / 8), out = [];
    for (let i = 0; i < a.length; i += 6) out.push({ t: a[i], o: a[i + 1], h: a[i + 2], l: a[i + 3], c: a[i + 4], v: a[i + 5] }); return out; };
  if (files.has(`${base}_${tf}`)) return read(`${base}_${tf}`);
  const from = { "4h": "1h", "1d": "4h", "1w": "1d" }[tf];
  if (from === "4h" && files.has(`${base}_1d`)) return read(`${base}_1d`);
  if (from && (files.has(`${base}_${from}`) || from === "4h")) { const f = loadSeries(DATA, files, base, from, CR); return f && CR.aggregate(f, CR.TF_MS[tf]); }
  return null;
}
/* higher-timeframe candles as the extension sees them at `now`: the finished ones, plus the one still forming (built from the base candles) */
function htfBars(src, base, e, T, now, CR) {
  if (!src) return null;
  const Tm = CR.TF_MS[T], open = Math.floor((now - 1) / Tm) * Tm, done = [];
  for (let k = src.length - 1; k >= 0 && done.length < 499; k--) if (src[k].t + Tm <= now && src[k].t < open) done.push(src[k]);
  done.reverse();
  const part = []; for (let k = e; k >= 0 && base[k].t >= open; k--) part.unshift(base[k]);
  if (part.length) done.push(CR.aggregate(part, Tm)[0]);
  return done;
}
