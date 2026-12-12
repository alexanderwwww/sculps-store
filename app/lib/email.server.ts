/**
 * Transactional email, through Resend.
 *
 * Every message wears the store's own brand — its logo, its colour, its
 * name — because an email that looks like a generic receipt from nobody is
 * the thing a customer reports as spam. The look is built once in `shell()`
 * and every message uses it.
 *
 * Sending never throws into a checkout. A failed email is recorded on the
 * order timeline and the order stands — losing the sale because the mail
 * server hiccuped would be the worse outcome.
 */
import type { DB } from "~/db/client";
import { recordOrderEvent } from "./admin.server";
import { mstReference } from "./order-ref";
import { formatMoney } from "./money";
import {
  ARCHIVE_REPLY,
  archiveAbandon,
  archivePreview,
  archiveOrderConfirmation,
  archiveRefund,
  archiveShippingNotice,
  isArchiveDomain,
  loadOrderPieces,
  loadPieces,
  pieceReference,
  type ArchivePiece,
  type Mail,
} from "./emails/archive";
import { reaperProduct, reaperHandles, type ReaperProductGuide } from "./emails/reaper-products";
import { reaperReceiptHtml } from "./emails/reaper-receipt";
import { reaperShippedEmail } from "./emails/reaper-flows";

export interface EmailLine {
  label: string;
  quantity: number;
  lineTotalCents: number;
  /** The picture on the variant that was bought, so the line shows that. */
  imageUrl?: string | null;
  /** Product title and variant, kept apart for stores whose template shows both (Mysterious Archive). */
  title?: string | null;
  variantId?: string | null;
  variantLabel?: string | null;
}

/**
 * The store's own look, carried on every message. All optional: a store with
 * no logo and no colours still gets a clean, branded-by-name email rather
 * than a broken image.
 */
export interface BrandFields {
  domain?: string | null;
  logoUrl?: string | null;
  brandColor?: string | null;
  accentColor?: string | null;
  /**
   * The product, large, at the top of the message.
   *
   * Nobody knows this shop's logo and nobody opens an email to look at one.
   * They open it to see the thing they nearly bought. So the picture leads
   * and the wordmark sits at the bottom where a signature belongs.
   */
  heroImageUrl?: string | null;
  /** Marketing-type mail only (recovery): one-tap unsubscribe and the sender's postal address. */
  unsubscribeUrl?: string | null;
  postalAddress?: string | null;
}

export interface OrderEmailInput extends BrandFields {
  to: string;
  customerName: string;
  storeName: string;
  fromAddress: string | null;
  replyTo: string | null;
  orderNumber: number;
  currency: string;
  lines: EmailLine[];
  subtotalCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
  /** the code used, and what it took off — so the receipt adds up */
  discountCode?: string | null;
  discountCents?: number;
  /**
   * The customer's own town, written under the tracking line: "on its way to
   * Oviedo, FL". The animation is one file for everyone; this is the part
   * that is theirs, and it costs a string rather than a render per order.
   */
  shipCity?: string | null;
  shipRegion?: string | null;
  /** "GB084107" — the reference the customer quotes, not the row number. */
  reference?: string | null;
  /** Black Reaper's receipt: which product it is (for the picture, the box and the setup steps) and who it ships to. */
  productHandle?: string | null;
  shipName?: string;
  shipLines?: string[];
  /** The first confirmation never reached them: the email says so. */
  late?: boolean;
  /** The standing thank-you code, in dollars. */
  giftCode?: string | null;
  giftLabel?: string | null;
}

/**
 * The reference a customer sees.
 *
 * Deliberately not the order number: sequential numbering tells anyone who
 * looks that they are the fourth person to ever buy. Two letters for the
 * store and six random digits reads like a real system and gives nothing
 * away. Uniqueness does not matter — the row id is the key, this is a label.
 */
export function orderReference(storeLabel: string, orderNumber: number): string {
  /* Mysterious Archive (Alex, 2026-11-01): references look like MST47832, not 1001. Three letters, five digits.
     The digits are a permutation of 00000-99999 (multiply by an odd number that shares no factor with 10, add an offset,
     mod 100000), so two orders can never share a reference, and orderNumberFromReference() can turn one back into the
     order for the admin search. */
  if (/mysterious/i.test(storeLabel)) return mstReference(orderNumber);
  /* Initials of the words in the shop's name, so Black Reaper is BR. The
     slug used to be split on hyphens alone, which turned a one-word slug
     like "reaper" into R and then padded it to RX. */
  const prefix = storeLabel
    .split(/[\s_-]+/)
    .map((part) => part[0] ?? "")
    .join("")
    .toUpperCase()
    .replace(/[^A-Z]/g, "")
    .slice(0, 2)
    .padEnd(2, "X");
  // Seeded off the order number so the same order always shows the same
  // reference, on the receipt, in the admin, and on a second send.
  let h = orderNumber * 2654435761;
  h = (h ^ (h >>> 15)) >>> 0;
  return `${prefix}${String(h % 1_000_000).padStart(6, "0")}`;
}

export function emailReady(env: Env): boolean {
  return Boolean(env.RESEND_API_KEY) || Boolean((env as unknown as { EMAIL?: unknown }).EMAIL);
}

/** Domains whose mail goes out through Cloudflare Email Service (the `EMAIL` binding) instead of Resend. */
const CLOUDFLARE_SENDING_DOMAINS = ["mysteriousarchive.com"];

function parseFrom(from: string): { email: string; name?: string } {
  const m = /^\s*(?:"?([^"<]*?)"?\s*)?<([^>]+)>\s*$/.exec(from);
  return m ? { email: m[2].trim(), ...(m[1]?.trim() ? { name: m[1].trim() } : {}) } : { email: from.trim() };
}

async function send(
  env: Env,
  message: { from: string; to: string; replyTo?: string | null; subject: string; html: string; text: string; headers?: Record<string, string> },
): Promise<{ ok: true; id: string } | { ok: false; reason: string }> {
  // Mysterious Archive mail leaves from its own domain through Cloudflare Email Service.
  const sender = parseFrom(message.from);
  const binding = (env as unknown as { EMAIL?: { send(m: unknown): Promise<{ messageId?: string }> } }).EMAIL;
  if (binding && CLOUDFLARE_SENDING_DOMAINS.includes(sender.email.split("@")[1]?.toLowerCase() ?? "")) {
    try {
      const sent = await binding.send({
        from: sender,
        to: message.to,
        subject: message.subject,
        html: message.html,
        text: message.text,
        ...(message.replyTo ? { replyTo: message.replyTo } : {}),
        ...(message.headers && Object.keys(message.headers).length ? { headers: message.headers } : {}),
      });
      return { ok: true, id: sent?.messageId ?? "" };
    } catch (error) {
      const e = error as { code?: string; message?: string };
      return { ok: false, reason: `${e.code ?? "email"}: ${e.message ?? "send failed"}` };
    }
  }

  if (!env.RESEND_API_KEY) {
    return { ok: false, reason: "No Resend API key is set on the Worker." };
  }

  try {
    // RESEND_API_URL exists only so a local test can answer for Resend; it is never set on the live Worker.
    const response = await fetch((env as unknown as { RESEND_API_URL?: string }).RESEND_API_URL || "https://api.resend.com/emails", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.RESEND_API_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        from: message.from,
        to: [message.to],
        ...(message.replyTo ? { reply_to: message.replyTo } : {}),
        subject: message.subject,
        html: message.html,
        text: message.text,
        ...(message.headers ? { headers: message.headers } : {}),
      }),
    });

    const payload = (await response.json()) as any;
    if (!response.ok) {
      return { ok: false, reason: payload?.message ?? `Resend refused it (${response.status}).` };
    }
    return { ok: true, id: payload.id };
  } catch (error) {
    return { ok: false, reason: error instanceof Error ? error.message : "Unknown error." };
  }
}

/** The raw sender, for templates built elsewhere (emails/reaper-flows.ts). */
export const sendEmail = send;

/** Crude text fallback from an HTML body — tags out, entities decoded, blank lines trimmed. */
function htmlToText(html: string): string {
  return html
    .replace(/<style[\s\S]*?<\/style>/gi, "")
    .replace(/<head[\s\S]*?<\/head>/gi, "")
    .replace(/<(br|\/p|\/div|\/h[1-6]|\/tr)>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&#39;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/\n{3,}/g, "\n\n")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

/** The unsubscribe + postal footer bolted onto a full-document marketing email. Confident, never apologetic. */
function campaignFooter(unsubscribeUrl: string, postalAddress?: string | null): string {
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:20px 16px 30px;font-family:-apple-system,Helvetica,Arial,sans-serif">
<div style="font-size:12px;line-height:1.7;color:#9a948a">You are on the Mysterious Archive list. <a href="${esc(unsubscribeUrl)}" style="color:#9a948a;text-decoration:underline">Unsubscribe</a>${postalAddress ? `<br>${esc(postalAddress)}` : ""}</div>
</td></tr></table>`;
}

export interface CampaignEmailInput {
  storeName: string;
  domain: string | null;
  logoUrl?: string | null;
  brandColor?: string | null;
  accentColor?: string | null;
  from: string;
  replyTo?: string | null;
  to: string;
  subject: string;
  /** a full HTML document or a body fragment — both are handled */
  html: string;
  /** marketing sends carry the one-click unsubscribe header, link and postal address */
  marketing: boolean;
  unsubscribeUrl?: string | null;
  postalAddress?: string | null;
}

/**
 * A marketing / campaign email, sent through the same `send()` path as every
 * other message (so Mysterious Archive leaves from its own domain through the
 * Cloudflare EMAIL binding). A full HTML document is sent as written (with the
 * unsubscribe footer injected before `</body>` for marketing sends); a plain
 * fragment is wrapped in the store's branded shell, which renders the footer
 * itself.
 */
export async function sendCampaignEmail(
  env: Env,
  input: CampaignEmailInput,
): Promise<{ ok: true; id: string } | { ok: false; reason: string }> {
  const isFullDoc = /<!doctype|<html[\s>]/i.test(input.html);
  const brand = brandOf({
    storeName: input.storeName,
    domain: input.domain,
    logoUrl: input.logoUrl ?? null,
    brandColor: input.brandColor ?? null,
    accentColor: input.accentColor ?? null,
    heroImageUrl: null,
    unsubscribeUrl: input.marketing ? input.unsubscribeUrl ?? null : null,
    postalAddress: input.marketing ? input.postalAddress ?? null : null,
  });

  let html: string;
  if (isFullDoc) {
    html = input.html;
    if (input.marketing && input.unsubscribeUrl) {
      const footer = campaignFooter(input.unsubscribeUrl, input.postalAddress);
      html = html.includes("</body>") ? html.replace("</body>", `${footer}</body>`) : html + footer;
    }
  } else {
    html = shell(brand, input.html, input.subject, false);
  }

  const text = `${htmlToText(input.html)}${
    input.marketing && input.unsubscribeUrl
      ? `\n\nUnsubscribe: ${input.unsubscribeUrl}${input.postalAddress ? `\n${input.postalAddress}` : ""}`
      : ""
  }`;

  return send(env, {
    from: input.from,
    to: input.to,
    replyTo: input.replyTo ?? null,
    subject: input.subject,
    html,
    text,
    headers:
      input.marketing && input.unsubscribeUrl
        ? { "List-Unsubscribe": `<${input.unsubscribeUrl}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" }
        : undefined,
  });
}

