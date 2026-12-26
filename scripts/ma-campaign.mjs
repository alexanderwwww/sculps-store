#!/usr/bin/env node
/**
 * Mysterious Archive campaign switch (Black Friday). Needs DATABASE_URL.
 *
 *   node scripts/ma-campaign.mjs show
 *   node scripts/ma-campaign.mjs on percent 20   --ends 2026-12-01T23:59:00-05:00 [--starts ISO] [--banner "Black Friday · 20% off the archive"]
 *   node scripts/ma-campaign.mjs on tiers 2500:500,5000:1000,10000:2000 --ends ...      (dollars: piece price from : amount off)
 *   node scripts/ma-campaign.mjs on perk "Free express shipping" --ends ...
 *   node scripts/ma-campaign.mjs on none --ends ...
 *   node scripts/ma-campaign.mjs off
 *   node scripts/ma-campaign.mjs migrate            (adds stores.campaign + variants.reference_cents, idempotent)
 *   node scripts/ma-campaign.mjs fill-reference [file]   (default catalogue/mysterious-archive/prices-before-15pct-2026-11-28.json)
 *
 * "on" writes the config and the site reads it on the next request: no deploy.
 * The server enforces the window; after --ends the prices are back by themselves.
 * fill-reference sets reference_cents = the lower of the file's price and the
 * current price (the lowest of the last 30 days). It never touches price_cents.
 */
import { neon } from "@neondatabase/serverless";
import { readFileSync } from "node:fs";

const SLUG = "mysterious-archive";
const sql = neon(process.env.DATABASE_URL);
const [cmd, ...rest] = process.argv.slice(2);
const flag = (name) => {
  const i = rest.indexOf(`--${name}`);
  return i >= 0 ? rest[i + 1] : null;
};
const iso = (v, what) => {
  const t = Date.parse(v ?? "");
  if (!Number.isFinite(t) || !/(Z|[+-]\d\d:\d\d)$/.test(v)) throw new Error(`${what}: give an ISO time with its offset, e.g. 2026-12-01T23:59:00-05:00`);
  return new Date(t).toISOString();
};

async function store() {
  const [s] = await sql`select id, campaign from stores where slug = ${SLUG}`;
  if (!s) throw new Error("store not found");
  return s;
}

if (cmd === "migrate") {
  await sql`alter table stores add column if not exists campaign jsonb`;
  await sql`alter table variants add column if not exists reference_cents integer`;
  console.log("ok: stores.campaign, variants.reference_cents");
} else if (cmd === "fill-reference") {
  const file = rest[0] ?? "catalogue/mysterious-archive/prices-before-15pct-2026-11-28.json";
  const rows = JSON.parse(readFileSync(file, "utf8"));
  const s = await store();
  let set = 0, missing = 0;
  for (const r of rows) {
    if (!r?.id || !Number.isInteger(r.price_cents)) continue;
    const done = await sql`
      update variants v set reference_cents = least(${r.price_cents}::int, v.price_cents)
      from products p
      where v.id = ${r.id} and p.id = v.product_id and p.store_id = ${s.id}
      returning v.id`;
    if (done.length) set++;
    else missing++;
  }
  const [{ n }] = await sql`select count(*)::int n from variants v join products p on p.id = v.product_id where p.store_id = ${s.id} and v.reference_cents is null`;
  console.log(`reference set on ${set} variants from ${file}; ${missing} ids not found; ${n} store variants still without a reference (no reduction will ever be shown on them)`);
} else if (cmd === "off") {
  const s = await store();
  const c = s.campaign ? { ...s.campaign, enabled: false } : null;
  await sql`update stores set campaign = ${c ? JSON.stringify(c) : null}::jsonb where id = ${s.id}`;
  console.log("campaign OFF", c ? JSON.stringify(c) : "(none)");
} else if (cmd === "on") {
  const [type, arg] = rest;
  let offer;
  if (type === "percent") {
    const percent = Number(arg);
    if (!(percent > 0 && percent < 100)) throw new Error("percent: a number between 1 and 99");
    offer = { type, percent };
  } else if (type === "tiers") {
    const tiers = String(arg ?? "").split(",").map((p) => {
      const [from, off] = p.split(":").map(Number);
      if (!(from > 0 && off > 0 && off < from)) throw new Error(`tier "${p}": write priceFrom:amountOff in dollars`);
      return { minCents: Math.round(from * 100), offCents: Math.round(off * 100) };
    });
    offer = { type, tiers };
  } else if (type === "perk") {
    if (!arg) throw new Error('perk: give the text, e.g. "Free express shipping"');
    offer = { type, perk: arg };
  } else if (type === "none") {
    offer = { type };
  } else throw new Error("offer type: percent | tiers | perk | none");
  const endsAt = iso(flag("ends"), "--ends");
  const startsAt = flag("starts") ? iso(flag("starts"), "--starts") : null;
  const banner = flag("banner") ?? "Black Friday";
  const c = { enabled: true, startsAt, endsAt, banner, offer };
  const s = await store();
  await sql`update stores set campaign = ${JSON.stringify(c)}::jsonb where id = ${s.id}`;
  console.log("campaign ON", JSON.stringify(c));
} else if (cmd === "show" || !cmd) {
  const s = await store();
  console.log(JSON.stringify(s.campaign, null, 1));
} else {
  console.log("commands: show | on <type> ... | off | migrate | fill-reference [file]");
}
