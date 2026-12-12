// The agent line (Alex 2026-11-22: "no bugs, fix all, sharp machine"). Its own Durable Object, so every step is atomic.
// Tabs hold a WebSocket to it and commands are PUSHED the moment they arrive: a background tab answers at once (Chrome runs
// a hidden tab's timers about once a minute, so polling alone left commands to expire). Tabs without a socket still poll.
// A command goes to the newest build of its host (latest connection on a tie), once, and is dropped after its ttl (30 s).
// A running Durable Object keeps its old code after a deploy (proven 2026-11-22), so every change to this class bumps
// LINE_VER and the line lives in the object named for that version.
// v7 (24 Nov 2026): a 'tabs' answer was pushed out of the last-40 list by busy bots before its caller read it, and every
// host-less command timed out while the Kraken tab was frozen. So:
//   - every answer is also kept under its own id for 15 minutes: GET /agent/result?id=…&wait=20 returns it the moment it
//     lands (long-poll, no 0.5 s polling); POST /agent/cmd?wait=20 sends and waits in one call
//   - a command without a host goes to the extension's background ("bg", build 856+), which answers even when a page is
//     frozen; with no background on the line it keeps the old meaning, pro.kraken.com
export const LINE_VER = 7;
export const KEEP_MS = 15 * 60e3, KEEP_N = 2000, LIST_N = 40, MAX_WAIT = 25;
export const LEGACY_HOST = "pro.kraken.com";

