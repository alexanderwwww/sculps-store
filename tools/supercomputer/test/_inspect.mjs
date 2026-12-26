import { chromium } from "playwright";
const out = process.argv[2];
const b = await chromium.launch({ channel: "chromium" });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto("https://pro.kraken.com/app/trade/btc-usd", { waitUntil: "domcontentloaded", timeout: 60000 });
await p.waitForTimeout(20000);
await p.screenshot({ path: out + "/real.png" });
const info = await p.evaluate(() => {
  const r = (e) => { const b = e.getBoundingClientRect(); return [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)]; };
  const ifr = [...document.querySelectorAll("iframe")].map((f) => ({ src: f.src.slice(0, 150), id: f.id, name: f.name, rect: r(f) }));
  const cv = [...document.querySelectorAll("canvas")].map((c) => ({ rect: r(c), cls: c.className, parent: c.parentElement.className.slice(0, 80) })).filter(x=>x.rect[2]>50);
  const svgs = [...document.querySelectorAll("svg")].filter((s) => s.getBoundingClientRect().width > 300).map((s) => ({ rect: r(s), cls: s.className.baseVal }));
  return { title: document.title, ifr, cv, svgs };
});
console.log(JSON.stringify(info, null, 1));
for (const f of p.frames()) console.log("frame", f.url().slice(0, 150));
await b.close();
