// The one event shape every source turns into. Nothing downstream (registry, scoring, the page, the extension)
// ever reads a source's raw message: it reads this.
export const SIDES = ["buy", "sell", "deposit_to_exchange", "withdraw_from_exchange", "transfer"];

// Which way a move points the price, as information: buying and coins leaving an exchange point up,
// selling and coins arriving on an exchange point down, a plain transfer points nowhere (never scored).
export function direction(side) {
  if (side === "buy" || side === "withdraw_from_exchange") return 1;
  if (side === "sell" || side === "deposit_to_exchange") return -1;
  return 0;
}

const num = (x) => (x == null || x === "" ? null : Number.isFinite(+x) ? +x : null);

export function makeEvent(o) {
  if (!o || !o.asset) throw new Error("event needs an asset");
  if (!SIDES.includes(o.side)) throw new Error(`bad side ${o.side}`);
  const ts = typeof o.ts === "string" ? Date.parse(o.ts) : +o.ts;
  if (!Number.isFinite(ts) || ts < 1e12) throw new Error(`ts must be epoch ms, got ${o.ts}`);
  const sizeCoin = num(o.sizeCoin), price = num(o.price);
  let sizeUsd = num(o.sizeUsd);
  if (sizeUsd == null && sizeCoin != null && price != null) sizeUsd = sizeCoin * price;
  const conf = num(o.confidence);
  return {
    ts, asset: String(o.asset).toUpperCase(), side: o.side,
    sizeCoin, sizeUsd, price,
    wallet: o.wallet || null, nickname: o.nickname || null, walletSizeUsd: num(o.walletSizeUsd),
    source: String(o.source || "unknown"), confidence: conf == null ? 0.5 : Math.max(0, Math.min(1, conf)),
    raw: o.raw ?? null,
  };
}

// One line for logs and the summary.
export function describe(e) {
  const usd = e.sizeUsd != null ? `$${fmt(e.sizeUsd)}` : "?";
  const who = e.nickname ? `${e.nickname} (${short(e.wallet)})` : e.wallet ? short(e.wallet) : "anonymous";
  const verb = { buy: "BOUGHT", sell: "SOLD", deposit_to_exchange: "SENT TO EXCHANGE", withdraw_from_exchange: "WITHDREW FROM EXCHANGE", transfer: "MOVED" }[e.side];
  const px = e.price != null ? ` @ ${e.price.toLocaleString("en-US", { maximumFractionDigits: 4 })}` : "";
  return `${new Date(e.ts).toISOString()} ${e.source} ${who} ${verb} ${e.sizeCoin != null ? +e.sizeCoin.toPrecision(6) : "?"} ${e.asset} (${usd})${px}`;
}
export const short = (a) => (a && a.length > 14 ? `${a.slice(0, 6)}…${a.slice(-4)}` : a);
export function fmt(x) {
  const a = Math.abs(x);
  return a >= 1e9 ? (x / 1e9).toFixed(2) + "B" : a >= 1e6 ? (x / 1e6).toFixed(2) + "M" : a >= 1e3 ? (x / 1e3).toFixed(1) + "K" : x.toFixed(0);
}
