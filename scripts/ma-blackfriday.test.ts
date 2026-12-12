/**
 * Mysterious Archive Black Friday codes + box, tested without a charge.
 *
 * Run: npx tsx --import ./scripts/test-assets-hook.mjs --test scripts/ma-blackfriday.test.ts   (needs DATABASE_URL)
 *
 * Real Neon, real Mysterious Archive pieces in temporary cart rows, the real
 * /cart and /checkout code-box actions and the real /checkout/intent action
 * with Stripe answered by a stub here (fake test key, no network). If the
 * BF50 / CHROMEFRIDAY rows do not exist yet they are created for the test and
 * removed after; if they exist (live) they are used as they are. Every cart,
 * lead and customer row this test writes is deleted at the end.
 */
import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { and, eq, inArray, or } from "drizzle-orm";
import { makeDb } from "../app/db/client";
import { carts, customers, discounts, marketingSubscribers, paymentProviders, products, stores, variants } from "../app/db/schema";
import { priceCart, setCartDiscount } from "../app/lib/cart.server";
import { checkDiscount, findDiscount } from "../app/lib/discounts.server";
import { bfAudience, blackFridayLive, claimBlackFriday } from "../app/lib/ma-popup.server";
import { encryptSecret } from "../app/lib/crypto.server";
import { action as intentAction } from "../app/routes/checkout.intent";
import { action as checkoutAction } from "../app/routes/checkout";
import { action as cartAction } from "../app/routes/cart";

const ENDS = new Date("2026-11-30T23:59:00-05:00");
const db = makeDb(process.env.DATABASE_URL!);
let store: typeof stores.$inferSelect;
type Piece = { id: string; productId: string; handle: string; priceCents: number };
let pieces: Piece[] = [];
const tokens: string[] = [];
const createdCodes: string[] = [];
const TEST_EMAIL = "bf-box-test@example.invalid";
const TEST_PHONE = "+1 212 555 0142";
const TEST_PHONE_CLEAN = "+12125550142";
const TEST_PHONE_ONLY = "+1 212 555 0199";
const TEST_PHONE_ONLY_CLEAN = "+12125550199";
const TEST_EMAIL_ONLY = "bf-box-email-only@example.invalid";

const realFetch = globalThis.fetch;
const stripeCalls: { path: string; auth: string; body: URLSearchParams }[] = [];
before(async () => {
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url);
    if (url.hostname.endsWith("neon.tech")) return realFetch(input as any, init);
    if (url.hostname === "api.stripe.com") {
      const body = new URLSearchParams(String(init?.body ?? ""));
      stripeCalls.push({ path: url.pathname, auth: String((init?.headers as Record<string, string>)?.Authorization ?? ""), body });
      const path = url.pathname.replace("/v1/", "");
      if (path === "customers") return Response.json({ id: "cus_stub" });
      if (path === "payment_intents") return Response.json({ id: `pi_stub_${stripeCalls.length}`, client_secret: `pi_stub_${stripeCalls.length}_secret_x`, amount: Number(body.get("amount")), currency: body.get("currency"), status: "requires_payment_method" });
      throw new Error(`unexpected Stripe call ${url.pathname}`);
    }
    throw new Error(`network blocked in test: ${url.hostname}`);
  }) as typeof fetch;

  const [s] = await db.select().from(stores).where(eq(stores.slug, "mysterious-archive")).limit(1);
  store = s;
  for (const [code, value, minimumItems] of [["CHROMEFRIDAY", 25, null], ["BF50", 50, 2]] as const) {
    if (await findDiscount(db, store.id, code)) continue;
    await db.insert(discounts).values({ storeId: store.id, code, kind: "percentage", value, appliesTo: "order", endsAt: ENDS, minimumItems, active: true });
    createdCodes.push(code);
  }
  pieces = await db
    .select({ id: variants.id, productId: products.id, handle: products.handle, priceCents: variants.priceCents })
    .from(variants)
    .innerJoin(products, eq(products.id, variants.productId))
    .where(and(eq(products.storeId, store.id), eq(products.status, "active"), eq(variants.isDefault, true), inArray(products.handle, ["dagger-pendant-with-pouch", "triple-cross-pendant", "roller-belt"])));
  assert.equal(pieces.length, 3, "three real pieces");
});

