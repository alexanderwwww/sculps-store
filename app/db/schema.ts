/**
 * Kerberos / Shop Admin — database schema.
 *
 * One database, many stores. Every row that belongs to a storefront carries
 * storeId, so nothing bleeds between stores.
 *
 * Money is always integer cents. Never floats.
 * Percent-saved is never stored — it is calculated from price vs compare-at.
 */
import {
  pgTable,
  text,
  integer,
  boolean,
  timestamp,
  jsonb,
  uuid,
  index,
  uniqueIndex,
  real,
  primaryKey,
} from "drizzle-orm/pg-core";
import { relations, sql } from "drizzle-orm";

/* ------------------------------------------------------------------ stores */

export const stores = pgTable("stores", {
  id: uuid("id").primaryKey().defaultRandom(),
  /** short key used in the admin switcher and in URLs, e.g. "gk" */
  slug: text("slug").notNull().unique(),
  name: text("name").notNull(),
  /** the customer-facing domain this store answers on */
  domain: text("domain").notNull().unique(),
  currency: text("currency").notNull().default("USD"),
  timezone: text("timezone").notNull().default("America/New_York"),
  /** where the store itself sits, so Live View can fly a sale home to it */
  lat: real("lat"),
  lon: real("lon"),
  contactEmail: text("contact_email"),
  /** what shows on the customer's card statement */
  statementDescriptor: text("statement_descriptor"),
  /** sender for transactional email, on this store's own domain */
  emailFrom: text("email_from"),
  /** brand colour used by the admin switcher dot */
  color: text("color").notNull().default("#4CAF7D"),
  /** sales tax rate as a decimal, e.g. 0.0875 */
  taxRate: real("tax_rate").notNull().default(0),
  /** next order number for this store */
  orderSeq: integer("order_seq").notNull().default(1001),

  /* Business address — invoices and tax */
  legalName: text("legal_name"),
  address1: text("address1"),
  city: text("city"),
  region: text("region"),
  postalCode: text("postal_code"),
  /** ISO-2, the same vocabulary the checkout and Meta use */
  country: text("country"),
  phone: text("phone"),

  /* Taxes */
  /** automatic | manual */
  taxMode: text("tax_mode").notNull().default("manual"),
  pricesIncludeTax: boolean("prices_include_tax").notNull().default(false),
  taxOnShipping: boolean("tax_on_shipping").notNull().default(false),

  /* Shipping */
  shipFlatCents: integer("ship_flat_cents").notNull().default(0),
  shipFreeOverCents: integer("ship_free_over_cents"),
  shipEstimate: text("ship_estimate"),
  shipAlwaysFree: boolean("ship_always_free").notNull().default(true),
  shipEtaOnProduct: boolean("ship_eta_on_product").notNull().default(true),

  /* Checkout */
  /** full | last */
  checkoutNameMode: text("checkout_name_mode").notNull().default("full"),
  /** optional | required | hidden */
  checkoutPhoneMode: text("checkout_phone_mode").notNull().default("optional"),
  /** hidden | optional | required */
  checkoutCompanyMode: text("checkout_company_mode").notNull().default("hidden"),
  checkoutConsent: boolean("checkout_consent").notNull().default(true),
  checkoutCaptureAbandoned: boolean("checkout_capture_abandoned").notNull().default(true),
  /**
   * The automated customer emails for this store's own flows (recovery,
   * comeback, shipped, setup, review) in their branded form. Black Reaper's
   * stay off until Alex has read the previews and said send; every other
   * store keeps what it had.
   */
  emailFlowsOn: boolean("email_flows_on").notNull().default(true),
  checkoutTip: boolean("checkout_tip").notNull().default(false),
  /**
   * Package protection, priced by the store and never by the browser.
   * Null means this store does not sell it, and the row is not drawn at all.
   */
  packageProtectionCents: integer("package_protection_cents"),
  packageProtectionCopy: text("package_protection_copy"),
  /**
   * Priority shipping, priced by the store and never by the browser. Null
   * means this store does not offer it and no row is drawn at all.
   */
  priorityShipCents: integer("priority_ship_cents"),
  priorityShipCopy: text("priority_ship_copy"),

  /* Branding — emails and checkout only, never the storefront layout */
  logoUrl: text("logo_url"),
  faviconUrl: text("favicon_url"),
  brandColor: text("brand_color"),
  accentColor: text("accent_color"),

  /* Online Store → Preferences */
  seoTitle: text("seo_title"),
  metaDescription: text("meta_description"),
  socialImageUrl: text("social_image_url"),
  passwordEnabled: boolean("password_enabled").notNull().default(false),
  /** sha-256 of the storefront password; the plaintext is never stored */
  passwordHash: text("password_hash"),
  passwordMessage: text("password_message"),

  /* Email sender domain, verified through Resend */
  resendDomainId: text("resend_domain_id"),

  /*
   * Lead-capture pop-up (Mysterious Archive). The welcome discount percent is a
   * store setting, never decided by the browser. Default 10 — Alex sets the
   * exact % in Shop Admin. `welcomePopupEnabled` turns the pop-up off in one
   * toggle without a deploy.
   */
  welcomePopupEnabled: boolean("welcome_popup_enabled").notNull().default(true),
  welcomePopupPercent: integer("welcome_popup_percent").notNull().default(10),
  /**
   * Campaign layer (Mysterious Archive Black Friday): on/off, start/end, banner
   * and offer. Shape and rules in app/lib/ma-campaign.ts. Null = no campaign.
   */
  campaign: jsonb("campaign"),

  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/**
 * One lead from the storefront welcome pop-up — an email, a phone number, or
 * both. Separate from `customers` (which is order-derived and needs an email):
 * this keeps phone-only sign-ups too. Email sign-ups are also upserted into
 * `customers` with marketing consent so the existing flows see them.
 */
export const marketingSubscribers = pgTable(
  "marketing_subscribers",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    email: text("email"),
    phone: text("phone"),
    /** the welcome code they were shown */
    code: text("code"),
    consent: boolean("consent").notNull().default(true),
    source: text("source").notNull().default("popup"),
    city: text("city"),
    region: text("region"),
    country: text("country"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("marketing_subscribers_store_idx").on(t.storeId, t.createdAt)],
);

/** Manual per-state sales tax rates. Only read when taxMode = manual. */
export const taxRates = pgTable(
  "tax_rates",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** two-letter state code, e.g. OK */
    region: text("region").notNull(),
    /** decimal, e.g. 0.0875 */
    rate: real("rate").notNull(),
  },
  (t) => [uniqueIndex("tax_rates_store_region_idx").on(t.storeId, t.region)],
);

/**
 * Payment credentials live in their own table, one row per provider per store.
 * Deliberately separate: one frozen account must never take another store down,
 * and adding PayPal later must not touch orders or checkout.
 */
export const paymentProviders = pgTable(
  "payment_providers",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** "stripe" today; "paypal" / "manual" later */
    provider: text("provider").notNull(),
    label: text("label"),
    accountName: text("account_name"),
    /** publishable key is not secret */
    publishableKey: text("publishable_key"),
    /** encrypted at rest; master key lives in Cloudflare, never in the repo */
    secretKeyEnc: text("secret_key_enc"),
    webhookSecretEnc: text("webhook_secret_enc"),
    /** automatic | manual */
    capture: text("capture").notNull().default("automatic"),
    submitDisputeEvidence: boolean("submit_dispute_evidence").notNull().default(true),
    emailOnFailedPayment: boolean("email_on_failed_payment").notNull().default(false),
    isPrimary: boolean("is_primary").notNull().default(false),
    isBackup: boolean("is_backup").notNull().default(false),
    connectedAt: timestamp("connected_at", { withTimezone: true }),
  },
  (t) => [index("payment_providers_store_idx").on(t.storeId)],
);

