// tube X relay: the page script asks, the background fetches, the answer goes back to the page.
window.addEventListener("message", ev => {
  const m = ev.data; if (ev.source !== window || !m || m.tubeX !== "req") return;
  try { chrome.runtime.sendMessage({ type: "klines", interval: m.interval, limit: m.limit }, r => window.postMessage({ tubeX: "res", id: m.id, r: r || { ok: false } }, "*")); } catch (_) {}
});
