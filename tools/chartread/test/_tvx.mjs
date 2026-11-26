import { chromium } from "playwright";
const [, , url, wait] = process.argv;
const b = await chromium.launch({ channel: "chromium", headless: true });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto(url, { waitUntil: "domcontentloaded" }); await p.waitForTimeout(+wait || 12000);
for (const f of p.frames()) {
  const r = await f.evaluate(async () => {
    const api = [window.TradingViewApi, window.tradingViewApi].find(x => x && typeof x.activeChart === "function"); if (!api) return null;
    const c = api.activeChart(), ts = c.getTimeScale(), out = { res: c.resolution(), vr: c.getVisibleRange(), ro: ts.rightOffset(), bs: ts.barSpacing(), w: ts.width() };
    try { out.vbr = c.getVisibleBarsRange(); } catch (e) { out.vbre = String(e).slice(0, 80); }
    try { out.ct = [0, 200, ts.width() - 1].map(x => ts.coordinateToTime(x)); } catch (e) { out.cte = String(e).slice(0, 80); }
    try { const s = c.getSeries(); out.sm = Object.getOwnPropertyNames(Object.getPrototypeOf(s)).filter(k => /bar|data|last/i.test(k)); } catch (e) { out.se = String(e).slice(0, 80); }
    try { out.tsm = Object.getOwnPropertyNames(Object.getPrototypeOf(ts)); } catch (e) {}
    return out;
  }).catch(e => ({ err: String(e).slice(0, 100) }));
  if (r) console.log(f.url().slice(0, 60), JSON.stringify(r));
}
await b.close();
