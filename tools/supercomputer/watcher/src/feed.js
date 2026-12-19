// One outbound WebSocket that never stays dead. Same job as engine/src/net.js Feed, but the socket is opened by an
// injected `connect(url)` (a Durable Object uses fetch() with "Upgrade: websocket"; tests pass a fake), and the
// health check is driven from outside (the Durable Object alarm), because timers alone do not keep a DO in memory.
export class Feed {
  constructor({ name, url, connect, onOpen, onMessage, silenceSec = 90, pingSec = 0, ping = null, log = () => {}, now = () => Date.now(), timer = (f, ms) => setTimeout(f, ms) }) {
    Object.assign(this, { name, url, connect, onOpen, onMessage, silenceSec, pingSec, ping, log, now, timer });
    this.ws = null; this.state = "idle"; // idle | connecting | open | closed | stopped
    this.msgs = 0; this.bytes = 0; this.opens = 0; this.closes = 0; this.errors = 0; this.forced = 0;
    this.backoff = 1000; this.nextTry = 0; this.lastMsg = 0; this.openedAt = 0; this.lastPing = 0; this.lastClose = null; this.gen = 0;
  }
  send(obj) { if (this.ws && this.state === "open") try { this.ws.send(typeof obj === "string" ? obj : JSON.stringify(obj)); } catch (e) { this.errors++; } }

