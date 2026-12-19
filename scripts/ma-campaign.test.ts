/**
 * Mysterious Archive campaign layer, tested end to end without a charge.
 *
 * Run: npx tsx --test scripts/ma-campaign.test.ts      (needs DATABASE_URL)
 *
 * 1. The pure rules: every offer type on and off, each tier boundary, the
 *    window (before start, after end, disabled), the honesty rule.
 * 2. priceCart on real Mysterious Archive pieces in a temporary cart row, with
 *    the campaign injected into the store object in memory (the live store row
 *    is never switched on): multi-item totals equal the prices the page shows.
 * 3. The real /checkout/intent action, with the Stripe provider fed a fake
 *    test key and every Stripe call answered by a stub here: the amount sent
 *    in the PaymentIntent creation body equals what the customer was shown.
 *    Nothing leaves this machine except Neon queries.
 * 4. Offers on a sale piece: compared against the sale price; an accepted
 *    offer charges exactly the agreed price, sale on or off.
 * Every row written is deleted at the end.
 */
import test, { after, before } from "node:test";
import assert from "node:assert/strict";
import { and, eq, inArray } from "drizzle-orm";
import { makeDb } from "../app/db/client";
import { carts, discounts, maMessages, maOffers, paymentProviders, products, stores, variants } from "../app/db/schema";
import { campaignLive, campaignPrice, countdown, previewCampaign, readCampaign, type CampaignConfig } from "../app/lib/ma-campaign";
import { priceCart, setCartDiscount } from "../app/lib/cart.server";
import { acceptOffer, createOffer } from "../app/lib/ma-offers.server";
import { encryptSecret } from "../app/lib/crypto.server";
import { action as intentAction } from "../app/routes/checkout.intent";

const HOUR = 3600_000;
const now = Date.now();
const cfg = (offer: CampaignConfig["offer"], over: Partial<CampaignConfig> = {}): CampaignConfig => ({
  enabled: true,
  startsAt: new Date(now - HOUR).toISOString(),
  endsAt: new Date(now + 48 * HOUR).toISOString(),
  banner: "Black Friday",
  offer,
  ...over,
});
const TIERS = { type: "tiers" as const, tiers: [{ minCents: 250000, offCents: 50000 }, { minCents: 500000, offCents: 100000 }, { minCents: 1000000, offCents: 200000 }] };
const PCT20 = { type: "percent" as const, percent: 20 };

/* ------------------------------------------------------------ 1. pure rules */

test("window: off, disabled, before start, after end, inside", () => {
  assert.equal(campaignLive(null, now), null);
  assert.equal(campaignLive(cfg(PCT20, { enabled: false }), now), null);
  assert.equal(campaignLive(cfg(PCT20, { startsAt: new Date(now + HOUR).toISOString() }), now), null);
  assert.equal(campaignLive(cfg(PCT20), now + 48 * HOUR), null, "ended exactly at endsAt");
  assert.equal(campaignLive(cfg(PCT20), now + 72 * HOUR), null, "time travel past the end");
  assert.ok(campaignLive(cfg(PCT20), now));
  assert.equal(readCampaign({ ...cfg(PCT20), offer: { type: "percent", percent: 120 } }), null, "bad percent = off");
  assert.equal(readCampaign({ ...cfg(PCT20), endsAt: "soon" }), null, "bad end = off");
});

test("percent: measured against the reference, whole dollars, never above list", () => {
  const c = campaignLive(cfg(PCT20), now);
  assert.deepEqual(campaignPrice(c, { priceCents: 287500, referenceCents: 250000 }), { saleCents: 200000, referenceCents: 250000, tag: "-20%" });
  // no reference: no percent sale at all
  assert.deepEqual(campaignPrice(c, { priceCents: 287500, referenceCents: null }), { saleCents: 287500, referenceCents: null, tag: null });
  // rounds DOWN to the dollar: $1,050 ref -> $840; $1,207 ref $1,111 -> 888.8 -> $888
  assert.equal(campaignPrice(c, { priceCents: 120700, referenceCents: 105000 }).saleCents, 84000);
  assert.equal(campaignPrice(c, { priceCents: 120700, referenceCents: 111100 }).saleCents, 88800);
  // a sold / not-for-sale piece never changes
  assert.equal(campaignPrice(c, { priceCents: 287500, referenceCents: 250000, sellable: false }).saleCents, 287500);
  // off -> list price
  assert.deepEqual(campaignPrice(null, { priceCents: 287500, referenceCents: 250000 }), { saleCents: 287500, referenceCents: null, tag: null });
});

