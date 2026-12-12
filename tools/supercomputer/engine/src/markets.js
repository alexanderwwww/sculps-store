// Market discovery and settings merge, with no Node-only imports, so the online watcher (a Cloudflare Worker) runs the
// same code as the engine. Moved out of engine.js unchanged; engine.js re-exports them.
import { postJson, getJson } from "./net.js";
import * as HL from "./sources/hyperliquid.js";

export function mergeSettings(base, over) {
  if (!over || typeof over !== "object" || Array.isArray(over)) return over === undefined ? base : over;
  const out = { ...base };
  for (const [k, v] of Object.entries(over)) out[k] = base && typeof base[k] === "object" && !Array.isArray(base[k]) ? mergeSettings(base[k], v) : v;
  return out;
}

export const krakenV2Name = (ws) => String(ws || "").replace(/^XBT\//, "BTC/").replace(/^XDG\//, "DOGE/");

// Which of the configured markets really exist right now (rule 36: discovered live, not assumed).
export async function discoverMarkets(assets, log = () => {}) {
  const have = { hl: new Set(), krakenSpot: new Set(), krakenFut: new Set() };
  try {
    have.hl = new Set((await postJson(HL.HL_INFO, { type: "meta" })).universe.map((u) => u.name));
    const dexes = (await postJson(HL.HL_INFO, { type: "perpDexs" })).filter(Boolean).map((d) => d.name);
    for (const d of new Set(Object.values(assets).map((a) => a.hl).filter((c) => c && c.includes(":")).map((c) => c.split(":")[0]))) {
      if (!dexes.includes(d)) continue;
      for (const u of (await postJson(HL.HL_INFO, { type: "meta", dex: d })).universe) have.hl.add(u.name);
    }
  } catch (e) { log(`discover hyperliquid: ${e.message}`); }
  // AssetPairs names BTC "XBT/USD" (v1 wsname) while WS v2 takes "BTC/USD" (both read live); tokenized stocks
  // (NVDAx/USD) are only listed with aclass_base=tokenized_asset.
  for (const q of ["", "?aclass_base=tokenized_asset"]) {
    try { for (const p of Object.values((await getJson(`https://api.kraken.com/0/public/AssetPairs${q}`)).result || {})) have.krakenSpot.add(krakenV2Name(p.wsname)); }
    catch (e) { log(`discover kraken spot${q}: ${e.message}`); }
  }
  try { have.krakenFut = new Set((await getJson("https://futures.kraken.com/derivatives/api/v3/tickers")).tickers.map((t) => t.symbol)); } catch (e) { log(`discover kraken futures: ${e.message}`); }
  const out = {}, missing = [];
  for (const [a, cfg] of Object.entries(assets)) {
    out[a] = {};
    for (const k of ["hl", "krakenSpot", "krakenFut"]) if (cfg[k]) { if (have[k].has(cfg[k])) out[a][k] = cfg[k]; else missing.push(`${a}:${k}=${cfg[k]}`); }
  }
  return { assets: out, missing };
}
