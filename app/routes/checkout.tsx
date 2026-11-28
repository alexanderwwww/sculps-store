import archiveCheckoutHref from "~/storefronts/mysterious-archive/checkout.css?url";
/**
 * Checkout, on our own domain.
 *
 * One page, the way Shopify's is: the wallets at the top, the contact and
 * shipping fields under them, the card fields under those, and one button that
 * pays. Nothing is behind a "continue" step.
 *
 * That shape needs the PaymentIntent to exist before anyone has typed
 * anything, because a wallet button cannot be drawn without one. So the loader
 * makes it — for an amount computed on the server, from the cart row — and
 * keeps its id on the cart so a reload reuses it instead of littering Stripe
 * with one intent per refresh. When the total moves, that same intent is moved
 * with it. The browser still never tells us what anything costs.
 *
 * The order row is written before payment is confirmed, with paymentStatus
 * "pending". An order that exists and is unpaid is recoverable; a payment with
 * no order is money taken for something nobody can find.
 *
 * The page wears the store's own theme, the same way `pages.$handle.tsx` does
 * it: a store with a theme of its own renders that theme's chrome and loads
 * that theme's stylesheet, and everything else falls back to the shared one.
 * It used to import the garden kneeler stylesheet unconditionally, so every
 * store's checkout came out brown.
 */