test("tiers: every boundary, and the honesty rule", () => {
  const c = campaignLive(cfg(TIERS), now);
  const sale = (p: number) => campaignPrice(c, { priceCents: p, referenceCents: null }).saleCents;
  assert.equal(sale(249900), 249900, "$2,499 no tier");
  assert.equal(sale(250000), 200000, "$2,500 -> $500 off");
  assert.equal(sale(499900), 449900, "$4,999 -> $500 off");
  assert.equal(sale(500000), 400000, "$5,000 -> $1,000 off");
  assert.equal(sale(999900), 899900, "$9,999 -> $1,000 off");
  assert.equal(sale(1000000), 800000, "$10,000 -> $2,000 off");
  assert.equal(sale(2990000), 2790000, "$29,900 -> $2,000 off");
  // reduction shown only against a higher reference
  assert.deepEqual(campaignPrice(c, { priceCents: 287500, referenceCents: 250000 }), { saleCents: 237500, referenceCents: 250000, tag: "-5%" });
  // $4,485 (ref $3,900) -> $3,985: cheaper than today, NOT below the 30-day low -> no strike, no tag
  assert.deepEqual(campaignPrice(c, { priceCents: 448500, referenceCents: 390000 }), { saleCents: 398500, referenceCents: null, tag: null });
  // sale == reference -> no strike
  assert.deepEqual(campaignPrice(c, { priceCents: 300000, referenceCents: 250000 }), { saleCents: 250000, referenceCents: null, tag: null });
});

test("perk and none: no price change", () => {
  for (const o of [{ type: "perk" as const, perk: "Free express shipping" }, { type: "none" as const }]) {
    const c = campaignLive(cfg(o), now);
    assert.ok(c);
    assert.deepEqual(campaignPrice(c, { priceCents: 287500, referenceCents: 250000 }), { saleCents: 287500, referenceCents: null, tag: null });
  }
});

test("countdown text and preview configs", () => {
  assert.equal(countdown(((2 * 24 + 14) * 3600 + 3 * 60 + 12) * 1000), "2d 14h 03m 12s");
  assert.equal(countdown(-5), "0d 0h 00m 00s");
  for (const t of ["percent", "tiers", "perk", "none"]) assert.ok(campaignLive(previewCampaign(t, now), now), t);
  assert.equal(previewCampaign("bogus", now), null);
});

/* --------------------------------------------- 2-4. real pieces, real code */

const db = makeDb(process.env.DATABASE_URL!);
let store: typeof stores.$inferSelect;
type Piece = { id: string; productId: string; handle: string; priceCents: number; referenceCents: number | null };
let pieces: Record<string, Piece> = {};
const tokens: string[] = [];
const offerIds: string[] = [];
const codes: string[] = [];
const TEST_EMAIL = "bf-campaign-test@example.invalid";

