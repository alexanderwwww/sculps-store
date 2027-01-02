// Self-update, run for real on Linux: a host of build 1 finds build 2 published, swaps
// its own file, restarts as build 2; then build 1 is published again and it goes back
// (different in EITHER direction). Same code path as Windows except the file name.
import { spawn, execFileSync } from "node:child_process";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

const HERE = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(HERE, "out"), RUN = path.join(OUT, "upd");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ok = true;
const pass = (n, c, d = "") => { ok &&= !!c; console.log(`${c ? "PASS" : "FAIL"}  ${n}${d ? "  — " + d : ""}`); };

fs.rmSync(RUN, { recursive: true, force: true }); fs.mkdirSync(RUN, { recursive: true });
const exe = path.join(RUN, "reach-linux");
fs.copyFileSync(path.join(OUT, "reach-linux"), exe); fs.chmodSync(exe, 0o755);
const xvfb = spawn("Xvfb", [":78", "-screen", "0", "640x480x24", "-nolisten", "tcp"], { stdio: "ignore" });
process.on("exit", () => xvfb.kill("SIGKILL"));
await sleep(800);
let published = { v: "2", file: path.join(OUT, "reach-linux-b2") };
const srv = http.createServer((req, res) => {
  const u = new URL(req.url, "http://x");
  if (u.pathname === "/download/version.txt") return res.end(published.v + "\n");
  if (u.pathname === "/download/reach-linux") return res.end(fs.readFileSync(published.file));
  res.statusCode = 404; res.end();
}).listen(0, "127.0.0.1");
await new Promise((r) => srv.once("listening", r));
const base = `http://127.0.0.1:${srv.address().port}`;

let out = "";
const p = spawn(exe, [], { env: { ...process.env, DISPLAY: ":78", REACH_HOME: path.join(RUN, "home"), REACH_UPDATE: base, REACH_UPDATE_EVERY: "4s", REACH_RELAY: "http://127.0.0.1:9" }, stdio: ["ignore", "pipe", "pipe"], detached: true });
p.stdout.on("data", (d) => (out += d)); p.stderr.on("data", (d) => (out += d));
const ver = () => execFileSync(exe, ["--version"]).toString().trim();
const waitFor = async (re, ms) => { const end = Date.now() + ms; while (Date.now() < end) { if (re.test(out)) return true; await sleep(200); } return false; };

pass("starts as build 1", await waitFor(/reach build 1/, 5000));
pass("finds build 2 and restarts as it", await waitFor(/reach build 2/, 20000));
pass("the file on disk is now build 2", ver() === "2", ver());
await sleep(1500);
pass("old build cleaned up", !fs.existsSync(exe + ".old"));
published = { v: "1", file: path.join(OUT, "reach-linux") };
out = "";
pass("goes back DOWN to build 1 when 1 is published", await waitFor(/reach build 1/, 20000));
pass("the file on disk is build 1 again", ver() === "1", ver());
published = { v: "3", file: path.join(HERE, "e2e.mjs") }; // a broken download must be refused, the app keeps running
out = "";
pass("refuses a download that is not a program", await waitFor(/not a program/, 20000));
pass("still build 1 after the refused update", ver() === "1");
try { execFileSync("pkill", ["-f", exe]); } catch {}
srv.close();
console.log(ok ? "\nupdate: all passed" : "\nupdate: FAILED");
process.exit(ok ? 0 : 1);
