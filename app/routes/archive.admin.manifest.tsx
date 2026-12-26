/**
 * The MA Admin web app manifest. Served only with the right key, because its
 * start address carries that key: the Home-Screen icon opens the chats directly.
 */
import type { Route } from "./+types/archive.admin.manifest";
import { ADMIN_KEY, adminKeyOk } from "~/lib/ma-chat.server";

export async function loader({ request }: Route.LoaderArgs) {
  const url = new URL(request.url);
  if (!adminKeyOk(url.searchParams.get("k"))) return new Response("Not found", { status: 404 });
  const store = url.searchParams.has("store") ? `&store=${encodeURIComponent(url.searchParams.get("store")!)}` : "";
  const manifest = {
    id: "/archive/admin/",
    name: "MA Admin",
    short_name: "MA Admin",
    description: "Chats from Mysterious Archive.",
    start_url: `/archive/admin/chats?k=${ADMIN_KEY}${store}`,
    scope: "/archive/admin/",
    display: "standalone",
    orientation: "portrait",
    background_color: "#ffffff",
    theme_color: "#000000",
    icons: [
      { src: "/archive-app-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/archive-app-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/archive-app-180.png", sizes: "180x180", type: "image/png" },
    ],
  };
  return new Response(JSON.stringify(manifest), { headers: { "content-type": "application/manifest+json", "cache-control": "no-store", "x-robots-tag": "noindex" } });
}