// Every outside call is answered here. Only Neon (the database) is real.
const realFetch = globalThis.fetch;
const stripeCalls: { path: string; auth: string; body: URLSearchParams }[] = [];
before(async () => {
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(typeof input === "string" ? input : input instanceof URL ? input.href : input.url);
    if (url.hostname.endsWith("neon.tech")) return realFetch(input as any, init);
    if (url.hostname === "api.stripe.com") {
      const body = new URLSearchParams(String(init?.body ?? ""));
      const auth = String((init?.headers as Record<string, string>)?.Authorization ?? "");
      stripeCalls.push({ path: url.pathname, auth, body });
      const path = url.pathname.replace("/v1/", "");
      if (path === "customers") return Response.json({ id: "cus_stub" });
      if (path === "payment_intents") {
        return Response.json({ id: `pi_stub_${stripeCalls.length}`, client_secret: `pi_stub_${stripeCalls.length}_secret_x`, amount: Number(body.get("amount")), currency: body.get("currency"), status: "requires_payment_method", setup_future_usage: body.get("setup_future_usage") });
      }
      throw new Error(`unexpected Stripe call ${url.pathname}`);
    }
    throw new Error(`network blocked in test: ${url.hostname}`);
  }) as typeof fetch;

  const [s] = await db.select().from(stores).where(eq(stores.slug, "mysterious-archive")).limit(1);
  store = s;
  // The live store may run the bar alone (Black Friday 28 Nov: type "none"), never a price-changing offer while testing.
  const liveCampaign = readCampaign(store.campaign);
  assert.ok(!liveCampaign?.enabled || liveCampaign.offer.type === "none", "the live store must not be changing prices while testing");
  const handles = ["dagger-pendant-with-pouch", "triple-cross-pendant", "roller-belt", "sapphire-oval-buckle"];
  const rows = await db
    .select({ id: variants.id, productId: products.id, handle: products.handle, priceCents: variants.priceCents, referenceCents: variants.referenceCents })
    .from(variants)
    .innerJoin(products, eq(products.id, variants.productId))
    .where(and(eq(products.storeId, store.id), inArray(products.handle, handles), eq(products.status, "active")));
  pieces = Object.fromEntries(rows.map((r) => [r.handle, r]));
  for (const h of handles) assert.ok(pieces[h]?.referenceCents, `piece ${h} with a reference`);
});

after(async () => {
  if (offerIds.length) {
    await db.delete(maMessages).where(inArray(maMessages.offerId, offerIds));
    await db.delete(maOffers).where(inArray(maOffers.id, offerIds));
  }
  // any offer row this test address made, even if an assertion stopped before it was recorded
  const strays = await db.select({ id: maOffers.id }).from(maOffers).where(eq(maOffers.email, TEST_EMAIL));
  if (strays.length) {
    await db.delete(maMessages).where(inArray(maMessages.offerId, strays.map((r) => r.id)));
    await db.delete(maOffers).where(eq(maOffers.email, TEST_EMAIL));
  }
  if (codes.length) await db.delete(discounts).where(and(eq(discounts.storeId, store.id), inArray(discounts.code, codes)));
  if (tokens.length) await db.delete(carts).where(inArray(carts.token, tokens));
  globalThis.fetch = realFetch;
});

async function cartWith(handles: string[]): Promise<string> {
  const token = `bftest${crypto.randomUUID().replace(/-/g, "")}`;
  tokens.push(token);
  // quantity 3 on purpose: one unit per piece is enforced by priceCart
  await db.insert(carts).values({ storeId: store.id, token, items: handles.map((h) => ({ variantId: pieces[h].id, quantity: 3 })), status: "open" });
  return token;
}
const shown = (c: CampaignConfig | null, h: string) => campaignPrice(campaignLive(c, now), { priceCents: pieces[h].priceCents, referenceCents: pieces[h].referenceCents }).saleCents;

