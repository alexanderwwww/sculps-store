// Screenshots of the v2 world (office + radar + home), live data, Chromium, deviceScaleFactor 1.
//   node test/shoot-v2.mjs [outDir=shots/v2] [only=name,name]
// Starts serve.mjs, opens each view, waits for live data, saves a PNG, prints console errors and what is on screen.
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const out = path.resolve(ROOT, process.argv[2] || "shots/v2"); mkdirSync(out, { recursive: true });
const only = (process.argv[3] || "").split(",").filter(Boolean);
const port = 8762, base = `http://127.0.0.1:${port}/amethystus/`;
const srv = spawn(process.execPath, [path.join(ROOT, "serve.mjs"), String(port)], { stdio: ["ignore", "pipe", "inherit"] });
await new Promise((r) => srv.stdout.on("data", (d) => /office:/.test(String(d)) && r()));
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: "127.0.0.1,localhost" } : undefined;
const browser = await chromium.launch({ proxy });

// inject: events played locally (?house=off), at seconds relative to now (negative = already happened)
const VIEWS = [
  { name: "office", q: "?watcher=off", vp: [1920, 1080] },
  { name: "radar", q: "?watcher=off", vp: [1440, 900] },
  { name: "home", q: "?watcher=off&house=off", vp: [1920, 1080], inject: [{ action: "movies", ago: 75, who: "alex" }] },
  { name: "cuddle", q: "?watcher=off&house=off", vp: [1920, 1080], inject: [{ action: "cuddle", ago: 70, who: "perla" }], toast: { who: "perla", action: "cuddle" } },
  { name: "toast-walk-home", q: "?watcher=off&house=off", vp: [1440, 900], atDesk: true, inject: [{ action: "cuddle", ago: 3, who: "perla" }] },
  { name: "phone", q: "?watcher=off", vp: [390, 844], full: true },
  { name: "phone-perla", q: "?watcher=off&who=perla", vp: [390, 844], full: true },
  { name: "phone-perla-top", q: "?watcher=off&who=perla&house=off", vp: [390, 844], inject: [{ action: "makeup", ago: 40, who: "perla" }] },
  { name: "food", q: "?watcher=off&house=off", vp: [1440, 900], inject: [{ action: "food", ago: 9, who: "perla" }] },
  { name: "sleep", q: "?watcher=off&house=off", vp: [1440, 900], inject: [{ action: "sleep", ago: 100, who: "alex" }] },
];
const allErrors = [];
for (const v of VIEWS) {
  if (only.length && !only.includes(v.name)) continue;
  const ctx = await browser.newContext({ viewport: { width: v.vp[0], height: v.vp[1] }, deviceScaleFactor: 1 });
  const page = await ctx.newPage(); const errs = [];
  page.on("pageerror", (e) => errs.push(`pageerror ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !/favicon/.test(m.text())) errs.push(m.text()); });
  await page.goto(base + v.q);
  await page.waitForFunction(() => window.__office && window.__office.world && window.__office.tick.BTC, null, { timeout: 60000 }).catch(() => errs.push("timeout waiting for world"));
  if (v.atDesk) { // move the world clock to a moment Alex sits at his desk, so the walk home is seen from the start
    await page.evaluate(async () => { const H = window.__house, m = await import("./src/world.js"); let off = 0; while (!m.worldAt((Date.now() + off) / 1000, []).atDesk && off < 4 * 3600e3) off += 10000; H.offset = off; });
  }
  if (v.inject) await page.evaluate((list) => { const H = window.__house; for (const e of list) H.inject({ id: `t-${e.action}-${Math.random()}`, at: Date.now() + H.offset - e.ago * 1000, who: e.who, action: e.action }); }, v.inject);
  if (v.toast) await page.evaluate((e) => { const H = window.__house; H.loadedAt = 0; H.inject({ id: `toast-${Math.random()}`, at: Date.now() + H.offset - 1000, who: e.who, action: e.action }); }, v.toast);
  await page.waitForTimeout(v.inject ? 9000 : 16000);
  if (v.name === "toast-walk-home") await page.evaluate(() => { const H = window.__house; H.loadedAt = 0; H.inject({ id: "toast2", at: Date.now() + H.offset - 4000, who: "perla", action: "cuddle" }); });
  if (v.name === "toast-walk-home") await page.waitForTimeout(1200);
  const file = path.join(out, `${v.name}.png`);
  await page.screenshot({ path: file, fullPage: !!v.full });
  const st = await page.evaluate(() => { const S = window.__office, w = S.world; return { alex: `${w.alex.room} ${w.alex.act} ${w.alex.pose}`, perla: `${w.perla.room} ${w.perla.act} ${w.perla.pose}`, couple: w.couple && w.couple.mode, cam: w.cam && w.cam.kind, desk: w.atDesk, radar: S.radar.ok ? `${S.radar.read} read, ${S.radar.longs.length} longs` : "no data", errors: S.errors.slice(0, 5), scroll: [document.documentElement.scrollWidth, innerWidth] }; });
  console.log(v.name, JSON.stringify(st), errs.length ? `ERRORS: ${errs.slice(0, 5).join(" | ")}` : "no console errors");
  allErrors.push(...errs);
  await ctx.close();
}
await browser.close(); srv.kill();
console.log(allErrors.length ? `${allErrors.length} console errors` : "all views: no console errors");