import { Link, useFetcher, useSearchParams } from "react-router";
import { useCallback, useEffect, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import type { Route } from "./+types/checkout";
import { resolveStore, storeNav } from "~/lib/store.server";
import type { NavLink } from "~/lib/store.server";
import { barView, campaignLive } from "~/lib/ma-campaign";
import { CampaignBar } from "~/storefronts/mysterious-archive/CampaignBar";
import { liveTheme, recordOrderEvent } from "~/lib/admin.server";
import {
  readCartToken,
  cartRowByToken,
  priceCart,
  setCartDiscount,
  cartPaymentIntentId,
  setCartPaymentIntentId,
  newCartToken,
  cartCookie,
  setCartProtection,
  setCartPriority,
  currentLines,
  addLine,
  saveCart,
  comebackRefusal,
  cartDiscountCode,
} from "~/lib/cart.server";
import { checkDiscount, codeSwapRefusal, findDiscount, normaliseCode, publicOffer } from "~/lib/discounts.server";
import { scratchPlayFor, SCRATCH_PRIZES, claimExtraFor } from "~/lib/scratch.server";
import { CLAIM_EXTRA_CENTS } from "~/lib/claim";
import mapCssHref from "maplibre-gl/dist/maplibre-gl.css?url";
import type { PinMap } from "~/lib/map.client";
import { providerForStore, PaymentsNotConfigured, PAYABLE_INTENT_STATUSES } from "~/lib/payments.server";
import { placeOrder, orderByPaymentRef } from "~/lib/admin.server";
import { paypalFor } from "~/lib/paypal.server";
import { bnplFor } from "~/lib/bnpl.server";
import { squareFor, advertisedMethods } from "~/lib/square.server";
import { isPromoted } from "~/lib/promote";
import { AffirmMark, KlarnaMark } from "~/storefronts/shared/paylater";
import { deviceFromRequest, geoFromContext, readVisitorSession, shouldTrack, track } from "~/lib/visitor.server";
import {
  metaConfig,
  orders as ordersTable,
  orderItems as orderItemsTable,
  pages as pagesTable,
  sections as sectionsTable,
  blocks as blocksTable,
  products as productsTable,
  variants as variantsTable,
  customers,
} from "~/db/schema";
import { and, asc, eq, inArray } from "drizzle-orm";
import { newMetaEventId, pixelScript, readMetaCookies, sendServerEvent, trackFunnelEvent } from "~/lib/meta.server";
import { formatMoney } from "~/lib/money";
import { CheckoutHeader, CheckoutFooter, TrustRow } from "~/storefronts/garden-buddy/checkout-chrome";
import kneelerHref from "~/storefronts/garden-kneeler/theme.css?url";
import buddyHref from "~/storefronts/garden-buddy/checkout.css?url";
import { isReaperSkin } from "~/lib/skin";

const GARDEN_BUDDY = "garden-buddy";

/**
 * Which stores get the branded checkout rather than the plain one.
 *
 * It is a set, not a slug test, because every new store wants this checkout —
 * the plain one is the fallback for a store that has not been skinned yet, and
 * leaving a store out of here is how a customer ends up paying on a page that
 * looks like a different shop.
 */
const BRANDED_CHECKOUT = new Set(["garden-buddy", "ceiling-buddy", "reaper", "giant-scream", "cryo"]);

/**
 * A store that wants the split checkout in its own colours rather than the
 * default warm grey. The layout is shared — this is one class on the
 * wrapper and a block of variables, not a second checkout to keep working.
 */
const CHECKOUT_SKIN: Record<string, string> = { reaper: "gb-co-sec--reaper", "giant-scream": "gb-co-sec--reaper" };

/**
 * The other skin's stylesheet and fonts used to be declared here, which meant
 * every Garden Buddy checkout downloaded a theme and two font families it
 * never used before it could paint. They are rendered inside the skin that
 * actually needs them instead — the same way this page already brings in
 * Garden Buddy's own.
 */
function KneelerFonts() {
  return (
    <>
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      <link
        rel="stylesheet"
        href="https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap"
      />
      <link rel="stylesheet" href={kneelerHref} precedence="high" />
    </>
  );
}

export function meta({ data }: Route.MetaArgs) {
  return [{ title: data?.store ? `Checkout — ${data.store.name}` : "Checkout" }];
}

/** ISO-2 codes, stored as-is. What Meta's match and any tax logic expect. */
/**
 * Everywhere. The store ships worldwide, with the United States first because
 * that is where most of the orders come from; the rest is every country there
 * is, alphabetically. A wallet can hand over any of these and be accepted.
 */
const COUNTRIES: [string, string][] = [
  ["US", "United States"],
  ["CA", "Canada"],
  ["GB", "United Kingdom"],
  ["AU", "Australia"],
  ["NZ", "New Zealand"],
  ["IE", "Ireland"],
  ["DE", "Germany"],
  ["FR", "France"],
  ["NL", "Netherlands"],
  ["ES", "Spain"],
  ["IT", "Italy"],
  ["GR", "Greece"],
  ["AF", "Afghanistan"],
  ["AX", "Åland Islands"],
  ["AL", "Albania"],
  ["DZ", "Algeria"],
  ["AS", "American Samoa"],
  ["AD", "Andorra"],
  ["AO", "Angola"],
  ["AI", "Anguilla"],
  ["AQ", "Antarctica"],
  ["AG", "Antigua & Barbuda"],
  ["AR", "Argentina"],
  ["AM", "Armenia"],
  ["AW", "Aruba"],
  ["AT", "Austria"],
  ["AZ", "Azerbaijan"],
  ["BS", "Bahamas"],
  ["BH", "Bahrain"],
  ["BD", "Bangladesh"],
  ["BB", "Barbados"],
  ["BY", "Belarus"],
  ["BE", "Belgium"],
  ["BZ", "Belize"],
  ["BJ", "Benin"],
  ["BM", "Bermuda"],
  ["BT", "Bhutan"],
  ["BO", "Bolivia"],
  ["BA", "Bosnia & Herzegovina"],
  ["BW", "Botswana"],
  ["BV", "Bouvet Island"],
  ["BR", "Brazil"],
  ["IO", "British Indian Ocean Territory"],
  ["VG", "British Virgin Islands"],
  ["BN", "Brunei"],
  ["BG", "Bulgaria"],
  ["BF", "Burkina Faso"],
  ["BI", "Burundi"],
  ["KH", "Cambodia"],
  ["CM", "Cameroon"],
  ["CV", "Cape Verde"],
  ["BQ", "Caribbean Netherlands"],
  ["KY", "Cayman Islands"],
  ["CF", "Central African Republic"],
  ["TD", "Chad"],
  ["CL", "Chile"],
  ["CN", "China"],
  ["CX", "Christmas Island"],
  ["CC", "Cocos (Keeling) Islands"],
  ["CO", "Colombia"],
  ["KM", "Comoros"],
  ["CG", "Congo - Brazzaville"],
  ["CD", "Congo - Kinshasa"],
  ["CK", "Cook Islands"],
  ["CR", "Costa Rica"],
  ["CI", "Côte d’Ivoire"],
  ["HR", "Croatia"],
  ["CU", "Cuba"],
  ["CW", "Curaçao"],
  ["CY", "Cyprus"],
  ["CZ", "Czechia"],
  ["DK", "Denmark"],
  ["DJ", "Djibouti"],
  ["DM", "Dominica"],
  ["DO", "Dominican Republic"],
  ["EC", "Ecuador"],
  ["EG", "Egypt"],
  ["SV", "El Salvador"],
  ["GQ", "Equatorial Guinea"],
  ["ER", "Eritrea"],
  ["EE", "Estonia"],
  ["SZ", "Eswatini"],
  ["ET", "Ethiopia"],
  ["FK", "Falkland Islands"],
  ["FO", "Faroe Islands"],
  ["FJ", "Fiji"],
  ["FI", "Finland"],
  ["GF", "French Guiana"],
  ["PF", "French Polynesia"],
  ["TF", "French Southern Territories"],
  ["GA", "Gabon"],
  ["GM", "Gambia"],
  ["GE", "Georgia"],
  ["GH", "Ghana"],
  ["GI", "Gibraltar"],
  ["GL", "Greenland"],
  ["GD", "Grenada"],
  ["GP", "Guadeloupe"],
  ["GU", "Guam"],
  ["GT", "Guatemala"],
  ["GG", "Guernsey"],
  ["GN", "Guinea"],
  ["GW", "Guinea-Bissau"],
  ["GY", "Guyana"],
  ["HT", "Haiti"],
  ["HM", "Heard & McDonald Islands"],
  ["HN", "Honduras"],
  ["HK", "Hong Kong SAR China"],
  ["HU", "Hungary"],
  ["IS", "Iceland"],
  ["IN", "India"],
  ["ID", "Indonesia"],
  ["IQ", "Iraq"],
  ["IM", "Isle of Man"],
  ["IL", "Israel"],
  ["JM", "Jamaica"],
  ["JP", "Japan"],
  ["JE", "Jersey"],
  ["JO", "Jordan"],
  ["KZ", "Kazakhstan"],
  ["KE", "Kenya"],
  ["KI", "Kiribati"],
  ["KW", "Kuwait"],
  ["KG", "Kyrgyzstan"],
  ["LA", "Laos"],
  ["LV", "Latvia"],
  ["LB", "Lebanon"],
  ["LS", "Lesotho"],
  ["LR", "Liberia"],
  ["LY", "Libya"],
  ["LI", "Liechtenstein"],
  ["LT", "Lithuania"],
  ["LU", "Luxembourg"],
  ["MO", "Macao SAR China"],
  ["MG", "Madagascar"],
  ["MW", "Malawi"],
  ["MY", "Malaysia"],
  ["MV", "Maldives"],
  ["ML", "Mali"],
  ["MT", "Malta"],
  ["MH", "Marshall Islands"],
  ["MQ", "Martinique"],
  ["MR", "Mauritania"],
  ["MU", "Mauritius"],
  ["YT", "Mayotte"],
  ["MX", "Mexico"],
  ["FM", "Micronesia"],
  ["MD", "Moldova"],
  ["MC", "Monaco"],
  ["MN", "Mongolia"],
  ["ME", "Montenegro"],
  ["MS", "Montserrat"],
  ["MA", "Morocco"],
  ["MZ", "Mozambique"],
  ["MM", "Myanmar (Burma)"],
  ["NA", "Namibia"],
  ["NR", "Nauru"],
  ["NP", "Nepal"],
  ["NC", "New Caledonia"],
  ["NI", "Nicaragua"],
  ["NE", "Niger"],
  ["NG", "Nigeria"],
  ["NU", "Niue"],
  ["NF", "Norfolk Island"],
  ["MK", "North Macedonia"],
  ["MP", "Northern Mariana Islands"],
  ["NO", "Norway"],
  ["OM", "Oman"],
  ["PK", "Pakistan"],
  ["PW", "Palau"],
  ["PS", "Palestinian Territories"],
  ["PA", "Panama"],
  ["PG", "Papua New Guinea"],
  ["PY", "Paraguay"],
  ["PE", "Peru"],
  ["PH", "Philippines"],
  ["PN", "Pitcairn Islands"],
  ["PL", "Poland"],
  ["PT", "Portugal"],
  ["PR", "Puerto Rico"],
  ["QA", "Qatar"],
  ["RE", "Réunion"],
  ["RO", "Romania"],
  ["RW", "Rwanda"],
  ["WS", "Samoa"],
  ["SM", "San Marino"],
  ["ST", "São Tomé & Príncipe"],
  ["SA", "Saudi Arabia"],
  ["SN", "Senegal"],
  ["RS", "Serbia"],
  ["SC", "Seychelles"],
  ["SL", "Sierra Leone"],
  ["SG", "Singapore"],
  ["SX", "Sint Maarten"],
  ["SK", "Slovakia"],
  ["SI", "Slovenia"],
  ["SB", "Solomon Islands"],
  ["SO", "Somalia"],
  ["ZA", "South Africa"],
  ["GS", "South Georgia & South Sandwich Islands"],
  ["KR", "South Korea"],
  ["LK", "Sri Lanka"],
  ["BL", "St. Barthélemy"],
  ["SH", "St. Helena"],
  ["KN", "St. Kitts & Nevis"],
  ["LC", "St. Lucia"],
  ["MF", "St. Martin"],
  ["PM", "St. Pierre & Miquelon"],
  ["VC", "St. Vincent & Grenadines"],
  ["SD", "Sudan"],
  ["SR", "Suriname"],
  ["SJ", "Svalbard & Jan Mayen"],
  ["SE", "Sweden"],
  ["CH", "Switzerland"],
  ["TW", "Taiwan"],
  ["TJ", "Tajikistan"],
  ["TZ", "Tanzania"],
  ["TH", "Thailand"],
  ["TL", "Timor-Leste"],
  ["TG", "Togo"],
  ["TK", "Tokelau"],
  ["TO", "Tonga"],
  ["TT", "Trinidad & Tobago"],
  ["TN", "Tunisia"],
  ["TR", "Türkiye"],
  ["TM", "Turkmenistan"],
  ["TC", "Turks & Caicos Islands"],
  ["TV", "Tuvalu"],
  ["UM", "U.S. Outlying Islands"],
  ["VI", "U.S. Virgin Islands"],
  ["UG", "Uganda"],
  ["UA", "Ukraine"],
  ["AE", "United Arab Emirates"],
  ["UY", "Uruguay"],
  ["UZ", "Uzbekistan"],
  ["VU", "Vanuatu"],
  ["VA", "Vatican City"],
  ["VE", "Venezuela"],
  ["VN", "Vietnam"],
  ["WF", "Wallis & Futuna"],
  ["EH", "Western Sahara"],
  ["YE", "Yemen"],
  ["ZM", "Zambia"],
  ["ZW", "Zimbabwe"],
];

/**
 * The one photo of this product we hold: the buy box's first gallery image,
 * the same picture the cart drawer puts beside each line. There is no
 * per-variant image in the database, so the lines share it — and where a store
 * has no image at all, the theme's own placeholder renders instead of a gap.
 */
async function productPhoto(db: Route.LoaderArgs["context"]["db"], storeId: string) {
  const theme = await liveTheme(db, storeId);
  if (!theme) return null;
  const [page] = await db
    .select({ id: pagesTable.id })
    .from(pagesTable)
    .where(and(eq(pagesTable.themeId, theme.id), eq(pagesTable.kind, "product")))
    .limit(1);
  if (!page) return null;
  const buyBox = await db
    .select({ id: sectionsTable.id })
    .from(sectionsTable)
    .where(and(eq(sectionsTable.pageId, page.id), eq(sectionsTable.type, "buy_box")))
    .limit(1);
  if (!buyBox.length) return null;
  const rows = await db
    .select({ values: blocksTable.values })
    .from(blocksTable)
    .where(inArray(blocksTable.sectionId, buyBox.map((s) => s.id)))
    .orderBy(asc(blocksTable.position));
  for (const row of rows) {
    const values = (row.values ?? {}) as Record<string, string>;
    const src = (values.image ?? "").trim();
    if (src) return { src, alt: (values.alt ?? "").trim() };
  }
  return null;
}

export async function loader({ request, context }: Route.LoaderArgs) {
  const url = new URL(request.url);
  const store = await resolveStore(context.db, context.hostname, url);
  if (!store) throw new Response("No store for this domain.", { status: 404 });

  const token = readCartToken(request);
  // The destination state, once the page knows it. It picks a manual state tax
  // rate — it never sets a price. The rate itself, like every other number
  // here, is read from the database. Pricing with it is what keeps the amount
  // on screen, the amount on the intent and the amount the action confirms all
  // the same figure.
  const region = (url.searchParams.get("region") || "").trim().toUpperCase().slice(0, 3) || null;
  /**
   * Everything this page needs from the database, asked for at once.
   *
   * These used to run one after another — price the cart, then look up the
   * payment provider, then the pixel, then the navigation, then the product
   * photo. Five sequential round trips to a database that is not in the same
   * building as the Worker is most of a second spent waiting rather than
   * working, and it is the page where waiting costs orders. None of them
   * depends on another, so they now go out together and the page waits once.
   */
  const [cart, providerResult, metaRows, nav, photo] = await Promise.all([
    priceCart(context.db, store, token, region),
    providerForStore(context.db, context.cloudflare.env, store.id).then(
      (value) => ({ ok: true as const, value }),
      (error: unknown) => ({ ok: false as const, error }),
    ),
    context.db
      .select({ pixelId: metaConfig.pixelId })
      .from(metaConfig)
      .where(eq(metaConfig.storeId, store.id))
      .limit(1),
    storeNav(context.db, store.id),
    productPhoto(context.db, store.id),
  ]);

  let paymentsReady = true;
  let paymentsMessage: string | null = null;
  let publishableKey: string | null = null;
  /*
   * ?preview=1 draws the whole checkout with no payment provider behind it.
   *
   * The form is hidden until a provider is connected, correctly: a page that
   * cannot take money must not look like it can. But that also hid every
   * change to the checkout from the person who has to approve it until the
   * day the keys went in. In preview the fields, the map and the offer all
   * render; the payment box stays empty because there is no key to mount
   * Stripe with, and nothing can be charged. It is a way to look, not to pay.
   */
  const preview = url.searchParams.get("preview") === "1";

  // PayPal is a second, independent provider — a store can have it, Stripe,
  // or both. Its absence must never take the card path down.
  const paypalClientId = await paypalFor(context.db, context.cloudflare.env, store.id)
    .then((client) => client?.clientId ?? null)
    .catch(() => null);

  // Klarna and Affirm run on a separate Stripe account. Whether the store has
  // them is all the page needs to know; the keys never leave the Worker.
  const bnpl = await bnplFor(context.db, context.cloudflare.env, store.id)
    .then((account) => account?.publishableKey ?? null)
    .catch(() => null);

  // Square is a card processor in its own right: a store can run on it alone.
  // Only whether it exists is sent to the page; the token stays on the Worker.
  const squareAccount = await squareFor(context.db, context.cloudflare.env, store.id).catch(() => null);
  const square = Boolean(squareAccount);
  const squareMethods = advertisedMethods(squareAccount, url);
  // Public by design: what the on-site card form is addressed with.
  const squareApp = squareAccount?.appId ? { appId: squareAccount.appId, locationId: squareAccount.locationId } : null;

  if (providerResult.ok) {
    publishableKey = providerResult.value.publishableKey;
    if (!publishableKey) {
      paymentsReady = false;
      paymentsMessage = "This store has no Stripe publishable key set in Settings → Payments.";
    }
  } else {
    const error = providerResult.error;
    paymentsReady = false;
    paymentsMessage =
      error instanceof PaymentsNotConfigured
        ? error.message
        : `Payments are not available right now: ${
            error instanceof Error ? error.message : "Stripe did not answer."
          }`;
  }

  // Reaching checkout is itself the event, the way Shopify counts it: the
  // customer got here with a cart, whether or not they go on to pay. Live View
  // counts distinct sessions, so the submit below cannot double count this.
  // Only on the way in. Re-pricing for the state they just typed reloads this
  // loader, and a tax lookup is not a second visit to checkout.
  const firstView = !url.searchParams.has("region");
  const checkoutSession = readVisitorSession(request);
  if (firstView && checkoutSession && cart.lines.length && shouldTrack(request, url)) {
    track(context.db, context.cloudflare.ctx, {
      storeId: store.id,
      sessionId: checkoutSession,
      type: "checkout",
      path: "/checkout",
      geo: geoFromContext(context, request),
      device: deviceFromRequest(request),
      amountCents: cart.totalCents,
      request,
    });
  }

  // InitiateCheckout: reaching this page with something in the cart. Both
  // halves, one shared id, the whole cart as contents.
  const [meta] = metaRows;

  // Who this is, as far as checkout knows: the visitor id always, and the
  // email plus name once they have been typed (identify stores them on the
  // cart). Every event from here carries it, hashed, so Meta matches the
  // person and not only the cookie.
  const cartRow = token ? await cartRowByToken(context.db, store.id, token) : null;
  const known = cartRow?.customerId
    ? (await context.db.select({ name: customers.name, phone: customers.phone }).from(customers).where(eq(customers.id, cartRow.customerId)).limit(1))[0]
    : null;
  const [knownFirst, ...knownRest] = (known?.name ?? "").trim().split(" ");
  const identity = {
    externalId: checkoutSession,
    email: cartRow?.email ?? null,
    phone: known?.phone ?? null,
    firstName: knownFirst || null,
    lastName: knownRest.join(" ") || null,
  };
  const pageViewEventId = newMetaEventId();
  let pixel = meta?.pixelId ? pixelScript(meta.pixelId, { match: identity, pageViewEventId }) : null;
  if (pixel && firstView && shouldTrack(request, url)) {
    await trackFunnelEvent(context.db, context.cloudflare.env, context.cloudflare.ctx, {
      storeId: store.id,
      pixelId: meta?.pixelId ?? null,
      request,
      url,
      name: "PageView",
      valueCents: 0,
      currency: cart.currency,
      contents: [],
      identity,
      eventId: pageViewEventId,
    });
  }
  if (pixel && firstView && cart.lines.length) {
    const initiate = await trackFunnelEvent(context.db, context.cloudflare.env, context.cloudflare.ctx, {
      storeId: store.id,
      pixelId: meta?.pixelId ?? null,
      request,
      url,
      name: "InitiateCheckout",
      valueCents: cart.totalCents,
      currency: cart.currency,
      contents: cart.lines.map((line) => ({
        id: line.variantId,
        quantity: line.quantity,
        itemPrice: line.unitPriceCents,
      })),
      identity,
    });
    if (initiate) pixel = `${pixel}\n${initiate}`;
  }

  /**
   * "Just one more thing": the store's other bundles, from the variants table.
   * Only live products, only variants with stock, and only ones this cart does
   * not already hold — so nothing is ever offered that does not exist, cannot
   * be shipped, or is already being paid for. Prices are the row's own.
   */
  const inCart = new Set(cart.lines.map((line) => line.variantId));
  const upsellRows = cart.lines.length
    ? await context.db
        .select({
          id: variantsTable.id,
          label: variantsTable.label,
          sublabel: variantsTable.sublabel,
          priceCents: variantsTable.priceCents,
          compareAtCents: variantsTable.compareAtCents,
          available: variantsTable.available,
          imageUrl: variantsTable.imageUrl,
          productTitle: productsTable.title,
          handle: productsTable.handle,
        })
        .from(variantsTable)
        .innerJoin(productsTable, eq(variantsTable.productId, productsTable.id))
        .where(and(eq(productsTable.storeId, store.id), eq(productsTable.status, "active")))
        .orderBy(asc(variantsTable.position))
    : [];
  const upsells = upsellRows
    .filter((row) => row.available > 0 && !inCart.has(row.id) && isPromoted(store.slug, row.handle))
    .map(({ available, handle, ...rest }) => rest);

  return {
    pixel,
    // The odds go to the browser so the card can print them next to itself.
    // They live in one place on the server; this is a copy, never a second
    // set of numbers.
    scratchOdds: SCRATCH_PRIZES.map((prize) => ({ percent: prize.percent, weight: prize.weight })),
    // The $31 claim carries the public code's minimum (OCTOBER31: $200), so a
    // cart under it -- every projector-only cart -- is never offered it.
    claimMinCents: isReaperSkin(store.slug) ? ((await publicOffer(context.db, store.id))?.minimumSubtotalCents ?? null) : null,
    store: {
      name: store.name,
      slug: store.slug,
      currency: store.currency,
      logoUrl: store.logoUrl,
      faviconUrl: store.faviconUrl,
      contactEmail: store.contactEmail ?? (store.slug === "mysterious-archive" ? "mysterious@mysteriousarchive.com" : null),
      phoneMode: store.checkoutPhoneMode,
      companyMode: store.checkoutCompanyMode,
      nameMode: store.checkoutNameMode,
      consent: store.checkoutConsent,
      shipEstimate: store.shipEstimate,
    },
    // Mysterious Archive: the policy pages and a contact email on the checkout too, where a buyer decides whether to trust the shop.
    footerLinks: store.slug === "mysterious-archive"
      ? [["terms", "Terms"], ["privacy", "Privacy"], ["returns", "Returns"], ["shipping", "Shipping"], ["contact", "Contact"], ["about", "About"], ["legal-notice", "Legal notice"]].map(([k, label]) => ({ label, href: `/archive/${k}` }))
      : nav.footer,
    photo,
    upsells,
    cart,
    // Mysterious Archive campaign bar (display only; the prices in `cart` already carry the sale, from priceCart).
    campaignBar: store.slug === "mysterious-archive" ? barView(campaignLive(store.campaign)) : null,
    paymentsReady,
    preview,
    paymentsMessage,
    publishableKey,
    /**
     * PayPal's client id is public by design — it is what the SDK script is
     * addressed with. The secret never leaves the Worker.
     */
    paypalClientId,
    bnpl,
    square,
    squareMethods,
    squareApp,
  };
}

export async function action({ request, context }: Route.ActionArgs) {
  const url = new URL(request.url);
  const store = await resolveStore(context.db, context.hostname, url);
  if (!store) throw new Response("No store for this domain.", { status: 404 });

  const token = readCartToken(request);
  const form = await request.formData();
  // Priced with the destination state, so a manual state rate applies.
  const cart = await priceCart(context.db, store, token, String(form.get("region") || "").trim() || null);

  // Applying or removing a code. It never starts a payment — it only changes
  // what is stored on the cart, and the page re-reads the server's prices.
  const formIntent = String(form.get("intent") || "");
  if (formIntent === "discount" || formIntent === "discount-remove") {
    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    const headers = setCookie ? { "Set-Cookie": setCookie } : undefined;

    if (formIntent === "discount-remove") {
      await setCartDiscount(context.db, store.id, cartToken, null);
      return Response.json({ discountError: null }, headers ? { headers } : undefined);
    }

    const code = normaliseCode(String(form.get("code") || ""));
    if (!code) {
      return Response.json({ discountError: "Please type a discount code." }, headers ? { headers } : undefined);
    }
    const refused = await comebackRefusal(context.db, store.id, cartToken, code);
    if (refused) {
      return Response.json({ discountError: refused }, headers ? { headers } : undefined);
    }
    const swap = codeSwapRefusal(await cartDiscountCode(context.db, store.id, cartToken), code);
    if (swap) {
      return Response.json({ discountError: swap }, headers ? { headers } : undefined);
    }
    const found = await findDiscount(context.db, store.id, code);
    const check = checkDiscount(found, {
      subtotalCents: cart.subtotalCents,
      itemCount: cart.itemCount,
      email: String(form.get("email") || "").trim().toLowerCase() || null,
      currency: store.currency,
    });
    if (!check.ok) {
      return Response.json({ discountError: check.reason }, headers ? { headers } : undefined);
    }
    await setCartDiscount(context.db, store.id, cartToken, check.discount.code);
    return Response.json({ discountError: null }, headers ? { headers } : undefined);
  }

  /**
   * The scratch card. The prize is drawn here, on the server, the first time
   * this cart asks for one, and the same cart always gets the same answer
   * back — scratching reveals it, it never decides it.
   */
  /*
   * "Claim an extra $5 off." The pop-up's one button. The code is minted on
   * the server, worth whatever the cart already had plus five dollars, and
   * applied here -- the browser learns what it got, it never decides it.
   */
  if (formIntent === "claim") {
    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    // Same floor as the public code: no $31 comes off a cart under it.
    const minimumSubtotalCents = (await publicOffer(context.db, store.id))?.minimumSubtotalCents ?? null;
    if (minimumSubtotalCents != null && cart.subtotalCents < minimumSubtotalCents) {
      return Response.json({ discountError: `This offer is for orders over $${Math.round(minimumSubtotalCents / 100)}` });
    }
    const current = cart.discount ? await findDiscount(context.db, store.id, cart.discount.code) : null;
    const play = await claimExtraFor(
      context.db,
      store.id,
      cartToken,
      current ? { kind: current.kind, value: current.value } : null,
      cart.subtotalCents,
      cart.discount?.code ?? null,
      minimumSubtotalCents,
    );
    await setCartDiscount(context.db, store.id, cartToken, play.code);
    return Response.json(
      { claim: play },
      setCookie ? { headers: { "Set-Cookie": setCookie } } : undefined,
    );
  }

  if (formIntent === "scratch") {
    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    const play = await scratchPlayFor(context.db, store.id, cartToken);
    return Response.json(
      { scratch: play },
      setCookie ? { headers: { "Set-Cookie": setCookie } } : undefined,
    );
  }

  /**
   * Package protection, on or off. The browser sends the choice and nothing
   * else — what it costs is the store's column, read by priceCart when this
   * page reloads, which is also what moves the PaymentIntent's amount.
   */
  if (formIntent === "protection") {
    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    await setCartProtection(context.db, store.id, cartToken, form.get("wanted") === "on");
    return Response.json({ protection: true }, setCookie ? { headers: { "Set-Cookie": setCookie } } : undefined);
  }

  /**
   * Ultra express, on or off. Same shape as protection: the browser sends
   * the choice and nothing else, the fee is the store's column, and priceCart
   * folds it into shipping when this page reloads.
   */
  if (formIntent === "priority") {
    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    await setCartPriority(context.db, store.id, cartToken, form.get("wanted") === "on");
    return Response.json({ priority: true }, setCookie ? { headers: { "Set-Cookie": setCookie } } : undefined);
  }

  /**
   * The upsell's Add. A variant id, checked against this store's own live
   * products and its stock before it is allowed onto the cart; the price is
   * never sent and never read from here. Adding re-prices the cart on the next
   * load, which moves the intent with it.
   */
  if (formIntent === "upsell") {
    const variantId = String(form.get("variantId") || "").trim();
    if (!variantId) return Response.json({ added: false });

    const [row] = await context.db
      .select({ id: variantsTable.id, available: variantsTable.available, status: productsTable.status, storeId: productsTable.storeId })
      .from(variantsTable)
      .innerJoin(productsTable, eq(variantsTable.productId, productsTable.id))
      .where(eq(variantsTable.id, variantId))
      .limit(1);
    if (!row || row.storeId !== store.id || row.status !== "active" || row.available < 1) {
      return Response.json({ added: false });
    }

    let cartToken = token;
    let setCookie: string | null = null;
    if (!cartToken) {
      cartToken = newCartToken();
      setCookie = cartCookie(cartToken, url);
    }
    const lines = await currentLines(context.db, store.id, cartToken);
    await saveCart(context.db, store.id, cartToken, addLine(lines, variantId, 1));
    return Response.json({ added: true }, setCookie ? { headers: { "Set-Cookie": setCookie } } : undefined);
  }

  /**
   * From here to the end is the payment itself, and none of it may throw.
   *
   * A thrown error inside a fetcher action is not an answer: React Router
   * deletes the fetcher and renders the error boundary, so the promise the
   * wallet sheet is waiting on never resolves, the sheet spins until Apple
   * gives up, and the customer is told "payment not completed" with no
   * reason anywhere. Every failure below comes back as a sentence instead.
   */
  try {
    return await payAction({ context, request, url, store, token, form, cart });
  } catch (error) {
    console.error("checkout pay", error);
    return {
      error: `The order could not be placed: ${
        error instanceof Error ? error.message : "unexpected error"
      }. Nothing has been charged.`,
    };
  }
}

/** The pay branch itself. Called only from the action, inside its try. */
async function payAction({
  context,
  request,
  url,
  store,
  token,
  form,
  cart,
}: {
  context: Route.ActionArgs["context"];
  request: Request;
  url: URL;
  store: NonNullable<Awaited<ReturnType<typeof resolveStore>>>;
  token: string | null;
  form: FormData;
  cart: Awaited<ReturnType<typeof priceCart>>;
}) {
  if (cart.lines.length === 0) {
    return { error: "Your cart is empty." };
  }
  if (cart.totalCents > 0 && cart.totalCents < 50) {
    return { error: "The total is below the minimum card charge of $0.50. Remove the discount or add something to the order." };
  }
  const email = String(form.get("email") || "").trim().toLowerCase();
  /**
   * A wallet order is taken with whatever the wallet handed over.
   *
   * Apple Pay and Google Pay give what the customer's card has on file — a
   * single name, an address with no state, sometimes no phone — and there is
   * no form under the sheet to correct it in. Refusing such an order used to
   * be silent: the sheet failed, nothing was written, nothing was reported.
   * The owner's call is the right one: take the money, note what is missing,
   * and message the customer. The card form on the page keeps its checks.
   */
  const fromWallet = form.get("source") === "wallet";
  const missing: string[] = [];
  let name = String(form.get("name") || "").trim();

  if (!name) {
    if (!fromWallet) return { error: "Please put your name in." };
    name = email || "Wallet customer";
    missing.push("name");
  }
  if (store.checkoutNameMode === "full" && !/\S+\s+\S+/.test(name)) {
    if (!fromWallet) return { error: "Please put your first and last name in." };
    missing.push("full name");
  }
  if (store.checkoutCompanyMode === "required" && !String(form.get("company") || "").trim() && !fromWallet) {
    return { error: "Please add the company name." };
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    if (!fromWallet) return { error: "That email address does not look right — we send your receipt there." };
    missing.push("email");
  }
  // An order with no shipping address cannot be fulfilled, so the form
  // insists. A wallet order is taken and the gaps are written on the order.
  const required: Record<string, string> = { address1: "street address", city: "city", region: "state", postalCode: "ZIP code" };
  if (store.checkoutPhoneMode === "required") required.phone = "phone number";
  for (const [field, label] of Object.entries(required)) {
    if (!String(form.get(field) || "").trim()) {
      if (!fromWallet) return { error: `Please add your ${label} so we can ship it.` };
      missing.push(label);
    }
  }

  let provider;
  try {
    provider = await providerForStore(context.db, context.cloudflare.env, store.id);
  } catch (error) {
    return {
      error:
        error instanceof PaymentsNotConfigured
          ? error.message
          : "Payments are not available right now. Nothing has been charged.",
    };
  }

  // A known payment can be replaced only after Stripe confirms cancellation.
  const RETRYABLE = new Set(["pending", "failed"]);
  const startFresh = async (why: string) => {
    const made = await provider.createIntent({
      amountCents: cart.totalCents,
      currency: cart.currency,
      orderReference: `${store.name} order`,
      metadata: { storeId: store.id },
      // Mysterious Archive sells one-off pieces with no add-on offer, and Stripe hides Klarna on an intent that saves the card.
      saveCard: store.slug !== "mysterious-archive",
    });
    if (token) {
      await setCartPaymentIntentId(context.db, store.id, token, made.id, {
        amountCents: cart.totalCents,
        clientSecret: made.clientSecret,
      });
    }
    console.log("checkout: fresh intent", made.id, why);
    return made;
  };

  let intent: Awaited<ReturnType<typeof provider.readIntent>> | null = null;
  const intentId = token ? await cartPaymentIntentId(context.db, store.id, token) : null;
  if (intentId) {
    try {
      const found = await provider.readIntent(intentId);
      // Mysterious Archive keeps no cards: an unpaid intent that would save one (made before the fix, or by an old page) is never
      // paid into, or Stripe refuses it with "setup_future_usage (off_session) does not match (null)". A fresh one is made below.
      if (PAYABLE_INTENT_STATUSES.has(found.status)) {
        if (store.slug !== "mysterious-archive" || !found.setupFutureUsage) intent = found;
      } else if (found.status !== "canceled") {
        return { error: "Check your existing order before starting another payment." };
      }
    } catch {
      return { error: "Payment status could not be verified. Please try again shortly." };
    }
  }
  // An order already sitting against this intent is a retry of the same
  // payment — the row is brought up to date rather than written twice. One
  // that is finished (paid, refunded) means this intent is spent.
  let existing = intent ? await orderByPaymentRef(context.db, intent.id) : null;
  if (existing && (existing.storeId !== store.id || !RETRYABLE.has(existing.paymentStatus))) {
    return { error: "Check your existing order before starting another payment." };
  }
  if (!intent) {
    try {
      intent = await startFresh(intentId ? "stored intent unusable" : "no stored intent");
    } catch (error) {
      return {
        error: `The payment could not be started: ${
          error instanceof Error ? error.message : "Stripe did not answer"
        }. Nothing has been charged.`,
      };
    }
    existing = null;
  }

  // One id shared by the browser pixel and the server Conversions API call, so
  // Meta merges the two instead of counting the purchase twice. A retry keeps
  // the id the first attempt was given.
  const metaEventId = existing?.metaEventId ?? crypto.randomUUID();

  // The amount Stripe is holding is moved to the amount just computed — with
  // the destination state applied, which a manual tax rate can change. A stale
  // amount never reaches confirmation.
  /**
   * Re-priced means the figure the customer was looking at is not the figure
   * that will be charged. It used to mean "the intent's amount is not the
   * cart's amount" — which is also true whenever a discount was applied after
   * the intent was first made, and that turned a perfectly good Apple Pay
   * into "choose a different card" with nothing wrong at all. The browser now
   * says what it showed; only a real difference sends them back to the button.
   */
  const shownTotal = Number(form.get("shownTotal"));
  // Only upwards. Nobody is charged more than the figure they were looking at
  // — that is the whole rule — but a total that came out *lower* (a discount
  // that landed a moment before the tap) is simply charged at the lower
  // figure. Sending a wallet back for that was a payment refused for the
  // customer's benefit, which is no benefit at all.
  const changed = Number.isFinite(shownTotal) && shownTotal > 0 && cart.totalCents > shownTotal;
  try {
    await provider.updateIntent(intent.id, {
      amountCents: cart.totalCents,
      currency: cart.currency,
      email,
      metadata: { storeId: store.id, metaEventId },
    });
  } catch (error) {
    return {
      error: `The payment could not be updated: ${
        error instanceof Error ? error.message : "unknown error"
      }. Nothing has been charged.`,
    };
  }

  const geo = geoFromContext(context, request);
  const metaCookies = readMetaCookies(request, url);
  // AddPaymentInfo: they filled the form and pressed pay. Full identity,
  // server only — there is no browser event to deduplicate against.
  {
    const [first, ...rest] = name.split(" ");
    sendServerEvent(context.db, context.cloudflare.env, context.cloudflare.ctx, {
      storeId: store.id,
      request,
      url,
      name: "AddPaymentInfo",
      identity: {
        externalId: readVisitorSession(request),
        email,
        phone: String(form.get("phone") || "").trim() || null,
        firstName: first || null,
        lastName: rest.join(" ") || null,
        city: String(form.get("city") || "").trim() || null,
        region: String(form.get("region") || "").trim() || null,
        postalCode: String(form.get("postalCode") || "").trim() || null,
        country: String(form.get("country") || "").trim() || null,
      },
      valueCents: cart.totalCents,
      currency: cart.currency,
      contents: cart.lines.map((line) => ({ id: line.variantId, quantity: line.quantity, itemPrice: line.unitPriceCents })),
    });
  }
  const countryGiven = String(form.get("country") || "").trim().toUpperCase();
  const knownCountry = COUNTRIES.some(([code]) => code === countryGiven);
  if (!knownCountry && !fromWallet) {
    // From the form, an unknown country is a mistake worth stopping: the
    // list is the list. Rewriting it to the United States would ship a
    // parcel to the wrong continent.
    return { error: "We cannot ship to that country yet." };
  }
  if (!knownCountry) missing.push(countryGiven ? `an unrecognised country (${countryGiven})` : "country");
  // A wallet order is taken exactly as the wallet gave it — an odd country
  // code, or none at all, is written down rather than refused. The owner
  // would rather have the money and message the customer.
  // Empty is written as "??" rather than null: the column is not nullable,
  // and a visible placeholder on the order is what tells him to ask.
  const country = knownCountry ? countryGiven : countryGiven || "??";
  const address2 =
    [String(form.get("company") || "").trim(), String(form.get("address2") || "").trim()]
      .filter(Boolean)
      .join(" · ") || null;

  const money = {
    subtotalCents: cart.subtotalCents,
    taxCents: cart.taxCents,
    shippingCents: cart.shippingCents,
    totalCents: cart.totalCents,
    currency: cart.currency,
    // Both worked out by priceCart, on the server, from the code on the cart row.
    discountCode: cart.discount?.code ?? null,
    discountCents: cart.discount?.amountCents ?? 0,
    // Priced by the server from the store's own column, the same as every
    // other figure here — so the intent, the order row and the receipt agree.
    protectionCents: cart.protectionCents,
    shippingMethod: cart.priorityChosen ? "priority" : "standard",
  };
  const lines = cart.lines.map((line) => ({
    variantId: line.variantId,
    title: line.productTitle,
    label: line.label,
    unitPriceCents: line.unitPriceCents,
    quantity: line.quantity,
  }));

  let orderId: string;
  let orderNumber: number;

  if (existing) {
    // Same intent, same order. The details and the money are refreshed, and
    // the lines are rewritten so the row can never describe a cart that has
    // since changed underneath it.
    const refreshed = await context.db
      .update(ordersTable)
      .set({
        customerName: name,
        email,
        phone: String(form.get("phone") || "").trim() || null,
        address1: String(form.get("address1") || "").trim() || null,
        address2,
        city: String(form.get("city") || "").trim() || null,
        region: String(form.get("region") || "").trim() || null,
        postalCode: String(form.get("postalCode") || "").trim() || null,
        country,
        marketingConsent: form.get("consent") === "on",
        ...money,
        // a retry after a decline is pending again until Stripe says otherwise
        paymentStatus: "pending",
        updatedAt: new Date(),
      })
      .where(and(eq(ordersTable.id, existing.id), inArray(ordersTable.paymentStatus, ["pending", "failed"])))
      .returning({ id: ordersTable.id });
    if (!refreshed.length) {
      return { error: "Check your existing order before starting another payment." };
    }
    await context.db.delete(orderItemsTable).where(eq(orderItemsTable.orderId, existing.id));
    if (lines.length) {
      await context.db
        .insert(orderItemsTable)
        .values(lines.map((line) => ({ orderId: existing.id, ...line })));
    }
    orderId = existing.id;
    orderNumber = existing.number;
  } else {
    const order = await placeOrder(context.db, {
      storeId: store.id,
      customerName: name,
      email,
      phone: String(form.get("phone") || "").trim() || null,
      address1: String(form.get("address1") || "").trim() || null,
      address2,
      marketingConsent: form.get("consent") === "on",
      city: String(form.get("city") || "").trim() || null,
      region: String(form.get("region") || "").trim() || null,
      postalCode: String(form.get("postalCode") || "").trim() || null,
      country,
      ...money,
      paymentProvider: provider.name,
      paymentRef: intent.id,
      paymentStatus: "pending",
      source: url.searchParams.get("utm_source") || null,
      campaign: url.searchParams.get("utm_campaign") || null,
      metaEventId,
      fbp: metaCookies.fbp,
      fbc: metaCookies.fbc,
      lat: geo.lat,
      lon: geo.lon,
      lines,
    });
    orderId = order.id;
    orderNumber = order.number;
    if (cart.protectionCents > 0) {
      await context.db
        .update(ordersTable)
        .set({ protectionCents: cart.protectionCents })
        .where(eq(ordersTable.id, order.id));
    }
    if (cart.priorityChosen) {
      await context.db.update(ordersTable).set({ shippingMethod: "priority" }).where(eq(ordersTable.id, order.id));
    }
  }

  // The cart is NOT finished here. An order row exists, but nothing has been
  // charged yet — the browser is about to confirm with Stripe. Marking the
  // cart converted at this point emptied it on the very next read, which
  // tore the checkout down while Apple Pay was still waiting for its answer.
  // It is finished on the thank-you page, once the payment is confirmed.

  track(context.db, context.cloudflare.ctx, {
    storeId: store.id,
    sessionId: readVisitorSession(request) ?? token ?? intent.id,
    type: "checkout",
    path: "/checkout",
    geo,
    device: deviceFromRequest(request),
    amountCents: cart.totalCents,
    orderId,
    request,
  });

  return {
    ok: true as const,
    orderId,
    orderNumber,
    totalCents: cart.totalCents,
    /**
     * The total moved between the page loading and this submit — a state tax
     * rate applying to the address they just typed. The browser is told to
     * show the new figure and ask again rather than confirm an amount nobody
     * agreed to.
     */
    repriced: changed,
    ...(await (async () => {
      if (fromWallet && missing.length) {
        await recordOrderEvent(
          context.db,
          orderId,
          "wallet:incomplete",
          `Paid with a wallet; it did not provide: ${missing.join(", ")}. Message the customer before shipping.`,
        ).catch(() => undefined);
      }
      // Server-side record of the total comparison, so a wallet payment that stops before Stripe
      // is explained by a row the browser cannot block.
      if (fromWallet) {
        await recordOrderEvent(
          context.db,
          orderId,
          "wallet:totals",
          `shown ${Number.isFinite(shownTotal) ? shownTotal : "none"} · server ${cart.totalCents} · repriced ${changed} · wallet gave: ${["name", "email", "address1", "city", "region", "postalCode"].filter((f) => String(form.get(f) || "").trim()).join(",") || "nothing"}`,
        ).catch(() => undefined);
      }
      return {};
    })()),
    /**
     * The token that authorises paying this one intent. The page no longer
     * fetches it on load — it mounts Stripe against the amount alone and is
     * handed the secret here, at the moment it is actually needed, which is
     * what took the wait out of the wallet row.
     */
    clientSecret: intent.clientSecret,
    returnTo: `${url.origin}/thanks?order=${orderId}`,
  };
}


/* ------------------------------------------------------------ validation */

type LoadedStore = Awaited<ReturnType<typeof loader>>["store"];
/** What the action can answer with, from this page's point of view. */
type ActionReply =
  | { error: string }
  | { discountError?: string | null; protection?: boolean; priority?: boolean; added?: boolean }
  | { scratch: { percent: number; code: string } }
  | { claim: { code: string; amountCents: number; extraCents: number } }
  | {
      ok: true;
      orderId: string;
      orderNumber: number;
      totalCents: number;
      repriced: boolean;
      clientSecret: string;
      returnTo: string;
    };
type Errors = Partial<Record<string, string>>;

/**
 * The state/province lists for the two countries whose subdivisions the
 * shipper needs spelled exactly. Every other country gets a plain text box,
 * because guessing at another country's regions is inventing data.
 *
 * Codes are the two-letter ones the address label wants and the tax lookup
 * already reads out of `?region=`.
 */
const US_STATES: [string, string][] = [
  ["AL", "Alabama"], ["AK", "Alaska"], ["AZ", "Arizona"], ["AR", "Arkansas"], ["CA", "California"],
  ["CO", "Colorado"], ["CT", "Connecticut"], ["DE", "Delaware"], ["DC", "District of Columbia"],
  ["FL", "Florida"], ["GA", "Georgia"], ["HI", "Hawaii"], ["ID", "Idaho"], ["IL", "Illinois"],
  ["IN", "Indiana"], ["IA", "Iowa"], ["KS", "Kansas"], ["KY", "Kentucky"], ["LA", "Louisiana"],
  ["ME", "Maine"], ["MD", "Maryland"], ["MA", "Massachusetts"], ["MI", "Michigan"], ["MN", "Minnesota"],
  ["MS", "Mississippi"], ["MO", "Missouri"], ["MT", "Montana"], ["NE", "Nebraska"], ["NV", "Nevada"],
  ["NH", "New Hampshire"], ["NJ", "New Jersey"], ["NM", "New Mexico"], ["NY", "New York"],
  ["NC", "North Carolina"], ["ND", "North Dakota"], ["OH", "Ohio"], ["OK", "Oklahoma"], ["OR", "Oregon"],
  ["PA", "Pennsylvania"], ["RI", "Rhode Island"], ["SC", "South Carolina"], ["SD", "South Dakota"],
  ["TN", "Tennessee"], ["TX", "Texas"], ["UT", "Utah"], ["VT", "Vermont"], ["VA", "Virginia"],
  ["WA", "Washington"], ["WV", "West Virginia"], ["WI", "Wisconsin"], ["WY", "Wyoming"],
  ["PR", "Puerto Rico"],
];

const CA_PROVINCES: [string, string][] = [
  ["AB", "Alberta"], ["BC", "British Columbia"], ["MB", "Manitoba"], ["NB", "New Brunswick"],
  ["NL", "Newfoundland and Labrador"], ["NT", "Northwest Territories"], ["NS", "Nova Scotia"],
  ["NU", "Nunavut"], ["ON", "Ontario"], ["PE", "Prince Edward Island"], ["QC", "Quebec"],
  ["SK", "Saskatchewan"], ["YT", "Yukon"],
];

/** Only the two we actually hold lists for. Everything else is a text box. */
const REGIONS: Record<string, { label: string; options: [string, string][] }> = {
  US: { label: "State", options: US_STATES },
  CA: { label: "Province", options: CA_PROVINCES },
};

/** What the postal line is called where it is being posted to. */
function postalLabel(country: string) {
  if (country === "CA") return "Postal code";
  if (country === "GB" || country === "IE") return "Postcode";
  return "ZIP code";
}

/**
 * The same rules the action enforces, checked in the browser so a person is
 * told which box is wrong before a round trip — never instead of the server,
 * which still refuses anything that gets past this.
 *
 * The name is asked for in two boxes, the way Shopify asks for it, and joined
 * into the single `name` field the action reads. So the one-word rule lands on
 * the last name box rather than rejecting a full box the person has filled in.
 */
function validate(values: Record<string, string>, store: LoadedStore): Errors {
  const errors: Errors = {};
  const at = (k: string) => (values[k] ?? "").trim();

  if (!at("firstName")) errors.firstName = "Please put your first name in.";
  if (store.nameMode === "full" && !at("lastName")) errors.lastName = "Please put your last name in.";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(at("email"))) {
    errors.email = "That email address does not look right — we send your receipt there.";
  }
  // Company is only ever asked for when this store's settings make the server
  // demand it. It is not one of the four, so it is never invented here.
  if (store.companyMode === "required" && !at("company")) errors.company = "Please add the company name.";
  // Phone is refused only when the shop actually requires it. This read
  // "!== hidden", which made the optional setting behave exactly like the
  // required one and stopped a payment over a box nobody was told to fill.
  if (store.phoneMode === "required" && !at("phone")) errors.phone = "Please add your phone number so we can ship it.";
  if (!at("address1")) errors.address1 = "Please add your street address so we can ship it.";
  if (!at("city")) errors.city = "Please add your city so we can ship it.";
  if (!at("region")) errors.region = "Please add your state so we can ship it.";
  if (!at("postalCode")) errors.postalCode = "Please add your ZIP code so we can ship it.";
  return errors;
}

