// Screenshots of the v2 world (office + radar + home), live data, Chromium, deviceScaleFactor 1.
//   node test/shoot-v2.mjs [outDir=shots/v2] [only=name,name]
// Starts serve.mjs, opens each view, moves the world clock (window.__clock.offset) to a moment that shows what the view
// is about (Alex and Perla are a pure function of the clock), waits for live data, saves a PNG, prints console errors.
import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const out = path.resolve(ROOT, process.argv[2] || "shots/v2"); mkdirSync(out, { recursive: true });
const only = (process.argv[3] || "").split(",").filter(Boolean);
const port = 8762, base = `http://127.0.0.1:${port}/amethystus/`;
const srv = spawn(process.execPath, [path.join(ROOT, "serve.mjs"), String(port)], { stdio: ["ignore", "pipe", "inherit"], env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
await new Promise((r) => srv.stdout.on("data", (d) => /office:/.test(String(d)) && r()));
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: "127.0.0.1,localhost" } : undefined;
const browser = await chromium.launch({ proxy });

// at: a predicate on worldAt(t) (as source), checked a few seconds ahead so the moment is still on screen at the shot
const VIEWS = [
  { name: "office", vp: [1920, 1080], at: "w.atDesk && w.perla.act === 'makeup' && !w.perla.moving" },
  { name: "office-smoke", vp: [1920, 1080], at: "w.smoke === 2", ahead: 0 },
  { name: "radar", vp: [1440, 900], at: "w.alex.room === 'radar' && w.alex.act === 'watch' && !w.alex.moving" },
  { name: "home", vp: [1920, 1080], at: "w.couple && w.couple.mode === 'movies' && !w.couple.kiss" },
  { name: "delivery", vp: [1920, 1080], at: "w.courier && w.courier.bag && !w.courier.handing && w.courier.y < 200 && w.courier.y > 150", ahead: 0 },
  { name: "food", vp: [1920, 1080], at: "w.couple && w.couple.mode === 'eat' && w.food && w.food.id === 'pizza' && !w.couple.kiss" },
  { name: "food-charcuterie", vp: [1440, 900], at: "w.couple && w.couple.mode === 'eat' && w.food && w.food.id === 'charcuterie'" },
  { name: "sleep", vp: [1440, 900], at: "w.sleep" },
  { name: "phone", vp: [390, 844], full: true, at: "w.atDesk && w.perla.act === 'tiktok' && !w.perla.moving" },
  { name: "phone-perla", q: "&who=perla", vp: [390, 844], full: true, at: "w.couple && w.couple.mode === 'eat' && w.food" },
  { name: "phone-perla-top", q: "&who=perla", vp: [390, 844], at: "w.perla.act === 'skincare' && !w.perla.moving && w.island" },
  // a button pressed on the other screen (played locally, ?house=off): the toast, Alex leaving his desk, then the cuddle
  { name: "button-walk-home", q: "&house=off", vp: [1920, 1080], at: "w.atDesk", late: { who: "perla", action: "cuddle", ago: 1.2 } },
  { name: "button-cuddle", q: "&house=off&who=perla", vp: [390, 844], at: "w.atDesk", late: { who: "alex", action: "cuddle", ago: 40 } },
];
const allErrors = [];
for (const v of VIEWS) {
  if (only.length && !only.includes(v.name)) continue;
  const ctx = await browser.newContext({ viewport: { width: v.vp[0], height: v.vp[1] }, deviceScaleFactor: 1 });
  const page = await ctx.newPage(); const errs = [];
  page.on("pageerror", (e) => errs.push(`pageerror ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !/favicon/.test(m.text())) errs.push(m.text()); });
  await page.goto(base + "?watcher=off" + (v.q || ""));
  await page.waitForFunction(() => window.__office && window.__office.world && window.__office.tick.BTC, null, { timeout: 60000 }).catch(() => errs.push("timeout waiting for world"));
  await page.waitForTimeout(10000); // live data, radar read, desks typing
  const found = await page.evaluate(async ({ at, ahead }) => {
    const m = await import("./src/world.js"), ok = new Function("w", `return !!(${at})`), lead = ahead ?? 3;
    for (let off = 0; off < 4 * 86400e3; off += 1000) { const t = (Date.now() + window.__house.offset + off) / 1000; if ([0, lead].every((d) => ok(m.worldAt(t + d, window.__house.events)))) { window.__clock.offset = off; return off; } }
    return null;
  }, { at: v.at, ahead: v.ahead });
  if (found == null) errs.push(`no moment found for ${v.at}`);
  if (v.late) await page.evaluate((e) => { const H = window.__house; H.loadedAt = 0; H.inject({ id: `late-${e.action}`, at: (Date.now() + H.offset + window.__clock.offset) - e.ago * 1000, who: e.who, action: e.action }); }, v.late);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(out, `${v.name}.png`), fullPage: !!v.full });
  const st = await page.evaluate(() => { const S = window.__office, w = S.world; return { alex: `${w.alex.room} ${w.alex.act} ${w.alex.pose}`, perla: `${w.perla.room} ${w.perla.act} ${w.perla.pose}`, couple: w.couple && w.couple.label, food: w.food && w.food.id, island: w.island, courier: !!w.courier, cam: w.cam && w.cam.caption, who: [document.querySelector("#who-alex span").textContent, document.querySelector("#who-perla span").textContent], radar: S.radar.ok ? `${S.radar.read} read` : "no data", errors: S.errors.slice(0, 5), scroll: [document.documentElement.scrollWidth, innerWidth], buttons: [...document.querySelectorAll("button.hb")].filter((b) => { const r = b.getBoundingClientRect(); return r.width > 20 && r.bottom <= innerHeight + scrollY && r.right <= innerWidth; }).length, toast: document.querySelector("#toast.show")?.textContent || null }; });
  console.log(v.name, JSON.stringify(st), errs.length ? `ERRORS: ${errs.slice(0, 5).join(" | ")}` : "no console errors");
  allErrors.push(...errs);
  await ctx.close();
}
await browser.close(); srv.kill();
console.log(allErrors.length ? `${allErrors.length} console errors` : "all views: no console errors");
process.exit(allErrors.length ? 1 : 0);