  async open() {
    if (this.state === "connecting" || this.state === "open" || this.state === "stopped") return;
    this.state = "connecting"; const gen = ++this.gen;
    let ws;
    try { ws = await this.connect(this.url); }
    catch (e) { this.errors++; this.lastClose = { at: this.now(), why: `connect: ${e.message}` }; this.log(`${this.name} connect failed: ${e.message}`); return this.#down(gen); }
    if (gen !== this.gen || this.state === "stopped") { try { ws.close(1000, "stale"); } catch {} return; }
    this.ws = ws; this.state = "open"; this.opens++; this.openedAt = this.lastMsg = this.now(); this.backoff = 1000;
    ws.addEventListener("message", (ev) => {
      if (gen !== this.gen) return;
      this.lastMsg = this.now(); this.msgs++;
      const s = typeof ev.data === "string" ? ev.data : new TextDecoder().decode(ev.data); this.bytes += s.length;
      let j; try { j = JSON.parse(s); } catch { return; }
      try { this.onMessage(j, this); } catch (e) { this.errors++; this.log(`${this.name} handler: ${e.stack || e.message}`); }
    });
    ws.addEventListener("close", (ev) => { if (gen === this.gen) { this.lastClose = { at: this.now(), why: `closed ${ev.code ?? ""} ${ev.reason || ""}`.trim() }; this.#down(gen); } });
    ws.addEventListener("error", (ev) => { this.errors++; if (gen === this.gen) { this.lastClose = { at: this.now(), why: `error ${ev?.message || ""}`.trim() }; this.#down(gen); } });
    this.log(`${this.name} open`);
    try { this.onOpen && this.onOpen(this); } catch (e) { this.errors++; this.log(`${this.name} onOpen: ${e.message}`); }
  }
  // socket gone: count it, and come back after the back-off (1s, 2s, 4s … 60s)
  #down(gen) {
    if (gen !== this.gen || this.state === "stopped" || this.state === "closed") return;
    if (this.ws) { try { this.ws.close(1000, "down"); } catch {} }
    this.ws = null; this.state = "closed"; this.closes++;
    this.nextTry = this.now() + this.backoff;
    const wait = this.backoff; this.backoff = Math.min(60000, this.backoff * 2);
    this.timer(() => { if (this.state === "closed" && this.now() >= this.nextTry - 50) this.open(); }, wait);
  }
  // Called by the alarm: reopen a dead feed, recycle a silent one, send the heartbeat.
  check() {
    const t = this.now();
    if (this.state === "idle" || (this.state === "closed" && t >= this.nextTry)) return this.open();
    if (this.state === "open") {
      if (t - this.lastMsg > this.silenceSec * 1000) { this.log(`${this.name} silent ${this.silenceSec}s, reconnecting`); this.lastClose = { at: t, why: `silent ${this.silenceSec}s` }; this.#down(this.gen); return; }
      if (this.pingSec && this.ping && t - this.lastPing >= this.pingSec * 1000) { this.lastPing = t; this.send(this.ping); }
    }
  }
  // Forced reconnect (GET /reconnect?feed=name): drop the socket now and open a fresh one at once.
  reconnect(why = "forced") {
    this.forced++; this.lastClose = { at: this.now(), why };
    if (this.ws) { try { this.ws.close(1000, why); } catch {} }
    this.ws = null; this.gen++; this.state = "closed"; this.closes++; this.backoff = 1000; this.nextTry = 0;
    return this.open();
  }
  stop() { this.state = "stopped"; this.gen++; if (this.ws) try { this.ws.close(1000, "stop"); } catch {} this.ws = null; }
  stats() {
    const t = this.now();
    return { state: this.state, open: this.state === "open", opens: this.opens, closes: this.closes, forced: this.forced, msgs: this.msgs, bytes: this.bytes, errors: this.errors,
      openSinceSec: this.state === "open" ? Math.round((t - this.openedAt) / 1000) : null, lastMsgAgoSec: this.lastMsg ? Math.round((t - this.lastMsg) / 1000) : null, lastClose: this.lastClose };
  }
}

// A REST "feed" with the same face as Feed (check/open/reconnect/stop/stats), for a venue whose WebSocket refuses
// Cloudflare (Kraken answered the upgrade with HTTP 429 spot / 526 futures from the Durable Object on 2026-11-21).
// `poll(cursor)` returns { items, cursor }; it runs from check() at most every `everySec`.
export class Poller {
  constructor({ name, url, poll, onItems, everySec = 10, log = () => {}, now = () => Date.now() }) {
    Object.assign(this, { name, url, poll, onItems, everySec, log, now });
    this.state = "idle"; this.cursor = null; this.lastPoll = 0; this.lastMsg = 0; this.busy = false;
    this.msgs = 0; this.bytes = 0; this.opens = 0; this.closes = 0; this.errors = 0; this.forced = 0; this.lastClose = null; this.openedAt = 0; this.fails = 0;
  }
  async open() { if (this.state === "stopped") return; if (this.state !== "open") { this.state = "open"; this.opens++; this.openedAt = this.now(); } return this.check(true); }
  async check(force = false) {
    if (this.state === "stopped" || this.busy) return;
    if (this.state === "idle") return this.open();
    const t = this.now();
    if (!force && t - this.lastPoll < this.everySec * 1000 * Math.min(8, 2 ** this.fails)) return;
    this.busy = true; this.lastPoll = t;
    try {
      const { items, cursor, bytes = 0 } = await this.poll(this.cursor);
      this.cursor = cursor ?? this.cursor; this.msgs++; this.bytes += bytes; this.lastMsg = this.now(); this.fails = 0;
      if (this.state !== "open") { this.state = "open"; this.opens++; this.openedAt = this.now(); }
      if (items && items.length) this.onItems(items);
    } catch (e) {
      this.errors++; this.fails++; this.lastClose = { at: this.now(), why: `poll: ${e.message}` }; this.log(`${this.name} poll failed: ${e.message}`);
      if (this.fails >= 3 && this.state === "open") { this.state = "closed"; this.closes++; }
    } finally { this.busy = false; }
  }
  reconnect(why = "forced") { this.forced++; this.lastClose = { at: this.now(), why }; this.cursor = null; this.closes++; this.state = "closed"; this.fails = 0; return this.open(); }
  stop() { this.state = "stopped"; }
  send() {}
  stats() {
    const t = this.now();
    return { state: this.state, open: this.state === "open", kind: "rest-poll", everySec: this.everySec, opens: this.opens, closes: this.closes, forced: this.forced, msgs: this.msgs, bytes: this.bytes, errors: this.errors,
      openSinceSec: this.state === "open" ? Math.round((t - this.openedAt) / 1000) : null, lastMsgAgoSec: this.lastMsg ? Math.round((t - this.lastMsg) / 1000) : null, lastClose: this.lastClose };
  }
}

// Kraken REST rows -> the same print shape as engine kraken.js parseSpot / parseFutures (shapes read live 2026-11-21):
//   spot  GET /0/public/Trades?pair=BTC/USD&since=<ns>  {result:{"BTC/USD":[[price, volume, time(s), "b"|"s", "m"|"l", misc, trade_id]], last:"<ns>"}}
//   fut   GET /derivatives/api/v3/history?symbol=PF_XBTUSD  {history:[{time ISO, trade_id, price, size, side, type, uid}]} newest first, 100 rows;
//         side matched the WebSocket's taker side on 100 of 100 uids (checked live 2026-11-21).
export function spotRestPrints(j, market) {
  const rows = Object.entries(j?.result || {}).find(([k]) => k !== "last")?.[1] || [];
  return rows.map((r) => ({ market, venue: "kraken-spot", side: r[3] === "b" ? "buy" : "sell", price: +r[0], qty: +r[1], usd: +r[0] * +r[1], ts: Math.round(+r[2] * 1000), id: r[6], ordType: r[4] === "m" ? "market" : "limit", snapshot: false }))
    .filter((t) => t.price > 0 && t.qty > 0 && Number.isFinite(t.ts));
}
export function futRestPrints(j, market) {
  return (j?.history || []).map((t) => ({ market, venue: "kraken-futures", side: t.side === "buy" ? "buy" : "sell", price: +t.price, qty: +t.size, usd: +t.price * +t.size, ts: Date.parse(t.time), id: t.uid, kind: t.type || "fill", snapshot: false }))
    .filter((t) => t.price > 0 && t.qty > 0 && Number.isFinite(t.ts));
}
