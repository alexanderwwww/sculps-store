// ΑΠΟΛΛΩΝ
// Content script on the office page (amethystus): relays contract envelopes between the page (window.postMessage)
// and the extension's background. The page's Link accepts only messages whose source is its own window, which is
// what a content script's window.postMessage is.
if (!window.__scOfficeRelay) {
  window.__scOfficeRelay = true;
  let port = null;
  const connect = () => {
    port = chrome.runtime.connect({ name: "office" });
    port.onMessage.addListener((env) => window.postMessage(env, location.origin));
    port.onDisconnect.addListener(() => { port = null; setTimeout(connect, 1000); });
  };
  connect();
  window.addEventListener("message", (ev) => {
    if (ev.source !== window) return;
    const m = ev.data; if (!m || m.ns !== "amethystus" || m.from !== "page") return;
    try { port && port.postMessage(m); } catch {}
  });
}
