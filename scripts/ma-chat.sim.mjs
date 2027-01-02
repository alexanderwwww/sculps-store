/**
 * Mysterious Archive on-page chat: the whole job, simulated end to end.
 *
 * Run (after `npm run build`, needs DATABASE_URL):  node scripts/ma-chat.sim.mjs [outDir]
 *
 * The BUILT worker runs locally in workerd (wrangler dev) against the real
 * database. Resend and the push service are answered by a stand-in on this
 * machine (RESEND_API_URL + a fake push subscription), so no email and no
 * notification leaves. Real Chromium drives it at phone and desktop size:
 * open a piece, Make an offer, write, give a number, send; then the row, the
 * push (decrypted here, the way the phone would) and the email are checked,
 * and MA Admin must list the chat. Every row written is deleted at the end.
 */
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { createECDH, createDecipheriv, hkdfSync, randomBytes, webcrypto } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { neon } from "@neondatabase/serverless";
import { chromium } from "playwright";

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.resolve(process.argv[2] ?? path.join(repo, "build", "ma-chat-sim"));
mkdirSync(out, { recursive: true });
const PORT = 8799;
const MOCK = 9911;
const base = `http://127.0.0.1:${PORT}`;
const Q = "?store=mysterious-archive";
const KEY = JSON.parse(readFileSync(path.join(repo, "tools/ma-admin/.keys.json"), "utf8")).adminKey;
const sql = neon(process.env.DATABASE_URL);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b64u = (buf) => Buffer.from(buf).toString("base64url");
let passed = 0;
const ok = (cond, what) => { assert.ok(cond, what); passed++; console.log("  ok  " + what); };

/* ---- stand-ins: Resend and the phone's push service ---- */
const mails = [];
const pushes = [];
const ua = createECDH("prime256v1"); // the "phone": its keys, so the push can be opened here
ua.generateKeys();
const authSecret = randomBytes(16);
function openPush(body) {
  const salt = body.subarray(0, 16);
  const idLen = body[20];
  const asPublic = body.subarray(21, 21 + idLen);
  const sealed = body.subarray(21 + idLen);
  const shared = ua.computeSecret(asPublic);
  const prk = Buffer.from(hkdfSync("sha256", shared, authSecret, Buffer.concat([Buffer.from("WebPush: info\0"), ua.getPublicKey(), asPublic]), 32));
  const cek = Buffer.from(hkdfSync("sha256", prk, salt, Buffer.from("Content-Encoding: aes128gcm\0"), 16));
  const nonce = Buffer.from(hkdfSync("sha256", prk, salt, Buffer.from("Content-Encoding: nonce\0"), 12));
  const d = createDecipheriv("aes-128-gcm", cek, nonce);
  d.setAuthTag(sealed.subarray(sealed.length - 16));
  const plain = Buffer.concat([d.update(sealed.subarray(0, sealed.length - 16)), d.final()]);
  return JSON.parse(plain.subarray(0, plain.lastIndexOf(2)).toString("utf8"));
}
const mock = createServer((req, res) => {
  const chunks = [];
  req.on("data", (c) => chunks.push(c)).on("end", () => {
    const body = Buffer.concat(chunks);
    if (req.url === "/resend") {
      mails.push({ auth: req.headers.authorization, body: JSON.parse(body.toString("utf8")) });
      res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ id: "mock-" + mails.length }));
    } else if (req.url.startsWith("/push/")) {
      let message = null, error = null;
      try { message = openPush(body); } catch (e) { error = String(e); }
      pushes.push({ headers: req.headers, message, error });
      res.writeHead(201).end();
    } else res.writeHead(404).end();
  });
}).listen(MOCK, "127.0.0.1");