export class Line {
  constructor(state) { this.state = state; this.st = state.storage; this.waiters = new Map(); try { state.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong")); } catch {} }
  async j(k, d) { const v = await this.st.get(k); return v === undefined ? d : v; }
  pick(host) { // the newest build's socket for this host, latest connection on a tie
    let best = null, bb = null;
    for (const ws of this.state.getWebSockets(host)) { if (ws.readyState !== 1) continue; const a = ws.deserializeAttachment() || {}; if (!bb || a.build > bb.build || (a.build === bb.build && a.at > bb.at)) { best = ws; bb = a; } }
    return best;
  }
  async deliver(host) { // push live queued commands down the socket; a sent command stays queued until its result
    // arrives (a socket can accept a send and be dead) and is sent again after 5 s; the tab runs each id once
    const ws = this.pick(host); if (!ws) return 0; const now = Date.now();
    const q = await this.j("q", []), keep = []; let n = 0;
    for (const c of q) { if (now - c.at >= (c.ttl || 30) * 1000) continue;
      if (c.host === host && !(c.sent > now - 5e3)) { try { ws.send(JSON.stringify(c)); c.sent = now; n++; } catch {} }
      keep.push(c); }
    await this.st.put("q", keep); if (keep.some((c) => c.sent)) await this.st.setAlarm(Date.now() + 6e3); return n;
  }
  async alarm() { const q = await this.j("q", []); for (const h of new Set(q.map((c) => c.host))) await this.deliver(h); } // resend what got no answer
  async fetch(req) {
    if (req.headers.get("Upgrade") === "websocket") {
      const u = new URL(req.url), host = u.searchParams.get("host"), build = +u.searchParams.get("build") || 0;
      if (!host) return new Response("host required", { status: 400 });
      const pair = new WebSocketPair(), [client, server] = Object.values(pair);
      this.state.acceptWebSocket(server, [host]); server.serializeAttachment({ host, build, at: Date.now() });
      await this.st.put("seen:" + host, Date.now()); await this.deliver(host);
      return new Response(null, { status: 101, webSocket: client });
    }
    const { op, host, build, val, id, wait } = await req.json(), now = Date.now();
    if (op === "ver") return Response.json({ ver: LINE_VER });
    if (op === "push") {
      if (val.anyHost && !this.pick("bg")) val.host = LEGACY_HOST; // no background on the line: the old default
      const q = await this.j("q", []); q.push(val); await this.st.put("q", q.slice(-50)); const pushed = await this.deliver(val.host);
      return Response.json({ ok: true, pushed: pushed > 0, host: val.host });
    }
    if (op === "next") {
      const mx = await this.j("max:" + host, { build: 0, at: 0 }), stale = now - mx.at > 25e3; // less than a command's ttl
      if (build < mx.build && !stale) return Response.json({ c: null, older: true });
      await this.st.put("max:" + host, { build: stale ? build : Math.max(build, mx.build), at: now }); await this.st.put("seen:" + host, now);
      const q = await this.j("q", []), live = q.filter((c) => now - c.at < (c.ttl || 30) * 1000), i = live.findIndex((c) => c.host === host && !(c.sent > now - 5e3));
      const c = i >= 0 ? live.splice(i, 1)[0] : null; if (c || live.length !== q.length) await this.st.put("q", live);
      return Response.json({ c });
    }
    if (op === "result") { await this.result(val); return Response.json({ ok: true }); }
    if (op === "get") return Response.json({ r: await this.get(id, Math.min(+wait || 0, MAX_WAIT)) });
    if (op === "results") {
      const live = {}; for (const ws of this.state.getWebSockets()) { const a = ws.deserializeAttachment() || {}; (live[a.host] = live[a.host] || []).push(a.build); }
      return Response.json({ results: await this.j("r", []), live, seen: await this.j("seen:pro.kraken.com", 0), seenTV: await this.j("seen:www.tradingview.com", 0), seenHL: await this.j("seen:app.hyperliquid.xyz", 0), seenBG: await this.j("seen:bg", 0) });
    }
    return Response.json({ error: "unknown op " + op }, { status: 400 });
  }
  // one answer by id; with wait (seconds) it returns the moment the answer lands, or null when the wait is over
  async get(id, wait = 0) {
    if (!id) return null;
    const have = await this.st.get("r:" + id); if (have !== undefined || !wait) return have ?? null;
    return new Promise((res) => {
      const t = setTimeout(() => { const ws = this.waiters.get(id) || []; this.waiters.set(id, ws.filter((f) => f !== done)); if (!this.waiters.get(id).length) this.waiters.delete(id); res(null); }, wait * 1000);
      const done = (v) => { clearTimeout(t); res(v); };
      this.waiters.set(id, [...(this.waiters.get(id) || []), done]);
    });
  }
  async result(val) {
    if (val && val.id && (await this.st.get("r:" + val.id)) !== undefined) return; // each id answers once
    const r = await this.j("r", []); if (val && val.id && r.some((x) => x.id === val.id)) return;
    r.unshift(val); await this.st.put("r", r.slice(0, LIST_N));
    if (val && val.id) {
      await this.st.put("r:" + val.id, val);
      const now = Date.now(), idx = [...(await this.j("ri", [])), [val.id, now]], keep = idx.filter(([, at], i) => now - at < KEEP_MS && i >= idx.length - KEEP_N);
      const gone = idx.filter((x) => !keep.includes(x)).map(([k]) => "r:" + k); if (gone.length) await this.st.delete(gone);
      await this.st.put("ri", keep);
      const q = await this.j("q", []), k = q.filter((c) => c.id !== val.id); if (k.length !== q.length) await this.st.put("q", k);
      const ws = this.waiters.get(val.id); if (ws) { this.waiters.delete(val.id); for (const f of ws) f(val); }
    }
  }
  async webSocketMessage(ws, msg) {
    const a = ws.deserializeAttachment() || {}; await this.st.put("seen:" + a.host, Date.now());
    let v = null; try { v = JSON.parse(msg); } catch {} if (v && v.id) await this.result({ at: Date.now(), ...v });
  }
  async webSocketClose(ws, code) { try { ws.close(code === 1005 || code === 1006 ? 1000 : code); } catch {} const a = ws.deserializeAttachment() || {}; if (a.host) await this.deliver(a.host); }
  async webSocketError() {}
}

// /agent/* on the worker. ns = the LINE namespace. Tabs stay connected to the line object they joined until they reload, so
// after an update the previous object still holds live sockets: commands go there too when the new one has none for that
// host, and answers are looked up in both.
export async function agentRoute(req, ns) {
  const u = new URL(req.url), cors = { "access-control-allow-origin": "*", "access-control-allow-headers": "*", "content-type": "application/json" };
  if (req.method === "OPTIONS") return new Response(null, { headers: cors });
  const stub = (v) => ns.get(ns.idFromName("line-" + v)), call = (s) => (b) => s.fetch("https://line/", { method: "POST", body: JSON.stringify(b) }).then((r) => r.json());
  const line = stub(LINE_VER), L = call(line), P0 = call(stub(LINE_VER - 1)), P = (b) => P0(b).catch(() => ({}));
  const out = (d) => new Response(JSON.stringify(d), { headers: cors });
  const secs = (v) => Math.max(0, Math.min(+v || 0, 120));
  // the answer for one id: long-polls the new object in short slices and checks the previous one between them
  async function find(id, wait) {
    const end = Date.now() + wait * 1000;
    for (;;) {
      const left = Math.max(0, (end - Date.now()) / 1000);
      const [a, b] = await Promise.all([L({ op: "get", id, wait: Math.min(left, 3) }), P({ op: "get", id })]);
      if (a && a.r) return a.r; if (b && b.r) return b.r;
      if (b && b.error) { const old = await P({ op: "results" }); const m = (old.results || []).find((x) => x.id === id); if (m) return m; } // v6 has no "get"
      if (Date.now() >= end) return null;
    }
  }
  if (u.pathname === "/agent/cmd" && req.method === "POST") {
    const body = JSON.parse(await req.text()), c = { ...body, id: Date.now().toString(36) + Math.random().toString(36).slice(2, 5), at: Date.now() };
    if (!c.host) { c.host = "bg"; c.anyHost = true; }
    const r = await L({ op: "push", val: c }); c.host = r.host || c.host;
    if (!r.pushed) await P({ op: "push", val: c });
    const wait = secs(u.searchParams.get("wait")); if (!wait) return out(c);
    const res = await find(c.id, wait); return out({ ...c, result: res, timeout: !res || undefined });
  }
  if (u.pathname === "/agent/next") { if (!u.searchParams.get("host")) return out(null); const { c } = await L({ op: "next", host: u.searchParams.get("host"), build: +u.searchParams.get("build") || 0 }); return out(c); }
  if (u.pathname === "/agent/result" && req.method === "POST") { await L({ op: "result", val: { at: Date.now(), ...JSON.parse(await req.text()) } }); return out({}); }
  if (u.pathname === "/agent/result") { const id = u.searchParams.get("id"); if (!id) return new Response('{"error":"id required"}', { status: 400, headers: cors }); const r = await find(id, secs(u.searchParams.get("wait"))); return out(r ? { result: r } : { result: null, timeout: true }); }
  if (u.pathname === "/agent/results") { const [a, b] = await Promise.all([L({ op: "results" }), P({ op: "results" })]); const seen = new Set(), res = [...(a.results || []), ...(b.results || [])].sort((x, y) => (y.at || 0) - (x.at || 0)).filter((x) => !x.id || (!seen.has(x.id) && seen.add(x.id)));
    const live = { ...(b.live || {}) }; for (const [h, v] of Object.entries(a.live || {})) live[h] = [...(live[h] || []), ...v];
    return out({ ...a, results: res.slice(0, LIST_N), live, seen: Math.max(a.seen || 0, b.seen || 0), seenTV: Math.max(a.seenTV || 0, b.seenTV || 0), seenHL: Math.max(a.seenHL || 0, b.seenHL || 0) }); }
  if (u.pathname === "/agent/ver") return out(await L({ op: "ver" }));
  if (u.pathname === "/agent/ws") return line.fetch(new Request("https://line/ws" + u.search, req));
  return new Response("{}", { status: 404, headers: cors });
}
