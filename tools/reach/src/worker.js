// reach relay: one Durable Object per room. The Windows host and any viewers join
// the room by WebSocket; the host streams JPEG frames, the viewers send input.
// The room id (32-64 random chars) is the only key, by design (AGENTS rule 34).
//
// Paths
//   /r/<room>                viewer page
//   /ws/<room>/host          host socket   (binary = JPEG frame, text = JSON)
//   /ws/<room>/view          viewer socket (binary in = frame, text out = JSON input / "a" ack)
//   /api/<room>/status       GET  {host, build, w, h, viewers}
//   /api/<room>/shot         GET  latest screen as image/jpeg (asks the host for a fresh one)
//   /api/<room>/input        POST one input event or an array of them
//   /download/reach.exe      the Windows host (static asset)
//   /download/version.txt    the published host build (self-update reads it)

import VIEWER from "./viewer.html";

const ROOM = /^[a-z0-9]{32,64}$/;
const RELAY_BUILD = "1";

const noStore = { "cache-control": "no-store" };
const json = (obj, status = 200) =>
  new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json", ...noStore } });

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const p = url.pathname.split("/").filter(Boolean);
    if (url.pathname === "/healthz") return json({ ok: true, relay: RELAY_BUILD });
    if (p[0] === "r" && p.length === 2 && ROOM.test(p[1])) {
      return new Response(VIEWER, { headers: { "content-type": "text/html; charset=utf-8", ...noStore } });
    }
    if ((p[0] === "ws" || p[0] === "api") && ROOM.test(p[1] || "")) {
      const stub = env.ROOM.get(env.ROOM.idFromName(p[1]));
      return stub.fetch(req);
    }
    if (url.pathname === "/") {
      return new Response("reach", { headers: { "content-type": "text/plain", ...noStore } });
    }
    return new Response("not found", { status: 404 });
  },
};

const OPEN = 1;
const WATCH_MS = 15000;
const HOST_SILENT_MS = 50000;
const INPUT_TYPES = new Set(["m", "b", "w", "k", "txt", "mods", "cad", "release", "click"]);

