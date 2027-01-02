/**
 * Mysterious Archive welcome pop-up: capture a lead (email and/or phone) and
 * hand back a welcome discount code that actually works at checkout.
 *
 * The browser never decides the amount. The percent is a store setting
 * (`welcome_popup_percent`, default 10 — Alex sets the exact %). The code is a
 * single standing percentage code, `WELCOME`, once per customer, with no usage
 * limit and no expiry; it is created or refreshed to the current percent each
 * time someone signs up, so changing the setting changes the code with no
 * deploy. It is `oncePerCustomer`, so `publicOffer()` never picks it up as the
 * store-wide shouted coupon — it stays the pop-up's own reward.
 */
import { and, eq } from "drizzle-orm";
import type { DB } from "~/db/client";
import { discounts, marketingSubscribers } from "~/db/schema";
import { looksLikeEmail, normaliseEmail, upsertCustomer } from "./customers.server";

export const WELCOME_CODE = "WELCOME";
export const DEFAULT_WELCOME_PERCENT = 10;

type PopupStore = {
  id: string;
  welcomePopupEnabled?: boolean | null;
  welcomePopupPercent?: number | null;
};

type Geo = { city?: string | null; region?: string | null; country?: string | null };

/** Keep leading + for international numbers; require at least 7 digits. */
function cleanPhone(value: string): string {
  const trimmed = (value || "").trim().replace(/[^\d+]/g, "");
  const digits = trimmed.replace(/\D/g, "");
  return digits.length >= 7 && digits.length <= 15 ? trimmed : "";
}

/**
 * Create the `WELCOME` percentage code, or refresh it to the current percent.
 * Returns the percent actually in force (clamped 1–90).
 */
export async function ensureWelcomeDiscount(db: DB, storeId: string, percent: number): Promise<number> {
  const value = Math.min(90, Math.max(1, Math.round(percent)));
  await db
    .insert(discounts)
    .values({
      storeId,
      code: WELCOME_CODE,
      kind: "percentage",
      value,
      appliesTo: "order",
      oncePerCustomer: true,
      active: true,
    })
    .onConflictDoUpdate({
      target: [discounts.storeId, discounts.code],
      set: {
        kind: "percentage",
        value,
        appliesTo: "order",
        oncePerCustomer: true,
        usageLimit: null,
        endsAt: null,
        startsAt: null,
        active: true,
      },
    });
  return value;
}

export type SubscribeResult =
  | { ok: true; code: string; percent: number }
  | { ok: false; reason: string };

export async function subscribeLead(
  db: DB,
  store: PopupStore,
  input: { email?: string; phone?: string; sessionId?: string | null; geo?: Geo },
): Promise<SubscribeResult> {
  if (store.welcomePopupEnabled === false) {
    return { ok: false, reason: "Sign-ups are closed right now." };
  }
  const email = normaliseEmail(input.email ?? "");
  const phone = cleanPhone(input.phone ?? "");
  const hasEmail = looksLikeEmail(email);
  if (!hasEmail && !phone) {
    return { ok: false, reason: "Enter a valid email or phone number." };
  }

  const percent = await ensureWelcomeDiscount(db, store.id, store.welcomePopupPercent ?? DEFAULT_WELCOME_PERCENT);

  // Email leads also land in the customer list with marketing consent, so the
  // existing flows and the campaign audience see them.
  if (hasEmail) {
    await upsertCustomer(db, store.id, {
      email,
      phone: phone || undefined,
      consent: true,
      sessionId: input.sessionId ?? undefined,
      geo: input.geo,
    }).catch(() => null);
  }

  await db
    .insert(marketingSubscribers)
    .values({
      storeId: store.id,
      email: hasEmail ? email : null,
      phone: phone || null,
      code: WELCOME_CODE,
      source: "popup",
      city: input.geo?.city ?? null,
      region: input.geo?.region ?? null,
      country: input.geo?.country ?? null,
    })
    .onConflictDoNothing()
    .catch(() => null);

  return { ok: true, code: WELCOME_CODE, percent };
}

/**
 * Every address this store may email for marketing: checkout consent on paid
 * orders, consented customers (which includes pop-up email leads), and
 * marketing-subscriber emails. Lower-cased and de-duplicated.
 */
export async function audienceEmails(db: DB, storeId: string): Promise<string[]> {
  const { customers, orders } = await import("~/db/schema");
  const [orderRows, customerRows, subRows] = await Promise.all([
    db
      .select({ email: orders.email, consent: orders.marketingConsent })
      .from(orders)
      .where(eq(orders.storeId, storeId)),
    db
      .select({ email: customers.email })
      .from(customers)
      .where(and(eq(customers.storeId, storeId), eq(customers.marketingConsent, true))),
    db
      .select({ email: marketingSubscribers.email })
      .from(marketingSubscribers)
      .where(eq(marketingSubscribers.storeId, storeId)),
  ]);
  const set = new Set<string>();
  for (const r of orderRows) if (r.consent && r.email) set.add(r.email.toLowerCase());
  for (const r of customerRows) if (r.email) set.add(r.email.toLowerCase());
  for (const r of subRows) if (r.email) set.add(r.email.toLowerCase());
  return [...set];
}