after(async () => {
  if (tokens.length) await db.delete(carts).where(inArray(carts.token, tokens));
  await db.delete(marketingSubscribers).where(and(eq(marketingSubscribers.storeId, store.id), or(inArray(marketingSubscribers.email, [TEST_EMAIL, TEST_EMAIL_ONLY]), inArray(marketingSubscribers.phone, [TEST_PHONE_CLEAN, TEST_PHONE_ONLY_CLEAN]))));
  await db.delete(customers).where(and(eq(customers.storeId, store.id), inArray(customers.email, [TEST_EMAIL, TEST_EMAIL_ONLY])));
  if (createdCodes.length) await db.delete(discounts).where(and(eq(discounts.storeId, store.id), inArray(discounts.code, createdCodes)));
  globalThis.fetch = realFetch;
});

async function cartWith(n: number, code: string | null = null): Promise<string> {
  const token = `bfbox${crypto.randomUUID().replace(/-/g, "")}`;
  tokens.push(token);
  await db.insert(carts).values({ storeId: store.id, token, items: pieces.slice(0, n).map((p) => ({ variantId: p.id, quantity: 1 })), status: "open", discountCode: code });
  return token;
}
const sum = (n: number) => pieces.slice(0, n).reduce((a, p) => a + p.priceCents, 0);

/** The real code-box action on /checkout or /cart. */
async function typeCode(route: "checkout" | "cart", token: string, code: string): Promise<string | null> {
  const fn = route === "checkout" ? checkoutAction : cartAction;
  const res = await fn({
    request: new Request(`https://mysteriousarchive.com/${route}`, { method: "POST", headers: { Cookie: `kerberos_cart=${token}` }, body: new URLSearchParams({ intent: "discount", code }) }),
    context: { db, hostname: "mysteriousarchive.com", cloudflare: { env: {}, ctx: { waitUntil() {} } } },
    params: {},
  } as any);
  const json = (await (res as Response).json()) as { discountError: string | null };
  return json.discountError;
}
const stored = async (token: string) => (await db.select({ c: carts.discountCode }).from(carts).where(eq(carts.token, token)))[0]?.c ?? null;

test("the rows: both live, end Mon 30 Nov 23:59 New York", async () => {
  const live = await blackFridayLive(db, store.id, new Date("2026-11-28T12:00:00Z"));
  assert.equal(live?.endsAt, "2026-12-01T04:59:00.000Z");
  assert.equal(await blackFridayLive(db, store.id, new Date("2026-12-01T05:00:00Z")), null, "after the end: no box");
});

test("expired: refused one minute after the end, accepted one minute before", async () => {
  for (const code of ["BF50", "CHROMEFRIDAY"]) {
    const row = await findDiscount(db, store.id, code);
    const late = checkDiscount(row, { subtotalCents: 500000, itemCount: 3, now: new Date("2026-12-01T05:00:00Z") });
    assert.equal(late.ok, false, code);
    assert.equal((late as any).reason, "This code has expired");
    assert.equal(checkDiscount(row, { subtotalCents: 500000, itemCount: 3, now: new Date("2026-12-01T04:58:00Z") }).ok, true, code);
  }
});

test("CHROME FRIDAY typed with a space, any case, on 1 piece: 25% off", async () => {
  for (const typed of ["CHROME FRIDAY", "chrome friday", " ChromeFriday "]) {
    const token = await cartWith(1);
    assert.equal(await typeCode("checkout", token, typed), null, typed);
    assert.equal(await stored(token), "CHROMEFRIDAY", "stored as the real code");
    const priced = await priceCart(db, store, token);
    assert.equal(priced.discount?.amountCents, Math.round(sum(1) * 0.25));
    assert.equal(priced.totalCents, sum(1) - Math.round(sum(1) * 0.25));
  }
});

test("BF50: refused with 1 piece (checkout and bag), 50% off the whole order with 2 and 3", async () => {
  const one = await cartWith(1);
  for (const route of ["checkout", "cart"] as const) {
    const err = await typeCode(route, one, "bf50");
    assert.equal(err, "BF50 unlocks with 2 pieces in your bag. Add 1 more piece.", route);
  }
  assert.equal(await stored(one), null, "not put on the bag");
  for (const n of [2, 3]) {
    const t = await cartWith(n);
    assert.equal(await typeCode("checkout", t, "BF50"), null);
    const priced = await priceCart(db, store, t);
    assert.equal(priced.discount?.amountCents, Math.round(sum(n) * 0.5), `${n} pieces`);
    assert.equal(priced.totalCents, sum(n) - Math.round(sum(n) * 0.5));
  }
  // applied on 2 pieces, then one removed: priceCart drops it and says why
  const t = await cartWith(1, "BF50");
  const priced = await priceCart(db, store, t);
  assert.equal(priced.discount, null);
  assert.equal(priced.totalCents, sum(1));
  assert.match(priced.discountReason ?? "", /Add 1 more piece/);
});