export const metaConfig = pgTable("meta_config", {
  storeId: uuid("store_id")
    .primaryKey()
    .references(() => stores.id, { onDelete: "cascade" }),
  pixelId: text("pixel_id"),
  /** encrypted at rest */
  capiTokenEnc: text("capi_token_enc"),
  adAccountId: text("ad_account_id"),
  testEventCode: text("test_event_code"),
  lastTestAt: timestamp("last_test_at", { withTimezone: true }),
});

export const domains = pgTable(
  "domains",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    hostname: text("hostname").notNull().unique(),
    /** pending | connected */
    status: text("status").notNull().default("pending"),
    /** none | provisioning | active */
    ssl: text("ssl").notNull().default("none"),
    isPrimary: boolean("is_primary").notNull().default(false),
    /** null unless this domain is being transferred in to us */
    transferStep: integer("transfer_step"),
    /** Cloudflare zone id once the domain has been added there */
    cloudflareZoneId: text("cloudflare_zone_id"),
    /** the nameservers Cloudflare assigned; what he sets at his registrar */
    nameservers: jsonb("nameservers").notNull().default([]),
    /** Cloudflare Workers custom-domain record id once bound */
    cloudflareDomainId: text("cloudflare_domain_id"),
    verifiedAt: timestamp("verified_at", { withTimezone: true }),
    lastError: text("last_error"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("domains_store_idx").on(t.storeId)],
);

/* ---------------------------------------------------------------- products */

export const products = pgTable(
  "products",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    handle: text("handle").notNull(),
    title: text("title").notNull(),
    description: text("description").notNull().default(""),
    /** draft | active */
    status: text("status").notNull().default("draft"),
    supplierName: text("supplier_name"),
    supplierUrl: text("supplier_url"),
    /** what the product costs him, in cents — drives the live margin readout */
    costCents: integer("cost_cents"),
    /**
     * The product's own pictures, in the order they are shown. The first is
     * the thumbnail. Managed on the Products screen — the storefront's
     * carousel reads these, so changing a product's pictures is a product
     * task, not a theme task.
     */
    /*
     * `kind` marks a picture that is a made listing graphic — banner type,
     * callouts, arrows — rather than a photograph. It leads the gallery well
     * and thumbnails terribly, so the places that need a small clean picture
     * of the product can skip it.
     */
    images: jsonb("images")
      .$type<{ url: string; alt: string; kind?: "photo" | "graphic"; thumb?: string }[]>()
      .notNull()
      .default([]),
    /**
     * Mysterious Archive: a piece the catalogue hides (clothing, bags) still
     * opens by its own link when this is true. Off for everything else.
     */
    directLink: boolean("direct_link").notNull().default(false),
    /**
     * Mysterious Archive: true keeps an active piece out of the catalogue
     * (its photos did not pass the white cut-out check). direct_link still
     * opens it by its own URL.
     */
    archiveHidden: boolean("archive_hidden").notNull().default(false),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("products_store_handle_idx").on(t.storeId, t.handle)],
);

/**
 * A variant is a bundle option: "Buy 2 — most popular".
 * savedPercent is NOT a column. Change a price and every badge follows.
 */
export const variants = pgTable(
  "variants",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    productId: uuid("product_id")
      .notNull()
      .references(() => products.id, { onDelete: "cascade" }),
    label: text("label").notNull(),
    sublabel: text("sublabel"),
    priceCents: integer("price_cents").notNull(),
    compareAtCents: integer("compare_at_cents"),
    /**
     * The lowest price of the last 30 days (EU Omnibus). A campaign shows a
     * struck-through price only against this, never against compare-at.
     */
    referenceCents: integer("reference_cents"),
    sku: text("sku"),
    /** the picture shown on this option's card; the product's first photo when unset */
    imageUrl: text("image_url"),
    position: integer("position").notNull().default(0),
    isDefault: boolean("is_default").notNull().default(false),
    available: integer("available").notNull().default(0),
    committed: integer("committed").notNull().default(0),
    incoming: integer("incoming").notNull().default(0),
    lowStockThreshold: integer("low_stock_threshold").notNull().default(0),
  },
  (t) => [index("variants_product_idx").on(t.productId)],
);

/* ------------------------------------------------- pages, sections, blocks */

export const pages = pgTable(
  "pages",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /**
     * Which theme this page belongs to. Duplicating a theme copies its pages,
     * sections and blocks, so the copy can be edited without touching what is
     * live. Null only for rows seeded before themes existed.
     */
    themeId: uuid("theme_id"),
    /** product | standalone */
    kind: text("kind").notNull().default("standalone"),
    /** set when kind = product */
    productId: uuid("product_id").references(() => products.id, { onDelete: "cascade" }),
    title: text("title").notNull(),
    handle: text("handle").notNull(),
    /** rich text, only used by standalone pages like the refund policy */
    body: text("body").notNull().default(""),
    visible: boolean("visible").notNull().default(false),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("pages_theme_handle_idx").on(t.themeId, t.handle), index("pages_store_idx").on(t.storeId)],
);

/**
 * A section is one of the fifteen. Its `type` and `position` are written by
 * code at seed time and never changed from the admin — the admin may only edit
 * `values` and flip `hidden`. That is what stops a theme editor from ever
 * overwriting the developer's layout again.
 */
export const sections = pgTable(
  "sections",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    pageId: uuid("page_id")
      .notNull()
      .references(() => pages.id, { onDelete: "cascade" }),
    type: text("type").notNull(),
    position: integer("position").notNull(),
    /** { heading, subheading, body, image, ... } — shape defined in lib/sections.ts */
    values: jsonb("values").notNull().default({}),
    hidden: boolean("hidden").notNull().default(false),
  },
  (t) => [uniqueIndex("sections_page_position_idx").on(t.pageId, t.position)],
);

/** A repeating item inside a section: an FAQ row, a feature, a spec row. */
export const blocks = pgTable(
  "blocks",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    sectionId: uuid("section_id")
      .notNull()
      .references(() => sections.id, { onDelete: "cascade" }),
    position: integer("position").notNull().default(0),
    values: jsonb("values").notNull().default({}),
  },
  (t) => [index("blocks_section_idx").on(t.sectionId)],
);

/* ------------------------------------------------------------------ orders */

/**
 * Fulfilment: Unfulfilled → Ordered with supplier → Fulfilled. Cancelled is
 * for an order that never shipped and never will. Refunds are a payment fact
 * and live in paymentStatus, not here.
 */
export const ORDER_STATES = ["new", "ordered", "fulfilled", "refunded", "cancelled"] as const;
export type OrderState = (typeof ORDER_STATES)[number];

