// Research tool (not shipped): opens the REAL pro.kraken.com trade page signed out and records the order form DOM.
//   node test/inspect-real.mjs <outDir> [path]     e.g. /app/trade/btc-usd
import { chromium } from "playwright";
import { writeFileSync } from "node:fs";
const [out, path = "/app/trade/btc-usd"] = process.argv.slice(2);
const b = await chromium.launch({ channel: "chromium" });
const page = await b.newPage({ viewport: { width: 1440, height: 900 } });
await page.goto("https://pro.kraken.com" + path, { waitUntil: "domcontentloaded", timeout: 60000 });
await page.waitForTimeout(14000);
const tag = path.replace(/\W+/g, "_");
console.log("TITLE", await page.title(), "URL", page.url());
const form = async (name) => {
  const html = await page.evaluate(() => {
    const t = document.querySelector('[data-testid="buy-tab"]'); if (!t) return null;
    let n = t; for (let i = 0; i < 12 && n.parentElement; i++) { n = n.parentElement; if (n.querySelector('[data-testid="quantity-input"]') && n.querySelectorAll("button").length > 6 && /sign|buy|sell|long|short/i.test(n.innerText.split("\n").slice(-12).join(" "))) break; }
    return n.outerHTML;
  });
  if (html) writeFileSync(`${out}/${tag}-${name}.html`, html);
  const snip = await page.evaluate(() => { const f = document.querySelector('[data-testid="buy-tab"]')?.closest('form'); return f ? f.outerHTML : null; });
  if (snip) writeFileSync(`${out}/${tag}-${name}.form.html`, snip);
  await page.screenshot({ path: `${out}/${tag}-${name}.png` });
  const text = await page.evaluate(() => { const t = document.querySelector('[data-testid="buy-tab"]'); let n = t; for (let i = 0; i < 9 && n && n.parentElement; i++) n = n.parentElement; return n ? n.innerText : null; });
  console.log(`--- ${name} text:\n${text}`);
};
await form("0-default");
const click = async (sel) => { try { await page.click(sel, { timeout: 4000 }); await page.waitForTimeout(800); return true; } catch (e) { console.log("could not click", sel, e.message.split("\n")[0]); return false; } };
await click('[data-testid="market-order-tab"]'); await form("1-market");
await click('label[data-testid="checkbox-label"][aria-label="TP/SL"]'); await form("2-tpsl");
await click('[data-testid="sell-tab"]'); await form("3-sell");
const links = await page.evaluate(() => [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href")).filter((h) => /trade|prop|futures/i.test(h)).slice(0, 40));
console.log("LINKS", links.join(" "));
await b.close();