/** Every customer-typed string goes through this before it touches HTML. */
export function esc(value: unknown): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Public tracking pages per carrier. Unknown carrier → no link, never a guess. */
export function trackingUrl(carrier: string | null, tracking: string): string | null {
  const number = encodeURIComponent(tracking.replace(/\s+/g, ""));
  switch ((carrier ?? "").toLowerCase()) {
    case "usps": return `https://tools.usps.com/go/TrackConfirmAction?tLabels=${number}`;
    case "ups": return `https://www.ups.com/track?tracknum=${number}`;
    case "fedex": return `https://www.fedex.com/fedextrack/?trknbr=${number}`;
    case "dhl": return `https://www.dhl.com/en/express/tracking.html?AWB=${number}`;
    case "yunexpress": case "yun express": return `https://www.yuntrack.com/parcelTracking?id=${number}`;
    case "4px": return `https://track.4px.com/#/result/0/${number}`;
    case "china post": return `https://track-chinapost.com/result_china.php?order_no=${number}`;
    default: return null;
  }
}

/**
 * What a message needs to look like the store it came from.
 *
 * Absolute URLs everywhere: an email client has no origin to resolve `/media`
 * against, so a relative logo renders as a broken image in every inbox.
 */
export interface EmailBrand {
  storeName: string;
  /** the store's own domain, for absolute links and images */
  domain: string | null;
  logoUrl: string | null;
  brandColor: string | null;
  accentColor: string | null;
  heroImageUrl: string | null;
  unsubscribeUrl?: string | null;
  postalAddress?: string | null;
}

/**
 * The frame every message sits in.
 *
 * Inline styles only and tables for layout, because Outlook understands
 * nothing else. The product picture, when there is one, is the first thing
 * in the card and it runs edge to edge — no padding, no rounded inset, no
 * logo above it competing for the first second of attention.
 */
function shell(brand: EmailBrand, body: string, preheader = "", hero = true): string {
  // This shop has its own frame. Everything else keeps the shared one.
  if (brand.domain === "blackreaper.us") return reaperShell(brand, body, preheader, hero);
  const ink = brand.brandColor || "#16223A";
  const site = brand.domain ? `https://${brand.domain}` : null;
  const heroSrc = hero ? abs(brand, brand.heroImageUrl) : null;
  const logoSrc = abs(brand, brand.logoUrl);

  return `<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light only"></head>
<body style="margin:0;padding:0;background:#EFECE4;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:${ink};-webkit-font-smoothing:antialiased">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">${esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#EFECE4">
<tr><td align="center" style="padding:24px 14px 36px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:580px">

<tr><td style="background:#FFFFFF;border-radius:20px;overflow:hidden;box-shadow:0 2px 10px rgba(22,34,58,.08)">
${
  heroSrc
    ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="padding:0;font-size:0;line-height:0">
${site ? `<a href="${site}">` : ""}<img src="${esc(heroSrc)}" width="580" alt="${esc(brand.storeName)}" style="display:block;width:100%;max-width:580px;height:auto;border:0">${site ? `</a>` : ""}
</td></tr></table>`
    : ""
}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="padding:30px 28px 32px">
${body}
</td></tr></table>
</td></tr>

<tr><td style="padding:22px 8px 0;text-align:center">
${
  logoSrc
    ? `${site ? `<a href="${site}">` : ""}<img src="${esc(logoSrc)}" height="26" alt="${esc(brand.storeName)}" style="display:block;height:26px;width:auto;border:0;margin:0 auto;opacity:.75">${site ? `</a>` : ""}`
    : `<div style="font-size:14px;font-weight:700;color:#8C8678">${esc(brand.storeName)}</div>`
}
<div style="margin-top:8px;color:#8C8678;font-size:12px;line-height:1.6">
${brand.unsubscribeUrl ? `You typed your email at checkout, so we sent this reminder. <a href="${esc(brand.unsubscribeUrl)}" style="color:#8C8678;text-decoration:underline">Unsubscribe</a>${brand.postalAddress ? `<br>${esc(brand.postalAddress)}` : ""}` : "You are receiving this because you shopped with us."}
</div>
</td></tr>

</table></td></tr></table></body></html>`;
}

/* ===================================================================== *
 * Black Reaper's own frame.
 *
 * The shared shell above is Garden Buddy's: a beige page, a white rounded
 * card, navy text and a mustard button. Every Reaper message was wearing it,
 * and the order confirmation -- the one email every customer sees -- had
 * hand-rolled itself out of lime green and a Garden Buddy animation. None of
 * that is this brand.
 *
 * This frame is the brand and nothing else: near-black ground, bone type, one
 * orange. It deliberately does not read `brandColor` or `accentColor`. Being
 * a colour-swap of somebody else's template is the whole reason the old one
 * looked generic, and a theme variable would put it straight back.
 *
 * Tables and inline styles throughout, because Outlook understands nothing
 * else. Every alpha is pre-computed to a solid hex for the same reason.
 * ===================================================================== */

const RV = {
  ground: "#0B0B0C",
  panel: "#141416",
  rule: "#2A2928",
  bone: "#F7F2E7",
  body: "#DAD6CD",
  meta: "#817F7A",
  orange: "#F5821F",
  onOrange: "#0B0B0C",
} as const;

/** Archivo and Inter where they exist, something sane everywhere else. */
const RV_DISPLAY =
  "Archivo,'Helvetica Neue',Helvetica,Arial,'Segoe UI',Roboto,sans-serif";
const RV_BODY =
  "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";

/** The headline. One size, used once per message. */
export function rvHead(text: string): string {
  return `<h1 style="margin:0 0 14px;font-family:${RV_DISPLAY};font-size:30px;line-height:1.14;font-weight:800;letter-spacing:-.02em;color:${RV.bone}">${esc(text)}</h1>`;
}

/** A paragraph. Anything read as prose is this size and this colour. */
export function rvText(text: string): string {
  return `<p style="margin:0 0 16px;font-family:${RV_BODY};font-size:16px;line-height:1.6;color:${RV.body}">${esc(text)}</p>`;
}

/** The small caps line above a block, so a section says what it is. */
export function rvLabel(text: string): string {
  return `<div style="margin:0 0 10px;font-family:${RV_BODY};font-size:12px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:${RV.meta}">${esc(text)}</div>`;
}

export function rvRule(): string {
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="height:1px;line-height:1px;font-size:0;background:${RV.rule}">&nbsp;</td></tr></table>`;
}

/** The only button. Square, solid orange, dark ink. Never a pill. */
export function rvButton(label: string, href: string): string {
  return `<table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 4px"><tr>
<td align="center" bgcolor="${RV.orange}" style="border-radius:4px;background:${RV.orange}">
<a href="${esc(href)}" style="display:inline-block;padding:16px 34px;font-family:${RV_DISPLAY};font-size:15px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:${RV.onOrange};text-decoration:none">${esc(label)}</a>
</td></tr></table>`;
}

/**
 * What is in the box, numbered.
 *
 * The owner asked for this by name and no message had it. It is deliberately
 * a list of real contents rather than a photograph: a flat-lay we do not own
 * would be an invented picture of a product, and the words are true today.
 */
export function rvBox(heading: string, items: string[]): string {
  if (!items.length) return "";
  const rows = items
    .map(
      (item, i) => `<tr>
<td valign="top" width="34" style="padding:0 0 12px;font-family:${RV_DISPLAY};font-size:13px;font-weight:700;letter-spacing:.04em;color:${RV.orange}">${String(i + 1).padStart(2, "0")}</td>
<td valign="top" style="padding:0 0 12px;font-family:${RV_BODY};font-size:15px;line-height:1.5;color:${RV.body}">${esc(item)}</td>
</tr>`,
    )
    .join("");
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="${RV.panel}" style="background:${RV.panel};border-radius:4px;margin:6px 0 20px"><tr><td style="padding:22px 22px 10px">
${rvLabel(heading)}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">${rows}</table>
</td></tr></table>`;
}

/** The order's lines, then the totals under a rule. */
export function rvLines(lines: EmailLine[], currency: string): string {
  const rows = lines
    .map(
      (l) => `<tr>
<td valign="top" style="padding:0 0 14px;font-family:${RV_BODY};font-size:16px;line-height:1.4;color:${RV.bone}">${esc(l.label)}<br>
<span style="font-size:13.5px;color:${RV.meta}">Qty ${l.quantity}</span></td>
<td valign="top" align="right" style="padding:0 0 14px;font-family:${RV_BODY};font-size:16px;color:${RV.bone};white-space:nowrap">${formatMoney(l.lineTotalCents, currency)}</td>
</tr>`,
    )
    .join("");
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0">${rows}</table>`;
}