test("no stacking: one code per order; nothing on top of an accepted offer", async () => {
  const t = await cartWith(2);
  assert.equal(await typeCode("checkout", t, "BF50"), null);
  assert.equal(await typeCode("checkout", t, "CHROMEFRIDAY"), null, "a new code replaces the old one");
  let priced = await priceCart(db, store, t);
  assert.equal(priced.discount?.code, "CHROMEFRIDAY");
  assert.equal(priced.discount?.amountCents, Math.round(sum(2) * 0.25), "25% only, never 75%");
  const welcome = await findDiscount(db, store.id, "WELCOME");
  if (welcome) {
    assert.equal(await typeCode("cart", t, "WELCOME"), null);
    priced = await priceCart(db, store, t);
    assert.equal(priced.discount?.code, "WELCOME", "WELCOME replaces, never adds");
    assert.equal(priced.discount?.amountCents, Math.round((sum(2) * welcome.value) / 100));
  }
  // an accepted-offer price on the bag: the code box refuses to swap it
  const o = await cartWith(1, "OFFER-TESTONLY");
  for (const route of ["checkout", "cart"] as const) {
    assert.equal(await typeCode(route, o, "CHROMEFRIDAY"), "Your accepted offer price is already on this bag.", route);
  }
  assert.equal(await stored(o), "OFFER-TESTONLY");
});

test("checkout intent: the PaymentIntent amount = the discounted total shown (stub, test key)", async () => {
  const testEnv = { ENCRYPTION_KEY: "test-only-key-0123456789abcdef0123456789abcdef" } as unknown as Env;
  const fakeProvider = { storeId: store.id, provider: "stripe", publishableKey: "pk_test_stub", secretKeyEnc: await encryptSecret(testEnv, "sk_test_stub"), capture: "automatic" };
  const proxied = new Proxy(db, {
    get(target, prop, recv) {
      if (prop !== "select") return Reflect.get(target, prop, recv);
      return (...args: unknown[]) => {
        const builder = (target as any).select(...args);
        return new Proxy(builder, {
          get(b, p, r) {
            if (p !== "from") return Reflect.get(b, p, r);
            return (table: unknown) => {
              if (table !== paymentProviders) return b.from(table);
              const chain: any = { where: () => chain, limit: () => chain, orderBy: () => chain, then: (ok: any, no: any) => Promise.resolve([fakeProvider]).then(ok, no) };
              return chain;
            };
          },
        });
      };
    },
  });
  for (const [n, code, pct] of [[2, "BF50", 50], [3, "BF50", 50], [1, "CHROMEFRIDAY", 25], [1, "BF50", 0]] as const) {
    const token = await cartWith(n, code);
    const shown = (await priceCart(db, store, token, "NY")).totalCents;
    assert.equal(shown, sum(n) - Math.round((sum(n) * pct) / 100), `${n} x ${code}`);
    const before = stripeCalls.length;
    const res = await intentAction({
      request: new Request("https://mysteriousarchive.com/checkout/intent", { method: "POST", headers: { Cookie: `kerberos_cart=${token}` }, body: new URLSearchParams({ region: "NY" }) }),
      context: { db: proxied, hostname: "mysteriousarchive.com", cloudflare: { env: testEnv } },
      params: {},
    } as any);
    const json = (await (res as Response).json()) as { amountCents: number; error: string | null };
    assert.equal(json.error, null);
    const create = stripeCalls.slice(before).find((c) => c.path === "/v1/payment_intents");
    assert.ok(create, "PaymentIntent created on the stub");
    for (const c of stripeCalls.slice(before)) assert.equal(c.auth, "Bearer sk_test_stub", "only the test key");
    assert.equal(Number(create!.body.get("amount")), shown, `${n} x ${code}: Stripe amount = shown total`);
    assert.equal(json.amountCents, shown);
  }
});

