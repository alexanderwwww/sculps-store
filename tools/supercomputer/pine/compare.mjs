// Same candles, same signals: the JS port (xscalper.js, drawn on the charts) against the Python port (xscalper.py, used by
// the bots and edge-lab).   node compare.mjs [candles.json]
// The Python side is called as:  python3 xscalper.py <candles.json>  and prints {"signals":[{i, side, entry, sl, tp}],
// "marks":[{i, kind, side}]} for the same input ([{t, o, h, l, c, v}], oldest first).
import { xscalper } from "./xscalper.js";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url)), file = process.argv[2] || join(HERE, "fixture-btc-15m.json");
const bars = JSON.parse(readFileSync(file, "utf8")), js = xscalper(bars);
console.log(`JS: ${bars.length} candles, ${js.signals.length} signals, ${js.marks.length} R/TP marks`);
const PY = join(HERE, "xscalper.py");
if (!existsSync(PY)) { console.log("PENDING  xscalper.py is not there yet: nothing compared"); process.exit(2); }
const py = JSON.parse(execFileSync("python3", ["-I", PY, file]).toString());
const near = (a, b) => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a));
const sig = (a, b) => a.length === b.length && a.every((s, k) => s.i === b[k].i && s.side === b[k].side && near(s.entry, b[k].entry) && near(s.sl, b[k].sl) && near(s.tp, b[k].tp));
const mk = (a, b) => a.length === b.length && a.every((m, k) => m.i === b[k].i && m.kind === b[k].kind && m.side === b[k].side);
const okS = sig(js.signals, py.signals || []), okM = mk(js.marks, py.marks || []);
console.log(`${okS ? "  ok " : "FAIL "} signals ${js.signals.length} JS / ${(py.signals || []).length} Python`);
console.log(`${okM ? "  ok " : "FAIL "} R/TP marks ${js.marks.length} JS / ${(py.marks || []).length} Python`);
process.exit(okS && okM ? 0 : 1);