/** One totals row. `strong` is the last one, in the accent. */
export function rvTotal(label: string, value: string, strong = false): string {
  const colour = strong ? RV.orange : RV.body;
  const weight = strong ? "700" : "400";
  const size = strong ? "18px" : "15px";
  return `<tr>
<td style="padding:5px 0;font-family:${RV_BODY};font-size:${size};font-weight:${weight};color:${RV.body}">${esc(label)}</td>
<td align="right" style="padding:5px 0;font-family:${RV_BODY};font-size:${size};font-weight:${weight};color:${colour};white-space:nowrap">${esc(value)}</td>
</tr>`;
}

/**
 * The frame.
 *
 * `color-scheme: dark` rather than the shared shell's `light only`: this page
 * is already dark, and asking a client to force it light is what makes a
 * black email arrive as a grey one with inverted type.
 */
function reaperShell(brand: EmailBrand, body: string, preheader = "", hero = true): string {
  const site = brand.domain ? `https://${brand.domain}` : null;
  const heroSrc = hero ? abs(brand, brand.heroImageUrl) : null;

  return `<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark light">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@700;800&family=Inter:wght@400;600&display=swap" rel="stylesheet">
</head>
<body style="margin:0;padding:0;background:${RV.ground};-webkit-font-smoothing:antialiased">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">${esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="${RV.ground}" style="background:${RV.ground}">
<tr><td align="center" style="padding:0 0 40px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px">

<tr><td align="center" style="padding:30px 32px 22px">
${site ? `<a href="${site}" style="text-decoration:none">` : ""}
<span style="font-family:${RV_DISPLAY};font-size:17px;font-weight:800;letter-spacing:.22em;color:${RV.bone};text-decoration:none">${esc(brand.storeName.toUpperCase())}</span>
${site ? `</a>` : ""}
</td></tr>
<tr><td style="height:1px;line-height:1px;font-size:0;background:${RV.rule}">&nbsp;</td></tr>

${
  heroSrc
    ? `<tr><td style="padding:0;font-size:0;line-height:0">
${site ? `<a href="${site}">` : ""}<img src="${esc(heroSrc)}" width="600" alt="" style="display:block;width:100%;max-width:600px;height:auto;border:0">${site ? `</a>` : ""}
</td></tr>`
    : ""
}

<tr><td style="padding:34px 32px 30px">
${body}
</td></tr>

<tr><td style="height:1px;line-height:1px;font-size:0;background:${RV.rule}">&nbsp;</td></tr>
<tr><td align="center" style="padding:22px 32px 0">
<div style="font-family:${RV_DISPLAY};font-size:12px;font-weight:800;letter-spacing:.20em;color:${RV.meta}">${esc(brand.storeName.toUpperCase())}</div>
<div style="margin-top:9px;font-family:${RV_BODY};font-size:12px;line-height:1.7;color:${RV.meta}">
Free shipping &middot; 30 days to send it back${site ? ` &middot; <a href="${site}" style="color:${RV.meta};text-decoration:underline">${esc(brand.domain ?? "")}</a>` : ""}
</div>
<div style="margin-top:8px;font-family:${RV_BODY};font-size:11.5px;line-height:1.7;color:${RV.meta}">
${brand.unsubscribeUrl ? `You typed your email at checkout, so we sent this reminder. <a href="${esc(brand.unsubscribeUrl)}" style="color:${RV.meta};text-decoration:underline">Unsubscribe</a>` : "You are getting this because you shopped with us."}
</div>
${brand.postalAddress ? `<div style="margin-top:6px;font-family:${RV_BODY};font-size:11px;line-height:1.6;color:${RV.meta}">${esc(brand.postalAddress)}</div>` : ""}
</td></tr>

</table></td></tr></table></body></html>`;
}

/**
 * What will be in the box, for whatever was actually bought.
 *
 * Matched on the product's own name appearing in the line's label, because a
 * line is a variant ("The Black Reaper — two") and the guide is keyed by
 * product. One product per order is the normal case; when somebody buys two
 * different things the lists are joined in the order they were bought, and
 * when nothing matches the block is simply left out rather than guessed at.
 */
function boxContentsFor(lines: EmailLine[]): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  for (const line of lines) {
    const label = (line.label ?? "").toLowerCase();
    for (const handle of reaperHandles) {
      if (seen.has(handle)) continue;
      const guide = reaperProduct(handle);
      if (!guide || !label.includes(guide.name.toLowerCase())) continue;
      seen.add(handle);
      out.push(...guide.inBox);
    }
  }
  return out;
}

/** Every send function builds its brand the same way. */
function brandOf(input: BrandFields & { storeName: string }): EmailBrand {
  return {
    storeName: input.storeName,
    domain: input.domain ?? null,
    logoUrl: input.logoUrl ?? null,
    brandColor: input.brandColor ?? null,
    accentColor: input.accentColor ?? null,
    heroImageUrl: input.heroImageUrl ?? null,
    unsubscribeUrl: input.unsubscribeUrl ?? null,
    postalAddress: input.postalAddress ?? null,
  };
}

/** Absolute or nothing — an email client has no origin to resolve against. */
function abs(brand: EmailBrand, url: string | null | undefined): string | null {
  if (!url) return null;
  // Already absolute, or inlined. Only a site-relative path needs the origin
  // bolted on — prefixing anything else produced a broken image.
  if (/^(https?:|data:|cid:)/i.test(url)) return url;
  if (!brand.domain) return null;
  return `https://${brand.domain}${url.startsWith("/") ? "" : "/"}${url}`;
}

/** The one button shape every message uses. */
function button(label: string, href: string, accent: string): string {
  // Centred with an outer full-width table: `margin:auto` is ignored by
  // Outlook, and a bare table hugs the left edge, which is what this looked
  // like before.
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:26px 0 4px"><tr><td align="center">
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td align="center" style="background:${accent};border-radius:999px;box-shadow:0 6px 18px rgba(232,179,60,.35)">
<a href="${esc(href)}" style="display:inline-block;padding:17px 44px;font-size:16.5px;font-weight:800;letter-spacing:-.01em;color:#16223A;text-decoration:none">${esc(label)}</a>
</td></tr></table>
</td></tr></table>`;
}

function lineRows(lines: EmailLine[], currency: string): string {
  return lines
    .map(
      (line) =>
        `<tr><td style="padding:8px 0;font-size:15px">${esc(line.label)} × ${line.quantity}</td><td style="padding:8px 0;text-align:right;font-size:15px">${formatMoney(line.lineTotalCents, currency)}</td></tr>`,
    )
    .join("");
}

/**
 * The order confirmation.
 *
 * Never claims a delivery date. A dropshipped order has no reliable date at
 * this point, and inventing one is how a chargeback starts.
 */
/** Mysterious Archive: send one rendered message and write the same timeline entry the other stores get. */
async function sendArchiveMail(
  db: DB,
  env: Env,
  orderId: string,
  mail: Mail,
  to: { address: string; from: string; storeName: string; replyTo: string | null },
  event: { ok: string; label: string },
): Promise<boolean> {
  const result = await send(env, {
    from: `${to.storeName} <${to.from}>`,
    to: to.address,
    replyTo: to.replyTo || ARCHIVE_REPLY,
    subject: mail.subject,
    html: mail.html,
    text: mail.text,
  });
  await recordOrderEvent(
    db,
    orderId,
    result.ok ? event.ok : "email:failed",
    result.ok ? `${event.label} sent to ${to.address}` : `${event.label} could NOT be sent to ${to.address} \u00b7 ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );
  return result.ok;
}

