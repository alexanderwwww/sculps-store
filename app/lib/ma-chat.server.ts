/**
 * Mysterious Archive on-page chat (Alex, 4 Dec 2026: "Make an offer" opens a
 * chat on the page, not Instagram).
 *
 * The customer writes first, then leaves the number to text back. No account.
 * Every new chat is pushed to the Home-Screen "MA Admin" app (web push, VAPID)
 * and mailed through Resend as a backup. The admin page is opened by one long
 * key in its address (tools/ma-admin/.keys.json), no sign-in.
 */
import { and, desc, eq, gt, inArray, sql } from "drizzle-orm";
import { parsePhoneNumberFromString, type CountryCode } from "libphonenumber-js/min";
import type { makeDb } from "../db/client";
import { maChatPush, maChats, products, variants } from "../db/schema";
import { sendEmail, esc } from "./email.server";
import { sendPush, type PushMessage } from "./push.server";
import keys from "../../tools/ma-admin/.keys.json";

type DB = ReturnType<typeof makeDb>;
type Store = { id: string; slug: string; name: string };

export const ADMIN_KEY: string = keys.adminKey;
/** Where the backup email goes, and the Resend-verified sender it leaves from. */
const NOTIFY_TO = "mysterious@mysteriousarchive.com";
const NOTIFY_FROM = "Mysterious Archive Chat <orders@blackreaper.us>";
const PER_IP_HOUR = 5;
const PER_IP_DAY = 15;
const MAX_MESSAGES = 12;
const MAX_BODY = 1500;

export type ChatRow = typeof maChats.$inferSelect;

function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export function adminKeyOk(key: unknown): boolean {
  return typeof key === "string" && ADMIN_KEY.length >= 32 && safeEqual(key, ADMIN_KEY);
}