export const orders = pgTable(
  "orders",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "restrict" }),
    /** human number shown everywhere, e.g. 1084 */
    number: integer("number").notNull(),
    state: text("state").notNull().default("new"),

    customerName: text("customer_name").notNull(),
    email: text("email").notNull(),
    phone: text("phone"),
    address1: text("address1"),
    address2: text("address2"),
    city: text("city"),
    region: text("region"),
    postalCode: text("postal_code"),
    country: text("country").notNull().default("US"),
    lat: real("lat"),
    lon: real("lon"),

    subtotalCents: integer("subtotal_cents").notNull(),
    taxCents: integer("tax_cents").notNull().default(0),
    shippingCents: integer("shipping_cents").notNull().default(0),
    totalCents: integer("total_cents").notNull(),
    refundedCents: integer("refunded_cents").notNull().default(0),
    currency: text("currency").notNull().default("USD"),
    /** the code as it was typed at checkout, kept so the order explains itself */
    discountCode: text("discount_code"),
    discountCents: integer("discount_cents").notNull().default(0),
    /** what was charged for package protection on this order, in cents */
    protectionCents: integer("protection_cents").notNull().default(0),
    /** standard | priority — so the admin shows which orders were bought as priority */
    shippingMethod: text("shipping_method").notNull().default("standard"),

    paymentProvider: text("payment_provider"),
    paymentRef: text("payment_ref"),
    /** pending | paid | failed | partially_refunded | refunded — never paid by default */
    paymentStatus: text("payment_status").notNull().default("pending"),

    tracking: text("tracking"),
    carrier: text("carrier"),
    paidAt: timestamp("paid_at", { withTimezone: true }),
    fulfilledAt: timestamp("fulfilled_at", { withTimezone: true }),

    source: text("source"),
    campaign: text("campaign"),
    /** shared by the browser pixel and the server CAPI event so Meta dedupes */
    metaEventId: text("meta_event_id"),
    fbp: text("fbp"),
    fbc: text("fbc"),

    note: text("note").notNull().default(""),
    /** ticked the marketing box at checkout — never pre-ticked */
    /**
     * Whether the thank-you page's one-tap offer was shown, taken, declined
     * or refused by the bank. It lives on the order rather than in a side
     * table because an offer belongs to exactly one order and the page has to
     * know, on every load, whether it has already been answered.
     */
    upsellState: text("upsell_state"),
    marketingConsent: boolean("marketing_consent").notNull().default(false),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex("orders_store_number_idx").on(t.storeId, t.number),
    index("orders_store_created_idx").on(t.storeId, t.createdAt),
    index("orders_state_idx").on(t.state),
    /**
     * One order per payment. Two submits of the same intent used to race the
     * "does an order already exist?" read and both insert, leaving two rows
     * for one charge — and the webhook would mark whichever it found paid.
     * The database settles it: the second insert simply fails.
     */
    uniqueIndex("orders_payment_ref_idx")
      .on(t.paymentRef)
      // Real Stripe payments only: the simulated orders seeded for the Live
      // View demo all share one reference and are not payments at all.
      .where(sql`${t.paymentRef} like 'pi_%'`),
    // One order per Square order, so the return page and the scheduled check
    // can never both create the order for the same payment.
    uniqueIndex("orders_square_ref_idx")
      .on(t.paymentRef)
      .where(sql`${t.paymentProvider} = 'square' and ${t.paymentRef} not like 'square:pending:%'`),
  ],
);

export const orderItems = pgTable(
  "order_items",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    orderId: uuid("order_id")
      .notNull()
      .references(() => orders.id, { onDelete: "cascade" }),
    variantId: uuid("variant_id").references(() => variants.id, { onDelete: "set null" }),
    /** copied at purchase time so history survives a price change */
    title: text("title").notNull(),
    label: text("label").notNull(),
    unitPriceCents: integer("unit_price_cents").notNull(),
    quantity: integer("quantity").notNull().default(1),
  },
  (t) => [index("order_items_order_idx").on(t.orderId)],
);

/**
 * The permanent timeline. Every state change gets a row, nothing is ever
 * deleted, and the whole table is exportable. This is the evidence that wins
 * a payment-processor review.
 */
export const orderEvents = pgTable(
  "order_events",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    orderId: uuid("order_id")
      .notNull()
      .references(() => orders.id, { onDelete: "cascade" }),
    type: text("type").notNull(),
    text: text("text").notNull(),
    meta: jsonb("meta").notNull().default({}),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("order_events_order_idx").on(t.orderId, t.at)],
);

/* ------------------------------------------------------- carts and traffic */

export const carts = pgTable(
  "carts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    token: text("token").notNull().unique(),
    /**
     * The email the customer typed into this store's own checkout, and
     * nothing else. Null until they type one — a cart with no email belongs
     * to nobody and must never be counted as a person.
     */
    email: text("email"),
    /** set at the same moment the email is, so the cart has a person on it */
    customerId: uuid("customer_id"),
    /** the visitor session that last touched this cart — links behaviour to bags */
    sessionId: text("session_id"),
    items: jsonb("items").notNull().default([]),
    /** open | converted | abandoned */
    status: text("status").notNull().default("open"),
    orderId: uuid("order_id").references(() => orders.id, { onDelete: "set null" }),
    /** the discount code applied to this cart, so it survives a reload */
    discountCode: text("discount_code"),
    /**
     * The customer ticked package protection. Only the choice lives here —
     * what it costs is read from the store row when the cart is priced.
     */
    packageProtection: boolean("package_protection").notNull().default(false),
    /**
     * The customer ticked priority shipping. Only the choice lives here —
     * what it costs is read from the store row when the cart is priced.
     */
    shippingPriority: boolean("shipping_priority").notNull().default(false),
    /**
     * The Stripe PaymentIntent this cart is paying with.
     *
     * Kept on the cart so a reload of the one-page checkout reuses the intent
     * it already has — its amount is updated when the total moves — instead of
     * leaving a trail of abandoned intents behind every refresh.
     */
    paymentIntentId: text("payment_intent_id"),
    /**
     * What that intent is already worth, and the token the browser needs to
     * pay it. Both are held here so a checkout whose total has not moved can
     * hand the browser its secret with no call to Stripe at all — that call
     * was the slowest thing on the page. Neither is a secret key: the client
     * secret only ever authorises paying this one intent, which is why Stripe
     * puts it in the page in the first place.
     */
    paymentIntentAmount: integer("payment_intent_amount"),
    paymentIntentSecret: text("payment_intent_secret"),
    /**
     * When a recovery email was sent for this cart, and which one.
     *
     * One per cart, ever. A second chase is spam, she marks it as such, and
     * that costs every future email from this domain its place in the inbox.
     * Stamped before the send so a retry of the same scheduled run cannot
     * send twice.
     */
    recoveryEmailedAt: timestamp("recovery_emailed_at", { withTimezone: true }),
    /** cart | checkout — which message went */
    recoveryStage: text("recovery_stage"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("carts_store_idx").on(t.storeId, t.status),
    index("carts_recovery_idx").on(t.status, t.recoveryEmailedAt, t.updatedAt),
  ],
);

/**
 * A person who has told this store who they are.
 *
 * A row exists here only because someone typed their email into this store's
 * own checkout — either completing the email field, or placing an order. A
 * visitor who types nothing has no row: an anonymous session is not a
 * customer, and there is nothing here that was bought, enriched, guessed from
 * an IP, or joined across stores. storeId is on every row for that reason.
 *
 * `ordersCount` and `totalSpentCents` are denormalised so the list renders in
 * one query, but they are never incremented hopefully — they are recomputed
 * from the `orders` table every time an order is placed.
 */
export const customers = pgTable(
  "customers",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** always stored lowercased, so one person is one row */
    email: text("email").notNull(),
    /** what they typed; empty when unknown — never a placeholder */
    name: text("name"),
    phone: text("phone"),
    /** where the request came from at the edge, the same view Live View has */
    city: text("city"),
    region: text("region"),
    country: text("country"),
    /** exactly what they ticked. This decides whether he may email them. */
    marketingConsent: boolean("marketing_consent").notNull().default(false),
    firstSeenAt: timestamp("first_seen_at", { withTimezone: true }).notNull().defaultNow(),
    lastSeenAt: timestamp("last_seen_at", { withTimezone: true }).notNull().defaultNow(),
    /** recomputed from orders, never guessed */
    ordersCount: integer("orders_count").notNull().default(0),
    totalSpentCents: integer("total_spent_cents").notNull().default(0),
    /** the visitor session they were last seen on, so their pages can be read */
    lastSessionId: text("last_session_id"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    uniqueIndex("customers_store_email_idx").on(t.storeId, t.email),
    index("customers_store_seen_idx").on(t.storeId, t.lastSeenAt),
  ],
);