export async function sendOrderConfirmation(
  db: DB,
  env: Env,
  orderId: string,
  input: OrderEmailInput,
): Promise<boolean> {
  const from = input.fromAddress || "orders@resend.dev";
  const subject = `${input.storeName} — order ${orderReference(input.storeName, input.orderNumber)} confirmed`;

  if (isArchiveDomain(input.domain)) {
    const pieces = await loadPieces(
      db,
      input.lines.map((l) => ({ variantId: l.variantId, title: l.title, label: l.variantLabel ?? l.label, quantity: l.quantity, totalCents: l.lineTotalCents })),
    );
    const mail = archiveOrderConfirmation({
      first: (input.customerName || "").split(" ")[0] || "there",
      reference: input.reference ?? orderReference(input.storeName, input.orderNumber),
      currency: input.currency,
      pieces,
      subtotalCents: input.subtotalCents,
      discountLabel: input.discountCode ? (String(input.discountCode).toUpperCase().startsWith("OFFER-") ? "Your accepted offer" : "Discount") : null,
      discountCents: input.discountCents ?? 0,
      shippingCents: input.shippingCents,
      taxCents: input.taxCents,
      totalCents: input.totalCents,
      shipName: input.shipName ?? input.customerName,
      shipLines: input.shipLines ?? [],
    });
    return sendArchiveMail(db, env, orderId, mail, { address: input.to, from, storeName: input.storeName, replyTo: input.replyTo }, { ok: "email:confirmation", label: "Order confirmation" });
  }

  const text = [
    `Thanks ${input.customerName}.`,
    ``,
    `Your order ${orderReference(input.storeName, input.orderNumber)} is confirmed.`,
    ``,
    ...input.lines.map((line) => `${line.label} × ${line.quantity} — ${formatMoney(line.lineTotalCents, input.currency)}`),
    ``,
    `Subtotal ${formatMoney(input.subtotalCents, input.currency)}`,
    input.discountCode && input.discountCents
      ? `${input.discountCode} −${formatMoney(input.discountCents, input.currency)}`
      : ``,
    input.taxCents ? `Tax ${formatMoney(input.taxCents, input.currency)}` : ``,
    `Total ${formatMoney(input.totalCents, input.currency)}`,
    ``,
    `We will email you the tracking number as soon as it ships.`,
  ]
    .filter(Boolean)
    .join("\n");

  /**
   * Every URL in a message goes through abs().
   *
   * There used to be a `base` built by asking abs() to resolve an empty
   * path — and abs() answers null for an empty path, so it came out as ""
   * and the tracking image's src was site-relative. A browser resolves that
   * against the page it is on; an email has no page, so it never loaded.
   */
  const ref = input.reference ?? String(input.orderNumber);
  const city = [input.shipCity, input.shipRegion].filter(Boolean).join(", ");
  const first = (input.customerName || "").split(" ")[0] || "there";

  /* Three browns, not one. The page and footer sit on the darkest, the
     tracking strip on the mid, the thread on the near-black — a single brown
     everywhere reads as one flat slab. */
  const DARKEST = "#1A1006";
  const PANEL = "#3B2A1B";
  const CHAT = "#120B03";
  const LIME = "#A8F32A";
  const LIMEINK = "#12290C";
  const YELLOW = "#FFC72C";
  const YELLOWINK = "#2B1D08";
  const SAND = "#F4EEE2";

  const line = (l: EmailLine) => `<tr>
<td valign="top">
<div style="font-size:22px;font-weight:800;letter-spacing:-.03em;color:#1C2318">${esc(l.label)}</div>
<div style="margin-top:6px;font-size:14.5px;color:#5D6657">Qty ${l.quantity}</div>
</td>
<td valign="top" align="right" style="font-size:22px;font-weight:800;color:#1C2318;white-space:nowrap">${formatMoney(l.lineTotalCents, input.currency)}</td>
</tr>`;

  const bubbleThem = (t: string) => `<tr><td style="padding:0 0 9px"><table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="background:#2C2C2E;border-radius:19px 19px 19px 5px;padding:11px 16px;font-size:15px;line-height:1.4;color:#fff;max-width:340px">${t}</td>
</tr></table></td></tr>`;
  const bubbleUs = (t: string) => `<tr><td align="right" style="padding:0 0 9px"><table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td style="background:${LIME};border-radius:19px 19px 5px 19px;padding:11px 16px;font-size:15px;line-height:1.4;color:${LIMEINK};max-width:340px">${t}</td>
</tr></table></td></tr>`;

  /**
   * The email-sized copy of a picture.
   *
   * The storefront's own files are up to 2.3 MB, and a mail client will not
   * wait for that — iCloud rendered nothing at all. Every image here points
   * at `em-<name>.jpg`: 640px, flattened onto white, under 80 KB. If no copy
   * has been made the original is used, which is slow but not broken.
   */
  const emailCopy = (url: string | null | undefined): string | null => {
    if (!url) return null;
    const m = url.match(/^\/media\/([^/]+)\.(png|jpe?g|webp)$/i);
    return m ? `/media/em-${m[1]}.jpg` : url;
  };

  const hero = abs(brandOf(input), emailCopy(input.heroImageUrl));
  const logo = abs(brandOf(input), input.logoUrl);

  /* The message.

     It used to be ninety lines of its own, built out of lime green, two
     yellows, three browns, four invented iMessage bubbles and an animated
     GIF whose filename begins `gb-` -- Garden Buddy's. Somebody paying three
     hundred dollars for a sixteen-foot phantom got a lime receipt with
     another shop's garden animation in it.

     It is the brand's own frame now, and the only things in it are things
     that are true: what they bought, what it cost, where it is going, and
     what will be in the box when it lands. */
  const heroSrc = emailCopy(input.heroImageUrl);
  const box = boxContentsFor(input.lines);

  const body = `
${rvLabel(`Order ${ref}`)}
${rvHead(`We have it, ${esc(first)}.`)}
${rvText("Payment went through and the order is being packed. The next email from us has a tracking number in it.")}

${rvRule()}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="padding:24px 0 6px">
${rvLines(input.lines, input.currency)}
</td></tr></table>
${rvRule()}

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:12px 0 22px">
${rvTotal("Subtotal", formatMoney(input.subtotalCents, input.currency))}
${input.discountCode && input.discountCents ? rvTotal(String(input.discountCode), `−${formatMoney(input.discountCents, input.currency)}`) : ""}
${rvTotal("Shipping", input.shippingCents ? formatMoney(input.shippingCents, input.currency) : "Free")}
${input.taxCents ? rvTotal("Tax", formatMoney(input.taxCents, input.currency)) : ""}
${rvTotal("Total", formatMoney(input.totalCents, input.currency), true)}
</table>

${box.length ? rvBox("In the box", box) : ""}

${
  city
    ? `${rvLabel("On its way to")}
<div style="margin:0 0 22px;font-family:${RV_DISPLAY};font-size:22px;font-weight:800;letter-spacing:-.02em;color:${RV.bone}">${esc(city)}</div>`
    : ""
}

${/* No customer-facing order page exists yet, so this sends them to the shop
      rather than to a 404. When one is built this becomes its link. */ ""}
${input.domain ? rvButton("Back to the shop", `https://${input.domain}`) : ""}
${rvText("Reply to this email if anything is wrong with it. A person reads it.")}
`;

  const html =
    input.domain === "blackreaper.us"
      ? reaperReceiptHtml({
          domain: input.domain, first, reference: ref, handle: input.productHandle ?? null, lines: input.lines,
          subtotalCents: input.subtotalCents, discountCode: input.discountCode, discountCents: input.discountCents,
          shippingCents: input.shippingCents, taxCents: input.taxCents, totalCents: input.totalCents, currency: input.currency,
          shipName: input.shipName ?? input.customerName, shipLines: input.shipLines ?? (city ? [city] : []), money: formatMoney,
        })
      : shell({ ...brandOf(input), heroImageUrl: heroSrc }, body, `Order ${ref} confirmed — ${formatMoney(input.totalCents, input.currency)}`);

  // The personal store credit, minted for this customer when the order was paid.
  const creditBlock = input.giftCode
    ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:8px 16px 32px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#0B0B0C;border-radius:18px;border:2px dashed #F5821F"><tr><td align="center" style="padding:28px 20px;font-family:Helvetica,Arial,sans-serif">
<div style="font-size:12px;letter-spacing:3px;font-weight:800;color:#F5821F">STORE CREDIT UNLOCKED · MADE FOR ${esc(first.toUpperCase())}</div>
<div style="font-size:56px;font-weight:900;color:#FFFFFF;line-height:1.1;padding:10px 0 4px">$${esc(input.giftLabel?.match(/\d+/)?.[0] ?? "30")}</div>
<div style="font-size:15px;color:#CFC9BE;padding-bottom:16px">off your next order, just for you</div>
<div style="display:inline-block;background:#FFFFFF;color:#0B0B0C;border-radius:12px;padding:12px 22px;font-family:Menlo,Consolas,monospace;font-size:24px;font-weight:900;letter-spacing:3px">${esc(input.giftCode)}</div>
<div style="font-size:13px;color:#8A8478;padding-top:14px">Enter it at checkout on ${esc(input.domain ?? "our store")}. One use, yours only.</div>
</td></tr></table></td></tr></table>`
    : "";
  const htmlOut = creditBlock && html.includes("</body>") ? html.replace("</body>", `${creditBlock}</body>`) : html + creditBlock;
  const result = await send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject,
    html: htmlOut,
    text: input.giftCode ? `${text}\n\nYour $${input.giftLabel?.match(/\d+/)?.[0] ?? "30"} store credit: ${input.giftCode} — use it on your next order.` : text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:confirmation" : "email:failed",
    result.ok
      ? `Order confirmation sent to ${input.to}`
      : `Order confirmation could NOT be sent to ${input.to} · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );

  return result.ok;
}

export async function sendShippingNotice(
  db: DB,
  env: Env,
  orderId: string,
  input: BrandFields & {
    to: string;
    customerName: string;
    storeName: string;
    fromAddress: string | null;
    replyTo: string | null;
    orderNumber: number;
    tracking: string;
    carrier: string | null;
    /** Black Reaper with its flows switched on: the branded version (emails/reaper-flows.ts). */
    reaper?: { handle: string | null; first: string | null; reference: string; currency: string } | null;
  },
): Promise<boolean> {
  const from = input.fromAddress || "orders@resend.dev";
  const carrier = input.carrier ? ` with ${input.carrier}` : "";
  const link = trackingUrl(input.carrier, input.tracking);

  if (isArchiveDomain(input.domain)) {
    const mail = archiveShippingNotice({
      first: (input.customerName || "").split(" ")[0] || "there",
      reference: orderReference(input.storeName, input.orderNumber),
      carrier: input.carrier,
      tracking: input.tracking,
      trackUrl: link,
      pieces: await loadOrderPieces(db, orderId),
    });
    return sendArchiveMail(db, env, orderId, mail, { address: input.to, from, storeName: input.storeName, replyTo: input.replyTo }, { ok: "email:shipping", label: "Shipping confirmation" });
  }

  if (input.reaper && input.domain) {
    const mail = reaperShippedEmail({
      domain: input.domain,
      first: input.reaper.first,
      handle: input.reaper.handle,
      money: formatMoney,
      currency: input.reaper.currency,
      reference: input.reaper.reference,
      tracking: input.tracking,
      carrier: input.carrier,
      trackUrl: link,
    });
    const sent = await send(env, { from: `${input.storeName} <${from}>`, to: input.to, replyTo: input.replyTo, subject: mail.subject, html: mail.html, text: mail.text });
    await recordOrderEvent(
      db,
      orderId,
      sent.ok ? "email:shipping" : "email:failed",
      sent.ok ? `Shipping confirmation sent to ${input.to}` : `Shipping confirmation could NOT be sent to ${input.to} · ${sent.reason}`,
      sent.ok ? { id: sent.id } : { reason: sent.reason },
    );
    return sent.ok;
  }

  const text = [
    `Good news ${input.customerName} — order ${orderReference(input.storeName, input.orderNumber)} is on its way.`,
    ``,
    `Tracking${carrier}: ${input.tracking}`,
    link ? `Track it: ${link}` : ``,
  ]
    .filter(Boolean)
    .join("\n");

  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const html = shell(
    brandOf(input),
    `<div style="text-align:center;margin:0 0 22px">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">On its way</div>
<h1 style="margin:10px 0 8px;font-size:28px;line-height:1.14;font-weight:800;letter-spacing:-.03em;color:${ink}">It shipped, ${esc(input.customerName)}.</h1>
<p style="margin:0;font-size:15.5px;color:#6E7480">Order <strong style="color:${ink}">${orderReference(input.storeName, input.orderNumber)}</strong> is on its way${esc(carrier)}.</p>
</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:${ink};border-radius:14px">
<tr><td style="padding:20px 16px;text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.12em;color:${accent};text-transform:uppercase">Tracking number</div>
<div style="margin-top:8px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:18px;font-weight:800;letter-spacing:.04em;color:#ffffff;word-break:break-all">${esc(input.tracking)}</div>
</td></tr></table>
${link ? button("Track your parcel", link, accent) : ""}
<p style="margin:22px 0 0;font-size:13px;line-height:1.6;color:#8C8678;text-align:center">Tracking can take a day or two to start updating after the first scan. That is normal.</p>`,
    `Order ${orderReference(input.storeName, input.orderNumber)} has shipped — tracking ${input.tracking}`,
    false,
  );

  const result = await send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject: `${input.storeName} — order ${orderReference(input.storeName, input.orderNumber)} has shipped`,
    html,
    text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:shipping" : "email:failed",
    result.ok
      ? `Shipping confirmation sent to ${input.to}`
      : `Shipping confirmation could NOT be sent to ${input.to} · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );

  return result.ok;
}