test("priceCart: multi-item cart, each offer type on and off, ended campaign", async () => {
  const handles = ["dagger-pendant-with-pouch", "triple-cross-pendant", "roller-belt", "sapphire-oval-buckle"];
  const token = await cartWith(handles);
  const cases: [string, CampaignConfig | null][] = [
    ["off (no config)", null],
    ["percent 20", cfg(PCT20)],
    ["percent 20 switched off", cfg(PCT20, { enabled: false })],
    ["tiers", cfg(TIERS)],
    ["perk", cfg({ type: "perk", perk: "Free express shipping" })],
    ["none", cfg({ type: "none" })],
  ];
  for (const [name, c] of cases) {
    const priced = await priceCart(db, { ...store, campaign: c }, token, null, { now });
    assert.equal(priced.lines.length, 4, name);
    for (const l of priced.lines) assert.equal(l.quantity, 1, `${name}: one unit per piece`);
    const expected = handles.map((h) => shown(c, h));
    assert.deepEqual(handles.map((h) => priced.lines.find((l) => l.variantId === pieces[h].id)!.unitPriceCents), expected, name);
    const sum = expected.reduce((a, b) => a + b, 0);
    assert.equal(priced.subtotalCents, sum, `${name}: subtotal = shown prices`);
    assert.equal(priced.totalCents, sum, `${name}: total = shown prices (free shipping, no tax)`);
    // the cart's "was" price is only ever the 30-day reference, and only when honestly higher
    for (const l of priced.lines) if (l.compareAtCents != null) assert.ok(l.compareAtCents > l.unitPriceCents, name);
  }
  // time travel: the same live config, read after its end -> list prices
  const ended = await priceCart(db, { ...store, campaign: cfg(PCT20) }, token, null, { now: now + 49 * HOUR });
  assert.equal(ended.totalCents, handles.reduce((a, h) => a + pieces[h].priceCents, 0), "ended campaign charges list price");
  // before its start -> list prices
  const early = await priceCart(db, { ...store, campaign: cfg(PCT20, { startsAt: new Date(now + HOUR).toISOString() }) }, token, null, { now });
  assert.equal(early.totalCents, handles.reduce((a, h) => a + pieces[h].priceCents, 0), "not started yet charges list price");
});

test("checkout intent: the amount sent to Stripe = what was shown (stub, test key, no network)", async () => {
  const testEnv = { ENCRYPTION_KEY: "test-only-key-0123456789abcdef0123456789abcdef" } as unknown as Env;
  const fakeProvider = { storeId: store.id, provider: "stripe", publishableKey: "pk_test_stub", secretKeyEnc: await encryptSecret(testEnv, "sk_test_stub"), capture: "automatic" };
  for (const [name, c] of [["percent", cfg(PCT20)], ["tiers", cfg(TIERS)], ["off", null]] as [string, CampaignConfig | null][]) {
    const handles = ["dagger-pendant-with-pouch", "roller-belt", "sapphire-oval-buckle"];
    const token = await cartWith(handles);
    const storeView = { ...store, campaign: c };
    // The route's own code, with only the store row and the payment provider row answered here.
    const proxied = new Proxy(db, {
      get(target, prop, recv) {
        if (prop !== "select") return Reflect.get(target, prop, recv);
        return (...args: unknown[]) => {
          const builder = (target as any).select(...args);
          return new Proxy(builder, {
            get(b, p, r) {
              if (p !== "from") return Reflect.get(b, p, r);
              return (table: unknown) => {
                const rows = table === stores ? [storeView] : table === paymentProviders ? [fakeProvider] : null;
                if (!rows) return b.from(table);
                const chain: any = { where: () => chain, limit: () => chain, orderBy: () => chain, then: (ok: any, no: any) => Promise.resolve(rows).then(ok, no) };
                return chain;
              };
            },
          });
        };
      },
    });
    const before = stripeCalls.length;
    const res = await intentAction({
      request: new Request("https://mysteriousarchive.com/checkout/intent", { method: "POST", headers: { Cookie: `kerberos_cart=${token}` }, body: new URLSearchParams({ region: "NY" }) }),
      context: { db: proxied, hostname: "mysteriousarchive.com", cloudflare: { env: testEnv } },
      params: {},
    } as any);
    const json = (await (res as Response).json()) as { clientSecret: string | null; amountCents: number; error: string | null };
    assert.equal(json.error, null, `${name}: ${json.error}`);
    const create = stripeCalls.slice(before).find((call) => call.path === "/v1/payment_intents");
    assert.ok(create, `${name}: a PaymentIntent was created (stub)`);
    for (const call of stripeCalls.slice(before)) assert.equal(call.auth, "Bearer sk_test_stub", "only the test key is ever used");
    const shownTotal = handles.reduce((a, h) => a + shown(c, h), 0);
    assert.equal(Number(create!.body.get("amount")), shownTotal, `${name}: PaymentIntent amount = shown total`);
    assert.equal(json.amountCents, shownTotal);
    assert.equal(create!.body.get("setup_future_usage"), null, "archive never saves the card");
  }
});

