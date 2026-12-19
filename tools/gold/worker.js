// gold: Alex's gold-bot dashboard and training room, on his Cloudflare (gold.gardenbuddystore.workers.dev).
// Bot tab: the gold chart with every trade the bot took. Training tab: Alex draws on the chart and sends it; Claude reads the
// exact drawings (time + price) from /api/messages and answers with its own drawings through the same endpoint.
// Data lives in Neon: gold_candles (30-min), gold_trades (bot trades), gold_msgs (training messages).
import { neon } from "@neondatabase/serverless";
import PAGE from "./page.html";

const J = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "content-type": "application/json", "cache-control": "no-store", "access-control-allow-origin": "*" } });
const num = (v, d) => { const n = Number(v); return Number.isFinite(n) ? n : d; };
// Files (photos, videos) live in Neon in 1 MB chunks, because R2 is switched off on the account.
const CH = 1048576, MAXF = 200 * 1048576;
const HEX = Array.from({ length: 256 }, (_, i) => i.toString(16).padStart(2, "0"));
const HL = new Uint8Array(128); for (let i = 0; i < 16; i++) { HL["0123456789abcdef".charCodeAt(i)] = i; HL["0123456789ABCDEF".charCodeAt(i)] = i; }
const toHex = u8 => { let s = "\\x"; for (let i = 0; i < u8.length; i++) s += HEX[u8[i]]; return s; };
function fromDb(v) {
  if (v instanceof Uint8Array) return v;
  if (v && v.type === "Buffer" && Array.isArray(v.data)) return new Uint8Array(v.data);
  // fast hex decode (char-code lookup): parseInt per byte ran out of CPU on files over ~90 MB
  const h = String(v), o = h.startsWith("\\x") ? 2 : 0, n = (h.length - o) >> 1, u = new Uint8Array(n);
  for (let i = 0, j = o; i < n; i++, j += 2) u[i] = (HL[h.charCodeAt(j)] << 4) | HL[h.charCodeAt(j + 1)];
  return u;
}
async function ensureFiles(sql) {
  await sql`create table if not exists gold_files (id serial primary key, name text, type text, size bigint, done bool default false, created_at timestamptz default now())`;
  await sql`create table if not exists gold_file_chunks (file_id int, i int, data bytea, primary key (file_id, i))`;
  await sql`alter table gold_msgs add column if not exists files jsonb`;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const p = url.pathname;
    if (req.method === "OPTIONS") return new Response(null, { headers: { "access-control-allow-origin": "*", "access-control-allow-methods": "GET,POST,PUT", "access-control-allow-headers": "content-type" } });
    if (p === "/" || p === "/index.html") return new Response(PAGE, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
    if (!p.startsWith("/api/")) return new Response("Not found", { status: 404 });
    const sql = neon(env.DATABASE_URL);
    if (p === "/api/build") { // page build + bot-trades version: an open tab reloads when either changes
      let h = 0; for (let i = 0; i < PAGE.length; i++) h = (h * 31 + PAGE.charCodeAt(i)) | 0;
      const [v] = await sql`select count(*)::int n, coalesce(round(sum(usd)::numeric),0)::text s from gold_trades`;
      return new Response(JSON.stringify({ build: (h >>> 0).toString(36) + "." + v.n + "." + v.s }), { headers: { "content-type": "application/json", "cache-control": "no-store" } }); }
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
      if (p === "/api/upload/start" && req.method === "POST") {
        await ensureFiles(sql);
        const b = await req.json().catch(() => ({}));
        const size = num(b.size, 0);
        if (!(size > 0) || size > MAXF) return J({ error: "file must be under 200 MB" }, 413);
        const [r] = await sql`insert into gold_files (name, type, size) values (${String(b.name || "file").slice(0, 200)}, ${String(b.type || "application/octet-stream").slice(0, 100)}, ${size}) returning id`;
        return J({ id: r.id, chunk: CH });
      }
      let m;
      if ((m = p.match(/^\/api\/upload\/(\d+)\/(\d+)$/)) && req.method === "PUT") {
        const id = +m[1], i = +m[2];
        const [f] = await sql`select size, done from gold_files where id = ${id}`;
        if (!f || f.done || i * CH >= Number(f.size)) return J({ error: "bad chunk" }, 400);
        const u8 = new Uint8Array(await req.arrayBuffer());
        if (u8.length > CH || !u8.length) return J({ error: "chunk size" }, 400);
        await sql`insert into gold_file_chunks (file_id, i, data) values (${id}, ${i}, ${toHex(u8)}::bytea) on conflict (file_id, i) do update set data = excluded.data`;
        return J({ ok: true });
      }
      if ((m = p.match(/^\/api\/upload\/(\d+)\/done$/)) && req.method === "POST") {
        const id = +m[1];
        const [f] = await sql`select size from gold_files where id = ${id}`;
        if (!f) return J({ error: "no file" }, 404);
        const [c] = await sql`select count(*)::int n, coalesce(sum(length(data)),0)::bigint b from gold_file_chunks where file_id = ${id}`;
        if (Number(c.b) !== Number(f.size)) return J({ error: "incomplete", got: Number(c.b), want: Number(f.size) }, 409);
        await sql`update gold_files set done = true where id = ${id}`;
        return J({ ok: true, id });
      }
      if ((m = p.match(/^\/api\/file\/(\d+)$/))) {
        const id = +m[1];
        const [f] = await sql`select name, type, size from gold_files where id = ${id} and done`;
        if (!f) return new Response("Not found", { status: 404 });
        const size = Number(f.size), rg = req.headers.get("range");
        const head = { "content-type": f.type, "accept-ranges": "bytes", "cache-control": "public, max-age=31536000, immutable", "content-disposition": `inline; filename="${encodeURIComponent(f.name)}"` };
        let a = 0, z = size - 1, status = 200;
        if (rg) {
          const q = rg.match(/bytes=(\d*)-(\d*)/);
          if (q) { if (q[1] === "" && q[2]) { a = Math.max(0, size - +q[2]); } else { a = +q[1] || 0; if (q[2]) z = Math.min(size - 1, +q[2]); } }
          if (a >= size) return new Response(null, { status: 416, headers: { "content-range": `bytes */${size}` } });
          z = Math.min(z, a + 8 * CH - 1); status = 206; head["content-range"] = `bytes ${a}-${z}/${size}`;
        }
        head["content-length"] = String(z - a + 1);
        const c0 = Math.floor(a / CH), c1 = Math.floor(z / CH);
        // 8 chunks (8 MB) per database read, so a 200 MB file stays well under the worker's per-request call limit
        let ci = c0;
        const stream = new ReadableStream({
          async pull(ctrl) {
            if (ci > c1) { ctrl.close(); return; }
            const hi = Math.min(c1, ci + 7);
            const rows = await sql`select i, data from gold_file_chunks where file_id = ${id} and i >= ${ci} and i <= ${hi} order by i`;
            for (const row of rows) {
              const k = row.i, u = fromDb(row.data), s0 = k === c0 ? a - k * CH : 0, s1 = k === c1 ? z - k * CH + 1 : u.length;
              ctrl.enqueue(u.subarray(s0, s1));
            }
            ci = hi + 1;
          },
        });
        return new Response(stream, { status, headers: head });
      }
      if (p === "/api/messages" && req.method === "GET") {
        const lim = Math.min(200, num(url.searchParams.get("limit"), 50));
        await ensureFiles(sql);
        const rows = await sql`select id, author, text, t_from, t_to, drawings, files, created_at from gold_msgs order by id desc limit ${lim}`;
        return J(rows.map(r => ({ ...r, t_from: Number(r.t_from), t_to: Number(r.t_to) })));
      }
      if (p === "/api/messages" && req.method === "POST") {
        const raw = await req.text();
        if (raw.length > 400000) return J({ error: "too big" }, 413);
        let b; try { b = JSON.parse(raw); } catch { return J({ error: "bad json" }, 400); }
        const author = b.author === "claude" ? "claude" : "alex";
        const text = String(b.text || "").slice(0, 4000);
        const drawings = Array.isArray(b.drawings) ? b.drawings.slice(0, 300) : [];
        const files = Array.isArray(b.files) ? b.files.slice(0, 20).map(f => ({ id: num(f.id, 0), name: String(f.name || "").slice(0, 200), type: String(f.type || "").slice(0, 100) })).filter(f => f.id > 0) : [];
        if (!text && !drawings.length && !files.length) return J({ error: "empty" }, 400);
        await ensureFiles(sql);
        const tf = num(b.t_from, null), tt = num(b.t_to, null);
        const [r] = await sql`insert into gold_msgs (author, text, t_from, t_to, drawings, files) values (${author}, ${text}, ${tf}, ${tt}, ${JSON.stringify(drawings)}::jsonb, ${JSON.stringify(files)}::jsonb) returning id, created_at`;
        return J({ ok: true, id: r.id, created_at: r.created_at });
      }
      return J({ error: "not found" }, 404);
    } catch (e) {
      console.log(JSON.stringify({ err: String(e && e.message || e), path: p }));
      return J({ error: "server" }, 500);
    }
  },
};
