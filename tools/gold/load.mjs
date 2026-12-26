// Loads gold candles and the bot's trades into Neon for the gold dashboard. Run: node tools/gold/load.mjs <export.json>
import { neon } from "@neondatabase/serverless";
import fs from "node:fs";
const sql = neon(process.env.DATABASE_URL);
const d = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
await sql`create table if not exists gold_candles (t bigint primary key, o real, h real, l real, c real)`;
await sql`create table if not exists gold_trades (id serial primary key, day text, side int, size int, entry real, exit real, t_in bigint, t_out bigint, usd real, kind text)`;
await sql`create table if not exists gold_msgs (id serial primary key, author text not null, text text, t_from bigint, t_to bigint, drawings jsonb, created_at timestamptz default now())`;
for (let i = 0; i < d.candles.length; i += 1000) {
  const ch = d.candles.slice(i, i + 1000);
  await sql.query(
    `insert into gold_candles (t,o,h,l,c) select * from unnest($1::bigint[],$2::real[],$3::real[],$4::real[],$5::real[]) on conflict (t) do update set o=excluded.o,h=excluded.h,l=excluded.l,c=excluded.c`,
    [ch.map(x => x[0]), ch.map(x => x[1]), ch.map(x => x[2]), ch.map(x => x[3]), ch.map(x => x[4])]);
}
await sql`delete from gold_trades`;
const T = d.trades;
await sql.query(
  `insert into gold_trades (day,side,size,entry,exit,t_in,t_out,usd,kind) select * from unnest($1::text[],$2::int[],$3::int[],$4::real[],$5::real[],$6::bigint[],$7::bigint[],$8::real[],$9::text[])`,
  [T.map(x => x.day), T.map(x => x.side), T.map(x => x.size), T.map(x => x.entry), T.map(x => x.exit), T.map(x => x.t_in), T.map(x => x.t_out), T.map(x => x.usd), T.map(x => x.kind)]);
const [a] = await sql`select count(*)::int n, min(t) mn, max(t) mx from gold_candles`;
const [b] = await sql`select count(*)::int n, round(sum(usd)::numeric) s from gold_trades`;
console.log("candles", a.n, "trades", b.n, "total usd", b.s);
