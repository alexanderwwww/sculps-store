const http = require("http");
const { chromium } = require("playwright");
(async () => {
  const worker = (await import("./worker.mjs")).default;
  const { makeSquare } = await import("./mock.mjs");
  let sq = makeSquare(); const realFetch = globalThis.fetch;
  globalThis.fetch = (u, i) => sq.fetch(u, i);
  const ENV = { GATE_HOST: "mysteriousarchive.com", GATE_CODE: "1", SQUARE_TOKEN: "TESTTOKEN", SQUARE_APP_ID: "sq0idp-test", SHOP: { fetch: async () => new Response("", { status: 404 }) } };
  let posts = 0;
  const srv = http.createServer(async (req, res) => {
    const chunks = []; for await (const c of req) chunks.push(c);
    if (req.method === "POST") posts++;
    const r = await worker.fetch(new Request("http://localhost:8799" + req.url, { method: req.method, headers: req.headers, body: req.method === "POST" ? Buffer.concat(chunks) : undefined }), ENV);
    res.writeHead(r.status, Object.fromEntries(r.headers)); res.end(Buffer.from(await r.arrayBuffer()));
  }).listen(8799);
  const FAKE_SDK = `window.Square={payments:function(a,l){window.__init=[a,l];return{card:async function(){return{attach:async function(s){var d=document.querySelector(s);d.innerHTML='<div style="border:1px solid #e4e1da;border-radius:10px;height:48px;display:flex;align-items:center;padding:0 14px;color:#9a968f;background:#fff">Card number  MM/YY  CVV</div>';},tokenize:async function(v){window.__verif=v;await new Promise(r=>setTimeout(r,300));return window.__tokFail?{status:"Invalid",errors:[{message:"Card number is not valid"}]}:{status:"OK",token:"cnon:fake"};}}}}}};`;
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 390, height: 844 } });
  await page.route("https://web.squarecdn.com/**", (r) => r.fulfill({ contentType: "application/javascript", body: FAKE_SDK }));
  await page.route("https://example.com/**", (r) => r.fulfill({ contentType: "image/svg+xml", body: '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10" fill="#c9a24a"/></svg>' }));
  const out = [];
  async function fresh(mode) { sq = makeSquare(mode); posts = 0; await page.goto("http://localhost:8799/pay/cocktail-ring"); await page.waitForFunction(() => !document.getElementById("pay").disabled); }
  async function fill() { await page.fill("#name", "Kim Minjun"); await page.fill("#email", "kim@example.com"); }
  // empty fields
  await fresh(); await page.click("#pay"); out.push(["empty name msg", await page.textContent("#msg"), posts === 0]);
  // decline then success with the same page
  await fresh({ decline: "CARD_DECLINED" }); await fill(); await page.click("#pay");
  await page.waitForFunction(() => /declined/.test(document.getElementById("msg").textContent));
  out.push(["decline msg", await page.textContent("#msg"), await page.isEnabled("#pay")]);
  await page.screenshot({ path: "sim-decline.png" });
  sq.mode.decline = null; await page.click("#pay"); await page.waitForSelector("#done:not([hidden])");
  out.push(["after decline then pay", await page.textContent("#done"), sq.payCount()]);
  await page.screenshot({ path: "sim-paid.png" });
  // double click -> one charge POST
  await fresh(); await fill(); await page.dblclick("#pay"); await page.click("#pay").catch(() => {});
  await page.waitForSelector("#done:not([hidden])");
  out.push(["double click posts/charges", posts, sq.payCount()]);
  out.push(["verification details", JSON.stringify(await page.evaluate(() => window.__verif)), JSON.stringify(await page.evaluate(() => window.__init))]);
  // pending then resolves on resend
  await fresh({ fail500: 2, createdBefore500: true }); await fill(); await page.click("#pay"); await page.waitForSelector("#done:not([hidden])", { timeout: 20000 });
  out.push(["pending -> paid", Object.keys(sq.payKeys).length, posts]);
  // tokenize fails -> no charge POST
  await fresh(); await page.evaluate(() => { window.__tokFail = true; }); await fill(); await page.click("#pay");
  await page.waitForFunction(() => /not valid/.test(document.getElementById("msg").textContent));
  out.push(["tokenize fail", await page.textContent("#msg"), sq.payCount()]);
  // form view for Alex
  await fresh(); await page.screenshot({ path: "sim-form.png", fullPage: true });
  for (const o of out) console.log(JSON.stringify(o));
  await b.close(); srv.close();
})().catch((e) => { console.log("ERR", e.stack); process.exit(1); });
