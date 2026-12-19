// supercomputer-watcher: one Durable Object ("main") that keeps the whale feeds open 24/7, plus the Worker in front
// of it. Cloudflare facts this rests on (developers.cloudflare.com, read 2026-11-21):
//  - a DO can be a WebSocket client (fetch with "Upgrade: websocket", resp.webSocket.accept()); outgoing sockets do
//    not hibernate and keep the DO in memory only "for up to 15 minutes", so an alarm every few seconds keeps it busy;
//  - CPU is 30 s per request / WebSocket message / alarm; SQLite storage is per object (store.js).
// A cron poke every minute restarts it if the alarm chain ever breaks. CORS is open (rule 34: no locks).
import { DurableObject } from "cloudflare:workers";
import ENGINE from "../../engine/settings.json";
import OVER from "../settings.json";
import SEED from "../gen/seed.json";
import LABELS from "../gen/labels.json";
import BUILD from "../gen/build.json";
import { mergeSettings } from "../../engine/src/markets.js";
import { WatchCore } from "./core.js";
import { Store } from "./store.js";
import { parseQuery, ALLOWED_OVERRIDE } from "./api.js";

const CORS = { "access-control-allow-origin": "*", "access-control-allow-methods": "GET, POST, OPTIONS", "access-control-allow-headers": "*", "cache-control": "no-store" };
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { ...CORS, "content-type": "application/json" } });

async function connect(url) {
  const r = await fetch(url.replace(/^wss:/, "https:").replace(/^ws:/, "http:"), { headers: { Upgrade: "websocket" } });
  const ws = r.webSocket;
  if (!ws) throw new Error(`no websocket upgrade (HTTP ${r.status})`);
  ws.binaryType = "arraybuffer"; // set before accept (docs); every feed sends text, this only guards a binary frame
  ws.accept();
  return ws;
}

// Diagnostic (agent tool): open one socket or GET one URL from inside the Durable Object and say what came back.
async function probe(url, mode, send) {
  const out = { url, mode };
  try {
    if (!/^wss?:/.test(url)) { const r = await fetch(url); out.status = r.status; out.headers = Object.fromEntries(r.headers); out.body = (await r.text()).slice(0, 300); return out; }
    let ws;
    if (mode === "ctor") { ws = new WebSocket(url); await new Promise((res, rej) => { ws.addEventListener("open", res); ws.addEventListener("error", (e) => rej(new Error(e.message || "error"))); ws.addEventListener("close", (e) => rej(new Error(`close ${e.code}`))); }); }
    else { const r = await fetch(url.replace(/^wss:/, "https:"), { headers: { Upgrade: "websocket" } }); out.status = r.status; out.headers = Object.fromEntries(r.headers); ws = r.webSocket; if (!ws) { out.body = (await r.text()).slice(0, 300); return out; } ws.accept(); }
    out.open = true; out.msgs = [];
    await new Promise((res) => { const t = setTimeout(res, 4000); ws.addEventListener("message", (ev) => { out.msgs.push(String(ev.data).slice(0, 200)); if (out.msgs.length >= 3) { clearTimeout(t); res(); } }); if (send) ws.send(send); });
    ws.close(1000, "probe");
  } catch (e) { out.error = e.message; }
  return out;
}

