/**
 * Mysterious Archive: sign-in, offers and messages. One POST endpoint, one
 * operation per request, JSON out for the page and a redirect for plain forms.
 */
import type { Route } from "./+types/archive.api";
import { resolveStore } from "~/lib/store.server";
import {
  MA_SLUG,
  acceptCounter,
  addMessage,
  declineCounter,
  clearOwnerCookie,
  clearSessionCookie,
  acceptOffer,
  counterOffer,
  rejectOffer,
  sendTestMail,
  stripeReadiness,
  endOwner,
  ownerCookie,
  ownerSignIn,
  readOwner,
  createOffer,
  endSession,
  normEmail,
  readSession,
  redeemOffer,
  requestCode,
  sameOrigin,
  sessionCookie,
  setTyping,
  startChat,
  verifyCode,
  withdrawOffer,
} from "~/lib/ma-offers.server";

function json(body: unknown, init: { status?: number; cookies?: string[] } = {}): Response {
  const headers = new Headers({ "content-type": "application/json", "cache-control": "no-store" });
  for (const c of init.cookies ?? []) headers.append("Set-Cookie", c);
  return new Response(JSON.stringify(body), { status: init.status ?? 200, headers });
}

export async function loader() {
  return new Response("Not found", { status: 404 });
}

export async function action({ request, context, params }: Route.ActionArgs) {
  const url = new URL(request.url);
  const store = await resolveStore(context.db, context.hostname, url);
  if (!store || store.slug !== MA_SLUG) return json({ ok: false, reason: "Not found." }, { status: 404 });
  if (request.method !== "POST" || !sameOrigin(request)) return json({ ok: false, reason: "Not allowed." }, { status: 403 });
  const env = context.cloudflare.env as Env;
  const form = await request.formData();
  const text = (k: string) => String(form.get(k) ?? "");
  const origin = url.origin;

  switch (params.op) {
    case "code": {
      const email = normEmail(text("email"));
      if (!email) return json({ ok: false, reason: "Enter a valid email." }, { status: 400 });
      const sent = await requestCode(context.db, env, store, email);
      return json(sent, { status: sent.ok ? 200 : 429 });
    }
    case "verify": {
      const email = normEmail(text("email"));
      if (!email) return json({ ok: false, reason: "Enter a valid email." }, { status: 400 });
      const token = await verifyCode(context.db, store, email, text("code"));
      if (!token) return json({ ok: false, reason: "That code is not right or has expired." }, { status: 401 });
      return json({ ok: true, email }, { cookies: [sessionCookie(token, url)] });
    }
    case "signout": {
      await endSession(context.db, store.id, request);
      return json({ ok: true }, { cookies: [clearSessionCookie(url)] });
    }
    case "subscribe": {
      const { subscribeLead } = await import("~/lib/ma-popup.server");
      const { readVisitorSession, geoFromContext } = await import("~/lib/visitor.server");
      const res = await subscribeLead(context.db, store, {
        email: text("email"),
        phone: text("phone"),
        sessionId: readVisitorSession(request),
        geo: geoFromContext(context, request),
      });
      return json(res, { status: res.ok ? 200 : 400 });
    }
    case "bf-claim": {
      const { claimBlackFriday } = await import("~/lib/ma-popup.server");
      const { readVisitorSession, geoFromContext } = await import("~/lib/visitor.server");
      const res = await claimBlackFriday(context.db, store, {
        offer: text("offer"),
        email: text("email"),
        phone: text("phone"),
        sessionId: readVisitorSession(request),
        geo: geoFromContext(context, request),
      });
      return json(res, { status: res.ok ? 200 : 400 });
    }
  }

  // On-page chat from the "Make an offer" panel (4 Dec 2026): message first, then the phone to text back. No account.
  if (params.op === "chat-send" || params.op === "chat-more") {
    const chat = await import("~/lib/ma-chat.server");
    const res =
      params.op === "chat-send"
        ? await chat.createChat(context.db, env, context.cloudflare.ctx, store, { variantId: text("variantId"), message: text("message"), phone: text("phone"), country: text("country"), pageUrl: text("pageUrl"), trap: text("company") }, request)
        : await chat.addChatMessage(context.db, env, context.cloudflare.ctx, store, { id: text("id"), token: text("token"), message: text("message") }, request);
    return json(res, { status: res.ok ? 200 : 400 });
  }

  // MA Admin (the Home-Screen app at /archive/admin/chats): opened by the long key in its address, no sign-in (AGENTS rule 34).
  // A wrong key answers exactly like an unknown op.
  if (params.op.startsWith("admin-")) {
    const chat = await import("~/lib/ma-chat.server");
    if (!chat.adminKeyOk(text("k"))) return json({ ok: false, reason: "Unknown request." }, { status: 404 });
    switch (params.op) {
      case "admin-list":
        return json({ ok: true, chats: await chat.listChats(context.db, store.id), devices: await chat.pushSubscriptionCount(context.db, store.id) });
      case "admin-replied": {
        const ok = await chat.setChatReplied(context.db, store.id, text("id"), text("replied") !== "0");
        return json({ ok }, { status: ok ? 200 : 400 });
      }
      case "admin-subscribe": {
        let sub: unknown = null;
        try { sub = JSON.parse(text("subscription")); } catch { /* refused below */ }
        const res = await chat.savePushSubscription(context.db, store.id, (sub ?? {}) as Parameters<typeof chat.savePushSubscription>[2], text("label"));
        return json(res, { status: res.ok ? 200 : 400 });
      }
      case "admin-stripepi": {
        // Read-only evidence lookup for one payment (GET calls to Stripe only; nothing is charged or changed).
        const offers = await import("~/lib/ma-offers.server");
        return json(await offers.paymentIntentEvidence(context.db, env, store.id, text("pi")));
      }
      case "admin-unsubscribe":
        await chat.removePushSubscription(context.db, store.id, text("endpoint"));
        return json({ ok: true });
      case "admin-testpush": {
        const statuses = await chat.pushChat(context.db, env, store.id, { title: "MA Admin", body: "Notifications are on.", url: chat.adminChatsPath(url.searchParams.has("store") ? `store=${store.slug}` : ""), tag: "ma-admin-test" });
        const ok = statuses.some((s) => s >= 200 && s < 300);
        return json({ ok, statuses, reason: ok ? undefined : statuses.length ? "The phone's notification service refused it. Tap Enable notifications again." : "No device has notifications on yet." });
      }
      default:
        return json({ ok: false, reason: "Unknown request." }, { status: 404 });
    }
  }

  // Owner tool op (Alex 26 Nov: "only the Stripe link"): makes a one-off Stripe Payment Link for a piece. Not reachable without
  // the OPS_TOKEN worker secret (unknown token -> 404, same as an unknown op).
  if (params.op === "ops-paylink") {
    const want = (env as unknown as { OPS_TOKEN?: string }).OPS_TOKEN ?? "";
    if (want.length < 32 || (request.headers.get("x-ops-token") ?? "") !== want) return json({ ok: false, reason: "Unknown request." }, { status: 404 });
    const { createPaymentLink, renameStripeProduct, setStripeBranding, paymentLinkStatus, createCheckoutLink } = await import("~/lib/ma-offers.server");
    const res = text("price")
      ? await createCheckoutLink(context.db, env, store.id, text("price"), text("methods"), origin)
      : text("status")
      ? await paymentLinkStatus(context.db, env, store.id, text("status"))
      : text("branding")
      ? await setStripeBranding(context.db, env, store.id, text("branding"), text("color"), form.get("icon"))
      : text("product")
      ? await renameStripeProduct(context.db, env, store.id, text("product"), text("name"), text("image"))
      : await createPaymentLink(context.db, env, store.id, text("name"), Math.round(Number(text("amount")) * 100), text("image"), text("methods"));
    return json(res, { status: res.ok ? 200 : 400 });
  }

  if (params.op === "owner-signin") {
    const res = await ownerSignIn(context.db, env, store, text("code"), request);
    if (!res.ok) return json(res, { status: 401 });
    return json({ ok: true }, { cookies: [ownerCookie(res.token, url)] });
  }
  if (params.op.startsWith("owner-")) {
    if (!(await readOwner(context.db, store.id, request))) return json({ ok: false, reason: "Owner sign-in needed.", signIn: true }, { status: 401 });
    const offerId = text("offerId");
    switch (params.op) {
      case "owner-signout":
        await endOwner(context.db, store.id, request);
        return json({ ok: true }, { cookies: [clearOwnerCookie(url)] });
      case "owner-stripecheck": {
        const res = await stripeReadiness(context.db, env, store.id);
        return json(res, { status: 200 });
      }
      case "owner-mailtest": {
        const res = await sendTestMail(env, "getsculps@gmail.com");
        return json(res, { status: res.ok ? 200 : 500 });
      }
      case "owner-reply": {
        const res = await addMessage(context.db, env, store, offerId, "owner", text("body"), origin);
        return json(res, { status: res.ok ? 200 : 400 });
      }
      case "owner-accept": {
        const res = await acceptOffer(context.db, env, store, offerId, null, origin);
        return json(res, { status: res.ok ? 200 : 400 });
      }
      case "owner-counter": {
        const cents = Math.round(Number(text("amount").replace(/[$,\s]/g, "")) * 100);
        const res = await counterOffer(context.db, env, store, offerId, cents, origin);
        return json(res, { status: res.ok ? 200 : 400 });
      }
      case "owner-reject": {
        const res = await rejectOffer(context.db, env, store, offerId, origin);
        return json(res, { status: res.ok ? 200 : 400 });
      }
      default:
        return json({ ok: false, reason: "Unknown request." }, { status: 404 });
    }
  }

  const session = await readSession(context.db, store.id, request);
  if (!session) return json({ ok: false, reason: "Sign in first.", signIn: true }, { status: 401 });

  switch (params.op) {
    case "offer": {
      const dollars = Number(text("amount").replace(/[$,\s]/g, ""));
      const cents = Math.round(dollars * 100);
      const res = await createOffer(context.db, env, store, session.email, text("variantId"), cents, text("note"), origin);
      return json(res, { status: res.ok ? 200 : 400 });
    }
    case "chat": {
      const res = await startChat(context.db, env, store, session.email, text("variantId"), text("note"), origin);
      return json(res, { status: res.ok ? 200 : 400 });
    }
    case "message": {
      const { getThread } = await import("~/lib/ma-offers.server");
      const thread = await getThread(context.db, store, text("offerId"), { email: session.email });
      if (!thread) return json({ ok: false, reason: "Conversation not found." }, { status: 404 });
      const res = await addMessage(context.db, env, store, thread.offer.id, "customer", text("body"), origin);
      return json(res, { status: res.ok ? 200 : 400 });
    }
    case "counter-accept": {
      const res = await acceptCounter(context.db, env, store, text("offerId"), session.email, origin);
      return json(res, { status: res.ok ? 200 : 400 });
    }
    case "counter-decline": {
      const ok = await declineCounter(context.db, env, store, text("offerId"), session.email, origin);
      return json({ ok }, { status: ok ? 200 : 400 });
    }
    case "typing": {
      await setTyping(context.db, store, text("offerId"), session.email);
      return json({ ok: true });
    }
    case "withdraw": {
      const ok = await withdrawOffer(context.db, store, text("offerId"), session.email);
      return json({ ok }, { status: ok ? 200 : 400 });
    }
    case "redeem": {
      const res = await redeemOffer(context.db, store, request, text("offerId"), session.email);
      if (!res.ok) return json(res, { status: 400 });
      return json({ ok: true, to: "/checkout" }, { cookies: [res.cookie] });
    }
    default:
      return json({ ok: false, reason: "Unknown request." }, { status: 404 });
  }
}
