// Builds the small "GTA Money" Chrome extension (Alex 15 Dec 2026): the TradingView money pop (../supercomputer/pnlpop.js) with
// the cash stack and the Pricedown font, for a Chrome that has no Supercomputer X. Output: dist/gta-money-build-N.zip
import { readFileSync, writeFileSync, mkdirSync, rmSync } from "fs";
import { execSync } from "child_process";
const BUILD = process.env.BUILD || "1";
const pop = readFileSync(new URL("../supercomputer/pnlpop.js", import.meta.url), "utf8").replace("export function pnlPop", "function pnlPop");
const stack = readFileSync(new URL("../daytrader/src/cashstack.mjs", import.meta.url), "utf8").match(/"(data:[^"]+)"/)[1];
const font = readFileSync(new URL("../daytrader/src/pricedown.mjs", import.meta.url), "utf8").match(/export default "([^"]+)"/)[1];
const out = new URL("./build/", import.meta.url).pathname; rmSync(out, { recursive: true, force: true }); mkdirSync(out, { recursive: true });
writeFileSync(out + "manifest.json", JSON.stringify({ manifest_version: 3, name: "GTA Money", version: `1.0.${BUILD}`, version_name: `build ${BUILD}`,
  description: "Pops your exact profit or loss, GTA style, the moment you close a position on TradingView.",
  content_scripts: [{ matches: ["https://*.tradingview.com/*"], js: ["pop.js"], run_at: "document_idle", all_frames: true }] }, null, 1));
writeFileSync(out + "pop.js", `// GTA Money build ${BUILD}\n${pop}\n(function(){ try { if (!document.fonts.check('12px Pricedown')) { const b = Uint8Array.from(atob(${JSON.stringify(font)}), (c) => c.charCodeAt(0)); const f = new FontFace('Pricedown', b.buffer); f.load().then((x) => document.fonts.add(x)); } } catch (e) {} })();\npnlPop({ stack: ${JSON.stringify(stack)}, build: "b${BUILD}" });\nconsole.log('GTA Money build ${BUILD} on');\n`);
mkdirSync(new URL("./dist/", import.meta.url).pathname, { recursive: true });
const zip = new URL(`./dist/gta-money-build-${BUILD}.zip`, import.meta.url).pathname;
execSync(`cd ${out} && rm -f ${zip} && zip -q -r ${zip} .`); console.log(zip);
