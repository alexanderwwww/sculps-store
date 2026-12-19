// On-chain parsers: Bitcoin (mempool.space), XRP Ledger, Ethereum, Solana. Pure functions: a raw message in,
// "moves" out. A move is {chain, asset, id, amount, from, to, side, label, ts}. Exchange/ETF labels come only from
// the public lists in labels.js (each one cited in SOURCES.md); an unlabeled move is a plain "transfer".

// ---------- labels helper ----------
// labels: Map(address -> {name, kind:"exchange"|"etf"})
export function classify(fromLabel, toLabel) {
  if (fromLabel && toLabel) return fromLabel.name === toLabel.name ? { side: "transfer", internal: true } : { side: "transfer", exchangeToExchange: true };
  if (toLabel) return toLabel.kind === "etf" ? { side: "buy", why: `into ${toLabel.name} custody` } : { side: "deposit_to_exchange", why: `into ${toLabel.name}` };
  if (fromLabel) return fromLabel.kind === "etf" ? { side: "sell", why: `out of ${fromLabel.name} custody` } : { side: "withdraw_from_exchange", why: `out of ${fromLabel.name}` };
  return { side: "transfer" };
}

// ---------- Bitcoin ----------
// mempool.space WS {"track-mempool":true} -> {"mempool-transactions":{sequence, added:[tx], removed, mined, replaced}}
// tx = esplora shape: {txid, vin:[{prevout:{scriptpubkey_address, value(sats)}}], vout:[{scriptpubkey_address, value}]}
// Amount moved = outputs that do NOT go back to an input address (change excluded), so a 1 BTC payment from a
// 500 BTC UTXO counts as 1 BTC, not 501.
export function btcMove(tx, labels = new Map()) {
  const ins = (tx.vin || []).map((v) => v.prevout && v.prevout.scriptpubkey_address).filter(Boolean);
  const inSet = new Set(ins);
  const outs = (tx.vout || []).filter((o) => o.scriptpubkey_address && !inSet.has(o.scriptpubkey_address));
  const sats = outs.reduce((a, o) => a + o.value, 0);
  if (!sats || !ins.length) return null;
  const biggestOut = outs.reduce((a, o) => (o.value > a.value ? o : a), outs[0]);
  const fromL = ins.map((a) => labels.get(a)).find(Boolean) || null;
  // the labeled receiver if any output is labeled, else the biggest receiver
  const toO = outs.find((o) => labels.get(o.scriptpubkey_address)) || biggestOut;
  const toL = labels.get(toO.scriptpubkey_address) || null;
  const c = classify(fromL, toL);
  const from = ins[0], to = toO.scriptpubkey_address;
  // who moved: the depositor for a deposit, the receiver for a withdrawal, the fund for an ETF flow, else the sender
  const wallet = c.side === "withdraw_from_exchange" || c.side === "buy" ? to : from;
  return { chain: "bitcoin", asset: "BTC", id: tx.txid, amount: sats / 1e8, from, to, wallet, ...c, fromLabel: fromL?.name || null, toLabel: toL?.name || null,
    inputs: inSet.size, outputs: (tx.vout || []).length };
}

// ---------- XRP Ledger ----------
// subscribe {"command":"subscribe","streams":["transactions"]} -> {type:"transaction", validated, close_time_iso, ledger_index,
//   engine_result, meta:{TransactionResult, delivered_amount}, transaction|tx_json:{TransactionType, Account, Destination, Amount, DestinationTag}, hash}
// s1.ripple.com sends "transaction", xrplcluster.com sends "tx_json" (both seen live). Only delivered_amount is trusted:
// partial payments claim 1,000,000 XRP in Amount and deliver 0.25 (seen live on 2026-11-21).
export function xrpMove(msg, labels = new Map()) {
  if (!msg || msg.type !== "transaction" || msg.validated === false) return null;
  const tx = msg.tx_json || msg.transaction, meta = msg.meta || {};
  if (!tx || tx.TransactionType !== "Payment" || meta.TransactionResult !== "tesSUCCESS") return null;
  const d = meta.delivered_amount; if (typeof d !== "string") return null; // XRP is a drops string; IOUs are objects
  if (tx.Account === tx.Destination) return null;
  const fromL = labels.get(tx.Account) || null, toL = labels.get(tx.Destination) || null, c = classify(fromL, toL);
  const wallet = c.side === "withdraw_from_exchange" ? tx.Destination : tx.Account;
  return { chain: "xrpl", asset: "XRP", id: msg.hash || tx.hash, amount: +d / 1e6, from: tx.Account, to: tx.Destination, wallet, ...c,
    fromLabel: fromL?.name || null, toLabel: toL?.name || null, destinationTag: tx.DestinationTag ?? null,
    ts: msg.close_time_iso ? Date.parse(msg.close_time_iso) : null, ledger: msg.ledger_index };
}

