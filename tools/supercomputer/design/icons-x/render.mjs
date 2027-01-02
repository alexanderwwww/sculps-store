// Supercomputer X icon: renders the candidates' contact sheet and the chosen icon's PNGs with Chromium.
//   node render.mjs sheet <out.png>        all three candidates at 128/48/16 on light and dark Chrome toolbars
//   node render.mjs icons <candidate.svg>  icon-16/32/48/128.png next to this file
import { chromium } from "playwright";
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url)), C = join(HERE, "candidates");
const [mode, arg] = process.argv.slice(2);
const b = await chromium.launch();
if (mode === "sheet") {
  const p = await b.newPage({ viewport: { width: 1200, height: 420 } });
  await p.goto("file://" + C + "/sheet.html"); await p.waitForTimeout(500); await p.screenshot({ path: arg, fullPage: true });
} else {
  const svg = readFileSync(arg, "utf8");
  for (const n of [16, 32, 48, 128]) {
    const p = await b.newPage({ viewport: { width: n, height: n } });
    await p.setContent(`<html><body style="margin:0;background:transparent">${svg.replace("<svg ", `<svg width="${n}" height="${n}" `)}</body></html>`);
    await p.screenshot({ path: join(HERE, `icon-${n}.png`), omitBackground: true, clip: { x: 0, y: 0, width: n, height: n } }); await p.close();
  }
}
await b.close();
