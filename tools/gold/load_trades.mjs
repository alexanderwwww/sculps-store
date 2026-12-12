// Replace the bot's trades on the site: node tools/gold/load_trades.mjs <trades.json>  (usd and size already at the shown size)
import { neon } from "@neondatabase/serverless";
import fs from "node:fs";
const sql = neon(process.env.DATABASE_URL);
const T = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
await sql`delete from gold_trades`;
const col = k => T.map(t => t[k]);
await sql.query(`insert into gold_trades (day,side,size,entry,exit,t_in,t_out,usd,kind) select * from unnest($1::text[],$2::int[],$3::int[],$4::real[],$5::real[],$6::bigint[],$7::bigint[],$8::real[],$9::text[])`,
  [col("day"), col("side"), col("size"), col("entry"), col("exit"), col("t_in"), col("t_out"), col("usd"), col("kind")]);
const [b] = await sql`select count(*)::int n, round(sum(usd)::numeric) s from gold_trades`;
console.log(b);
