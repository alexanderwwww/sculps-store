/* Sandboxed lens page: waits for the shell's init, swaps in the published engine if its build differs from the bundled one (either
   direction: the published build is the truth), then mounts it. The engine bundle = core.js + path.js + setups.js + lens.js. */
(() => {
  let seq = 0, api = null; const waits = new Map(), queue = [];
  const rpc = (method, args) => new Promise((res, rej) => { const id = ++seq; waits.set(id, { res, rej }); parent.postMessage({ lens: true, type: "rpc", id, method, args }, "*"); });
  window.addEventListener("message", e => {
    const d = e.data; if (e.source !== parent || !d || !d.lens) return;
    if (d.type === "rpc-reply") { const w = waits.get(d.id); if (w) { waits.delete(d.id); d.ok ? w.res(d.v) : w.rej(new Error(d.e)); } return; }
    if (d.type === "init") {
      const bundled = { Lens: window.Lens, ChartRead: window.ChartRead, LensPath: window.LensPath, LensSetups: window.LensSetups };
      if (d.engine && d.engine.code && d.engine.build !== bundled.Lens.LENS_BUILD) {
        try { (0, eval)(d.engine.code); if (!window.Lens || typeof window.Lens.mount !== "function" || window.Lens.LENS_BUILD !== d.engine.build) throw new Error("bad engine"); }
        catch (err) { console.warn("lens: published engine failed, using bundled", err); Object.assign(window, bundled); }
      }
      api = window.Lens.mount({ rpc, page: d.page, rect: d.rect, shell: d.shell, update: d.update, mem: d.mem, engineFrom: window.Lens === bundled.Lens ? "bundled" : "published" });
      while (queue.length) api.on(queue.shift());
      return;
    }
    if (api) api.on(d); else queue.push(d);
  });
  parent.postMessage({ lens: true, type: "ready" }, "*");
})();
