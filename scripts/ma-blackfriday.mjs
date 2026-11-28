#!/usr/bin/env node
/**
 * Mysterious Archive Black Friday codes (Alex, 28 Nov 2026). Needs DATABASE_URL.
 *
 *   node scripts/ma-blackfriday.mjs migrate   adds discounts.minimum_items (idempotent)
 *   node scripts/ma-blackfriday.mjs on        creates/refreshes the two codes
 *   node scripts/ma-blackfriday.mjs off       switches both codes off (the box disappears with them)
 *   node scripts/ma-blackfriday.mjs show      codes + Black Friday leads
 *
 * The codes (ordinary discount rows, enforced server-side by checkDiscount/priceCart):
 *   CHROMEFRIDAY  25% off the order. "CHROME FRIDAY" typed with a space also works.
 *   BF50          50% off the whole order, only with 2 or more pieces in the bag (minimum_items = 2).
 * Both end Monday 30 Nov 2026 23:59 New York (= 2026-12-01T04:59:00Z). One code per order.
 * The Black Friday box on the archive shows only while both rows are live.
 */
import { neon } from "@neondatabase/serverless";

const SLUG = "mysterious-archive";
export const ENDS = "2026-11-30T23:59:00-05:00";
const sql = neon(process.env.DATABASE_URL);
const cmd = process.argv[2];

const [store] = await sql`select id from stores where slug = ${SLUG}`;
if (!store) throw new Error("store not found");

if (cmd === "migrate") {
  await sql`alter table discounts add column if not exists minimum_items integer`;
  console.log("ok: discounts.minimum_items");
} else if (cmd === "on") {
  const ends = new Date(ENDS).toISOString();
  for (const [code, value, minItems] of [["CHROMEFRIDAY", 25, null], ["BF50", 50, 2]]) {
    await sql`
      insert into discounts (store_id, code, kind, value, applies_to, ends_at, usage_limit, once_per_customer, minimum_items, active)
      values (${store.id}, ${code}, 'percentage', ${value}, 'order', ${ends}, null, false, ${minItems}, true)
      on conflict (store_id, code) do update set kind = 'percentage', value = excluded.value, applies_to = 'order',
        starts_at = null, ends_at = excluded.ends_at, usage_limit = null, once_per_customer = false,
        minimum_items = excluded.minimum_items, minimum_subtotal_cents = null, active = true`;
  }
  console.log("on: CHROMEFRIDAY 25%, BF50 50% (2+ pieces), ends", ends);
} else if (cmd === "off") {
  await sql`update discounts set active = false where store_id = ${store.id} and code in ('CHROMEFRIDAY','BF50')`;
  console.log("off");
} else if (cmd === "show") {
  console.log(await sql`select code, kind, value, minimum_items, ends_at, active, used_count from discounts where store_id = ${store.id} and code in ('CHROMEFRIDAY','BF50')`);
  console.log(await sql`select code, count(*)::int n from marketing_subscribers where store_id = ${store.id} and source = 'blackfriday' group by code`);
} else {
  console.log("usage: migrate | on | off | show");
}
