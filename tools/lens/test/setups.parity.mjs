// lens R1/R2 vs bearshorts.py on the same cached Binance 1m BTC candles: every signal time, entry, stop, edge, regime flag and window flag
// must be equal. python3 test/setups_dump.py OUT.json first.   node test/setups.parity.mjs OUT.json
import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const S = createRequire(import.meta.url)("../ext/setups.js");
const py = JSON.parse(fs.readFileSync(process.argv[2]));
const dir = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../supercomputer/hlscalp/data");
const files = fs.readdirSync(dir).filter(f => /^bv_BTCUSDT_1m_/.test(f)).sort();
const map = new Map(); for (const f of files) for (const r of JSON.parse(fs.readFileSync(path.join(dir, f)))) map.set(r[0], r);
const m1 = [...map.values()].sort((a, b) => a[0] - b[0]).map(r => ({ t: r[0], o: r[1], h: r[2], l: r[3], c: r[4] }));
const k15 = S.agg(m1, 15), k5 = S.agg(m1, 5), daily = S.agg(m1, 1440, false);
const ts = m1.map(b => b.t), bisect = t => { let lo = 0, hi = ts.length; while (lo < hi) { const m = (lo + hi) >> 1; if (ts[m] < t) lo = m + 1; else hi = m; } return lo; };
const flags = t => { const ip = Math.max(bisect(t) - 1, 0), iw = Math.min(bisect(S.weekStart(t)), ts.length - 1); const r = S.regime(daily, t, m1[ip].c, m1[iw].o);
  return { a: !!(r && r.a), b: !!(r && r.b), e_: !!(r && r.e), win: S.alexWindow(t).on }; };
let bad = 0; const close = (x, y) => x == null && y == null || Math.abs(x - y) <= 1e-6 * Math.max(1, Math.abs(y));
for (const [name, js] of [["r1", S.r1Signals(k15)], ["r2", S.r2Signals(m1, k5)]]) {
  const P = py[name]; let diff = 0;
  if (js.length !== P.length) { console.log(`FAIL ${name}: ${js.length} signals vs bearshorts ${P.length}`); bad++; }
  for (let k = 0; k < Math.min(js.length, P.length); k++) { const a = js[k], b = P[k], f = flags(a.t);
    const same = a.t === b.t && close(a.e, b.e) && close(a.stop, b.stop) && close(a.edge, b.edge) && f.a === b.a && f.b === b.b && f.e_ === b.e_ && f.win === b.win;
    if (!same && diff++ < 5) console.log(`  diff ${name} #${k}`, JSON.stringify({ js: { ...a, ...f, hi: undefined, lo: undefined, k5: undefined }, py: b })); }
  console.log(`${diff ? "FAIL" : "  ok"}  ${name}: ${js.length} signals, ${diff} differ from bearshorts.py (regime a/b/e and Alex window checked on each)`); bad += diff ? 1 : 0;
}
process.exit(bad ? 1 : 0);
