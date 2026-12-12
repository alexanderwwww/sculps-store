// hey (Chrome extension) — the service worker: the toolbar icon, the Chrome shortcuts, Claude's orders (cmd.json),
// the new-build check (version.json), and the line back (client_events on Kerberos).
const CFG = self.__heyCfg || {};
const BASE = CFG.base || "https://hey.gardenbuddystore.workers.dev";
const LOG = CFG.log || "https://kerberos.gardenbuddystore.workers.dev/push/log";
const MATCH = CFG.matches || ["https://claude.ai/*"];
const CHAT = CFG.chatUrl || "https://claude.ai/code";

async function report(kind, detail) {
  try {
    const f = new FormData(); f.append("kind", "hey-ext-" + kind); f.append("detail", String(detail || "").slice(0, 480));
    await fetch(LOG, { method: "POST", body: f });
  } catch (e) {}
}
const chatTabs = () => chrome.tabs.query({ url: MATCH });
// Tabs that were open before hey was installed get it too (content scripts only reach tabs loaded after install).
async function injectOpenChats() {
  for (const t of await chatTabs()) {
    try { await chrome.scripting.executeScript({ target: { tabId: t.id }, files: ["content.js"] }); } catch (e) {}
  }
}
// The chat tab to talk to: the active one in the focused window, else the most recently used.
async function bestChat() {
  const tabs = await chatTabs();
  if (!tabs.length) return null;
  return tabs.find((t) => t.active && t.highlighted) || tabs.sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0))[0];
}
async function toChat(msg, focus) {
  let tab = await bestChat();
  if (!tab) { tab = await chrome.tabs.create({ url: CHAT, active: true }); return { opened: true }; }
  if (focus) { try { await chrome.tabs.update(tab.id, { active: true }); await chrome.windows.update(tab.windowId, { focused: true }); } catch (e) {} }
  try { return await chrome.tabs.sendMessage(tab.id, msg); }
  catch (e) { await injectOpenChats(); try { return await chrome.tabs.sendMessage(tab.id, msg); } catch (e2) { return null; } }
}
async function toAllChats(msg) { for (const t of await chatTabs()) { try { await chrome.tabs.sendMessage(t.id, msg); } catch (e) {} } }

// The toolbar icon: brings the bar back (it is how hey is "opened again" after closing) and starts listening.
async function onIcon(tab) {
  await chrome.storage.local.set({ on: true });
  await injectOpenChats();
  if (tab && /^https:\/\/claude\.ai\//.test(tab.url || "")) { try { await chrome.tabs.sendMessage(tab.id, { type: "wake" }); await chrome.tabs.sendMessage(tab.id, { type: "talk", how: "icon" }); } catch (e) {} return; }
  await toChat({ type: "talk", how: "icon" }, true);
}
chrome.action.onClicked.addListener(onIcon);
// Shortcuts (chrome://extensions/shortcuts). "talk" works while Chrome is in front; "talk-anywhere" is global.
async function onCommand(name) {
  if (name === "talk" || name === "talk-anywhere") { await chrome.storage.local.set({ on: true }); await toChat({ type: "talk", how: name }, false); }
}
chrome.commands.onCommand.addListener(onCommand);

// Orders from Claude: cmd.json {id, type, text}. Each id runs once; the one present at install is not replayed.
async function pollCommands() {
  try {
    const c = await (await fetch(BASE + "/cmd.json?t=" + Date.now(), { cache: "no-store" })).json();
    if (!c || !c.id) return;
    const { lastCmd } = await chrome.storage.local.get("lastCmd");
    if (lastCmd === undefined) { await chrome.storage.local.set({ lastCmd: c.id }); return; }
    if (lastCmd === c.id) return;
    await chrome.storage.local.set({ lastCmd: c.id });
    await toChat({ type: "cmd", cmd: c }, false);
  } catch (e) {}
}
// A new build: version.json {ext: {build, zip, config}}. Different in either direction = shown on the bar (an
// unpacked extension cannot replace its own files; one click downloads the new zip). Timings in config apply live.
async function checkUpdate() {
  try {
    const v = await (await fetch(BASE + "/version.json?t=" + Date.now(), { cache: "no-store" })).json();
    const info = v && v.ext;
    if (!info) return;
    await chrome.storage.local.set({ update: info, liveCfg: info.config || {} });
    await toAllChats({ type: "update", info });
  } catch (e) {}
}
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "hey") { pollCommands(); checkUpdate(); } });
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  if (m && m.type === "report") report(m.kind, m.detail);
  reply && reply({ ok: true });
  return false;
});
chrome.runtime.onInstalled.addListener(async (d) => {
  chrome.alarms.create("hey", { periodInMinutes: CFG.pollMinutes || 0.5 });
  injectOpenChats();
  const s = await chrome.storage.local.get(["on"]);
  if (s.on === undefined) await chrome.storage.local.set({ on: true });
  report("installed", `build ${CFG.build} reason ${d.reason}`);
  checkUpdate(); pollCommands();
});
chrome.runtime.onStartup && chrome.runtime.onStartup.addListener(() => { chrome.alarms.create("hey", { periodInMinutes: CFG.pollMinutes || 0.5 }); injectOpenChats(); });
self.__heyBg = { onIcon, onCommand, pollCommands, checkUpdate, injectOpenChats, bestChat }; // tests drive these
