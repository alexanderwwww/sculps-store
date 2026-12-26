// ma-gate — the code lock in front of mysteriousarchive.com. See wrangler.jsonc for what it is and how to remove it.
import { checkout, ownerLink } from "./checkout.js";

// Paths that always go straight to the shop: the owner's tools, payment webhooks, Apple Pay's domain check, files.
const PASS = [
  /^\/archive\/api\//,
  /^\/archive\/admin(\/|$)/,
  /^\/archive\/owner(\/|$)/,
  /^\/ma-admin-sw\.js$/,
  /^\/media\//,
  /^\/assets\//,
  /^\/webhooks\//,
  /^\/\.well-known\//,
  /^\/archive-logo-script\.png$/,
];
// Branded payment links (Alex, 11 Dec 2026: "give the link a custom link"). Open to everyone, lock or no lock:
// each path sends the buyer straight to the processor's checkout. Add a line per piece; remove it once the piece sells.
// A string sends the buyer to that address. An object opens our own Square checkout page (Alex, 12 Dec 2026: "create a
// custom checkout with Square"): item, price and notes are read live from the Square payment link named in `link`, and
// `fallback` is where the buyer goes if Square cannot be reached.
const PAY = {
  "/pay/cocktail-ring": { link: "FZMMPUXQXXG465AG", fallback: "https://square.link/u/WxwGOC99" }, // Cocktail Ring 22K Gold, $2,000 partial payment (note "Partial payment")
};
const COOKIE = "ma_gate";
const YEAR = 60 * 60 * 24 * 365;

async function tokenFor(code) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("ma-gate:" + code));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function readCookie(request, name) {
  for (const part of (request.headers.get("Cookie") || "").split(/;\s*/)) {
    const i = part.indexOf("=");
    if (i > 0 && part.slice(0, i) === name) return part.slice(i + 1);
  }
  return null;
}

// Hand the request to the shop exactly as it came. On any other hostname (the workers.dev test address) the shop is
// asked for the same path on the real domain, so it serves the same store.
function forward(request, env) {
  const url = new URL(request.url);
  if (url.hostname === env.GATE_HOST) return env.SHOP.fetch(request);
  url.protocol = "https:";
  url.hostname = env.GATE_HOST;
  url.port = "";
  return env.SHOP.fetch(new Request(url.toString(), request));
}

function safeNext(value) {
  const next = String(value || "");
  return next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\") ? next : "/archive";
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function lockPage({ next, error, status }) {
  const html = `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Mysterious Archive</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; background: #0b0b0c; color: #f2f0eb; }
  body { display: flex; align-items: center; justify-content: center; padding: 24px;
         font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; }
  main { width: 100%; max-width: 360px; text-align: center; }
  h1 { font-family: "Times New Roman", Times, serif; font-weight: 400; font-size: 30px; letter-spacing: 0.18em;
       text-transform: uppercase; margin: 0 0 10px; line-height: 1.25; }
  p { margin: 0 0 32px; color: #a7a39b; font-size: 13px; letter-spacing: 0.22em; text-transform: uppercase; }
  input { width: 100%; height: 52px; border: 1px solid #3a3936; background: #121213; color: #f2f0eb; border-radius: 0;
          font-size: 20px; letter-spacing: 0.35em; text-align: center; outline: none; -webkit-appearance: none; }
  input:focus { border-color: #f2f0eb; }
  input::placeholder { letter-spacing: 0.22em; font-size: 13px; text-transform: uppercase; color: #6f6b64; }
  button { width: 100%; height: 52px; margin-top: 12px; border: 0; background: #f2f0eb; color: #0b0b0c; border-radius: 0;
           font-size: 13px; letter-spacing: 0.3em; text-transform: uppercase; cursor: pointer; }
  .err { color: #e07a6e; font-size: 13px; margin: 14px 0 0; letter-spacing: 0.04em; text-transform: none; }
</style>
</head><body><main>
  <h1>Mysterious Archive</h1>
  <p>Private access</p>
  <form method="post" action="/__gate" autocomplete="off">
    <input name="code" inputmode="numeric" autocomplete="one-time-code" placeholder="Access code" aria-label="Access code" autofocus required>
    <input type="hidden" name="next" value="${escapeHtml(next)}">
    <button type="submit">Enter</button>
    ${error ? '<p class="err">That code is not valid.</p>' : ""}
  </form>
</main></body></html>`;
  return new Response(html, {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Robots-Tag": "noindex, nofollow",
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const local = url.hostname === "localhost" || url.hostname === "127.0.0.1";
    if (url.protocol === "http:" && !local) {
      url.protocol = "https:";
      return new Response(null, { status: 301, headers: { Location: url.toString() } });
    }

    if (url.pathname === "/__owner/square-link") return ownerLink(request, env);
    const pay = PAY[url.pathname.replace(/\/+$/, "").toLowerCase()];
    if (typeof pay === "string") return new Response(null, { status: 302, headers: { Location: pay, "Cache-Control": "no-store" } });
    if (pay) return checkout(request, env, pay);

    if (PASS.some((re) => re.test(url.pathname))) return forward(request, env);
    // Lock switch (Alex, 18 Dec 2026: "Unlock the site", for the Krepling review): GATE_OPEN "1" = everyone goes straight to the shop.
    if (env.GATE_OPEN === "1") { if (url.pathname === "/__gate") return new Response(null, { status: 303, headers: { Location: "/archive" } }); return forward(request, env); }

    const want = await tokenFor(env.GATE_CODE);

    if (url.pathname === "/__gate") {
      if (request.method !== "POST") return lockPage({ next: "/archive", error: false, status: 200 });
      const form = await request.formData().catch(() => null);
      const code = String((form && form.get("code")) || "").replace(/\s+/g, "");
      const next = safeNext(form && form.get("next"));
      if (code && (await tokenFor(code)) === want) {
        return new Response(null, {
          status: 303,
          headers: {
            Location: next,
            "Set-Cookie": `${COOKIE}=${want}; Path=/; Max-Age=${YEAR}; HttpOnly; Secure; SameSite=Lax`,
            "Cache-Control": "no-store",
          },
        });
      }
      return lockPage({ next, error: true, status: 401 });
    }

    if (readCookie(request, COOKIE) === want) return forward(request, env);

    return lockPage({ next: safeNext(url.pathname + url.search), error: false, status: 200 });
  },
};
