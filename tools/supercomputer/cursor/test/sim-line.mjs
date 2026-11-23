// Full simulation of build 854 the way it runs on Alex's Chrome: the packed extension loaded in Chromium, a page served on a
// host the line knows nothing special about, commands sent through the REAL daytrader line (POST /agent/cmd), answers read back.
import { chromium } from "/opt/node22/lib/node_modules/playwright/index.mjs";
import http from "node:http";
const ext = process.argv[2], HOSTPORT = "127.0.0.1:8799", AG = "https://daytrader.gardenbuddystore.workers.dev/agent";
http.createServer((q, r) => { r.setHeader("content-type", "text/html"); r.end(`<title>SIM</title><h1 id=x>sim page ${q.url}</h1><input id=box>
<button id=b onclick="document.getElementById('x').textContent='clicked'">Press</button>
<script>addEventListener('beforeunload', e => { if (document.getElementById('box').value) { e.preventDefault(); e.returnValue = ''; } })</script>`); }).listen(8799);
const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY, bypass: "127.0.0.1,localhost" } : undefined;
const ctx = await chromium.launchPersistentContext("/tmp/claude-0/-home-user-sculps-store/4b2cba19-2b7c-5b69-876f-e326d34c8f06/scratchpad/profsim", { channel: "chromium", proxy, args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
const p = await ctx.newPage(); await p.goto(`http://${HOSTPORT}/a`); await p.waitForTimeout(6000);
async function cmd(c, wait = 25) {
  const r = await (await fetch(`${AG}/cmd`, { method: "POST", body: JSON.stringify({ host: HOSTPORT, ...c }) })).json();
  for (let i = 0; i < wait * 2; i++) { await new Promise((z) => setTimeout(z, 500)); const res = await (await fetch(`${AG}/results`)).json(); const m = (res.results || []).find((x) => x.id === r.id); if (m) return m; }
  return { timeout: true };
}
const out = {};
out.ping = (await cmd({ type: "ping" })).build;
out.eval = (await cmd({ type: "eval", js: "document.getElementById('x').textContent" })).value;
const s = await cmd({ type: "shot" }); out.shot = s.jpeg ? `${s.jpeg.length} chars of JPEG` : s;
out.tabs = ((await cmd({ type: "tabs" })).tabs || []).map((t) => t.title);
await p.fill("#box", "typed"); await p.click("#b"); // unsaved change + a user gesture: the page will now ask "Leave site?"
out.goWithDialog = (await cmd({ type: "go", url: "/b" })).going; await p.waitForTimeout(7000);
out.afterGo = await p.evaluate(() => location.pathname).catch((e) => "page error " + e.message);
out.reload = (await cmd({ type: "reload" })).reloading; await p.waitForTimeout(6000);
out.afterReload = (await cmd({ type: "eval", js: "document.getElementById('x').textContent" })).value;
out.front = (await cmd({ type: "front" })).front;
console.log(JSON.stringify(out, null, 1)); await ctx.close(); process.exit(0);
