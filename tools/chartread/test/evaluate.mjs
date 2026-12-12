// The honest test of the call (v3). Runs the FULL engine (evaluateChart: score, analysis, aligned matches) on past moments of
// Alex's markets, exactly as the panel does at a candle close, and grades BOTH a long and a short with what came after.
//   node test/evaluate.mjs DATA_DIR MEM_DIR OUT.jsonl [workers=4]
// DATA_DIR: memory/evalprep.py output (.f64). MEM_DIR: the memory the extension ships (build3.py output).
// v3 rules (inspector, 26 Nov):
//   * one feed per market and timeframe (the deepest one): gold's GC=F and xyz:GOLD, or NQ=F and xyz:XYZ100, are the same days;
//   * charts are spaced one grading horizon apart (100 candles), so no two charts share an outcome window;
//   * a match counts only if it and its 50 candles after had CLOSED before the chart's last candle;
//   * every grade carries its R net of fees (judge.py) and its mark-to-market R when neither TP1 nor the stop is hit.
// Split per market and timeframe: the newest 20% of its time is TEST (read once, judged); 40-80% is OLD (all choices happen there);
// the first 40% is not queried (the causal memory before it is thin).
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";
import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const TFS = ["5m", "15m", "1h", "4h"], H = 100;
// market -> feeds in order of preference; the first one that has the timeframe with the most candles is used
export const MARKETS = { NQ: ["duka_NAS100", "kraken_PF_US100USD", "yahoo_NQF", "hl_xyz-XYZ100"], GOLD: ["duka_XAUUSD", "kraken_PF_XAUUSD", "yahoo_GCF", "hl_xyz-GOLD"], BTC: ["binance_BTCUSDT"] };

if (isMainThread) {
  const [, , DATA, MEM, OUT, W = "4"] = process.argv;
  const CR = require("../ext/engine.js"), files = new Set(fs.readdirSync(DATA).map(f => f.replace(/\.f64$/, "")));
  const jobs = [];
  for (const [group, feeds] of Object.entries(MARKETS)) for (const tf of TFS) {
    const have = feeds.map(f => [f, loadSeries(DATA, files, f, tf, CR)]).filter(([, b]) => b && b.length >= 600).sort((a, b) => b[1].length - a[1].length);
    if (!have.length) { console.log("skip", group, tf); continue; }
    const [base, bars] = have[0];
    const t0 = bars[0].t, t1 = bars[bars.length - 1].t, cut = t0 + 0.8 * (t1 - t0);
    let old = 0, test = 0;
    for (let e = 300; e < bars.length - H; e += H) {   // one chart per 100 candles: outcome windows never overlap
      const split = bars[e].t >= cut ? "test" : bars[e].t >= t0 + 0.4 * (t1 - t0) ? "old" : null;
      if (!split) continue; jobs.push({ group, base, tf, e, split }); split === "test" ? test++ : old++;
    }
    console.log(group, tf, "feed", base, bars.length, "bars", new Date(t0).toISOString().slice(0, 10), "->", new Date(t1).toISOString().slice(0, 10), "| charts old", old, "test", test, "| test from", new Date(cut).toISOString().slice(0, 10), "| not used:", have.slice(1).map(h => h[0]).join(", ") || "-");
  }
  console.log(jobs.length, "charts to read");
  const out = fs.createWriteStream(OUT); let done = 0, live = +W; const t0 = Date.now();
  for (let w = 0; w < +W; w++) {
    const wk = new Worker(new URL(import.meta.url), { workerData: { DATA, MEM, jobs: jobs.filter((_, i) => i % +W === w) } });
    wk.on("message", m => { out.write(JSON.stringify(m) + "\n"); if (++done % 250 === 0) console.log(done, "done", ((Date.now() - t0) / 1000).toFixed(0) + "s"); });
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
    const a = r.analysis, fut = all.slice(e + 1, e + 1 + H), grade = {};
    for (const side of ["LONG", "SHORT"]) {
      const lv = CR.levelsFor(side, a.lx), g = CR.gradeR({ ...lv, side, t: now }, fut);
      grade[side] = { res: g.res, R: g.R, risk: lv.risk / a.price, r: lv.risk / a.atr, limit: lv.entryNote !== "at market" };
    }
    const v1 = CR.makeCall(a.score, a.lx).side;
    parentPort.postMessage({ g: j.group, m: j.base, tf: j.tf, split: j.split, t: all[e].t, score: a.score, hsum: a.hsum, htfN: a.htf.length, locPts: a.locPts,
      rsi: a.rsi, macdDir: a.macdDir, ctx: r.ctx, votes: r.votes, nm: r.found.matches.length, scanned: r.found.scanned, L: grade.LONG, S: grade.SHORT, v1 });
  }
}

/* the candles of one market on one timeframe: the raw file, or built from a finer one (4h from 1h, as the extension does for Yahoo) */
function loadSeries(DATA, files, base, tf, CR) {
  const read = n => { const b = fs.readFileSync(path.join(DATA, n + ".f64")), a = new Float64Array(b.buffer, b.byteOffset, b.byteLength / 8), out = [];
    for (let i = 0; i < a.length; i += 6) out.push({ t: a[i], o: a[i + 1], h: a[i + 2], l: a[i + 3], c: a[i + 4], v: a[i + 5] }); return out; };
  if (files.has(`${base}_${tf}`)) return read(`${base}_${tf}`);
  const from = { "4h": "1h", "1d": "4h", "1w": "1d" }[tf];
  if (from) { const f = loadSeries(DATA, files, base, from, CR); return f && CR.aggregate(f, CR.TF_MS[tf]); }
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
