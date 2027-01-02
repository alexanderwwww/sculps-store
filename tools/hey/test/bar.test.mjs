// The bar page itself (the real file the app loads), in Chromium: every control posts the right message, every
// state renders, and screenshots over a busy light desktop and a busy dark one to LOOK at (flip-ui: never judge
// glass over a kind background).
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { readFileSync, mkdirSync } from "node:fs";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const here = dirname(fileURLToPath(import.meta.url));
const BAR = readFileSync(join(here, "../src/bar.html"), "utf8");
const SHOTS = process.env.HEY_SHOTS || join(here, "../dist/shots");
mkdirSync(SHOTS, { recursive: true });

let fails = 0, oks = 0;
const ok = (c, m) => { if (c) { oks++; console.log("  ok  " + m); } else { fails++; console.log("FAIL  " + m); } };
const browser = await chromium.launch();

// controls
{
  const p = await browser.newPage({ viewport: { width: 480, height: 60 } });
  await p.setContent(BAR);
  const msgs = async () => p.evaluate(() => (window.__barOut || []).map((m) => m.type));
  ok((await msgs()).includes("ready"), "says ready on load");
  await p.click("#mic"); await p.click("#menu"); await p.click("#quit"); await p.click("#line");
  await p.mouse.move(400, 30); await p.mouse.down(); await p.mouse.up();
  const m = await msgs();
  for (const t of ["mic", "menu", "quit", "line"]) ok(m.includes(t), `click → ${t}`);
  await p.evaluate(() => heyBar.set({ build: 7, always: true, state: "listening", line: "listening…" }));
  const s = await p.evaluate(() => heyBar.state());
  ok(s.build === "b7" && /always/.test(s.cls) && /listening/.test(s.cls) && s.line === "listening…", "state, build and always-listen show: " + JSON.stringify(s));
  await p.click("#exp");
  ok((await p.evaluate(() => (window.__barOut || []).find((x) => x.type === "expand" && x.open === true))) != null, "expand posts open:true");
  await p.close();
}

// looks: the same file over clutter, light and dark, in each state
const clutter = (dark) => `
  <div style="position:fixed;inset:0;background:${dark ? "#101318" : "#f4f4f6"};overflow:hidden;font:12px sans-serif;color:${dark ? "#ccd" : "#223"}">
    ${Array.from({ length: 40 }, (_, i) => `<div style="position:absolute;left:${(i * 53) % 560}px;top:${(i * 37) % 360}px;width:140px;padding:6px;
      background:${["#e74c3c", "#3498db", "#2ecc71", "#f1c40f", dark ? "#334" : "#fff"][i % 5]};opacity:.85;border-radius:6px">window ${i} · some text, lines and numbers 12,345.67</div>`).join("")}
    <div style="position:absolute;left:0;right:0;top:150px;height:60px;background:repeating-linear-gradient(90deg,#000 0 8px,#fff 8px 16px);opacity:.5"></div>
  </div>`;
for (const dark of [false, true]) {
  for (const [state, line] of [["idle", "hey · ⌘ Caps Lock to talk"], ["listening", "listening… what's the balance on mffu"], ["speaking", "The store is up and the checkout answers."], ["needs", "⌘ Caps Lock needs one permission: click here, then switch on HeyShell (⌥ Space works now)"]]) {
    const p = await browser.newPage({ viewport: { width: 560, height: 360 }, deviceScaleFactor: 2 });
    const frame = BAR.replace("<body>", `<body>${clutter(dark)}<div style="position:absolute;left:40px;top:130px;width:480px;height:60px">`).replace("</body>", "</div></body>");
    await p.setContent(frame);
    await p.evaluate(([state, line]) => heyBar.set({ state, line, build: 1, hint: state === "needs", always: state === "listening" }), [state, line]);
    await p.waitForTimeout(300);
    await p.screenshot({ path: join(SHOTS, `bar-${dark ? "dark" : "light"}-${state}.png`), clip: { x: 20, y: 110, width: 520, height: 100 } });
    await p.close();
  }
}
// open (the full answer)
{
  const p = await browser.newPage({ viewport: { width: 560, height: 420 }, deviceScaleFactor: 2 });
  await p.setContent(BAR.replace("<body>", `<body>${clutter(true)}<div style="position:absolute;left:40px;top:40px;width:480px;height:340px">`).replace("</body>", "</div></body>"));
  await p.evaluate(() => heyBar.set({ state: "speaking", line: "Done: lens build 2 is live.", more: "Done: lens build 2 is live.\nThe path draws in the empty space, the glass stays on the chart.\nIt will mostly say NO TRADE.", open: true, build: 1 }));
  await p.waitForTimeout(300);
  await p.screenshot({ path: join(SHOTS, "bar-dark-open.png") });
  await p.close();
}
await browser.close();
console.log(fails ? `${fails} FAILED, ${oks} ok` : `ALL OK (${oks}) · shots in ${SHOTS}`);
process.exit(fails ? 1 : 0);
