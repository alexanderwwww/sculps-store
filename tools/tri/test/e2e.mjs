// tri e2e: loads the real extension in Chromium, injects it the way the toolbar button does, and drives every control.
import { chromium } from "playwright";
import fs from "fs";
import path from "path";
const SRC = path.resolve(new URL("../ext", import.meta.url).pathname);
// test copy: same files, plus host access, because a toolbar press (activeTab) cannot be clicked from a headless test
const EXT = "/tmp/tri-ext-test"; fs.rmSync(EXT, { recursive: true, force: true }); fs.cpSync(SRC, EXT, { recursive: true });
{ const m = JSON.parse(fs.readFileSync(EXT + "/manifest.json", "utf8")); m.host_permissions = ["<all_urls>"]; m.permissions.push("tabs"); fs.writeFileSync(EXT + "/manifest.json", JSON.stringify(m)); }
const OUT = process.env.OUT || "/tmp/tri-shots";
fs.mkdirSync(OUT, { recursive: true });
const fails = []; const ok = (c, m) => { console.log((c ? "OK   " : "FAIL ") + m); if (!c) fails.push(m); };

const page0 = `<!doctype html><html><body style="margin:0;background:#fff">
<canvas id=c width=1280 height=800></canvas><script>
const g=c.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,1280,800);g.strokeStyle='#eee';
for(let x=0;x<1280;x+=64){g.beginPath();g.moveTo(x,0);g.lineTo(x,800);g.stroke()}for(let y=0;y<800;y+=50){g.beginPath();g.moveTo(0,y);g.lineTo(1280,y);g.stroke()}
let p=420;for(let i=0;i<150;i++){const o=p,cl=o+(Math.sin(i/7)*9+Math.cos(i/3)*6);const h=Math.max(o,cl)+8,l=Math.min(o,cl)-8;
g.strokeStyle=g.fillStyle=cl>=o?'#089981':'#f23645';const x=20+i*8.4;g.beginPath();g.moveTo(x,800-h);g.lineTo(x,800-l);g.stroke();g.fillRect(x-3,800-Math.max(o,cl),6,Math.max(1,Math.abs(cl-o)));p=cl}
</script></body></html>`;

const ctx = await chromium.launchPersistentContext("", {
  headless: false, viewport: { width: 1280, height: 800 },
  args: ["--headless=new", `--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`],
});
let sw = ctx.serviceWorkers()[0] || await ctx.waitForEvent("serviceworker");
const page = await ctx.newPage();
await page.route("https://chart.test/", (r) => r.fulfill({ contentType: "text/html", body: page0 }));
await page.goto("https://chart.test/");
const press = () => sw.evaluate(async () => { const [t] = await chrome.tabs.query({ url: "https://chart.test/*" }); await chrome.scripting.executeScript({ target: { tabId: t.id }, files: ["tri.js"] }); });
await press();
await page.waitForTimeout(400);
const q = (sel) => page.evaluate((s) => { const r = document.getElementById("__tri_host")?.shadowRoot; const e = r?.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height, t: e.textContent }; }, sel);
ok(await page.evaluate(() => !!document.getElementById("__tri_host")), "toolbar press shows the triangle");
await page.screenshot({ path: `${OUT}/1-open.png` });

// glass is clear inside: the pixel at the triangle's center equals the page under it
const b0 = await q(".box");
const cx = Math.round(b0.x + b0.w / 2), cy = Math.round(b0.y + b0.h * 0.66);
const clearInside = await page.evaluate(([x, y]) => document.elementFromPoint(x, y)?.id === "c", [cx, cy]);
ok(clearInside, "inside is click-through to the chart (not drawing)");

// move by dragging the rim (left edge midpoint)
const rimPt = [b0.x + b0.w * 0.25 + 3, b0.y + b0.h * 0.5];
await page.mouse.move(...rimPt); await page.mouse.down(); await page.mouse.move(rimPt[0] - 200, rimPt[1] + 40, { steps: 6 }); await page.mouse.up();
const b1 = await q(".box");
ok(Math.abs(b1.x - (b0.x - 200)) < 3 && Math.abs(b1.y - (b0.y + 40)) < 3, `rim drag moves it (${(b1.x - b0.x).toFixed(0)},${(b1.y - b0.y).toFixed(0)})`);

