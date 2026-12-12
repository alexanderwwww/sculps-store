// Builds the unpacked hey extension: node ext/build.mjs <outDir> [--test <chatOrigin> <stubBase>]
// content.js = one IIFE: config + the bar markup + agent.js (the proven chat loop) + the bar/ears/voice.
import { mkdirSync, rmSync, writeFileSync, readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
const HERE = dirname(fileURLToPath(import.meta.url));
const [out, flag, origin, stub] = process.argv.slice(2);
if (!out) { console.error("usage: node ext/build.mjs <outDir> [--test <chatOrigin> <stubBase>]"); process.exit(1); }
const test = flag === "--test";
const BUILD = String(process.env.HEY_EXT_BUILD || readFileSync(join(HERE, "BUILD"), "utf8").trim());
const matches = ["https://claude.ai/*"].concat(test ? [origin.replace(/:\d+$/, "") + "/*"] : []);
const cfg = {
  build: BUILD, matches, cmdKey: "⌥ Space",
  ...(test ? { test: true, base: stub, log: stub + "/log", chatUrl: origin + "/chat", fakeSpeakMs: 150, quietMs: 700, stableMs: 1200, stableNoStopMs: 2000, pollMinutes: 0.5 } : {}),
};
rmSync(out, { recursive: true, force: true }); mkdirSync(out, { recursive: true });

const FAKE_SR = `
// TEST BUILD ONLY: a stand-in for Chrome's speech recognition, driven from the page with
// document.dispatchEvent(new CustomEvent("hey-fake-speech", {detail: "words"})). It logs starts/aborts on <html>.
window.__heyFakeSR = class {
  constructor() { this.continuous = false; this.interimResults = false; this.lang = "en-US"; this.live = false;
    this._h = (e) => { if (!this.live) return; const t = String(e.detail || ""); this.onresult && this.onresult({ results: [[{ transcript: t }]] }); };
    document.addEventListener("hey-fake-speech", this._h); }
  _log(k) { const d = document.documentElement.dataset; d.heySr = (d.heySr || "") + k + ":" + this.lang + ","; d.heySrLive = String(this.live); }
  start() { this.live = true; this._log("start"); }
  stop() { this.abort(); }
  abort() { if (!this.live) return; this.live = false; document.removeEventListener("hey-fake-speech", this._h); this._log("abort"); }
};`;
const content = `(() => {
window.__heyCfg = Object.assign(${JSON.stringify(cfg)}, window.__heyCfg && window.__heyCfg.live ? window.__heyCfg.live : {});
const BAR_HTML = ${JSON.stringify(readFileSync(join(HERE, "src/bar-shadow.html"), "utf8"))};
${test ? FAKE_SR : ""}
${readFileSync(join(HERE, "../src/agent.js"), "utf8")}
${readFileSync(join(HERE, "src/content.js"), "utf8")}
})();
`;
writeFileSync(join(out, "content.js"), content);
writeFileSync(join(out, "background.js"), `self.__heyCfg = ${JSON.stringify(cfg)};\n` + readFileSync(join(HERE, "src/background.js"), "utf8"));
const manifest = {
  manifest_version: 3, name: "hey", short_name: "hey", version: `1.0.${BUILD}`, version_name: `hey ext build ${BUILD}`,
  description: "Talk to your Claude Code chat: a floating glass bar on claude.ai that listens, types your words into the chat and reads the answer out loud.",
  icons: { 16: "icon-16.png", 32: "icon-32.png", 48: "icon-48.png", 128: "icon-128.png" },
  action: { default_title: `hey · build ${BUILD} — click to talk`, default_icon: { 16: "icon-16.png", 32: "icon-32.png" } },
  background: { service_worker: "background.js" },
  content_scripts: [{ matches, js: ["content.js"], run_at: "document_idle" }],
  permissions: ["storage", "scripting", "tabs", "alarms"],
  host_permissions: [...matches, (test ? stub : "https://hey.gardenbuddystore.workers.dev") + "/*", ...(test ? [] : ["https://kerberos.gardenbuddystore.workers.dev/*"])],
  commands: {
    talk: { suggested_key: { default: "Alt+Space", mac: "Alt+Space" }, description: "Talk to Claude (while Chrome is in front)" },
    "talk-anywhere": { suggested_key: { default: "Ctrl+Shift+9", mac: "Command+Shift+9" }, description: "Talk to Claude from any app", global: true },
  },
};
writeFileSync(join(out, "manifest.json"), JSON.stringify(manifest, null, 2));
execFileSync("python3", ["-c", `
from PIL import Image
im = Image.open(${JSON.stringify(join(HERE, "../design/icon-source.png"))}).convert("RGBA")
for n in (16, 32, 48, 128): im.resize((n, n), Image.LANCZOS).save(${JSON.stringify(out)} + "/icon-%d.png" % n)
`]);
console.log(`  ok  hey ext build ${BUILD} -> ${out}${test ? " (test)" : ""}`);
