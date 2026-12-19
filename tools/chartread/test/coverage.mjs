// How often Alex's own markets find look-alikes: the newest 15m candles of Hyperliquid xyz:XYZ100 and xyz:GOLD (live), every
// 20th window, his selection sizes 40/60/100, against the memory the extension ships. Fails if fewer than half of the windows
// get 8+ aligned matches at 90%.   node test/coverage.mjs MEM_DIR
import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const CR = createRequire(import.meta.url)("../ext/engine.js");
const DIR = process.argv[2], b = fs.readFileSync(path.join(DIR, "mem.bin"));
const ix = CR.memIndex({ bin: b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), meta: JSON.parse(fs.readFileSync(path.join(DIR, "mem.json"))) });
let bad = 0;
for (const coin of ["xyz:XYZ100", "xyz:GOLD"]) {
  const j = await (await fetch("https://api.hyperliquid.xyz/info", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ type: "candleSnapshot", req: { coin, interval: "15m", startTime: Date.now() - 4000 * 9e5 } }) })).json();
  const bars = j.map(c => ({ t: c.t, o: +c.o, h: +c.h, l: +c.l, c: +c.c, v: +c.v })).filter(x => !(x.h === x.l && x.v === 0));
  for (const N of [40, 60, 100]) {
    const n = []; for (let k = 0; k < 40; k++) { const e = bars.length - 2 - k * 20, sel = bars.slice(e - N + 1, e + 1); n.push(CR.alignAll([ix], sel, { tq: sel[N - 1].t }).matches.length); }
    const ge8 = n.filter(x => x >= 8).length, zero = n.filter(x => !x).length; n.sort((x, y) => x - y);
    const okk = ge8 >= n.length / 2; if (!okk) bad++;
    console.log(`  ${okk ? "ok" : "FAIL"}  ${coin} 15m, ${N} candles: 8+ matches in ${ge8}/${n.length} windows, none in ${zero}, median ${n[n.length >> 1]}`);
  }
}
process.exit(bad ? 1 : 0);
