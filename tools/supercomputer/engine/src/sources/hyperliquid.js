// Hyperliquid: the only keyless source where a trade carries the two wallets. Shapes read live 2026-11-21 (SOURCES.md):
//   WS {"channel":"trades","data":[{coin, side:"B"|"A", px, sz, time(ms), hash, tid, users:[buyer, seller]}]}
//   side = the taker's side (B = taker bought). users = [buyer, seller] (docs; and checked live against userFills:
//   the users[0] wallet's own fill for that tid had side "B").
//   info clearinghouseState {marginSummary:{accountValue}, assetPositions:[{position:{coin, szi, entryPx, positionValue, liquidationPx, leverage}}]}
//   HIP-3 markets (xyz:NVDA, xyz:GOLD) need {"dex":"xyz"} on info calls and are named "xyz:NVDA" on the trades feed.

// Splits one trades message into per-wallet flows: for each wallet, how much it bought and sold of each coin in this
// message, at what average price, and whether it was the aggressor (taker). One taker order filling 30 makers
// becomes ONE buy of the full size, which is what "a whale bought" means.
export function walletFlows(trades) {
  const m = new Map();
  for (const t of trades || []) {
    const px = +t.px, sz = +t.sz; if (!(px > 0 && sz > 0) || !Array.isArray(t.users) || t.users.length !== 2) continue;
    const [buyer, seller] = t.users.map((u) => String(u).toLowerCase());
    const takerIsBuyer = t.side === "B";
    for (const [user, side, taker] of [[buyer, "buy", takerIsBuyer], [seller, "sell", !takerIsBuyer]]) {
      const k = `${user}|${t.coin}|${side}`;
      let f = m.get(k);
      if (!f) { f = { wallet: user, coin: t.coin, side, sz: 0, usd: 0, fills: 0, taker: false, time: t.time, hashes: new Set(), tids: [] }; m.set(k, f); }
      f.sz += sz; f.usd += sz * px; f.fills++; f.taker = f.taker || taker; f.time = Math.max(f.time, t.time);
      if (t.hash && !/^0x0+$/.test(t.hash)) f.hashes.add(t.hash); if (f.tids.length < 5) f.tids.push(t.tid);
    }
  }
  return [...m.values()].map((f) => ({ ...f, px: f.usd / f.sz, hashes: [...f.hashes].slice(0, 3) }));
}

// Market name on Hyperliquid -> Alex's asset name (settings.assets maps the other way; this inverts it).
export function assetOf(coin, assets) {
  for (const [a, cfg] of Object.entries(assets)) if (cfg.hl === coin) return a;
  return null;
}

// clearinghouseState (main + any HIP-3 dex) -> wallet size and positions keyed by asset.
export function walletState(states, assets) {
  let accountValue = 0; const positions = {};
  for (const st of states) {
    if (!st || !st.marginSummary) continue;
    accountValue += +st.marginSummary.accountValue || 0;
    for (const ap of st.assetPositions || []) {
      const p = ap.position; if (!p) continue;
      const a = assetOf(p.coin, assets) || p.coin;
      positions[a] = { coin: p.coin, side: +p.szi > 0 ? "long" : "short", sizeCoin: +p.szi, usd: Math.abs(+p.positionValue), entry: +p.entryPx,
        liq: p.liquidationPx != null ? +p.liquidationPx : null, lev: p.leverage ? +p.leverage.value : null, upnl: +p.unrealizedPnl || 0 };
    }
  }
  return { accountValue, positions };
}

// Leaderboard (stats-data.hyperliquid.xyz/Mainnet/leaderboard) is only a CANDIDATE list: its accountValue did not match
// the live clearinghouseState for its own top row (58.3M listed vs 5,751 live on 2026-11-21), so ranking always uses
// the live state. Candidates = top by listed value + top by 30-day volume.
export function leaderboardCandidates(lb, { byValue = 150, byVolume = 100 } = {}) {
  const rows = (lb && lb.leaderboardRows) || [];
  const win = (r, k) => +((r.windowPerformances || []).find((p) => p[0] === k)?.[1]?.vlm || 0);
  const a = [...rows].sort((x, y) => +y.accountValue - +x.accountValue).slice(0, byValue);
  const b = [...rows].sort((x, y) => win(y, "month") - win(x, "month")).slice(0, byVolume);
  return [...new Set([...a, ...b].map((r) => String(r.ethAddress).toLowerCase()))];
}

export const HL_WS = "wss://api.hyperliquid.xyz/ws";
export const HL_INFO = "https://api.hyperliquid.xyz/info";
export const HL_LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard";
export const subscribeTrades = (coin) => ({ method: "subscribe", subscription: { type: "trades", coin } });