/**
 * Which box a server message belongs under. The action answers with one
 * sentence; these are its exact sentences, so the message lands next to the
 * field it is about instead of in a banner nobody reads.
 */
function fieldForMessage(message: string): string | null {
  if (/first and last name/i.test(message)) return "lastName";
  if (/your name/i.test(message)) return "firstName";
  if (/email address/i.test(message)) return "email";
  if (/company name/i.test(message)) return "company";
  if (/phone number/i.test(message)) return "phone";
  if (/street address/i.test(message)) return "address1";
  if (/your city/i.test(message)) return "city";
  if (/your state/i.test(message)) return "region";
  if (/ZIP code/i.test(message)) return "postalCode";
  return null;
}

/* --------------------------------------------------------------- the page */

export default function Checkout({ loaderData }: Route.ComponentProps) {
  const { store, cart, paymentsReady, preview, paymentsMessage, publishableKey, paypalClientId, bnpl, square, squareMethods, squareApp, pixel, footerLinks, photo } =
    loaderData;
  const storeParam = `?store=${store.slug}`;
  const buddy = BRANDED_CHECKOUT.has(store.slug);
  const home = `/${storeParam}`;
  const href = (path: string) => `${path}${storeParam}`;
  const cn = buddy ? BUDDY : KNEELER;
  const money = (cents: number) => formatMoney(cents, cart.currency);

  /* The cart emptied under them. */
  if (cart.lines.length === 0) {
    if (buddy) {
      return (
        <>
          <BuddyFonts />
          {store.faviconUrl ? <link rel="icon" href={store.faviconUrl} /> : null}
          <link rel="stylesheet" href={buddyHref} precedence="high" />
          <div className={`gb-co-sec ${CHECKOUT_SKIN[store.slug] ?? ""}`.trim()}>
            <div className="gb-co__pane">
              <div className="gb-co__pane-in">
                <CheckoutHeader store={store} home={home} />
              <div className="gb-co__empty">
                <p>Your cart is empty.</p>
                <EmptyCode />
                <Link className="gb-co__btn" to={home} style={{ textDecoration: "none", maxWidth: 320, margin: "0 auto" }}>
                  Back to the product
                </Link>
              </div>
              </div>
              <CheckoutFooter store={store} links={footerLinks.map(withParam(storeParam))} contactEmail={store.contactEmail} />
            </div>
          </div>
        </>
      );
    }
    return (
      <div className={store.slug === "mysterious-archive" ? "gk ma-checkout" : "gk"}>
      {store.slug === "mysterious-archive" ? <link rel="stylesheet" href={archiveCheckoutHref} precedence="high" /> : null}
        <KneelerFonts />
        <header className="gk-header">
          <Link className="gk-logo" to={home} style={{ textDecoration: "none" }}>
            {store.slug === "mysterious-archive" ? <img src="/archive-logo-script.png" alt="Mysterious Archive" style={{width:260,maxWidth:"70vw",height:"auto"}}/> : store.name}
          </Link>
        </header>
        <div className="gk-shell">
          <div className="gk-panel" style={{ textAlign: "center" }}>
            <p style={{ fontSize: 20, marginTop: 0 }}>Your cart is empty.</p>
            <EmptyCode />
            <Link className="gk-cta" to={home} style={{ display: "inline-block", textDecoration: "none" }}>
              Back to the product
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const summary = (
    <Summary archive={store.slug === "mysterious-archive"} cart={cart} photo={photo} shipEstimate={store.shipEstimate} cn={cn} money={money} locked={false} />
  );

  const left = (
    <OnePage
      cn={cn}
      store={store}
      cart={cart}
      money={money}
      paymentsReady={paymentsReady}
      preview={preview}
      paymentsMessage={paymentsMessage}
      publishableKey={publishableKey}
      paypalClientId={paypalClientId}
      bnpl={bnpl}
      square={square}
      squareMethods={squareMethods}
      squareApp={squareApp}
      appearance={buddy ? BUDDY_APPEARANCE : store.slug === "mysterious-archive" ? ARCHIVE_APPEARANCE : KNEELER_APPEARANCE}
      trust={buddy ? <TrustRow /> : null}
      shell={buddy}
      summary={summary}
      under={buddy ? <Upsell items={loaderData.upsells} photo={photo} money={money} /> : null}
      scratchOdds={loaderData.scratchOdds}
      claimMinCents={loaderData.claimMinCents}
      chrome={
        buddy
          ? {
              header: <CheckoutHeader store={store} home={home} />,
              footer: (
                <CheckoutFooter
                  store={store}
                  links={footerLinks.map(withParam(storeParam))}
                  contactEmail={store.contactEmail}
                />
              ),
            }
          : null
      }
    />
  );

  if (buddy) {
    return (
      <>
        <BuddyFonts />
        {store.faviconUrl ? <link rel="icon" href={store.faviconUrl} /> : null}
        <link rel="stylesheet" href={buddyHref} precedence="high" />
        {publishableKey ? <PayBoot /> : null}
        {pixel ? <script dangerouslySetInnerHTML={{ __html: pixel }} /> : null}
        {/* Two halves of the screen. OnePage lays out both of them, because
            the same pieces have to sit in different places on a phone: the
            summary folds to the top, the suggestions fall below the form. */}
        <div className={`gb-co-sec ${CHECKOUT_SKIN[store.slug] ?? ""}`.trim()}>{left}</div>
      </>
    );
  }

  /* No theme of its own yet. The shared one, laid out the same way: the form
     beside a summary that stays put, and a header that is the logo only. */
  return (
    <div className={store.slug === "mysterious-archive" ? "gk ma-checkout" : "gk"}>
      {store.slug === "mysterious-archive" ? <link rel="stylesheet" href={archiveCheckoutHref} precedence="high" /> : null}
      <KneelerFonts />
      {pixel ? <script dangerouslySetInnerHTML={{ __html: pixel }} /> : null}
      {store.slug === "mysterious-archive" ? <CampaignBar bar={loaderData.campaignBar} /> : null}
      <header className="gk-header">
        <Link className="gk-logo" to={home} style={{ textDecoration: "none" }}>
          {store.slug === "mysterious-archive" ? <img src="/archive-logo-script.png" alt="Mysterious Archive" style={{width:260,maxWidth:"70vw",height:"auto"}}/> : store.name}
        </Link>
      </header>

      <div className="gk-shell">
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
            gap: 22,
            alignItems: "start",
          }}
        >
          <div className="gk-panel">{left}</div>
          <div className="gk-panel" style={{ position: "sticky", top: 24 }}>
            <h2 style={{ marginTop: 0 }}>Your order</h2>
            {summary}
          </div>
        </div>
      </div>

      <footer style={{ padding: "28px 0", textAlign: "center" }}>
        {footerLinks.map((link) => (
          <Link key={link.href + link.label} className="gk-quiet" to={href(link.href)} style={{ margin: "0 10px" }}>
            {link.label}
          </Link>
        ))}
      </footer>
    </div>
  );
}

/** Carries `?store=` through the chrome's plain anchors. */
const withParam = (storeParam: string) => (link: NavLink) => ({ ...link, href: `${link.href}${storeParam}` });


/**
 * The two things the payment needs, started before React exists.
 *
 * Everything on this page used to wait for the route bundle to download, for
 * React to hydrate, and only then to ask for Stripe's script and for the
 * payment intent — one after the other. That is why the wallet row took so
 * long to appear even though the page itself was up: nothing about the
 * payment had even been requested yet.
 *
 * This runs while the browser is still parsing the HTML. Stripe's script and
 * the intent request go out together, in parallel, and both are waiting in
 * `window.__gbPay` by the time the component asks for them.
 */
const PAY_BOOT = `(function(){
  var w=window; if(w.__gbPay) return;
  var s=document.createElement('script');
  s.src='https://js.stripe.com/v3/'; s.async=true;
  var stripe=new Promise(function(res,rej){ s.onload=function(){res()}; s.onerror=function(){rej(new Error('Stripe could not be loaded.'))} });
  document.head.appendChild(s);
  var intent=fetch('/checkout/intent',{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded'},body:''})
    .then(function(r){return r.json()})
    .catch(function(){return {clientSecret:null,error:'The payment could not be started. Please reload the page.'}});
  w.__gbPay={stripe:stripe,intent:intent};
  // What this browser is actually capable of. Apple Pay and Google Pay belong
  // to the browser, not to us, so this is the only way to know from here why a
  // button did or did not appear.
  try{
    var can={
      applePaySession: typeof w.ApplePaySession !== 'undefined',
      applePayCanMake: (typeof w.ApplePaySession !== 'undefined' && w.ApplePaySession.canMakePayments) ? !!w.ApplePaySession.canMakePayments() : false,
      paymentRequest: typeof w.PaymentRequest !== 'undefined',
      secure: w.isSecureContext === true
    };
    navigator.sendBeacon && navigator.sendBeacon('/checkout/diag', new Blob([new URLSearchParams({kind:'capabilities',detail:JSON.stringify(can)}).toString()],{type:'application/x-www-form-urlencoded'}));
  }catch(e){}
})();`;

/** /checkout?code=X with an empty cart: keep the code for when they come back with the product. */
function EmptyCode() {
  const [code, setCode] = useState<string | null>(null);
  useEffect(() => {
    const want = new URLSearchParams(window.location.search).get("code")?.trim().toUpperCase();
    if (!want) return;
    try { sessionStorage.setItem("co-code", want); } catch {}
    setCode(want);
  }, []);
  return code ? <p style={{ fontWeight: 600 }}>Code {code} is saved and will apply at checkout.</p> : null;
}

function PayBoot() {
  return (
    <>
      <link rel="preconnect" href="https://js.stripe.com" />
      <link rel="preconnect" href="https://api.stripe.com" />
      <script dangerouslySetInnerHTML={{ __html: PAY_BOOT }} />
    </>
  );
}

function BuddyFonts() {
  return (
    <>
      <link rel="preconnect" href="https://fonts.googleapis.com" />
      <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      <link
        rel="stylesheet"
        href="https://fonts.googleapis.com/css2?family=Poppins:wght@700;800&family=Inter:wght@400;500;600;700&display=swap"
      />
    </>
  );
}

/* ------------------------------------------------------------ class sets */
/* One checkout, two skins. Every class here already exists in the theme it
   belongs to; nothing is invented per store in this file.

   Garden Buddy wears the Shopify field structure: one bordered group per
   section with hairline-divided cells and labels that float. The shared
   kneeler skin has no such rules in its stylesheet, so it keeps its own
   stacked `gk-field` boxes — the markup branches on `cn.floating`. */

interface CN {
  /** this skin has the grouped, floating-label field rules in its stylesheet */
  floating: boolean;
  h2: string;
  h3: string;
  field: string;
  label: string;
  input: string;
  err: string;
  errStyle?: React.CSSProperties;
  row: string;
  rowStyle?: React.CSSProperties;
  check: string;
  btn: string;
  alert: string;
  note: string;
  lines: string;
  linesStyle?: React.CSSProperties;
  line: string;
  tot: string;
  grand: string;
  grandStyle?: React.CSSProperties;
}

const BUDDY: CN = {
  floating: true,
  h2: "gb-co__h2",
  h3: "gb-co__h3",
  field: "gb-co__field",
  label: "gb-co__label",
  input: "gb-co__input",
  err: "gb-co__err",
  row: "gb-co__row",
  check: "gb-co__check",
  btn: "gb-co__btn",
  alert: "gb-co__alert",
  note: "gb-co__note",
  lines: "gb-co__lines",
  line: "gb-co__line",
  tot: "gb-co__tot",
  grand: "gb-co__grand",
};

const KNEELER: CN = {
  floating: false,
  h2: "",
  h3: "",
  field: "gk-field",
  label: "",
  input: "gk-input",
  err: "",
  errStyle: { display: "block", marginTop: 6, color: "#b23a2c", fontSize: 15, fontWeight: 600 },
  row: "gk-row",
  check: "",
  btn: "gk-cta",
  alert: "gk-alert",
  note: "gk-quiet",
  lines: "",
  linesStyle: { listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 14 },
  line: "gk-line",
  tot: "gk-totals",
  grand: "gk-totals",
  grandStyle: { borderTop: "1px solid var(--gk-line)", marginTop: 8, paddingTop: 14, fontWeight: 700 },
};

/* Stripe's own fields, dressed to match the boxes next to them: the same
   radius, the same 16px text, the store's own ink and dim.
   borderRadius is not only the inputs — Stripe puts it on the accordion, the
   tab panel and the Link block too, so a pill value drew giant ellipses
   across the card form. It is a box radius, and it stays one. The express
   buttons are rounded on their own below, where it means the button. */
const BUDDY_APPEARANCE = {
  theme: "stripe",
  variables: {
    colorPrimary: "#3B2A1B",
    colorText: "#1C2318",
    colorTextSecondary: "#5D6657",
    colorTextPlaceholder: "#5D6657",
    colorDanger: "#B3341C",
    colorBackground: "#ffffff",
    fontSizeBase: "16px",
    borderRadius: "10px",
    spacingUnit: "4px",
  },
};

const KNEELER_APPEARANCE = { theme: "night", variables: { colorPrimary: "#b6f03c", fontSizeBase: "16px" } };

/* Mysterious Archive: the white Vestiaire-style page gets a white payment form with
   black accents. KNEELER (night + lime) is the Black Reaper look and drew a dark box here. */
const ARCHIVE_APPEARANCE = {
  theme: "stripe",
  variables: {
    colorPrimary: "#171717",
    colorText: "#171717",
    colorTextSecondary: "#666666",
    colorTextPlaceholder: "#8a8a8a",
    colorDanger: "#b3261e",
    colorBackground: "#ffffff",
    fontSizeBase: "16px",
    borderRadius: "4px",
    spacingUnit: "4px",
  },
};

/* ----------------------------------------------------------------- pieces */

/**
 * One cell of an address group.
 *
 * On the Garden Buddy skin it is a bare input inside a cell that owns the
 * hairline between it and its neighbour, with the label sitting on top of the
 * text until there is something to read — floated by CSS alone, off
 * `:placeholder-shown` and `:focus`, so there is no JavaScript between a
 * person and the box they are typing in. The kneeler skin has no such rules,
 * so it renders its own labelled box instead.
 */
function Cell({
  cn,
  name,
  label,
  error,
  onValue,
  onTouch,
  span,
  children,
  ...input
}: {
  cn: CN;
  name: string;
  label: string;
  error?: string;
  onValue: (field: string, value: string) => void;
  onTouch: (field: string) => void;
  /** how many columns of its row this cell takes, when the row has more than one */
  span?: number;
  children?: React.ReactNode;
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, "onChange" | "onBlur" | "name">) {
  const describedBy = error ? `${name}-error` : undefined;

  if (!cn.floating) {
    return (
      <label className={cn.field}>
        <span className={cn.label}>{label}</span>
        <input
          {...input}
          className={cn.input}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          onChange={(event) => onValue(name, event.currentTarget.value)}
          onBlur={() => onTouch(name)}
        />
        {error ? (
          <span className={cn.err} style={cn.errStyle} id={describedBy} role="alert">
            {error}
          </span>
        ) : null}
        {children}
      </label>
    );
  }

  return (
    <div
      className="gb-sf__cell"
      data-err={error ? "1" : undefined}
      style={span && span > 1 ? { gridColumn: `span ${span}` } : undefined}
    >
      <input
        {...input}
        id={`f-${name}`}
        className="gb-sf__in"
        name={name}
        placeholder=" "
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy}
        onChange={(event) => onValue(name, event.currentTarget.value)}
        onBlur={() => onTouch(name)}
      />
      <label className="gb-sf__lbl" htmlFor={`f-${name}`}>
        {label}
      </label>
      {children}
    </div>
  );
}

/** The same cell, holding a select. A select always has a value, so its label
    is floated from the start rather than waiting on `:placeholder-shown`. */
function SelectCell({
  cn,
  name,
  label,
  value,
  error,
  onValue,
  onTouch,
  options,
  placeholder,
  autoComplete,
}: {
  cn: CN;
  name: string;
  label: string;
  value: string;
  error?: string;
  onValue: (field: string, value: string) => void;
  onTouch: (field: string) => void;
  options: [string, string][];
  placeholder?: string;
  autoComplete?: string;
}) {
  const select = (
    <select
      id={`f-${name}`}
      className={cn.floating ? "gb-sf__in gb-sf__in--sel" : cn.input}
      name={name}
      value={value}
      autoComplete={autoComplete}
      aria-invalid={error ? true : undefined}
      onChange={(event) => {
        onValue(name, event.currentTarget.value);
        onTouch(name);
      }}
      onBlur={() => onTouch(name)}
    >
      {placeholder !== undefined ? <option value="">{placeholder}</option> : null}
      {options.map(([code, text]) => (
        <option key={code} value={code}>
          {text}
        </option>
      ))}
    </select>
  );

  if (!cn.floating) {
    return (
      <label className={cn.field}>
        <span className={cn.label}>{label}</span>
        {select}
      </label>
    );
  }

  return (
    <div className="gb-sf__cell" data-err={error ? "1" : undefined}>
      {select}
      <label className="gb-sf__lbl gb-sf__lbl--up" htmlFor={`f-${name}`}>
        {label}
      </label>
    </div>
  );
}

/** The bordered group the cells sit inside — one border, shared hairlines.
    The kneeler skin has no rule for it, so it is not drawn there. */
function Group({ cn, children }: { cn: CN; children: React.ReactNode }) {
  if (!cn.floating) return <>{children}</>;
  return <div className="gb-sf__group">{children}</div>;
}

/** A row inside the group: one, two or three cells divided by hairlines. */
function Row({ cn, cols, children }: { cn: CN; cols: 1 | 2 | 3; children: React.ReactNode }) {
  if (!cn.floating) {
    if (cols === 1) return <>{children}</>;
    return (
      <div className={cn.row} style={cn.rowStyle}>
        {children}
      </div>
    );
  }
  return <div className={`gb-sf__row gb-sf__row--${cols}`}>{children}</div>;
}

/** The messages for a group, under it, in the order the boxes are in. */
function GroupErrors({ cn, errors }: { cn: CN; errors: (string | undefined)[] }) {
  const shown = errors.filter(Boolean) as string[];
  if (!cn.floating || shown.length === 0) return null;
  return (
    <ul className="gb-sf__errs" role="alert">
      {shown.map((message) => (
        <li key={message}>{message}</li>
      ))}
    </ul>
  );
}

/**
 * Contact: the one box Shopify asks for here, and the store's marketing
 * consent under it when the store has that switched on.
 */
function ContactFields({
  cn,
  shownError,
  onField,
  onBlur,
}: {
  cn: CN;
  shownError: (field: string) => string | undefined;
  onField: (field: string, value: string) => void;
  onBlur: (field: string) => void;
}) {
  const common = { cn, onValue: onField, onTouch: onBlur };
  return (
    <>
      <Group cn={cn}>
        <Row cn={cn} cols={1}>
          <Cell
            {...common}
            name="email"
            label="Email"
            type="email"
            inputMode="email"
            autoComplete="email"
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            enterKeyHint="next"
            error={shownError("email")}
          />
        </Row>
      </Group>
      <GroupErrors cn={cn} errors={[shownError("email")]} />
    </>
  );
}

/**
 * The street box, with suggestions underneath as it is typed -- the part of
 * Shopify's checkout people miss most on a plain form. Pick one and the city,
 * state and ZIP fill themselves and the map pins it, no lookup needed.
 *
 * The inputs are uncontrolled, so a pick writes the DOM boxes as well as the
 * form state; the browser's own autofill keeps working because nothing about
 * the input itself changed.
 */
type Suggestion = { address1: string; city: string; region: string; postalCode: string; country: string; lat: number; lon: number; label: string };

