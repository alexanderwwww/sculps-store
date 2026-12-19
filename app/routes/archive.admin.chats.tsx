/**
 * MA Admin: every chat started from the "Make an offer" panel, newest first.
 *
 * Opened by the long key in the address (tools/ma-admin/.keys.json), no
 * sign-in. Added to the iPhone Home Screen it is an app: its own manifest,
 * icon and service worker, and a push for every new chat once Alex taps
 * Enable notifications. Times are Athens time.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { data as withHeaders, useRevalidator } from "react-router";
import type { Route } from "./+types/archive.admin.chats";
import { resolveStore } from "~/lib/store.server";
import { MA_SLUG } from "~/lib/ma-offers.server";
import { ADMIN_KEY, adminKeyOk, listChats, pushSubscriptionCount } from "~/lib/ma-chat.server";

const BUILD = "1";

export const meta = ({ data }: Route.MetaArgs) => [
  { title: "MA Admin" },
  { name: "robots", content: "noindex,nofollow" },
  { name: "viewport", content: "width=device-width, initial-scale=1, viewport-fit=cover" },
  ...(data ? [{ tagName: "link", rel: "manifest", href: data.manifest }] : []),
  { tagName: "link", rel: "apple-touch-icon", href: "/archive-app-180.png" },
  { tagName: "link", rel: "icon", type: "image/png", href: "/archive-icon.png" },
  { name: "apple-mobile-web-app-capable", content: "yes" },
  { name: "mobile-web-app-capable", content: "yes" },
  { name: "apple-mobile-web-app-title", content: "MA Admin" },
  { name: "apple-mobile-web-app-status-bar-style", content: "default" },
  { name: "theme-color", content: "#ffffff" },
];

export function headers({ loaderHeaders }: { loaderHeaders: Headers }) {
  return loaderHeaders;
}

const athens = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/Athens", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false });

export async function loader({ request, context }: Route.LoaderArgs) {
  const url = new URL(request.url);
  const store = await resolveStore(context.db, context.hostname, url);
  if (!store || store.slug !== MA_SLUG || !adminKeyOk(url.searchParams.get("k"))) throw new Response("Not found", { status: 404 });
  const [rows, devices] = await Promise.all([listChats(context.db, store.id), pushSubscriptionCount(context.db, store.id)]);
  const local = url.searchParams.has("store") ? `&store=${MA_SLUG}` : "";
  const chats = rows.map((c) => ({
    id: c.id,
    title: c.productTitle.replace(/^Chrome Hearts\s*/i, ""),
    image: c.productImage,
    productUrl: `/archive/${c.productHandle}${local ? `?store=${MA_SLUG}` : ""}`,
    phone: c.phone,
    phoneDisplay: c.phoneDisplay || c.phone,
    country: c.phoneCountry,
    messages: c.messages.map((m) => m.body),
    when: athens.format(c.createdAt),
    replied: Boolean(c.repliedAt),
  }));
  const env = context.cloudflare.env as Env;
  return withHeaders(
    { chats, devices, vapid: env.VAPID_PUBLIC_KEY ?? "", key: ADMIN_KEY, api: local ? `?store=${MA_SLUG}` : "", manifest: `/archive/admin/manifest.webmanifest?k=${ADMIN_KEY}${local}` },
    { headers: { "Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer" } },
  );
}

