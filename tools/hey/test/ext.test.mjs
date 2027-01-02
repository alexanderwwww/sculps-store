// The real hey extension loaded in Chromium, on a stand-in of the claude.ai chat (served on 127.0.0.1), with a stub
// of hey's worker (version.json, cmd.json, the report log). Speech recognition is a test stand-in driven from the
// page (Chromium here has no Google speech service); everything else is the shipped code.
//   node test/ext.test.mjs [shotsDir]
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const SHOTS = process.argv[2] || path.join(HERE, "../dist/ext-shots");
fs.mkdirSync(SHOTS, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let pass = 0, fail = 0;
const ok = (n, c, x) => { if (c) { pass++; console.log("  ok  " + n); } else { fail++; console.log("FAIL  " + n, x === undefined ? "" : String(typeof x === "string" ? x : JSON.stringify(x)).slice(0, 500)); } };
const KILL = setTimeout(() => { console.log("FAIL  timed out"); process.exit(1); }, 300000);
const until = async (f, ms = 20000) => { const end = Date.now() + ms; while (Date.now() < end) { const v = await f(); if (v) return v; await sleep(150); } return null; };
const listen = (srv) => new Promise((r) => srv.listen(0, "127.0.0.1", () => r(srv.address().port)));

const MOCK = fs.readFileSync(path.join(HERE, "mock-chat.html"), "utf8");
const chat = http.createServer((q, s) => { s.setHeader("content-type", "text/html; charset=utf-8"); s.end(MOCK); });
const stubState = { version: { build: 9, ext: { build: 1, zip: "http://example.invalid/hey-ext.zip" } }, cmd: { id: "c0" }, logs: [] };
const stub = http.createServer(async (q, s) => {
  let body = ""; for await (const c of q) body += c;
  s.setHeader("access-control-allow-origin", "*");
  const u = new URL(q.url, "http://x");
  if (u.pathname === "/log") { stubState.logs.push(body); s.statusCode = 204; return s.end(); }
  s.setHeader("content-type", "application/json");
  if (u.pathname === "/version.json") return s.end(JSON.stringify(stubState.version));
  if (u.pathname === "/cmd.json") return s.end(JSON.stringify(stubState.cmd));
  s.statusCode = 404; s.end("{}");
});
const CP = await listen(chat), SP = await listen(stub);
const ORIGIN = `http://127.0.0.1:${CP}`, BASE = `http://127.0.0.1:${SP}`;
const EXT = fs.mkdtempSync(path.join(os.tmpdir(), "hey ext "));   // a path with a space in it
execFileSync(process.execPath, [path.join(HERE, "../ext/build.mjs"), EXT, "--test", ORIGIN, BASE], { stdio: "inherit" });
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "hey-prof-"));
const ctx = await chromium.launchPersistentContext(prof, {
  headless: true, channel: "chromium", viewport: { width: 1100, height: 760 },
  args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`, "--autoplay-policy=no-user-gesture-required"],
});
const sw = ctx.serviceWorkers()[0] || await ctx.waitForEvent("serviceworker", { timeout: 15000 });

// --- the manifest and the shortcuts Chrome accepted
const manifest = JSON.parse(fs.readFileSync(path.join(EXT, "manifest.json"), "utf8"));
ok("manifest v3, \"hey ext build 1\"", manifest.manifest_version === 3 && manifest.version_name === "hey ext build 1");
const cmds = await sw.evaluate(() => chrome.commands.getAll());
const byName = Object.fromEntries(cmds.map((c) => [c.name, c]));
ok("Chrome accepted the shortcuts: talk = " + (byName.talk && byName.talk.shortcut) + ", talk-anywhere = " + (byName["talk-anywhere"] && byName["talk-anywhere"].shortcut),
  byName.talk && byName.talk.shortcut && byName["talk-anywhere"] && byName["talk-anywhere"].shortcut, cmds);

// --- the bar on the chat page
const page = await ctx.newPage();
await page.goto(ORIGIN + "/chat");
const st = async () => JSON.parse((await page.evaluate(() => document.getElementById("hey-bar")?.dataset.state || "null")) || "null");
const bar = await until(() => page.evaluate(() => !!document.getElementById("hey-bar")?.shadowRoot?.getElementById("line")));
ok("the bar floats on the chat page", !!bar);
const lineText = () => page.evaluate(() => document.getElementById("hey-bar").shadowRoot.getElementById("line").textContent);
ok("says how to talk: " + await lineText(), /Caps Lock/.test(await lineText()));
ok("build number on the bar", (await page.evaluate(() => document.getElementById("hey-bar").shadowRoot.getElementById("build").textContent)) === "b1");
await page.screenshot({ path: path.join(SHOTS, "ext-idle.png"), clip: { x: 250, y: 0, width: 600, height: 110 } });

// drag
const before = await page.evaluate(() => document.getElementById("hey-bar").getBoundingClientRect().left);
const lb = await page.locator("#hey-bar #line").boundingBox();
const bb = await page.locator("#hey-bar #build").boundingBox();
await page.mouse.move(bb.x + bb.width + 3, bb.y + 4); await page.mouse.down(); await page.mouse.move(bb.x - 200, bb.y + 200, { steps: 6 }); await page.mouse.up();
const after = await page.evaluate(() => { const r = document.getElementById("hey-bar").getBoundingClientRect(); return { left: r.left, top: r.top }; });
ok(`drags (left ${Math.round(before)} → ${Math.round(after.left)}, top → ${Math.round(after.top)})`, Math.abs(after.left - before) > 100 && after.top > 100, { before, after, lb });

// ⌘ + Caps Lock → listening
const sr = () => page.evaluate(() => ({ log: document.documentElement.dataset.heySr || "", live: document.documentElement.dataset.heySrLive }));
await page.keyboard.down("Meta"); await page.keyboard.press("CapsLock"); await page.keyboard.up("Meta");
ok("⌘ Caps Lock starts listening", await until(async () => (await st()).listening && (await sr()).log.includes("start:en-US")), await sr());
await page.screenshot({ path: path.join(SHOTS, "ext-listening.png"), clip: { x: 0, y: 150, width: 800, height: 140 } });

// he says one line → typed with 🎙 → answer read out; one-shot mode turns the ears off after the line
await page.evaluate(() => mock.script.push([{ p: "Let me look." }, { tool: "$ curl -s /healthz" }, { newMessage: true, p: "🎙 Yes, the store is up and taking orders." }]));
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "is the store up" })));
const sent = await until(() => page.evaluate(() => mock.received[0]));
ok("his words go into the chat with the 🎙 mark: " + sent, sent === "🎙 is the store up");
ok("one line → the ears turn off", await until(async () => (await sr()).live === "false" && !(await st()).listening, 5000), await sr());
const spoken = await until(() => page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken), 20000);
ok("reads the 🎙 part out loud: " + spoken, spoken === "Yes, the store is up and taking orders.");
await page.screenshot({ path: path.join(SHOTS, "ext-answer.png"), clip: { x: 0, y: 150, width: 800, height: 140 } });

const quietNow = () => until(async () => !(await st()).speaking, 10000);
// a long answer is spoken sentence by sentence (Chrome cuts long utterances at ~15 s)
const long = Array.from({ length: 14 }, (_, i) => `Sentence number ${i + 1} explains one more thing about the order and the shipping plan.`).join(" ");
await page.evaluate((t) => mock.script.push([{ p: "🎙 " + t }]), long);
await quietNow();
await page.keyboard.down("Meta"); await page.keyboard.press("CapsLock"); await page.keyboard.up("Meta");
await sleep(500);
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "tell me everything" })));
const chunksN = await until(async () => +(await page.evaluate(() => document.getElementById("hey-bar").dataset.chunks || 0)) > 1 && (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")).startsWith("Sentence number 1"), 30000);
const spokenAll = await until(async () => { const s = await page.evaluate(() => document.getElementById("hey-bar").dataset.spokenChunks || ""); return s.includes("Sentence number 14") ? s : null; }, 30000);
const n = await page.evaluate(() => +document.getElementById("hey-bar").dataset.chunks);
if (process.env.HEY_DEBUG) console.log("DEBUG", await page.evaluate(() => document.documentElement.dataset.heyTrace), await page.evaluate(() => ({ rec: mock.received, ds: { ...document.getElementById("hey-bar").dataset }, thread: document.getElementById("thread").innerText.slice(-300) })), await sr());
ok(`long answer split into ${n} spoken pieces, none over 200 characters, all of it spoken`, chunksN && n > 1 && spokenAll && spokenAll.split("|").filter(Boolean).every((c) => c.length <= 200));

// Greek
await page.locator("#hey-bar #lang").click();
ok("language chip → ΕΛ", (await st()).lang === "el-GR");
await page.evaluate(() => mock.script.push([{ p: "🎙 Ναι, όλα δουλεύουν κανονικά." }]));
await quietNow();
await page.keyboard.down("Meta"); await page.keyboard.press("CapsLock"); await page.keyboard.up("Meta");
ok("Greek ears", await until(async () => (await sr()).log.includes("start:el-GR")), await sr());
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "δουλεύει το μαγαζί;" })));
ok("Greek answer read", await until(async () => (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")).startsWith("Ναι, όλα"), 20000));
await page.locator("#hey-bar #lang").click();

// always listen: a conversation. After it speaks, it listens again by itself.
await page.evaluate(() => mock.script.push([{ p: "🎙 First answer, short." }], [{ p: "🎙 Second answer." }]));
await quietNow();
await page.locator("#hey-bar #always").click();
ok("ALWAYS turns the ears on", await until(async () => (await st()).always && (await st()).listening && (await sr()).live === "true"), await st());
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "first question" })));
ok("first answer spoken", await until(async () => (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")) === "First answer, short.", 20000));
ok("listening again after it spoke", await until(async () => { const s = await st(); return !s.speaking && s.listening && (await sr()).live === "true"; }, 10000), await st());
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "second question" })));
ok("second turn of the conversation", await until(async () => (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")) === "Second answer.", 20000));

// interrupt: while it talks, its own words are ignored; his words stop it at once and go to the chat
await page.evaluate((t) => mock.script.push([{ p: "🎙 " + t }], [{ p: "🎙 Okay, stopping." }]), long);
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "read me the long one" })));
ok("speaking the long one", await until(async () => (await st()).speaking, 20000));
const recBefore = await page.evaluate(() => mock.received.length);
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "explains one more thing about the order" })));
await sleep(300);
ok("its own words through the speakers are ignored", (await st()).speaking && (await page.evaluate(() => mock.received.length)) === recBefore, await st());
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "wait stop hey" })));
ok("he talks over it → it stops at once", await until(async () => !(await st()).speaking, 2000), await st());
ok("and what he said goes to the chat", await until(() => page.evaluate(() => mock.received[mock.received.length - 1] === "🎙 wait stop hey"), 8000), await page.evaluate(() => mock.received));
ok("answer to the interruption spoken", await until(async () => (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")) === "Okay, stopping.", 20000));

// the key stops it too
await page.evaluate((t) => mock.script.push([{ p: "🎙 " + t }]), long);
await page.evaluate(() => document.dispatchEvent(new CustomEvent("hey-fake-speech", { detail: "again the long one" })));
await until(async () => (await st()).speaking, 20000);
await page.keyboard.down("Meta"); await page.keyboard.press("CapsLock"); await page.keyboard.up("Meta");
ok("⌘ Caps Lock stops it talking", await until(async () => !(await st()).speaking, 2000), await st());

// close: the ears are off completely, the bar is gone, nothing listens
await page.locator("#hey-bar #quit").click();
ok("closing removes the bar", await until(() => page.evaluate(() => !document.getElementById("hey-bar"))));
await sleep(800);
const afterClose = await sr();
ok("closing → recognition stopped and not restarted (" + afterClose.log.split(",").slice(-3).join(",") + ")", afterClose.live === "false" && afterClose.log.trim().endsWith("abort:en-US,"), afterClose);
const logLen = afterClose.log.length; await sleep(1500);
ok("nothing starts listening after close", (await sr()).log.length === logLen);

// the toolbar icon brings it back and listens; the Chrome shortcuts reach it
const tabId = await sw.evaluate(async (u) => (await chrome.tabs.query({ url: u }))[0].id, ORIGIN.replace(/:\d+$/, "") + "/*");
await sw.evaluate(async (id) => self.__heyBg.onIcon(await chrome.tabs.get(id)), tabId);
ok("toolbar icon → bar back and listening", await until(async () => { const s = await st(); return s && s.listening; }), await st());
await page.locator("#hey-bar #always").click(); await sleep(300);
ok("ALWAYS off → ears off", await until(async () => !(await st()).listening && (await sr()).live === "false"), await st());
await quietNow(); await sleep(500);
await sw.evaluate(() => self.__heyBg.onCommand("talk-anywhere"));
ok("the global shortcut's handler starts listening in the chat tab", await until(async () => (await st()).listening), await st());
await page.keyboard.down("Meta"); await page.keyboard.press("CapsLock"); await page.keyboard.up("Meta");

// Claude's orders and the new-build notice
await sw.evaluate(() => self.__heyBg.pollCommands());
stubState.cmd = { id: "c1", type: "say", text: "Hello from Claude." };
await sw.evaluate(() => self.__heyBg.pollCommands());
ok("an order from Claude (say) is spoken", await until(async () => (await page.evaluate(() => document.getElementById("hey-bar").dataset.lastSpoken || "")) === "Hello from Claude.", 8000));
await sw.evaluate(() => self.__heyBg.pollCommands());
stubState.version.ext = { build: 2, zip: "http://example.invalid/hey-ext-2.zip" };
await sw.evaluate(() => self.__heyBg.checkUpdate());
ok("a new build shows on the bar", await until(() => page.evaluate(() => { const b = document.getElementById("hey-bar").shadowRoot.getElementById("upd"); return b.style.display === "block" && b.textContent.includes("build 2"); })));
await page.screenshot({ path: path.join(SHOTS, "ext-update.png"), clip: { x: 0, y: 150, width: 800, height: 140 } });
ok("reports reach Claude's log (" + stubState.logs.length + ")", stubState.logs.some((l) => l.includes("hey-ext-ext-start")) && stubState.logs.some((l) => l.includes("hey-ext-installed")));

// the voice menu opens and lists voices (whatever this Chromium has)
await page.locator("#hey-bar #menu").click();
ok("voice menu opens", await until(() => page.evaluate(() => document.getElementById("hey-bar").shadowRoot.getElementById("vmenu").style.display === "block")));
await page.screenshot({ path: path.join(SHOTS, "ext-menu.png"), clip: { x: 0, y: 150, width: 800, height: 400 } });

await ctx.close(); chat.close(); stub.close(); clearTimeout(KILL);
console.log(fail ? `${fail} FAILED, ${pass} ok` : `ALL OK (${pass}) · shots ${SHOTS}`);
process.exit(fail ? 1 : 0);
