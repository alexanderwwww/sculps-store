// After EVERY daytrader deploy (audit 24 Nov 2026): the phone pad died on load with "__name is not defined" and Alex thought
// his laptop was dead. The deploy assumed "it bundled, so the page runs". This loads each served page in a real browser and
// fails on any page error. Read-only: it only opens the pages (the pad shows a picture, it never clicks for Alex).
//   node tools/daytrader/test/pad-load.mjs [base url] [seconds]      exit 1 = do not tell Alex it is live
import { chromium } from "playwright";
const base = (process.argv[2] || "https://daytrader.gardenbuddystore.workers.dev").replace(/\/$/, "");
const secs = Number(process.argv[3] || 20);
const pages = ["/pad", "/five"];
const browser = await chromium.launch();
let bad = 0;
for (const p of pages) {
  const page = await browser.newPage(); const errs = [];
  page.on("pageerror", (e) => errs.push(String(e.message || e)));
  let status = 0;
  try { status = (await page.goto(base + p, { waitUntil: "load", timeout: 30000 }))?.status() || 0; }
  catch (e) { errs.push("load: " + e.message); }
  await page.waitForTimeout(secs * 1000);
  const ok = status === 200 && errs.length === 0;
  bad += !ok;
  console.log(`${ok ? "  ok" : "FAIL"} ${p} status ${status}, ${errs.length} page error(s)${errs.length ? ": " + errs.slice(0, 3).join(" | ") : ""}`);
  await page.close();
}
await browser.close();
process.exit(bad ? 1 : 0);