const CSS = `
html,body{margin:0;background:#fff}
.maa{font-family:Arial,Helvetica,sans-serif;color:#171717;max-width:720px;margin:0 auto;padding:0 16px calc(32px + env(safe-area-inset-bottom));-webkit-text-size-adjust:100%}
.maa *{box-sizing:border-box}
.maa-top{position:sticky;top:0;z-index:5;background:rgba(255,255,255,.96);backdrop-filter:blur(8px);padding:calc(14px + env(safe-area-inset-top)) 0 12px;border-bottom:1px solid #ebebeb;display:flex;align-items:center;gap:12px}
.maa-top img{height:26px;width:auto;display:block}
.maa-top h1{font:600 17px Arial,Helvetica,sans-serif;margin:0;flex:1}
.maa-top h1 small{font-weight:400;color:#777;font-size:13px;margin-left:6px}
.maa-bell{border:1.5px solid #171717;background:#171717;color:#fff;border-radius:22px;min-height:40px;padding:0 16px;font:600 14px Arial,Helvetica,sans-serif;cursor:pointer;white-space:nowrap}
.maa-bell.on{background:#fff;color:#171717;border-color:#d9d9d6}
.maa-bell:disabled{opacity:.5}
.maa-note{margin:12px 0 0;padding:12px 14px;border-radius:12px;background:#f3f8ff;border:1px solid #a9cdf7;font-size:14px;line-height:1.45}
.maa-note.bad{background:#fff4f3;border-color:#f1b5b0}
.maa-empty{text-align:center;color:#777;padding:64px 0;font-size:15px}
.maa-list{list-style:none;margin:0;padding:0}
.maa-chat{padding:18px 0;border-bottom:1px solid #ebebeb;scroll-margin-top:90px}
.maa-chat.done{opacity:.55}
.maa-piece{display:flex;gap:12px;align-items:center;color:inherit;text-decoration:none}
.maa-piece img,.maa-piece i{width:52px;height:65px;object-fit:contain;border:1px solid #ebebeb;border-radius:4px;background:#fff;flex:none;display:block}
.maa-piece strong{font:600 15px/1.3 Arial,Helvetica,sans-serif;display:block}
.maa-piece span{font-size:12.5px;color:#777;display:block;margin-top:3px}
.maa-msgs{margin:12px 0 0;display:flex;flex-direction:column;gap:6px;align-items:flex-start}
.maa-msgs p{margin:0;background:#f3f3f1;border-radius:18px;border-bottom-left-radius:5px;padding:11px 14px;font-size:15px;line-height:1.42;white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%}
.maa-phone{display:block;margin:14px 0 10px;font:700 22px Arial,Helvetica,sans-serif;color:#171717;text-decoration:none;letter-spacing:.01em}
.maa-acts{display:flex;gap:8px;flex-wrap:wrap}
.maa-acts a,.maa-acts button{display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:0 16px;border-radius:21px;border:1.5px solid #171717;background:#fff;color:#171717;font:600 14px Arial,Helvetica,sans-serif;text-decoration:none;cursor:pointer}
.maa-acts a.pri{background:#171717;color:#fff}
.maa-acts button{margin-left:auto;border-color:#d9d9d6}
.maa-acts button.done{background:#e9f7ee;border-color:#9bd3ad;color:#14532d}
.maa-foot{text-align:center;color:#aaa;font-size:11px;padding:22px 0 0}
`;

function b64ToBytes(value: string): Uint8Array {
  const padded = value.replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(padded + "=".repeat((4 - (padded.length % 4)) % 4));
  return Uint8Array.from(raw, (ch) => ch.charCodeAt(0));
}

type Bell = "checking" | "off" | "on" | "unsupported" | "needs-home" | "blocked";