/** Feeds Live View and Analytics. One row per visitor action. */
export const events = pgTable(
  "events",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** view | cart | checkout | purchase | leave */
    type: text("type").notNull(),
    sessionId: text("session_id").notNull(),
    path: text("path"),
    city: text("city"),
    region: text("region"),
    country: text("country"),
    lat: real("lat"),
    lon: real("lon"),
    source: text("source"),
    campaign: text("campaign"),
    /** desktop | mobile | tablet, read from the user agent */
    device: text("device"),
    amountCents: integer("amount_cents"),
    orderId: uuid("order_id").references(() => orders.id, { onDelete: "set null" }),
    /**
     * A browser ran JavaScript on this visit and said so.
     *
     * A loader records a view for anything that asks for the HTML, and a
     * public domain is scanned around the clock by things that send a
     * browser's user agent and never run a line of script. Those were being
     * counted as visitors — 287 of one day's 305 "sessions" were single hits
     * on `/` from datacentres — which put phantom dots on the globe and made
     * the traffic numbers fiction. Nothing is deleted and nothing is guessed:
     * the row is written either way, and only a confirmed one is counted.
     */
    human: boolean("human").notNull().default(false),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("events_store_at_idx").on(t.storeId, t.at),
    index("events_session_idx").on(t.sessionId),
    index("events_human_idx").on(t.storeId, t.human, t.at),
  ],
);

/**
 * Who is on the storefront right now.
 *
 * One row per visitor, rewritten by a heartbeat from their own browser while
 * the tab is open and visible. This is what the globe's dots are: presence,
 * not history. A visitor who closes the tab stops beating and drops off the
 * map on their own, which is the only honest way to draw "who is here now" —
 * the events table can only ever say what already happened.
 */
export const presence = pgTable(
  "presence",
  {
    sessionId: text("session_id").primaryKey(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** view | cart | checkout — where they are, for the dot's colour */
    stage: text("stage").notNull().default("view"),
    path: text("path"),
    city: text("city"),
    region: text("region"),
    country: text("country"),
    lat: real("lat"),
    lon: real("lon"),
    device: text("device"),
    firstSeen: timestamp("first_seen", { withTimezone: true }).notNull().defaultNow(),
    lastSeen: timestamp("last_seen", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("presence_store_seen_idx").on(t.storeId, t.lastSeen)],
);

/* ------------------------------------------------------------------- media */

export const media = pgTable(
  "media",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** object key in Cloudflare R2 */
    key: text("key").notNull().unique(),
    filename: text("filename").notNull(),
    mime: text("mime").notNull(),
    sizeBytes: integer("size_bytes").notNull().default(0),
    width: integer("width"),
    height: integer("height"),
    alt: text("alt"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("media_store_idx").on(t.storeId)],
);

/* ----------------------------------------------------------------- reviews */

/**
 * source is NOT nullable and has NO default on purpose. Every review must be
 * declared either the customer's or the supplier listing's before it can be
 * published. Nothing here is ever generated.
 */
export const reviews = pgTable(
  "reviews",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    productId: uuid("product_id").references(() => products.id, { onDelete: "cascade" }),
    name: text("name").notNull(),
    rating: integer("rating").notNull(),
    title: text("title"),
    body: text("body").notNull().default(""),
    reviewedOn: timestamp("reviewed_on", { withTimezone: true }),
    country: text("country"),
    imageUrl: text("image_url"),
    /** The reviewer's profile picture, one of the shop's own face files. */
    avatarUrl: text("avatar_url"),
    verified: boolean("verified").notNull().default(false),
    /** "customer" | "supplier_listing" | "draft" — required, never defaulted */
    source: text("source").notNull(),
    /**
     * Where this came from, so the storefront can draw it in that platform's
     * shape: "review" | "facebook" | "instagram" | "imessage" | "notification".
     * Presentation, not provenance — `source` is still what says whether a
     * real customer wrote it.
     */
    channel: text("channel").notNull().default("review"),
    /**
     * Engagement as it stands on the original post. Null means we do not know,
     * and the storefront prints nothing rather than a number we invented.
     */
    likes: integer("likes"),
    replies: integer("replies"),
    published: boolean("published").notNull().default(false),
    position: integer("position").notNull().default(0),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("reviews_store_product_idx").on(t.storeId, t.productId)],
);

/* --------------------------------------------------------------- relations */

export const storeRelations = relations(stores, ({ many, one }) => ({
  products: many(products),
  pages: many(pages),
  orders: many(orders),
  domains: many(domains),
  paymentProviders: many(paymentProviders),
  meta: one(metaConfig, { fields: [stores.id], references: [metaConfig.storeId] }),
}));

export const productRelations = relations(products, ({ many, one }) => ({
  variants: many(variants),
  store: one(stores, { fields: [products.storeId], references: [stores.id] }),
}));

export const pageRelations = relations(pages, ({ many, one }) => ({
  sections: many(sections),
  store: one(stores, { fields: [pages.storeId], references: [stores.id] }),
  product: one(products, { fields: [pages.productId], references: [products.id] }),
}));

export const sectionRelations = relations(sections, ({ many, one }) => ({
  blocks: many(blocks),
  page: one(pages, { fields: [sections.pageId], references: [pages.id] }),
}));

export const blockRelations = relations(blocks, ({ one }) => ({
  section: one(sections, { fields: [blocks.sectionId], references: [sections.id] }),
}));

export const orderRelations = relations(orders, ({ many, one }) => ({
  items: many(orderItems),
  timeline: many(orderEvents),
  store: one(stores, { fields: [orders.storeId], references: [stores.id] }),
}));

/**
 * Core Web Vitals, measured on real visits.
 *
 * Shopify's Online Store screen reports LCP, INP and CLS at the 75th
 * percentile over thirty days, which is the same window and percentile Google
 * ranks on. These rows are what the browser actually measured on this store's
 * pages — there is no synthetic run behind them.
 */
export const webVitals = pgTable(
  "web_vitals",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    sessionId: text("session_id").notNull(),
    /** LCP | INP | CLS */
    metric: text("metric").notNull(),
    /** milliseconds for LCP and INP; CLS is unitless and stored x1000 */
    value: integer("value").notNull(),
    path: text("path"),
    device: text("device"),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("web_vitals_store_at_idx").on(t.storeId, t.metric, t.at)],
);

/* ------------------------------------------------------------ admin access */

/**
 * Who may open the admin. One row per person, and in practice one row: Alex.
 *
 * Sign-in is Google only — there is no password column here on purpose, so
 * there is no password to leak, reset, or brute force. A Google account that
 * is not in this table cannot get in, which is what makes the admin URL being
 * public harmless.
 */
