#!/usr/bin/env node
// Local server for the office: serves tools/ (the page imports the supercomputer modules from ../supercomputer) and a
// small GET relay for the sources a web page cannot read because of CORS (the RSS feeds, Kraken Futures REST).
// Only the hosts below are relayed. With --engine it also runs the Node whale engine and streams its normalized
// events to the page as server-sent events (adds on-chain whales; Solana off: it streams ~10 MB/s).
//   node serve.mjs [port=8740] [--engine]      then open http://127.0.0.1:8740/amethystus/
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { FEEDS } from "../supercomputer/src/lib/news.js";

// Node's fetch/WebSocket only use an HTTPS proxy when NODE_USE_ENV_PROXY=1 (this sandbox has one; a Mac does not).
if ((process.env.HTTPS_PROXY || process.env.https_proxy) && process.env.NODE_USE_ENV_PROXY !== "1") {
  const r = spawnSync(process.execPath, process.argv.slice(1), { stdio: "inherit", env: { ...process.env, NODE_USE_ENV_PROXY: "1", NODE_NO_WARNINGS: "1" } });
  process.exit(r.status ?? 1);
}
const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "..");
const args = process.argv.slice(2), port = +(args.find((a) => /^\d+$/.test(a)) || 8740), withEngine = args.includes("--engine");
export const RELAY_HOSTS = new Set([...Object.values(FEEDS).flat().map((f) => new URL(f.url).host), "futures.kraken.com"]);
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml" };

const clients = new Set();
let engine = null;
http.createServer(async (req, res) => {
  const u = new URL(req.url, "http://x");
  if (u.pathname === "/relay/health") { res.writeHead(200, { "content-type": "application/json" }); return res.end(JSON.stringify({ ok: true, engine: !!engine, engineStarting: withEngine && !engine, hosts: [...RELAY_HOSTS] })); }
  if (u.pathname === "/relay") {
    let target; try { target = new URL(u.searchParams.get("url")); } catch { res.writeHead(400); return res.end("bad url"); }
    if (target.protocol !== "https:" || !RELAY_HOSTS.has(target.host)) { res.writeHead(403); return res.end("host not relayed"); }
    try {
      const r = await fetch(target, { headers: { "user-agent": "Mozilla/5.0 (office relay)" }, signal: AbortSignal.timeout(20000) });
      res.writeHead(r.status, { "content-type": r.headers.get("content-type") || "text/plain" }); return res.end(Buffer.from(await r.arrayBuffer()));
    } catch (e) { res.writeHead(502); return res.end(String(e.message)); }
  }
  if (u.pathname === "/engine/events" && engine) {
    res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-cache", connection: "keep-alive" });
    res.write(`event: hello\ndata: {}\n\n`); clients.add(res); req.on("close", () => clients.delete(res)); return;
  }
  let p = decodeURIComponent(u.pathname); if (p === "/" ) { res.writeHead(302, { location: "/amethystus/" }); return res.end(); }
  if (p.endsWith("/")) p += "index.html";
  const f = path.resolve(ROOT, "." + p);
  if (!f.startsWith(ROOT + path.sep) || /[\\/]\.[^\\/]/.test(path.relative(ROOT, f))) { res.writeHead(403); return res.end(); }
  fs.readFile(f, (err, buf) => {
    if (err) { res.writeHead(404); return res.end("not found"); }
    res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream", "cache-control": "no-store" }); res.end(buf);
  });
}).listen(port, "127.0.0.1", () => console.log(`office: http://127.0.0.1:${port}/amethystus/${withEngine ? "  (engine starting)" : ""}`));

// The engine starts after the page is already served (its first run sizes Hyperliquid accounts for a minute or two).
if (withEngine) {
  const { startEngine } = await import("../supercomputer/engine/src/engine.js");
  const dir = path.join(HERE, ".engine-data");
  fs.mkdirSync(path.join(dir, "labels"), { recursive: true });
  for (const f of fs.readdirSync(path.join(ROOT, "supercomputer/engine/labels"))) {
    const to = path.join(dir, "labels", f); if (!fs.existsSync(to)) fs.copyFileSync(path.join(ROOT, "supercomputer/engine/labels", f), to);
  }
  engine = await startEngine({ dir, settings: { sources: { solana: false }, solana: { enabled: false } }, log: (s) => console.log(`[engine] ${s}`),
    onEvent: (e) => { const data = JSON.stringify({ ...e, raw: undefined }); for (const c of clients) c.write(`event: whale\ndata: ${data}\n\n`); } });
  console.log("[engine] running: whale events stream at /engine/events");
}