export class Room {
  constructor(state, env) {
    this.state = state;
    this.latest = null; // newest frame only; older ones are simply replaced
    this.seq = 0;
    this.views = new Map(); // ws -> {busy, sent, at}
    this.waiters = [];
    // keepalive answered at the edge without waking the object
    state.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));
  }

  sockets(tag, except) {
    return this.state.getWebSockets(tag).filter((w) => w !== except && w.readyState === OPEN);
  }
  host(except) {
    return this.sockets("host", except)[0] || null;
  }
  vs(ws) {
    let s = this.views.get(ws);
    if (!s) {
      s = { busy: false, sent: 0, at: 0 };
      this.views.set(ws, s);
    }
    return s;
  }

  status(except) {
    const h = this.host(except);
    const a = (h && h.deserializeAttachment()) || {};
    return { t: "status", host: !!h, build: a.build || null, w: a.w || 0, h: a.h || 0, os: a.os || null, viewers: this.sockets("view", except).length, relay: RELAY_BUILD };
  }

  broadcast(msg, except) {
    const s = JSON.stringify(msg);
    for (const v of this.sockets("view", except)) {
      try { v.send(s); } catch {}
    }
  }

  tellHost(force, except) {
    const h = this.host(except);
    if (!h) return;
    try { h.send(JSON.stringify({ t: "viewers", n: this.sockets("view", except).length, force })); } catch {}
  }

  sendFrame(v) {
    const s = this.vs(v);
    try {
      v.send(this.latest);
      s.busy = true;
      s.sent = this.seq;
      s.at = Date.now();
    } catch {}
  }

  async fetch(req) {
    const url = new URL(req.url);
    const p = url.pathname.split("/").filter(Boolean);

    if (p[0] === "ws") {
      if (req.headers.get("Upgrade") !== "websocket") return new Response("expected websocket", { status: 426 });
      const role = p[2] === "host" ? "host" : "view";
      const pair = new WebSocketPair();
      const [client, server] = Object.values(pair);
      if (role === "host") {
        for (const old of this.sockets("host")) {
          try { old.close(4000, "replaced"); } catch {}
        }
        this.state.acceptWebSocket(server, ["host"]);
        server.serializeAttachment({ build: url.searchParams.get("build") || "?", w: 0, h: 0, at: Date.now() });
        this.lastHostMsg = Date.now();
        this.latest = null;
        // a new host: tell it who is watching so it starts streaming at once
        const n = this.sockets("view").length;
        server.send(JSON.stringify({ t: "viewers", n, force: true }));
      } else {
        this.state.acceptWebSocket(server, ["view"]);
        this.vs(server);
        server.send(JSON.stringify(this.status()));
        if (this.latest) this.sendFrame(server);
        this.tellHost(true);
        if (!(await this.state.storage.getAlarm())) await this.state.storage.setAlarm(Date.now() + WATCH_MS);
      }
      return new Response(null, { status: 101, webSocket: client });
    }

    // agent API
    const action = p[2];
    if (action === "status") return json(this.status());
    if (action === "shot") {
      const h = this.host();
      if (!h) return json({ error: "host offline" }, 503);
      const before = this.seq;
      try { h.send(JSON.stringify({ t: "want" })); } catch {}
      await new Promise((resolve) => {
        const t = setTimeout(resolve, 6000);
        this.waiters.push(() => { clearTimeout(t); resolve(); });
      });
      if (!this.latest) return json({ error: "no frame from host" }, 504);
      return new Response(this.latest, {
        headers: { "content-type": "image/jpeg", "x-fresh": String(this.seq > before), "x-frame": String(this.seq), ...noStore },
      });
    }
    if (action === "input" && req.method === "POST") {
      const h = this.host();
      if (!h) return json({ error: "host offline" }, 503);
      let body;
      try { body = await req.json(); } catch { return json({ error: "body must be JSON" }, 400); }
      const list = Array.isArray(body) ? body : [body];
      const ok = list.filter((e) => e && typeof e === "object" && INPUT_TYPES.has(e.t));
      if (!ok.length) return json({ error: "no valid events", types: [...INPUT_TYPES] }, 400);
      h.send(JSON.stringify(ok));
      return json({ ok: true, sent: ok.length });
    }
    return json({ error: "unknown" }, 404);
  }

  async webSocketMessage(ws, msg) {
    const role = this.state.getTags(ws)[0];
    if (role === "host") {
      this.lastHostMsg = Date.now();
      if (typeof msg !== "string") {
        this.latest = msg;
        this.seq++;
        try { ws.send("k"); } catch {}
        const w = this.waiters;
        this.waiters = [];
        w.forEach((f) => f());
        const now = Date.now();
        for (const v of this.sockets("view")) {
          const s = this.vs(v);
          if (!s.busy || now - s.at > 3000) this.sendFrame(v);
        }
        return;
      }
      let m;
      try { m = JSON.parse(msg); } catch { return; }
      if (m.t === "hello") {
        ws.serializeAttachment({ build: String(m.build || "?"), w: m.w | 0, h: m.h | 0, os: m.os || null, at: Date.now() });
        this.broadcast(this.status());
      }
      return;
    }
    // viewer
    if (typeof msg !== "string") return;
    if (msg === "a") {
      const s = this.vs(ws);
      s.busy = false;
      if (this.latest && this.seq > s.sent) this.sendFrame(ws);
      return;
    }
    if (msg.length > 65536) return;
    let m;
    try { m = JSON.parse(msg); } catch { return; }
    if (!m || !INPUT_TYPES.has(m.t)) return; // only input reaches the host
    const h = this.host();
    if (h) {
      try { h.send(msg); } catch {}
    }
  }

  // A PC that loses power or network never sends a close. The host pings every 20 s
  // (answered at the edge); while someone watches, check that and drop a silent host
  // so the viewer says "PC offline" instead of showing a frozen screen.
  async alarm() {
    const h = this.host();
    if (h) {
      const ts = this.state.getWebSocketAutoResponseTimestamp(h);
      const a = h.deserializeAttachment() || {};
      const last = Math.max(ts ? ts.getTime() : 0, this.lastHostMsg || 0, a.at || 0);
      if (Date.now() - last > HOST_SILENT_MS) {
        try { h.close(4001, "silent"); } catch {}
        this.broadcast(this.status(h));
      }
    }
    if (this.sockets("view").length) await this.state.storage.setAlarm(Date.now() + WATCH_MS);
  }

  async webSocketClose(ws, code, reason) {
    this.gone(ws);
    try { ws.close(code === 1005 ? 1000 : code, reason); } catch {}
  }

  async webSocketError(ws) {
    this.gone(ws);
  }

  gone(ws) {
    const role = this.state.getTags(ws)[0];
    if (role === "view") {
      this.views.delete(ws);
      this.tellHost(false, ws);
      this.broadcast(this.status(ws), ws);
    } else if (role === "host") {
      this.broadcast(this.status(ws), ws);
    }
  }
}