// ---------- Ethereum ----------
// eth_subscribe newHeads -> eth_getBlockByNumber(n, true): {timestamp:"0x..", transactions:[{hash, from, to, value:"0x wei"}]}
export function ethMoves(block, labels = new Map(), { minEth = 0 } = {}) {
  if (!block) return [];
  const ts = parseInt(block.timestamp, 16) * 1000, out = [];
  for (const x of block.transactions || []) {
    const eth = Number(BigInt(x.value || "0x0") / 10n ** 12n) / 1e6; if (!(eth > minEth)) continue;
    out.push(ethLike("ETH", x.hash, eth, x.from, x.to, labels, ts, parseInt(block.number, 16)));
  }
  return out;
}
// ERC-20 Transfer(address,address,uint256): topic0 0xddf252ad...; from/to are topics 1/2, value is data.
export const TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";
export const ETH_TOKENS = { "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": { asset: "USDC", decimals: 6 }, "0xdac17f958d2ee523a2206206994597c13d831ec7": { asset: "USDT", decimals: 6 } };
export function erc20Move(log, labels = new Map(), tokens = ETH_TOKENS) {
  if (!log || !log.topics || log.topics[0] !== TRANSFER_TOPIC || log.topics.length < 3 || log.removed) return null;
  const tk = tokens[String(log.address).toLowerCase()]; if (!tk) return null;
  const from = "0x" + log.topics[1].slice(26), to = "0x" + log.topics[2].slice(26);
  const amt = Number(BigInt(log.data) / 10n ** BigInt(Math.max(0, tk.decimals - 2))) / 100;
  const ts = log.blockTimestamp ? parseInt(log.blockTimestamp, 16) * 1000 : null;
  return ethLike(tk.asset, `${log.transactionHash}:${parseInt(log.logIndex, 16)}`, amt, from, to, labels, ts, parseInt(log.blockNumber, 16));
}
function ethLike(asset, id, amount, from, to, labels, ts, block) {
  from = (from || "").toLowerCase(); to = (to || "").toLowerCase();
  const fromL = labels.get(from) || null, toL = labels.get(to) || null, c = classify(fromL, toL);
  const wallet = c.side === "withdraw_from_exchange" ? to : from;
  return { chain: "ethereum", asset, id, amount, from, to, wallet, ...c, fromLabel: fromL?.name || null, toLabel: toL?.name || null, ts, block };
}