export default function AdminChats({ loaderData }: Route.ComponentProps) {
  const { chats, vapid, key, api, devices } = loaderData;
  const revalidator = useRevalidator();
  const [bell, setBell] = useState<Bell>("checking");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ text: string; bad?: boolean } | null>(null);
  const regRef = useRef<ServiceWorkerRegistration | null>(null);

  const post = useCallback(
    async (op: string, fields: Record<string, string>) => {
      try {
        const res = await fetch(`/archive/api/${op}${api}`, { method: "POST", body: new URLSearchParams({ k: key, ...fields }), headers: { "content-type": "application/x-www-form-urlencoded" } });
        return (await res.json()) as { ok: boolean; reason?: string };
      } catch {
        return { ok: false, reason: "No connection." };
      }
    },
    [api, key],
  );

  const label = () => (/iPhone/.test(navigator.userAgent) ? "iPhone" : /iPad/.test(navigator.userAgent) ? "iPad" : /Android/.test(navigator.userAgent) ? "Android" : /Mac/.test(navigator.userAgent) ? "Mac" : "Browser");

  // The service worker, and whether this device already has notifications on.
  useEffect(() => {
    let dead = false;
    (async () => {
      const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
      const standalone = window.matchMedia("(display-mode: standalone)").matches || (navigator as unknown as { standalone?: boolean }).standalone === true;
      if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
        if (!dead) setBell(ios && !standalone ? "needs-home" : "unsupported");
        return;
      }
      try {
        const reg = await navigator.serviceWorker.register("/ma-admin-sw.js", { scope: "/archive/admin/" });
        regRef.current = reg;
        const sub = await reg.pushManager.getSubscription();
        // A subscription only exists while notifications are allowed (the browser drops it otherwise).
        if (sub) {
          // Keep the server's copy in step with what the phone holds.
          await post("admin-subscribe", { subscription: JSON.stringify(sub), label: label() });
          if (!dead) setBell("on");
        } else if (!dead) setBell(Notification.permission === "denied" ? "blocked" : "off");
      } catch {
        if (!dead) setBell("unsupported");
      }
    })();
    return () => {
      dead = true;
    };
  }, [post]);

  // Fresh list every 20 seconds while open, at once when a push lands or the app comes back to the front.
  useEffect(() => {
    const refresh = () => document.visibilityState === "visible" && revalidator.state === "idle" && revalidator.revalidate();
    const timer = setInterval(refresh, 20_000);
    document.addEventListener("visibilitychange", refresh);
    const onMessage = (e: MessageEvent) => e.data?.type === "ma-admin:push" && revalidator.revalidate();
    navigator.serviceWorker?.addEventListener("message", onMessage);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
      navigator.serviceWorker?.removeEventListener("message", onMessage);
    };
  }, [revalidator]);

  // A tapped notification lands on its chat.
  useEffect(() => {
    if (location.hash.startsWith("#c-")) document.getElementById(location.hash.slice(1))?.scrollIntoView({ block: "start" });
  }, []);

  const enable = async () => {
    if (busy) return;
    setBusy(true);
    setNote(null);
    try {
      if (bell === "on") {
        const r = await post("admin-testpush", {});
        setNote(r.ok ? { text: "Test sent. It arrives in a few seconds." } : { text: r.reason ?? "The test did not go out.", bad: true });
        return;
      }
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setBell(permission === "denied" ? "blocked" : "off");
        setNote({ text: "Notifications are switched off for MA Admin. On the iPhone: Settings → Notifications → MA Admin → Allow Notifications, then tap the button again.", bad: true });
        return;
      }
      const reg = regRef.current ?? (await navigator.serviceWorker.ready);
      const sub = (await reg.pushManager.getSubscription()) ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToBytes(vapid) as BufferSource }));
      const r = await post("admin-subscribe", { subscription: JSON.stringify(sub), label: label() });
      if (!r.ok) {
        setNote({ text: r.reason ?? "This device could not be saved. Tap the button again.", bad: true });
        return;
      }
      setBell("on");
      // One line in the shop's log (client_events, push:ma-enabled): which device switched on, and with which push service.
      void fetch("/push/log", { method: "POST", body: new URLSearchParams({ kind: "ma-enabled", detail: `${label()} | ${new URL(sub.endpoint).host}` }) }).catch(() => {});
      setNote({ text: "Notifications are on. Every new chat rings this device." });
      revalidator.revalidate();
    } catch (error) {
      setNote({ text: `Notifications did not switch on: ${error instanceof Error ? error.message : "unknown reason"}. Tap the button again.`, bad: true });
    } finally {
      setBusy(false);
    }
  };

  const setReplied = async (id: string, replied: boolean) => {
    const r = await post("admin-replied", { id, replied: replied ? "1" : "0" });
    if (!r.ok) setNote({ text: "That did not save. Tap it again.", bad: true });
    revalidator.revalidate();
  };

  const open = chats.filter((c) => !c.replied).length;

  return (
    <div className="maa">
      <style dangerouslySetInnerHTML={{ __html: CSS }} />
      <div className="maa-top">
        <h1>MA Admin<small>{open ? `${open} to answer` : "all answered"}</small></h1>
        {bell !== "checking" && bell !== "unsupported" && bell !== "needs-home" && (
          <button type="button" className={`maa-bell${bell === "on" ? " on" : ""}`} onClick={enable} disabled={busy} data-bell={bell}>
            {bell === "on" ? "Notifications on · Test" : "Enable notifications"}
          </button>
        )}
      </div>
      {bell === "needs-home" && <p className="maa-note">To get a notification for every chat: tap Share, then Add to Home Screen, open MA Admin from the Home Screen and tap Enable notifications.</p>}
      {bell === "unsupported" && <p className="maa-note">This browser cannot show notifications. On the iPhone, add MA Admin to the Home Screen and open it from there.</p>}
      {note && <p className={`maa-note${note.bad ? " bad" : ""}`} role="status">{note.text}</p>}

      {chats.length === 0 ? (
        <p className="maa-empty">No chats yet. New ones appear here by themselves.</p>
      ) : (
        <ul className="maa-list">
          {chats.map((c) => (
            <li key={c.id} id={`c-${c.id}`} className={`maa-chat${c.replied ? " done" : ""}`}>
              <a className="maa-piece" href={c.productUrl} target="_blank" rel="noreferrer">
                {c.image ? <img src={c.image} alt="" /> : <i />}
                <div>
                  <strong>{c.title}</strong>
                  <span>{c.when} · Athens</span>
                </div>
              </a>
              <div className="maa-msgs">{c.messages.map((m, i) => <p key={i}>{m}</p>)}</div>
              <a className="maa-phone" href={`sms:${c.phone}`}>{c.phoneDisplay}</a>
              <div className="maa-acts">
                <a className="pri" href={`sms:${c.phone}`}>Text</a>
                <a href={`tel:${c.phone}`}>Call</a>
                <a href={`https://wa.me/${c.phone.replace(/\D/g, "")}`} target="_blank" rel="noreferrer">WhatsApp</a>
                <button type="button" className={c.replied ? "done" : ""} onClick={() => setReplied(c.id, !c.replied)}>{c.replied ? "Replied ✓" : "Mark as replied"}</button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="maa-foot">MA Admin · build {BUILD} · {devices} device{devices === 1 ? "" : "s"} with notifications</p>
    </div>
  );
}
