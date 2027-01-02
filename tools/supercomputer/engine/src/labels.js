// Public, citable address labels only (SOURCES.md has the URL and the date each was read).
//   BTC  Bitwise BITB custody addresses, published by Bitwise on its own fund page (JSON embedded in the page:
//        {"active":bool,"address":"...","balance":BTC}). ETF custody, not an exchange.
//   XRP  xrpscan "well-known" names API: [{name, desc, account, domain, verified}]. Exchange = name matches EXCH.
//   ETH  brianleect/etherscan-labels combinedAllLabels.json: {addr:{name, labels:[...]}}. Exchange = a label matches EXCH.
//   SOL  no keyless public exchange list found: Solana moves are unlabeled.
import fs from "node:fs";
import path from "node:path";
import { getJson } from "./net.js";

export const EXCH = /^(binance|coinbase|kraken|okx|okex|bitfinex|huobi|htx|kucoin|gemini|bybit|crypto-com|crypto\.com|bitstamp|upbit|gate-io|gate\.io|bithumb|bitget|mexc|poloniex|bittrex|uphold|bitso|bitbank|coincheck|robinhood)/i;
export const URLS = {
  bitb: "https://www.bitwiseetfs.com/single-asset/bitb",
  xrpscan: "https://api.xrpscan.com/api/v1/names/well-known",
  etherscan: "https://raw.githubusercontent.com/brianleect/etherscan-labels/main/data/etherscan/combined/combinedAllLabels.json",
};

export function parseBitbPage(html) {
  const s = String(html).replace(/\\"/g, '"'), re = /\{"active":(true|false),"address":"([^"]+)","balance":([0-9.]+)\}/g, out = new Map();
  let m; while ((m = re.exec(s))) out.set(m[2], { address: m[2], active: m[1] === "true", balance: +m[3] });
  return [...out.values()];
}
export function bitbLabels(rows) {
  return new Map((rows || []).map((r) => [r.address, { name: "Bitwise BITB", kind: "etf", balanceBtc: r.balance }]));
}
export function xrpLabels(rows) {
  const m = new Map();
  for (const r of rows || []) if (r.account && r.name && EXCH.test(String(r.name).replace(/\s+/g, "-"))) m.set(r.account, { name: r.name, kind: "exchange" });
  return m;
}
export function ethLabels(all) {
  const m = new Map();
  for (const [a, v] of Object.entries(all || {})) {
    const ex = (v.labels || []).find((l) => EXCH.test(l));
    if (ex) m.set(a.toLowerCase(), { name: v.name || ex, kind: "exchange", tag: ex });
  }
  return m;
}

// Loads each list from engine/labels/ when cached, else fetches it live and caches it. A list that cannot be
// fetched is simply empty (moves stay unlabeled), never replaced by a guess.
export async function loadLabels(dir, log = () => {}) {
  const read = (f) => { try { return JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")); } catch { return null; } };
  const save = (f, j) => { try { fs.mkdirSync(dir, { recursive: true }); fs.writeFileSync(path.join(dir, f), JSON.stringify(j)); } catch {} };
  let bitb = read("btc-bitwise-bitb.json");
  if (!bitb) try { const r = await fetch(URLS.bitb, { signal: AbortSignal.timeout(30000) }); bitb = parseBitbPage(await r.text()); if (bitb.length) save("btc-bitwise-bitb.json", bitb); } catch (e) { log(`labels bitb: ${e.message}`); }
  let xr = read("xrp-xrpscan-well-known.json");
  if (!xr) try { xr = await getJson(URLS.xrpscan); save("xrp-xrpscan-well-known.json", xr); } catch (e) { log(`labels xrpscan: ${e.message}`); }
  let et = read("eth-etherscan-exchanges.json");
  if (!et) try { const all = await getJson(URLS.etherscan, { timeoutMs: 60000 }); et = Object.fromEntries([...ethLabels(all)].map(([a, v]) => [a, v])); save("eth-etherscan-exchanges.json", et); } catch (e) { log(`labels etherscan: ${e.message}`); }
  return { btc: bitbLabels(bitb || []), xrp: xrpLabels(xr || []), eth: new Map(Object.entries(et || {})), sol: new Map() };
}