// size: drag the corner dot out by 60/40
const s0 = await page.evaluate(() => { const r = document.getElementById("__tri_host").shadowRoot.querySelector(".h.s").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
await page.mouse.move(...s0); await page.mouse.down(); await page.mouse.move(s0[0] + 60, s0[1] + 40, { steps: 6 }); await page.mouse.up();
const rd1 = (await q(".rd")).t;
const b2 = await q(".box");
ok(b2.w > b1.w + 100 && b2.h > b1.h + 60, `corner dot resizes (${b1.w.toFixed(0)}x${b1.h.toFixed(0)} -> ${b2.w.toFixed(0)}x${b2.h.toFixed(0)})`);

// apex: drag the top dot up -> taller, apex angle smaller
const ap0 = parseFloat(rd1.match(/apex ([\d.]+)/)[1]);
const a0 = await page.evaluate(() => { const r = document.getElementById("__tri_host").shadowRoot.querySelector(".h.a").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
await page.mouse.move(...a0); await page.mouse.down(); await page.mouse.move(a0[0], a0[1] - 50, { steps: 5 }); await page.mouse.up();
const ap1 = parseFloat((await q(".rd")).t.match(/apex ([\d.]+)/)[1]);
ok(ap1 < ap0 - 3, `top dot changes the apex angle (${ap0} -> ${ap1})`);

// rotate with Shift: snaps to 15° steps
const r0 = await page.evaluate(() => { const r = document.getElementById("__tri_host").shadowRoot.querySelector(".h.r").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
const bb = await q(".box"), c0 = [bb.x + bb.w / 2, bb.y + bb.h / 2];
await page.keyboard.down("Shift");
await page.mouse.move(...r0); await page.mouse.down(); await page.mouse.move(c0[0] + 260, c0[1] - 120, { steps: 10 }); await page.mouse.up();
await page.keyboard.up("Shift");
const rot = parseFloat((await q(".rd")).t.match(/rot (-?[\d.]+)/)[1]);
ok(rot !== 0 && Math.abs(rot % 15) < 0.01, `rotate ring turns it, Shift snaps to 15° (rot ${rot})`);
await page.screenshot({ path: `${OUT}/2-rotated.png` });

// flips
const tr0 = await page.evaluate(() => document.getElementById("__tri_host").shadowRoot.querySelector(".box").style.transform);
const btn = async (k) => { const b = await q(`[data-k="${k}"]`); await page.mouse.click(b.x + b.w / 2, b.y + b.h / 2); };
await btn("fy");
const tr1 = await page.evaluate(() => document.getElementById("__tri_host").shadowRoot.querySelector(".box").style.transform);
ok(/scale\(1, -1\)/.test(tr1) && tr1 !== tr0, "⇵ flips it upside down");
await btn("fx");
ok(/scale\(-1, -1\)/.test(await page.evaluate(() => document.getElementById("__tri_host").shadowRoot.querySelector(".box").style.transform)), "⇋ flips it left/right");
await btn("zero"); await btn("fx"); await btn("fy");
ok(/rot 0\.0°/.test((await q(".rd")).t), "0° puts the rotation back");

// draw two lines inside, one with Shift (snaps to 15° on screen); their tags show the angle
await btn("draw");
const bx = await q(".box"), mid = [bx.x + bx.w / 2, bx.y + bx.h * 0.7];
await page.mouse.move(mid[0] - 60, mid[1] + 30); await page.mouse.down(); await page.mouse.move(mid[0] + 50, mid[1] - 40, { steps: 8 }); await page.mouse.up();
await page.keyboard.down("Shift");
await page.mouse.move(mid[0] - 50, mid[1] - 10); await page.mouse.down(); await page.mouse.move(mid[0] + 70, mid[1] + 25, { steps: 8 }); await page.mouse.up();
await page.keyboard.up("Shift");
const tagsTxt = await page.evaluate(() => [...document.getElementById("__tri_host").shadowRoot.querySelectorAll(".tag")].map((t) => t.textContent));
const exp1 = Math.atan2(70, 110) * 180 / Math.PI;
ok(tagsTxt.length === 2, `two lines drawn: ${tagsTxt.join("  ")}`);
ok(tagsTxt[0] && tagsTxt[0].startsWith("↗") && Math.abs(parseFloat(tagsTxt[0].slice(2)) - exp1) < 0.6, `line 1 angle is the real screen angle (expected ↗ ${exp1.toFixed(1)}°)`);
ok(tagsTxt[1] && tagsTxt[1].startsWith("↘") && Math.abs(parseFloat(tagsTxt[1].slice(2)) % 15) < 0.2, "Shift line snaps to a 15° angle");
await page.screenshot({ path: `${OUT}/3-lines.png` });

// lines stay inside and turn with the triangle; tags stay upright
const rr = await page.evaluate(() => { const r = document.getElementById("__tri_host").shadowRoot.querySelector(".h.r").getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; });
await btn("draw");
const bb2 = await q(".box"), cc = [bb2.x + bb2.w / 2, bb2.y + bb2.h / 2];
await page.mouse.move(...rr); await page.mouse.down(); await page.mouse.move(cc[0] + 300, cc[1] - 60, { steps: 10 }); await page.mouse.up();
const tags2 = await page.evaluate(() => [...document.getElementById("__tri_host").shadowRoot.querySelectorAll(".tag")].map((t) => t.textContent));
ok(tags2.length === 2 && tags2[0] !== tagsTxt[0], `lines turn with the triangle, angles update (${tags2.join("  ")})`);
await page.screenshot({ path: `${OUT}/4-turned-lines.png` });

// undo, clear
await btn("undo");
ok((await page.evaluate(() => document.getElementById("__tri_host").shadowRoot.querySelectorAll(".tag").length)) === 1, "↶ removes the last line");
await btn("clear");
ok((await page.evaluate(() => document.getElementById("__tri_host").shadowRoot.querySelectorAll(".tag").length)) === 0, "⌫ clears all lines");

// toolbar press again hides; press again brings it back where it was (saved per site)
const before = await q(".box");
await press(); await page.waitForTimeout(200);
ok(!(await page.evaluate(() => !!document.getElementById("__tri_host"))), "second press hides it");
await press(); await page.waitForTimeout(400);
const after = await q(".box");
ok(after && Math.abs(after.x - before.x) < 2 && Math.abs(after.w - before.w) < 2, "third press brings it back where it was");
await page.screenshot({ path: `${OUT}/5-back.png` });

// dark page: still visible
await page.evaluate(() => { document.body.style.background = "#0b0e14"; const g = c.getContext("2d"); g.globalCompositeOperation = "difference"; g.fillStyle = "#fff"; g.fillRect(0, 0, 1280, 800); });
await page.screenshot({ path: `${OUT}/6-dark.png` });

const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
await page.waitForTimeout(200);
ok(errs.length === 0, "no page errors");
await ctx.close();
console.log(fails.length ? `\n${fails.length} FAILED` : "\nALL OK");
process.exit(fails.length ? 1 : 0);