export class Watcher extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.store = new Store((q, ...a) => ctx.storage.sql.exec(q, ...a).toArray());
    this.core = null; this.booting = null; this.clients = new Set(); this.logs = [];
  }
  log(m) { const line = `${new Date().toISOString()} ${m}`; this.logs.push(line); if (this.logs.length > 300) this.logs.splice(0, 100); console.log(line); }
  settings() { return mergeSettings(mergeSettings(ENGINE, OVER), this.store.get("settingsOver", {})); }
  boot() {
    if (this.core) return Promise.resolve(this.core);
    if (!this.booting) this.booting = (async () => {
      const core = new WatchCore({ settings: this.settings(), store: this.store, connect, seed: SEED, build: BUILD.build, log: (m) => this.log(m),
        labels: { btc: new Map(LABELS.btc), xrp: new Map(LABELS.xrp), eth: new Map(LABELS.eth) } });
      await core.start();
      core.subscribe((e) => this.broadcast("whale", e));
      this.core = core; this.booting = null;
      await this.arm();
      return core;
    })().catch((e) => { this.booting = null; this.log(`boot failed: ${e.stack || e.message}`); throw e; });
    return this.booting;
  }
  async arm() { const a = await this.ctx.storage.getAlarm(); const next = Date.now() + (this.core?.S.watcher.alarmSec || 10) * 1000; if (!a || a > next + 1000 || a < Date.now()) await this.ctx.storage.setAlarm(next); }
  async alarm() {
    try { const c = await this.boot(); await c.tick(); this.broadcast(null); }
    catch (e) { this.log(`alarm: ${e.stack || e.message}`); }
    finally { await this.ctx.storage.setAlarm(Date.now() + (this.core?.S.watcher.alarmSec || 10) * 1000); }
  }
  // SSE: "event: whale" per event (same names as the office's serve.mjs --engine stream), ": ping" each alarm
  broadcast(type, e) {
    const s = type ? `event: ${type}\ndata: ${JSON.stringify(e)}\n\n` : `: ping ${Date.now()}\n\n`;
    for (const c of this.clients) c.send(s);
  }
  stream(core) {
    const { readable, writable } = new TransformStream(), w = writable.getWriter(), enc = new TextEncoder();
    const c = { send: (s) => w.write(enc.encode(s)).catch(() => this.clients.delete(c)) };
    this.clients.add(c);
    c.send(`retry: 3000\nevent: hello\ndata: ${JSON.stringify({ build: core.build, now: Date.now(), source: "supercomputer-watcher" })}\n\n`);
    for (const e of this.store.events({ order: "desc", limit: core.S.watcher.streamReplay }).reverse()) c.send(`event: whale\ndata: ${JSON.stringify(e)}\n\n`);
    return new Response(readable, { headers: { ...CORS, "content-type": "text/event-stream", connection: "keep-alive" } });
  }
  async fetch(req) {
    const u = new URL(req.url), p = u.pathname.replace(/\/+$/, "") || "/", q = parseQuery(u.searchParams);
    let core;
    try { core = await this.boot(); } catch (e) { return json({ ok: false, error: `boot: ${e.message}`, log: this.logs.slice(-30) }, 503); }
    await this.arm();
    if (p === "/poke") return json({ ok: true });
    // A deploy restarted the busy Durable Object only after ~5 minutes (seen 2026-11-21): /restart resets it onto the new code now.
    if (p === "/restart") { core.persist(); this.ctx.waitUntil((async () => { await new Promise((r) => setTimeout(r, 200)); this.ctx.abort("restart requested"); })()); return json({ ok: true, restarting: true, build: core.build }); }
    if (p === "/probe") return json(await probe(u.searchParams.get("url"), u.searchParams.get("mode") || "fetch", u.searchParams.get("send")));
    if (p === "/health") return json({ ...core.health(), streamClients: this.clients.size });
    if (p === "/log") return json({ log: this.logs.slice(-200) });
    if (p === "/whales") return json({ now: Date.now(), ...core.whales(q) });
    if (p === "/stream") return this.stream(core);
    if (p === "/events") {
      const read = () => q.since == null && q.after == null
        ? this.store.events({ ...q, order: "desc", since: 0, after: 0 }).reverse()
        : this.store.events({ ...q, since: q.since || 0, after: q.after || 0 });
      let ev = read();
      if (!ev.length && q.wait > 0) { // long-poll: answer as soon as a new event lands, or after `wait` seconds
        await new Promise((res) => { let off; const t = setTimeout(() => { off(); res(); }, q.wait * 1000); off = core.subscribe(() => { clearTimeout(t); off(); res(); }); });
        ev = read();
      }
      const last = ev[ev.length - 1];
      return json({ now: Date.now(), count: ev.length, events: ev, next: last ? { since: last.ts, after: last.id } : { since: q.since ?? null, after: q.after ?? null } });
    }
    if (p === "/reconnect") {
      const names = q.feed && q.feed !== "all" ? [q.feed] : core.feeds.map((f) => f.name), done = [];
      for (const n of names) { const f = core.feed(n); if (f) { f.reconnect(`forced via /reconnect`); done.push(n); } }
      return json({ ok: done.length > 0, reconnected: done, feeds: Object.fromEntries(core.feeds.map((f) => [f.name, f.stats()])) }, done.length ? 200 : 404);
    }
    if (p === "/settings") {
      if (req.method === "POST") { // agent orders (rule 35): change sources / limits live; the watcher restarts on them
        let body; try { body = await req.json(); } catch { return json({ ok: false, error: "send JSON" }, 400); }
        const over = Object.fromEntries(Object.entries(body || {}).filter(([k]) => ALLOWED_OVERRIDE.includes(k)));
        this.store.set("settingsOver", mergeSettings(this.store.get("settingsOver", {}), over));
        core.persist(); for (const f of core.feeds) f.stop(); this.core = null;
        const c2 = await this.boot();
        return json({ ok: true, override: this.store.get("settingsOver", {}), sources: c2.S.sources, watcher: c2.S.watcher });
      }
      return json({ override: this.store.get("settingsOver", {}), effective: core.S });
    }
    return json({ name: "supercomputer-watcher", build: core.build, endpoints: ["/health", "/events?since=<ms>&after=<id>&asset=&source=&wallet=&limit=&wait=<sec>", "/whales?asset=&h=60|300|900|3600&sort=score|size|moves|recent&limit=", "/stream (SSE: hello, whale)", "/reconnect?feed=<name>|all", "/settings (GET, POST JSON)", "/log"] });
  }
}

export default {
  async fetch(req, env) {
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    return env.WATCHER.get(env.WATCHER.idFromName("main")).fetch(req);
  },
  async scheduled(_ev, env, ctx) { ctx.waitUntil(env.WATCHER.get(env.WATCHER.idFromName("main")).fetch("https://watcher/poke")); },
};
