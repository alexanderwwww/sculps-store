/* Sandboxed panel: waits for the shell's init, swaps in a newer published engine if there is one, then mounts it. */
(() => {
  let seq = 0; const waits = new Map();
  const rpc = (method, args) => new Promise((res, rej) => { const id = ++seq; waits.set(id, { res, rej }); parent.postMessage({ chartread: true, type: "rpc", id, method, args }, "*"); });
  window.addEventListener("message", e => {
    const d = e.data; if (e.source !== parent || !d || !d.chartread) return;
    if (d.type === "rpc-reply") { const w = waits.get(d.id); if (w) { waits.delete(d.id); d.ok ? w.res(d.v) : w.rej(new Error(d.e)); } return; }
    if (d.type === "init") {
      const bundled = window.ChartRead;
      if (d.engine && d.engine.code && d.engine.build > bundled.ENGINE_BUILD) {
        try { (0, eval)(d.engine.code); if (!window.ChartRead || typeof window.ChartRead.mount !== "function") throw new Error("bad engine"); }
        catch (err) { console.warn("chartread: published engine failed, using bundled", err); window.ChartRead = bundled; }
      }
      window.ChartRead.mount({ rpc, page: d.page, sel: d.sel, shot: d.shot, full: d.full, shotAt: d.shotAt, shell: d.shell, update: d.update, mem: d.mem });
    }
  });
  parent.postMessage({ chartread: true, type: "ready" }, "*");
})();