/* ------------------------------------------------------------ Black Friday */

/**
 * The Black Friday box (Alex, 28 Nov 2026): two offers, the visitor picks one,
 * leaves an email OR a phone (either is enough; both are kept when both are
 * typed: Alex, "they must give either email or phone"), and is handed the code
 * for the offer picked.
 *
 * - "two": BF50 — 50% off the whole order with 2 or more pieces in the bag.
 * - "all": CHROMEFRIDAY — 25% off everything.
 *
 * Both are ordinary rows in `discounts` (scripts/ma-blackfriday.mjs makes
 * them), ending Mon 30 Nov 2026 23:59 New York. The window, the 2-piece rule
 * and the amount are enforced by checkDiscount/priceCart on every price, so
 * the code shown here is only text; the box only hands out a code whose row
 * is live right now. The lead row records which offer was chosen
 * (marketing_subscribers.source = "blackfriday", code = BF50 | CHROMEFRIDAY).
 */
export const BF_OFFERS = { two: "BF50", all: "CHROMEFRIDAY" } as const;
export type BfOffer = keyof typeof BF_OFFERS;
export const BF_SOURCE = "blackfriday";

/** Both Black Friday codes active and inside their window, by this server's clock. */
export async function blackFridayLive(db: DB, storeId: string, now = new Date()): Promise<{ endsAt: string } | null> {
  const { inArray } = await import("drizzle-orm");
  const rows = await db
    .select()
    .from(discounts)
    .where(and(eq(discounts.storeId, storeId), inArray(discounts.code, Object.values(BF_OFFERS))));
  if (rows.length !== 2) return null;
  let endsAt: Date | null = null;
  for (const r of rows) {
    if (!r.active || !r.endsAt) return null;
    if (r.startsAt && now < new Date(r.startsAt)) return null;
    if (now > new Date(r.endsAt)) return null;
    if (!endsAt || new Date(r.endsAt) < endsAt) endsAt = new Date(r.endsAt);
  }
  return endsAt ? { endsAt: endsAt.toISOString() } : null;
}

export type BfClaimResult = { ok: true; code: string; offer: BfOffer } | { ok: false; reason: string };

export async function claimBlackFriday(
  db: DB,
  store: PopupStore,
  input: { offer?: string; email?: string; phone?: string; sessionId?: string | null; geo?: Geo; now?: Date },
): Promise<BfClaimResult> {
  const offer = input.offer === "two" || input.offer === "all" ? (input.offer as BfOffer) : null;
  if (!offer) return { ok: false, reason: "Choose your offer." };
  const rawEmail = (input.email ?? "").trim();
  const rawPhone = (input.phone ?? "").trim();
  if (!rawEmail && !rawPhone) return { ok: false, reason: "Enter your email or phone number." };
  const email = rawEmail ? normaliseEmail(rawEmail) : "";
  const phone = rawPhone ? cleanPhone(rawPhone) : "";
  // A field that was typed must be valid; an empty one is simply not given.
  if (rawEmail && !looksLikeEmail(email)) return { ok: false, reason: "Enter a valid email address." };
  if (rawPhone && !phone) return { ok: false, reason: "Enter a valid phone number." };
  if (!(await blackFridayLive(db, store.id, input.now))) return { ok: false, reason: "Black Friday has ended." };
  const code = BF_OFFERS[offer];

  // Customer list rows are keyed by email; a phone-only lead lives in marketing_subscribers.
  if (email) {
    await upsertCustomer(db, store.id, {
      email,
      phone: phone || undefined,
      consent: true,
      sessionId: input.sessionId ?? undefined,
      geo: input.geo,
    }).catch(() => null);
  }

  const inserted = await db
    .insert(marketingSubscribers)
    .values({
      storeId: store.id,
      email: email || null,
      phone: phone || null,
      code,
      source: BF_SOURCE,
      city: input.geo?.city ?? null,
      region: input.geo?.region ?? null,
      country: input.geo?.country ?? null,
    })
    .onConflictDoNothing()
    .returning({ id: marketingSubscribers.id })
    .catch(() => [] as { id: string }[]);
  // Already a subscriber (one row per email and per phone): the row now records this Black Friday choice.
  if (!inserted.length) {
    const { or, sql } = await import("drizzle-orm");
    const match = [
      ...(email ? [sql`lower(${marketingSubscribers.email}) = ${email}`] : []),
      ...(phone ? [eq(marketingSubscribers.phone, phone)] : []),
    ];
    await db
      .update(marketingSubscribers)
      .set({ code, source: BF_SOURCE })
      .where(and(eq(marketingSubscribers.storeId, store.id), or(...match)))
      .catch(() => null);
  }

  return { ok: true, code, offer };
}

/** Who sees the box: nobody signed in, not the owner, not a bot or a preview. */
export function bfAudience<T>(
  live: T | null,
  who: { signedIn: boolean; owner: boolean; request: Request; url: URL },
): T | null {
  if (!live || who.signedIn || who.owner) return null;
  if (who.url.searchParams.has("preview")) return null;
  const ua = who.request.headers.get("User-Agent") ?? "";
  if (!ua || /bot|crawl|spider|slurp|preview|lighthouse|headless/i.test(ua)) return null;
  return live;
}
