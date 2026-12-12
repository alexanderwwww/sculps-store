// gold: Alex's gold-bot dashboard and training room, on his Cloudflare (gold.gardenbuddystore.workers.dev).
// Bot tab: the gold chart with every trade the bot took. Training tab: Alex draws on the chart and sends it; Claude reads the
// exact drawings (time + price) from /api/messages and answers with its own drawings through the same endpoint.
// Data lives in Neon: gold_candles (30-min), gold_trades (bot trades), gold_msgs (training messages).
import { neon } from "@neondatabase/serverless";
import PAGE from "./page.html";

const J = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store", "access-control-allow-origin": "*" } });
const num = (v, d) => { const n = Number(v); return Number.isFinite(n) ? n : d; };

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const p = url.pathname;
    if (req.method === "OPTIONS") return new Response(null, { headers: { "access-control-allow-origin": "*", "access-control-allow-methods": "GET,POST", "access-control-allow-headers": "content-type" } });
    if (p === "/" || p === "/index.html") return new Response(PAGE, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
    if (!p.startsWith("/api/")) return new Response("Not found", { status: 404 });
    const sql = neon(env.DATABASE_URL);
    try {
      if (p === "/api/candles") {
        const to = num(url.searchParams.get("to"), Date.now());
        const from = num(url.searchParams.get("from"), to - 3 * 864e5);
        const rows = await sql`select t, o, h, l, c from gold_candles where t >= ${from} and t <= ${to} order by t limit 3000`;
        return J(rows.map(r => [Number(r.t), r.o, r.h, r.l, r.c]));
      }
      if (p === "/api/range") {
        const [r] = await sql`select min(t) mn, max(t) mx from gold_candles`;
        return J({ min: Number(r.mn), max: Number(r.mx) });
      }
      if (p === "/api/trades") {
        const to = num(url.searchParams.get("to"), Date.now());
        const from = num(url.searchParams.get("from"), to - 3 * 864e5);
        const rows = await sql`select day, side, size, entry, exit, t_in, t_out, usd, kind from gold_trades where t_out >= ${from} and t_in <= ${to} order by t_in`;
        return J(rows.map(r => ({ ...r, t_in: Number(r.t_in), t_out: Number(r.t_out) })));
      }
      if (p === "/api/days") {
        const rows = await sql`select day, round(sum(usd)::numeric) usd, count(*)::int n from gold_trades group by day order by day desc limit 400`;
        return J(rows.map(r => ({ day: r.day, usd: Number(r.usd), n: r.n })));
      }
      if (p === "/api/stats") {
        const days = Math.min(400, num(url.searchParams.get("days"), 30));
        const [mx] = await sql`select max(day) d from gold_trades`;
        const since = new Date(new Date(mx.d + "T00:00:00Z").getTime() - days * 864e5).toISOString().slice(0, 10);
        const [s] = await sql`with d as (select day, sum(usd) u from gold_trades where day > ${since} group by day)
          select (select round(sum(usd)::numeric) from gold_trades where day > ${since}) profit,
                 (select round(100.0*avg((usd>0)::int)) from gold_trades where day > ${since}) win,
                 (select round(min(u)::numeric) from d) worst, (select count(*) from d)::int ndays, ${since}::text since, ${mx.d}::text upto`;
        return J({ profit: Number(s.profit), win: Number(s.win), worst: Number(s.worst), days: s.ndays, since: s.since, upto: s.upto });
      }
      if (p === "/api/messages" && req.method === "GET") {
        const lim = Math.min(200, num(url.searchParams.get("limit"), 50));
        const rows = await sql`select id, author, text, t_from, t_to, drawings, created_at from gold_msgs order by id desc limit ${lim}`;
        return J(rows.map(r => ({ ...r, t_from: Number(r.t_from), t_to: Number(r.t_to) })));
      }
      if (p === "/api/messages" && req.method === "POST") {
        const raw = await req.text();
        if (raw.length > 400000) return J({ error: "too big" }, 413);
        let b; try { b = JSON.parse(raw); } catch { return J({ error: "bad json" }, 400); }
        const author = b.author === "claude" ? "claude" : "alex";
        const text = String(b.text || "").slice(0, 4000);
        const drawings = Array.isArray(b.drawings) ? b.drawings.slice(0, 300) : [];
        if (!text && !drawings.length) return J({ error: "empty" }, 400);
        const tf = num(b.t_from, null), tt = num(b.t_to, null);
        const [r] = await sql`insert into gold_msgs (author, text, t_from, t_to, drawings) values (${author}, ${text}, ${tf}, ${tt}, ${JSON.stringify(drawings)}::jsonb) returning id, created_at`;
        return J({ ok: true, id: r.id, created_at: r.created_at });
      }
      return J({ error: "not found" }, 404);
    } catch (e) {
      console.log(JSON.stringify({ err: String(e && e.message || e), path: p }));
      return J({ error: "server" }, 500);
    }
  },
};
