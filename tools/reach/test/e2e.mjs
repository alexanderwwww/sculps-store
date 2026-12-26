// reach end-to-end, the whole real flow against the DEPLOYED relay:
//   Xvfb screen + xprobe (logs every input it receives)  <-  reach host (Linux build: X11 capture + XTEST)
//        <-> wss relay on workers.dev <->  headless Chromium on the real viewer page  +  the agent HTTP API
// Run: node test/e2e.mjs   (needs test/out/reach-linux and test/out/xprobe from the Go build)
import { spawn, execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire("/opt/node-tools/node_modules/");
const { chromium } = require("playwright");

const HERE = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(HERE, "out");
const RUN = path.join(OUT, "run");
const RELAY = process.env.REACH_RELAY || "https://reach.gardenbuddystore.workers.dev";
const DISPLAY = ":77", W = 1280, H = 800;

const results = [];
const pass = (name, ok, detail = "") => { results.push({ name, ok, detail }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? "  — " + detail : ""}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(fn, ms, step = 100) { const end = Date.now() + ms; while (Date.now() < end) { const v = await fn(); if (v) return v; await sleep(step); } return null; }
// The container reaches the internet only through its proxy; curl honours it.
const curl = (...a) => execFileSync("curl", ["-s", "--max-time", "20", ...a]);
const curlJSON = (...a) => JSON.parse(curl(...a).toString());

fs.rmSync(RUN, { recursive: true, force: true });
fs.mkdirSync(RUN, { recursive: true });
fs.copyFileSync(path.join(OUT, "reach-linux"), path.join(RUN, "reach-linux"));
fs.chmodSync(path.join(RUN, "reach-linux"), 0o755);
const LOG = path.join(RUN, "xprobe.jsonl");
const procs = [];
const cleanup = () => { for (const p of procs.reverse()) { try { p.kill("SIGKILL"); } catch {} } };
process.on("exit", cleanup);

const xvfb = spawn("Xvfb", [DISPLAY, "-screen", "0", `${W}x${H}x24`, "-nolisten", "tcp"], { stdio: "ignore" }); procs.push(xvfb);
await sleep(800);
const env = { ...process.env, DISPLAY, XPROBE_ANIM: "1" };
const probe = spawn(path.join(OUT, "xprobe"), [LOG], { env, stdio: "inherit" }); procs.push(probe);
const probeLines = () => (fs.existsSync(LOG) ? fs.readFileSync(LOG, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : []);
await until(() => probeLines().some((l) => l.ready), 5000);

const hostLog = [];
const host = spawn(path.join(RUN, "reach-linux"), [], { env: { ...env, REACH_HOME: path.join(RUN, "home"), REACH_NO_UPDATE: "1", REACH_RELAY: RELAY }, stdio: ["ignore", "pipe", "pipe"] });
procs.push(host);
host.stdout.on("data", (d) => hostLog.push(d.toString())); host.stderr.on("data", (d) => hostLog.push(d.toString()));

const linkFile = path.join(RUN, "reach-link.txt");
const link = (await until(() => fs.existsSync(linkFile) && fs.readFileSync(linkFile, "utf8").trim(), 8000)) || "";
const room = link.split("/r/")[1] || "";
pass("host writes reach-link.txt with a 32+ char room", /^[a-z0-9]{32,64}$/.test(room), link);
const roomFile = path.join(RUN, "home", "room.txt");
pass("room is kept for the next start", fs.existsSync(roomFile) && fs.readFileSync(roomFile, "utf8").trim() === room);

const online = await until(() => { try { return curlJSON(`${RELAY}/api/${room}/status`).host; } catch { return false; } }, 15000, 500);
pass("host is online at the relay", !!online, hostLog.join("").trim().split("\n").slice(-2).join(" | "));

const browser = await chromium.launch({ proxy: process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY } : undefined });
// A viewport that is not the host's size, so the scaling math is exercised.
const page = await browser.newPage({ viewport: { width: 1100, height: 760 } });
const pageErrors = [];
page.on("pageerror", (e) => pageErrors.push(String(e)));
await page.goto(link, { waitUntil: "load" });
const firstFrames = await until(() => page.evaluate(() => window.__reach && window.__reach.host && window.__reach.frames >= 3 && window.__reach), 20000, 200);
pass("viewer connects and frames arrive", !!firstFrames, firstFrames ? `frame ${firstFrames.iw}x${firstFrames.ih}, host build ${firstFrames.build}` : "");
pass("frame is the host's full screen", firstFrames && firstFrames.iw === W && firstFrames.ih === H);
await sleep(1500);
const f0 = await page.evaluate(() => window.__reach.frames); await sleep(5000);
const f1 = await page.evaluate(() => window.__reach.frames);
const fps = (f1 - f0) / 5;
pass("stream rate with a moving screen is 8+ fps", fps >= 8, `${fps.toFixed(1)} fps over the live relay`);
const statusText = await page.textContent("#status");
pass("status shows connected, fps and host build", /connected · \d+ fps · host build 1/.test(statusText), statusText);

const rect = await page.evaluate(() => window.__reach.rect);
const at = (nx, ny) => [rect.x + rect.w * nx, rect.y + rect.h * ny];
const near = (a, b, tol = 3) => Math.abs(a - b) <= tol;
const expectPx = (nx, ny) => [Math.round(nx * (W - 1)), Math.round(ny * (H - 1))];

// left click
let [cx, cy] = at(0.5, 0.25);
await page.mouse.click(cx, cy);
let [ex, ey] = expectPx(0.5, 0.25);
let hit = await until(() => probeLines().find((l) => l.click === 1), 5000);
pass("left click lands on the host at the right pixel", hit && near(hit.x, ex) && near(hit.y, ey), hit ? `got (${hit.x},${hit.y}) want (${ex},${ey})` : "no click");

// right click
[cx, cy] = at(0.75, 0.5);
await page.mouse.click(cx, cy, { button: "right" });
[ex, ey] = expectPx(0.75, 0.5);
hit = await until(() => probeLines().find((l) => l.click === 3), 5000);
pass("right click lands on the host", hit && near(hit.x, ex) && near(hit.y, ey), hit ? `got (${hit.x},${hit.y}) want (${ex},${ey})` : "no click");

// shift+click carries the modifier
await page.keyboard.down("Shift"); [cx, cy] = at(0.1, 0.1); await page.mouse.click(cx, cy); await page.keyboard.up("Shift");
hit = await until(() => probeLines().filter((l) => l.click === 1).find((l) => l.state & 1), 5000);
pass("shift+click arrives with Shift held", !!hit);

// typing
await page.keyboard.type("Hello reach!", { delay: 25 });
let typed = await until(() => { const k = probeLines().filter((l) => l.typed !== undefined).pop(); return k && k.typed.includes("Hello reach!") && k; }, 6000);
pass("typed text reaches the host exactly", !!typed, typed ? typed.typed : (probeLines().filter((l) => l.typed !== undefined).pop() || {}).typed);
await page.keyboard.press("Backspace");
typed = await until(() => { const k = probeLines().filter((l) => l.typed !== undefined).pop(); return k && k.typed.endsWith("Hello reach") && k; }, 4000);
pass("Backspace works", !!typed);
await page.keyboard.press("Enter");
pass("Enter arrives as Return", !!(await until(() => probeLines().find((l) => l.key === "0xff0d"), 4000)));

// Cmd+A on the Mac -> Ctrl+A on the PC
await page.keyboard.press("Meta+a");
hit = await until(() => probeLines().find((l) => l.ch === "a" && l.state & 4), 4000);
pass("Cmd+A becomes Ctrl+A", !!hit);
// Cmd+Left -> Home
await page.keyboard.press("Meta+ArrowLeft");
pass("Cmd+Left becomes Home", !!(await until(() => probeLines().find((l) => l.key === "0xff50" && !(l.state & 4)), 4000)));
// modifiers are released afterwards (a plain key after Cmd shortcuts carries no Ctrl)
await page.keyboard.press("z");
hit = await until(() => probeLines().find((l) => l.ch === "z"), 4000);
pass("no stuck modifiers after shortcuts", hit && (hit.state & 5) === 0, hit ? `state ${hit.state}` : "");

// wheel
await page.mouse.move(...at(0.5, 0.5));
await page.mouse.wheel(0, -300);
pass("scroll up arrives as wheel-up", !!(await until(() => probeLines().find((l) => l.click === 4), 4000)));
await page.mouse.wheel(0, 300);
pass("scroll down arrives as wheel-down", !!(await until(() => probeLines().find((l) => l.click === 5), 4000)));

// toolbar: Ctrl+Alt+Del button -> Ctrl+Shift+Esc on the host
await page.mouse.move(550, 5); // the bar fades out of the way; moving to the top edge brings it back, as he would
await page.click("#b-cad", { timeout: 5000 });
pass("Ctrl+Alt+Del button sends Ctrl+Shift+Esc", !!(await until(() => probeLines().find((l) => l.key === "0xff1b" && (l.state & 5) === 5), 4000)));

// agent API
const st = curlJSON(`${RELAY}/api/${room}/status`);
pass("API status", st.host === true && st.build === "1" && st.w === W && st.viewers >= 1, JSON.stringify(st));
const shotPath = path.join(RUN, "shot.jpg");
curl("-o", shotPath, `${RELAY}/api/${room}/shot`);
const shot = fs.readFileSync(shotPath);
pass("API shot returns the screen as JPEG", shot[0] === 0xff && shot[1] === 0xd8 && shot.length > 5000, `${shot.length} bytes`);
// the red square the first click painted must be visible in the shot
const px = await page.evaluate(async ({ b64, x, y }) => {
  const img = await createImageBitmap(await (await fetch("data:image/jpeg;base64," + b64)).blob());
  const c = new OffscreenCanvas(img.width, img.height); const g = c.getContext("2d"); g.drawImage(img, 0, 0);
  return [...g.getImageData(x, y, 1, 1).data];
}, { b64: shot.toString("base64"), x: 640, y: 200 });
pass("shot shows what the click did (red square at the click)", px[0] > 180 && px[1] < 80 && px[2] < 80, `rgb ${px.slice(0, 3)}`);
const r1 = curlJSON("-X", "POST", "-H", "content-type: application/json", "--data", JSON.stringify({ t: "click", x: 0.25, y: 0.75 }), `${RELAY}/api/${room}/input`);
[ex, ey] = expectPx(0.25, 0.75);
hit = await until(() => probeLines().filter((l) => l.click === 1).find((l) => near(l.x, ex) && near(l.y, ey)), 5000);
pass("API click lands on the host", r1.ok && !!hit, hit ? `(${hit.x},${hit.y})` : JSON.stringify(r1));
curl("-X", "POST", "-H", "content-type: application/json", "--data", JSON.stringify([{ t: "txt", s: " via api" }, { t: "k", vk: 13, tap: true }]), `${RELAY}/api/${room}/input`);
typed = await until(() => { const k = probeLines().filter((l) => l.typed !== undefined).find((l) => l.typed.includes(" via api")); return k; }, 5000);
pass("API text reaches the host", !!typed);

pass("viewer page has zero errors", pageErrors.length === 0, pageErrors.join(" | "));

// host loss and return: kill the host, viewer must say offline, restart, viewer must recover by itself
host.kill("SIGSTOP"); // frozen: socket stays open, no pings, no close: only the relay watchdog can notice
const t0 = Date.now();
const off = await until(() => page.evaluate(() => !window.__reach.host), 90000, 250);
// like a PC that loses power or network: nothing tells the relay, the watchdog must
pass("viewer shows PC offline when the host goes silent (no close sent)", !!off, `after ${((Date.now() - t0) / 1000).toFixed(0)} s`);
const offText = await page.textContent("#msg");
pass("offline message tells him to start reach on the PC", /Start reach\.exe on the PC/.test(offText), offText);
host.kill("SIGKILL");
const host2 = spawn(path.join(RUN, "reach-linux"), [], { env: { ...env, REACH_HOME: path.join(RUN, "home"), REACH_NO_UPDATE: "1", REACH_RELAY: RELAY }, stdio: "ignore" });
procs.push(host2);
const fr = await page.evaluate(() => window.__reach.frames);
const back = await until(() => page.evaluate((n) => window.__reach.host && window.__reach.frames > n + 3, fr), 20000, 200);
pass("viewer recovers by itself when the host comes back (same link)", !!back);
await sleep(3000);
const fpsBack = await page.evaluate(() => window.__reach.fps);
pass("full speed again after the host returns", fpsBack >= 8, `${fpsBack} fps`);

await page.screenshot({ path: path.join(RUN, "viewer.png") });
await browser.close();
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length}/${results.length} passed`);
cleanup();
process.exit(failed.length ? 1 : 0);
