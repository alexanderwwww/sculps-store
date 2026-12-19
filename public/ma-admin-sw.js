/**
 * MA Admin service worker (Mysterious Archive chats on the Home Screen).
 *
 * One job: turn a push from the Worker into the notification on Alex's phone,
 * and open the chats when he taps it. No caching, so the app is always the
 * newest version.
 */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

/** One line to the shop per push, so "nothing arrived" can be answered from the log (client_events, kind push:ma-*). */
function say(kind, detail) {
  try {
    return fetch("/push/log", {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ kind: kind, detail: String(detail || "").slice(0, 400) }),
    }).catch(function () {});
  } catch (error) {
    return Promise.resolve();
  }
}

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (_) {
    data = { title: "MA Admin", body: event.data ? event.data.text() : "" };
  }
  const title = data.title || "MA Admin";
  event.waitUntil(
    self.registration
      .showNotification(title, {
        body: data.body || "",
        icon: "/archive-app-192.png",
        badge: "/archive-app-192.png",
        tag: data.tag || "ma-admin",
        renotify: true,
        data: { url: data.url || "" },
      })
      .then(() => say("ma-shown", title + " | permission=" + (self.Notification ? Notification.permission : "none")))
      .then(() => self.clients.matchAll({ type: "window", includeUncontrolled: true }))
      .then((windows) => {
        windows.forEach((client) => {
          try {
            client.postMessage({ type: "ma-admin:push" });
          } catch (_) {}
        });
      })
      .catch((error) => say("ma-failed", (error && error.message) || String(error))),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((windows) => {
      for (const client of windows) {
        if (client.url.includes("/archive/admin/") && "focus" in client) {
          if (url && "navigate" in client) client.navigate(url).catch(() => {});
          return client.focus();
        }
      }
      return url ? self.clients.openWindow(url) : undefined;
    }),
  );
});
