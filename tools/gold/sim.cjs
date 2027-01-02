const { chromium, devices } = require("playwright");
const U = "https://gold.gardenbuddystore.workers.dev/";
(async () => {
  const b = await chromium.launch();
  const out = (...a) => console.log(...a);
  for (const mode of ["laptop", "phone"]) {
    const ctx = mode === "phone" ? await b.newContext({ ...devices["iPhone 13"] }) : await b.newContext({ viewport: { width: 1360, height: 900 } });
    const p = await ctx.newPage(); const errs = [];
    p.on("pageerror", e => errs.push(e.message)); p.on("console", m => { if (m.type() === "error") errs.push(m.text()); });
    await p.goto(U, { waitUntil: "load" }); await p.evaluate(() => localStorage.clear());
    await p.goto(U, { waitUntil: "load" });
    await p.waitForFunction(() => document.querySelector("#sP").textContent !== "…" && document.querySelectorAll(".day").length > 5, null, { timeout: 30000 });
    await p.waitForTimeout(1500);
    out(mode, "stats", await p.textContent("#sP"), await p.textContent("#sW"), await p.textContent("#sD"), "| days", await p.locator(".day").count(), "| title", (await p.textContent("#botTitle")).slice(0, 80));
    out(mode, "trades listed", await p.locator("#tradeList div").count());
    await p.screenshot({ path: `goldsite/${mode}-bot.png` });
    // training: draw a line and a long position, send
    await p.click("#tTrain"); await p.waitForFunction(() => document.querySelector("#tDay").value, null, { timeout: 30000 }); await p.waitForTimeout(1500);
    const box = await p.locator("#trWrap").boundingBox();
    const drag = async (tool, x0, y0, x1, y1) => {
      await p.click(`.tool[data-t=${tool}]`);
      const X = f => box.x + box.width * f, Y = f => box.y + box.height * f;
      await p.mouse.move(X(x0), Y(y0)); await p.mouse.down(); await p.mouse.move(X((x0 + x1) / 2), Y((y0 + y1) / 2), { steps: 4 }); await p.mouse.move(X(x1), Y(y1), { steps: 4 }); await p.mouse.up();
    };
    if (mode === "phone") {
      // real touch events through CDP
      await p.click(".tool[data-t=trend]");
      const cdp = await ctx.newCDPSession(p); const X = f => box.x + box.width * f, Y = f => box.y + box.height * f;
      await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: X(.2), y: Y(.3) }] });
      for (let i = 1; i <= 6; i++) await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: X(.2 + .1 * i), y: Y(.3 + .05 * i) }] });
      await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
      await drag("short", .6, .4, .75, .65);
    } else {
      await drag("trend", .2, .3, .7, .6); await drag("long", .5, .6, .7, .3); await drag("box", .3, .2, .45, .5); await drag("brush", .1, .8, .3, .7);
    }
    await p.click(".tool[data-t=cursor]");
    const n = await p.evaluate(() => tr.drawings.length);
    await p.fill("#msgText", `TEST ${mode}: simulation drawing, please ignore`);
    await p.screenshot({ path: `goldsite/${mode}-train.png` });
    await p.click("#send"); await p.waitForFunction(() => document.querySelector("#msgText").value === "", null, { timeout: 20000 });
    const m = await (await p.request.get(U + "api/messages?limit=1")).json();
    out(mode, "drawn", n, "| saved msg", m[0].id, m[0].author, m[0].text, "| drawings", m[0].drawings.map(d => d.type + ":" + d.pts.map(q => q.p.toFixed(1)).join("/")).join(" "), "| range", new Date(m[0].t_from).toISOString(), "→", new Date(m[0].t_to).toISOString());
    // open it back on the chart
    await p.waitForTimeout(800); await p.locator(".msg .open").first().click(); await p.waitForTimeout(1200);
    out(mode, "reopened drawings", await p.evaluate(() => tr.drawings.length));
    out(mode, "errors", JSON.stringify(errs).slice(0, 400));
    await ctx.close();
  }
  await b.close();
})().catch(e => { console.log("FAIL", e.message); process.exit(1); });
