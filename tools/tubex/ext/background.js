// tube X: fetches live BTC candles for the 12 gates (Binance public data, no key). Page CSP blocks this from the page itself.
chrome.runtime.onMessage.addListener((m, _s, reply) => {
  if (!m || m.type !== "klines") return;
  fetch(`https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=${encodeURIComponent(m.interval)}&limit=${m.limit | 0}`, { cache: "no-store" })
    .then(r => r.json()).then(d => reply({ ok: true, d })).catch(e => reply({ ok: false, e: String(e) }));
  return true;
});
