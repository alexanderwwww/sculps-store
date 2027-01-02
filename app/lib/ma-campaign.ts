/**
 * Mysterious Archive campaign layer (Black Friday and any later sale).
 *
 * One config, stored on the store row (`stores.campaign`, jsonb). OFF unless
 * `enabled` is true AND the server clock is inside [startsAt, endsAt). Nothing
 * else turns it on: no browser value, no query string. The `?bfpreview=` flag
 * on the archive only changes what the page draws for the owner; prices in the
 * cart, checkout, Stripe and orders always come from `campaignPrice` with the
 * stored config and the server's own clock.
 *
 * Honesty (EU Omnibus): a reduction is only ever shown against
 * `variants.reference_cents`, the lowest price of the last 30 days, stored per
 * variant. When the sale price is not below it there is no strike-through and
 * no tag, whatever the offer says.
 *
 * Pure: no database, no Worker APIs, so the same code runs on the server, in
 * the browser (countdown, cards) and in the tests.
 */

export type CampaignTier = { minCents: number; offCents: number };

export type CampaignOffer =
  /** percent off every eligible piece, measured against its reference price */
  | { type: "percent"; percent: number }
  /** an amount off by piece price: the highest tier the piece's price reaches */
  | { type: "tiers"; tiers: CampaignTier[] }
  /** a perk only (e.g. free express shipping, a gift): prices do not change */
  | { type: "perk"; perk: string }
  /** banner and countdown only */
  | { type: "none" };

export type CampaignConfig = {
  enabled: boolean;
  /** ISO time; null means "from when it is enabled" */
  startsAt: string | null;
  /** ISO time; required, the countdown and the server stop here */
  endsAt: string;
  /** short top-bar text, shown uppercase */
  banner: string;
  offer: CampaignOffer;
};

export type CampaignPrice = {
  /** what the piece costs now (cents); equals the list price when nothing applies */
  saleCents: number;
  /** the struck-through reference, only when the sale is honestly below it */
  referenceCents: number | null;
  /** the small tag, e.g. "-20%", only alongside a reference */
  tag: string | null;
};

/** What the page needs to draw the top bar. */
export type CampaignBarView = { banner: string; endsAt: string; perk: string | null; preview: boolean };

const ms = (iso: string | null | undefined): number | null => {
  if (!iso) return null;
  const t = Date.parse(iso);
  return Number.isFinite(t) ? t : null;
};

/** A config that cannot be read is treated as off. */
export function readCampaign(raw: unknown): CampaignConfig | null {
  if (!raw || typeof raw !== "object") return null;
  const c = raw as Partial<CampaignConfig>;
  if (typeof c.endsAt !== "string" || ms(c.endsAt) == null) return null;
  if (c.startsAt != null && ms(c.startsAt) == null) return null;
  const o = c.offer as CampaignOffer | undefined;
  if (!o || typeof o !== "object") return null;
  if (o.type === "percent") {
    if (!Number.isFinite(o.percent) || o.percent <= 0 || o.percent >= 100) return null;
  } else if (o.type === "tiers") {
    if (!Array.isArray(o.tiers) || !o.tiers.length) return null;
    for (const t of o.tiers) {
      if (!Number.isInteger(t?.minCents) || !Number.isInteger(t?.offCents) || t.minCents <= 0 || t.offCents <= 0 || t.offCents >= t.minCents) return null;
    }
  } else if (o.type === "perk") {
    if (typeof o.perk !== "string" || !o.perk.trim()) return null;
  } else if (o.type !== "none") {
    return null;
  }
  return {
    enabled: c.enabled === true,
    startsAt: c.startsAt ?? null,
    endsAt: c.endsAt,
    banner: typeof c.banner === "string" ? c.banner : "",
    offer: o,
  };
}

/** On, and the server clock is inside the window. */
export function campaignLive(raw: unknown, now: number = Date.now()): CampaignConfig | null {
  const c = readCampaign(raw);
  if (!c || !c.enabled) return null;
  const start = ms(c.startsAt);
  const end = ms(c.endsAt) as number;
  if (start != null && now < start) return null;
  if (now >= end) return null;
  return c;
}

/**
 * The price of one piece under a live campaign (pass null when none is live).
 *
 * Money is whole dollars on this store, and the page prints whole dollars, so
 * a sale price is always rounded DOWN to a whole dollar: what is shown is what
 * is charged, and the reduction is never smaller than the one advertised.
 */
export function campaignPrice(
  campaign: CampaignConfig | null,
  piece: { priceCents: number; referenceCents: number | null | undefined; sellable?: boolean },
): CampaignPrice {
  const list = piece.priceCents;
  const ref = piece.referenceCents != null && piece.referenceCents > 0 ? piece.referenceCents : null;
  const plain: CampaignPrice = { saleCents: list, referenceCents: null, tag: null };
  if (!campaign || piece.sellable === false || !Number.isInteger(list) || list <= 0) return plain;

  let sale = list;
  const o = campaign.offer;
  if (o.type === "percent") {
    // Measured against the reference: no reference, no percent sale.
    if (ref == null) return plain;
    sale = Math.floor((ref * (100 - o.percent)) / 100 / 100) * 100;
  } else if (o.type === "tiers") {
    const tier = [...o.tiers].sort((a, b) => b.minCents - a.minCents).find((t) => list >= t.minCents);
    if (!tier) return plain;
    sale = list - tier.offCents;
  } else {
    return plain;
  }
  // Never above the list price, never free.
  sale = Math.max(100, Math.min(list, sale));

  // Shown as a reduction only against the 30-day low, and only when it is one.
  if (ref != null && sale < ref) {
    const pct = Math.floor(((ref - sale) / ref) * 100);
    if (pct >= 1) return { saleCents: sale, referenceCents: ref, tag: `-${pct}%` };
  }
  return { saleCents: sale, referenceCents: null, tag: null };
}

/** Sample configs for the owner-only render preview (`?bfpreview=<type>`). Never priced server-side. */
export function previewCampaign(type: string, now: number = Date.now(), percent = 20): CampaignConfig | null {
  const endsAt = new Date(now + ((2 * 24 + 14) * 3600 + 3 * 60 + 12) * 1000).toISOString();
  const base = { enabled: true, startsAt: null, endsAt };
  if (type === "percent") return { ...base, banner: `Black Friday · ${percent}% off the archive`, offer: { type: "percent", percent } };
  if (type === "tiers")
    return {
      ...base,
      banner: "Black Friday · up to $2,000 off",
      offer: { type: "tiers", tiers: [{ minCents: 250000, offCents: 50000 }, { minCents: 500000, offCents: 100000 }, { minCents: 1000000, offCents: 200000 }] },
    };
  if (type === "perk") return { ...base, banner: "Black Friday · free express shipping", offer: { type: "perk", perk: "Free express shipping" } };
  if (type === "none") return { ...base, banner: "Black Friday at the archive", offer: { type: "none" } };
  return null;
}

export function barView(c: CampaignConfig | null, preview = false): CampaignBarView | null {
  if (!c) return null;
  return { banner: c.banner, endsAt: c.endsAt, perk: c.offer.type === "perk" ? c.offer.perk : null, preview };
}

/** "2d 14h 03m 12s" */
export function countdown(msLeft: number): string {
  const s = Math.max(0, Math.floor(msLeft / 1000));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d}d ${h}h ${p(m)}m ${p(sec)}s`;
}
