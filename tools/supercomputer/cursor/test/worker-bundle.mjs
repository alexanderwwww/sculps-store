// Bundles the REAL daytrader worker for the local simulations (Miniflare), the way wrangler does with its rules
// (html and banner.js as text, *.zip as bytes). `ext` swaps in the extension release the worker serves at /x/ext/ (the
// simulations publish 857 -> 858 here); default = a release equal to `build`, so no update is offered.
import { build } from "esbuild";
import { readFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const DT = join(dirname(fileURLToPath(import.meta.url)), "../../../daytrader");
export async function workerBundle({ build: b = "857", ext = null } = {}) {
  const extJson = ext ? ext.json : { build: b, zip: "none.zip", sha256: "", size: 0 };
  const extZip = ext ? readFileSync(ext.zip) : Buffer.alloc(0);
  const plugin = { name: "x-release", setup(B) {
    B.onResolve({ filter: /x\/ext\.(json|zip)$/ }, (a) => ({ path: a.path, namespace: "xrel" }));
    B.onLoad({ filter: /.*/, namespace: "xrel" }, (a) => (a.path.endsWith(".json") ? { contents: JSON.stringify(extJson), loader: "json" } : { contents: extZip, loader: "binary" }));
    B.onLoad({ filter: /banner\.js$/ }, (a) => ({ contents: readFileSync(a.path, "utf8"), loader: "text" }));
  } };
  const r = await build({ entryPoints: [join(DT, "src/worker.mjs")], bundle: true, write: false, format: "esm", loader: { ".html": "text" }, plugins: [plugin], logLevel: "error" });
  return r.outputFiles[0].text;
}
export const DO = { STORE: { className: "Store", useSQLite: true }, LINE: { className: "Line", useSQLite: true } };