export const users = pgTable("users", {
  id: uuid("id").primaryKey().defaultRandom(),
  /** lowercased Google account address — the allow-list is this column */
  email: text("email").notNull().unique(),
  name: text("name"),
  avatarUrl: text("avatar_url"),
  /** Google's stable account id, filled in on first successful sign-in */
  googleSub: text("google_sub").unique(),
  notifyEveryOrder: boolean("notify_every_order").notNull().default(true),
  notifyChargebacks: boolean("notify_chargebacks").notNull().default(true),
  notifyWeekly: boolean("notify_weekly").notNull().default(false),
  lastSeenAt: timestamp("last_seen_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/**
 * A signed-in browser. "Remember me" is this row living for 30 days and being
 * renewed on use, rather than a long-lived cookie that cannot be revoked —
 * deleting the row signs that browser out immediately.
 */
export const sessions = pgTable(
  "sessions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    /** sha-256 of the cookie value; the raw token is never stored */
    tokenHash: text("token_hash").notNull().unique(),
    userAgent: text("user_agent"),
    ip: text("ip"),
    expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    lastUsedAt: timestamp("last_used_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("sessions_user_idx").on(t.userId)],
);

/** Failed sign-in attempts, for the brute-force guard. Rows expire in minutes. */
export const loginAttempts = pgTable(
  "login_attempts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    ip: text("ip").notNull(),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("login_attempts_ip_at_idx").on(t.ip, t.at)],
);

/* ------------------------------------------------------------------ themes */

/**
 * A theme is a named set of storefront content for one store: the fifteen
 * sections and their blocks.
 *
 * Structure still lives in code — a theme cannot reorder or invent sections.
 * What it holds is the words, images and videos. That is what makes
 * "duplicate, edit the copy, publish it" safe: the layout cannot drift.
 *
 * Exactly one theme per store has isLive = true. Editing the live one is
 * allowed on purpose; Shopify's restriction is the thing being dropped here.
 */
export const themes = pgTable(
  "themes",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    name: text("name").notNull(),
    isLive: boolean("is_live").notNull().default(false),
    /** set when this theme was made with "duplicate" */
    duplicatedFromId: uuid("duplicated_from_id"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("themes_store_idx").on(t.storeId)],
);

/* ------------------------------------------------------------- navigation */

/**
 * The storefront's header and footer menus. Two per store, by handle. The
 * storefront layout is code; what these hold is the list of links inside the
 * slots that layout already has.
 */
export const menus = pgTable(
  "menus",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** main | footer */
    handle: text("handle").notNull(),
    title: text("title").notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("menus_store_handle_idx").on(t.storeId, t.handle)],
);

export const menuLinks = pgTable(
  "menu_links",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    menuId: uuid("menu_id")
      .notNull()
      .references(() => menus.id, { onDelete: "cascade" }),
    position: integer("position").notNull().default(0),
    label: text("label").notNull(),
    /** a page handle, "product", "cart", or "custom" */
    destination: text("destination").notNull(),
    /** only when destination = custom */
    url: text("url"),
  },
  (t) => [index("menu_links_menu_idx").on(t.menuId)],
);

export const userRelations = relations(users, ({ many }) => ({
  sessions: many(sessions),
}));

export const sessionRelations = relations(sessions, ({ one }) => ({
  user: one(users, { fields: [sessions.userId], references: [users.id] }),
}));

export const themeRelations = relations(themes, ({ one, many }) => ({
  store: one(stores, { fields: [themes.storeId], references: [stores.id] }),
  pages: many(pages),
}));

/* -------------------------------------------------------------- discounts */

/**
 * A discount code. One row per code per store; the code itself is stored
 * uppercased so "SAVE10" and "save10" are the same code and cannot both exist.
 */
export const discounts = pgTable(
  "discounts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** always stored uppercased */
    code: text("code").notNull(),
    /** percentage | fixed | free_shipping */
    kind: text("kind").notNull().default("percentage"),
    /** percent 1-100 for percentage, cents for fixed, unused for free_shipping */
    value: integer("value").notNull().default(0),
    /** order | shipping */
    appliesTo: text("applies_to").notNull().default("order"),
    startsAt: timestamp("starts_at", { withTimezone: true }),
    endsAt: timestamp("ends_at", { withTimezone: true }),
    /** null means no limit */
    usageLimit: integer("usage_limit"),
    /**
     * A cache of how many redemptions exist, incremented under the same
     * conditional write that enforces the limit. discountRedemptions is the
     * record; this column is what makes the limit race-safe.
     */
    usedCount: integer("used_count").notNull().default(0),
    oncePerCustomer: boolean("once_per_customer").notNull().default(false),
    minimumSubtotalCents: integer("minimum_subtotal_cents"),
    /** pieces the bag must hold for the code to work (BF50: 2); null = no minimum */
    minimumItems: integer("minimum_items"),
    active: boolean("active").notNull().default(true),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("discounts_store_code_idx").on(t.storeId, t.code)],
);

/**
 * One row per actual use, written when an order is paid — never when a code
 * is typed. "Used 3 times" is a count of these rows, not a hopeful counter.
 */
export const discountRedemptions = pgTable(
  "discount_redemptions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    discountId: uuid("discount_id")
      .notNull()
      .references(() => discounts.id, { onDelete: "cascade" }),
    orderId: uuid("order_id")
      .notNull()
      .references(() => orders.id, { onDelete: "cascade" }),
    email: text("email").notNull(),
    amountCents: integer("amount_cents").notNull(),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("discount_redemptions_discount_idx").on(t.discountId),
    uniqueIndex("discount_redemptions_order_idx").on(t.orderId),
  ],
);

/* ------------------------------------------------------- push notifications */

/**
 * One browser that has agreed to be woken when something sells.
 *
 * This is how he hears a sale on his phone and on his laptop without an app
 * in either store: each browser hands us an endpoint owned by Apple or
 * Google, plus the two keys that let us encrypt a message only that browser
 * can open. We never see the device, only the endpoint — and when the browser
 * throws the subscription away the push service says so and the row is
 * deleted.
 */
export const pushSubscriptions = pgTable(
  "push_subscriptions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: uuid("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    /** the push service URL; unique because it already identifies the browser */
    endpoint: text("endpoint").notNull().unique(),
    p256dh: text("p256dh").notNull(),
    auth: text("auth").notNull(),
    /** "iPhone", "MacBook" — whatever the browser told us, for the settings list */
    label: text("label"),
    lastSentAt: timestamp("last_sent_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("push_subscriptions_user_idx").on(t.userId)],
);

/**
 * One scratch card, one cart.
 *
 * The prize is drawn by the server the moment the card is created, before
 * anything is scratched — the scratching is how it is shown, never how it is
 * decided. The row is what stops a customer redrawing until they like the
 * answer: one cart gets one card, and the code it produced is written here.
 */
export const scratchPlays = pgTable(
  "scratch_plays",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** the cart token — one card per cart */
    cartToken: text("cart_token").notNull(),
    /** percent off that was drawn — 0 for a play that drew dollars instead */
    percent: integer("percent").notNull(),
    /** dollars off that was drawn, in cents; null for a percentage play */
    amountCents: integer("amount_cents"),
    /** the single-use code this play created */
    code: text("code").notNull(),
    discountId: uuid("discount_id").references(() => discounts.id, { onDelete: "set null" }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("scratch_plays_cart_idx").on(t.storeId, t.cartToken)],
);

/**
 * Something went wrong in a customer's browser.
 *
 * Written by the checkout when a wallet fails to draw, a script fails to
 * load, or anything else that only exists on the other side of the screen.
 * Without it the only evidence is the owner saying "it did not render", which
 * is not enough to fix anything. No personal data: what broke, what it said,
 * and which browser said it.
 */
export const clientEvents = pgTable(
  "client_events",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id").references(() => stores.id, { onDelete: "cascade" }),
    kind: text("kind").notNull(),
    detail: text("detail"),
    userAgent: text("user_agent"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("client_events_store_idx").on(t.storeId, t.createdAt)],
);

/* ------------------------------------------------------------------ studio */

/**
 * Studio: image, video and UGC ad generation through the model makers
 * (Seedance, Kling, Veo, GPT Image) via fal's queue.
 *
 * One pay-per-use key per store, encrypted at rest with the same master key
 * as the payment secrets. `key_id` is only a label. Nothing runs without it.
 */
export const studioConfig = pgTable("studio_config", {
  storeId: uuid("store_id")
    .primaryKey()
    .references(() => stores.id, { onDelete: "cascade" }),
  keyId: text("key_id").notNull(),
  secretEnc: text("secret_enc").notNull(),
  connectedAt: timestamp("connected_at", { withTimezone: true }),
  /** the Anthropic key behind the Marketing Studio chat, encrypted like the fal key */
  anthropicKeyEnc: text("anthropic_key_enc"),
  /** claude-sonnet-5 | claude-opus-5 */
  model: text("model").notNull().default("claude-sonnet-5"),
  updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
});

/* ------------------------------------------------------- marketing studio */

/** The sections of the Marketing Studio sidebar. Each thread belongs to one. */
export const STUDIO_SECTIONS = ["meta_photos", "ugc_videos", "product_photos", "website_photos", "organic"] as const;
export type StudioSection = (typeof STUDIO_SECTIONS)[number];

/** One chat with Claude, per store and section. */
export const studioThreads = pgTable(
  "studio_threads",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    section: text("section").$type<StudioSection>().notNull(),
    title: text("title").notNull().default("New chat"),
    /** notes the agent saved with save_note */
    summary: text("summary"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("studio_threads_store_idx").on(t.storeId, t.section, t.updatedAt)],
);

/**
 * Every message of a thread, in Anthropic content-block form so the same rows
 * are both the transcript on screen and the history sent back to the model.
 * `tool` rows carry the tool_result blocks (they are sent as `user` turns).
 */
export const studioMessages = pgTable(
  "studio_messages",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    threadId: uuid("thread_id")
      .notNull()
      .references(() => studioThreads.id, { onDelete: "cascade" }),
    /** user | assistant | tool */
    role: text("role").$type<"user" | "assistant" | "tool">().notNull(),
    content: jsonb("content").$type<unknown[]>().notNull().default([]),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("studio_messages_thread_idx").on(t.threadId, t.createdAt)],
);