/** The one that goes to him: a sale happened. Short, and it links to the order. */
export async function sendMerchantNewOrder(
  db: DB,
  env: Env,
  orderId: string,
  input: BrandFields & {
    to: string;
    storeName: string;
    orderNumber: number;
    customerName: string;
    email: string;
    phone: string | null;
    address: string;
    paymentMethod: string;
    placedAt: Date;
    totalCents: number;
    currency: string;
    lines: EmailLine[];
    adminUrl: string;
    fromAddress: string | null;
  },
): Promise<boolean> {
  const subject = `[${input.storeName}] New order ${orderReference(input.storeName, input.orderNumber)} · ${formatMoney(input.totalCents, input.currency)}`;
  const when = input.placedAt.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

  const text = [
    `New order ${orderReference(input.storeName, input.orderNumber)} on ${input.storeName} · ${when}`,
    ``,
    `${input.customerName}`,
    input.email,
    input.phone ?? "",
    input.address,
    ``,
    ...input.lines.map((line) => `${line.label} × ${line.quantity} — ${formatMoney(line.lineTotalCents, input.currency)}`),
    `Total ${formatMoney(input.totalCents, input.currency)} · ${input.paymentMethod}`,
    ``,
    `Open it: ${input.adminUrl}`,
  ]
    .filter((line) => line !== "")
    .join("\n");

  const html = shell(
    brandOf(input),
    `<p style="font-size:16px;margin:0 0 4px">New order <strong>${orderReference(input.storeName, input.orderNumber)}</strong> · <strong>${formatMoney(input.totalCents, input.currency)}</strong></p>
<p style="font-size:13px;color:#888;margin:0 0 14px">${esc(when)} · ${esc(input.paymentMethod)}</p>
<p style="font-size:15px;margin:0 0 2px"><strong>${esc(input.customerName)}</strong></p>
<p style="font-size:14px;color:#555;margin:0 0 2px">${esc(input.email)}${input.phone ? ` · ${esc(input.phone)}` : ""}</p>
<p style="font-size:14px;color:#555;margin:0 0 16px">${esc(input.address)}</p>
<table style="width:100%;border-collapse:collapse;border-top:1px solid #eee">${lineRows(input.lines, input.currency)}</table>
<a href="${esc(input.adminUrl)}" style="display:inline-block;margin-top:16px;background:#1A1A1A;color:#fff;text-decoration:none;padding:10px 16px;border-radius:8px;font-weight:600">Open the order</a>`,
    `New order ${orderReference(input.storeName, input.orderNumber)} · ${formatMoney(input.totalCents, input.currency)}`,
  );

  const result = await send(env, {
    from: `${input.storeName} <${input.fromAddress || "orders@resend.dev"}>`,
    to: input.to,
    subject,
    html,
    text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:merchant" : "email:failed",
    result.ok ? `You were emailed about this order at ${input.to}` : `Could not email you about this order · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );
  return result.ok;
}

/** Tells the customer their money is on the way back. Not sending this is how a refund turns into a chargeback anyway. */
export async function sendRefundNotice(
  db: DB,
  env: Env,
  orderId: string,
  input: BrandFields & {
    to: string;
    customerName: string;
    storeName: string;
    fromAddress: string | null;
    replyTo: string | null;
    orderNumber: number;
    amountCents: number;
    currency: string;
    full: boolean;
  },
): Promise<boolean> {
  if (isArchiveDomain(input.domain)) {
    const mail = archiveRefund({
      first: (input.customerName || "").split(" ")[0] || "there",
      reference: orderReference(input.storeName, input.orderNumber),
      amountCents: input.amountCents,
      currency: input.currency,
      full: input.full,
    });
    return sendArchiveMail(db, env, orderId, mail, { address: input.to, from: input.fromAddress || "orders@resend.dev", storeName: input.storeName, replyTo: input.replyTo }, { ok: "email:refund", label: "Refund email" });
  }
  const amount = formatMoney(input.amountCents, input.currency);
  const text = [
    `Hi ${input.customerName},`,
    ``,
    `We have refunded ${amount} on order ${orderReference(input.storeName, input.orderNumber)}${input.full ? "" : " (a partial refund)"}.`,
    `It usually shows on your card within 5–10 business days, depending on your bank.`,
  ].join("\n");

  const html = shell(
    brandOf(input),
    `<h1 style="margin:0 0 14px;font-size:21px;font-weight:800;letter-spacing:-.02em">Your refund is on its way</h1>
<p style="margin:0 0 14px;font-size:15px;line-height:1.6">Hi ${esc(input.customerName)}, we have refunded <strong>${amount}</strong> on order <strong>${orderReference(input.storeName, input.orderNumber)}</strong>${input.full ? "" : " (a partial refund)"}.</p>
<p style="margin:0;padding:14px 16px;background:#FAF8F3;border-radius:12px;font-size:14px;line-height:1.6;color:#6B6559">It usually shows on your card within 5&ndash;10 business days, depending on your bank. Nothing else is needed from you.</p>`,
    `Refund of ${amount} on order ${orderReference(input.storeName, input.orderNumber)}`,
  );

  const result = await send(env, {
    from: `${input.storeName} <${input.fromAddress || "orders@resend.dev"}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject: `${input.storeName} — refund of ${amount} on order ${orderReference(input.storeName, input.orderNumber)}`,
    html,
    text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:refund" : "email:failed",
    result.ok ? `Refund email sent to ${input.to}` : `Refund email could NOT be sent to ${input.to} · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );
  return result.ok;
}


/* ------------------------------------------------------------ recovery --
   The two messages that go to someone who did not finish. They are the only
   emails here that are trying to win something back rather than reassure,
   so they are short, they lead with the thing she picked, and they never
   pretend to be a receipt. One send per cart, ever — a second one is spam
   and she will mark it as such, which costs every future email its inbox. */

export interface AbandonInput extends BrandFields {
  to: string;
  customerName: string | null;
  storeName: string;
  fromAddress: string | null;
  replyTo: string | null;
  currency: string;
  lines: EmailLine[];
  totalCents: number;
  /** the link that puts the cart back exactly as she left it */
  recoverUrl: string;
  /** only on the checkout one — a cart abandon gets no discount */
  discountCode?: string | null;
  /** The saving, in cents. Dollars only — this shop never says "%". */
  discountOffCents?: number | null;
  /** the hero image of what she left, absolute URL */
  imageUrl?: string | null;
}

/**
 * How long is left to have it for the night itself.
 *
 * Shipping has to land before the 31st to be worth anything, so the cut-off
 * is the 20th — and the sentence changes shape as it closes, because "11
 * days left" and "last day" are different arguments. Outside the season it
 * returns nothing and the email simply does not carry the line.
 */
// Off until the supplier's real US delivery time is confirmed: a deadline in an email is a delivery promise.
const DEADLINE_CONFIRMED = false;

function seasonalDeadline(now = new Date()): string | null {
  if (!DEADLINE_CONFIRMED) return null;
  const year = now.getUTCFullYear();
  const cutoff = Date.UTC(year, 9, 20, 23, 59, 59); // 20 October
  const opens = Date.UTC(year, 8, 1); // 1 September
  const t = now.getTime();
  if (t < opens || t > cutoff) return null;

  const days = Math.ceil((cutoff - t) / 86_400_000);
  if (days <= 1) return "Last day to order for Halloween";
  if (days <= 3) return `${days} days left to order for Halloween`;
  if (days <= 10) return `Order within ${days} days to have it for Halloween`;
  return "Order by October 20 to have it for Halloween";
}

function abandonedBody(
  input: BrandFields & {
    storeName: string;
    currency: string;
    kind: "cart" | "checkout";
    customerName: string | null;
    lines: EmailLine[];
    totalCents: number;
    recoverUrl: string;
    discountCode?: string | null;
    /** The saving, in cents. Dollars only — this shop never says "%". */
  discountOffCents?: number | null;
    imageUrl?: string | null;
  },
): string {
  const brand = brandOf({ ...input, heroImageUrl: input.imageUrl ?? input.heroImageUrl });
  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const heading = input.kind === "checkout" ? "You were one tap away." : "It's still in your cart.";
  const lead =
    input.kind === "checkout"
      ? "You got all the way to payment and stopped. Nothing is lost — everything is exactly where you left it."
      : "We saved it for you. One tap and it's yours.";

  /*
   * The deadline, when there is one.
   *
   * A recovery email's real job is answering "why now", and for a seasonal
   * product the honest answer is a date rather than a discount: nobody wants
   * a lawn decoration in November. The line only appears while it is true —
   * after the cut-off it says nothing rather than something false, because a
   * shop that keeps promising a date it has missed is a shop nobody believes
   * the second time.
   */
  const deadline = seasonalDeadline();

  return shell(
    brand,
    `<div style="text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">
${input.kind === "checkout" ? "Almost yours" : "Still waiting"}
</div>
<h1 style="margin:10px 0 10px;font-size:30px;line-height:1.12;font-weight:800;letter-spacing:-.03em;color:${headInk}">${heading}</h1>
<p style="margin:0 0 ${deadline ? "18px" : "24px"};font-size:15.5px;line-height:1.6;color:#6E7480">${lead}</p>
${
  deadline
    ? `<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 auto 24px"><tr><td style="background:#0B0B0C;border-radius:999px;padding:9px 18px">
<span style="font-size:13px;font-weight:800;letter-spacing:.02em;color:#D6FF4F">${esc(deadline)}</span>
</td></tr></table>`
    : ""
}
</div>

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F7F5F0;border-radius:14px">
<tr><td style="padding:18px 20px">
${input.lines
  .map(
    (line) =>
      `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="font-size:16px;font-weight:700;line-height:1.4;color:${ink}">${esc(line.label)}</td>
<td width="90" style="text-align:right;font-size:16px;font-weight:800;white-space:nowrap;color:${ink}">${formatMoney(line.lineTotalCents, input.currency)}</td>
</tr></table>`,
  )
  .join('<div style="height:1px;background:#E6E1D6;margin:12px 0"></div>')}
<div style="height:1px;background:#E6E1D6;margin:14px 0"></div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="font-size:13px;color:#8C8678;font-weight:600">Free shipping included</td>
<td style="text-align:right;font-size:13px;color:#8C8678">Total <strong style="color:${ink};font-size:15px">${formatMoney(input.totalCents, input.currency)}</strong></td>
</tr></table>
</td></tr></table>

${
  input.discountCode && input.discountOffCents
    ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:16px"><tr>
<td style="padding:18px;background:${ink};border-radius:14px;text-align:center">
<div style="font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:${accent}">Take $${((input.discountOffCents ?? 0) / 100).toFixed(0)} off</div>
<div style="margin-top:8px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:26px;font-weight:800;letter-spacing:.08em;color:#ffffff">${esc(input.discountCode)}</div>
<div style="margin-top:6px;font-size:12px;color:#A9B0BE">Applied automatically when you tap below</div>
</td></tr></table>`
    : ""
}

${button(input.kind === "checkout" ? "Finish my order" : "Take me back to it", input.recoverUrl, accent)}

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:26px;border-top:1px solid #EEEAE0">
<tr>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">Free shipping</strong>on every order</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">30-day returns</strong>no questions</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">Secure checkout</strong>Apple&nbsp;Pay &amp; card</td>
</tr></table>

<p style="margin:22px 0 0;font-size:12px;line-height:1.6;color:#A3A79E;text-align:center">
This is the only reminder we send. Changed your mind? Ignore it and we will leave you alone.
</p>`,
    input.kind === "checkout"
      ? `Your order is one tap from done${input.discountCode ? ` — and here is $${((input.discountOffCents ?? 0) / 100).toFixed(0)} off` : ""}`
      : "Your cart is still saved",
  );
}

/**
 * One recovery email. `kind` decides the words; everything else is the same.
 *
 * Returns false and says why rather than throwing — this runs on a schedule
 * with nobody watching, and a thrown error there is invisible.
 */
export async function sendAbandonEmail(
  env: Env,
  kind: "cart" | "checkout",
  input: AbandonInput,
): Promise<{ ok: true; id: string } | { ok: false; reason: string }> {
  const from = input.fromAddress || "orders@resend.dev";
  const name = input.customerName ? `${input.customerName}, ` : "";
  const subject =
    kind === "checkout"
      ? `${name}your order is one tap from done`
      : `${name}you left something in your cart`;

  const text = [
    input.customerName ? `Hi ${input.customerName},` : `Hi,`,
    ``,
    kind === "checkout"
      ? `You got as far as the checkout and stopped. Your cart is still saved.`
      : `You left this in your cart and we have kept it for you.`,
    ``,
    ...input.lines.map(
      (line) => `${line.label} x ${line.quantity} — ${formatMoney(line.lineTotalCents, input.currency)}`,
    ),
    ``,
    input.discountCode && input.discountOffCents
      ? `Use ${input.discountCode} for $${((input.discountOffCents ?? 0) / 100).toFixed(0)} off.`
      : ``,
    `Pick it up here: ${input.recoverUrl}`,
    ``,
    `Only one of these is ever sent.`,
  ]
    .filter(Boolean)
    .join("\n");

  // Mysterious Archive has its own message; the unsubscribe headers below stay exactly the same.
  let archiveMail: Mail | null = null;
  if (isArchiveDomain(input.domain)) {
    const pieces: ArchivePiece[] = input.lines.map((l) => ({
      title: l.title ?? l.label,
      condition: l.variantLabel ?? null,
      reference: pieceReference(l.variantId),
      imageUrl: l.imageUrl ?? null,
      quantity: l.quantity,
      totalCents: l.lineTotalCents,
    }));
    archiveMail = archiveAbandon({
      kind,
      first: input.customerName ? input.customerName.split(" ")[0] : null,
      pieces,
      recoverUrl: input.recoverUrl,
      unsubscribeUrl: input.unsubscribeUrl,
      postalAddress: input.postalAddress,
    });
  }

  return send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo || (archiveMail ? ARCHIVE_REPLY : input.replyTo),
    subject: archiveMail ? archiveMail.subject : subject,
    html: archiveMail ? archiveMail.html : abandonedBody({ ...input, kind }),
    text: archiveMail ? (input.unsubscribeUrl ? `${archiveMail.text}\n\nUnsubscribe: ${input.unsubscribeUrl}${input.postalAddress ? `\n${input.postalAddress}` : ""}` : archiveMail.text) : input.unsubscribeUrl ? `${text}\n\nUnsubscribe: ${input.unsubscribeUrl}${input.postalAddress ? `\n${input.postalAddress}` : ""}` : text,
    headers: input.unsubscribeUrl
      ? { "List-Unsubscribe": `<${input.unsubscribeUrl}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" }
      : undefined,
  });
}

/* -------------------------------------------------------- after delivery --
   Three messages with a physical-world reason to exist. The parcel is on
   the mat, so here is how to put the thing up; a few nights have passed, so
   how is it going; the cart was left, so here is a reason to come back. The
   product facts come from `emails/reaper-products.ts`, which reads like the
   product page because it was written from it. */

/** A line on a delivered order, by product handle. `label` is the variant as bought. */
export interface DeliveredProductLine {
  handle: string;
  label?: string | null;
  quantity: number;
}

/** A small headed block: "Set it up", "Worth knowing", "If you are wondering". */
function guideHeading(text: string, accent: string): string {
  return `<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent};margin:0 0 10px">${esc(text)}</div>`;
}

/** Numbered steps, table-based so the numbers line up in Outlook. */
function numberedSteps(steps: string[], ink: string): string {
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0">${steps
    .map(
      (step, i) => `<tr>
<td width="30" valign="top" style="padding:0 0 10px"><div style="width:24px;height:24px;line-height:24px;border-radius:999px;background:${ink};color:#ffffff;font-size:12.5px;font-weight:800;text-align:center">${i + 1}</div></td>
<td valign="top" style="padding:2px 0 10px 6px;font-size:15px;line-height:1.5;color:${ink}">${esc(step)}</td>
</tr>`,
    )
    .join("")}</table>`;
}

/**
 * One product's section of the delivered email.
 *
 * A product that is not in the map still gets its name and a line saying
 * to reply if anything is missing. An email that says nothing about the
 * thing that arrived would be worse than the plain shipping notice.
 */
function productGuideBlock(
  line: DeliveredProductLine,
  guide: ReaperProductGuide | null,
  ink: string,
  accent: string,
): string {
  const title = guide?.name ?? line.label ?? line.handle;
  const qty = line.quantity > 1 ? `<span style="color:#8C8678;font-weight:600"> &times;${line.quantity}</span>` : "";

  if (!guide) {
    return `<div style="margin:0 0 18px">
<h2 style="margin:0 0 8px;font-size:20px;font-weight:800;letter-spacing:-.02em;color:${ink}">${esc(title)}${qty}</h2>
<p style="margin:0;font-size:15px;line-height:1.55;color:#6E7480">Everything is in the box. If anything is missing or looks wrong, reply to this email and a person will sort it.</p>
</div>`;
  }

  return `<div style="margin:0 0 18px">
<h2 style="margin:0 0 14px;font-size:20px;font-weight:800;letter-spacing:-.02em;color:${ink}">${esc(title)}${qty}</h2>
${guideHeading("Set it up", accent)}
${numberedSteps(guide.setupSteps, ink)}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:6px;background:#F7F5F0;border-radius:14px"><tr><td style="padding:16px 18px">
${guideHeading("Worth knowing", accent)}
${guide.setupTips
  .map(
    (tip) =>
      `<div style="padding:0 0 8px;font-size:14px;line-height:1.55;color:${ink}"><span style="color:${accent};font-weight:800">&ndash;</span>&nbsp; ${esc(tip)}</div>`,
  )
  .join("")}
</td></tr></table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:14px"><tr><td>
${guideHeading("If you are wondering", accent)}
${guide.faq
  .map(
    (item) =>
      `<div style="padding:0 0 10px"><div style="font-size:14.5px;font-weight:700;line-height:1.45;color:${ink}">${esc(item.q)}</div><div style="font-size:14px;line-height:1.55;color:#6E7480">${esc(item.a)}</div></div>`,
  )
  .join("")}
</td></tr></table>
</div>`;
}

/** The plain-text twin of productGuideBlock. */
function productGuideText(line: DeliveredProductLine, guide: ReaperProductGuide | null): string[] {
  const title = guide?.name ?? line.label ?? line.handle;
  if (!guide) return [title.toUpperCase(), `Everything is in the box. Reply if anything is missing.`, ``];
  return [
    title.toUpperCase(),
    ``,
    `Set it up`,
    ...guide.setupSteps.map((step, i) => `${i + 1}. ${step}`),
    ``,
    `Worth knowing`,
    ...guide.setupTips.map((tip) => `- ${tip}`),
    ``,
    ...guide.faq.flatMap((item) => [`Q: ${item.q}`, `A: ${item.a}`]),
    ``,
  ];
}

function deliveredBody(
  input: BrandFields & {
    storeName: string;
    customerName: string;
    products: DeliveredProductLine[];
  },
): string {
  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const first = (input.customerName || "").split(" ")[0] || "there";
  const guides = input.products.map((line) => ({ line, guide: reaperProduct(line.handle) }));
  const lead = guides[0]?.guide;

  // The product's own photo leads, unless the caller had a better one.
  const brand = brandOf({ ...input, heroImageUrl: input.heroImageUrl ?? lead?.image ?? null });
  const names = guides.map(({ line, guide }) => guide?.name ?? line.label ?? line.handle);
  const what = names.length === 1 ? names[0] : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;

  return shell(
    brand,
    `<div style="text-align:center;margin:0 0 24px">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">Delivered</div>
<h1 style="margin:10px 0 8px;font-size:28px;line-height:1.14;font-weight:800;letter-spacing:-.03em;color:${ink}">It&rsquo;s at your door, ${esc(first)}.</h1>
<p style="margin:0;font-size:15.5px;line-height:1.6;color:#6E7480">${esc(what)} ${names.length === 1 ? "has" : "have"} landed. Here is how to have it up before dark.</p>
</div>
${guides
  .map(({ line, guide }) => productGuideBlock(line, guide, ink, accent))
  .join('<div style="height:1px;background:#EEEAE0;margin:8px 0 22px"></div>')}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:8px;background:${ink};border-radius:14px">
<tr><td style="padding:18px 22px">
<div style="font-size:11px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:${accent}">Something missing or broken?</div>
<div style="margin-top:8px;font-size:14.5px;line-height:1.65;color:#E7EAF0">Reply to this email with a photo. A person reads it the same day, and a replacement part is the usual answer.</div>
</td></tr></table>`,
    `${what} has arrived. Here is the setup.`,
    true,
  );
}

/**
 * Sent when the order is marked delivered.
 *
 * The parcel is on the mat and the customer is holding a box with no
 * instructions worth reading. This is the instruction sheet, per product,
 * with the two or three things people otherwise reply to ask.
 */
export async function sendDeliveredSetupEmail(
  db: DB,
  env: Env,
  orderId: string,
  input: BrandFields & {
    to: string;
    customerName: string;
    storeName: string;
    fromAddress: string | null;
    replyTo: string | null;
    orderNumber: number;
    products: DeliveredProductLine[];
  },
): Promise<boolean> {
  const from = input.fromAddress || "orders@resend.dev";
  const guides = input.products.map((line) => ({ line, guide: reaperProduct(line.handle) }));
  const first = (input.customerName || "").split(" ")[0] || "there";

  const text = [
    `It's at your door, ${first}.`,
    ``,
    `Order ${orderReference(input.storeName, input.orderNumber)} has been delivered. Here is how to set it up.`,
    ``,
    ...guides.flatMap(({ line, guide }) => productGuideText(line, guide)),
    `Something missing or broken? Reply to this email with a photo.`,
  ].join("\n");

  const result = await send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject: `It's at your door. Here's the setup.`,
    html: deliveredBody(input),
    text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:delivered" : "email:failed",
    result.ok
      ? `Delivery and setup email sent to ${input.to}`
      : `Delivery and setup email could NOT be sent to ${input.to} · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );

  return result.ok;
}

function reviewBody(
  input: BrandFields & {
    storeName: string;
    customerName: string;
    productHandle: string;
    productLabel?: string | null;
    reviewUrl: string;
  },
): string {
  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const guide = reaperProduct(input.productHandle);
  const name = guide?.name ?? input.productLabel ?? input.productHandle;
  const first = (input.customerName || "").split(" ")[0] || "there";
  const ask = guide?.reviewAsk ?? `Tell us how ${name} is doing.`;
  const brand = brandOf({ ...input, heroImageUrl: input.heroImageUrl ?? guide?.image ?? null });

  return shell(
    brand,
    `<div style="text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">A few nights in</div>
<h1 style="margin:10px 0 10px;font-size:28px;line-height:1.14;font-weight:800;letter-spacing:-.03em;color:${ink}">How is it going, ${esc(first)}?</h1>
<p style="margin:0 0 6px;font-size:15.5px;line-height:1.6;color:#6E7480">${esc(ask)}</p>
<p style="margin:0;font-size:15.5px;line-height:1.6;color:#6E7480">Two lines is plenty. A photo from the street is better.</p>
</div>
${button(`Review ${name}`, input.reviewUrl, accent)}
<p style="margin:22px 0 0;font-size:13px;line-height:1.6;color:#8C8678;text-align:center">If something is not right, reply to this email instead and a person will fix it first.</p>`,
    ask,
    true,
  );
}

/**
 * Sent a few days after delivery. One ask, one link, straight to the
 * product page's reviews. Anything wrong is steered to a reply, so a
 * problem lands in the inbox and not on the page.
 */
export async function sendReviewRequestEmail(
  db: DB,
  env: Env,
  orderId: string,
  input: BrandFields & {
    to: string;
    customerName: string;
    storeName: string;
    fromAddress: string | null;
    replyTo: string | null;
    orderNumber: number;
    productHandle: string;
    productLabel?: string | null;
    /** Absolute. Defaults to the product page on the store's domain, at #reviews. */
    reviewUrl?: string | null;
  },
): Promise<boolean> {
  const from = input.fromAddress || "orders@resend.dev";
  const guide = reaperProduct(input.productHandle);
  const name = guide?.name ?? input.productLabel ?? input.productHandle;
  const reviewUrl =
    input.reviewUrl ||
    (input.domain ? `https://${input.domain}/pages/${encodeURIComponent(input.productHandle)}#reviews` : null);

  if (!reviewUrl) {
    await recordOrderEvent(
      db,
      orderId,
      "email:skipped",
      `Review request not sent to ${input.to}: the store has no domain to link the review page on.`,
    );
    return false;
  }

  const first = (input.customerName || "").split(" ")[0] || "there";
  const text = [
    `How is it going, ${first}?`,
    ``,
    guide?.reviewAsk ?? `Tell us how ${name} is doing.`,
    ``,
    `Leave a review here: ${reviewUrl}`,
    ``,
    `If something is not right, reply to this email instead and a person will fix it first.`,
  ].join("\n");

  const result = await send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject: `How is ${name} doing?`,
    html: reviewBody({ ...input, reviewUrl }),
    text,
  });

  await recordOrderEvent(
    db,
    orderId,
    result.ok ? "email:review" : "email:failed",
    result.ok
      ? `Review request sent to ${input.to}`
      : `Review request could NOT be sent to ${input.to} · ${result.reason}`,
    result.ok ? { id: result.id } : { reason: result.reason },
  );

  return result.ok;
}

