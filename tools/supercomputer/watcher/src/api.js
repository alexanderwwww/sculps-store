// Query parsing for the read endpoints, kept out of the Durable Object so it can be tested in Node.
export const ALLOWED_OVERRIDE = ["sources", "watcher", "thresholds", "scoring", "sizing", "xrpl", "ethereum"];
const int = (v) => (v == null || v === "" || !Number.isFinite(+v) ? null : Math.trunc(+v));

export function parseQuery(sp) {
  const g = (k) => sp.get(k);
  let since = int(g("since"));
  if (since != null && since < 1e11) since *= 1000; // seconds given: take them as seconds
  return {
    since, after: int(g("after")), limit: Math.min(1000, Math.max(1, int(g("limit")) ?? 200)),
    asset: g("asset") || null, source: g("source") || null, wallet: g("wallet") ? (g("wallet").startsWith("0x") ? g("wallet").toLowerCase() : g("wallet")) : null,
    wait: Math.min(30, Math.max(0, int(g("wait")) ?? 0)), h: int(g("h")) ?? 900, sort: g("sort") || "score", feed: g("feed") || null,
  };
}
