import { chromium } from "playwright";
import { writeFileSync } from "node:fs";
const out = process.argv[2];
const b = await chromium.launch({ channel: "chromium" });
const page = await b.newPage({ viewport: { width: 1440, height: 900 } });
await page.goto("https://pro.kraken.com/app/trade/btc-usd", { waitUntil: "domcontentloaded", timeout: 60000 });
await page.waitForTimeout(15000);
await page.screenshot({ path: out + "/real-1.png" });
writeFileSync(out + "/real-1.html", await page.content());
console.log(await page.title());
const info = await page.evaluate(() => {
  const els = [...document.querySelectorAll("button, input, [role=tab], [role=checkbox], [role=switch], label, [role=radio], [role=button]")];
  return els.filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.x > 900; }).map(e => {
    const r = e.getBoundingClientRect();
    return [e.tagName, e.getAttribute("role"), (e.innerText||"").replace(/\s+/g," ").slice(0,40), e.getAttribute("aria-label"), e.getAttribute("data-testid"), e.getAttribute("name"), e.getAttribute("type"), e.getAttribute("placeholder"), e.getAttribute("aria-checked")||e.getAttribute("aria-selected"), Math.round(r.x), Math.round(r.y)].join(" | ");
  });
});
console.log(info.join("\n"));
await b.close();