test("offers on a sale piece: measured against the sale price; accepted offer charges the agreed price", async () => {
  const h = "dagger-pendant-with-pouch"; // list $1,207, reference $1,050 -> 20% sale $840
  const live = { ...store, campaign: cfg(PCT20) };
  const sale = shown(cfg(PCT20), h);
  assert.equal(sale, 84000);
  const env = {} as Env;
  // above the sale price (still below list): refused, Buy now is cheaper
  const high = await createOffer(db, env, live, TEST_EMAIL, pieces[h].id, 90000, "", "https://mysteriousarchive.com");
  assert.equal(high.ok, false);
  assert.match(high.reason ?? "", /full price/);
  // below half the SALE price: refused with the sale-based minimum ($420)
  const low = await createOffer(db, env, live, TEST_EMAIL, pieces[h].id, 41000, "", "https://mysteriousarchive.com");
  assert.equal(low.ok, false);
  assert.match(low.reason ?? "", /\$420/);
  // a fair offer
  const ok = await createOffer(db, env, live, TEST_EMAIL, pieces[h].id, 70000, "", "https://mysteriousarchive.com");
  assert.equal(ok.ok, true, ok.reason);
  offerIds.push(ok.offerId!);
  const [row] = await db.select().from(maOffers).where(eq(maOffers.id, ok.offerId!));
  assert.equal(row.listCents, sale, "the offer's list is the sale price");
  // accepting above the sale price is refused
  const tooHigh = await acceptOffer(db, env, live, ok.offerId!, 85000, "https://mysteriousarchive.com");
  assert.equal(tooHigh.ok, false);
  const acc = await acceptOffer(db, env, live, ok.offerId!, null, "https://mysteriousarchive.com");
  assert.equal(acc.ok, true, acc.reason);
  const [accepted] = await db.select().from(maOffers).where(eq(maOffers.id, ok.offerId!));
  codes.push(accepted.discountCode!);
  const token = await cartWith([h]);
  await setCartDiscount(db, store.id, token, accepted.discountCode!);
  for (const [name, c] of [["sale on", cfg(PCT20)], ["sale off", null], ["sale ended", cfg(PCT20)]] as [string, CampaignConfig | null][]) {
    const priced = await priceCart(db, { ...store, campaign: c }, token, null, { now: name === "sale ended" ? now + 49 * HOUR : now });
    assert.equal(priced.discountReason, null, name);
    assert.equal(priced.totalCents, 70000, `${name}: charged exactly the agreed $700`);
  }
  // an offer accepted ABOVE a later sale price: the buyer pays the lower sale price, never more
  const [o2] = await db.insert(maOffers).values({ storeId: store.id, productId: pieces[h].productId, variantId: pieces[h].id, email: TEST_EMAIL, listCents: pieces[h].priceCents, amountCents: 100000 }).returning({ id: maOffers.id });
  offerIds.push(o2.id);
  const acc2 = await acceptOffer(db, env, store, o2.id, null, "https://mysteriousarchive.com"); // accepted while OFF: $1,000 of $1,207
  assert.equal(acc2.ok, true, acc2.reason);
  const [a2] = await db.select().from(maOffers).where(eq(maOffers.id, o2.id));
  codes.push(a2.discountCode!);
  const t2 = await cartWith([h]);
  await setCartDiscount(db, store.id, t2, a2.discountCode!);
  assert.equal((await priceCart(db, { ...store, campaign: null }, t2, null, { now })).totalCents, 100000, "off: agreed $1,000");
  assert.equal((await priceCart(db, { ...store, campaign: cfg(PCT20) }, t2, null, { now })).totalCents, 84000, "sale on: the lower sale price $840");
});