// ---------- Solana ----------
// blockSubscribe("all" | {mentionsAccountOrProgram}, {encoding:"jsonParsed", transactionDetails:"accounts", maxSupportedTransactionVersion:1})
// (version 0 makes publicnode answer UnsupportedTransactionVersion:1 for every block, seen live) ->
// params.result.value.block = {blockTime, transactions:[{meta:{err, fee, preBalances, postBalances, preTokenBalances, postTokenBalances},
//   transaction:{accountKeys:[{pubkey, signer}], signatures}}]}
// For the fee payer (first signer) the engine reads its own SOL change (native + wrapped SOL) and its USDC/USDT change.
// SOL down and stablecoin up = it SOLD SOL at stable/SOL; the reverse = it BOUGHT. Otherwise the biggest SOL or
// stablecoin outflow is a transfer.
export const WSOL = "So11111111111111111111111111111111111111112";
export const SOL_STABLES = { EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v: "USDC", Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB: "USDT" };
export function solMoves(block, labels = new Map(), { minSol = 0, minStable = 0 } = {}) {
  const out = []; if (!block || !block.transactions) return out;
  const ts = block.blockTime ? block.blockTime * 1000 : null;
  for (const t of block.transactions) {
    const meta = t.meta, keys = t.transaction?.accountKeys || [];
    if (!meta || meta.err || !keys.length) continue;
    const sig = t.transaction.signatures?.[0], payer = keys[0].pubkey;
    const tok = (arr) => { const m = {}; for (const b of arr || []) m[`${b.accountIndex}`] = b; return m; };
    const pre = tok(meta.preTokenBalances), post = tok(meta.postTokenBalances);
    // per owner, per mint: token change
    const dTok = {};
    for (const i of new Set([...Object.keys(pre), ...Object.keys(post)])) {
      const b = post[i] || pre[i], mint = b.mint, owner = b.owner; if (!owner) continue;
      const v = (x) => (x ? +x.uiTokenAmount.uiAmountString : 0);
      const d = v(post[i]) - v(pre[i]); if (!d) continue;
      (dTok[owner] ||= {})[mint] = (dTok[owner][mint] || 0) + d;
    }
    const payerSol = (meta.postBalances[0] - meta.preBalances[0] + (meta.fee || 0)) / 1e9 + (dTok[payer]?.[WSOL] || 0);
    let payerStable = 0, stableMint = null;
    for (const [mint, name] of Object.entries(SOL_STABLES)) { const d = dTok[payer]?.[mint] || 0; if (Math.abs(d) > Math.abs(payerStable)) { payerStable = d; stableMint = name; } }
    if (Math.abs(payerSol) >= minSol && Math.abs(payerStable) >= minStable && payerSol * payerStable < 0 && Math.abs(payerSol) > 0 && Math.abs(payerStable) > 0) {
      const side = payerSol < 0 ? "sell" : "buy", amount = Math.abs(payerSol), px = Math.abs(payerStable) / amount;
      out.push({ chain: "solana", asset: "SOL", id: sig, amount, from: payer, to: null, wallet: payer, side, swapPrice: px, quote: stableMint, ts, kind: "swap" });
      continue;
    }
    // plain transfers: biggest native SOL outflow among the transaction's own accounts
    let minI = -1, minD = 0, maxI = -1, maxD = 0;
    for (let i = 0; i < keys.length; i++) {
      const d = (meta.postBalances[i] - meta.preBalances[i] + (i === 0 ? meta.fee || 0 : 0)) / 1e9;
      if (d < minD) { minD = d; minI = i; } if (d > maxD) { maxD = d; maxI = i; }
    }
    const amount = minI >= 0 && maxI >= 0 ? Math.min(-minD, maxD) : 0;
    if (amount > 0 && amount >= minSol) {
      const from = keys[minI].pubkey, to = keys[maxI].pubkey;
      const fromL = labels.get(from) || null, toL = labels.get(to) || null, c = classify(fromL, toL);
      out.push({ chain: "solana", asset: "SOL", id: sig, amount, from, to, wallet: c.side === "withdraw_from_exchange" ? to : from, ...c, ts, kind: "transfer",
        fromLabel: fromL?.name || null, toLabel: toL?.name || null });
    }
    // stablecoin transfers between owners (not a swap by the payer)
    for (const [mint, name] of Object.entries(SOL_STABLES)) {
      let src = null, dst = null;
      for (const [owner, m] of Object.entries(dTok)) { const d = m[mint] || 0; if (d < (src?.d ?? 0)) src = { owner, d }; if (d > (dst?.d ?? 0)) dst = { owner, d }; }
      if (src && dst && Math.min(-src.d, dst.d) >= Math.max(minStable, 1e-9)) {
        const fromL = labels.get(src.owner) || null, toL = labels.get(dst.owner) || null, c = classify(fromL, toL);
        out.push({ chain: "solana", asset: name, id: `${sig}:${name}`, amount: Math.min(-src.d, dst.d), from: src.owner, to: dst.owner,
          wallet: c.side === "withdraw_from_exchange" ? dst.owner : src.owner, ...c, ts, kind: "transfer" });
      }
    }
  }
  return out;
}