/* ---- the built worker, locally ---- */
const pair = await webcrypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign"]);
const jwk = await webcrypto.subtle.exportKey("jwk", pair.privateKey);
const vapidPublic = b64u(Buffer.from(await webcrypto.subtle.exportKey("raw", pair.publicKey)));
writeFileSync(path.join(repo, "build/server/.dev.vars"), [
  `DATABASE_URL=${JSON.stringify(process.env.DATABASE_URL)}`,
  `VAPID_PUBLIC_KEY=${vapidPublic}`,
  `VAPID_PRIVATE_KEY=${jwk.d}`,
  `RESEND_API_KEY=re_sim_not_a_key`,
  `RESEND_API_URL=http://127.0.0.1:${MOCK}/resend`,
  "",
].join("\n"));
const child = spawn(path.join(repo, "node_modules/.bin/wrangler"), ["dev", "-c", "build/server/wrangler.json", "--port", String(PORT), "--ip", "127.0.0.1", "--local"], {
  cwd: repo, env: { ...process.env, CI: "1", WRANGLER_SEND_METRICS: "false" }, stdio: ["ignore", "pipe", "pipe"], detached: true,
});
let wlog = "";
child.stdout.on("data", (d) => (wlog += d));
child.stderr.on("data", (d) => (wlog += d));

