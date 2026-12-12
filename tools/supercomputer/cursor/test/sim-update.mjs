// FULL SIMULATION of the self-update (build 857): the REAL helper (updater/install.ps1 + updater.ps1, run by PowerShell)
// installed as a Chromium native messaging host, the daytrader worker in Miniflare publishing builds, the extension
// unpacked in a folder with a space in its path. Nothing real is touched.   PWSH=<pwsh> node test/sim-update.mjs
//  857 running -> 858 published: the helper downloads it, checks the SHA-256, swaps the folder, the core reloads itself on
//  858, the trading tab reloads in the background, YouTube stays in front. Then a corrupted zip (wrong SHA-256) and a zip
//  that is not a full build are refused with the folder untouched, and a rollback puts 857 back.
// Not run here (Windows only): the registry entry (reg.exe add HKCU\Software\Google\Chrome\NativeMessagingHosts\...),
// host.bat / "Install auto-update.bat", Windows PowerShell 5.1 itself (this runs PowerShell 7 on Linux).
import { chromium } from "playwright";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import http from "node:http";
import net from "node:net";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, writeFileSync, mkdirSync, readdirSync, statSync, existsSync, cpSync } from "node:fs";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { workerBundle, DO } from "./worker-bundle.mjs";
const HERE = dirname(fileURLToPath(import.meta.url));
const PWSH = process.env.PWSH || "pwsh";
try { execFileSync(PWSH, ["-NoProfile", "-c", "1"], { stdio: "ignore" }); } catch { console.log(`FAIL  PowerShell not found (${PWSH}): set PWSH to a pwsh binary`); process.exit(1); }
const fails = []; const ok = (c, m) => { console.log(`${c ? "  ok " : "FAIL "} ${m}`); if (!c) fails.push(m); };
const sleep = (ms) => new Promise((z) => setTimeout(z, ms));
const until = async (f, ms = 20000, step = 300) => { const t = Date.now(); for (;;) { try { const v = await f(); if (v) return v; } catch {} if (Date.now() - t > ms) return null; await sleep(step); } };
const sha = (b) => createHash("sha256").update(b).digest("hex");
const tree = (d) => { const o = {}; const walk = (p, rel) => { for (const n of readdirSync(p)) { const f = join(p, n), r = rel ? `${rel}/${n}` : n; if (statSync(f).isDirectory()) walk(f, r); else o[r] = sha(readFileSync(f)); } }; walk(d, ""); return o; };
const tmp = mkdtempSync(join(tmpdir(), "sim-update-"));
const free = () => new Promise((z) => { const s = net.createServer().listen(0, "127.0.0.1", () => { const p = s.address().port; s.close(() => z(p)); }); });
const PORT = await free(), AG = `http://127.0.0.1:${PORT}/agent`;
// builds: 857 (installed) and 858 (published), zipped like pack.sh does (top folder supercomputer-autopilot)
const buildTo = (b, dir) => execFileSync("node", [join(HERE, "../build.mjs"), dir, "--test"], { env: { ...process.env, CU_BUILD: b, CU_LINE_BASE: AG }, stdio: "ignore" });
const ALEX = join(tmp, "Alex Downloads", "supercomputer-autopilot"); buildTo("857", ALEX);
const zipOf = (b) => { const d = join(tmp, `z${b}`), e = join(d, "supercomputer-autopilot"); buildTo(b, e); const z = join(tmp, `supercomputer-x-build-${b}.zip`); execFileSync("zip", ["-qr", z, "supercomputer-autopilot"], { cwd: d }); return z; };
const z858 = zipOf("858");
const bad = join(tmp, "not-a-build.zip"); { const d = join(tmp, "nb", "supercomputer-autopilot"); mkdirSync(d, { recursive: true }); writeFileSync(join(d, "manifest.json"), readFileSync(join(ALEX, "manifest.json"), "utf8").replace("build 857", "build 860")); execFileSync("zip", ["-qr", bad, "supercomputer-autopilot"], { cwd: join(tmp, "nb") }); }
const rel = (b, zip, shaOver) => ({ json: { build: b, zip: `supercomputer-x-build-${b}.zip`, sha256: shaOver || sha(readFileSync(zip)), size: statSync(zip).size }, zip });
const worker = async (ext) => convertV4MiniflareOptions({ modules: true, script: await workerBundle({ build: "857", ext }), compatibilityDate: "2026-09-15", durableObjects: DO, kvNamespaces: ["KV"], port: PORT, host: "127.0.0.1", bindings: { X_MATCHES: "127.0.0.1" } });
const mf = new Miniflare(await worker(null)); await mf.ready;
const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html"); r.end(q.url.startsWith("/chart") ? `<title>chart</title><h1>trading tab</h1>` : `<title>youtube</title><h1>YouTube stand-in</h1>`); }).listen(0, "127.0.0.1");
await new Promise((z) => srv.once("listening", z)); const P = srv.address().port;

// Alex's one-time step, here: the installer from the extension folder (Chromium reads <profile>/NativeMessagingHosts)
const PROFILE = join(tmp, "profile"), HELPER = join(tmp, "AppData", "SupercomputerX");
execFileSync(PWSH, ["-NoProfile", "-File", join(ALEX, "updater/install.ps1"), "-InstallDir", HELPER, "-HostsDir", join(PROFILE, "NativeMessagingHosts")], { stdio: "ignore" });
const hostMan = JSON.parse(readFileSync(join(PROFILE, "NativeMessagingHosts", "com.supercomputer.x.updater.json"), "utf8"));
const id = JSON.parse(readFileSync(join(HERE, "../ext-key.json"), "utf8")).id;
ok(hostMan.type === "stdio" && hostMan.allowed_origins[0] === `chrome-extension://${id}/` && existsSync(hostMan.path), `installer wrote the host manifest: ${hostMan.name} -> ${hostMan.path.split("/").slice(-2).join("/")}, allowed ${hostMan.allowed_origins[0]}`);

