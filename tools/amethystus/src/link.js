// The page end of the contract: one Link over window.postMessage (content-script relay) and, when an extension id is
// configured, chrome.runtime.connect(extensionId) as well. Inbound envelopes are validated before anyone sees them.
import { envelope, validate } from "./contract.js";

export class Link {
  constructor({ win = globalThis.window, extId = null, build = "1", onMessage = () => {}, onStatus = () => {}, helloTimeoutMs = 2500 } = {}) {
    Object.assign(this, { win, extId, build, onMessage, onStatus, helloTimeoutMs });
    this.connected = false; this.ext = null; this.port = null; this.pending = new Map(); this.rejected = 0;
  }
  start() {
    this.onWin = (ev) => {
      if (ev.source !== this.win) return; // only our own window (the content script posts into it)
      const m = ev.data; if (!m || m.ns !== "amethystus" || m.from !== "ext") return;
      this.#receive(m, "postMessage");
    };
    this.win.addEventListener("message", this.onWin);
    const rt = this.win.chrome && this.win.chrome.runtime;
    if (this.extId && rt && typeof rt.connect === "function") {
      try {
        this.port = rt.connect(this.extId, { name: "amethystus" });
        this.port.onMessage.addListener((m) => this.#receive(m, "runtime"));
        this.port.onDisconnect.addListener(() => { this.port = null; if (this.via === "runtime") this.#down("port closed"); });
      } catch (e) { this.port = null; }
    }
    this.send("hello", { app: "amethystus", build: this.build });
    this.helloTimer = setTimeout(() => { if (!this.connected) this.onStatus({ connected: false, reason: "no extension answered" }); }, this.helloTimeoutMs);
    return this;
  }
  stop() { this.win.removeEventListener("message", this.onWin); clearTimeout(this.helloTimer); try { this.port && this.port.disconnect(); } catch {} }
  send(type, payload) {
    const env = envelope("page", type, payload);
    this.win.postMessage(env, "*");
    if (this.port) try { this.port.postMessage(env); } catch {}
    return env;
  }
  // GET through the extension (it has host permissions; the page is bound by CORS). Rejects when no extension.
  fetchText(url, timeoutMs = 15000) {
    if (!this.connected) return Promise.reject(new Error("extension not connected"));
    const env = this.send("fetch", { id: `f${Math.random().toString(36).slice(2)}`, url });
    return new Promise((res, rej) => {
      const t = setTimeout(() => { this.pending.delete(env.payload.id); rej(new Error("relay timeout")); }, timeoutMs);
      this.pending.set(env.payload.id, { res, rej, t });
    });
  }
  #receive(m, via) {
    const errs = validate(m, "ext");
    if (errs.length) { this.rejected++; return; }
    if (m.type === "hello") {
      this.connected = true; this.via = via; this.ext = m.payload; clearTimeout(this.helloTimer);
      this.onStatus({ connected: true, ext: m.payload, via });
    }
    if (m.type === "fetched") {
      const p = this.pending.get(m.payload.id);
      if (p) { clearTimeout(p.t); this.pending.delete(m.payload.id); m.payload.ok ? p.res(String(m.payload.body ?? "")) : p.rej(new Error(`relay ${m.payload.status}`)); }
      return;
    }
    this.onMessage(m);
  }
  #down(reason) { this.connected = false; this.onStatus({ connected: false, reason }); }
}