const created = [];
let browser;
let failed = null;
try {
  for (let i = 0; ; i++) {
    try { const r = await fetch(`${base}/healthz`); if (r.ok) break; } catch {}
    if (i > 120) throw new Error("wrangler dev did not start:\n" + wlog.slice(-2000));
    await sleep(500);
  }
  console.log("worker up:", await (await fetch(`${base}/healthz`)).text());

  const [piece] = await sql`select p.handle, p.title, v.id as variant_id from products p join variants v on v.product_id=p.id and v.is_default join stores s on s.id=p.store_id
    where s.slug='mysterious-archive' and p.status='active' and not p.archive_hidden and v.available>0 and coalesce(v.label,'') !~* 'not for sale' order by p.title limit 1`;
  const pieceUrl = `${base}/archive/${piece.handle}${Q}`;
  console.log("piece:", piece.handle);

  browser = await chromium.launch({ channel: "chromium" }); // full Chromium (new headless): it can draw notifications, the headless shell cannot
  const errors = [];
  const watch = (page, name) => {
    page.on("pageerror", (e) => errors.push(`${name}: ${e.message}`));
    // Local R2 is empty: pictures come from the live site so the screenshots show the real page.
    page.route("**/media/**", async (route) => {
      try {
        const r = await fetch("https://mysteriousarchive.com" + new URL(route.request().url()).pathname);
        await route.fulfill({ status: r.status, contentType: r.headers.get("content-type") ?? "image/jpeg", body: Buffer.from(await r.arrayBuffer()) });
      } catch { await route.abort(); }
    });
  };
  const fakeSub = { endpoint: `http://127.0.0.1:${MOCK}/push/sim-device`, keys: { p256dh: b64u(ua.getPublicKey()), auth: b64u(authSecret) } };

  /* 1. MA Admin: Enable notifications stores this device (the push service itself is the stand-in). */
  console.log("\nMA Admin: enable notifications");
  const adminCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, permissions: ["notifications"], userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1 HeadlessSim" });
  await adminCtx.addInitScript((sub) => {
    // Like a real phone, the stand-in remembers its subscription across reloads.
    const make = () => ({ endpoint: sub.endpoint, toJSON: () => sub, unsubscribe: async () => true });
    PushManager.prototype.getSubscription = async () => (localStorage.getItem("sim-sub") ? make() : null);
    PushManager.prototype.subscribe = async (opts) => { window.__subscribeOpts = { visible: opts.userVisibleOnly, keyBytes: new Uint8Array(opts.applicationServerKey).length }; localStorage.setItem("sim-sub", "1"); return make(); };
  }, fakeSub);
  const admin = await adminCtx.newPage();
  watch(admin, "admin");
  const adminUrl = `${base}/archive/admin/chats?k=${KEY}&store=mysterious-archive`;
  ok((await admin.goto(adminUrl)).status() === 200, "admin page opens with the key");
  ok((await (await fetch(`${base}/archive/admin/chats?k=wrong&store=mysterious-archive`)).status) === 404, "admin page is 404 without the right key");
  const manifestHref = await admin.locator('link[rel="manifest"]').getAttribute("href");
  const manifest = await (await fetch(base + manifestHref)).json();
  ok(manifest.name === "MA Admin" && manifest.display === "standalone" && manifest.start_url.includes(KEY) && manifest.icons.length >= 2, "manifest: MA Admin, standalone, starts on the chats");
  for (const icon of manifest.icons) ok((await fetch(base + icon.src)).status === 200, `icon ${icon.src} is served`);
  ok((await fetch(`${base}/archive/admin/manifest.webmanifest?k=nope`)).status === 404, "manifest is 404 without the key");
  ok((await fetch(`${base}/ma-admin-sw.js`)).status === 200, "service worker file is served");
  await admin.locator(".maa-bell").waitFor();
  ok((await admin.locator(".maa-bell").innerText()) === "Enable notifications", "Enable notifications button shows");
  ok(await admin.evaluate(async () => Boolean(await navigator.serviceWorker.getRegistration("/archive/admin/"))), "service worker registered for /archive/admin/");
  await admin.locator(".maa-bell").click();
  await admin.locator('.maa-bell[data-bell="on"]').waitFor();
  ok((await admin.evaluate(() => window.__subscribeOpts)).keyBytes === 65, "browser was asked to subscribe with the VAPID key (65 bytes)");
  const subRows = await sql`select * from ma_chat_push where endpoint=${fakeSub.endpoint}`;
  ok(subRows.length === 1 && subRows[0].p256dh === fakeSub.keys.p256dh, "subscription saved in ma_chat_push");
  await admin.screenshot({ path: path.join(out, "admin-empty-or-before.png") });
  // The service worker itself: hand it a push the way the phone's push service would, and see the notification it draws.
  const cdp = await adminCtx.newCDPSession(admin);
  const regs = new Map();
  cdp.on("ServiceWorker.workerRegistrationUpdated", (e) => e.registrations.forEach((x) => regs.set(x.scopeURL, x.registrationId)));
  await cdp.send("ServiceWorker.enable");
  let regId;
  for (let i = 0; i < 40 && !regId; i++) { regId = [...regs].find(([scope]) => scope.endsWith("/archive/admin/"))?.[1]; if (!regId) await sleep(250); }
  await cdp.send("ServiceWorker.deliverPushMessage", { origin: base, registrationId: regId, data: JSON.stringify({ title: "New chat · Sim Piece", body: "+1 212 555 0142\nhello", url: "/archive/admin/chats?k=x#c-1", tag: "ma-chat-sim" }) });
  let shown = [];
  for (let i = 0; i < 20 && !shown.length; i++) { await sleep(250); shown = await admin.evaluate(async () => (await (await navigator.serviceWorker.getRegistration("/archive/admin/")).getNotifications()).map((n) => ({ title: n.title, body: n.body, tag: n.tag, url: n.data?.url, icon: n.icon }))); }
  ok(shown.length === 1 && shown[0].title === "New chat · Sim Piece" && shown[0].body.includes("+1 212 555 0142") && shown[0].url.includes("#c-1") && shown[0].icon.endsWith("/archive-app-192.png"), "service worker turns a push into the notification (title, number, link, icon): " + JSON.stringify(shown));

  /* 2. Phone: product page -> chat -> message -> US number -> sent. */
  console.log("\nPhone: product page and chat");
  const phoneCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1 HeadlessSim" });
  const phone = await phoneCtx.newPage();
  watch(phone, "phone");
  ok((await phone.goto(pieceUrl, { waitUntil: "networkidle" })).status() === 200, "piece page opens (phone)");
  const html = await phone.content();
  ok(!/ig\.me|instagram:\/\/|Paste it in our Instagram/i.test(html), "no Instagram ordering link on the page");
  ok(!/\$\s?\d/.test(await phone.locator(".ma-buy").innerText()), "no price in the buy box");
  await phone.screenshot({ path: path.join(out, "phone-1-piece.png") });
  await phone.locator(".ma-bb-sticky button").tap();
  await phone.locator(".ma-chat-back.is-open .ma-chat").waitFor();
  await sleep(400);
  await phone.screenshot({ path: path.join(out, "phone-2-chat-open.png") });
  ok(await phone.locator(".ma-chat-piece img").evaluate((i) => i.complete && i.naturalWidth > 0), "piece photo shows in the chat");
  ok((await phone.locator(".ma-chat-piece strong").innerText()).length > 3, "piece title shows in the chat");
  ok(await phone.locator(".ma-chat-send").isDisabled(), "send is off until something is written");
  const MSG = "[SIM TEST] Would you take 2,000 for this? I can pay today.";
  await phone.locator(".ma-chat-bar textarea").fill(MSG);
  await phone.locator(".ma-chat-send").tap();
  await phone.locator(".ma-chat-tel").waitFor();
  ok((await sql`select count(*)::int n from ma_chats where messages::text like '%[SIM TEST]%'`)[0].n === 0, "nothing is stored before the phone step");
  ok((await phone.locator(".ma-chat-country span").innerText()) === "US +1", "country picker starts on US +1");
  await sleep(300);
  await phone.screenshot({ path: path.join(out, "phone-3-phone-step.png") });
  await phone.locator(".ma-chat-tel").pressSequentially("21255");
  await phone.locator(".ma-chat-send").tap();
  ok((await phone.locator(".ma-chat-error").innerText()) === "Enter a valid phone number.", "a short number is refused in the chat");
  await phone.locator(".ma-chat-tel").pressSequentially("50142");
  ok((await phone.locator(".ma-chat-tel").inputValue()) === "(212) 555-0142", "US number formats as (212) 555-0142 while typing");
  for (let i = 0; i < 5; i++) await phone.locator(".ma-chat-tel").press("Backspace");
  ok((await phone.locator(".ma-chat-tel").inputValue()) === "(212) 55", "backspace walks back through the formatting");
  await phone.locator(".ma-chat-tel").pressSequentially("50142");
  await phone.screenshot({ path: path.join(out, "phone-4-number-typed.png") });
  await phone.locator(".ma-chat-send").tap();
  await phone.getByText("Got it. We'll text you shortly from our number.").waitFor();
  await sleep(300);
  await phone.screenshot({ path: path.join(out, "phone-5-sent.png") });
  // The welcome pop-up (3.5 s after load) must not have drawn itself over the open chat.
  ok((await phone.locator('[aria-label="Welcome offer"]').count()) === 0, "welcome pop-up stays away while the chat is open");

  let rows = await sql`select * from ma_chats where messages::text like '%[SIM TEST]%' order by created_at`;
  ok(rows.length === 1, "one row in ma_chats");
  const row = rows[0];
  created.push(row.id);
  ok(row.phone === "+12125550142" && row.phone_country === "US", "phone stored as +12125550142 (US)");
  ok(row.messages.length === 1 && row.messages[0].body === MSG, "message stored");
  ok(row.product_handle === piece.handle && row.product_title === piece.title && row.variant_id === piece.variant_id, "piece stored");
  ok(row.page_url.startsWith(`${base}/archive/${piece.handle}`), "page URL stored");
  ok(Date.now() - new Date(row.created_at).getTime() < 120_000, "time stored");

  for (let i = 0; i < 40 && (pushes.length < 1 || mails.length < 1); i++) await sleep(250);
  ok(pushes.length === 1, "one push sent to the device");
  const p = pushes[0];
  ok(!p.error && p.message, "push opens with the device's keys (RFC 8291) " + (p.error ?? ""));
  ok(/^vapid t=[\w-]+\.[\w-]+\.[\w-]+, k=/.test(p.headers.authorization) && p.headers.authorization.endsWith(vapidPublic), "push carries the VAPID signature");
  ok(p.headers["content-encoding"] === "aes128gcm" && p.headers.ttl === "86400", "push headers: aes128gcm, TTL");
  ok(p.message.title.startsWith("New chat · ") && p.message.body.includes("+1 212 555 0142") && p.message.body.includes("2,000"), "push says: New chat, the number, the message");
  ok(p.message.url.includes(`/archive/admin/chats?k=${KEY}`) && p.message.url.endsWith(`#c-${row.id}`), "tapping the push opens that chat in MA Admin");
  ok(mails.length === 1, "one email handed to Resend");
  const m = mails[0].body;
  ok(mails[0].auth === "Bearer re_sim_not_a_key", "Resend call carries the API key");
  ok(m.to[0] === "mysterious@" + "mysteriousarchive.com" && /blackreaper\.us>$/.test(m.from), "email to the archive mailbox, from the verified sender");
  ok(m.text.includes("+1 212 555 0142") && m.text.includes(MSG) && m.text.includes(`/archive/${piece.handle}`), "email has the phone, the message and the piece link");
  ok(m.subject.includes("+1 212 555 0142"), "email subject has the number");
  for (let i = 0; i < 20 && !(await sql`select notify from ma_chats where id=${row.id}`)[0].notify; i++) await sleep(250);
  const note = (await sql`select notify from ma_chats where id=${row.id}`)[0].notify;
  ok(note && note.push.join() === "201" && note.email.ok === true, "the row records what the push service and Resend answered");

  // A follow-up in the same chat: stored, pushed, not mailed again.
  await phone.locator(".ma-chat-bar textarea").fill("[SIM TEST] Also, do you have the box?");
  await phone.locator(".ma-chat-send").tap();
  await phone.locator(".ma-chat-me p", { hasText: "do you have the box" }).waitFor();
  for (let i = 0; i < 40 && pushes.length < 2; i++) await sleep(250);
  rows = await sql`select * from ma_chats where id=${row.id}`;
  ok(rows[0].messages.length === 2, "follow-up stored on the same chat");
  ok(pushes.length === 2 && pushes[1].message?.title.startsWith("New message · "), "follow-up pushed");
  await sleep(600);
  ok(mails.length === 1, "follow-up is not mailed a second time");
  // Close and reopen: the same conversation is there.
  await phone.locator(".ma-chat-x").tap();
  await phone.locator(".ma-chat").waitFor({ state: "detached" });
  await phone.locator(".ma-bb-sticky button").tap();
  await phone.getByText("Got it. We'll text you shortly from our number.").waitFor();
  ok(true, "reopening the chat shows the same conversation");

  /* 3. Desktop: side panel, a number from another country. */
  console.log("\nDesktop: side panel, UK number");
  const deskCtx = await browser.newContext({ viewport: { width: 1440, height: 900 }, userAgent: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 HeadlessSim" });
  const desk = await deskCtx.newPage();
  watch(desk, "desktop");
  await desk.goto(pieceUrl, { waitUntil: "networkidle" });
  await desk.screenshot({ path: path.join(out, "desktop-1-piece.png") });
  ok(!(await desk.locator(".ma-bb-sticky").isVisible()), "no sticky bar on desktop");
  await desk.locator(".ma-bb-actions button").click();
  await desk.locator(".ma-chat-back.is-open .ma-chat").waitFor();
  await sleep(400);
  const box = await desk.locator(".ma-chat").boundingBox();
  ok(Math.round(box.x + box.width) === 1440 && box.width === 420 && box.height === 900, "desktop: 420 px panel on the right, full height");
  await desk.locator(".ma-chat-bar textarea").fill("[SIM TEST] Is this still available? I am in London.");
  await desk.locator(".ma-chat-bar textarea").press("Enter");
  await desk.locator(".ma-chat-tel").waitFor();
  const options = await desk.locator(".ma-chat-country select option").count();
  ok(options > 200, `country picker lists every country (${options})`);
  ok((await desk.locator(".ma-chat-country select option").first().innerText()) === "United States (+1)", "United States is first in the list");
  await desk.locator(".ma-chat-country select").selectOption("GB");
  ok((await desk.locator(".ma-chat-country span").innerText()) === "GB +44", "picked GB +44");
  await desk.locator(".ma-chat-tel").pressSequentially("07400123456");
  await sleep(200);
  await desk.screenshot({ path: path.join(out, "desktop-2-phone-step.png") });
  await desk.locator(".ma-chat-tel").press("Enter");
  await desk.getByText("Got it. We'll text you shortly from our number.").waitFor();
  await sleep(300);
  await desk.screenshot({ path: path.join(out, "desktop-3-sent.png") });
  rows = await sql`select * from ma_chats where messages::text like '%I am in London%'`;
  ok(rows.length === 1 && rows[0].phone === "+447400123456" && rows[0].phone_country === "GB", "UK number stored as +447400123456 (GB)");
  created.push(rows[0].id);
  // Escape closes; the page scrolls again.
  await desk.keyboard.press("Escape");
  await desk.locator(".ma-chat").waitFor({ state: "detached" });
  ok((await desk.evaluate(() => document.body.style.overflow)) !== "hidden", "Escape closes the chat and frees the page");

  /* 4. Guards: honeypot, bad input, wrong origin, rate limit. */
  console.log("\nGuards");
  const send = (fields, headers = {}) => fetch(`${base}/archive/api/chat-send${Q}`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded", origin: base, ...headers }, body: new URLSearchParams({ variantId: piece.variant_id, message: "[SIM TEST] guard", phone: "(646) 555-0101", country: "US", pageUrl: pieceUrl, ...fields }) }).then(async (r) => ({ status: r.status, ...(await r.json()) }));
  const count = async () => (await sql`select count(*)::int n from ma_chats where messages::text like '%[SIM TEST]%'`)[0].n;
  const before = await count();
  let r = await send({ company: "Acme Bots Inc" });
  ok(r.ok === true && (await count()) === before, "honeypot: a bot is told ok and nothing is stored");
  r = await send({ phone: "12345" });
  ok(r.status === 400 && r.field === "phone", "server refuses a bad phone number");
  r = await send({ message: "   " });
  ok(r.status === 400 && r.field === "message", "server refuses an empty message");
  r = await send({ variantId: "00000000-0000-0000-0000-000000000000" });
  ok(r.status === 400, "server refuses an unknown piece");
  r = await send({}, { origin: "https://evil.example" });
  ok(r.status === 403, "a post from another site is refused");
  ok((await count()) === before, "none of those stored anything");
  const mailsBefore = mails.length;
  let accepted = 0, refused = 0;
  for (let i = 0; i < 5; i++) { r = await send({ message: `[SIM TEST] rate ${i}` }); if (r.ok) { accepted++; created.push(r.id); } else refused++; }
  ok(accepted === 3 && refused === 2, `rate limit: 5 chats an hour per address (2 from the browser + ${accepted} here, ${refused} refused)`);
  r = await fetch(`${base}/archive/api/chat-more${Q}`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded", origin: base }, body: new URLSearchParams({ id: row.id, token: "x".repeat(48), message: "[SIM TEST] forged" }) }).then((x) => x.json());
  ok(r.ok === false, "a follow-up with the wrong token is refused");
  for (let i = 0; i < 40 && mails.length < mailsBefore + 3; i++) await sleep(250);

  /* 5. MA Admin lists the chats. */
  console.log("\nMA Admin: the list");
  await admin.reload({ waitUntil: "networkidle" });
  const card = admin.locator(`#c-${row.id}`);
  await card.waitFor();
  ok((await admin.locator(".maa-chat").first().getAttribute("id")) !== `c-${row.id}` && (await admin.locator(".maa-chat").count()) >= 5, "newest first (later chats sit above the first one)");
  const firstTime = (await sql`select created_at from ma_chats where id=${row.id}`)[0].created_at;
  const wantTime = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(firstTime));
  ok((await card.locator(".maa-piece span").innerText()) === `${wantTime} · Athens`, `time shown in Athens time (${wantTime})`);
  ok((await card.locator(".maa-piece strong").innerText()).length > 3 && await card.locator(".maa-piece img").evaluate((i) => i.complete && i.naturalWidth > 0), "piece thumb and title show");
  ok((await card.locator(".maa-msgs p").allInnerTexts()).join("|") === `${MSG}|[SIM TEST] Also, do you have the box?`, "both messages show");
  ok((await card.locator(".maa-phone").innerText()) === "+1 212 555 0142" && (await card.locator(".maa-phone").getAttribute("href")) === "sms:+12125550142", "phone shows and opens a text");
  const hrefs = await card.locator(".maa-acts a").evaluateAll((as) => as.map((a) => a.getAttribute("href")));
  ok(hrefs.join(" ") === "sms:+12125550142 tel:+12125550142 https://wa.me/12125550142", "Text, Call and WhatsApp links are right");
  await card.scrollIntoViewIfNeeded();
  await admin.screenshot({ path: path.join(out, "admin-list.png") });
  await card.locator(".maa-acts button").tap();
  await card.locator(".maa-acts button.done").waitFor();
  ok((await sql`select replied_at from ma_chats where id=${row.id}`)[0].replied_at !== null, "Mark as replied is saved");
  await admin.screenshot({ path: path.join(out, "admin-replied.png") });
  await card.locator(".maa-acts button").tap();
  await card.locator(".maa-acts button:not(.done)").waitFor();
  ok((await sql`select replied_at from ma_chats where id=${row.id}`)[0].replied_at === null, "and can be undone");
  // The Test button sends a push to this device.
  const pushesBefore = pushes.length;
  await admin.locator('.maa-bell[data-bell="on"]').tap();
  await admin.getByText("Test sent.").waitFor();
  ok(pushes.length === pushesBefore + 1 && pushes.at(-1).message?.body === "Notifications are on.", "Notifications on · Test sends a push");
  // A wide screen too.
  const wide = await deskCtx.newPage();
  watch(wide, "admin-desktop");
  await wide.goto(adminUrl, { waitUntil: "networkidle" });
  await wide.screenshot({ path: path.join(out, "admin-desktop.png") });
  // A push service that says the phone is gone (410): the subscription is dropped.
  await sql`update ma_chat_push set endpoint=${`http://127.0.0.1:${MOCK}/gone`} where endpoint=${fakeSub.endpoint}`;
  r = await fetch(`${base}/archive/api/admin-testpush${Q}`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded", origin: base }, body: new URLSearchParams({ k: KEY }) }).then((x) => x.json());
  ok(r.ok === false && (await sql`select count(*)::int n from ma_chat_push where endpoint like ${`http://127.0.0.1:${MOCK}/%`}`)[0].n === 0, "a dead subscription (404) is removed");
  r = await fetch(`${base}/archive/api/admin-list${Q}`, { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded", origin: base }, body: new URLSearchParams({ k: "wrong" }) });
  ok(r.status === 404, "admin API is 404 without the key");

  ok(errors.length === 0, "no page errors in any window" + (errors.length ? ": " + errors.join(" | ") : ""));
  console.log(`\nALL ${passed} CHECKS PASSED. Screenshots: ${out}`);
} catch (e) {
  failed = e;
  console.error("\nFAILED:", e?.message ?? e);
  console.error(wlog.slice(-1500));
} finally {
  const gone = await sql`delete from ma_chats where messages::text like '%[SIM TEST]%' returning id`;
  await sql`delete from ma_chat_push where endpoint like ${`http://127.0.0.1:${MOCK}/%`}`;
  console.log(`cleaned up: ${gone.length} test chats deleted`);
  await browser?.close().catch(() => {});
  try { process.kill(-child.pid, "SIGTERM"); } catch {}
  mock.close();
  try { writeFileSync(path.join(repo, "build/server/.dev.vars"), ""); } catch {}
}
process.exit(failed ? 1 : 0);
