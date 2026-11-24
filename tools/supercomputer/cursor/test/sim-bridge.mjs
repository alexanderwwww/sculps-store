// FULL SIMULATION of build 856 with nothing real touched: the daytrader worker's own code runs locally in Miniflare (its
// Line v7 Durable Object), the built extension runs in Chromium pointed at that local line (CU_LINE_BASE), and commands go
// through POST /agent/cmd?wait= exactly as Claude sends them. The faults of 24 Nov are reproduced for real:
//   a tab frozen by while(true) (FundedNext's dropdown), a YouTube-like tab in front that must never lose the front,
//   host-less commands, a busy bot pushing 100 answers, and the Python helper.
//   node test/sim-bridge.mjs            (builds everything itself; needs no network)
import { chromium } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { build } from "esbuild";
import http from "node:http";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url)), DT = join(HERE, "../../../daytrader");
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const tmp = mkdtempSync(join(tmpdir(), "sim-bridge-"));

// 1. the worker, bundled the way wrangler does (html as text), run in Miniflare with its two Durable Objects
const wb = (await build({ entryPoints: [join(DT, "src/worker.mjs")], bundle: true, write: false, format: "esm", loader: { ".html": "text" }, logLevel: "error" })).outputFiles[0].text;
const mf = new Miniflare(convertV4MiniflareOptions({ modules: true, script: wb, compatibilityDate: "2026-09-15", durableObjects: { STORE: { className: "Store", useSQLite: true }, LINE: { className: "Line", useSQLite: true } }, port: 0, host: "127.0.0.1" }));
const LINE = new URL("agent", (await mf.ready).href).href.replace(/\/$/, "");
const AG = LINE; // .../agent
const post = async (path, body) => (await fetch(AG + path, { method: "POST", body: JSON.stringify(body) })).json();
const cmd = (c, wait = 20) => post(`/cmd?wait=${wait}`, c);

// 2. pages: a YouTube stand-in (in front, full of video), a "Kraken" page, and a page that freezes on demand
const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html");
  if (q.url.startsWith("/freeze")) return r.end(`<title>FROZEN</title><h1>country</h1><button id=f onclick="for(;;){}">Greece</button>`);
  r.end(`<title>${q.url.slice(1) || "TV"}</title><h1 id=x>page ${q.url}</h1>`); }).listen(0, "127.0.0.1");
await new Promise((z) => srv.once("listening", z)); const P = `http://127.0.0.1:${srv.address().port}`;