export interface ComebackInput extends BrandFields {
  to: string;
  customerName: string | null;
  storeName: string;
  fromAddress: string | null;
  replyTo: string | null;
  currency: string;
  lines: EmailLine[];
  totalCents: number;
  /** the link that puts the cart back exactly as she left it */
  recoverUrl: string;
  /** The code the caller created for this cart. The email never invents one. */
  discountCode: string;
  /** What it takes off, in cents. Defaults to $50. Dollars only, never "%". */
  discountOffCents?: number | null;
  /** the hero image of what she left, absolute URL */
  imageUrl?: string | null;
  /** the handle of the product she left, so the message can name it properly */
  productHandle?: string | null;
}

function comebackBody(input: ComebackInput): string {
  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const guide = reaperProduct(input.productHandle);
  const brand = brandOf({ ...input, heroImageUrl: input.imageUrl ?? guide?.image ?? input.heroImageUrl ?? null });
  const off = Math.round((input.discountOffCents ?? 3000) / 100);
  const deadline = seasonalDeadline();
  const name = guide?.name ?? input.lines[0]?.label ?? "it";

  return shell(
    brand,
    `<div style="text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">Still in your cart</div>
<h1 style="margin:10px 0 10px;font-size:30px;line-height:1.12;font-weight:800;letter-spacing:-.03em;color:${headInk}">$${off} off, if you still want it.</h1>
<p style="margin:0 0 ${deadline ? "18px" : "24px"};font-size:15.5px;line-height:1.6;color:#6E7480">You left ${esc(name)} in your cart. It is still there, and this code takes $${off} off it. No minimum.</p>
${
  deadline
    ? `<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 auto 24px"><tr><td style="background:#0B0B0C;border-radius:999px;padding:9px 18px">
<span style="font-size:13px;font-weight:800;letter-spacing:.02em;color:#D6FF4F">${esc(deadline)}</span>
</td></tr></table>`
    : ""
}
</div>

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F7F5F0;border-radius:14px">
<tr><td style="padding:18px 20px">
${input.lines
  .map(
    (line) =>
      `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="font-size:16px;font-weight:700;line-height:1.4;color:${ink}">${esc(line.label)}${line.quantity > 1 ? `<span style="color:#8C8678;font-weight:600"> &times;${line.quantity}</span>` : ""}</td>
<td width="90" style="text-align:right;font-size:16px;font-weight:800;white-space:nowrap;color:${ink}">${formatMoney(line.lineTotalCents, input.currency)}</td>
</tr></table>`,
  )
  .join('<div style="height:1px;background:#E6E1D6;margin:12px 0"></div>')}
<div style="height:1px;background:#E6E1D6;margin:14px 0"></div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="font-size:13px;color:#8C8678;font-weight:600">Free shipping included</td>
<td style="text-align:right;font-size:13px;color:#8C8678">Total <strong style="color:${ink};font-size:15px">${formatMoney(input.totalCents, input.currency)}</strong></td>
</tr></table>
</td></tr></table>

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:16px"><tr>
<td style="padding:18px;background:${ink};border-radius:14px;text-align:center">
<div style="font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:${accent}">Take $${off} off</div>
<div style="margin-top:8px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:26px;font-weight:800;letter-spacing:.08em;color:#ffffff">${esc(input.discountCode)}</div>
<div style="margin-top:6px;font-size:12px;color:#A9B0BE">Paste it at checkout, or tap below and it is applied for you</div>
</td></tr></table>

${button("Take me back to it", input.recoverUrl, accent)}

<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:26px;border-top:1px solid #EEEAE0">
<tr>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">Free shipping</strong>on every order</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">30-day returns</strong>no questions</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${headInk};font-size:13px">Secure checkout</strong>Apple&nbsp;Pay &amp; card</td>
</tr></table>

<p style="margin:22px 0 0;font-size:12px;line-height:1.6;color:#A3A79E;text-align:center">
This is the last one we send about this cart. Changed your mind? Ignore it and we will leave you alone.
</p>`,
    `$${off} off ${name}, still in your cart`,
  );
}

