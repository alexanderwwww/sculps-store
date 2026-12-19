// The whole loop the app runs, in a real Chromium: type into the composer → send → wait for the streamed answer
// → hand the answer back. Against a stand-in of the claude.ai chat built to the shape hey relies on.
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const here = dirname(fileURLToPath(import.meta.url));
const AGENT = join(here, "../src/agent.js");
const MOCK = "file://" + join(here, "mock-chat.html");

let fails = 0, oks = 0;
const ok = (c, m) => { if (c) { oks++; console.log("  ok  " + m); } else { fails++; console.log("FAIL  " + m); } };

const browser = await chromium.launch();
async function page(setup) {
  const p = await browser.newPage({ viewport: { width: 900, height: 700 } });
  await p.goto(MOCK);
  await p.evaluate(setup || (() => {}));
  await p.addScriptTag({ path: AGENT });
  return p;
}
const out = (p) => p.evaluate(() => (window.__heyOut || []).slice());
async function waitFor(p, pred, ms = 40000) {
  const t = Date.now();
  while (Date.now() - t < ms) { const o = await out(p); const hit = o.find(pred); if (hit) return hit; await p.waitForTimeout(250); }
  return null;
}

// 1. English, a tool call in the middle, final message of two paragraphs: only the final message is read.
{
  const p = await page(() => { mock.script.push([
    { p: "Let me check the store." }, { tool: "$ curl -s https://mysteriousarchive.com/healthz\n{\"ok\":true}" },
    { newMessage: true, p: "The store is up and the checkout answers." }, { p: "Nothing else needs doing." }]); });
  await p.evaluate(() => { __hey.send("is the store up"); });
  const r = await waitFor(p, (m) => m.type === "reply");
  const sent = await p.evaluate(() => mock.received[0]);
  ok(sent === "🎙 is the store up", "sent with the 🎙 mark: " + sent);
  ok(r && r.text === "The store is up and the checkout answers.\nNothing else needs doing.", "reads only the final message: " + JSON.stringify(r && r.text));
  ok(r && r.lang === "en-US", "English voice");
  ok(!(r && /curl|healthz/.test(r.text)), "tool output is not read out");
  await p.close();
}
// 2. Greek answer → Greek voice.
{
  const p = await page(() => { mock.script.push([{ p: "Ναι, το κατάστημα λειτουργεί κανονικά." }, { p: "Η πληρωμή δουλεύει." }]); });
  await p.evaluate(() => { __hey.send("λειτουργεί το μαγαζί;"); });
  const r = await waitFor(p, (m) => m.type === "reply");
  ok(r && r.lang === "el-GR", "Greek reply → el-GR: " + (r && r.lang));
  ok(r && r.text.startsWith("Ναι, το κατάστημα"), "Greek text intact");
  await p.close();
}
// 3. A long answer that pauses mid-stream (while Stop is visible) is not cut short.
{
  const p = await page(() => { mock.script.push([{ p: "First part of a long answer." }, { wait: 4500 }, { p: "Second part after a long pause." }, { wait: 2000 }, { p: "Third and last part." }]); });
  await p.evaluate(() => { __hey.send("long one"); });
  const r = await waitFor(p, (m) => m.type === "reply", 60000);
  ok(r && /Third and last part/.test(r.text) && /First part/.test(r.text), "waits for the whole streamed answer: " + JSON.stringify(r && r.text));
  await p.close();
}
// 4. Claude marks the spoken part with 🎙: that part is what is read.
{
  const p = await page(() => { mock.script.push([{ p: "Working notes nobody needs to hear." }, { tool: "$ ls" }, { newMessage: true, p: "🎙 Done: the bar is live." }, { p: "Open it from the Dock." }]); });
  await p.evaluate(() => { __hey.send("status"); });
  const r = await waitFor(p, (m) => m.type === "reply");
  ok(r && r.text === "Done: the bar is live.\nOpen it from the Dock.", "the 🎙 part is read: " + JSON.stringify(r && r.text));
  await p.close();
}
// 5. Alex is typing in the box: hey waits and never types over him.
{
  const p = await page(() => { mock.script.push([{ p: "Got it." }]); document.querySelector(".ProseMirror").textContent = "half a sentence Alex is writing"; });
  await p.evaluate(() => { __hey.send("from the bar"); });
  const waiting = await waitFor(p, (m) => m.type === "status" && m.state === "waiting", 5000);
  ok(!!waiting, "says it is waiting for the box to clear");
  const boxNow = await p.evaluate(() => document.querySelector(".ProseMirror").textContent);
  ok(boxNow === "half a sentence Alex is writing", "his text untouched while waiting");
  await p.evaluate(() => { document.querySelector(".ProseMirror").textContent = ""; });
  const r = await waitFor(p, (m) => m.type === "reply");
  const got = await p.evaluate(() => mock.received);
  ok(r && r.text === "Got it." && got.length === 1 && got[0] === "🎙 from the bar", "sends once the box is empty: " + JSON.stringify({ r, got }));
  await p.close();
}
// 6. A page with no Stop button at all: still finishes (longer quiet window).
{
  const p = await page(() => { mock.withStop = false; mock.script.push([{ p: "No stop button here." }]); });
  const t = Date.now();
  await p.evaluate(() => { __hey.send("no stop"); });
  const r = await waitFor(p, (m) => m.type === "reply");
  ok(r && r.text === "No stop button here.", "finishes without a Stop button");
  ok(Date.now() - t >= 6000, "and waited the longer quiet window first (" + (Date.now() - t) + " ms)");
  await p.close();
}
// 7. Two lines said quickly: both go, in order, one answer each.
{
  const p = await page(() => { mock.script.push([{ p: "Answer one." }], [{ p: "Answer two." }]); });
  await p.evaluate(() => { __hey.send("first"); __hey.send("second"); });
  const t = Date.now(); let replies = [];
  while (Date.now() - t < 40000 && replies.length < 2) { replies = (await out(p)).filter((m) => m.type === "reply"); await p.waitForTimeout(300); }
  const got = await p.evaluate(() => mock.received);
  ok(got.join("|") === "🎙 first|🎙 second", "both sent in order: " + got.join("|"));
  ok(replies.map((r) => r.text).join("|") === "Answer one.|Answer two.", "each answer read once: " + replies.map((r) => r.text).join("|"));
  await p.close();
}
// 8. Lists and links are made speakable; the page report goes out once.
{
  const p = await page(() => { mock.script.push([{ p: "Here is the **link**: https://example.com/a?b=1" }, { li: "first item" }, { li: "second item" }]); });
  await p.evaluate(() => { __hey.send("give me the link"); });
  const r = await waitFor(p, (m) => m.type === "reply");
  ok(r && r.text.includes("the link") && !r.text.includes("https://") && !r.text.includes("**"), "links and markdown cleaned: " + JSON.stringify(r && r.text));
  ok(r && r.text.includes("second item"), "list items read");
  const rep = await waitFor(p, (m) => m.type === "report" && m.kind === "page", 8000);
  ok(rep && /"composer":"DIV\.ProseMirror/.test(rep.detail) && /"sendAny":"Send message"/.test(rep.detail), "reports what it found on the page: " + (rep && rep.detail.slice(0, 120)));
  await p.close();
}
// 9. No composer on the page (signed out): a clear error, no crash.
{
  const p = await browser.newPage();
  await p.setContent("<p>Sign in</p><button>Continue with email</button>");
  await p.addScriptTag({ path: AGENT });
  await p.evaluate(() => { __hey.send("hello"); });
  const e = await waitFor(p, (m) => m.type === "error", 130000);
  ok(e && /chat box/.test(e.text), "signed out → says the chat box is missing: " + (e && e.text));
  await p.close();
}
// 10. The real claude.ai/code page keeps a "Stop" button visible even when idle (Alex's page, 30 Nov):
//     a 🎙 answer is still read after a short quiet, and a plain answer after the hard quiet window.
{
  const p = await page(() => { mock.stickyStop = true; mock.script.push([{ p: "Saved it." }, { p: "🎙 Done, I saved it." }], [{ p: "Plain answer, no mic mark." }]); });
  const t = Date.now();
  await p.evaluate(() => { __hey.send("save it"); });
  const r = await waitFor(p, (m) => m.type === "reply", 20000);
  ok(r && r.text === "Done, I saved it.", "sticky Stop + 🎙 answer is read: " + JSON.stringify(r && r.text));
  ok(Date.now() - t < 12000, "and quickly (" + (Date.now() - t) + " ms)");
  await p.evaluate(() => { __hey.send("plain"); });
  const t2 = Date.now();
  let r2 = null; while (Date.now() - t2 < 30000 && !r2) { r2 = (await out(p)).filter((m) => m.type === "reply")[1] || null; await p.waitForTimeout(300); }
  ok(r2 && r2.text === "Plain answer, no mic mark.", "sticky Stop + plain answer still read after the hard quiet: " + JSON.stringify(r2 && r2.text));
  await p.close();
}
await browser.close();
console.log(fails ? `${fails} FAILED, ${oks} ok` : `ALL OK (${oks})`);
process.exit(fails ? 1 : 0);