/** A trained LoRA of a product or person, so it can be drawn again accurately. */
export const studioSubjects = pgTable(
  "studio_subjects",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    name: text("name").notNull(),
    triggerWord: text("trigger_word").notNull(),
    /** /media keys the training zip was built from */
    mediaKeys: jsonb("media_keys").$type<string[]>().notNull().default([]),
    loraUrl: text("lora_url"),
    /** queued | in_progress | ready | failed */
    status: text("status").notNull().default("queued"),
    error: text("error"),
    /** fal request addresses while training */
    params: jsonb("params").$type<Record<string, unknown>>().notNull().default({}),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("studio_subjects_store_idx").on(t.storeId)],
);

/**
 * One row per generation the owner asked for. The request id is fal's, with
 * its status and response addresses in `params`; the outputs are copied into
 * R2 the moment they complete rather than trusting a CDN link. A UGC ad is a chain: an image stage, then a
 * video stage on top of it — `stage` says which is running.
 */
export const generations = pgTable(
  "generations",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    /** image | video | ugc */
    kind: text("kind").notNull(),
    model: text("model").notNull(),
    prompt: text("prompt").notNull(),
    params: jsonb("params").$type<Record<string, unknown>>().notNull().default({}),
    /** /media key of the input picture, when there was one */
    inputKey: text("input_key"),
    /** 1 = first request, 2 = the video stage of a UGC ad */
    stage: integer("stage").notNull().default(1),
    requestId: text("request_id"),
    /** queued | in_progress | completed | failed | nsfw | canceled */
    status: text("status").notNull().default("queued"),
    error: text("error"),
    /** /media keys of the finished files */
    outputKeys: jsonb("output_keys").$type<string[]>().notNull().default([]),
    /** the image the video stage was built on, for a UGC ad */
    stillKey: text("still_key"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("generations_store_idx").on(t.storeId, t.createdAt)],
);

/* ------------------------------------------------------------------ visits */

/**
 * One row per visitor session, kept for good. The events table says what
 * happened; this says how long they were actually there and how far they
 * scrolled, fed by the page's 20-second heartbeat. `seconds` only counts
 * time with the tab visible.
 */
export const visits = pgTable(
  "visits",
  {
    storeId: uuid("store_id")
      .notNull()
      .references(() => stores.id, { onDelete: "cascade" }),
    sessionId: text("session_id").notNull(),
    firstAt: timestamp("first_at", { withTimezone: true }).notNull().defaultNow(),
    lastAt: timestamp("last_at", { withTimezone: true }).notNull().defaultNow(),
    /** active seconds, tab visible */
    seconds: integer("seconds").notNull().default(0),
    /** deepest scroll on any page, 0–100 */
    scrollMax: integer("scroll_max").notNull().default(0),
    /** heartbeats received */
    beats: integer("beats").notNull().default(0),
    lastPath: text("last_path"),
    device: text("device"),
    city: text("city"),
    region: text("region"),
    country: text("country"),
    lat: real("lat"),
    lon: real("lon"),
  },
  (t) => [primaryKey({ columns: [t.storeId, t.sessionId] }), index("visits_store_first_idx").on(t.storeId, t.firstAt)],
);

/* ---------------------------------------------------------------- OrganicX */

/**
 * The organic operator's tables.
 *
 * They live in this database rather than in a file on the Mac for one
 * reason: when the app stops at three in the morning, the answer has to be
 * readable from somewhere other than the machine it stopped on. A local
 * SQLite file is invisible from here and dies with a reinstall.
 *
 * Nothing in here is a credential. There is no password column, no session
 * cookie, no token. The app drives a Chrome that Alex logged into himself,
 * and "connected" means it saw a logged-in session, not that it holds one.
 *
 * It is also not tied to a store. OrganicX is pointed at a product — from
 * this platform or from a link to somebody else's shop — so `storeId` is
 * nullable on purpose. Magic Wand's first version baked one shop in, and
 * every fix afterwards was undoing that.
 */

