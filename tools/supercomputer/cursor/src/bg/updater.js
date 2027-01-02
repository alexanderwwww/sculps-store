// THE CORE UPDATES ITSELF (build 857, Alex 24 Nov: "when the zip is ready, the cursor takes it and replaces the old
// extension with the new one, so I don't have to do that every time"). Chrome lets no extension write its own files, so a
// small helper on the laptop does it, over Chrome's native messaging (installed once: "Install auto-update.bat").
//   1. version.json {build, zip, sha256} on the daytrader worker shows a different build (either direction).
//   2. The helper downloads the zip, checks its SHA-256, unpacks and checks it, keeps a backup of the folder, copies the
//      new files over the extension's own folder. Anything wrong: the old folder is put back, nothing changes.
//   3. ok -> chrome.runtime.reload(): an unpacked extension reads its files again. The new core reloads the trading tabs in
//      the background (never the tab in front) and answers its new build on the line.
// Without the helper (not installed yet) the old way stays: "Update ready" on the widget, one click downloads the zip.
export function createUpdater({ chrome, config, busy = () => false, fetchFn = (...a) => fetch(...a), log = () => {}, reload = () => chrome.runtime.reload() }) {
  const st = { helper: null, last: null, error: null, checking: false, justUpdated: null };
  const native = (msg) => chrome.runtime.sendNativeMessage(config.hostName, msg);
  async function helper() {
    try { const r = await native({ type: "ping" }); st.helper = !!(r && r.ok); st.helperInfo = r; }
    catch (e) { st.helper = false; st.helperInfo = { error: String((e && e.message) || e) }; }
    return st.helper;
  }
  async function check(force) {
    if (!config.updateUrl || st.checking) return status();
    st.checking = true;
    try {
      const v = await (await fetchFn(`${config.updateUrl}?t=${Date.now()}`, { cache: "no-store" })).json();
      st.last = { build: v && String(v.build), at: Date.now() };
      if (!v || v.build == null || String(v.build) === String(config.build)) { st.error = null; return status(); }
      if (!v.sha256 || !v.zip) { st.error = "version.json has no sha256/zip"; return status(); }
      const { failed } = await chrome.storage.local.get(["failed"]);
      if (!force && failed && failed.sha256 === v.sha256 && Date.now() - failed.at < 3600e3) { st.error = `build ${v.build} failed an hour ago: ${failed.why}`; return status(); }
      if (busy()) { st.error = "an order is in flight: the update waits"; return status(); }
      if (!(await helper())) { st.error = "auto-update helper not installed (double-click Install auto-update.bat once)"; return status(); }
      const url = new URL(v.zip, config.updateUrl).href;
      const r = await native({ type: "update", build: String(v.build), from: String(config.build), url, sha256: v.sha256 });
      if (!r || !r.ok) {
        const why = (r && r.error) || "no answer from the helper";
        await chrome.storage.local.set({ failed: { sha256: v.sha256, build: v.build, why, at: Date.now() } });
        st.error = `update to ${v.build} refused: ${why}${r && r.restored ? " (old folder put back)" : ""}`; log(st.error); return status();
      }
      await chrome.storage.local.set({ upd: { from: String(config.build), to: String(v.build), at: Date.now(), backup: r.backup } });
      log(`build ${v.build} installed by the helper, reloading`);
      setTimeout(reload, 300);
      return { ...status(), installing: v.build };
    } catch (e) { st.error = `update check: ${String((e && e.message) || e)}`; return status(); }
    finally { st.checking = false; }
  }
  async function rollback() {
    if (!(await helper())) return { ok: false, error: "helper not installed" };
    const r = await native({ type: "rollback" });
    if (r && r.ok) { await chrome.storage.local.set({ upd: { from: String(config.build), to: r.build, at: Date.now(), rollback: true }, failed: { sha256: "rollback", at: Date.now(), why: "rolled back" } }); setTimeout(reload, 300); }
    return r || { ok: false, error: "no answer" };
  }
  // after a reload: was it an update? (the trading tabs are reloaded by the background, see background.js)
  async function started() {
    const { upd } = await chrome.storage.local.get(["upd"]);
    if (upd && Date.now() - upd.at < 10 * 60e3) {
      st.justUpdated = { ...upd, ok: String(upd.to) === String(config.build), now: String(config.build) };
      await chrome.storage.local.remove("upd");
      await chrome.storage.local.set({ lastUpdate: st.justUpdated });
    } else st.justUpdated = (await chrome.storage.local.get(["lastUpdate"])).lastUpdate || null;
    return st.justUpdated;
  }
  function status() { return { build: String(config.build), published: st.last && st.last.build, helper: st.helper, error: st.error, lastUpdate: st.justUpdated }; }
  async function cmd(c) { if (c.rollback) return rollback(); if (c.helper) return { helper: await helper(), info: st.helperInfo }; return check(true); }
  return { check, helper, rollback, started, status, cmd };
}
