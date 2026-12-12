/**
 * Mysterious Archive on-page chat: the check on the LIVE site after a deploy.
 *
 * Run: node scripts/ma-chat.live.mjs [outDir]   (needs DATABASE_URL)
 *
 * Real Chromium on mysteriousarchive.com, phone and desktop: a piece page,
 * Make an offer, one clearly marked test chat sent end to end, the row, what
 * Resend answered, and MA Admin listing it. This sends ONE real email to the
 * archive mailbox (marked TEST). The test row is deleted at the end.
 */
import { mkdirSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { neon } from "@neondatabase/serverless";
import { chromium } from "playwright";

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.resolve(process.argv[2] ?? path.join(repo, "build", "ma-chat-live"));
mkdirSync(out, { recursive: true });
const base = "https://mysteriousarchive.com";
const KEY = JSON.parse(readFileSync(path.join(repo, "tools/ma-admin/.keys.json"), "utf8")).adminKey;
const sql = neon(process.env.DATABASE_URL);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let passed = 0;
const ok = (cond, what) => { assert.ok(cond, what); passed++; console.log("  ok  " + what); };
const MARK = "[TEST] Live check by Claude after deploy";
const MSG = `${MARK}. Nothing to answer, this chat is deleted right after.`;
// "HeadlessLive" keeps these visits out of Live View and the Meta pixel.
const PHONE_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1 HeadlessLive";
const DESK_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 HeadlessLive";

const browser = await chromium.launch();
let failed = null;
try {
  const [piece] = await sql`select p.handle, p.title, v.id as variant_id from products p join variants v on v.product_id=p.id and v.is_default join stores s on s.id=p.store_id
    where s.slug='mysterious-archive' and p.status='active' and not p.archive_hidden and v.available>0 and coalesce(v.label,'') !~* 'not for sale' order by p.title limit 1`;
  const pieceUrl = `${base}/archive/${piece.handle}`;
  const errors = [];

  console.log("Desktop:", pieceUrl);
  const deskCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: DESK_UA });
  const desk = await deskCtx.newPage();
  desk.on("pageerror", (e) => errors.push("desktop: " + e.message));
  ok((await desk.goto(pieceUrl, { waitUntil: "networkidle" })).status() === 200, "live piece page opens (desktop)");
  ok(!/ig\.me|instagram:\/\//i.test(await desk.content()), "no Instagram ordering link");
  ok(!/\$\s?\d/.test(await desk.locator(".ma-buy").innerText()), "no price shown");
  await desk.locator(".ma-bb-actions button").click();
  await desk.locator(".ma-chat-back.is-open .ma-chat").waitFor();
  await desk.locator(".ma-chat-bar textarea").fill("hello");
  await sleep(400);
  await desk.screenshot({ path: path.join(out, "live-desktop-chat.png") });
  ok(await desk.locator(".ma-chat-piece img").evaluate((i) => i.complete && i.naturalWidth > 0), "chat opens as the side panel with the piece photo (nothing sent from desktop)");
  await desk.keyboard.press("Escape");

  console.log("Phone:", pieceUrl);
  const phoneCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: PHONE_UA });
  const phone = await phoneCtx.newPage();
  phone.on("pageerror", (e) => errors.push("phone: " + e.message));
  ok((await phone.goto(pieceUrl, { waitUntil: "networkidle" })).status() === 200, "live piece page opens (phone)");
  await phone.screenshot({ path: path.join(out, "live-phone-piece.png") });
  await phone.locator(".ma-bb-sticky button").tap();
  await phone.locator(".ma-chat-back.is-open .ma-chat").waitFor();
  await phone.locator(".ma-chat-bar textarea").fill(MSG);
  await phone.locator(".ma-chat-send").tap();
  await phone.locator(".ma-chat-tel").waitFor();
  ok((await phone.locator(".ma-chat-country span").innerText()) === "US +1", "phone step asks with US +1 first");
  await phone.locator(".ma-chat-tel").pressSequentially("2125550142");
  ok((await phone.locator(".ma-chat-tel").inputValue()) === "(212) 555-0142", "US formatting while typing");
  await phone.locator(".ma-chat-send").tap();
  await phone.getByText("Got it. We'll text you shortly from our number.").waitFor();
  await sleep(300);
  await phone.screenshot({ path: path.join(out, "live-phone-sent.png") });
  ok(true, "chat sent, confirmation shown");

  let rows = [];
  for (let i = 0; i < 40; i++) {
    rows = await sql`select * from ma_chats where messages::text like ${"%" + MARK + "%"}`;
    if (rows.length && rows[0].notify) break;
    await sleep(500);
  }
  ok(rows.length === 1, "exactly one test row in ma_chats");
  const row = rows[0];
  ok(row.phone === "+12125550142" && row.product_handle === piece.handle && row.page_url === pieceUrl && row.messages[0].body === MSG, "row has the piece, message, phone and page URL");
  ok(row.ip && row.ip !== "local", "visitor address recorded for the rate limit");
  console.log("  notify recorded on the row:", JSON.stringify(row.notify));
  ok(row.notify?.email?.ok === true, "Resend accepted the backup email" + (row.notify?.email?.reason ? ": " + row.notify.email.reason : ""));

  console.log("MA Admin (live)");
  const adminCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: PHONE_UA });
  const admin = await adminCtx.newPage();
  admin.on("pageerror", (e) => errors.push("admin: " + e.message));
  ok((await admin.goto(`${base}/archive/admin/chats?k=${KEY}`, { waitUntil: "networkidle" })).status() === 200, "admin opens with the key");
  ok((await fetch(`${base}/archive/admin/chats?k=wrong`)).status === 404 && (await fetch(`${base}/archive/admin/chats`)).status === 404, "admin is 404 without the key");
  const card = admin.locator(`#c-${row.id}`);
  await card.waitFor();
  ok((await admin.locator(".maa-chat").first().getAttribute("id")) === `c-${row.id}`, "the new chat is first in the list");
  ok((await card.locator(".maa-phone").getAttribute("href")) === "sms:+12125550142" && (await card.locator(".maa-msgs p").innerText()) === MSG, "it shows the phone and the message");
  ok(/· Athens$/.test(await card.locator(".maa-piece span").innerText()), "time in Athens: " + (await card.locator(".maa-piece span").innerText()));
  ok(await card.locator(".maa-piece img").evaluate((i) => i.complete && i.naturalWidth > 0), "piece thumb loads");
  await admin.screenshot({ path: path.join(out, "live-admin.png") });
  const manifest = await (await fetch(base + (await admin.locator('link[rel="manifest"]').getAttribute("href")))).json();
  ok(manifest.name === "MA Admin" && manifest.start_url === `/archive/admin/chats?k=${KEY}` && manifest.display === "standalone", "manifest live: MA Admin, standalone, opens the chats");
  ok((await admin.locator('link[rel="apple-touch-icon"]').getAttribute("href")) === "/archive-app-180.png" && (await fetch(`${base}/archive-app-180.png`)).status === 200, "Home Screen icon is served");
  ok(await admin.evaluate(async () => { await navigator.serviceWorker.ready; return Boolean(await navigator.serviceWorker.getRegistration("/archive/admin/")); }), "service worker registers on the live site");
  await admin.locator(".maa-bell").waitFor();
  ok((await admin.locator(".maa-bell").innerText()) === "Enable notifications", "Enable notifications button shows");
  await card.locator(".maa-acts button").tap();
  await card.locator(".maa-acts button.done").waitFor();
  ok((await sql`select replied_at from ma_chats where id=${row.id}`)[0].replied_at !== null, "Mark as replied saves on the live site");
  ok(errors.length === 0, "no page errors" + (errors.length ? ": " + errors.join(" | ") : ""));
  console.log(`\nALL ${passed} LIVE CHECKS PASSED. Screenshots: ${out}`);
} catch (e) {
  failed = e;
  console.error("\nFAILED:", e?.message ?? e);
} finally {
  const gone = await sql`delete from ma_chats where messages::text like ${"%" + MARK + "%"} returning id`;
  console.log(`cleaned up: ${gone.length} test chat deleted; left in ma_chats: ${(await sql`select count(*)::int n from ma_chats`)[0].n}, push devices: ${(await sql`select count(*)::int n from ma_chat_push`)[0].n}`);
  await browser.close().catch(() => {});
}
process.exit(failed ? 1 : 0);