/**
 * The come-back email: an abandoned cart, a fixed dollar code the caller has
 * already created, the lines she left and the picture of the thing.
 *
 * No db and no order id, because there is no order. Same shape as
 * sendAbandonEmail: returns the send result rather than throwing, since
 * this runs on a schedule with nobody watching.
 */
export async function sendComebackEmail(
  env: Env,
  input: ComebackInput,
): Promise<{ ok: true; id: string } | { ok: false; reason: string }> {
  const from = input.fromAddress || "orders@resend.dev";
  const off = Math.round((input.discountOffCents ?? 5000) / 100);
  const guide = reaperProduct(input.productHandle);
  const name = guide?.name ?? input.lines[0]?.label ?? "it";

  const text = [
    input.customerName ? `Hi ${input.customerName},` : `Hi,`,
    ``,
    `You left ${name} in your cart. It is still there, and this code takes $${off} off it.`,
    ``,
    ...input.lines.map((line) => `${line.label} x ${line.quantity} — ${formatMoney(line.lineTotalCents, input.currency)}`),
    ``,
    `Code: ${input.discountCode}`,
    `Pick it up here: ${input.recoverUrl}`,
    ``,
    `This is the last one we send about this cart.`,
  ].join("\n");

  return send(env, {
    from: `${input.storeName} <${from}>`,
    to: input.to,
    replyTo: input.replyTo,
    subject: `$${off} off, if you still want it`,
    html: comebackBody(input),
    text: input.unsubscribeUrl ? `${text}\n\nUnsubscribe: ${input.unsubscribeUrl}${input.postalAddress ? `\n${input.postalAddress}` : ""}` : text,
    headers: input.unsubscribeUrl
      ? { "List-Unsubscribe": `<${input.unsubscribeUrl}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" }
      : undefined,
  });
}

/** The templates with example values, for Settings → Preview. Nothing is sent. */
export function previewEmail(
  kind: string,
  input: { storeName: string; currency: string } & BrandFields,
): string {
  if (isArchiveDomain(input.domain)) {
    const archive = archivePreview(kind);
    if (archive) return archive.html;
  }
  const brand = brandOf(input);
  const accent = input.accentColor || "#E8B33C";
  const ink = input.brandColor || "#16223A";
  // Black Reaper's frame is near-black: headings outside the white card must be light there, never the navy of the generic frame.
  const headInk = input.domain === "blackreaper.us" ? "#F3EEE6" : ink;
  const lines: EmailLine[] = [
    { label: "Garden Buddy + Tool Set", quantity: 1, lineTotalCents: 9999 },
  ];

  if (kind === "shipping") {
    const link = trackingUrl("USPS", "9400100000000000000000");
    return shell(
      brand,
      `<div style="text-align:center;margin:0 0 22px">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">On its way</div>
<h1 style="margin:10px 0 8px;font-size:28px;line-height:1.14;font-weight:800;letter-spacing:-.03em;color:${ink}">It shipped, Alex.</h1>
<p style="margin:0;font-size:15.5px;color:#6E7480">Order <strong style="color:${ink}">MST07380</strong> is on its way with USPS.</p>
</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:${ink};border-radius:14px">
<tr><td style="padding:20px 16px;text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.12em;color:${accent};text-transform:uppercase">Tracking number</div>
<div style="margin-top:8px;font-family:ui-monospace,monospace;font-size:18px;font-weight:800;letter-spacing:.04em;color:#fff">9400 1000 0000 0000 0000 00</div>
</td></tr></table>
${link ? button("Track my parcel", link, accent) : ""}`,
      "",
      false,
    );
  }

  if (kind === "refund") {
    return shell(
      brand,
      `<h1 style="margin:0 0 12px;font-size:26px;font-weight:800;letter-spacing:-.03em;color:${ink}">Your refund is on its way</h1>
<p style="margin:0 0 16px;font-size:15.5px;line-height:1.6;color:#6E7480">Hi Alex, we have refunded <strong style="color:${ink}">${formatMoney(9999, input.currency)}</strong> on order <strong style="color:${ink}">MST07380</strong>.</p>
<p style="margin:0;padding:16px 18px;background:#F7F5F0;border-radius:14px;font-size:14px;line-height:1.65;color:#6E7480">It usually shows on your card within 5&ndash;10 business days. Nothing else is needed from you.</p>`,
      "",
      false,
    );
  }

  if (kind === "abandoned_cart" || kind === "abandoned_checkout") {
    return abandonedBody({
      ...input,
      kind: kind === "abandoned_cart" ? "cart" : "checkout",
      customerName: "Alex",
      lines,
      totalCents: 9999,
      recoverUrl: input.domain ? `https://${input.domain}/` : "#",
      // Preview only. The real send reads the shop's live code out of the
      // database — a hardcoded one errors at checkout, which is worse than
      // sending no code at all.
      discountCode: null,
      discountOffCents: null,
    });
  }

  // The after-delivery set, with sample lines drawn from the real product
  // map so what he previews is the exact wording a customer gets.
  if (kind === "delivered") {
    return deliveredBody({
      ...input,
      customerName: "Alex",
      products: [
        { handle: "black-reaper", label: "The Black Reaper", quantity: 1 },
        { handle: "crawling-zombie", label: "The Crawling Zombie", quantity: 2 },
      ],
    });
  }

  if (kind === "review") {
    return reviewBody({
      ...input,
      customerName: "Alex",
      productHandle: "black-reaper",
      reviewUrl: input.domain ? `https://${input.domain}/pages/black-reaper#reviews` : "#",
    });
  }

  if (kind === "comeback") {
    const reaper = reaperProduct("black-reaper");
    return comebackBody({
      ...input,
      to: "",
      customerName: "Alex",
      fromAddress: null,
      replyTo: null,
      lines: [{ label: reaper?.name ?? "The Black Reaper", quantity: 1, lineTotalCents: 12900 }],
      totalCents: 12900,
      recoverUrl: input.domain ? `https://${input.domain}/cart` : "#",
      // Preview only. The real send is handed a code the caller created.
      discountCode: "COMEBACK30",
      discountOffCents: 3000,
      productHandle: "black-reaper",
    });
  }

  return shell(
    brand,
    `<div style="text-align:center">
<div style="font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:${accent}">Order confirmed</div>
<h1 style="margin:10px 0 8px;font-size:30px;line-height:1.12;font-weight:800;letter-spacing:-.03em;color:${ink}">It's yours, Alex.</h1>
<p style="margin:0 0 26px;font-size:15.5px;line-height:1.6;color:#6E7480">Order <strong style="color:${ink}">MST07380</strong> is paid and we are packing it now.</p>
</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F7F5F0;border-radius:14px">
<tr><td style="padding:18px 20px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="font-size:15.5px;font-weight:700;color:${ink}">Garden Buddy + Tool Set<span style="color:#8C8678;font-weight:600"> &times;1</span></td>
<td width="90" style="text-align:right;font-size:15.5px;font-weight:700;color:${ink}">${formatMoney(9999, input.currency)}</td>
</tr></table>
<div style="height:1px;background:#E6E1D6;margin:14px 0"></div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
<tr><td style="padding:3px 0;color:#6E7480;font-size:14px">Subtotal</td><td style="padding:3px 0;text-align:right;font-size:14px">${formatMoney(9999, input.currency)}</td></tr>
<tr><td style="padding:3px 0;color:#6E7480;font-size:14px">Shipping</td><td style="padding:3px 0;text-align:right;font-size:14px;font-weight:700;color:#2F8A4C">Free</td></tr>
<tr><td style="padding:12px 0 0;font-weight:800;font-size:18px;color:${ink}">Total</td><td style="padding:12px 0 0;text-align:right;font-weight:800;font-size:18px;color:${ink}">${formatMoney(9999, input.currency)}</td></tr>
</table>
</td></tr></table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:18px;background:${ink};border-radius:14px">
<tr><td style="padding:20px 22px">
<div style="font-size:11px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:${accent}">What happens next</div>
<div style="margin-top:8px;font-size:14.5px;line-height:1.65;color:#E7EAF0">We pack it, then we email you a tracking number the moment it leaves. Just reply to this email if anything comes up.</div>
</td></tr></table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:24px;border-top:1px solid #EEEAE0">
<tr>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${ink};font-size:13px">Free shipping</strong>already included</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${ink};font-size:13px">30-day returns</strong>no questions</td>
<td width="33%" style="padding:18px 6px 0;text-align:center;font-size:12px;line-height:1.5;color:#6E7480"><strong style="display:block;color:${ink};font-size:13px">Real people</strong>reply to this email</td>
</tr></table>`,
  );
}