function AddressCell({
  cn,
  country,
  error,
  onValue,
  onTouch,
}: {
  cn: CN;
  country: string;
  error?: string;
  onValue: (field: string, value: string) => void;
  onTouch: (field: string) => void;
}) {
  const [list, setList] = useState<Suggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const timer = useRef<number | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const seq = useRef(0);

  const ask = (q: string) => {
    if (timer.current) window.clearTimeout(timer.current);
    if (q.trim().length < 4) { setList([]); setOpen(false); return; }
    timer.current = window.setTimeout(async () => {
      const n = ++seq.current;
      try {
        const res = await fetch(`/checkout/suggest?q=${encodeURIComponent(q)}&country=${encodeURIComponent(country)}`);
        const rows = (await res.json()) as Suggestion[];
        if (n !== seq.current) return;
        // Only open while they are still in the address box: an answer that
        // lands after they moved on to ZIP must not cover it.
        const still = boxRef.current?.contains(document.activeElement) ?? false;
        setList(rows); setOpen(still && rows.length > 0); setActive(-1);
      } catch { /* the box still works as a plain box */ }
    }, 220);
  };

  const pick = (sug: Suggestion) => {
    const form = boxRef.current?.closest("form");
    const put = (name: string, value: string) => {
      const el = form?.querySelector(`[name="${name}"]`) as HTMLInputElement | null;
      if (el) el.value = value;
      onValue(name, value);
    };
    put("address1", sug.address1);
    put("city", sug.city);
    put("postalCode", sug.postalCode);
    put("region", sug.region);
    onTouch("address1");
    setOpen(false); setList([]);
    // The map gets the point straight from the pick; nothing to look up.
    window.dispatchEvent(new CustomEvent("kb:pin", { detail: sug }));
    form?.querySelector<HTMLInputElement>('[name="address2"]')?.focus();
  };

  useEffect(() => {
    const away = (e: Event) => { if (!boxRef.current?.contains(e.target as Node)) setOpen(false); };
    // Closed only after focus or the tap has landed: the list sits in the
    // page, so closing it on touch-down would move the field being tapped.
    document.addEventListener("click", away);
    document.addEventListener("focusin", away);
    return () => {
      document.removeEventListener("click", away);
      document.removeEventListener("focusin", away);
    };
  }, []);

  const listId = "address1-suggest";
  return (
    <div ref={boxRef} className="gb-sug">
      <Cell
        cn={cn}
        name="address1"
        label="Address"
        autoComplete="address-line1"
        autoCapitalize="words"
        enterKeyHint="next"
        error={error}
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        onValue={(f, v) => { onValue(f, v); ask(v); }}
        onTouch={(f) => { onTouch(f); window.setTimeout(() => setOpen(false), 150); }}
        onFocus={() => { if (list.length) setOpen(true); }}
        onKeyDown={(e) => {
          if (!open) return;
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, list.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter" && active >= 0) { e.preventDefault(); pick(list[active]!); }
          else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open ? (
        <ul id={listId} className="gb-sug__list" role="listbox">
          {list.map((sug, i) => (
            <li
              key={sug.label}
              role="option"
              aria-selected={i === active}
              className={`gb-sug__item${i === active ? " is-active" : ""}`}
              onMouseDown={(e) => { e.preventDefault(); pick(sug); }}
              onMouseEnter={() => setActive(i)}
            >
              <b>{sug.address1}</b>
              <span>{[sug.city, sug.region, sug.postalCode].filter(Boolean).join(", ")}</span>
            </li>
          ))}
          {/* A way out that is not a guess: the list sits over the next
              fields, so it must be dismissible without picking an address. */}
          <li role="option" aria-selected={false} className="gb-sug__item gb-sug__close" onMouseDown={(e) => { e.preventDefault(); setOpen(false); }}>
            <span>Not listed — keep my address as typed</span>
          </li>
        </ul>
      ) : null}
    </div>
  );
}

/**
 * Delivery: country first, because it decides what the two boxes under the
 * city are called and whether the state box is a list or a plain line.
 *
 * Everything here is required except the second address line, and that is the
 * only box with "(optional)" on it. Phone is required and is not marked
 * otherwise — the label and the rule that refuses an empty one now agree.
 */
function DeliveryFields({
  cn,
  store,
  values,
  shownError,
  onField,
  onBlur,
}: {
  cn: CN;
  store: LoadedStore;
  values: Record<string, string>;
  shownError: (field: string) => string | undefined;
  onField: (field: string, value: string) => void;
  onBlur: (field: string) => void;
}) {
  const common = { cn, onValue: onField, onTouch: onBlur };
  const country = values.country || "US";
  const known = REGIONS[country];
  const regionLabel = known?.label ?? "State / Region";

  return (
    <>
      <Group cn={cn}>
        <Row cn={cn} cols={1}>
          <SelectCell
            cn={cn}
            name="country"
            label="Country/region"
            value={country}
            autoComplete="country"
            options={isReaperSkin(store.slug) ? [["US", "United States"]] : COUNTRIES}
            onValue={onField}
            onTouch={onBlur}
          />
        </Row>
        {store.slug === "mysterious-archive" && country !== "US" ? (
          // Alex 2026-11-07: international buyers are told up front that shipping is free and there is nothing to pay on arrival.
          <p className="ma-intl-note" style={{ margin: "2px 0 10px", fontSize: 13, lineHeight: 1.45, opacity: 0.85 }}>
            Free international shipping. All duties and import fees are covered by us: nothing to pay on delivery.
          </p>
        ) : null}

        <Row cn={cn} cols={2}>
          <Cell
            {...common}
            name="firstName"
            label="First name"
            autoComplete="given-name"
            autoCapitalize="words"
            enterKeyHint="next"
            error={shownError("firstName")}
          />
          <Cell
            {...common}
            name="lastName"
            label="Last name"
            autoComplete="family-name"
            autoCapitalize="words"
            enterKeyHint="next"
            error={shownError("lastName")}
          />
        </Row>

        {/* Only when the server will refuse the order without it. */}
        {store.companyMode === "required" ? (
          <Row cn={cn} cols={1}>
            <Cell {...common} name="company" label="Company" autoComplete="organization" error={shownError("company")} />
          </Row>
        ) : null}

        <Row cn={cn} cols={1}>
          <AddressCell {...common} country={country} error={shownError("address1")} />
        </Row>

        <Row cn={cn} cols={1}>
          <Cell
            {...common}
            name="address2"
            label="Apartment, suite, etc. (optional)"
            autoComplete="address-line2"
            autoCapitalize="words"
            enterKeyHint="next"
          />
        </Row>

        <Row cn={cn} cols={2}>
          <Cell
            {...common}
            name="postalCode"
            label={postalLabel(country)}
            inputMode={country === "US" ? "numeric" : undefined}
            autoComplete="postal-code"
            autoCapitalize="characters"
            enterKeyHint="next"
            error={shownError("postalCode")}
          />
          <Cell
            {...common}
            name="city"
            label="City"
            autoComplete="address-level2"
            autoCapitalize="words"
            enterKeyHint="next"
            error={shownError("city")}
          />
        </Row>

        <Row cn={cn} cols={1}>
          {known ? (
            <SelectCell
              cn={cn}
              name="region"
              label={regionLabel}
              value={values.region ?? ""}
              placeholder=""
              autoComplete="address-level1"
              options={known.options}
              error={shownError("region")}
              onValue={onField}
              onTouch={onBlur}
            />
          ) : (
            <Cell
              {...common}
              name="region"
              label={regionLabel}
              autoComplete="address-level1"
              autoCapitalize="characters"
              enterKeyHint="next"
              error={shownError("region")}
            />
          )}
        </Row>

        {store.phoneMode !== "hidden" ? (
          <Row cn={cn} cols={1}>
            <Cell
              {...common}
              name="phone"
              label={store.phoneMode === "required" ? "Phone" : "Phone (optional)"}
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              enterKeyHint="done"
              error={shownError("phone")}
            />
          </Row>
        ) : null}
      </Group>

      <GroupErrors
        cn={cn}
        errors={[
          shownError("firstName"),
          shownError("lastName"),
          shownError("company"),
          shownError("address1"),
          shownError("postalCode"),
          shownError("city"),
          shownError("region"),
          shownError("phone"),
        ]}
      />
    </>
  );
}

function Summary({
  archive = false,
  cart,
  photo,
  shipEstimate,
  cn,
  money,
  locked,
}: {
  archive?: boolean;
  cart: Awaited<ReturnType<typeof loader>>["cart"];
  photo: { src: string; alt: string } | null;
  shipEstimate: string | null;
  cn: CN;
  money: (cents: number) => string;
  /** the payment is already started for this exact amount, so the code is fixed */
  locked: boolean;
}) {
  const buddy = cn === BUDDY;
  /* Changing the order from the checkout.
     The server has taken a quantity on POST /cart from the beginning -- zero
     removes the line -- and neither the drawer nor this page ever offered it.
     Somebody who reached the checkout with something they did not want had to
     go back and could not get rid of it there either.

     Locked means the payment is already open for this exact amount, so the
     order cannot change underneath it. */
  const lineFetcher = useFetcher();
  const lineBusy = lineFetcher.state !== "idle";
  const setQty = (variantId: string, quantity: number) =>
    lineFetcher.submit(
      { variantId, quantity: String(Math.max(0, quantity)) },
      { method: "post", action: "/cart" },
    );
  return (
    <>
      <ul className={cn.lines} style={cn.linesStyle}>
        {cart.lines.map((line) => (
          <li className={cn.line} key={line.variantId}>
            {buddy ? (
              <span className="gb-co__shot">
                {/* The variant's own picture when it has one. The page photo
                    is the product being sold from the root, so a second
                    product added from the suggestions was showing the
                    kneeler. */}
                {line.imageUrl || photo ? (
                  <img
                    src={line.imageUrl ?? photo!.src}
                    alt={line.imageUrl ? line.label : photo!.alt || line.productTitle}
                    loading="lazy"
                  />
                ) : (
                  <span className="gb-ph">No photo</span>
                )}
                <span className="gb-co__qty" aria-hidden="true">
                  {line.quantity}
                </span>
              </span>
            ) : archive && line.imageUrl ? (
              // Mysterious Archive: the piece's own photograph beside its name, so the buyer sees what they are paying for.
              <span style={{ flex: "0 0 72px", width: 72, height: 90, marginRight: 14, background: "#fff", border: "1px solid #e6e6e6", display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
                <img src={line.imageUrl} alt={line.productTitle} loading="lazy" style={{ maxWidth: "100%", maxHeight: "100%", objectFit: "contain" }} />
              </span>
            ) : null}
            <span className={buddy ? "gb-co__line-body" : undefined} style={buddy ? undefined : { flex: 1 }}>
              <strong className={buddy ? "gb-co__line-name" : undefined} style={buddy ? undefined : { display: "block" }}>
                {archive ? line.productTitle : line.label}
              </strong>
              <span className={buddy ? "gb-co__line-sub" : "gk-quiet"}>
                {line.sublabel ? `${line.sublabel} · ` : ""}
                {line.quantity} × {archive && line.compareAtCents != null && line.compareAtCents > line.unitPriceCents ? <><s>{money(line.compareAtCents)}</s>{" "}</> : null}{money(line.unitPriceCents)}
              </span>
            </span>
            <span className={buddy ? "gb-co__line-total" : undefined} style={buddy ? undefined : { fontWeight: 700 }}>
              {money(line.lineTotalCents)}
              {!locked ? (
                <span className="gb-co__line-edit">
                  <button
                    type="button"
                    onClick={() => setQty(line.variantId, line.quantity - 1)}
                    disabled={lineBusy}
                    aria-label={line.quantity > 1 ? `One fewer ${line.label}` : `Remove ${line.label}`}
                  >&minus;</button>
                  <button
                    type="button"
                    onClick={() => setQty(line.variantId, line.quantity + 1)}
                    disabled={lineBusy || line.quantity >= 20}
                    aria-label={`One more ${line.label}`}
                  >+</button>
                  <button
                    type="button"
                    className="gb-co__line-x"
                    onClick={() => setQty(line.variantId, 0)}
                    disabled={lineBusy}
                  >Remove</button>
                </span>
              ) : null}
            </span>
          </li>
        ))}
      </ul>

      {buddy ? <ProtectionRow cart={cart} money={money} locked={locked} /> : null}

      <DiscountBox cn={cn} applied={cart.discount} reason={cart.discountReason} locked={locked} />

      <div className={buddy ? "gb-co__totals" : undefined} style={buddy ? undefined : { marginTop: 12 }}>
        <div className={cn.tot}>
          <span>Subtotal</span>
          <b>{money(cart.subtotalCents)}</b>
        </div>

        {cart.discount ? (
          <div className={cn.tot}>
            <span>
              {cart.discount.code} · {cart.discount.label}
            </span>
            <b>−{money(cart.discount.amountCents).replace(/[.,]00\b/, "")}</b>
          </div>
        ) : null}

        <div className={`${cn.tot}${buddy && cart.shippingCents - cart.priorityCents === 0 ? " gb-co__tot--free" : ""}`}>
          <span>
            Shipping
            {shipEstimate ? <span className={buddy ? "gb-co__line-sub" : "gk-quiet"}> · {shipEstimate}</span> : null}
          </span>
          <b>{cart.shippingCents - cart.priorityCents > 0 ? money(cart.shippingCents - cart.priorityCents) : "Free"}</b>
        </div>

        {cart.priorityCents > 0 ? (
          <div className={cn.tot}>
            <span>Ultra express</span>
            <b>{money(cart.priorityCents)}</b>
          </div>
        ) : null}

        {cart.protectionCents > 0 ? (
          <div className={cn.tot}>
            <span>Package protection</span>
            <b>{money(cart.protectionCents)}</b>
          </div>
        ) : null}

        {cart.taxCents > 0 ? (
          <div className={cn.tot}>
            <span>Tax</span>
            <b>{money(cart.taxCents)}</b>
          </div>
        ) : null}

        <div className={cn.grand} style={cn.grandStyle}>
          <span>Total</span>
          <b>
            {buddy ? <span className="gb-co__grand-cc">{cart.currency}</span> : null}
            {money(cart.totalCents)}
          </b>
        </div>
      </div>
    </>
  );
}

/**
 * Package protection.
 *
 * The store decides whether it is sold at all and what it costs; this row
 * only records the customer's choice, and it starts off. When the store has
 * no price set the row does not render — there is nothing honest to charge
 * for. The figure beside it is the server's own, read back off the priced
 * cart, and ticking the box reloads the page so the total, the intent and the
 * order all move together.
 */
function ProtectionRow({
  cart,
  money,
  locked,
}: {
  cart: Awaited<ReturnType<typeof loader>>["cart"];
  money: (cents: number) => string;
  locked: boolean;
}) {
  const fetcher = useFetcher<ActionReply>();
  const busy = fetcher.state !== "idle";
  if (cart.protectionOfferCents == null || !cart.protectionCopy) return null;

  if (locked) {
    return cart.protectionChosen ? (
      <p className="gb-co__note">Package protection is included in this payment.</p>
    ) : null;
  }

  return (
    <fetcher.Form method="post" className="gb-co__prot">
      <input type="hidden" name="intent" value="protection" />
      {/* The summary is drawn twice — pinned on a desk, folded on a phone — so
          the box carries its label in aria rather than in an id that would
          then exist twice on the page. */}
      <label className="gb-co__prot-row" data-busy={busy ? "1" : undefined}>
        <input
          type="checkbox"
          name="wanted"
          aria-label="Add package protection"
          checked={cart.protectionChosen}
          disabled={busy}
          onChange={(event) => {
            const body = new FormData();
            body.set("intent", "protection");
            body.set("wanted", event.currentTarget.checked ? "on" : "");
            fetcher.submit(body, { method: "post" });
          }}
        />
        <span className="gb-co__prot-body">
          <span className="gb-co__prot-title">Package protection</span>
          <span className="gb-co__prot-copy">{cart.protectionCopy}</span>
        </span>
        <span className="gb-co__prot-price">{money(cart.protectionOfferCents)}</span>
      </label>
    </fetcher.Form>
  );
}

/**
 * Ultra express.
 *
 * Mirrors package protection: the store sets whether it is offered and what
 * it costs, the row only records the choice and starts off, and it does not
 * render when the store has no price. The figure beside it is the server's.
 */
function PriorityRow({
  cart,
  money,
  locked,
}: {
  cart: Awaited<ReturnType<typeof loader>>["cart"];
  money: (cents: number) => string;
  locked: boolean;
}) {
  const fetcher = useFetcher<ActionReply>();
  const busy = fetcher.state !== "idle";
  if (cart.priorityOfferCents == null || !cart.priorityCopy) return null;

  if (locked) {
    return cart.priorityChosen ? (
      <p className="gb-co__note">Ultra express is included in this payment.</p>
    ) : null;
  }

  return (
    <fetcher.Form method="post" className="gb-co__pri-wrap">
      <input type="hidden" name="intent" value="priority" />
      <label className="gb-co__pri" data-on={cart.priorityChosen ? "1" : undefined} data-busy={busy ? "1" : undefined}>
        <input
          type="checkbox"
          name="wanted"
          className="gb-co__pri-box"
          aria-label="Add priority shipping"
          checked={cart.priorityChosen}
          disabled={busy}
          onChange={(event) => {
            const body = new FormData();
            body.set("intent", "priority");
            body.set("wanted", event.currentTarget.checked ? "on" : "");
            fetcher.submit(body, { method: "post" });
          }}
        />
        <span className="gb-co__pri-tag" aria-hidden="true">Priority</span>
        <span className="gb-co__pri-fx" aria-hidden="true">
          <i className="gb-co__pri-line gb-co__pri-line--a" />
          <i className="gb-co__pri-line gb-co__pri-line--b" />
          <i className="gb-co__pri-line gb-co__pri-line--c" />
          <svg className="gb-co__pri-pkg" viewBox="0 0 40 40" width="34" height="34">
            <path d="M20 4 35 11.5v17L20 36 5 28.5v-17z" fill="#F5821F" />
            <path d="M20 4 35 11.5 20 19 5 11.5z" fill="#FFB36B" />
            <path d="M20 19v17" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" opacity=".85" />
            <path d="m12.5 7.8 14.8 7.4" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" opacity=".85" />
          </svg>
        </span>
        <span className="gb-co__pri-body">
          <span className="gb-co__pri-title">Ultra express</span>
          <span className="gb-co__pri-copy">{cart.priorityCopy}</span>
        </span>
        <span className="gb-co__pri-side">
          <span className="gb-co__pri-price">{money(cart.priorityOfferCents)}</span>
          <span className="gb-co__pri-tick" aria-hidden="true">
            <svg viewBox="0 0 16 16" width="14" height="14"><path d="m3.5 8.5 3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
          </span>
        </span>
      </label>
    </fetcher.Form>
  );
}

/**
 * "Just one more thing" — the bundles this cart does not already hold.
 *
 * Every row is a real variant of a live product with stock on it, and every
 * figure is that row's own. Adding posts the variant id and nothing else: the
 * server checks it again, puts it on the cart, and the loader re-prices —
 * which is what moves the PaymentIntent's amount. Nothing to offer, no block.
 */
function Upsell({
  items,
  photo,
  money,
}: {
  items: Awaited<ReturnType<typeof loader>>["upsells"];
  photo: { src: string; alt: string } | null;
  money: (cents: number) => string;
}) {
  const fetcher = useFetcher<ActionReply>();
  const busy = fetcher.state !== "idle";
  const adding = busy ? String(fetcher.formData?.get("variantId") ?? "") : "";
  if (!items.length) return null;

  return (
    <section className="gb-co__up" aria-label="Add to your order">
      <h2 className="gb-co__up-h">Just one more thing</h2>
      <p className="gb-co__up-sub">Goes in the same parcel. Shipping does not change.</p>
      <ul className="gb-co__up-list">
        {items.map((item) => {
          // Only a real compare-at earns a badge, and the number is worked out
          // from the two prices rather than written anywhere.
          /* What it saves, in dollars.
             This was a percentage -- "−25%" on the badge -- and this shop
             writes money off in dollars, never in percent. It is also the
             bigger-sounding number on anything over forty dollars, which is
             most of what is here. Whole dollars: nobody says "$48.01 off". */
          const offCents =
            item.compareAtCents && item.compareAtCents > item.priceCents
              ? item.compareAtCents - item.priceCents
              : 0;
          const off = offCents;
          const shot = item.imageUrl ?? photo?.src ?? null;
          return (
            <li className={`gb-co__up-item${off > 0 ? " gb-co__up-item--deal" : ""}`} key={item.id}>
              <span className="gb-co__up-shot">
                {shot ? (
                  <img src={shot} alt={item.imageUrl ? item.label : photo?.alt || item.productTitle} loading="lazy" />
                ) : (
                  <span className="gb-ph">No photo</span>
                )}
                {off > 0 ? <span className="gb-co__up-flag">{money(Math.round(off / 100) * 100)} off</span> : null}
              </span>
              <span className="gb-co__up-body">
                <span className="gb-co__up-name">{item.label}</span>
                <span className="gb-co__up-price">
                  <b>{money(item.priceCents)}</b>
                  {off > 0 ? <s>{money(item.compareAtCents!)}</s> : null}
                </span>
                {/* Half price or better is the whole reason to look twice, so
                    it is said in words as well as in the badge. */}
                {off > 0 ? (
                  <span className="gb-co__up-deal">
                    Save {money(item.compareAtCents! - item.priceCents)} — only with this order
                  </span>
                ) : item.sublabel ? (
                  <span className="gb-co__up-note">{item.sublabel}</span>
                ) : null}
              </span>
              <button
                type="button"
                className="gb-co__up-add"
                disabled={busy}
                aria-label={`Add ${item.label} to your order`}
                onClick={() => {
                  const body = new FormData();
                  body.set("intent", "upsell");
                  body.set("variantId", item.id);
                  fetcher.submit(body, { method: "post" });
                }}
              >
                {adding === item.id ? "Adding…" : "+ Add"}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/* ------------------------------------------------------------- scratch card
 * "Try your luck" — a foil panel the customer rubs off with a finger or the
 * mouse, under which is the discount the server already drew.
 *
 * Why it is built this way: the prize is requested from the server the moment
 * the card is first touched, and it is written down there before a single
 * pixel of foil is removed. The page cannot influence it, and a refresh gets
 * the same card back. The odds are printed under the card because a prize
 * promotion that hides its odds is the kind that gets an account closed.
 */
/**
 * The sound of the card.
 *
 * Made in the browser rather than downloaded: a checkout that has to fetch
 * two audio files before it can feel good is a checkout that got slower for a
 * nice-to-have. The scratch is filtered noise, shaped to the movement; the
 * win is two soft bell notes a fifth apart, which is the interval that reads
 * as "good news" in every phone in the world.
 *
 * Browsers refuse to make sound until the person has touched the page, which
 * here they have — they are scratching it.
 */
function useScratchSound() {
  const ctxRef = useRef<AudioContext | null>(null);

  /**
   * iOS will not make a sound until a real finger has caused one.
   *
   * Safari starts every AudioContext suspended and only lets it out inside a
   * touch handler — and even then, only after something has actually been
   * played through it. So the first touch creates the context, resumes it,
   * and pushes one silent sample through: the standard unlock, without which
   * every later sound is silently dropped on an iPhone.
   *
   * The one thing no page can beat is the hardware ring/silent switch. With
   * that flipped to silent, iOS mutes web audio outright.
   */
  const unlocked = useRef(false);
  const context = () => {
    if (!ctxRef.current) {
      const Ctor = (window as any).AudioContext ?? (window as any).webkitAudioContext;
      if (!Ctor) return null;
      ctxRef.current = new Ctor();
    }
    const audio = ctxRef.current;
    if (!audio) return null;
    if (audio.state === "suspended") void audio.resume();
    if (!unlocked.current) {
      unlocked.current = true;
      try {
        const buffer = audio.createBuffer(1, 1, audio.sampleRate);
        const source = audio.createBufferSource();
        source.buffer = buffer;
        source.connect(audio.destination);
        source.start(0);
      } catch {
        /* if the unlock fails there is nothing else to try */
      }
    }
    return audio;
  };

  /** Called from the very first touch, before anything wants to be heard. */
  const prime = useCallback(() => {
    context();
  }, []);

  /**
   * One continuous rasp, not a burst per movement.
   *
   * The first version fired a short noise hit on every pointer event, which
   * at thirty events a second is a machine gun — his words, and he was right.
   * This is a single looping noise source, opened by a low-pass filter while
   * the finger is moving and closed the moment it stops, which is what
   * rubbing a card actually sounds like.
   */
  const loopRef = useRef<{ gain: GainNode; stop: () => void } | null>(null);
  const quietAt = useRef(0);

  const scratch = useCallback((speed = 1) => {
    try {
      const audio = context();
      if (!audio) return;

      if (!loopRef.current) {
        const seconds = 2;
        const buffer = audio.createBuffer(1, audio.sampleRate * seconds, audio.sampleRate);
        const data = buffer.getChannelData(0);
        // Brownish noise: each sample leans on the last, so it is a rustle
        // rather than a hiss.
        let previous = 0;
        for (let i = 0; i < data.length; i++) {
          const white = Math.random() * 2 - 1;
          previous = (previous + 0.035 * white) / 1.035;
          data[i] = previous * 3.2;
        }
        const source = audio.createBufferSource();
        source.buffer = buffer;
        source.loop = true;
        // Shaped like a fingernail on a foil card rather than a rumble:
        // everything below 700Hz cut away, a resonant lift where the rasp
        // actually lives, and the very top rolled off so it is not hissy.
        const high = audio.createBiquadFilter();
        high.type = "highpass";
        high.frequency.value = 700;
        const peak = audio.createBiquadFilter();
        peak.type = "peaking";
        peak.frequency.value = 2600;
        peak.Q.value = 0.9;
        peak.gain.value = 7;
        const low = audio.createBiquadFilter();
        low.type = "lowpass";
        low.frequency.value = 7000;
        const gain = audio.createGain();
        gain.gain.value = 0;
        source.connect(high).connect(peak).connect(low).connect(gain).connect(audio.destination);
        source.start();
        loopRef.current = { gain, stop: () => source.stop() };
      }

      const { gain } = loopRef.current;
      const now = audio.currentTime;
      gain.gain.cancelScheduledValues(now);
      const level = Math.min(0.13, 0.035 + speed * 0.05);
      gain.gain.setTargetAtTime(level, now, 0.02);

      // Fade out shortly after the last movement.
      window.clearTimeout(quietAt.current);
      quietAt.current = window.setTimeout(() => {
        try {
          const at = audio.currentTime;
          gain.gain.cancelScheduledValues(at);
          gain.gain.setTargetAtTime(0, at, 0.05);
        } catch {
          /* nothing to do */
        }
      }, 110);
    } catch {
      /* sound is never worth an error */
    }
  }, []);

  useEffect(
    () => () => {
      window.clearTimeout(quietAt.current);
      try {
        loopRef.current?.stop();
      } catch {
        /* already gone */
      }
    },
    [],
  );

  /** Two bell notes: the reveal. */
  const win = useCallback(() => {
    try {
      const audio = context();
      if (!audio) return;
      const at = audio.currentTime;
      [
        [880, 0],
        [1318.5, 0.11],
      ].forEach(([frequency, delay]) => {
        const osc = audio.createOscillator();
        const gain = audio.createGain();
        osc.type = "sine";
        osc.frequency.value = frequency!;
        gain.gain.setValueAtTime(0.0001, at + delay!);
        gain.gain.exponentialRampToValueAtTime(0.16, at + delay! + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, at + delay! + 0.55);
        osc.connect(gain).connect(audio.destination);
        osc.start(at + delay!);
        osc.stop(at + delay! + 0.6);
      });
    } catch {
      /* sound is never worth an error */
    }
  }, []);

  return { scratch, win, prime };
}

/* ------------------------------------------------------------ map card */

/**
 * The address, on a map, with a pin -- the card at the top of a delivery
 * app's checkout. It does one job: the customer sees that the shop knows
 * where their house is. That is worth more than any trust badge.
 *
 * Leaflet is loaded only in the browser and only once an address is worth
 * looking up. The tiles are the Apple-looking ones; the geocoding goes
 * through this shop's own Worker, so nothing about the customer leaves for a
 * third party from the browser.
 */
function MapCard({ values }: { values: Record<string, string> }) {
  const boxRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<PinMap | null>(null);
  const [point, setPoint] = useState<{ lat: number; lon: number; label: string; approx?: boolean } | null>(null);
  const [state, setState] = useState<"idle" | "looking" | "found" | "none">("idle");
  const timer = useRef<number | null>(null);

  const line = [values.address1, values.city, values.region, values.postalCode, values.country || "US"]
    .map((v) => (v ?? "").trim())
    .filter(Boolean)
    .join(", ");
  const enough = Boolean((values.address1 ?? "").trim() && ((values.city ?? "").trim() || (values.postalCode ?? "").trim()));

  // A suggestion picked in the address box carries its own point.
  const pinnedFor = useRef<string | null>(null);
  useEffect(() => {
    const onPin = (e: Event) => {
      const d = (e as CustomEvent<{ lat: number; lon: number; label: string; address1: string; city: string; region: string; postalCode: string; country: string }>).detail;
      pinnedFor.current = [d.address1, d.city, d.region, d.postalCode, d.country || "US"].map((v) => (v ?? "").trim()).filter(Boolean).join(", ");
      if (timer.current) window.clearTimeout(timer.current);
      setPoint({ lat: d.lat, lon: d.lon, label: d.label });
      setState("found");
    };
    window.addEventListener("kb:pin", onPin);
    return () => window.removeEventListener("kb:pin", onPin);
  }, []);

  useEffect(() => {
    if (!enough) { setState("idle"); return; }
    if (pinnedFor.current === line) return;
    if (timer.current) window.clearTimeout(timer.current);
    setState("looking");
    timer.current = window.setTimeout(async () => {
      try {
        const res = await fetch(`/checkout/geocode?q=${encodeURIComponent(line)}`);
        const p = (await res.json()) as { lat: number; lon: number; label: string; approx?: boolean } | null;
        if (p) { setPoint(p); setState("found"); }
        else { setState("none"); setPoint(null); mapRef.current?.destroy(); mapRef.current = null; }
      } catch { setState("none"); setPoint(null); mapRef.current?.destroy(); mapRef.current = null; }
    }, 700);
    return () => { if (timer.current) window.clearTimeout(timer.current); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [line, enough]);

  useEffect(() => {
    if (!point || !boxRef.current) return;
    let alive = true;
    (async () => {
      if (mapRef.current) { mapRef.current.setPoint(point.lat, point.lon, 16); return; }
      const { mountPinMap } = await import("~/lib/map.client");
      if (!alive || !boxRef.current || mapRef.current) return;
      mapRef.current = await mountPinMap(boxRef.current, point.lat, point.lon, { draggable: true, zoom: 16 });
    })();
    return () => { alive = false; };
  }, [point]);
  useEffect(() => () => { mapRef.current?.destroy(); mapRef.current = null; }, []);

  if (!enough) return null;
  // No blank canvas: until there is a pin, the card is just its one line.
  const blank = !point;
  return (
    <div className={`gb-map${blank ? " gb-map--blank" : ""}`}>
      <link rel="stylesheet" href={mapCssHref} precedence="high" />
      <div ref={boxRef} className="gb-map__canvas" aria-hidden="true" />
      <div className="gb-map__foot">
        <span className="gb-map__addr">
          {state === "looking" ? "Finding it on the map…" : state === "none" ? "We couldn't place that address yet — check the street and city." : values.address1}
        </span>
        {state === "found" ? <span className="gb-map__hint">{point?.approx ? "Roughly placed — drag the pin to your door" : "Drag the pin to adjust"}</span> : null}
      </div>
    </div>
  );
}

/* ---------------------------------------------------------- the claim */

/**
 * "Claim an extra $5 off." A pop-up, once per cart, one button.
 *
 * It waits a beat so it is not the first thing on the page, it never comes
 * back once it has been answered either way, and it is applied for the
 * customer on the tap: no code to copy, nothing to type. The amount is what
 * the server says it minted -- this component only shows it.
 */
const SHOW_CLAIM_POPUP = false;

function ClaimPopup({ money: moneyRaw, applied }: { money: (cents: number) => string; applied: string | null }) {
  // "$5 off", never "$5.00 off" -- the shop's rule for every discount it shows.
  const money = (cents: number) => moneyRaw(cents).replace(/[.,]00\b/, "");
  const fetcher = useFetcher<ActionReply>();
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState<{ amountCents: number; extraCents: number } | null>(null);
  const KEY = "reaper-claim";

  useEffect(() => {
    try {
      const seen = window.localStorage.getItem(KEY);
      if (seen) return;
    } catch { /* private mode: it can show once per load, which is fine */ }
    const t = window.setTimeout(() => setOpen(true), 2200);
    return () => window.clearTimeout(t);
  }, []);

  useEffect(() => {
    const d = fetcher.data;
    if (d && "claim" in d && d.claim) {
      setDone({ amountCents: d.claim.amountCents, extraCents: d.claim.extraCents });
      try { window.localStorage.setItem(KEY, "claimed"); } catch { /* fine */ }
      const t = window.setTimeout(() => setOpen(false), 1800);
      return () => window.clearTimeout(t);
    }
  }, [fetcher.data]);

  const dismiss = () => {
    setOpen(false);
    try { window.localStorage.setItem(KEY, "dismissed"); } catch { /* fine */ }
  };

  if (!open) return null;
  const busy = fetcher.state !== "idle";
  return (
    <div className="gb-claim" role="dialog" aria-modal="true" aria-labelledby="gb-claim-h">
      <div className="gb-claim__veil" onClick={busy ? undefined : dismiss} />
      <div className="gb-claim__card">
        <button type="button" className="gb-claim__x" aria-label="No thanks" onClick={dismiss} disabled={busy}>×</button>
        <div className="gb-claim__mark" aria-hidden="true">
          <svg viewBox="0 0 64 64" width="56" height="56">
            <path d="M32 6c-4 0-6 3-6 6 0 0-14 2-14 20 0 16 10 26 20 26s20-10 20-26c0-18-14-20-14-20 0-3-2-6-6-6z" fill="#F5821F"/>
            <path d="M22 30l6 6-6 6M42 30l-6 6 6 6M22 48c6-4 14-4 20 0" fill="none" stroke="#0B0B0C" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </div>
        {done ? (
          <>
            <h2 id="gb-claim-h" className="gb-claim__h">{money(done.extraCents)} off, on the house.</h2>
            <p className="gb-claim__p">Applied to this order — {money(done.amountCents)} off in total. Nothing to type.</p>
          </>
        ) : (
          <>
            <p className="gb-claim__kicker">Before you pay</p>
            <h2 id="gb-claim-h" className="gb-claim__h">Claim an extra {money(CLAIM_EXTRA_CENTS)} off.</h2>
            <p className="gb-claim__p">
              {applied ? "On top of the discount already on this order." : "Applied straight to this order."} One tap, once.
            </p>
            <fetcher.Form method="post">
              <input type="hidden" name="intent" value="claim" />
              <button type="submit" className="gb-claim__btn" disabled={busy}>
                {busy ? "Claiming…" : `Claim ${money(CLAIM_EXTRA_CENTS)} off`}
              </button>
            </fetcher.Form>
            <button type="button" className="gb-claim__no" onClick={dismiss} disabled={busy}>No thanks</button>
          </>
        )}
      </div>
    </div>
  );
}

/**
 * "Extra $5 off" as a ticket under the express buttons. One tap claims it:
 * the server mints a code worth whatever the order already had plus $5 and
 * puts it on the cart, the totals re-read, and the ticket is stamped
 * CLAIMED. A cart already holding a claimed code shows the stamp straight
 * away, so a refresh never offers it twice.
 */
function ClaimCard({ money: moneyRaw, applied }: { money: (cents: number) => string; applied: string | null }) {
  const money = (cents: number) => moneyRaw(cents).replace(/[.,]00\b/, "");
  const fetcher = useFetcher<ActionReply>();
  const busy = fetcher.state !== "idle";
  const justClaimed = Boolean(fetcher.data && "claim" in fetcher.data && fetcher.data.claim);
  const claimed = justClaimed || Boolean(applied && /^(EXTRA|OCT(OBER)?31)/i.test(applied));
  return (
    <div className={`gb-oct${claimed ? " is-claimed" : ""}${justClaimed ? " is-new" : ""}`} aria-live="polite">
      <div className="gb-oct__date" aria-hidden="true">
        <span>OCT</span>
        <b>31</b>
      </div>
      <div className="gb-oct__txt">
        <b className="gb-oct__h">OCTOBER 31</b>
        {claimed ? (
          <span className="gb-oct__p">Claimed. {money(CLAIM_EXTRA_CENTS)} off is on this order.</span>
        ) : (
          <span className="gb-oct__p">{money(CLAIM_EXTRA_CENTS)} off your whole order. One tap.</span>
        )}
      </div>
      <div className="gb-oct__amt">
        <b>{money(CLAIM_EXTRA_CENTS)}</b>
        <span>OFF</span>
      </div>
      {claimed ? (
        <span className="gb-oct__stamp" aria-hidden="true">CLAIMED</span>
      ) : (
        <fetcher.Form method="post" className="gb-oct__f">
          <input type="hidden" name="intent" value="claim" />
          <button type="submit" className="gb-oct__btn" disabled={busy}>{busy ? "…" : `Claim ${money(CLAIM_EXTRA_CENTS)} off`}</button>
        </fetcher.Form>
      )}
    </div>
  );
}

function ScratchCard({
  odds,
  applied,
  locked,
  logoUrl,
}: {
  odds: { percent: number; weight: number }[];
  applied: string | null;
  locked: boolean;
  logoUrl: string | null;
}) {
  const fetcher = useFetcher<ActionReply>();
  const apply = useFetcher<ActionReply>();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [prize, setPrize] = useState<{ percent: number; code: string } | null>(null);
  const [revealed, setRevealed] = useState(false);
  /** scratched past halfway — the reveal waits for the server's answer */
  const [scratchedThrough, setScratchedThrough] = useState(false);
  const [touched, setTouched] = useState(false);
  const [showOdds, setShowOdds] = useState(false);
  const cleared = useRef(false);
  const sound = useScratchSound();
  /** set the instant a finger lands, so the sheen stops before it can paint
      over the first scratch — state lands a render too late for that. */
  const touchedRef = useRef(false);
  const lastPoint = useRef<{ x: number; y: number; t: number } | null>(null);

  const data = fetcher.data;
  useEffect(() => {
    if (data && "scratch" in data && data.scratch) setPrize(data.scratch);
  }, [data]);

  /* Both halves have to be true: scratched off, and an answer in hand. */
  useEffect(() => {
    if (scratchedThrough && prize && !revealed) {
      setRevealed(true);
      sound.win();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scratchedThrough, prize]);

  /**
   * The card costs nothing until it is touched. It used to ask the server for
   * a prize the moment the page loaded — one more request competing with the
   * payment on the page where speed is money, and the reason it could sit on
   * "Preparing your card…". Now the foil is painted immediately and the draw
   * is requested by the first scratch.
   */
  const asked = useRef(false);
  const askForPrize = () => {
    if (asked.current || locked || applied) return;
    asked.current = true;
    fetcher.submit({ intent: "scratch" }, { method: "post" });
  };

  /**
   * The foil.
   *
   * Painted once, in device pixels, and then left alone. The first version
   * animated a sheen across it on every frame, which fought the scratching:
   * each frame repainted the foil over what had just been rubbed away. That
   * is why it would not scratch. The shine is part of the painting now, not
   * a loop.
   */
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || revealed) return;
    let stopped = false;

    const paint = (mark: HTMLImageElement | null) => {
      if (stopped || cleared.current || touchedRef.current) return;
      const rect = canvas.getBoundingClientRect();
      if (rect.width === 0) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.round(rect.width * ratio));
      canvas.height = Math.max(1, Math.round(rect.height * ratio));
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      const w = canvas.width;
      const h = canvas.height;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = "source-over";

      const metal = ctx.createLinearGradient(0, 0, w, h);
      metal.addColorStop(0, "#3B2A1B");
      metal.addColorStop(0.45, "#57402B");
      metal.addColorStop(0.52, "#7A5C3C");
      metal.addColorStop(0.6, "#57402B");
      metal.addColorStop(1, "#2A1D11");
      ctx.fillStyle = metal;
      ctx.fillRect(0, 0, w, h);

      // The store's own mark, big and in its own colours — this is the front
      // of the card, so it should look like the brand, not like a watermark.
      if (mark && mark.naturalWidth) {
        const height = 30 * ratio;
        const width = (mark.naturalWidth / mark.naturalHeight) * height;
        ctx.globalAlpha = 0.55;
        let row = 0;
        for (let y = 8 * ratio; y < h; y += height + 16 * ratio) {
          for (let x = -width; x < w; x += width + 18 * ratio) {
            ctx.drawImage(mark, x + (row % 2) * ((width + 18 * ratio) / 2), y, width, height);
          }
          row++;
        }
        ctx.globalAlpha = 1;
      }

      // one fixed gold sheen across the corner
      const sheen = ctx.createLinearGradient(0, h, w, 0);
      sheen.addColorStop(0, "rgba(255, 199, 44, 0)");
      sheen.addColorStop(0.46, "rgba(255, 226, 150, .30)");
      sheen.addColorStop(0.54, "rgba(255, 199, 44, .18)");
      sheen.addColorStop(1, "rgba(255, 199, 44, 0)");
      ctx.fillStyle = sheen;
      ctx.fillRect(0, 0, w, h);

      ctx.globalCompositeOperation = "destination-out";
    };

    if (logoUrl) {
      const mark = new Image();
      mark.crossOrigin = "anonymous";
      mark.onload = () => paint(mark);
      mark.onerror = () => paint(null);
      mark.src = logoUrl;
      if (mark.complete) paint(mark);
    } else {
      paint(null);
    }

    const onResize = () => paint(null);
    window.addEventListener("resize", onResize);
    return () => {
      stopped = true;
      window.removeEventListener("resize", onResize);
    };
  }, [revealed, logoUrl]);

  /** How much has been rubbed off — it opens at just over half. */
  const measure = useCallback(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || cleared.current) return;
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    let clear = 0;
    let seen = 0;
    for (let i = 3; i < pixels.length; i += 4 * 16) {
      seen++;
      if (pixels[i]! < 32) clear++;
    }
    if (seen && clear / seen > 0.38) {
      cleared.current = true;
      setScratchedThrough(true);
    }
  }, []);

  /**
   * A tap scratches the card by itself.
   *
   * Rubbing with a finger still works, but a single tap is what most people
   * do — and on a phone it is also the one gesture inside which the browser
   * lets sound start. So the first touch kicks off a sweep across the foil
   * over about a second, rasping as it goes, and reveals at the end.
   */
  const autoRef = useRef(false);
  const autoScratch = () => {
    if (autoRef.current || cleared.current) return;
    autoRef.current = true;
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    const ratio = canvas.width / Math.max(1, canvas.getBoundingClientRect().width);
    const started = performance.now();
    const duration = 1100;
    const rows = 4;
    const step = (now: number) => {
      const t = Math.min(1, (now - started) / duration);
      // a serpentine: back and forth across the card, top to bottom
      const p = t * rows;
      const row = Math.floor(p);
      const along = p - row;
      const x = (row % 2 === 0 ? along : 1 - along) * w;
      const y = ((row + 0.5) / rows) * h;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = "destination-out";
      ctx.beginPath();
      ctx.arc(x, y, (h / rows) * 0.62 + 6 * ratio, 0, Math.PI * 2);
      ctx.fill();
      sound.scratch(1.4);
      if (t < 1) {
        requestAnimationFrame(step);
      } else {
        ctx.clearRect(0, 0, w, h);
        cleared.current = true;
        setScratchedThrough(true);
      }
    };
    requestAnimationFrame(step);
  };

  const rub = (event: ReactPointerEvent<HTMLCanvasElement>) => {
    if (event.buttons === 0 && event.pointerType === "mouse") return;
    if (!touchedRef.current) {
      touchedRef.current = true;
      setTouched(true);
      askForPrize();
      if (event.type === "pointerdown") autoScratch();
    }
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const rect = canvas.getBoundingClientRect();
    const ratio = canvas.width / rect.width;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = "destination-out";
    ctx.beginPath();
    ctx.arc((event.clientX - rect.left) * ratio, (event.clientY - rect.top) * ratio, 28 * ratio, 0, Math.PI * 2);
    ctx.fill();
    const previous = lastPoint.current;
    const here = { x: event.clientX, y: event.clientY, t: performance.now() };
    lastPoint.current = here;
    const speed = previous
      ? Math.min(2, Math.hypot(here.x - previous.x, here.y - previous.y) / Math.max(8, here.t - previous.t))
      : 0.6;
    sound.scratch(speed);
    // A drag that leaves the panel and comes back would otherwise stop
    // erasing; the pointer is captured so the whole gesture belongs to it.
    if (event.type === "pointerdown") canvas.setPointerCapture?.(event.pointerId);
    measure();
  };

  /** Revealed means won: the code goes on the cart through the normal path. */
  useEffect(() => {
    if (!revealed || !prize || applied) return;
    apply.submit({ intent: "discount", code: prize.code }, { method: "post" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [revealed, prize]);

  if (applied || locked) return null;

  return (
    <section className="gb-co__scratch" aria-label="Try your luck">
      <p className="gb-co__scratch-h">Try your luck</p>
      <p className="gb-co__scratch-sub">Every card wins. Scratch to see what this order gets.</p>

      <div
        className="gb-co__scratch-box"
        data-won={revealed ? "1" : undefined}
        data-touched={touched ? "1" : undefined}
        onPointerDown={() => sound.prime()}
        onTouchStart={() => sound.prime()}
      >
        <div className="gb-co__scratch-prize" aria-live="polite">
          {prize ? (
            <>
              <b>{prize.percent}% off</b>
              {revealed ? (
                <span className="gb-co__scratch-applied">Applied to this order</span>
              ) : (
                <span>your discount</span>
              )}
            </>
          ) : (
            <span>{scratchedThrough ? "Turning it over…" : "your discount"}</span>
          )}
        </div>
        {!revealed ? (
          <>
            <canvas
              ref={canvasRef}
              className="gb-co__scratch-foil"
              onPointerMove={rub}
              onPointerDown={rub}
              aria-label="Scratch panel"
            />
            <span className="gb-co__scratch-hint">SCRATCH</span>
          </>
        ) : null}
      </div>

      <div className="gb-co__scratch-foot">
        <button type="button" className="gb-co__scratch-odds-btn" onClick={() => setShowOdds((v) => !v)}>
          {showOdds ? "Hide odds" : "See the odds"}
        </button>
      </div>
      {showOdds ? (
        <ul className="gb-co__scratch-odds">
          {odds.map((o) => (
            <li key={o.percent}>
              <span>{o.percent}% off</span>
              <b>{o.weight} in 100</b>
            </li>
          ))}
          <li className="gb-co__scratch-odds-note">
            The prize is drawn at random when the card is made, before you scratch it. One card per
            order.
          </li>
        </ul>
      ) : null}
    </section>
  );
}

/**
 * The discount code box on the checkout summary.
 *
 * It posts to this route's own action, which stores nothing but the text; the
 * amount is recomputed by priceCart when the page reloads. Once a payment has
 * been started the intent is fixed to an amount, so the box is not offered —
 * a control that could not change the charge is not drawn as if it could.
 */
function DiscountBox({
  cn,
  applied,
  reason,
  locked,
}: {
  cn: CN;
  applied: { code: string; label: string; amountCents: number } | null;
  reason: string | null;
  locked: boolean;
}) {
  const fetcher = useFetcher<{ discountError?: string | null }>();
  const busy = fetcher.state !== "idle";
  // A link like /checkout?code=GARY30 applies the code by itself, once.
  const linked = useRef(false);
  useEffect(() => {
    if (linked.current || locked) return;
    let saved: string | null = null;
    try { saved = sessionStorage.getItem("co-code"); } catch {}
    const want = (new URLSearchParams(window.location.search).get("code") || saved || "").trim().toUpperCase();
    try { sessionStorage.removeItem("co-code"); } catch {}
    if (!want || applied?.code === want) return;
    linked.current = true;
    fetcher.submit({ intent: "discount", code: want }, { method: "post" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const error = fetcher.data?.discountError ?? reason;
  const buddy = cn === BUDDY;

  if (locked) {
    return applied ? (
      <p className={cn.note} style={{ marginTop: 12 }}>
        {applied.code} is applied to this payment.
      </p>
    ) : null;
  }

  if (applied) {
    return (
      <>
      <fetcher.Form method="post" style={{ marginTop: 16 }}>
        <input type="hidden" name="intent" value="discount-remove" />
        <p className={cn.note} style={{ margin: 0 }}>
          {applied.code} applied.{" "}
          <button
            type="submit"
            disabled={busy}
            style={{ background: "none", border: 0, padding: 0, cursor: "pointer", font: "inherit", color: "inherit", textDecoration: "underline" }}
          >
            Remove
          </button>
        </p>
      </fetcher.Form>
      {/* Another code replaces the applied one: a personal code (GARY30) must
          be typeable even when the shop's own code is already on. */}
      <fetcher.Form method="post" className="gb-co__disc" style={{ marginTop: 8 }}>
        <input type="hidden" name="intent" value="discount" />
        <div className="gb-co__disc-row">
          <input className="gb-co__disc-in" type="text" name="code" placeholder="Have another code?" aria-label="Discount code" />
          <button type="submit" className="gb-co__disc-btn" disabled={busy}>
            Apply
          </button>
        </div>
        {fetcher.data?.discountError ? (
          <ul className="gb-sf__errs" role="alert">
            <li>{fetcher.data.discountError}</li>
          </ul>
        ) : null}
      </fetcher.Form>
      </>
    );
  }

  if (!buddy) {
    return (
      <fetcher.Form method="post" style={{ marginTop: 12 }}>
        <input type="hidden" name="intent" value="discount" />
        <label className={cn.field}>
          <span className={cn.label}>Discount code</span>
          <span style={{ display: "flex", gap: 8 }}>
            <input className={cn.input} type="text" name="code" aria-invalid={error ? "true" : undefined} style={{ flex: 1 }} />
            <button type="submit" className={cn.btn} disabled={busy} style={{ width: "auto", marginTop: 0, minHeight: 44, padding: "0 18px" }}>
              Apply
            </button>
          </span>
          {error ? (
            <span className={cn.err} style={cn.errStyle} role="alert">
              {error}
            </span>
          ) : null}
        </label>
      </fetcher.Form>
    );
  }

  return (
    <fetcher.Form method="post" className="gb-co__disc">
      <input type="hidden" name="intent" value="discount" />
      {/* A box and a button side by side. It used to be a floating-label
          field with the button laid on top of it, which left the typing area
          narrow and the button oversized. The summary is rendered twice —
          pinned on a desk, folded on a phone — so the label is in aria rather
          than an id that would then exist twice on the page. */}
      <div className="gb-co__disc-row">
        <input
          className="gb-co__disc-in"
          type="text"
          name="code"
          placeholder="Discount code"
          aria-label="Discount code"
          aria-invalid={error ? "true" : undefined}
          data-err={error ? "1" : undefined}
        />
        <button type="submit" className="gb-co__disc-btn" disabled={busy}>
          Apply
        </button>
      </div>
      {error ? (
        <ul className="gb-sf__errs" role="alert">
          <li>{error}</li>
        </ul>
      ) : null}
    </fetcher.Form>
  );
}

/**
 * The one page: wallets, details, card, one button.
 *
 * Stripe's Elements are mounted the moment the page loads, on the intent the
 * loader made, which is the only way a wallet button can be on screen before
 * anyone has typed. The Express Checkout Element is *shown* only when Stripe's
 * own `ready` event says this browser has a wallet to offer — so there is
 * never a button here that cannot take money. A method the account has not
 * enabled, or a domain not registered for Apple Pay, simply does not appear.
 *
 * Card details are entered inside Stripe's iframe and never touch this Worker,
 * which is what keeps the PCI burden off this codebase entirely.
 *
 * Both routes to a payment do the same two things in the same order: post the
 * details to this route's action, which writes the pending order against the
 * intent id the webhook will match on, and only then confirm. An order that
 * exists and is unpaid is recoverable; a payment with no order is money taken
 * for something nobody can find.
 */
function OnePage({
  cn,
  store,
  cart,
  money,
  paymentsReady,
  preview = false,
  paymentsMessage,
  publishableKey,
  paypalClientId,
  bnpl,
  square,
  squareMethods,
  squareApp,
  appearance,
  trust,
  shell,
  summary,
  under,
  scratchOdds,
  claimMinCents = null,
  chrome,
}: {
  cn: CN;
  store: LoadedStore;
  cart: Awaited<ReturnType<typeof loader>>["cart"];
  money: (cents: number) => string;
  paymentsReady: boolean;
  preview?: boolean;
  paymentsMessage: string | null;
  publishableKey: string | null;
  paypalClientId: string | null;
  bnpl: string | null;
  /** the store takes cards through the hosted Square page */
  square: boolean;
  /** the ways to pay to name, as agreed for this store */
  squareMethods: string[];
  /** what the on-site Square card form needs; null falls back to Square's own page */
  squareApp: { appId: string; locationId: string } | null;
  appearance: unknown;
  trust: React.ReactNode;
  /** this skin lays the whole page out from in here, so the wallets can sit
      above the summary row as well as above the form */
  shell: boolean;
  summary: React.ReactNode;
  /** the block that sits under the summary — "Just one more thing" */
  under: React.ReactNode;
  /** the published scratch-card odds, straight from the server's table */
  scratchOdds: { percent: number; weight: number }[];
  claimMinCents?: number | null;
  /** the header and footer of the white half, when this skin lays out the page */
  chrome: { header: React.ReactNode; footer: React.ReactNode } | null;
}) {
  const buddy = cn === BUDDY;
  const fetcher = useFetcher<ActionReply>();
  const [params, setParams] = useSearchParams();

  const formRef = useRef<HTMLFormElement>(null);
  const walletRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const stripeRef = useRef<any>(null);
  const elementsRef = useRef<any>(null);
  /** resolves the in-flight details post, so a wallet's confirm can await it */
  const replyRef = useRef<((reply: ActionReply) => void) | null>(null);

  const [values, setValues] = useState<Record<string, string>>({ country: "US" });
  const [touched, setTouched] = useState<Errors>({});
  const identified = useRef<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  /**
   * The payment intent, fetched the moment this page is on screen rather than
   * before it is sent. The HTML no longer waits on Stripe — measured on the
   * live store, that was about half a second of blank page — and this request
   * runs while Stripe's own script is still downloading, so by the time the
   * form can be drawn the secret is usually already here.
   */
  /**
   * Tell the shop when something in the browser goes wrong here.
   *
   * The wallet row lives or dies inside a browser I cannot open from this
   * machine, so the alternative to this is guessing, and guessing has already
   * cost him a day. Nothing personal is sent: what failed, what it said, and
   * which browser.
   */
  const report = useCallback((kind: string, detail: unknown) => {
    try {
      const text = detail instanceof Error ? detail.message : typeof detail === "string" ? detail : JSON.stringify(detail);
      console.warn(`[checkout] ${kind}`, detail);
      navigator.sendBeacon?.(
        "/checkout/diag",
        new Blob([new URLSearchParams({ kind, detail: String(text).slice(0, 500) }).toString()], {
          type: "application/x-www-form-urlencoded",
        }),
      );
    } catch {
      /* reporting must never break the page it is reporting on */
    }
  }, []);

  const [clientSecret, setClientSecret] = useState<string | null>(null);
  const [intentError, setIntentError] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [wallets, setWallets] = useState(false);
  /** Stripe has said something about wallets — until then, show the space. */
  const [walletsAnswered, setWalletsAnswered] = useState(false);
  /** the payment section, so "Pay with card" has somewhere to scroll to */
  const paymentRef = useRef<HTMLDivElement | null>(null);
  /** the fallback wallet's request object, so its total can follow the cart */
  const requestRef = useRef<any>(null);
  const walletsAnsweredRef = useRef(false);
  const [payError, setPayErrorState] = useState<string | null>(null);
  /**
   * Every sentence shown at the pay button is also reported, so a failed
   * attempt can be read here instead of retold from memory. The order, the
   * intent and the wallet's own report already are; this was the gap.
   */
  const setPayError = useCallback(
    (message: string | null) => {
      setPayErrorState(message);
      if (message) {
        report("pay-error", message);
        // The message sits in the Payment box; bring it into view wherever
        // the button pressed was (Express checkout is far above it on a phone).
        window.setTimeout(() => document.querySelector('[role="alert"]')?.scrollIntoView({ block: "center", behavior: "smooth" }), 60);
      }
    },
    [report],
  );
  const [working, setWorking] = useState(false);
  const paymentConfirmingRef = useRef(false);
  /** the server's figure when it differs from the one the page loaded with */
  const [serverTotal, setServerTotal] = useState<number | null>(null);
  const [repriced, setRepriced] = useState(false);

  const clientErrors = validate(values, store);
  const reply = fetcher.data;
  const serverMessage = reply && "error" in reply && reply.error ? reply.error : null;
  const serverField = serverMessage ? fieldForMessage(serverMessage) : null;

  const shownError = (field: string) =>
    (submitted || touched[field] ? clientErrors[field] : undefined) ??
    (serverField === field ? serverMessage ?? undefined : undefined);

  const onField = (field: string, value: string) => {
    setValues((prev) => {
      const next = { ...prev, [field]: value };
      // A different country has a different list of states, so the one chosen
      // for the old country is dropped rather than posted against the new one.
      if (field === "country" && value !== prev.country) next.region = "";
      return next;
    });
  };

  const onBlur = (field: string) => {
    setTouched((prev) => ({ ...prev, [field]: "1" }));

    // Leaving the email box tells the store who this is, so the cart stops
    // being anonymous: it is the difference between a sale that walked away
    // and a person he can follow up with. Only what they typed here, sent
    // once, and a failure is silent — nothing about identifying someone may
    // interfere with them paying.
    if (field === "email") {
      const email = (values.email ?? "").trim();
      if (email.includes("@") && email !== identified.current) {
        identified.current = email;
        const body = new URLSearchParams({ email });
        const name = [values.firstName, values.lastName].filter(Boolean).join(" ").trim();
        if (name) body.set("name", name);
        if (values.phone) body.set("phone", values.phone);
        if (store.consent) body.set("consent", values.marketing === "on" ? "on" : "false");
        fetch("/checkout/identify", { method: "POST", body }).catch(() => undefined);
        // An email in the checkout form is the other half of HotLead. The
        // ladder ignores it if the rung already went on page load.
        try {
          (window as unknown as { __kbRung?: (name: string) => void }).__kbRung?.("HotLead");
        } catch {
          /* never let an ad signal touch checkout */
        }
      }
    }

    // Leaving the state box re-prices the cart on the server for that state,
    // which moves the intent with it. The browser sends the two letters and
    // nothing else — what they are worth is worked out there.
    if (field !== "region") return;
    const next = (values.region ?? "").trim().toUpperCase();
    if (next === (params.get("region") ?? "")) return;
    const nextParams = new URLSearchParams(params);
    if (next) nextParams.set("region", next);
    else nextParams.delete("region");
    setParams(nextParams, { replace: true, preventScrollReset: true });
  };

  const total = serverTotal ?? cart.totalCents;
  /**
   * The wallet's confirm handler is attached once, when Stripe mounts, and
   * closes over that first render. Reading `total` from it gave the total
   * as it was when the page loaded — $69.99 — while the server, after a
   * discount, charged $0.70, saw the two disagree, and refused. Handlers
   * read the live figure through this ref instead.
   */
  const totalRef = useRef(total);
  totalRef.current = total;

  /**
   * "Pay with card" — not a payment, a shortcut. It puts the payment section
   * on screen and opens the card row inside Stripe's own list, so the person
   * who was never going to tap a wallet is typing a number one press later.
   */
  const goToCard = () => {
    try {
      paymentRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      // Stripe's accordion opens on its own when a method is selected; this
      // is the same selection, made for them.
      const element = elementsRef.current?.getElement?.("payment");
      element?.collapse?.();
      window.setTimeout(() => element?.focus?.(), 260);
    } catch {
      /* the scroll is the part that matters */
    }
  };

  /* Hand the action's answer back to whoever is waiting on it. */
  useEffect(() => {
    if (fetcher.state !== "idle") return;
    const resolve = replyRef.current;
    if (!resolve) return;
    replyRef.current = null;
    // Idle with no data at all means the action threw and React Router
    // removed the fetcher. Left unanswered, the wallet sheet would spin
    // until Apple timed it out — so it is answered, with a sentence.
    resolve(
      fetcher.data ?? { error: "The order could not be placed. Nothing has been charged — please try again." },
    );
  }, [fetcher.state, fetcher.data]);

  /**
   * Post the details and wait for the answer, with a deadline.
   *
   * An Apple Pay sheet gives us about thirty seconds. Whatever happens —
   * a slow database, a dropped connection, a fetcher that never settles —
   * this resolves well inside that, so the sheet is always told something.
   */
  const postDetails = (body: FormData) =>
    new Promise<ActionReply>((resolve) => {
      let settled = false;
      const answer = (reply: ActionReply) => {
        if (settled) return;
        settled = true;
        replyRef.current = null;
        window.clearTimeout(deadline);
        resolve(reply);
      };
      const deadline = window.setTimeout(
        () => answer({ error: "That took too long. Nothing has been charged — please try again." }),
        20_000,
      );
      replyRef.current = answer;
      fetcher.submit(body, { method: "post" });
    });

  /**
   * Mount Stripe the moment its script is here.
   *
   * This used to wait for a payment intent, which meant the wallet row could
   * not be drawn until a request had gone to our Worker, on to Stripe, and
   * come back — and that is what he was watching for fifteen seconds. Stripe
   * supports mounting against the amount instead ("deferred intent"), so the
   * buttons are drawn immediately and the intent is only needed at the moment
   * somebody actually pays, by which time it has long since been made in the
   * background.
   */
  useEffect(() => {
    if (!publishableKey || cart.lines.length === 0) return;
    let cancelled = false;

    const boot = async () => {
      if (!(window as any).Stripe) {
        const booted = (window as any).__gbPay?.stripe as Promise<void> | undefined;
        if (booted) {
          await booted;
        } else {
          await new Promise<void>((resolve, reject) => {
            const script = document.createElement("script");
            script.src = "https://js.stripe.com/v3/";
            script.onload = () => resolve();
            script.onerror = () => reject(new Error("Stripe could not be loaded."));
            document.head.appendChild(script);
          });
        }
      }
      if (cancelled) return;

      const stripe = (window as any).Stripe(publishableKey);
      const elements = stripe.elements({
        mode: "payment",
        amount: Math.max(50, cart.totalCents),
        currency: (cart.currency ?? "usd").toLowerCase(),
        appearance,
        /*
         * This has to match the intent the server creates, or Stripe refuses
         * the confirmation outright: "the provided setup_future_usage does
         * not match the expected setup future usage: null". The server sets
         * off_session so the post-purchase offer can charge the saved card;
         * Elements was never told, so every card payment failed at the last
         * step.
         */
        // Mysterious Archive does not keep cards, so its intent has no setup_future_usage; this must match it.
        ...(store.slug === "mysterious-archive" ? {} : { setupFutureUsage: "off_session" }),
      });
      stripeRef.current = stripe;
      elementsRef.current = elements;

      // The card comes first in the code, even though the wallets sit above it
      // on screen. Whatever happens to the wallet row, there must always be a
      // way to pay: a customer with a blank payment box cannot buy anything.
      // Radio rows that open when chosen — "pay with card", and any other
      // method the account has actually enabled — instead of one wall of
      // fields. Stripe builds the list, so nothing is drawn that cannot be
      // paid with.
      /**
       * Choose, then type. The rows are closed to start with — "Credit or
       * debit card", "Apple Pay", and whatever else this account has on — so
       * the customer picks a way to pay and only that one's fields open.
       * Apple Pay appearing here as well as in the row at the top is on
       * purpose: two chances to use the one he cares about.
       */
      /**
       * Open, not collapsed.
       *
       * In USD this account offers card and Link, and nothing else. Hiding the
       * card fields behind a tap on a "Card" row bought nothing and cost the
       * customer a step — and this store's customer is often 65+ on a phone.
       * The collapsed state also kept the fields out of existence until she
       * tapped, so iOS could not offer its own "Scan Credit Card" on the
       * number field until after that tap.
       */
      /*
       * Tabs, not a stack of spaced accordion rows. The accordion drew a
       * "Card" header with "optional" under it and pushed the whole form
       * down the page for no gain; tabs is a small row of names with only
       * the chosen one's fields underneath. Card is selected by default, so
       * the number field still exists on load and iOS can still offer to
       * scan a card without anyone tapping first.
       */
      // Mysterious Archive: every way to pay is its own row with its logo (Card, Klarna, Cash App Pay),
      // instead of tabs that hide Klarna behind a chevron on a phone. Same Payment Element, same
      // confirmation; only the layout and the order differ.
      const archiveLook = store.slug === "mysterious-archive";
      const payment = elements.create("payment", {
        layout: archiveLook ? { type: "accordion", defaultCollapsed: false, radios: true, spacedAccordionItems: true } : { type: "tabs" },
        /* The terms line under the card is written with the Stripe ACCOUNT's
           name, and two of these stores share one account. Say this store's. */
        business: { name: store.name },
        wallets: { applePay: "auto", googlePay: "never" },
        /*
         * Link is off here. It drew its own grey panel — an "Optional" pill,
         * "Save my information for faster checkout", an email box and a phone
         * box — under the card fields, which was most of the height of the
         * payment section and asked for two things the page already has. Link
         * still has its own button in the express row at the top, so nobody
         * who wants it loses it.
         */
        paymentMethodOrder: archiveLook ? ["card", "klarna", "cashapp"] : ["card"],
        /*
         * Country and ZIP are not asked for twice. The delivery address is
         * already on this page and is handed to Stripe at confirmation, so
         * the card box is the card and nothing else.
         */
        fields: { billingDetails: { address: "never" } },
      });
      if (cardRef.current) payment.mount(cardRef.current);

      /*
       * CardStarted: they began entering payment details. The strongest
       * signal a non-buyer can give, and the one Meta has no way to see.
       *
       * Stripe's own change event, fired the first time a character lands in
       * the card box. Wrapped because a Stripe.js that does not know this
       * event must not be able to stop the form mounting.
       */
      try {
        let toldCard = false;
        payment.on("change", () => {
          if (toldCard) return;
          toldCard = true;
          try {
            (window as unknown as { __kbRung?: (name: string) => void }).__kbRung?.("CardStarted");
          } catch {
            /* an ad signal is never worth a payment */
          }
        });
      } catch {
        /* older Stripe.js: no signal, same checkout */
      }

      // Wallets: a person who has one is done in two taps. The wallet is asked
      // for the address too, because it is the only address that flow ever has
      // and the order cannot be shipped without one.
      /**
       * The wallet row, built so that it cannot end up empty.
       *
       * Every option below is a request, not a requirement: a Stripe.js that
       * does not know one of them throws, and a throw used to take the whole
       * row with it — which is exactly what "express checkout did not render
       * at all" looks like. So it is created with everything asked for, and
       * if that fails it is created again with nothing but a height, which
       * every version accepts. One of the two always mounts.
       *
       * Whatever goes wrong is reported to the shop, because this is a
       * browser I cannot open from here and a guess about it is worth
       * nothing.
       */
      const makeExpress = (rich: boolean) =>
        elements.create(
          "expressCheckout",
          rich
            ? {
                // Stripe accepts 40–55 here and throws outside it.
                buttonHeight: 48,
                // Black, like Apple Pay's, instead of Google's white pill —
                // two buttons that look like a pair rather than two brands
                // arguing.
                buttonTheme: { googlePay: "black", applePay: "black", paypal: "black" },
                // Every wallet laid out at once. Stripe's default folds them
                // into a "See more" menu, which is how Google Pay ended up
                // hidden on his own checkout.
                /**
                 * `overflow: "never"` is the part that matters — it stops
                 * Stripe folding the buttons into a "See more" menu. The row
                 * and column caps that were here with it are gone: his own
                 * browser reported the element mounting and then never
                 * becoming ready, and that combination is the only thing that
                 * changed between the row working and the row staying blank.
                 */
                layout: { overflow: "never" },
                // "always" means draw it wherever the browser can do it at
                // all, rather than only where Stripe is certain. Link stays on
                // so the row is never empty on a browser with no wallet.
                /**
                 * "always" for Apple Pay only where Apple Pay can exist. On
                 * Chrome — no ApplePaySession — the element was mounting and
                 * never drawing a thing, while the same options worked in
                 * Safari. Insisting on a wallet the browser cannot show is
                 * the one difference between the two.
                 */
                /* Google Pay is off by choice, not by accident: the shop
                   takes Apple Pay through Stripe and PayPal through PayPal's
                   own buttons, and a third wallet in the row is one more
                   brand arguing for the same tap. */
                paymentMethods: {
                  applePay: typeof (window as any).ApplePaySession !== "undefined" ? "always" : "never",
                  googlePay: "never",
                  link: "auto",
                  // Klarna is the one pay-over-time method the express row can carry (Stripe's
                  // Express Checkout Element has no Cash App Pay or Affirm); it shows wherever
                  // Stripe finds it eligible for the browser, amount and country.
                  ...(store.slug === "mysterious-archive" ? { klarna: "auto" } : {}),
                },
                emailRequired: true,
                // Only when the shop requires it. Making the wallet sheet
                // demand a phone is a way for Apple Pay to fail on a card
                // that has none, and the shop does not need one to ship.
                phoneNumberRequired: store.phoneMode === "required",
                billingAddressRequired: true,
                // The parcel goes where the buyer says, which is not always
                // where their card is registered.
                shippingAddressRequired: true,
                shippingRates: [{ id: "standard", amount: cart.shippingCents, displayName: cart.priorityChosen ? "Ultra express" : "Shipping" }],
              }
            : { buttonHeight: 48 },
        );

      let express: any = null;
      let built = "rich";
      try {
        express = makeExpress(true);
      } catch (error) {
        built = "minimal";
        report("express-options", error);
        try {
          express = makeExpress(false);
        } catch (fallbackError) {
          built = "none";
          report("express-create", fallbackError);
        }
      }
      report("express-built", built);

      // Set the moment a fallback takes the row. A "ready" that arrives from
      // an element that has been replaced must not hide or blank what
      // replaced it.
      let fellBack = false;
      /** which element currently owns the row — its events are the live ones */
      let live: any = express;

      if (express) {
        try {
          express.on("ready", (event: any) => {
            if (fellBack || cancelled || live !== express) return;
            const available = event?.availablePaymentMethods;
            const any = available && Object.values(available).some(Boolean);
            walletsAnsweredRef.current = true;
            if (!cancelled) {
              setWallets(Boolean(any));
              setWalletsAnswered(true);
            }
            report("express-ready", JSON.stringify(available ?? "none"));
          });

          express.on("loaderror", (event: any) => {
            report("express-loaderror", event?.error?.message ?? event);
            if (cancelled || fellBack) return;
            // The element itself has failed — not merely been slow. Now, and
            // only now, the older Payment Request Button takes the row.
            fellBack = true;
            try {
              express.unmount();
              express.destroy();
            } catch {
              /* it may never have mounted */
            }
            void mountRequestButton(stripe, elements);
          });

          // The wallet asks where to ship; the store has one rate, so that is
          // the answer. Without a handler some wallets wait forever here.
          express.on("shippingaddresschange", (event: any) => {
            try {
              event.resolve({
                shippingRates: [{ id: "standard", amount: cart.shippingCents, displayName: cart.priorityChosen ? "Ultra express" : "Shipping" }],
              });
            } catch {
              /* nothing to do */
            }
          });

          express.on("confirm", async (event: any) => {
            if (paymentConfirmingRef.current) return;
            paymentConfirmingRef.current = true;
            setPayError(null);
            setWorking(true);
            report("wallet-step", `confirm from ${event?.expressPaymentType ?? "wallet"}`);
            let done = false;
            try {
              done = await payWithWallet(event);
            } catch (error) {
              setPayError(error instanceof Error ? error.message : "The payment did not go through.");
              try {
                event?.paymentFailed?.({ reason: "fail" });
              } catch {
                /* the sheet is already gone */
              }
            }
            if (!done) {
              paymentConfirmingRef.current = false;
              setWorking(false);
            }
          });

          // A single rate, so a change of it is accepted as it is. Without a
          // handler the sheet can sit waiting for an answer that never comes.
          express.on("shippingratechange", (event: any) => {
            try {
              event.resolve({});
            } catch {
              /* nothing to do */
            }
          });

          if (walletRef.current) {
            express.mount(walletRef.current);
            report("express-mounted", "ok");
          } else {
            report("express-mounted", "no container");
          }

          /**
           * No ladder.
           *
           * There used to be one: if the element had not said "ready" within
           * 1.2 seconds it was destroyed and replaced by a bare one, and then
           * by the older Payment Request Button. On a phone over cellular the
           * first rung is routinely slower than that — Apple's own
           * "is there a card on this device" round trip happens inside it —
           * so a working element was being torn down and replaced by one that
           * asks the sheet for no address and no email at all. That is a
           * wallet payment which cannot be shipped, and it is what a tap
           * became on a slow connection.
           *
           * Stripe is left to do its job. If the element genuinely fails it
           * says so through `loaderror`, and only then does the old button
           * take the row.
           */
          /**
           * If Stripe has said nothing at all after five seconds, say so —
           * with what is actually inside the box. "It did not render" is not
           * something I can debug; "mounted, no ready event, zero child
           * nodes" is.
           */
          window.setTimeout(() => {
            if (cancelled) return;
            const node = walletRef.current;
            report(
              "express-timeout",
              JSON.stringify({
                answered: walletsAnsweredRef.current,
                children: node ? node.childElementCount : -1,
                height: node ? Math.round(node.getBoundingClientRect().height) : -1,
                built,
              }),
            );
          }, 5000);
        } catch (error) {
          report("express-mount", error);
          if (!cancelled) setWalletsAnswered(true);
        }
      } else if (!cancelled) {
        setWalletsAnswered(true);
      }

      if (!cancelled) setReady(true);
    };

    boot().catch((bootError: Error) => {
      if (!cancelled) setPayError(bootError.message);
    });

    return () => {
      cancelled = true;
    };
    // Mounted once per page. The amount is kept current by the effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [publishableKey]);

  /* Ask for the intent as soon as this page exists. */
  const askForIntent = useCallback(
    async (region: string) => {
      const body = new URLSearchParams();
      if (region) body.set("region", region);
      const res = await fetch("/checkout/intent", { method: "POST", body });
      const data = (await res.json()) as { clientSecret: string | null; error: string | null };
      if (data.clientSecret) {
        setClientSecret((current) => current ?? data.clientSecret);
        setIntentError(null);
      } else if (data.error) {
        setIntentError(data.error);
      }
    },
    [],
  );

  useEffect(() => {
    if (!publishableKey || cart.lines.length === 0) return;
    // The inline boot script fired this request before React existed. Take
    // its answer; only ask again if that script is not there (the other skin,
    // or a browser that blocked it).
    const started = (window as any).__gbPay?.intent as Promise<{ clientSecret: string | null; error: string | null }> | undefined;
    const waiting = started ?? undefined;
    if (waiting) {
      waiting
        .then((data) => {
          if (data?.clientSecret) setClientSecret((current) => current ?? data.clientSecret);
          else if (data?.error) setIntentError(data.error);
        })
        .catch(() => setIntentError("The payment could not be started. Please reload the page."));
      return;
    }
    askForIntent((params.get("region") ?? "").trim()).catch(() =>
      setIntentError("The payment could not be started. Please reload the page."),
    );
    // Once per page: the intent belongs to the cart, not to a render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [publishableKey]);

  /* The total moved — a discount applied, a quantity changed. The intent is
     moved to the new amount on the server, then the mounted elements are told
     to re-read it, so the wallet sheet can never show yesterday's price. */
  const lastTotal = useRef(cart.totalCents);
  useEffect(() => {
    if (lastTotal.current === cart.totalCents) return;
    lastTotal.current = cart.totalCents;
    setServerTotal(null);
    setRepriced(false);
    // Elements holds the amount itself now, so this is instant and local.
    elementsRef.current?.update?.({ amount: Math.max(50, cart.totalCents) });
    // And the fallback wallet's sheet, which holds its own copy.
    try {
      requestRef.current?.update?.({
        total: { label: store.name, amount: Math.max(50, cart.totalCents) },
        shippingOptions: [
          { id: "standard", label: cart.priorityChosen ? "Ultra express" : cart.shippingCents === 0 ? "Free shipping" : "Shipping", detail: cart.shippingCents === 0 ? "Free" : "", amount: cart.shippingCents },
        ],
      });
    } catch {
      /* the sheet is not open; the next open reads the new figure */
    }
    // And the intent is moved in the background, so it is already right when
    // the pay button is pressed.
    if (publishableKey) void askForIntent((params.get("region") ?? "").trim()).catch(() => undefined);
  }, [cart.totalCents]);

  /** Reads the typed fields. The amounts are not among them — they are the
      server's, always.

      The name is two boxes on screen and one field on the wire: they are
      joined here, so the action keeps reading the single `name` it always
      read. */
  const detailsFromForm = (): FormData => {
    const body = new FormData(formRef.current!);
    body.set("shownTotal", String(totalRef.current));
    const first = String(body.get("firstName") ?? "").trim();
    const last = String(body.get("lastName") ?? "").trim();
    body.delete("firstName");
    body.delete("lastName");
    body.set("name", [first, last].filter(Boolean).join(" "));
    body.set("intent", "pay");
    return body;
  };

  /** Turns what the wallet handed back into the same fields the form posts. */
  const detailsFromWallet = (event: any): FormData => {
    const details = event?.billingDetails ?? {};
    // Ship-to first; the billing address only if the wallet gave no other.
    const shipping = event?.shippingAddress ?? null;
    const address = shipping?.address ?? details.address ?? {};
    const body = new FormData();
    body.set("intent", "pay");
    body.set("source", "wallet");
    body.set("shownTotal", String(totalRef.current));
    body.set("name", String(shipping?.name ?? details.name ?? "").trim());
    body.set("email", String(event?.billingDetails?.email ?? details.email ?? "").trim());
    body.set("phone", String(details.phone ?? "").trim());
    body.set("address1", String(address.line1 ?? "").trim());
    body.set("address2", String(address.line2 ?? "").trim());
    body.set("city", String(address.city ?? "").trim());
    body.set("region", String(address.state ?? "").trim());
    body.set("postalCode", String(address.postal_code ?? "").trim());
    body.set("country", String(address.country ?? "").trim());
    if (values.consent === "on") body.set("consent", "on");
    return body;
  };

  /**
   * Writes the order, then confirms. Returns true when Stripe has taken over
   * (it redirects to the return url), false when we are still here with an
   * error to show.
   */
  /**
   * Stripe's original wallet button, used only when the modern one does not
   * appear. It confirms differently — it hands us a payment method rather
   * than driving the confirmation itself — so the order is created first,
   * exactly as everywhere else on this page, and then the payment method is
   * attached to that intent.
   */
  const mountRequestButton = async (stripe: any, elements: any) => {
    try {
      const request = stripe.paymentRequest({
        // Black Reaper uses the US AIGIS account. Preserve other stores' configuration.
        country: store.slug === "reaper" ? "US" : "GR",
        currency: (cart.currency ?? "usd").toLowerCase(),
        total: { label: store.name, amount: Math.max(50, cart.totalCents) },
        requestPayerName: true,
        requestPayerEmail: true,
        requestPayerPhone: store.phoneMode === "required",
        requestShipping: true,
        shippingOptions: [
          { id: "standard", label: cart.priorityChosen ? "Ultra express" : cart.shippingCents === 0 ? "Free shipping" : "Shipping", detail: cart.shippingCents === 0 ? "Free" : "", amount: cart.shippingCents },
        ],
      });
      // Kept so a later change of total moves the sheet's figure too. A sheet
      // that says $59 while the intent says $68 is the one thing this page
      // exists to prevent.
      requestRef.current = request;

      const can = await request.canMakePayment();
      report("prb-can", JSON.stringify(can ?? null));
      if (!can) {
        setWalletsAnswered(true);
        walletsAnsweredRef.current = true;
        return;
      }

      request.on("paymentmethod", async (event: any) => {
        if (paymentConfirmingRef.current) return;
        paymentConfirmingRef.current = true;
        let done = false;
        let sheetCompleted = false;
        const complete = (status: "success" | "fail") => {
          if (sheetCompleted) return;
          sheetCompleted = true;
          event.complete(status);
        };
        try {
          setPayError(null);
          setWorking(true);
          const body = detailsFromForm();
          body.set("source", "wallet");
          // The wallet knows the buyer even when the form is empty. The action
          // reads "name", never first/last, so that is what is written.
          if (event.payerEmail) body.set("email", String(event.payerEmail).trim());
          if (event.payerName) body.set("name", String(event.payerName).trim());
          if (event.payerPhone) body.set("phone", String(event.payerPhone).trim());
          const ship = event.shippingAddress ?? null;
          const billing = event.paymentMethod?.billing_details?.address ?? null;
          const line1 = ship ? (ship.addressLine ?? [])[0] : billing?.line1;
          const line2 = ship ? (ship.addressLine ?? [])[1] : billing?.line2;
          const city = ship ? ship.city : billing?.city;
          const region = ship ? ship.region : billing?.state;
          const postal = ship ? ship.postalCode : billing?.postal_code;
          const country = ship ? ship.country : billing?.country;
          if (line1) body.set("address1", String(line1).trim());
          if (line2) body.set("address2", String(line2).trim());
          if (city) body.set("city", String(city).trim());
          if (region) body.set("region", String(region).trim());
          if (postal) body.set("postalCode", String(postal).trim());
          if (country) body.set("country", String(country).trim().toUpperCase());

          const answer = await postDetails(body);
          if (!answer || !("ok" in answer)) {
            complete("fail");
            setWorking(false);
            if (answer && "error" in answer && answer.error) setPayError(answer.error);
            return;
          }

          setServerTotal(answer.totalCents);
          if (answer.repriced) {
            setRepriced(true);
            complete("fail");
            return;
          }

          const first = await stripe.confirmCardPayment(
            answer.clientSecret,
            { payment_method: event.paymentMethod.id },
            { handleActions: false },
          );
          if (first.error) {
            complete("fail");
            setWorking(false);
            setPayError(first.error.message ?? "The payment did not go through.");
            return;
          }
          complete("success");

          // 3-D Secure, if the bank asks for it.
          if (first.paymentIntent?.status === "requires_action") {
            const second = await stripe.confirmCardPayment(answer.clientSecret);
            if (second.error) {
              setWorking(false);
              setPayError(second.error.message ?? "The payment was not completed.");
              return;
            }
          }
          window.location.href = answer.returnTo;
          done = true;
        } catch {
          setPayError("Payment confirmation could not be verified. Check your order status before trying again.");
          try { complete("fail"); } catch { /* The wallet sheet may already be closed. */ }
        } finally {
          if (!done) {
            paymentConfirmingRef.current = false;
            setWorking(false);
          }
        }
      });

      const button = elements.create("paymentRequestButton", {
        paymentRequest: request,
        style: { paymentRequestButton: { type: "buy", theme: "dark", height: "48px" } },
      });
      if (walletRef.current) {
        button.mount(walletRef.current);
        setWallets(true);
        setWalletsAnswered(true);
        walletsAnsweredRef.current = true;
        report("prb-mounted", "ok");
      }
    } catch (error) {
      report("prb-failed", error);
      setWalletsAnswered(true);
      walletsAnsweredRef.current = true;
    }
  };

  const confirmAfterOrder = async (body: FormData): Promise<boolean> => {
    /**
     * Stripe's own check on its own fields, before an order row exists. With
     * a deferred intent this is required, and it is also the right order: a
     * card that is obviously incomplete should not create an order.
     */
    const submitted = await elementsRef.current?.submit?.();
    if (submitted?.error) {
      setPayError(submitted.error.message ?? "Please check your payment details.");
      return false;
    }

    const wallet = body.get("source") === "wallet";
    if (wallet) report("wallet-step", "submitted; posting details");
    const answer = await postDetails(body);
    if (wallet)
      report(
        "wallet-step",
        answer && "ok" in answer
          ? `answer: ok · order #${answer.orderNumber} · server ${answer.totalCents} · shown ${body.get("shownTotal")} · repriced ${answer.repriced}`
          : `answer: ${answer && "error" in answer ? answer.error : "none"}`,
      );

    if (!answer || !("ok" in answer)) {
      // The action's own sentence. From the form, a field-level one renders
      // under its box; from a wallet there is no box, so it is always shown.
      const message = answer && "error" in answer && answer.error ? answer.error : null;
      if (message && (wallet || !fieldForMessage(message))) {
        setPayError(message);
      } else if (!message) {
        setPayError("The order could not be placed. Nothing has been charged.");
      }
      return false;
    }

    setServerTotal(answer.totalCents);
    if (answer.repriced) {
      // The address changed the tax. Nobody is charged an amount they have not
      // been shown, so the new one is shown and the button is pressed again —
      // and the state goes into the URL so this page prices the same way the
      // action just did, rather than asking twice for the same reason.
      const state = String(body.get("region") ?? "").trim().toUpperCase();
      if (state && state !== (params.get("region") ?? "")) {
        const nextParams = new URLSearchParams(params);
        nextParams.set("region", state);
        setParams(nextParams, { replace: true, preventScrollReset: true });
      }
      setRepriced(true);
      return false;
    }

    if (wallet) report("wallet-step", "confirming with Stripe");
    /*
     * The billing address the card box no longer asks for. Stripe refuses a
     * confirmation with `billingDetails.address: "never"` unless it is given
     * here, so it comes from the delivery form — the same address the order
     * was just written with. The wallet path never reaches this branch with
     * fields to fill: the sheet supplies its own.
     */
    const billing = wallet
      ? undefined
      : {
          payment_method_data: {
            billing_details: {
              name: String(body.get("name") ?? "").trim() || undefined,
              email: String(body.get("email") ?? "").trim() || undefined,
              phone: String(body.get("phone") ?? "").trim() || undefined,
              address: {
                line1: String(body.get("address1") ?? "").trim() || undefined,
                line2: String(body.get("address2") ?? "").trim() || undefined,
                city: String(body.get("city") ?? "").trim() || undefined,
                state: String(body.get("region") ?? "").trim() || undefined,
                postal_code: String(body.get("postalCode") ?? "").trim() || undefined,
                country: String(body.get("country") ?? "").trim().toUpperCase() || undefined,
              },
            },
          },
        };
    const result = await stripeRef.current.confirmPayment({
      elements: elementsRef.current,
      clientSecret: answer.clientSecret,
      confirmParams: { return_url: answer.returnTo, ...(billing ?? {}) },
    });
    if (wallet) report("wallet-confirm", JSON.stringify({
      error: result?.error ? { code: result.error.code ?? null, type: result.error.type ?? null, message: result.error.message ?? null } : null,
      keys: Object.keys(result ?? {}),
      redirect: result?.paymentIntent?.status ?? null,
    }));

    if (result?.error) {
      setPayError(result.error.message ?? "The payment did not go through.");
      return false;
    }
    return true;
  };

  const payWithWallet = async (event: any): Promise<boolean> => {
    const done = await confirmAfterOrder(detailsFromWallet(event));
    // Telling the sheet it failed is what closes it; leaving it open on a
    // payment that is not happening is worse than the error underneath it.
    if (!done) event?.paymentFailed?.({ reason: "fail" });
    return done;
  };

  const pay = async () => {
    // The button is disabled while a payment is in flight; this is the second
    // lock, so a stray Enter key or a double tap can never confirm twice.
    if (working || paymentConfirmingRef.current) return;
    setSubmitted(true);
    if (Object.keys(clientErrors).length > 0) {
      // Nothing is confirmed until the details are good enough to ship to.
      formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      return;
    }
    if (!stripeRef.current || !elementsRef.current) return;
    setPayError(null);
    setRepriced(false);
    paymentConfirmingRef.current = true;
    setWorking(true);
    let done = false;
    try {
      done = await confirmAfterOrder(detailsFromForm());
    } catch {
      setPayError("Payment confirmation could not be verified. Check your order status before trying again.");
    } finally {
      if (!done) {
        paymentConfirmingRef.current = false;
        setWorking(false);
      }
    }
  };

  /**
   * Klarna and Affirm. Same typed details as a card payment, but the customer
   * leaves for the provider and comes back to /checkout/bnpl, where the
   * server asks Stripe what happened. Nothing is charged here.
   */
  const [bnplBusy, setBnplBusy] = useState<"klarna" | "affirm" | null>(null);
  // Arriving from the cart's Klarna / Affirm button: that pill is lit.
  const [expressPick, setExpressPick] = useState<"klarna" | "affirm" | null>(null);
  useEffect(() => {
    const want = new URLSearchParams(window.location.search).get("express");
    if (want === "klarna" || want === "affirm") setExpressPick(want);
  }, []);
  useEffect(() => {
    const unstick = () => {
      paymentConfirmingRef.current = false;
      setWorking(false);
      setBnplBusy(null);
    };
    window.addEventListener("pageshow", unstick);
    return () => window.removeEventListener("pageshow", unstick);
  }, []);
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("installments") === "declined") {
      setPayError("Your Klarna or Affirm payment was not completed. Nothing has been charged.");
    }
  }, []);
  const payInstallments = async (method: "klarna" | "affirm") => {
    if (working || bnplBusy || paymentConfirmingRef.current) return;
    setSubmitted(true);
    if (Object.keys(clientErrors).length > 0) {
      formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      return;
    }
    setPayError(null);
    paymentConfirmingRef.current = true;
    setBnplBusy(method);
    let navigating = false;
    try {
      const body = detailsFromForm();
      body.set("method", method);
      const response = await fetch(`/checkout/bnpl${window.location.search}`, { method: "POST", body });
      const payload = (await response.json()) as { url?: string; error?: string };
      if (!response.ok || !payload.url) {
        setPayError(payload.error ?? "That could not be started. Nothing has been charged.");
        setBnplBusy(null);
        return;
      }
      window.location.href = payload.url;
      navigating = true;
    } catch {
      setPayError("That could not be reached. Nothing has been charged — try again or pay by card.");
      setBnplBusy(null);
    } finally {
      if (!navigating) paymentConfirmingRef.current = false;
    }
  };

  /**
   * Square. The same typed details as any other payment, but the customer
   * finishes on Square's own page and comes back to /checkout/square, where
   * the server asks Square what happened. Nothing is charged here.
   */
  const squareOnly = square && !publishableKey;
  const [squareBusy, setSquareBusy] = useState(false);
  useEffect(() => {
    const unstick = () => setSquareBusy(false);
    window.addEventListener("pageshow", unstick);
    return () => window.removeEventListener("pageshow", unstick);
  }, []);
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("card") === "declined") {
      setPayError("That payment was not completed. Nothing has been charged.");
    }
  }, []);
  /**
   * The card, Apple Pay and Google Pay on this page.
   *
   * Square's own card field is mounted into the Payment box (their iframe, so
   * card numbers never touch this store), and Apple Pay / Google Pay are
   * drawn above the form. Whatever is tapped yields a token, and the server
   * does the charging: it re-prices the cart and refuses a total that differs
   * from the one on screen. If Square's script cannot load at all, the page
   * falls back to Square's hosted page rather than leaving nobody able to pay.
   */
  const sqCardRef = useRef<HTMLDivElement>(null);
  const sqGoogleRef = useRef<HTMLDivElement>(null);
  const sqAfterRef = useRef<HTMLDivElement>(null);
  const [sqAfter, setSqAfter] = useState(false);
  const sqApple = useRef<{ tokenize: () => Promise<any> } | null>(null);
  const sqCard = useRef<any>(null);
  const sqPayments = useRef<any>(null);
  const [sqReady, setSqReady] = useState(false);
  const [sqFailed, setSqFailed] = useState(false);
  const [sqApplePay, setSqApplePay] = useState(false);
  const [sqPaying, setSqPaying] = useState(false);

  useEffect(() => {
    if (!squareOnly || !squareApp) return;
    let cancelled = false;
    (async () => {
      try {
        if (!(window as any).Square) {
          await new Promise<void>((resolve, reject) => {
            const script = document.createElement("script");
            script.src = "https://web.squarecdn.com/v1/square.js";
            script.onload = () => resolve();
            script.onerror = () => reject(new Error("square.js"));
            document.head.appendChild(script);
          });
        }
        const payments = (window as any).Square.payments(squareApp.appId, squareApp.locationId);
        const card = await payments.card({
          style: {
            ".input-container": { borderRadius: "8px", borderColor: "#d8d4cb" },
            ".input-container.is-focus": { borderColor: "#111" },
            input: { fontSize: "16px" },
          },
        });
        if (cancelled || !sqCardRef.current) return;
        await card.attach(sqCardRef.current);
        sqPayments.current = payments;
        sqCard.current = card;
        setSqReady(true);
      } catch {
        if (!cancelled) setSqFailed(true);
      }
    })();
    return () => {
      cancelled = true;
      try {
        sqCard.current?.destroy?.();
      } catch {
        /* nothing to tear down */
      }
      sqCard.current = null;
    };
    // Once per page: the card field belongs to the page, not to a render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [squareOnly, squareApp?.appId]);

  // No timer that gives up on Square: on a slow connection it fired before the
  // card field arrived and took Express checkout away for good. Pay is never
  // disabled, and pressed before the card field is ready it goes to Square's
  // own page; "Or pay on Square's secure page" is always there.

  /** Sends a token and the details to the server; goes to the thank-you page. */
  const chargeToken = async (body: FormData, token: string): Promise<boolean> => {
    body.set("mode", "pay");
    body.set("sourceId", token);
    body.set("expectedCents", String(cart.totalCents));
    try {
      const response = await fetch(`/checkout/square${window.location.search}`, { method: "POST", body });
      const payload = (await response.json()) as { ok?: boolean; orderId?: string; error?: string };
      if (!response.ok || !payload.ok || !payload.orderId) {
        setPayError(payload.error ?? "The payment could not be completed. Nothing has been charged.");
        return false;
      }
      window.location.href = `/thanks?order=${payload.orderId}`;
      return true;
    } catch {
      // The answer was lost, not necessarily the payment: never invite a second charge.
      setPayError("We could not confirm your payment. Please check your email for a receipt before trying again, or contact hello@blackreaper.us.");
      return false;
    }
  };

  const payOnSite = async () => {
    (window as any).__sqDebug = { at: "payOnSite", card: Boolean(sqCard.current), paying: sqPaying, errors: Object.keys(clientErrors) };
    if (sqPaying) return;
    setSubmitted(true);
    if (Object.keys(clientErrors).length > 0) {
      // Never silent: say what is missing, then take them to it.
      setPayError("Please complete the highlighted delivery details, then press Pay again.");
      window.setTimeout(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(), 50);
      return;
    }
    if (!sqCard.current && !sqCashToken) {
      // The card field is not usable in this browser: Square's own page always is.
      (window as any).__sqDebug.fallback = "no card";
      await payWithSquare();
      return;
    }
    setPayError(null);
    setSqPaying(true);
    if (sqCashToken) {
      // Cash App already approved this amount; pay with it, not the card.
      if (!(await chargeToken(detailsFromForm(), sqCashToken))) {
        setSqCashToken(null);
        setSqPaying(false);
      }
      return;
    }
    try {
      const body = detailsFromForm();
      const fullName = String(body.get("name") ?? "");
      const [givenName, ...rest] = fullName.split(" ");
      const result = await sqCard.current.tokenize({
        amount: (cart.totalCents / 100).toFixed(2),
        currencyCode: cart.currency.toUpperCase(),
        intent: "CHARGE",
        // Required by Square's buyer verification: without these two every card
        // is refused before it is charged ("customerInitiated is required").
        customerInitiated: true,
        sellerKeyedIn: false,
        billingContact: {
          givenName,
          familyName: rest.join(" "),
          email: String(body.get("email") ?? ""),
          addressLines: [String(body.get("address1") ?? "")],
          city: String(body.get("city") ?? ""),
          state: String(body.get("region") ?? ""),
          postalCode: String(body.get("postalCode") ?? ""),
          countryCode: String(body.get("country") ?? "US") || "US",
        },
      });
      (window as any).__sqDebug.tokenize = result.status;
      if (result.status !== "OK" || !result.token) {
        setPayError(
          result.errors?.[0]?.message
            ? `${String(result.errors[0].message).replace(/[.\s]*$/, "")}. Nothing has been charged.`
            : "Please check the card number, expiry date and CVV. Nothing has been charged.",
        );
        setSqPaying(false);
        return;
      }
      if (!(await chargeToken(body, result.token))) setSqPaying(false);
    } catch (error) {
      (window as any).__sqDebug.thrown = String(error);
      // The card field failed in this browser: Square's own page takes over.
      setSqPaying(false);
      await payWithSquare();
    }
  };

  /* Apple Pay and Google Pay: the wallet hands back who and where, so nothing
     is typed. Built again when the total moves, so the sheet always shows the
     price on screen. */
  useEffect(() => {
    if (!squareOnly || !squareApp || !sqReady || !sqPayments.current) return;
    let cancelled = false;
    const payments = sqPayments.current;
    // Every wallet built for an older total is destroyed, so no stale button
    // can charge the old amount.
    const made: any[] = [];
    const request = payments.paymentRequest({
      countryCode: "US",
      currencyCode: cart.currency.toUpperCase(),
      total: { amount: (cart.totalCents / 100).toFixed(2), label: store.name },
      requestShippingContact: true,
    });
    const fromWallet = async (result: any) => {
      if (result?.status !== "OK" || !result.token) {
        if (result?.status !== "Cancel") setPayError(result?.errors?.[0]?.message ?? "The wallet payment was not completed. Nothing has been charged.");
        return;
      }
      const contact = result.details?.shipping?.contact ?? result.details?.billing ?? {};
      const typed = formRef.current ? new FormData(formRef.current) : null;
      const pick = (v: unknown, name: string) => String(v ?? "") || String(typed?.get(name) ?? "");
      const body = new FormData();
      body.set("source", "wallet");
      body.set("name", [contact.givenName, contact.familyName].filter(Boolean).join(" "));
      body.set("email", pick(contact.email, "email"));
      body.set("phone", pick(contact.phone, "phone"));
      body.set("address1", pick((contact.addressLines ?? [])[0], "address1"));
      body.set("address2", pick((contact.addressLines ?? [])[1], "address2"));
      body.set("city", pick(contact.city, "city"));
      body.set("region", pick(contact.state, "region"));
      body.set("postalCode", pick(contact.postalCode, "postalCode"));
      body.set("country", String(contact.countryCode ?? "US") || "US");
      if (!String(body.get("name"))) body.set("name", `${typed?.get("firstName") ?? ""} ${typed?.get("lastName") ?? ""}`.trim());
      setPayError(null);
      setSqPaying(true);
      if (!(await chargeToken(body, result.token))) setSqPaying(false);
    };
    (async () => {
      try {
        const google = await payments.googlePay(request);
        made.push(google);
        if (cancelled || !sqGoogleRef.current) return;
        sqGoogleRef.current.innerHTML = "";
        await google.attach(sqGoogleRef.current, { buttonColor: "black", buttonSizeMode: "fill", buttonType: "long" });
        if (cancelled) return;
        sqGoogleRef.current.onclick = async (event) => {
          event.preventDefault();
          if (busyNow.current) return;
          await fromWallet(await google.tokenize());
        };
      } catch {
        /* this browser has no Google Pay; nothing is drawn */
      }
      // Afterpay, only when Square says this account and total qualify.
      try {
        const after = await payments.afterpayClearpay(request);
        made.push(after);
        after.addEventListener("afterpay_shippingaddresschanged", () => ({
          shippingOptions: [
            {
              id: "free",
              label: "Free shipping",
              amount: "0.00",
              total: (cart.totalCents / 100).toFixed(2),
              taxLineItems: [{ label: "Tax", amount: "0.00" }],
            },
          ],
        }));
        if (!cancelled && sqAfterRef.current) {
          sqAfterRef.current.innerHTML = "";
          await after.attach(sqAfterRef.current);
          if (cancelled) return;
          sqAfterRef.current.onclick = async (event) => {
            event.preventDefault();
            if (busyNow.current) return;
            await fromWallet(await after.tokenize());
          };
          setSqAfter(true);
        }
      } catch {
        if (!cancelled) setSqAfter(false);
      }
      try {
        const apple = await payments.applePay(request);
        if (cancelled) return;
        sqApple.current = {
          tokenize: async () => {
            await fromWallet(await apple.tokenize());
          },
        };
        setSqApplePay(true);
      } catch {
        sqApple.current = null;
        setSqApplePay(false);
      }
    })();
    return () => {
      cancelled = true;
      for (const w of made) Promise.resolve(w?.destroy?.()).catch(() => undefined);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [squareOnly, sqReady, cart.totalCents]);

  /**
   * Cash App Pay, under the card. Cash App does not hand back an address, so
   * it pays for the details typed above. On a phone the customer leaves for
   * the Cash App and comes back to this page, which is reloaded by then: the
   * typed details are kept in this tab for that trip and put back.
   */
  const sqCashRef = useRef<HTMLDivElement>(null);
  // Read by the wallet buttons' own click handlers, which outlive renders.
  const busyNow = useRef(false);
  busyNow.current = sqPaying;
  // The listener lives across renders; it must read today's errors, not the first render's.
  const clientErrorsNow = useRef(clientErrors);
  clientErrorsNow.current = clientErrors;
  const [sqCash, setSqCash] = useState(false);
  const CASH_KEY = "gb-co-cashapp-details";
  // Approved in Cash App before the delivery details were typed: kept, and Pay uses it.
  const [sqCashToken, setSqCashToken] = useState<string | null>(null);
  useEffect(() => {
    if (!squareOnly || !squareApp || !sqReady || !sqPayments.current) return;
    let cancelled = false;
    const payments = sqPayments.current;
    // Put back what was typed before a trip to the Cash App.
    try {
      const saved = sessionStorage.getItem(CASH_KEY);
      if (saved && formRef.current) {
        const fields = JSON.parse(saved) as Record<string, string>;
        for (const [name, value] of Object.entries(fields)) {
          const input = formRef.current.elements.namedItem(name) as HTMLInputElement | null;
          if (input && "value" in input && !input.value) {
            input.value = value;
            onField(name, value);
          }
        }
      }
    } catch {
      /* nothing kept */
    }
    let cashMade: any = null;
    (async () => {
      try {
        const request = payments.paymentRequest({
          countryCode: "US",
          currencyCode: cart.currency.toUpperCase(),
          total: { amount: (cart.totalCents / 100).toFixed(2), label: store.name },
        });
        const cash = await payments.cashAppPay(request, { redirectURL: window.location.href, referenceId: `cart-${cart.totalCents}` });
        cashMade = cash;
        report("cash", { at: "created", total: cart.totalCents, returning: /cash|square/i.test(document.referrer) || location.search.length > 0 });
        if (cancelled || !sqCashRef.current) return;
        sqCashRef.current.innerHTML = "";
        await cash.attach(sqCashRef.current, { shape: "semiround", width: "full", size: "medium" });
        if (cancelled) return;
        cash.addEventListener("ontokenization", async (event: any) => {
          const { tokenResult, error } = event.detail ?? {};
          report("cash", { at: "tokenization", status: tokenResult?.status ?? null, token: Boolean(tokenResult?.token), error: error ? String(error?.message ?? error) : null, cancelled, missing: Object.keys(clientErrorsNow.current) });
          if (error || tokenResult?.status !== "OK" || !tokenResult?.token) {
            if (tokenResult?.status !== "Cancel") setPayError("The Cash App payment was not completed. Nothing has been charged.");
            return;
          }
          setSubmitted(true);
          if (Object.keys(clientErrorsNow.current).length > 0) {
            setSqCashToken(tokenResult.token);
            setPayError(null);
            formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
            return;
          }
          setPayError(null);
          setSqPaying(true);
          const ok = await chargeToken(detailsFromForm(), tokenResult.token);
          report("cash", { at: "charged", ok });
          if (ok) {
            try {
              sessionStorage.removeItem(CASH_KEY);
            } catch {
              /* fine */
            }
          } else setSqPaying(false);
        });
        setSqCash(true);
      } catch (e) {
        report("cash", { at: "unavailable", error: String((e as any)?.message ?? e) });
        if (!cancelled) setSqCash(false);
      }
    })();
    return () => {
      cancelled = true;
      // Cash App cannot change its amount: the old one goes, a new one is built.
      Promise.resolve(cashMade?.destroy?.()).catch(() => undefined);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [squareOnly, sqReady, cart.totalCents]);
  /** Keeps the typed details for the trip to the Cash App and back. */
  const keepForCashApp = () => {
    try {
      const body = new FormData(formRef.current!);
      const fields: Record<string, string> = {};
      body.forEach((value, key) => {
        if (typeof value === "string" && value) fields[key] = value;
      });
      sessionStorage.setItem(CASH_KEY, JSON.stringify(fields));
    } catch {
      /* private mode: the desktop QR flow does not need it */
    }
  };

  const payWithSquare = async () => {
    if (squareBusy) return;
    setSubmitted(true);
    if (Object.keys(clientErrors).length > 0) {
      formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
      return;
    }
    setPayError(null);
    setSquareBusy(true);
    try {
      const body = detailsFromForm();
      const response = await fetch(`/checkout/square${window.location.search}`, { method: "POST", body });
      const payload = (await response.json()) as { url?: string; error?: string };
      if (!response.ok || !payload.url) {
        setPayError(payload.error ?? "That could not be started. Nothing has been charged.");
        setSquareBusy(false);
        return;
      }
      window.location.href = payload.url;
    } catch {
      setPayError("That could not be reached. Nothing has been charged. Please try again.");
      setSquareBusy(false);
    }
  };

  /* No intent, no form. A page that cannot take money does not draw a box
     that looks like it can. */
  if ((!paymentsReady || !publishableKey) && !squareOnly && !preview) {
    const stopped = (
      <div>
        <h2 className={cn.h2} style={buddy ? undefined : { marginTop: 0 }}>
          Checkout
        </h2>
        <div className={cn.alert}>
          {paymentsMessage ?? "Payments are not available right now."} Nothing can be charged, so
          please do not enter any card details.
        </div>
        {trust}
      </div>
    );
    if (!shell) return stopped;
    return (
      <div className="gb-co-split">
        <div className="gb-co__pane">
          <div className="gb-co__pane-in">
            {chrome?.header}
            {stopped}
            {/* The summary lives in the right-hand rail, which a phone does
                not have — so on a phone this page was the error and nothing
                else: no product, no price, no total. Whatever the state of
                the card form, somebody must always be able to see what they
                are here to buy. */}
            <details className="gb-co__msum" open>
              <summary>
                <svg className="gb-co__msum-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9.5l6 6 6-6" /></svg>
                Order summary
                <span className="gb-co__msum-total">{money(total)}</span>
              </summary>
              <div className="gb-co__msum-body">{summary}</div>
            </details>
          </div>
          {chrome?.footer}
        </div>
        <aside className="gb-co__rail" aria-label="Order summary">
          <div className="gb-co__rail-in">{summary}</div>
        </aside>
      </div>
    );
  }

  /* Wallets. Mounted always so Stripe can answer, shown only once it has said
     this browser has one — and rendered outside the form, above everything,
     because someone holding a phone with Apple Pay should be finished before
     they have read a single label. */
  /**
   * PayPal, Pay Later and Venmo.
   *
   * Their own SDK, their own window, their own money — nothing about this
   * goes through Stripe. The script is loaded once and only when the store
   * actually has PayPal connected, so a store without it pays nothing for
   * the privilege.
   *
   * The amount is never sent from here. The server prices the cart on both
   * calls, so what the buyer approves inside PayPal is what the cart says and
   * not what a tampered page claims.
   */
  const paypalRef = useRef<HTMLDivElement>(null);
  const paypalDone = useRef(false);
  const [paypalError, setPaypalError] = useState<string | null>(null);

  useEffect(() => {
    if (!paypalClientId || paypalDone.current) return;
    const host = paypalRef.current;
    if (!host) return;
    paypalDone.current = true;

    const params = new URLSearchParams({
      "client-id": paypalClientId,
      currency: (cart.currency || "USD").toUpperCase(),
      components: "buttons",
      // Pay Later is the reason this is worth having: instalments for US
      // customers, which this merchant's Stripe account cannot offer.
      "enable-funding": "venmo,paylater",
      "disable-funding": "card",
    });

    const src = `https://www.paypal.com/sdk/js?${params}`;
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${src}"]`);
    const script = existing ?? document.createElement("script");

    const render = () => {
      const sdk = (window as any).paypal;
      if (!sdk?.Buttons || !host.isConnected) return;
      try {
        sdk
          .Buttons({
            style: { layout: "vertical", shape: "pill", height: 48, label: "paypal", tagline: false },
            createOrder: async () => {
              const response = await fetch("/checkout/paypal", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ step: "create" }),
              });
              const payload = (await response.json()) as { id?: string; error?: string };
              if (!response.ok || !payload.id) throw new Error(payload.error ?? "PayPal could not start.");
              return payload.id;
            },
            onApprove: async (data: { orderID: string }) => {
              const response = await fetch("/checkout/paypal", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ step: "capture", orderID: data.orderID }),
              });
              const payload = (await response.json()) as { ok?: boolean; orderId?: string; error?: string };
              if (!response.ok || !payload.ok || !payload.orderId) {
                setPaypalError(payload.error ?? "PayPal could not take the payment. Nothing has been charged.");
                return;
              }
              window.location.href = `/thanks?order=${encodeURIComponent(payload.orderId)}`;
            },
            onError: () => {
              setPaypalError("PayPal could not be reached. Nothing has been charged — try a card instead.");
            },
            // Closing the PayPal window is not an error and must not look
            // like one. Nothing was charged; say nothing.
            onCancel: () => setPaypalError(null),
          })
          .render(host)
          .catch(() => undefined);
      } catch {
        /* the SDK refused to draw; the card form below is untouched */
      }
    };

    if (existing && (window as any).paypal) {
      render();
      return;
    }
    script.src = src;
    script.async = true;
    script.addEventListener("load", render);
    script.addEventListener("error", () =>
      setPaypalError(null /* silent: a blocked SDK must not shout at a customer */),
    );
    if (!existing) document.head.appendChild(script);
  }, [paypalClientId, cart.currency]);

  const priorityMoney = (cents: number) =>
    new Intl.NumberFormat("en-US", { style: "currency", currency: cart.currency || "USD" }).format(cents / 100);

  const express = squareOnly ? (
    squareApp && !sqFailed ? (
      <>
        <section className={buddy ? "gb-co__express" : undefined} aria-label="Express checkout">
          <p className={buddy ? "gb-co__express-lead" : undefined} style={buddy ? undefined : { textAlign: "center" }}>
            Express checkout
          </p>
          <div className={buddy ? "gb-co__express-grid" : undefined}>
            {sqApplePay ? (
              <button
                type="button"
                className="gb-co__applepay"
                aria-label="Pay with Apple Pay"
                disabled={sqPaying}
                onClick={() => { if (!busyNow.current) void sqApple.current?.tokenize(); }}
              />
            ) : null}
            <div className={buddy ? "gb-co__express-row" : undefined} ref={sqGoogleRef} />
            <div className="gb-co__cashapp" ref={sqCashRef} hidden={!sqCash} onPointerDownCapture={keepForCashApp} />
            <div className="gb-co__afterpay" ref={sqAfterRef} hidden={!sqAfter} />
          </div>
          {sqCashToken ? (
            <p className="gb-co__express-ok" role="status">
              Cash App approved. Fill in your delivery details below and press Pay.
            </p>
          ) : null}
          {payError && !squareOnly ? (
            <p className="gb-co__express-err" role="alert">
              {payError}
            </p>
          ) : null}
        </section>
        {buddy ? <PriorityRow cart={cart} money={priorityMoney} locked={false} /> : null}
        <div className={buddy ? "gb-co__or" : undefined} style={buddy ? undefined : { textAlign: "center", margin: "18px 0" }}>
          OR
        </div>
      </>
    ) : null
  ) : (
    <>
      {/* The space is held from the first paint. Hiding it until Stripe
          answered meant the page visibly jumped when the wallets arrived —
          and when they were slow, it looked like nothing was coming at all.
          It collapses only once Stripe has actually said there are none. */}
      <section
        className={buddy ? "gb-co__express" : undefined}
        style={walletsAnswered && !wallets && !paypalClientId && !bnpl ? { display: "none" } : undefined}
        aria-label="Express checkout"
      >
        <p className={buddy ? "gb-co__express-lead" : undefined} style={buddy ? undefined : { textAlign: "center" }}>
          Express checkout
        </p>
        <div className={buddy ? "gb-co__express-grid" : undefined}>
          <div
            className={buddy ? "gb-co__express-row" : undefined}
            data-waiting={wallets ? undefined : "1"}
            ref={walletRef}
          />
          {/* Our own, next to theirs: the same shape and the same height, for
              the customer who is not going to use a wallet and should not
              have to scroll to work that out. It does not pay anything — it
              takes them to the card fields and opens them. */}
          {/* PayPal's own buttons — PayPal, Pay Later and Venmo. Rendered by
              their SDK, so they look exactly like the ones people already
              know, and they are only here when the store has PayPal
              connected. */}
          {paypalClientId ? <div className="gb-co__paypal" ref={paypalRef} /> : null}
          {/* Klarna and Affirm: pay over time, next to Apple Pay and PayPal.
              Tapping one with the delivery details still empty does not start
              anything — it takes them to the first missing field, because the
              order needs somewhere to ship to. */}
          {/* Three pills under Apple Pay: Klarna, Affirm, card. Same height,
              same width, same fully rounded shape. */}
          {bnpl ? (
            <div className="gb-co__bnplrow">
              <button
                type="button"
                className={`gb-co__pill gb-co__pill--klarna${expressPick === "klarna" ? " gb-co__pill--lit" : ""}`}
                onClick={() => void payInstallments("klarna")}
                disabled={working || bnplBusy !== null}
                aria-label="Pay over time with Klarna"
                data-busy={bnplBusy === "klarna" ? "1" : undefined}
              >
                <KlarnaMark height="30px" />
              </button>
              <button
                type="button"
                className={`gb-co__pill gb-co__pill--affirm${expressPick === "affirm" ? " gb-co__pill--lit" : ""}`}
                onClick={() => void payInstallments("affirm")}
                disabled={working || bnplBusy !== null}
                aria-label="Pay over time with Affirm"
                data-busy={bnplBusy === "affirm" ? "1" : undefined}
              >
                <AffirmMark tone="white" height="24px" />
              </button>
              <button type="button" className="gb-co__pill gb-co__pill--card" onClick={goToCard} aria-label="Pay with card">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                  <rect x="2.5" y="5" width="19" height="14" rx="2.6" />
                  <path d="M2.5 9.5h19" />
                </svg>
                <span>Card</span>
              </button>
            </div>
          ) : null}
          {buddy && !bnpl ? (
            <button type="button" className="gb-co__express-card" onClick={goToCard}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <rect x="2.5" y="5" width="19" height="14" rx="2.6" />
                <path d="M2.5 9.5h19" />
              </svg>
              Pay with card
            </button>
          ) : null}
        </div>
        {paypalError ? (
          <p className="gb-co__express-err" role="alert">
            {paypalError}
          </p>
        ) : null}
        {buddy ? (
          <p className="gb-co__express-note">
            Pay with the card already on your phone — your address comes with it, so there is
            nothing else to type.
          </p>
        ) : null}
      </section>
      {buddy ? <PriorityRow cart={cart} money={priorityMoney} locked={false} /> : null}
      <div
        className={buddy ? "gb-co__or" : undefined}
        style={
          walletsAnswered && !wallets && !paypalClientId && !bnpl
            ? { display: "none" }
            : buddy
              ? undefined
              : { textAlign: "center", margin: "18px 0" }
        }
      >
        OR
      </div>
    </>
  );

  const section = (title: string, note: string | null, children: React.ReactNode) => (
    <section className={buddy ? "gb-co__sec" : undefined} style={buddy ? undefined : { marginTop: 26 }}>
      <h2 className={cn.h2} style={buddy ? undefined : { marginTop: 0 }}>
        {title}
      </h2>
      {note ? <p className={buddy ? "gb-co__secure" : cn.note}>{note}</p> : null}
      {children}
    </section>
  );

  const form = (
    <form
      ref={formRef}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void (squareOnly ? (squareApp && !sqFailed ? payOnSite() : payWithSquare()) : pay());
      }}
    >
      {section(
        "Delivery",
        "Where the order goes, and where the receipt goes.",
        <>
          <ContactFields cn={cn} shownError={shownError} onField={onField} onBlur={onBlur} />
          {store.consent ? (
            <label
              className={cn.check}
              style={buddy ? undefined : { display: "flex", gap: 10, alignItems: "center", fontSize: 16, marginBottom: 14 }}
            >
              <input
                type="checkbox"
                name="consent"
                style={buddy ? undefined : { width: 20, height: 20 }}
                onChange={(event) => onField("consent", event.currentTarget.checked ? "on" : "")}
              />
              Email me with news and offers
            </label>
          ) : null}
          <div style={{ height: 9 }} />
          <DeliveryFields
            cn={cn}
            store={store}
            values={values}
            shownError={shownError}
            onField={onField}
            onBlur={onBlur}
          />
          {buddy ? <MapCard values={values} /> : null}
        </>,
      )}

      {section(
        "Payment",
        "All transactions are secure and encrypted.",
        squareOnly ? (
          <>
            <div ref={paymentRef} style={{ scrollMarginTop: 12 }} />
            {payError || (serverMessage && !serverField) ? (
              <div className={cn.alert} style={{ marginTop: 16, marginBottom: 0 }} role="alert">
                {payError ?? serverMessage}
              </div>
            ) : null}
            {squareApp && !sqFailed ? (
              /* The card box, where Stripe's used to be: Square's field in a
                 white card, with the waiting state laid over it until it is
                 ready. */
              <div className={buddy ? "gb-co__card" : undefined} style={{ position: "relative", minHeight: buddy ? undefined : 120 }}>
                <div ref={sqCardRef} />
                {!sqReady ? (
                  <div className="gb-co__card--wait" style={{ position: "absolute", inset: 0, background: "#fff", borderRadius: 8 }} aria-live="polite">
                    <span className="gb-co__skel" />
                  </div>
                ) : null}
              </div>
            ) : null}
            <button
              className={buddy ? "gb-co__pay" : cn.btn}
              type="submit"
              /* Never disabled while waiting for the card field: pressed before
                 it is ready, Pay goes to Square's own page instead. */
              disabled={sqPaying || squareBusy}
              aria-busy={sqPaying || squareBusy || undefined}
              style={buddy ? undefined : { width: "100%", marginTop: 18, opacity: sqPaying || squareBusy ? 0.6 : 1 }}
            >
              {sqPaying || squareBusy ? (
                <>
                  {buddy ? <span className="gb-co__spin" aria-hidden="true" /> : null}
                  {sqPaying ? "Paying…" : "One moment…"}
                </>
              ) : (
                `Pay ${money(total)}`
              )}
            </button>
            <p className={cn.note}>
              {squareApp && !sqFailed
                ? "Card details go straight to Square. They never touch this store."
                : "You finish on Square's secure payment page. Card details never touch this store."}
            </p>
            {trust}
          </>
        ) : (
        <>
          <div ref={paymentRef} style={{ scrollMarginTop: 12 }} />
          {/* Stripe mounts into the box below. It is never hidden — an element
              with no size measures wrong — so while the secret is on its way
              the waiting state is laid over the top of it. */}
          <div className={buddy ? "gb-co__card" : undefined} style={{ position: "relative", minHeight: buddy ? undefined : 200 }}>
            <div ref={cardRef} />
            {!ready ? (
              <div
                className="gb-co__card--wait"
                style={{ position: "absolute", inset: 0, background: "#fff", borderRadius: 8 }}
                aria-live="polite"
              >
                {intentError ? intentError : <span className="gb-co__skel" />}
              </div>
            ) : null}
          </div>

          {/* Stripe's own words, under Stripe's own fields — a declined card is
              about what is in that box, not about the page. */}
          {payError || intentError || (serverMessage && !serverField) ? (
            <div className={cn.alert} style={{ marginTop: 16, marginBottom: 0 }} role="alert">
              {payError ?? serverMessage}
            </div>
          ) : null}

          {repriced ? (
            <div className={cn.alert} style={{ marginTop: 16 }}>
              Your total is now {money(total)}. Press Pay — or tap Apple Pay / Google Pay — once more to
              be charged that amount. Nothing has been charged yet.
            </div>
          ) : null}

          <button
            className={buddy ? "gb-co__pay" : cn.btn}
            type="submit"
            disabled={!ready || working || Boolean(intentError)}
            aria-busy={working || undefined}
            style={buddy ? undefined : { width: "100%", marginTop: 18, opacity: ready && !working ? 1 : 0.6 }}
          >
            {working ? (
              <>
                {buddy ? <span className="gb-co__spin" aria-hidden="true" /> : null}
                Paying…
              </>
            ) : (
              "Pay now"
            )}
          </button>

          <p className={cn.note}>Card details go straight to Stripe. They never touch this store.</p>
          {trust}
        </>
        ),
      )}
    </form>
  );

  if (!shell) {
    return (
      <>
        {express}
        {form}
      </>
    );
  }

  /**
   * Off for the Reaper.
   *
   * The card draws a percentage — 5 to 30 — and writes it over whatever code
   * the cart already has. This shop's discounts are in dollars, and its live
   * code is $20 off, so a customer who scratched a 5 on a $199 order had $20
   * quietly turned into $9.95 and would have been right to be angry about it.
   * An untested giveaway is not a launch-day feature.
   */
  // Black Reaper sells one offer only: 50% off the second one, priced into the
  // bundles (Alex, 2026-10-19: "get the $31 off out of there"). No claim card.
  const scratch = isReaperSkin(store.slug) ? null : (
    <ScratchCard
      odds={scratchOdds}
      applied={cart.discount?.code ?? null}
      locked={false}
      logoUrl={store.logoUrl}
    />
  );

  /**
   * The right-hand column, on a screen wide enough to have one: what is being
   * bought, the discount, the totals, the card, then the suggestions.
   */
  const rail = (
    <>
      {summary}
      {under}
    </>
  );

  /**
   * A phone is a different order of business, and he is right that the old one
   * was not a converting one: wallets, then a wall of fields, with the cart,
   * the discount and the card marooned somewhere below the fold.
   *
   * So on a phone the page reads: the wallets, then the scratch card while
   * the mood is good, then a small folded summary carrying the discount box,
   * then the details, then the card — and it ends on the green button. There
   * is nothing underneath it to scroll to, which is the point.
   *
   * Both copies of the card exist in the markup and CSS shows one; the card
   * asks the server for nothing until it is touched, so the copy nobody can
   * see costs nothing and draws nothing.
   */
  return (
    <div className="gb-co-split">
      <div className="gb-co__pane">
        <div className="gb-co__pane-in">
          {chrome?.header}
          {express}
          {/* The card sits under the wallets on every screen. It used to be
              duplicated — one copy here and one in the right-hand column —
              and a stylesheet ordering slip showed both at once on a desktop.
              There is one now, in the place he asked for it. */}
          {scratch}
          {/* Open, not folded. A summary someone has to tap to see is a
              summary most people never see, and on a phone that is the only
              place the cart and the discount box exist at all. */}
          <details className="gb-co__msum" open>
            <summary>
              <svg className="gb-co__msum-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 9.5l6 6 6-6" /></svg>
              Order summary
              <span className="gb-co__msum-total">{money(total)}</span>
            </summary>
            <div className="gb-co__msum-body">{summary}</div>
          </details>
          {/* The add-ons live in the right-hand column on a desk; a phone has
              none, so they come here too (one copy shows at each size). */}
          <div className="gb-co__under-m">{under}</div>
          {form}
        </div>
        {chrome?.footer}
      </div>
      <aside className="gb-co__rail" aria-label="Order summary">
        <div className="gb-co__rail-in">{rail}</div>
      </aside>
    </div>
  );
}
