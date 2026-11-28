// Lets node tests import route modules: Vite asset imports (foo.css?url, ?raw, images)
// become a plain string module. Use: npx tsx --import ./scripts/test-assets-hook.mjs --test <file>
import { register } from "node:module";
register("data:text/javascript," + encodeURIComponent(`
export async function resolve(spec, ctx, next) {
  if (/\\.(css|png|jpe?g|svg|webp|woff2?)(\\?.*)?$/.test(spec) || /\\?(url|raw)$/.test(spec)) {
    return { url: "stub-asset:" + spec, shortCircuit: true };
  }
  return next(spec, ctx);
}
export async function load(url, ctx, next) {
  if (url.startsWith("stub-asset:")) return { format: "module", source: "export default " + JSON.stringify(url.slice(11)) + ";", shortCircuit: true };
  return next(url, ctx);
}`));
