// Big money on Hyperliquid, for the office's RADAR room (tools/amethystus). Information only, never an entry.
//  - topAccounts(): the leaderboard (GET stats-data.hyperliquid.xyz/Mainnet/leaderboard, ~38 MB, no gzip) is read as a
//    stream and only "ethAddress"/"accountValue" pairs are kept, so the worker never holds the whole file.
//  - positionsOf(): one clearinghouseState answer -> compact rows [coin, side(+1 long/-1 short), usd, entry, liq, lev].
//  - flowsBetween(): what changed for a wallet since its last read (>= $2M per coin): the money moving.
//  - aggregate(): biggest longs/shorts, long vs short per coin, biggest wallets, latest flows -> GET /bigpositions.
// And the couple's house events (Alex's screen and Perla's phone): houseAction() / houseEvents().
export const TOP_N = 100, BATCH = 20, FLOW_MIN = 2e6, KEEP_POS = 12;

const RX = /"ethAddress"\s*:\s*"(0x[0-9a-fA-F]{40})"\s*,\s*"accountValue"\s*:\s*"(-?[0-9.eE+-]+)"/g;
export function scanText(text, top, n = TOP_N) {
  RX.lastIndex = 0; let m, end = 0;
  while ((m = RX.exec(text))) { end = RX.lastIndex; insertTop(top, { a: m[1].toLowerCase(), v: +m[2] }, n); }
  return end;
}
function insertTop(top, x, n) {
  if (!(x.v > 0)) return;
  if (top.length >= n && x.v <= top[top.length - 1].v) return;
  let i = top.length; while (i > 0 && top[i - 1].v < x.v) i--;
  top.splice(i, 0, x); if (top.length > n) top.pop();
}
// stream: a ReadableStream of bytes (fetch().body)
export async function topAccounts(stream, n = TOP_N) {
  const dec = new TextDecoder(), reader = stream.getReader(), top = []; let carry = "";
  for (;;) {
    const { value, done } = await reader.read();
    const text = carry + (done ? dec.decode() : dec.decode(value, { stream: true }));
    const end = scanText(text, top, n);
    carry = text.slice(Math.max(end, text.length - 400)); // a pair split across two chunks is found next time
    if (done) break;
  }
  return top.map((x) => ({ a: x.a, v: Math.round(x.v) }));
}

export function positionsOf(chs) {
  const rows = [];
  for (const p of chs?.assetPositions || []) {
    const q = p.position || {}, usd = Math.round(+q.positionValue || 0), szi = +q.szi || 0; if (!usd || !szi) continue;
    rows.push([q.coin, szi > 0 ? 1 : -1, usd, +(+q.entryPx || 0).toPrecision(6), q.liquidationPx == null ? null : +(+q.liquidationPx).toPrecision(6), q.leverage?.value ?? null]);
  }
  return rows.sort((x, y) => y[2] - x[2]).slice(0, KEEP_POS);
}
// signed exposure per coin, before -> after; one flow per coin that moved by FLOW_MIN or more
export function flowsBetween(a, before, after, at) {
  const net = (rows) => Object.fromEntries((rows || []).map((r) => [r[0], r[1] * r[2]]));
  const b = net(before), n = net(after), out = [];
  for (const coin of new Set([...Object.keys(b), ...Object.keys(n)])) {
    const x = b[coin] || 0, y = n[coin] || 0;
    if (Math.abs(y - x) >= FLOW_MIN) out.push({ at, a, coin, from: x, to: y, delta: y - x });
  }
  return out.sort((p, q) => Math.abs(q.delta) - Math.abs(p.delta));
}
export function aggregate(acc, flows, meta = {}) {
  const all = [], coins = {}, wallets = [];
  for (const [a, w] of Object.entries(acc || {})) {
    let L = 0, S = 0;
    for (const [coin, side, usd, entry, liq, lev] of w.p || []) {
      all.push({ a, coin, side: side > 0 ? "long" : "short", usd, entry, liq, lev, value: w.v });
      const c = (coins[coin] ||= { coin, long: 0, short: 0, nl: 0, ns: 0 });
      if (side > 0) { c.long += usd; c.nl++; L += usd; } else { c.short += usd; c.ns++; S += usd; }
    }
    wallets.push({ a, value: w.v, long: L, short: S, at: w.at, top: (w.p || []).slice(0, 4).map((r) => [r[0], r[1] > 0 ? "long" : "short", r[2]]) });
  }
  const by = (k) => (x, y) => y[k] - x[k];
  const cl = Object.values(coins).sort((x, y) => y.long + y.short - (x.long + x.short));
  return {
    at: meta.at || Date.now(), leaderboardAt: meta.leaderboardAt || null, accounts: meta.accounts || 0, read: Object.keys(acc || {}).length,
    totals: { long: cl.reduce((s, c) => s + c.long, 0), short: cl.reduce((s, c) => s + c.short, 0) },
    longs: all.filter((x) => x.side === "long").sort(by("usd")).slice(0, 12),
    shorts: all.filter((x) => x.side === "short").sort(by("usd")).slice(0, 12),
    coins: cl.slice(0, 16),
    wallets: wallets.filter((w) => w.long + w.short > 0).sort((x, y) => y.long + y.short - (x.long + x.short)).slice(0, 12),
    flows: (flows || []).slice(0, 40),
  };
}

// ---------------- the couple's house (Alex's screen + Perla's phone), visual only ----------------
export const HOUSE_ACTIONS = ["cuddle", "food", "nap", "sleep", "kiss", "movies", "makeup", "skincare"];
export const HOUSE_KEEP = 50;
export function houseAction(list, body, now = Date.now()) {
  const who = String(body?.who || "").toLowerCase(), action = String(body?.action || "").toLowerCase();
  if (!["alex", "perla"].includes(who)) return { error: "who must be alex or perla" };
  if (!HOUSE_ACTIONS.includes(action)) return { error: `action must be one of ${HOUSE_ACTIONS.join(", ")}` };
  if ((action === "makeup" || action === "skincare") && who !== "perla") return { error: "makeup and skincare are Perla's" };
  const last = list[0], at = Math.max(now, last ? last.at + 1 : 0); // strictly increasing, so ?after= never skips one
  const ev = { id: `${at.toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`, at, who, action };
  return { ev, list: [ev, ...list].slice(0, HOUSE_KEEP) };
}
export const houseEvents = (list, after = 0, now = Date.now()) => ({ now, events: (list || []).filter((e) => e.at > after).sort((a, b) => a.at - b.at) });
