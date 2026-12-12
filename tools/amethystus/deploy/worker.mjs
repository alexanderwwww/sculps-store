import HOSTS from "./hosts.json";
const allow = new Set(HOSTS);
export default {
  async fetch(req, env) {
    const u = new URL(req.url);
    if (u.pathname === "/" ) return Response.redirect(u.origin + "/amethystus/", 302);
    if (u.pathname === "/relay/health") return Response.json({ ok: true, engine: false, hosts: [...allow] });
    if (u.pathname === "/relay") {
      let t; try { t = new URL(u.searchParams.get("url")); } catch { return new Response("bad url", { status: 400 }); }
      if (t.protocol !== "https:" || !allow.has(t.host)) return new Response("host not relayed", { status: 403 });
      const r = await fetch(t, { headers: { "user-agent": "Mozilla/5.0 (office relay)" } });
      return new Response(r.body, { status: r.status, headers: { "content-type": r.headers.get("content-type") || "text/plain" } });
    }
    if (u.pathname === "/cursor-map.json") { const r = await env.ASSETS.fetch(req); return new Response(r.body, { status: r.status, headers: { "content-type": "application/json", "access-control-allow-origin": "*", "cache-control": "no-store" } }); }
    return env.ASSETS.fetch(req);
  }
};