test("the box: email OR phone, either alone unlocks; both kept when both typed", async () => {
  const at = new Date("2026-11-28T12:00:00Z");
  const sub = (where: any) => db.select().from(marketingSubscribers).where(and(eq(marketingSubscribers.storeId, store.id), where));
  // neither -> refused
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", now: at }), { ok: false, reason: "Enter your email or phone number." });
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", email: "  ", phone: " ", now: at }), { ok: false, reason: "Enter your email or phone number." });
  // invalid email / invalid phone -> refused (also when the other field is valid)
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", email: "not-an-email", now: at }), { ok: false, reason: "Enter a valid email address." });
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", phone: "12", now: at }), { ok: false, reason: "Enter a valid phone number." });
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", email: TEST_EMAIL, phone: "12", now: at }), { ok: false, reason: "Enter a valid phone number." });
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", email: "x@", phone: TEST_PHONE, now: at }), { ok: false, reason: "Enter a valid email address." });
  assert.deepEqual(await claimBlackFriday(db, store, { email: TEST_EMAIL, phone: TEST_PHONE, now: at }), { ok: false, reason: "Choose your offer." });
  // email only -> code, lead with email and no phone, customer row made
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "all", email: TEST_EMAIL_ONLY, now: at }), { ok: true, code: "CHROMEFRIDAY", offer: "all" });
  assert.deepEqual((await sub(eq(marketingSubscribers.email, TEST_EMAIL_ONLY))).map((l) => [l.source, l.code, l.phone]), [["blackfriday", "CHROMEFRIDAY", null]]);
  assert.equal((await db.select().from(customers).where(and(eq(customers.storeId, store.id), eq(customers.email, TEST_EMAIL_ONLY)))).length, 1);
  // phone only -> code, lead with phone and no email
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", phone: TEST_PHONE_ONLY, now: at }), { ok: true, code: "BF50", offer: "two" });
  assert.deepEqual((await sub(eq(marketingSubscribers.phone, TEST_PHONE_ONLY_CLEAN))).map((l) => [l.source, l.code, l.email]), [["blackfriday", "BF50", null]]);
  // the same phone again with the other offer -> row updated, not duplicated
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "all", phone: TEST_PHONE_ONLY, now: at }), { ok: true, code: "CHROMEFRIDAY", offer: "all" });
  assert.deepEqual((await sub(eq(marketingSubscribers.phone, TEST_PHONE_ONLY_CLEAN))).map((l) => l.code), ["CHROMEFRIDAY"]);
  assert.equal((await claimBlackFriday(db, store, { offer: "two", email: TEST_EMAIL, phone: TEST_PHONE, now: new Date("2026-12-01T05:00:00Z") })).ok, false, "after the end");
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "two", email: TEST_EMAIL, phone: TEST_PHONE, now: at }), { ok: true, code: "BF50", offer: "two" });
  assert.deepEqual(await claimBlackFriday(db, store, { offer: "all", email: TEST_EMAIL, phone: TEST_PHONE, now: at }), { ok: true, code: "CHROMEFRIDAY", offer: "all" });
  const leads = await db.select().from(marketingSubscribers).where(and(eq(marketingSubscribers.storeId, store.id), eq(marketingSubscribers.email, TEST_EMAIL)));
  // one row per email/phone: the second claim updates it to the latest choice
  assert.deepEqual(leads.map((l) => [l.source, l.code, l.phone]), [["blackfriday", "CHROMEFRIDAY", "+12125550142"]]);
  // the first claim alone recorded BF50
  await db.delete(marketingSubscribers).where(and(eq(marketingSubscribers.storeId, store.id), eq(marketingSubscribers.email, TEST_EMAIL)));
  await claimBlackFriday(db, store, { offer: "two", email: TEST_EMAIL, phone: TEST_PHONE, now: at });
  const [first] = await db.select().from(marketingSubscribers).where(and(eq(marketingSubscribers.storeId, store.id), eq(marketingSubscribers.email, TEST_EMAIL)));
  assert.deepEqual([first.source, first.code], ["blackfriday", "BF50"]);
});

test("who sees the box: new visitors only", () => {
  const live = { endsAt: ENDS.toISOString() };
  const chrome = new Request("https://mysteriousarchive.com/archive", { headers: { "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36" } });
  const url = new URL(chrome.url);
  assert.equal(bfAudience(live, { signedIn: false, owner: false, request: chrome, url }), live);
  assert.equal(bfAudience(live, { signedIn: true, owner: false, request: chrome, url }), null, "signed-in customer");
  assert.equal(bfAudience(live, { signedIn: false, owner: true, request: chrome, url }), null, "owner");
  assert.equal(bfAudience(null, { signedIn: false, owner: false, request: chrome, url }), null, "codes off");
  const bot = new Request(url, { headers: { "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1)" } });
  assert.equal(bfAudience(live, { signedIn: false, owner: false, request: bot, url }), null, "bot");
  assert.equal(bfAudience(live, { signedIn: false, owner: false, request: new Request(url), url }), null, "no user agent");
});
