// Networking without a framework: Node 22's built-in WebSocket and fetch. A socket reconnects by itself with
// back-off and is recycled when it goes silent, so a dead feed never looks like a quiet market.
export class Feed {
  constructor({ name, url, onOpen, onMessage, silenceSec = 60, log = () => {} }) {
    Object.assign(this, { name, url, onOpen, onMessage, silenceSec, log });
    this.msgs = 0; this.bytes = 0; this.opens = 0; this.errors = 0; this.closed = false; this.backoff = 1000;
  }
  start() { this.#connect(); return this; }
  send(obj) { if (this.ws && this.ws.readyState === 1) this.ws.send(typeof obj === "string" ? obj : JSON.stringify(obj)); }
  stop() { this.closed = true; clearInterval(this.watch); try { this.ws && this.ws.close(); } catch {} }
  #connect() {
    if (this.closed) return;
    let ws;
    try { ws = new WebSocket(this.url); } catch (e) { this.errors++; this.log(`${this.name} connect failed: ${e.message}`); return this.#retry(); }
    this.ws = ws; this.last = Date.now();
    ws.onopen = () => { this.opens++; this.backoff = 1000; this.log(`${this.name} open`); try { this.onOpen && this.onOpen(this); } catch (e) { this.log(`${this.name} onOpen: ${e.message}`); } };
    ws.onmessage = (ev) => {
      this.last = Date.now(); this.msgs++;
      const s = typeof ev.data === "string" ? ev.data : Buffer.from(ev.data).toString("utf8"); this.bytes += s.length;
      let j; try { j = JSON.parse(s); } catch { return; }
      try { this.onMessage(j, this); } catch (e) { this.errors++; this.log(`${this.name} handler: ${e.stack || e.message}`); }
    };
    ws.onerror = (ev) => { this.errors++; this.log(`${this.name} error: ${ev.message || ev.error?.message || "socket error"}`); };
    ws.onclose = (ev) => { this.log(`${this.name} closed ${ev.code}`); if (this.ws === ws) this.#retry(); };
    clearInterval(this.watch);
    this.watch = setInterval(() => { if (Date.now() - this.last > this.silenceSec * 1000) { this.log(`${this.name} silent ${this.silenceSec}s, reconnecting`); const w = this.ws; this.ws = null; try { w.close(); } catch {} this.#retry(); } }, 5000);
  }
  #retry() {
    if (this.closed || this.pendingRetry) return;
    clearInterval(this.watch);
    this.pendingRetry = setTimeout(() => { this.pendingRetry = null; this.#connect(); }, this.backoff);
    this.backoff = Math.min(60000, this.backoff * 2);
  }
  stats() { return { msgs: this.msgs, bytes: this.bytes, opens: this.opens, errors: this.errors }; }
}

// A small queue that spaces out REST calls (Hyperliquid info allows 1200 weight a minute per IP).
export class Limiter {
  constructor(perSec = 3) { this.gap = 1000 / perSec; this.q = []; this.busy = false; }
  run(fn) { return new Promise((res, rej) => { this.q.push({ fn, res, rej }); this.#pump(); }); }
  get length() { return this.q.length; }
  async #pump() {
    if (this.busy) return; this.busy = true;
    while (this.q.length) {
      const { fn, res, rej } = this.q.shift();
      try { res(await fn()); } catch (e) { rej(e); }
      await new Promise((r) => setTimeout(r, this.gap));
    }
    this.busy = false;
  }
}

export async function postJson(url, body, { timeoutMs = 15000 } = {}) {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(timeoutMs) });
  if (!r.ok) throw new Error(`${url} ${r.status}`);
  return r.json();
}
export async function getJson(url, { timeoutMs = 30000 } = {}) {
  const r = await fetch(url, { signal: AbortSignal.timeout(timeoutMs) });
  if (!r.ok) throw new Error(`${url} ${r.status}`);
  return r.json();
}
