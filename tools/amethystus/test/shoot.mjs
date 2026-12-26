// Quick look: open the office in Chromium against live data, wait, screenshot. node test/shoot.mjs <url> <out.png> [waitSec]
import { chromium } from "playwright";
const [url, out, wait = "25"] = process.argv.slice(2);
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: "127.0.0.1,localhost" } : undefined;
const b = await chromium.launch({ proxy });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
const errs = []; p.on("pageerror", (e) => errs.push("pageerror " + e.message)); p.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await p.goto(url);
await p.waitForTimeout(+wait * 1000);
await p.screenshot({ path: out });
const s = await p.evaluate(() => { const S = window.__office; return { office: S.office, ticks: Object.keys(S.tick), bars: Object.keys(S.bars), pred: Object.keys(S.pred), news: S.news && (S.news.items?.[0]?.title || S.news.error), whales: S.facts.whales?.text, feed: S.feedMsgs, errors: S.errors.slice(0, 8), decision: S.decision, link: S.link, hot: S.hot.map((h) => h.key), barsErr: S.barsErr }; });
console.log(JSON.stringify(s, null, 1)); console.log("console errors:", errs.slice(0, 10));
await b.close();
