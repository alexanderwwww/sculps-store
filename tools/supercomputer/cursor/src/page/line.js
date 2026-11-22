// ΑΠΟΛΛΩΝ
// The agent line client: ONE for every tab, Kraken and anywhere (Alex 2026-11-22: "the same cursor works on every tab and
// you just command it … no bugs, sharp machine").
// Commands are PUSHED down a live WebSocket, so a tab in the background answers at once. Polling alone failed there:
// Chrome runs a hidden tab's timers about once a minute after five minutes, so commands sat unanswered and expired.
// Polling stays only as the fallback while the socket is down. Each command id runs once, whichever way it came.
const BASE = "https://daytrader.gardenbuddystore.workers.dev/agent";

export function startLine({ host, build, run, base = BASE, WS = globalThis.WebSocket, fetchFn = (...a) => fetch(...a), pollMs = 2000, beatMs = 25000 }) {
  const done = new Set(); let ws = null, open = false, stopped = false;
  async function handle(c) {
    if (!c || !c.id || done.has(c.id)) return;
    done.add(c.id); if (done.size > 500) done.delete(done.values().next().value);
    let out; try { out = await run(c); } catch (e) { out = { error: String((e && e.message) || e) }; }
    const msg = JSON.stringify({ id: c.id, type: c.type, host, ...out });
    if (open) { try { ws.send(msg); return; } catch {} }
    try { await fetchFn(`${base}/result`, { method: "POST", body: msg }); } catch {}
  }
  function connect() {
    if (stopped || !WS) return;
    try { ws = new WS(`${base.replace(/^http/, "ws")}/ws?host=${encodeURIComponent(host)}&build=${encodeURIComponent(build)}`); }
    catch { ws = null; setTimeout(connect, 5000); return; }
    ws.onopen = () => { open = true; };
    ws.onmessage = (ev) => { if (ev.data === "pong") return; let c = null; try { c = JSON.parse(ev.data); } catch {} handle(c); };
    ws.onclose = () => { open = false; ws = null; if (!stopped) setTimeout(connect, 3000); };
    ws.onerror = () => {};
  }
  connect();
  const beat = setInterval(() => { if (open) { try { ws.send("ping"); } catch {} } }, beatMs);
  const poll = setInterval(async () => {
    if (open || stopped) return;
    try { handle(await (await fetchFn(`${base}/next?host=${encodeURIComponent(host)}&build=${encodeURIComponent(build)}`)).json()); } catch {}
  }, pollMs);
  return { stop() { stopped = true; clearInterval(beat); clearInterval(poll); try { ws && ws.close(); } catch {} }, get live() { return open; }, handle };
}
