// prints the JS X Scalper's dir/signals/marks for the bars on stdin (used by test_degen.py to prove degen/xs.py identical)
import { xscalper } from "../../pine/xscalper.js";
const bars = JSON.parse(await new Promise((z) => { let s = ""; process.stdin.on("data", (d) => (s += d)); process.stdin.on("end", () => z(s)); }));
const r = xscalper(bars);
console.log(JSON.stringify({ dir: r.rows.map((x) => x.dir), signals: r.signals, marks: r.marks }));