async function sha256Hex(text: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function randomHex(bytes: number): string {
  const a = new Uint8Array(bytes);
  crypto.getRandomValues(a);
  return [...a].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** A phone number as typed plus the picked country -> E.164, or null when it is not a real number. */
export function cleanChatPhone(raw: string, country: string): { e164: string; country: string | null; display: string } | null {
  const value = String(raw ?? "").trim().slice(0, 40);
  if (!value) return null;
  const iso = /^[A-Za-z]{2}$/.test(country) ? (country.toUpperCase() as CountryCode) : undefined;
  let parsed;
  try {
    parsed = parsePhoneNumberFromString(value, iso);
  } catch {
    return null;
  }
  if (!parsed || !parsed.isValid()) return null;
  return { e164: parsed.number, country: parsed.country ?? iso ?? null, display: parsed.formatInternational() };
}

const shortTitle = (title: string) => title.replace(/^Chrome Hearts\s*/i, "");

export function adminChatsPath(localQuery = ""): string {
  return `/archive/admin/chats?k=${ADMIN_KEY}${localQuery ? `&${localQuery.replace(/^\?/, "")}` : ""}`;
}

/* ------------------------------------------------------------------ notify */

/** Web push to every subscribed MA Admin browser. Never throws. Returns the push services' answers. */
export async function pushChat(db: DB, env: Env, storeId: string, message: PushMessage): Promise<number[]> {
  const statuses: number[] = [];
  try {
    const subs = await db.select().from(maChatPush).where(eq(maChatPush.storeId, storeId));
    const dead: string[] = [];
    await Promise.all(
      subs.map(async (sub) => {
        let status = 0;
        try {
          status = await sendPush(env, sub, message);
        } catch {
          status = -1;
        }
        statuses.push(status);
        if (status === 404 || status === 410) dead.push(sub.id);
        else await db.update(maChatPush).set({ lastStatus: status, lastSentAt: new Date() }).where(eq(maChatPush.id, sub.id)).catch(() => {});
      }),
    );
    if (dead.length) await db.delete(maChatPush).where(inArray(maChatPush.id, dead));
  } catch {
    /* a notification never breaks the chat that caused it */
  }
  return statuses;
}

async function mailChat(env: Env, chat: ChatRow, origin: string): Promise<{ ok: boolean; reason?: string }> {
  const piece = shortTitle(chat.productTitle);
  const body = chat.messages.map((m) => m.body).join("\n\n");
  const productUrl = `${origin}/archive/${chat.productHandle}`;
  const adminUrl = `${origin}${adminChatsPath()}`;
  const shown = chat.phoneDisplay || chat.phone;
  const digits = chat.phone.replace(/\D/g, "");
  const text = `New chat on Mysterious Archive\n\nPiece: ${chat.productTitle}\n${productUrl}\n\nPhone: ${shown}\n\nMessage:\n${body}\n\nText: sms:${chat.phone}\nWhatsApp: https://wa.me/${digits}\nAll chats: ${adminUrl}\n`;
  const html = `<div style="font-family:Arial,Helvetica,sans-serif;color:#171717;font-size:15px;line-height:1.55;max-width:560px">
<p style="font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#777;margin:0 0 6px">New chat · Mysterious Archive</p>
<p style="font-size:20px;font-weight:600;margin:0 0 4px"><a href="${esc(productUrl)}" style="color:#171717">${esc(piece)}</a></p>
<p style="font-size:22px;font-weight:700;margin:14px 0 4px"><a href="sms:${esc(chat.phone)}" style="color:#171717;text-decoration:none">${esc(shown)}</a></p>
<p style="margin:0 0 16px"><a href="sms:${esc(chat.phone)}" style="color:#0b5fd1">Text</a> &nbsp;·&nbsp; <a href="tel:${esc(chat.phone)}" style="color:#0b5fd1">Call</a> &nbsp;·&nbsp; <a href="https://wa.me/${digits}" style="color:#0b5fd1">WhatsApp</a></p>
<div style="background:#f5f5f5;border-radius:14px;padding:14px 16px;white-space:pre-wrap">${esc(body)}</div>
<p style="margin:18px 0 0"><a href="${esc(adminUrl)}" style="display:inline-block;background:#000;color:#fff;padding:12px 22px;border-radius:4px;text-decoration:none;font-weight:600">Open MA Admin</a></p>
</div>`;
  try {
    const sent = await sendEmail(env, { from: NOTIFY_FROM, to: NOTIFY_TO, subject: `New chat: ${piece} · ${shown}`, html, text });
    return sent.ok ? { ok: true } : { ok: false, reason: sent.reason };
  } catch (error) {
    return { ok: false, reason: error instanceof Error ? error.message : "send failed" };
  }
}

async function notifyChat(db: DB, env: Env, chat: ChatRow, origin: string, opts: { email: boolean; localQuery: string }): Promise<void> {
  const last = chat.messages[chat.messages.length - 1]?.body ?? "";
  const [push, email] = await Promise.all([
    pushChat(db, env, chat.storeId, {
      title: `${chat.messages.length > 1 ? "New message" : "New chat"} · ${shortTitle(chat.productTitle)}`.slice(0, 110),
      body: `${chat.phoneDisplay || chat.phone}\n${last}`.slice(0, 300),
      url: `${adminChatsPath(opts.localQuery)}#c-${chat.id}`,
      tag: `ma-chat-${chat.id}`,
    }),
    opts.email ? mailChat(env, chat, origin) : Promise.resolve(chat.notify?.email ?? null),
  ]);
  // Kept on the row so "did it ring, did the email go" is read, never guessed.
  await db.update(maChats).set({ notify: { push, email, at: new Date().toISOString() } }).where(eq(maChats.id, chat.id)).catch(() => {});
}

/* ------------------------------------------------------------------ customer side */

export type ChatInput = {
  variantId: string;
  message: string;
  phone: string;
  country: string;
  pageUrl: string;
  /** the honeypot: a field people never see. Anything in it means a bot. */
  trap: string;
};

export async function createChat(
  db: DB,
  env: Env,
  ctx: { waitUntil(p: Promise<unknown>): void },
  store: Store,
  input: ChatInput,
  request: Request,
): Promise<{ ok: boolean; reason?: string; field?: "phone" | "message"; id?: string; token?: string; phone?: string }> {
  // A bot that filled the hidden field is told "sent" and nothing is kept or notified.
  if (input.trap.trim()) return { ok: true, id: "", token: "", phone: "" };

  const body = input.message.replace(/\r\n/g, "\n").trim();
  if (!body) return { ok: false, field: "message", reason: "Write your message first." };
  if (body.length > MAX_BODY) return { ok: false, field: "message", reason: `Keep it under ${MAX_BODY} characters.` };
  const phone = cleanChatPhone(input.phone, input.country);
  if (!phone) return { ok: false, field: "phone", reason: "Enter a valid phone number." };
  if (!/^[0-9a-f-]{36}$/i.test(input.variantId)) return { ok: false, reason: "This piece could not be found. Reload the page." };

  const [row] = await db
    .select({ product: products, variant: variants })
    .from(variants)
    .innerJoin(products, eq(products.id, variants.productId))
    .where(and(eq(variants.id, input.variantId), eq(products.storeId, store.id), eq(products.status, "active")))
    .limit(1);
  if (!row) return { ok: false, reason: "This piece could not be found. Reload the page." };

  const ip = (request.headers.get("cf-connecting-ip") ?? "local").slice(0, 64);
  const [{ hour, day }] = await db
    .select({
      hour: sql<number>`count(*) filter (where ${maChats.createdAt} > now() - interval '1 hour')::int`,
      day: sql<number>`count(*)::int`,
    })
    .from(maChats)
    .where(and(eq(maChats.ip, ip), gt(maChats.createdAt, new Date(Date.now() - 86400_000))));
  if (hour >= PER_IP_HOUR || day >= PER_IP_DAY) return { ok: false, reason: "We have your messages. We will be in touch shortly." };

  const url = new URL(request.url);
  let pageUrl = `${url.origin}/archive/${row.product.handle}`;
  try {
    const given = new URL(input.pageUrl);
    if (given.host === url.host) pageUrl = given.toString().slice(0, 500);
  } catch {
    /* keep the address built from the piece */
  }

  const token = randomHex(24);
  const [chat] = await db
    .insert(maChats)
    .values({
      storeId: store.id,
      productId: row.product.id,
      variantId: row.variant.id,
      productTitle: row.product.title,
      productHandle: row.product.handle,
      productImage: row.product.images?.[0]?.thumb ?? row.product.images?.[0]?.url ?? null,
      phone: phone.e164,
      phoneCountry: phone.country,
      phoneDisplay: phone.display,
      messages: [{ body, at: new Date().toISOString() }],
      pageUrl,
      ip,
      userAgent: (request.headers.get("user-agent") ?? "").slice(0, 300),
      tokenHash: await sha256Hex(token),
    })
    .returning();

  const localQuery = url.searchParams.has("store") ? `store=${store.slug}` : "";
  ctx.waitUntil(notifyChat(db, env, chat, url.origin, { email: true, localQuery }));
  return { ok: true, id: chat.id, token, phone: phone.display };
}

/** A follow-up from the same browser that started the chat. Pushed, not mailed again. */
export async function addChatMessage(
  db: DB,
  env: Env,
  ctx: { waitUntil(p: Promise<unknown>): void },
  store: Store,
  input: { id: string; token: string; message: string },
  request: Request,
): Promise<{ ok: boolean; reason?: string }> {
  const body = input.message.replace(/\r\n/g, "\n").trim();
  if (!body) return { ok: false, reason: "Write your message first." };
  if (body.length > MAX_BODY) return { ok: false, reason: `Keep it under ${MAX_BODY} characters.` };
  if (!/^[0-9a-f-]{36}$/i.test(input.id) || input.token.length < 20) return { ok: false, reason: "This chat has closed. Start a new one." };
  const [chat] = await db.select().from(maChats).where(and(eq(maChats.id, input.id), eq(maChats.storeId, store.id))).limit(1);
  if (!chat || !safeEqual(chat.tokenHash, await sha256Hex(input.token))) return { ok: false, reason: "This chat has closed. Start a new one." };
  if (chat.messages.length >= MAX_MESSAGES) return { ok: false, reason: "We have your messages. We will be in touch shortly." };
  const [updated] = await db
    .update(maChats)
    .set({ messages: [...chat.messages, { body, at: new Date().toISOString() }], updatedAt: new Date(), repliedAt: null })
    .where(eq(maChats.id, chat.id))
    .returning();
  const url = new URL(request.url);
  ctx.waitUntil(notifyChat(db, env, updated, url.origin, { email: false, localQuery: url.searchParams.has("store") ? `store=${store.slug}` : "" }));
  return { ok: true };
}

/* ------------------------------------------------------------------ admin side */

export async function listChats(db: DB, storeId: string, limit = 200): Promise<ChatRow[]> {
  return db.select().from(maChats).where(eq(maChats.storeId, storeId)).orderBy(desc(maChats.createdAt)).limit(limit);
}

export async function setChatReplied(db: DB, storeId: string, id: string, replied: boolean): Promise<boolean> {
  if (!/^[0-9a-f-]{36}$/i.test(id)) return false;
  const rows = await db
    .update(maChats)
    .set({ repliedAt: replied ? new Date() : null })
    .where(and(eq(maChats.id, id), eq(maChats.storeId, storeId)))
    .returning({ id: maChats.id });
  return rows.length === 1;
}

export async function savePushSubscription(
  db: DB,
  storeId: string,
  sub: { endpoint?: unknown; keys?: { p256dh?: unknown; auth?: unknown } },
  label: string,
): Promise<{ ok: boolean; reason?: string }> {
  const endpoint = String(sub?.endpoint ?? "");
  const p256dh = String(sub?.keys?.p256dh ?? "");
  const auth = String(sub?.keys?.auth ?? "");
  let okUrl = false;
  try {
    const u = new URL(endpoint);
    okUrl = u.protocol === "https:" || u.hostname === "127.0.0.1" || u.hostname === "localhost";
  } catch {
    okUrl = false;
  }
  if (!okUrl || p256dh.length < 40 || auth.length < 10) return { ok: false, reason: "This browser did not give a notification address." };
  await db
    .insert(maChatPush)
    .values({ storeId, endpoint, p256dh, auth, label: label.slice(0, 80) || null })
    .onConflictDoUpdate({ target: maChatPush.endpoint, set: { p256dh, auth, storeId, label: label.slice(0, 80) || null } });
  return { ok: true };
}

export async function removePushSubscription(db: DB, storeId: string, endpoint: string): Promise<void> {
  await db.delete(maChatPush).where(and(eq(maChatPush.storeId, storeId), eq(maChatPush.endpoint, endpoint)));
}

export async function pushSubscriptionCount(db: DB, storeId: string): Promise<number> {
  const [{ n }] = await db.select({ n: sql<number>`count(*)::int` }).from(maChatPush).where(eq(maChatPush.storeId, storeId));
  return n;
}
