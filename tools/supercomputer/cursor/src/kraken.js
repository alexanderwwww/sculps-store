// Content script on pro.kraken.com: the drawn glass cursor, the widget, Esc, and the pilot. It acts only on the two
// trade pages (/app/trade/<x> and /prop/account/<id>/trade/<x>); on any other Kraken page it does nothing at all.
import { CONFIG } from "./config.js";
import { pageOf } from "./lib/parse.js";
import { Overlay } from "./page/overlay.js";
import { makePilot } from "./page/pilot.js";
import { openDialog, applyMap } from "./page/read.js";
const MAP_URL = "https://supercomputer-office.gardenbuddystore.workers.dev/cursor-map.json";
const loadMap = () => fetch(MAP_URL + "?t=" + Date.now()).then((r) => r.json()).then(applyMap).catch(() => {});
loadMap(); setInterval(loadMap, 60000);

if (!window.__scAutopilot) {
  window.__scAutopilot = true;
  let port = null, ui = null, pilot = null, pollT = null, lastPath = null;
  const store = { navigatedFor: null, setNavigated: (id, d) => { store.navigatedFor = id; post({ t: "nav", id, d }); }, setPending: (p) => post({ t: "pending", p }), setOpen: (o) => post({ t: "open", o }) };
  const post = (m) => { try { port && port.postMessage(m); } catch {} };
  const send = (type, payload) => post({ t: "ext", type, payload });
  const setState = (state, by) => post({ t: "setState", state, by });

  function connect() {
    port = chrome.runtime.connect({ name: "kraken" });
    port.onMessage.addListener(onBg);
    port.onDisconnect.addListener(() => { port = null; pilot && pilot.halt(); setTimeout(() => { try { connect(); } catch {} }, 1000); });
    post({ t: "hello", path: location.pathname });
  }
  function onBg(m) {
    if (m.t === "init") {
      store.navigatedFor = m.navigatedFor || null;
      if (m.pending) pilot.pending = m.pending;
      if (m.open) pilot.open = m.open;
      applyState(m.state); ui.setLedger(m.ledger); ui.setUpdate(m.update);
      if (m.resume) pilot.run(m.resume); // the decision that brought us to this market, if still fresh
    }
    if (m.t === "state") applyState(m.state);
    if (m.t === "ledger") ui.setLedger(m.ledger);
    if (m.t === "update") ui.setUpdate(m.update);
    if (m.t === "decision") pilot.run(m.d);
    if (m.t === "stopClose") stopAndClose(false);
  }
  function applyState(state) {
    const was = pilot.state; pilot.state = state; ui.setState(state);
    if (state !== "RUNNING") pilot.halted = true;
    if (state === "RUNNING" && was !== "RUNNING") { pilot.halted = false; ui.say(`<span class="dot"></span>watching whales`); }
    if (state === "PAUSED") ui.say(`<span class="dot"></span>Paused <span class="m">· press Esc again to resume</span>`, { kind: "paused" });
  }
  async function stopAndClose(tell = true) {
    pilot.halted = true; applyState("STOPPED"); if (tell) setState("STOPPED", "widget");
    ui.cur.classList.remove("hidden");
    const r = await pilot.closeAll();
    ui.say(`<span class="dot"></span>Stopped <span class="m">· ${r.closed} closed</span>`); setTimeout(() => ui.cur.classList.add("hidden"), 1800);
  }

  function start() {
    if (ui) return;
    const page = pageOf(location.pathname);
    ui = new Overlay({
      build: CONFIG.build,
      onPause: () => { pilot.halted = true; applyState("PAUSED"); setState("PAUSED", "widget"); },
      onResume: () => { applyState("RUNNING"); setState("RUNNING", "widget"); },
      onStop: () => { pilot.halted = true; applyState("STOPPED"); setState("STOPPED", "widget"); },
      onStopClose: () => stopAndClose(true),
      withdrawUrl: () => { const p = pageOf(location.pathname); return p.kind === "prop" ? `${location.origin}/prop/account/${p.account}` : `${location.origin}/app/portfolio`; },
    });
    ui.onUpdate = () => post({ t: "download" });
    pilot = makePilot({ ui, send, store, limits: CONFIG.limits });
    window.__scPilot = CONFIG.test ? pilot : undefined;
    connect();
    pollT = setInterval(() => { try { pilot.poll(); } catch (e) { /* the page re-rendered mid-read: next tick */ } }, 1000);
    void page;
  }
  function stop() { if (!ui) return; pilot.halted = true; clearInterval(pollT); try { port && port.disconnect(); } catch {} port = null; ui.remove(); ui = null; pilot = null; }

  // Esc: pause at once (capture phase, before Kraken sees it). Esc again resumes, unless a Kraken dialog or a typed field has it.
  window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !pilot || !e.isTrusted) return;
    if (pilot.state === "RUNNING") { pilot.halted = true; applyState("PAUSED"); setState("PAUSED", "esc"); }
    else if (pilot.state === "PAUSED" && !openDialog() && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "")) { applyState("RUNNING"); setState("RUNNING", "esc"); }
  }, true);

  // Kraken is a single-page app: follow its route changes; only trade pages get the autopilot.
  const route = () => { if (location.pathname === lastPath) return; lastPath = location.pathname; pageOf(location.pathname).kind === "other" ? stop() : start(); };
  route(); setInterval(route, 500);
}
