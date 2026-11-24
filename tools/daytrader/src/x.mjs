// SUPERCOMPUTER X, served (build 857, 24 Nov 2026: Alex: "no more manual installs").
//   /x/version.json  {v, matches, js}     the page agent's version and the trading hosts it runs on
//   /x/agent.js?v=N                       the page agent itself: the extension's core injects it into every trading tab
//                                         (DevTools Runtime.evaluate, the page's own world) on each load and on a new v
//   /x/ext/version.json {build, zip, sha256, size}   the extension build the core's update helper installs by itself
//   /x/ext/<zip>                          that zip (written by tools/supercomputer/cursor/pack.sh into ../x/)
// Publishing = deploying this worker (the Cloudflare token is the only way to change what runs on his trading pages).
// A new page-agent version: change the code below and bump AGENT_V. The GTA timer is tools/supercomputer/banner.js (the
// same file pnlfeed.py injects), windows from tools/supercomputer/schedule.json (baked from schedule.py by build.mjs).
import BANNER from "../../supercomputer/banner.js";
import SCHED from "../../supercomputer/schedule.json";
import EXT from "../x/ext.json";
import ZIP from "../x/ext.zip";

export const AGENT_V = 1;
export const MATCHES = ["pro.kraken.com", "www.tradingview.com", "app.hyperliquid.xyz"];

// runs in the trading page. Self-contained: it is sent as source text.
function agentMain(X) {
  if (typeof window.__scxStop === "function") { try { window.__scxStop(); } catch (e) {} }
  window.__scxV = X.v; document.documentElement.dataset.scx = String(X.v);
  window.__scxStop = () => { try { clearInterval(window.__scTime); window.__scTime = null; const b = document.getElementById("sc-time"); if (b) b.remove(); } catch (e) {} };
}
export function agentCode(v) {
  const banner = String(BANNER).replace("__MK__", JSON.stringify(SCHED.MARKETS)).replace("__NQ__", JSON.stringify(SCHED.NQ));
  return `(${agentMain.toString()})(${JSON.stringify({ v })});\n${banner};\nwindow.__scxV`;
}
const J = (o) => new Response(JSON.stringify(o), { headers: { "content-type": "application/json", "access-control-allow-origin": "*", "cache-control": "no-store" } });

export function xRoute(u, env = {}) {
  const v = env.X_AGENT_V || AGENT_V; // X_AGENT_V: set only by the local simulation (test/sim-x.mjs) to publish v2, v3
  const matches = [...MATCHES, ...String(env.X_MATCHES || "").split(",").filter(Boolean)];
  if (u.pathname === "/x/version.json") return J({ v, matches, js: `agent.js?v=${v}` });
  if (u.pathname === "/x/agent.js") return new Response(agentCode(v), { headers: { "content-type": "text/javascript; charset=utf-8", "access-control-allow-origin": "*", "cache-control": "no-store" } });
  if (u.pathname === "/x/ext/version.json") return J(EXT);
  if (u.pathname === `/x/ext/${EXT.zip}`) return new Response(ZIP, { headers: { "content-type": "application/zip", "cache-control": "no-store" } });
  return null;
}
