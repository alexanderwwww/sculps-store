// Posts the bot's trades for the last N trading days into the Training thread as Claude messages, drawn on the chart,
// so Alex can correct each entry. Usage: node tools/gold/post_days.mjs <days> <micros>
import { neon } from "@neondatabase/serverless";
const sql = neon(process.env.DATABASE_URL);
const N = +(process.argv[2] || 10), MIC = +(process.argv[3] || 20), K = MIC / 4;
const U = "https://gold.gardenbuddystore.workers.dev/api/messages";
const tf = new Intl.DateTimeFormat("en-GB", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", hour12: false });
const days = (await sql`select distinct day from gold_trades order by day desc limit ${N}`).map(r => r.day).reverse();
for (const day of days) {
  const T = await sql`select side, entry, exit, t_in, t_out, usd, kind from gold_trades where day = ${day} order by t_in`;
  const t0 = Math.min(...T.map(t => Number(t.t_in))), t1 = Math.max(...T.map(t => Number(t.t_out)));
  const drawings = [], lines = [];
  let tot = 0;
  T.forEach((t, n) => {
    const u = t.usd * K; tot += u; const won = u > 0, side = t.side > 0 ? "LONG" : "SHORT";
    const col = t.side > 0 ? "#16a06c" : "#dc3545";
    drawings.push({ type: "trade", side: t.side, size: MIC, usd: u, pts: [{ t: Number(t.t_in) / 1000, p: t.entry }, { t: Number(t.t_out) / 1000, p: t.exit }] });
    lines.push(`#${n + 1} ${side} ${tf.format(Number(t.t_in))} @${t.entry.toFixed(1)} → OUT ${tf.format(Number(t.t_out))} @${t.exit.toFixed(1)} · ${won ? "WON" : "LOST"} $${Math.abs(Math.round(u)).toLocaleString("en-US")} (${t.kind})`);
  });
  const text = `${day} · my trades on ${MIC} micro · day ${tot >= 0 ? "+" : "−"}$${Math.abs(Math.round(tot)).toLocaleString("en-US")}\n${lines.join("\n")}\nDraw where it should have been and send.`;
  const r = await fetch(U, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ author: "claude", text, t_from: Math.max(t1 + 6 * 3600e3, t0 + 6 * 3600e3) - 48 * 3600e3, t_to: Math.max(t1 + 6 * 3600e3, t0 + 6 * 3600e3), drawings }) });
  console.log(day, Math.round(tot), (await r.json()).id);
}
