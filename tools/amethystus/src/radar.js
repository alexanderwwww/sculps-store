// The RADAR room's data, shaped for its screens and the board. Pure: no DOM, no fetch.
// Sources (read live by main.js): daytrader /bigpositions (top 100 Hyperliquid accounts by value, their positions and
// what moved since the last read) and /insiders (the insider-wallet watch). Information only, never an entry.
export const fmtM = (usd) => {
  const a = Math.abs(usd || 0), s = usd < 0 ? "-" : "";
  if (a >= 1e9) return `${s}${(a / 1e9).toFixed(a >= 1e10 ? 0 : 1)}B`;
  if (a >= 1e6) return `${s}${a >= 1e7 ? Math.round(a / 1e6) : (a / 1e6).toFixed(1).replace(/\.0$/, "")}M`;
  if (a >= 1e3) return `${s}${Math.round(a / 1e3)}K`;
  return `${s}${Math.round(a)}`;
};
export const fmtPx = (p) => (p == null ? "—" : p >= 1000 ? Math.round(p).toLocaleString("en-US") : p >= 1 ? (+p).toFixed(2) : (+p).toPrecision(3));
export const shortAddr = (a) => (a ? `${a.slice(0, 6)}…${a.slice(-4)}` : "");
export const ageText = (ms) => { const m = Math.max(0, Math.round(ms / 60000)); return m < 60 ? `${m}M AGO` : m < 1440 ? `${Math.round(m / 60)}H AGO` : `${Math.round(m / 1440)}D AGO`; };

// the center screen: the biggest wallets on the left, the coins they hold on the right, one link per position
export function flowGraph(bp, nW = 5, nC = 5) {
  const wallets = (bp?.wallets || []).slice(0, nW);
  const coinTot = {};
  for (const w of wallets) for (const [coin, , usd] of w.top || []) coinTot[coin] = (coinTot[coin] || 0) + usd;
  const coins = Object.entries(coinTot).sort((a, b) => b[1] - a[1]).slice(0, nC).map(([coin, usd]) => ({ coin, usd }));
  const ci = Object.fromEntries(coins.map((c, i) => [c.coin, i]));
  const links = [];
  wallets.forEach((w, wi) => { for (const [coin, side, usd] of w.top || []) if (coin in ci) links.push({ w: wi, c: ci[coin], side, usd }); });
  const max = Math.max(1, ...links.map((l) => l.usd));
  for (const l of links) l.weight = Math.max(0.15, Math.sqrt(l.usd / max));
  return { wallets: wallets.map((w) => ({ a: w.a, label: w.a.slice(0, 6).toUpperCase(), total: w.long + w.short, long: w.long, short: w.short })), coins, links };
}

export function insiderEvents(ins, nowMs, n = 6) {
  return (ins?.events || []).slice().sort((a, b) => b.at - a.at).slice(0, n).map((e) => {
    const m = String(e.m || ""), side = /SHORT|short/.test(m) ? "short" : /LONG|long/.test(m) ? "long" : null;
    const coin = (m.match(/\b(?:LONG|SHORT)\s+([A-Z0-9]{2,8})\b/) || m.match(/^([A-Z0-9]{2,8}):/) || [])[1] || null;
    const usd = (m.match(/\$([\d.]+)M/) || [])[1];
    return { at: e.at, a: e.a, label: e.label || "", m, side, coin, usd: usd ? +usd * 1e6 : null, age: ageText(nowMs - e.at) };
  });
}

// everything the room and the board draw, in one object
export function shapeRadar(bp, ins, nowMs = Date.now()) {
  const longs = (bp?.longs || []).slice(0, 6), shorts = (bp?.shorts || []).slice(0, 6);
  const coins = (bp?.coins || []).slice(0, 6).map((c) => ({ ...c, frac: c.long + c.short > 0 ? c.long / (c.long + c.short) : 0.5 }));
  const flows = (bp?.flows || []).slice().sort((a, b) => b.at - a.at).slice(0, 8).map((f) => ({ ...f, side: f.to >= f.from ? "long" : "short",
    text: `${f.a.slice(0, 6).toUpperCase()} ${f.delta >= 0 ? "+" : "-"}$${fmtM(Math.abs(f.delta))} ${f.coin} ${f.to > 0 ? "LONG" : f.to < 0 ? "SHORT" : "CLOSED"}`, age: ageText(nowMs - f.at) }));
  return {
    ok: !!(bp && bp.at), at: bp?.at || null, read: bp?.read || 0, accounts: bp?.accounts || 0,
    totals: bp?.totals || { long: 0, short: 0 }, longs, shorts, coins, flows, graph: flowGraph(bp),
    insiders: insiderEvents(ins, nowMs), watched: Object.keys(ins?.now || {}).length,
    // the side screens are small (about 7 pixel letters a row): coin left, size right
    rows: {
      longs: longs.map((p) => [p.coin.slice(0, 5), fmtM(p.usd), p.usd]),
      shorts: shorts.map((p) => [p.coin.slice(0, 5), fmtM(p.usd), p.usd]),
    },
  };
}
