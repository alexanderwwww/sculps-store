// Builds the unpacked autopilot cursor extension:  node build.mjs <outDir> [--test]
//   CU_BUILD       build number shown on screen (widget card, toolbar title, manifest version_name)
//   CU_UPDATE_URL  address of version.json {build, zip} for "Update ready" (empty = the check is off)
//   CU_LINE_BASE   agent line address (tests only; empty = https://daytrader.gardenbuddystore.workers.dev/agent)
// --test also injects on http://127.0.0.1 (the local stand-in Kraken Prop page and office page used by the tests).
import { build } from "esbuild";
import { mkdirSync, rmSync, writeFileSync, copyFileSync, readFileSync, cpSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const [out, flag] = process.argv.slice(2);
if (!out) { console.error("usage: node build.mjs <outDir> [--test]"); process.exit(1); }
const test = flag === "--test";
export const BUILD = process.env.CU_BUILD || "1";
// CU_LINE_BASE points the agent line somewhere else (a local worker in the simulation); empty = the real daytrader line
const lineBase = process.env.CU_LINE_BASE || "";
const SITE = (lineBase || "https://daytrader.gardenbuddystore.workers.dev/agent").replace(/\/agent$/, "");
// build 857: the core updates itself (native helper) from the daytrader worker's /x/ext/version.json, and the page agent
// (GTA timer and whatever comes next) is served from /x/version.json, so changes reach the pages with no new install
const updateUrl = process.env.CU_UPDATE_URL ?? `${SITE}/x/ext/version.json`;
// the trading windows, baked from schedule.py (the one source; Athens time)
const sched = JSON.parse(execFileSync("python3", ["-I", "-c", "import json,runpy,sys; g=runpy.run_path(sys.argv[1]); print(json.dumps({'MARKETS': g['MARKETS'], 'NQ': list(g['NQ'])}))", join(HERE, "../schedule.py")]).toString());
writeFileSync(join(HERE, "../schedule.json"), JSON.stringify(sched, null, 1) + "\n");
// fixed id (manifest "key"): the same extension id in every build and every folder, so the update helper's allowed_origins
// and the settings stay valid across updates
const KEY = JSON.parse(readFileSync(join(HERE, "ext-key.json"), "utf8"));
export const HOST_NAME = "com.supercomputer.x.updater";
const OFFICE = "https://supercomputer-office.gardenbuddystore.workers.dev";
const config = { build: BUILD, updateUrl, test, lineBase, site: SITE, sched, hostName: HOST_NAME, extId: KEY.id, limits: {}, fetchHosts: ["api.kraken.com", "futures.kraken.com"] };
rmSync(out, { recursive: true, force: true }); mkdirSync(out, { recursive: true });
// src/config.js is made in memory for each build (two builds at once never see each other's config)
const configPlugin = { name: "config", setup(b) {
  b.onResolve({ filter: /^\.\.?\/(\.\.\/)*config\.js$/ }, () => ({ path: "config.js", namespace: "cu-config" }));
  b.onLoad({ filter: /.*/, namespace: "cu-config" }, () => ({ contents: `export const CONFIG = ${JSON.stringify(config)};`, loader: "js" }));
} };
const common = { bundle: true, write: true, target: "chrome120", legalComments: "none", minify: !test, plugins: [configPlugin] };
{
  await build({ ...common, entryPoints: [join(HERE, "src/kraken.js")], outfile: join(out, "kraken.js"), format: "iife" });
  await build({ ...common, entryPoints: [join(HERE, "src/office.js")], outfile: join(out, "office.js"), format: "iife" });
  await build({ ...common, entryPoints: [join(HERE, "src/anywhere.js")], outfile: join(out, "anywhere.js"), format: "iife" });
  await build({ ...common, entryPoints: [join(HERE, "src/background.js")], outfile: join(out, "background.js"), format: "esm" });
  await build({ ...common, entryPoints: [join(HERE, "src/popup.js")], outfile: join(out, "popup.js"), format: "iife" });
}
const t = (a) => (test ? a : []);
const manifest = {
  manifest_version: 3, name: "Supercomputer X", short_name: "Supercomputer X", version: `1.0.${BUILD}`, version_name: `build ${BUILD}`, key: KEY.key,
  description: "Supercomputer X: the trading machine in your Chrome. Trading windows, the line to Claude, the cursor on Kraken. Esc stops.",
  icons: { 16: "icon-16.png", 32: "icon-32.png", 48: "icon-48.png", 128: "icon-128.png" },
  action: { default_title: `Supercomputer X · build ${BUILD}`, default_popup: "popup.html", default_icon: { 16: "icon-16.png", 32: "icon-32.png" } },
  background: { service_worker: "background.js", type: "module" },
  content_scripts: [
    { matches: ["https://pro.kraken.com/*", ...t(["http://127.0.0.1/app/*", "http://127.0.0.1/prop/*"])], js: ["kraken.js"], run_at: "document_idle" },
    { matches: [`${OFFICE}/*`, ...t(["http://127.0.0.1/office/*"])], js: ["office.js"], run_at: "document_start" },
    // Alex 2026-11-22: TradingView (paper trading) and Hyperliquid too: signal cards + the agent line, no autopilot pilot
    { matches: ["<all_urls>"], exclude_matches: ["https://pro.kraken.com/*", `${OFFICE}/*`], js: ["anywhere.js"], run_at: "document_idle" },
  ],
  externally_connectable: { matches: [`${OFFICE}/*`, ...t(["http://127.0.0.1/*"])] },
  permissions: ["storage", "alarms", "downloads", "scripting", "debugger", "tabs", "nativeMessaging"],
  host_permissions: ["<all_urls>", "https://api.kraken.com/*", "https://futures.kraken.com/*", ...(updateUrl ? [new URL(updateUrl).origin + "/*"] : [])],
};
writeFileSync(join(out, "manifest.json"), JSON.stringify(manifest, null, 2));
for (const n of [16, 32, 48, 128]) copyFileSync(join(HERE, `../design/icons-x/icon-${n}.png`), join(out, `icon-${n}.png`));
copyFileSync(join(HERE, "src/popup.html"), join(out, "popup.html"));
// the auto-update helper: installed once with a double-click, then every new build installs itself
cpSync(join(HERE, "updater"), join(out, "updater"), { recursive: true });
writeFileSync(join(out, "updater/host.json"), JSON.stringify({ name: HOST_NAME, id: KEY.id, build: BUILD }, null, 1) + "\n");
copyFileSync(join(HERE, "updater/Install auto-update.bat"), join(out, "Install auto-update.bat"));
rmSync(join(out, "updater/Install auto-update.bat"));
console.log(`  ok  Supercomputer X build ${BUILD} -> ${out}${test ? " (test)" : ""}`);