/** TikTok, Instagram, YouTube. The same recipe on all three, because reels. */
export const oxAccounts = pgTable(
  "ox_accounts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    platform: text("platform").notNull(),
    handle: text("handle").notNull(),
    /** Which Chrome profile on the Mac carries this login. */
    profile: text("profile"),
    /** Set once the app has seen a logged-in session. Never a credential. */
    connected: boolean("connected").notNull().default(false),
    connectedAt: timestamp("connected_at", { withTimezone: true }),
    /**
     * How old the account behaves as, not how old it is. A brand-new account
     * does far less in week one than in week four, and this is what the
     * ramp reads.
     */
    warmedDays: integer("warmed_days").notNull().default(0),
    lastSeenAt: timestamp("last_seen_at", { withTimezone: true }),
    /**
     * A captcha, a verification prompt, an action block, an unusual-login
     * notice. The account stops for the day rather than pushing through,
     * because pushing through is how accounts are lost.
     */
    friction: text("friction"),
    frictionAt: timestamp("friction_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("ox_accounts_platform_handle_idx").on(t.platform, t.handle)],
);

/**
 * The person behind an account. Written once and then kept — a person does
 * not change who they are between Tuesday and Wednesday.
 */
export const oxPersonas = pgTable("ox_personas", {
  id: uuid("id").primaryKey().defaultRandom(),
  accountId: uuid("account_id")
    .notNull()
    .references(() => oxAccounts.id, { onDelete: "cascade" }),
  /** 34, suburban, two kids, decorates hard for Halloween. */
  who: text("who").notNull(),
  /** A real US metro, consistent with wherever the browser looks like it is. */
  metro: text("metro").notNull(),
  /** Up at 6:40, phone at 7:05, again at lunch, properly in the evening. */
  hours: jsonb("hours").$type<{ start: string; end: string }[]>().notNull(),
  /** Home improvement, dogs, high-school football, deals. Not only the niche. */
  interests: jsonb("interests").$type<string[]>().notNull(),
  /** Short. Lowercase. Says "omg". Never a semicolon. */
  voice: text("voice").notNull(),
  /** Typing speed, and the rate at which they typo and do not fix it. */
  typing: jsonb("typing").$type<{ cpsMin: number; cpsMax: number; typoRate: number }>().notNull(),
  /** Liker, or serial commenter who rarely follows. Ratios live here. */
  temperament: jsonb("temperament")
    .$type<{ likeRate: number; saveRate: number; commentRate: number; followRate: number }>()
    .notNull(),
  /** Everyone has days off. Some weeks are quiet. 0 = Sunday. */
  daysOff: jsonb("days_off").$type<number[]>().notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/**
 * A clip found in the wild, with the numbers that made it worth pulling and
 * the note of exactly where it came from. Kofi is never the reason something
 * gets held, and Eli is going to ask.
 */
export const oxClips = pgTable(
  "ox_clips",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    /** Which run found it. */
    briefId: uuid("brief_id"),
    platform: text("platform").notNull(),
    sourceUrl: text("source_url").notNull(),
    sourceHandle: text("source_handle"),
    postedAt: timestamp("posted_at", { withTimezone: true }),
    caption: text("caption"),
    views: integer("views"),
    likes: integer("likes"),
    comments: integer("comments"),
    /** R2 key of the file as pulled, watermark-free. */
    fileKey: text("file_key"),
    durationMs: integer("duration_ms"),
    /**
     * What the app saw when it looked at the frames, rather than at the
     * metadata: is our product on screen, is there a hook in the first
     * second, is there a watermark that would have to be cropped.
     */
    seen: jsonb("seen").$type<Record<string, unknown>>(),
    /** Desmond's answer, and his one line. Most of these are "no". */
    validated: boolean("validated"),
    validationNote: text("validation_note"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("ox_clips_source_idx").on(t.sourceUrl)],
);

/**
 * A cut made from a clip: one change at a time, or you learn nothing.
 */
export const oxCuts = pgTable("ox_cuts", {
  id: uuid("id").primaryKey().defaultRandom(),
  clipId: uuid("clip_id")
    .notNull()
    .references(() => oxClips.id, { onDelete: "cascade" }),
  /** hook-swap, subtitle-restamp, reorder, music, stamped-text, stitch. */
  treatment: text("treatment").notNull(),
  /** The one thing that changed against the parent, in a sentence. */
  changed: text("changed").notNull(),
  hook: text("hook"),
  caption: text("caption"),
  fileKey: text("file_key"),
  thumbKey: text("thumb_key"),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/**
 * The four signatures, and what each of them said.
 *
 * Stored as rows rather than as a count because the point of the gate is
 * that Alex reads WHO refused and why — a product problem, a creative
 * problem, a safety problem or a brand problem. "Rejected 3-1" tells him
 * nothing.
 */
export const oxGate = pgTable(
  "ox_gate",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    cutId: uuid("cut_id").references(() => oxCuts.id, { onDelete: "cascade" }),
    /** yusuf | carla | eli | hana */
    who: text("who").notNull(),
    ok: boolean("ok").notNull(),
    /** One line Alex can read. */
    why: text("why").notNull(),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("ox_gate_cut_who_idx").on(t.cutId, t.who)],
);

/**
 * The schedule, prepared as far ahead as the run wants — fifteen days is
 * normal. The app wakes, finds what is due, and does it.
 */
export const oxSchedule = pgTable(
  "ox_schedule",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    accountId: uuid("account_id")
      .notNull()
      .references(() => oxAccounts.id, { onDelete: "cascade" }),
    cutId: uuid("cut_id").references(() => oxCuts.id, { onDelete: "set null" }),
    dueAt: timestamp("due_at", { withTimezone: true }).notNull(),
    /** planned | posted | skipped | failed */
    state: text("state").notNull().default("planned"),
    postedUrl: text("posted_url"),
    note: text("note"),
    postedAt: timestamp("posted_at", { withTimezone: true }),
  },
  (t) => [index("ox_schedule_due_idx").on(t.state, t.dueAt)],
);

/**
 * Every human thing an account did: a watch, a like, a save, a follow, a
 * comment, a scroll that went nowhere. This is what makes the account read
 * as a person rather than a billboard, so it is recorded rather than
 * assumed.
 */
export const oxActions = pgTable(
  "ox_actions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    accountId: uuid("account_id")
      .notNull()
      .references(() => oxAccounts.id, { onDelete: "cascade" }),
    /** watch | like | save | share | comment | follow | unfollow | scroll | post */
    kind: text("kind").notNull(),
    targetUrl: text("target_url"),
    /** How long the clip was actually watched. Interest, not a script. */
    dwellMs: integer("dwell_ms"),
    text: text("text"),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ox_actions_account_at_idx").on(t.accountId, t.at)],
);

/**
 * What a post actually did, read back at intervals. Views are views —
 * nothing in here is a claim that was not measured.
 */
export const oxResults = pgTable(
  "ox_results",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    scheduleId: uuid("schedule_id")
      .notNull()
      .references(() => oxSchedule.id, { onDelete: "cascade" }),
    views: integer("views"),
    likes: integer("likes"),
    comments: integer("comments"),
    shares: integer("shares"),
    saves: integer("saves"),
    profileVisits: integer("profile_visits"),
    linkClicks: integer("link_clicks"),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ox_results_schedule_at_idx").on(t.scheduleId, t.at)],
);

/* ---------------------------------------------------------------- organic */
/*
 * Organic — the second organic app, and nothing here is shared with OrganicX.
 * New tables under `og_*`, filled by a different app with a different brief:
 * a list of products and market terms rather than one product, and a market
 * screen that reads the Ad Library and writes what it finds.
 *
 * The same rules hold. No credential column anywhere; `connected` means the
 * app saw a logged-in session and read a handle, nothing more. No store id:
 * everything about products comes from the brief.
 */

/** TikTok, Instagram, YouTube. A row exists only once a handle was read. */
export const ogAccounts = pgTable(
  "og_accounts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    platform: text("platform").notNull(),
    handle: text("handle").notNull(),
    /** Set once the app has seen a logged-in session. Never a credential. */
    connected: boolean("connected").notNull().default(false),
    connectedAt: timestamp("connected_at", { withTimezone: true }),
    lastSeenAt: timestamp("last_seen_at", { withTimezone: true }),
    /** How old the account behaves as, not how old it is. */
    warmedDays: integer("warmed_days").notNull().default(0),
    /** A captcha, a verification prompt, an action block: parked for the day. */
    friction: text("friction"),
    frictionAt: timestamp("friction_at", { withTimezone: true }),
  },
  (t) => [uniqueIndex("og_accounts_platform_handle_idx").on(t.platform, t.handle)],
);

/** The person behind an account. Written once and then kept. */
export const ogPersonas = pgTable("og_personas", {
  id: uuid("id").primaryKey().defaultRandom(),
  accountId: uuid("account_id")
    .notNull()
    .references(() => ogAccounts.id, { onDelete: "cascade" }),
  who: text("who").notNull(),
  metro: text("metro").notNull(),
  hours: jsonb("hours").$type<{ start: string; end: string }[]>().notNull(),
  interests: jsonb("interests").$type<string[]>().notNull(),
  voice: text("voice").notNull(),
  typing: jsonb("typing").$type<{ cpsMin: number; cpsMax: number; typoRate: number }>().notNull(),
  temperament: jsonb("temperament")
    .$type<{ likeRate: number; saveRate: number; commentRate: number; followRate: number }>()
    .notNull(),
  /** 0 = Sunday. */
  daysOff: jsonb("days_off").$type<number[]>().notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/** Every human thing an account did, recorded rather than assumed. */
export const ogActions = pgTable(
  "og_actions",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    accountId: uuid("account_id")
      .notNull()
      .references(() => ogAccounts.id, { onDelete: "cascade" }),
    /** watch | like | save | share | comment | follow | unfollow | scroll */
    kind: text("kind").notNull(),
    targetUrl: text("target_url"),
    dwellMs: integer("dwell_ms"),
    text: text("text"),
    at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("og_actions_account_at_idx").on(t.accountId, t.at)],
);

/**
 * What the research turned up: an ad, a clip, a seller, a product. One row
 * per (kind, url); seeing it again refreshes the row rather than adding one.
 */
export const ogFindings = pgTable(
  "og_findings",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    /** ad | clip | seller | product */
    kind: text("kind").notNull(),
    /** Which product in the brief this was found for, if any. */
    product: text("product"),
    /** The search term or hashtag that turned it up. */
    query: text("query"),
    platform: text("platform"),
    url: text("url").notNull(),
    /** The advertiser, creator or seller. */
    who: text("who"),
    title: text("title"),
    /** Views, likes, days running — whatever was visible. Never a guess. */
    metrics: jsonb("metrics").$type<Record<string, unknown>>(),
    /** As the page printed it ("Started running on 12 Sep 2026"). */
    startedAt: text("started_at"),
    seenAt: timestamp("seen_at", { withTimezone: true }).notNull().defaultNow(),
    note: text("note"),
  },
  (t) => [uniqueIndex("og_findings_kind_url_idx").on(t.kind, t.url)],
);

/** A clip found in the wild, with the numbers that were visible. */
export const ogClips = pgTable(
  "og_clips",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    platform: text("platform").notNull(),
    sourceUrl: text("source_url").notNull(),
    sourceHandle: text("source_handle"),
    postedAt: timestamp("posted_at", { withTimezone: true }),
    caption: text("caption"),
    views: integer("views"),
    likes: integer("likes"),
    comments: integer("comments"),
    fileKey: text("file_key"),
    durationMs: integer("duration_ms"),
    seen: jsonb("seen").$type<Record<string, unknown>>(),
    validated: boolean("validated"),
    validationNote: text("validation_note"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("og_clips_source_idx").on(t.sourceUrl)],
);

/** One thing learned, with what it rests on. */
export const ogLessons = pgTable("og_lessons", {
  id: uuid("id").primaryKey().defaultRandom(),
  scope: text("scope").notNull(),
  lesson: text("lesson").notNull(),
  evidence: jsonb("evidence").$type<Record<string, unknown>>(),
  confidence: real("confidence").notNull().default(0),
  at: timestamp("at", { withTimezone: true }).notNull().defaultNow(),
});

/** Nudged toward outcomes, never replaced by them. */
export const ogWeights = pgTable(
  "og_weights",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    scope: text("scope").notNull(),
    dimension: text("dimension").notNull(),
    value: text("value").notNull(),
    weight: real("weight").notNull().default(0),
    trials: integer("trials").notNull().default(0),
    wins: integer("wins").notNull().default(0),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [uniqueIndex("og_weights_scope_dim_value_idx").on(t.scope, t.dimension, t.value)],
);

/** The queue the scheduler works through. */
export const ogTasks = pgTable(
  "og_tasks",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    kind: text("kind").notNull(),
    payload: jsonb("payload").$type<Record<string, unknown>>().notNull(),
    /** todo | doing | done | failed */
    state: text("state").notNull().default("todo"),
    attempts: integer("attempts").notNull().default(0),
    notBefore: timestamp("not_before", { withTimezone: true }),
    lastError: text("last_error"),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    doneAt: timestamp("done_at", { withTimezone: true }),
  },
  (t) => [index("og_tasks_state_idx").on(t.state, t.notBefore)],
);

/** Addresses that asked not to get marketing-type mail (recovery emails). Checked before every send. */
export const emailSuppressions = pgTable("email_suppressions", {
  email: text("email").primaryKey(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/* ------------------------------------------------- Mysterious Archive accounts, offers, messages */

/** One-time sign-in codes sent by email. Only a hash is stored. */
export const maLoginCodes = pgTable(
  "ma_login_codes",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id").notNull(),
    email: text("email").notNull(),
    codeHash: text("code_hash").notNull(),
    attempts: integer("attempts").notNull().default(0),
    expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
    usedAt: timestamp("used_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ma_login_codes_email_idx").on(t.storeId, t.email, t.createdAt)],
);

export const maSessions = pgTable("ma_sessions", {
  id: uuid("id").primaryKey().defaultRandom(),
  storeId: uuid("store_id").notNull(),
  email: text("email").notNull(),
  tokenHash: text("token_hash").notNull().unique(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/** One offer = one conversation, like a Vestiaire offer thread. */
export const maOffers = pgTable(
  "ma_offers",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id").notNull(),
    productId: uuid("product_id").notNull(),
    variantId: uuid("variant_id").notNull(),
    email: text("email").notNull(),
    name: text("name"),
    listCents: integer("list_cents").notNull(),
    amountCents: integer("amount_cents").notNull(),
    /** the seller's counter-offer, while status is countered */
    counterCents: integer("counter_cents"),
    /** set while the customer is typing; only the owner ever sees it */
    customerTypingAt: timestamp("customer_typing_at", { withTimezone: true }),
    /** pending | countered | accepted | rejected | withdrawn | chat */
    status: text("status").notNull().default("pending"),
    discountCode: text("discount_code"),
    expiresAt: timestamp("expires_at", { withTimezone: true }),
    acceptedAt: timestamp("accepted_at", { withTimezone: true }),
    ownerUnread: boolean("owner_unread").notNull().default(true),
    customerUnread: boolean("customer_unread").notNull().default(false),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [
    index("ma_offers_store_status_idx").on(t.storeId, t.status, t.updatedAt),
    index("ma_offers_email_idx").on(t.storeId, t.email),
  ],
);

export const maMessages = pgTable(
  "ma_messages",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    offerId: uuid("offer_id")
      .notNull()
      .references(() => maOffers.id, { onDelete: "cascade" }),
    /** customer | owner | system */
    sender: text("sender").notNull(),
    body: text("body").notNull(),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ma_messages_offer_idx").on(t.offerId, t.createdAt)],
);

/**
 * Mysterious Archive on-page chat (4 Dec 2026): a conversation started from the
 * "Make an offer" panel on a piece. No account: the message first, then the
 * number to text back. Tables are created by scripts/ma-chats.sql.
 */
export const maChats = pgTable(
  "ma_chats",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id").notNull(),
    productId: uuid("product_id").notNull(),
    variantId: uuid("variant_id").notNull(),
    productTitle: text("product_title").notNull(),
    productHandle: text("product_handle").notNull(),
    productImage: text("product_image"),
    /** E.164 */
    phone: text("phone").notNull(),
    phoneCountry: text("phone_country"),
    phoneDisplay: text("phone_display"),
    /** customer messages, oldest first */
    messages: jsonb("messages").$type<{ body: string; at: string }[]>().notNull().default([]),
    pageUrl: text("page_url"),
    ip: text("ip"),
    userAgent: text("user_agent"),
    tokenHash: text("token_hash").notNull(),
    /** what the push services and Resend answered for the newest message */
    notify: jsonb("notify").$type<{ push: number[]; email: { ok: boolean; reason?: string } | null; at: string }>(),
    repliedAt: timestamp("replied_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ma_chats_store_idx").on(t.storeId, t.createdAt), index("ma_chats_ip_idx").on(t.ip, t.createdAt)],
);

/** Browsers (the Home-Screen "MA Admin" app) that are pushed every new chat. */
export const maChatPush = pgTable("ma_chat_push", {
  id: uuid("id").primaryKey().defaultRandom(),
  storeId: uuid("store_id").notNull(),
  endpoint: text("endpoint").notNull().unique(),
  p256dh: text("p256dh").notNull(),
  auth: text("auth").notNull(),
  label: text("label"),
  lastStatus: integer("last_status"),
  lastSentAt: timestamp("last_sent_at", { withTimezone: true }),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});

/** Mysterious Archive owner inbox: a private owner code, its sessions, and sign-in attempts (for lockout). */
export const maOwnerCodes = pgTable("ma_owner_codes", {
  id: uuid("id").primaryKey().defaultRandom(),
  storeId: uuid("store_id").notNull(),
  codeHash: text("code_hash").notNull(),
  active: boolean("active").notNull().default(true),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});
export const maOwnerSessions = pgTable("ma_owner_sessions", {
  id: uuid("id").primaryKey().defaultRandom(),
  storeId: uuid("store_id").notNull(),
  tokenHash: text("token_hash").notNull().unique(),
  expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
});
export const maOwnerAttempts = pgTable(
  "ma_owner_attempts",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    storeId: uuid("store_id").notNull(),
    ip: text("ip").notNull(),
    ok: boolean("ok").notNull().default(false),
    createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  },
  (t) => [index("ma_owner_attempts_idx").on(t.storeId, t.createdAt)],
);