const ctx = await chromium.launchPersistentContext(PROFILE, { channel: "chromium", viewport: { width: 1200, height: 700 }, args: [`--disable-extensions-except=${ALEX}`, `--load-extension=${ALEX}`] });
let [sw] = ctx.serviceWorkers(); if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
// Alex's Chrome has Developer mode on (an unpacked extension needs it). Off, Chromium disables an unpacked extension that
// reloads itself (seen here 24 Nov: disableReasons.unsupportedDeveloperExtension), so the simulation turns it on like his.
{ const d = await ctx.newPage(); await d.goto("chrome://extensions"); await d.evaluate(() => new Promise((r) => chrome.developerPrivate.updateProfileConfiguration({ inDeveloperMode: true }, r))); await d.close(); }
const cmd = async (c, wait = 25) => (await (await fetch(`${AG}/cmd?wait=${wait}`, { method: "POST", body: JSON.stringify({ host: "bg", ttl: 40, ...c }) })).json()).result || {};
const T = ctx.pages()[0] || (await ctx.newPage()); await T.goto(`http://127.0.0.1:${P}/chart`);
const Y = await ctx.newPage(); await Y.goto(`http://localhost:${P}/youtube`); await Y.bringToFront();
const front = async () => (await cmd({ type: "bg", api: "tabs.query", args: [{ active: true }] })).result?.[0]?.title;
const bgBuilds = async () => (await (await fetch(`${AG}/results`)).json()).live?.bg || [];
await until(async () => (await bgBuilds()).length);
const h = await cmd({ type: "update", helper: true });
ok(h.helper === true && h.info && h.info.ext === ALEX, `the core reaches the helper over native messaging: ${JSON.stringify(h.info && { ext: h.info.ext.split("/").slice(-2).join("/"), ps: h.info.ps })}`);
const p857 = await cmd({ type: "ping" }); ok(p857.build === "857", "running build 857");
await T.evaluate(() => { window.__noReload = 1; });
const before = tree(ALEX);

// 858 published: the core finds it by itself (30 s check in the test build) and installs it
await mf.setOptions(await worker(rel("858", z858)));
const t0 = Date.now();
const onDisk = await until(() => JSON.parse(readFileSync(join(ALEX, "manifest.json"), "utf8")).version_name === "build 858" && Date.now(), 120000, 500);
const running = await until(async () => (await cmd({ type: "ping" }, 10)).build === "858" && Date.now(), 120000, 1000);
ok(!!onDisk && !!running, `858 published: the helper swapped the folder after ${Math.round((onDisk - t0) / 1000)} s, the extension runs 858 after ${Math.round((running - t0) / 1000)} s (the core checks every 30 s in the test build, 5 min in the release)`);
const man = JSON.parse(readFileSync(join(ALEX, "manifest.json"), "utf8"));
ok(man.version_name === "build 858" && man.key, "the folder on disk is build 858 (same key, same extension id)");
ok(existsSync(join(HELPER, "backup-build857")) && JSON.stringify(tree(join(HELPER, "backup-build857"))) === JSON.stringify(before), "the 857 folder is kept as a backup, byte for byte");
const p858 = await cmd({ type: "ping" });
ok(p858.update && p858.update.lastUpdate && p858.update.lastUpdate.ok && p858.update.lastUpdate.from === "857", `the line reports it: ${JSON.stringify(p858.update.lastUpdate)}`);
ok(await until(async () => (await T.evaluate(() => window.__noReload)) === undefined, 15000), "the background trading tab was reloaded by the new core");
ok((await front()) === "youtube" && (await Y.evaluate(() => document.visibilityState)) === "visible", "YouTube stayed in front through the update");

// a corrupted zip: the SHA-256 does not match -> refused, folder untouched
const at858 = tree(ALEX);
await mf.setOptions(await worker(rel("859", z858, "0".repeat(64))));
const r1 = await until(async () => { const r = await cmd({ type: "update" }, 40); return /SHA-256/.test(r.error || "") ? r : null; }, 60000) || {};
ok(/SHA-256/.test(r1.error || "") && JSON.stringify(tree(ALEX)) === JSON.stringify(at858), `corrupted zip refused, folder untouched: "${r1.error}"`);
// a zip that is not a full build (right SHA, no scripts) -> refused before anything is touched
await mf.setOptions(await worker(rel("860", bad)));
const r2 = await until(async () => { const r = await cmd({ type: "update" }, 40); return /missing/.test(r.error || "") ? r : null; }, 60000) || {};
ok(/missing/.test(r2.error || "") && JSON.stringify(tree(ALEX)) === JSON.stringify(at858), `half a build refused, folder untouched: "${r2.error}"`);
ok((await cmd({ type: "ping" })).build === "858", "still on 858 after both refusals");

// rollback: the backup goes back and the core reloads on 857
await mf.setOptions(await worker(null));
const rb = await cmd({ type: "update", rollback: true }, 40);
ok(rb.ok && rb.build === "857", `rollback answered: ${JSON.stringify(rb)}`);
ok(await until(async () => (await cmd({ type: "ping" }, 5)).build === "857", 30000, 1000) && JSON.stringify(tree(ALEX)) === JSON.stringify(before), "rolled back: build 857 runs again, the folder is the 857 one byte for byte");
ok((await front()) === "youtube", "YouTube in front at the end");
await ctx.close(); srv.close(); await mf.dispose(); rmSync(tmp, { recursive: true, force: true });
console.log(fails.length ? `\n${fails.length} FAILED` : "\nALL OK"); process.exit(fails.length ? 1 : 0);