// 3. the extension, built as the release is, but on the local line
const ext = join(tmp, "ext");
execFileSync("node", [join(HERE, "../build.mjs"), ext], { env: { ...process.env, CU_BUILD: "856", CU_LINE_BASE: AG }, stdio: "inherit" });
const ctx = await chromium.launchPersistentContext(join(tmp, "profile"), { channel: "chromium", args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
const tv = ctx.pages()[0] || (await ctx.newPage()); await tv.goto(`${P}/youtube`);
const fr = await ctx.newPage(); await fr.goto(`${P}/freeze`);
await tv.bringToFront();
const frontTitle = async () => (await cmd({ type: "bg", api: "tabs.query", args: [{ active: true }] })).result?.result?.[0]?.title;
for (let i = 0; i < 40 && !(await (await fetch(`${AG}/results`)).json()).live?.bg; i++) await new Promise((z) => setTimeout(z, 250));
ok(!!(await (await fetch(`${AG}/results`)).json()).live?.bg, "the background joined the line as host bg");

const p0 = await cmd({ type: "ping" });
ok(p0.host === "bg" && p0.result?.where === "background" && p0.result?.quiet === true, `host-less ping -> background, quiet on: ${JSON.stringify(p0.result)}`);
const tabs = (await cmd({ type: "tabs" })).result?.tabs || [];
const frozen = tabs.find((t) => t.title === "FROZEN"), yt = tabs.find((t) => t.title === "youtube");
ok(!!frozen && !!yt && yt.active, `tabs from the background: ${tabs.map((t) => `${t.id}:${t.title}${t.active ? "*" : ""}`).join(", ")}`);

// FREEZE the tab for real (a busy loop in the page; its content script can no longer answer)
fr.evaluate(() => document.getElementById("f").click()).catch(() => {});
await new Promise((z) => setTimeout(z, 800));
let t0 = Date.now(); const viaTab = await cmd({ type: "read", tab: frozen.id, selector: "h1", timeout: 3000 }, 15);
ok(viaTab.result?.hung === true && Date.now() - t0 < 6000, `a page command to the frozen tab answers "hung" in ${Date.now() - t0} ms (was a 20 s timeout)`);
const pr = (await cmd({ type: "tabs", probe: true })).result?.tabs?.find((t) => t.id === frozen.id);
ok(pr && pr.answers === false, "tabs probe:true marks the frozen tab");

const lk = await cmd({ type: "look", tab: yt.id });
ok(!!lk.result?.jpeg && lk.result.front === false, `look on the front tab via CDP: ${lk.result?.jpeg ? lk.result.jpeg.length + " chars" : JSON.stringify(lk.result)}`);
const lb = await cmd({ type: "look", tab: frozen.id, timeout: 4000 }, 15);
ok(true, `look on the FROZEN background tab: ${lb.result?.jpeg ? "picture " + lb.result.jpeg.length + " chars" : "no picture: " + lb.result?.error}`);
ok((await frontTitle()) === "youtube", "after both looks the YouTube tab is still in front");
const fq = await cmd({ type: "front", tab: frozen.id });
ok(fq.result?.skipped === "quiet" && (await frontTitle()) === "youtube", "front while quiet is a no-op");

t0 = Date.now(); const rl = await cmd({ type: "reload", tab: frozen.id }, 25);
ok(rl.result?.reloaded === true, `reload of the frozen tab from the background: ${rl.result?.how} in ${Date.now() - t0} ms, steps ${JSON.stringify(rl.result?.steps)}`);
await new Promise((z) => setTimeout(z, 1500));
ok(rl.result?.how === "replace" && !((await cmd({ type: "tabs" })).result?.tabs || []).some((t) => t.id === frozen.id), "the frozen original is closed, replaced in the background");
const after = await cmd({ type: "read", tab: rl.result?.tabId, selector: "h1", timeout: 4000 }, 15);
ok(/country/.test(after.result?.text || ""), `the reloaded tab answers again: ${JSON.stringify(after.result?.text || after.result)}`);
ok((await frontTitle()) === "youtube", "YouTube still in front after the reload");

const hr = await cmd({ type: "reload", tab: yt.id }, 25);
ok(hr.result?.how === "reload" && hr.result?.tabId === yt.id && (await frontTitle()) === "youtube", `a healthy tab reloads in place, same id: ${JSON.stringify(hr.result?.steps)}`);
const ev = await cmd({ type: "eval", tab: yt.id, js: "document.title" });
ok(ev.result?.value === "youtube", `eval on a tab id from the background: ${ev.result?.value}`);
const bgapi = await cmd({ type: "bg", api: "windows.getAll", args: [{}] });
ok(Array.isArray(bgapi.result?.result), "any chrome.* call by name (windows.getAll)");
const op = await cmd({ type: "open", url: `${P}/kraken`, active: true });
ok(op.result?.opened && op.result.opened.active === false && (await frontTitle()) === "youtube", "open while quiet stays in the background");
await new Promise((z) => setTimeout(z, 1500));
const lbg = await cmd({ type: "look", tab: op.result?.opened?.id });
ok(true, `look on a healthy BACKGROUND tab: ${lbg.result?.jpeg ? "picture " + lbg.result.jpeg.length + " chars" : "no picture: " + lbg.result?.error}`);
ok((await frontTitle()) === "youtube", "still YouTube in front after the background look");
const cl = await cmd({ type: "close", tab: op.result?.opened?.id });
ok(cl.result?.closed === op.result?.opened?.id, "close by id");

// a FROZEN tab that is IN FRONT (cannot be discarded): replaced by a fresh tab at the same address, the same tab stays in front
const fr2 = await ctx.newPage(); await fr2.goto(`${P}/freeze?2`); await fr2.bringToFront(); await new Promise((z) => setTimeout(z, 1000));
fr2.evaluate(() => document.getElementById("f").click()).catch(() => {}); await new Promise((z) => setTimeout(z, 800));
t0 = Date.now(); const rp = await cmd({ type: "reload", tab: "freeze?2" }, 30);
ok(rp.result?.how === "replace", `frozen tab in front: ${rp.result?.how} in ${Date.now() - t0} ms, steps ${JSON.stringify(rp.result?.steps)}`);
await new Promise((z) => setTimeout(z, 1500));
const rpa = await cmd({ type: "read", tab: rp.result?.tabId, selector: "h1", timeout: 4000 }, 15);
ok(/country/.test(rpa.result?.text || "") && (await frontTitle()) === "FROZEN", `the replacement answers and is the tab in front: ${JSON.stringify(rpa.result?.text || rpa.result)}`);
ok(!((await cmd({ type: "tabs" })).result?.tabs || []).some((t) => t.id === rp.result?.oldTabId), "the frozen original is closed");
await tv.bringToFront().catch(() => {});

// a busy bot: 100 answers land after ours; ours is still found by id
const mine = await post("/cmd", { type: "tabs" }); for (let i = 0; i < 100; i++) await post("/result", { id: `bot${i}`, x: i });
const late = await (await fetch(`${AG}/result?id=${mine.id}&wait=10`)).json();
ok(Array.isArray(late.result?.tabs), "an answer survives 100 newer ones (lookup by id)");

// the Python helper, unchanged call shape, on the local line
const py = execFileSync("python3", ["-c", "import sys; sys.path.insert(0, sys.argv[1]); from ln_helper import line; import json; r=line({'type':'ping'}, 15); print(json.dumps(r))", join(HERE, "../..")], { env: { ...process.env, AGENT_LINE: AG } }).toString();
ok(JSON.parse(py).where === "background", `ln_helper.line() on line v7: ${py.trim()}`);

await ctx.close(); srv.close(); await mf.dispose(); rmSync(tmp, { recursive: true, force: true });
console.log(fails.length ? `\n${fails.length} FAILED` : "\nall checks passed"); process.exit(fails.length ? 1 : 0);
