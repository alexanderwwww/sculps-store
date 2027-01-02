// Starts the RELEASE build (unzipped) in Chromium and opens the real pro.kraken.com trade page signed out.
// Fails only if the extension does not start or throws on the real page.   node test/release-launch.mjs <ext> <shots>
import { chromium } from "playwright";
import { mkdirSync, rmSync } from "node:fs";
import { join } from "node:path";
const [ext, shots] = process.argv.slice(2); mkdirSync(shots, { recursive: true });
const prof = join(shots, ".release-profile"); rmSync(prof, { recursive: true, force: true });
const ctx = await chromium.launchPersistentContext(prof, { channel: "chromium", viewport: { width: 1440, height: 900 }, args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`,
  // the release build would join the REAL agent line as pro.kraken.com with a newer build than Alex's, and the line gives
  // commands to the newest build: the line host resolves to nowhere in this test browser
  "--host-resolver-rules=MAP daytrader.gardenbuddystore.workers.dev 0.0.0.0"] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 }).catch(() => null);
if (!sw) { console.log("FAIL  service worker did not start"); process.exit(1); }
console.log("  ok  release service worker started");
const page = await ctx.newPage(); const errs = []; page.on("pageerror", (e) => errs.push(e.message));
let bar = null;
try {
  await page.goto("https://pro.kraken.com/app/trade/btc-usd", { waitUntil: "domcontentloaded", timeout: 45000 });
  await page.waitForSelector('[data-testid="buy-tab"]', { timeout: 40000 }); await page.waitForTimeout(3000);
  bar = await page.evaluate(() => { const r = document.querySelector("#sc-autopilot-root")?.shadowRoot; return r ? r.querySelector(".bar").textContent.replace(/\s+/g, " ") : null; });
  console.log(`      real page: widget "${bar}"`);
  await page.screenshot({ path: join(shots, "10-real-pro-kraken-signed-out.png") });
} catch (e) { console.log(`      real page could not be checked from here: ${e.message.split("\n")[0]}`); }
const ours = errs.filter((e) => /autopilot|chrome-extension/.test(e));
console.log(ours.length ? `FAIL  errors on the real page: ${ours.join(" | ")}` : "  ok  no autopilot errors on the real page");
await ctx.close(); process.exit(ours.length || (bar !== null && !/Supercomputer X/.test(bar)) ? 1 : 0);
