import { useEffect, useState } from "react";

/**
 * The Black Friday box (Alex, 28 Nov 2026): "2 options: get 2 items and get
 * 50% off the full order, or get 25% off, code CHROME FRIDAY … add your email
 * and phone … every single session of a new customer, an option box when you
 * enter the website."
 *
 * - Shown once per browser session (sessionStorage `ma_bf_seen_v1`), never again
 *   in this browser once claimed (localStorage `ma_bf_claimed_v1`).
 * - The loader only renders it while both codes are live, and never to a
 *   signed-in customer, the owner, or a bot.
 * - The code shown is the server's answer from /archive/api/bf-claim; the
 *   discount itself is enforced by priceCart at the bag, checkout and Stripe.
 * - The code is also left for the checkout's code box (sessionStorage
 *   `co-code`), so it goes on by itself at checkout.
 */
type Offer = "two" | "all";
const SEEN = "ma_bf_seen_v1";
const CLAIMED = "ma_bf_claimed_v1";

export function BlackFridayBox({ query, endsAt }: { query: string; endsAt: string }) {
  const [open, setOpen] = useState(false);
  const [offer, setOffer] = useState<Offer | null>(null);
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [code, setCode] = useState<{ code: string; offer: Offer } | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let skip = false;
    try {
      skip = localStorage.getItem(CLAIMED) === "1" || sessionStorage.getItem(SEEN) === "1";
    } catch {}
    if (skip || Date.parse(endsAt) <= Date.now()) return;
    const t = setTimeout(() => {
      setOpen(true);
      try { sessionStorage.setItem(SEEN, "1"); } catch {}
    }, 1200);
    return () => clearTimeout(t);
  }, [endsAt]);

  const close = () => setOpen(false);

  const submit = async (e: { preventDefault: () => void }) => {
    e.preventDefault();
    if (busy) return;
    if (!offer) { setErr("Choose your offer."); return; }
    if (!email.trim() && !phone.trim()) { setErr("Enter your email or phone number."); return; }
    setErr("");
    setBusy(true);
    try {
      const body = new URLSearchParams({ offer, email, phone });
      const r = await fetch("/archive/api/bf-claim" + query, {
        method: "POST",
        headers: { "content-type": "application/x-www-form-urlencoded" },
        body,
      });
      const j = (await r.json()) as { ok: boolean; code?: string; offer?: Offer; reason?: string };
      if (j.ok && j.code) {
        setCode({ code: j.code, offer: j.offer ?? offer });
        try {
          localStorage.setItem(CLAIMED, "1");
          localStorage.setItem("ma_welcome_v1", "1");
          sessionStorage.setItem("co-code", j.code);
        } catch {}
      } else setErr(j.reason || "Check your email or phone number.");
    } catch {
      setErr("Check your connection and try again.");
    }
    setBusy(false);
  };

  const copy = async () => {
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code.code);
    } catch {
      const el = document.createElement("textarea");
      el.value = code.code;
      document.body.appendChild(el);
      el.select();
      try { document.execCommand("copy"); } catch {}
      el.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  if (!open) return null;

  const serif = "Georgia,'Times New Roman',serif";
  const sans = "Arial,Helvetica,sans-serif";
  const input: React.CSSProperties = {
    width: "100%", height: 46, padding: "0 14px", marginBottom: 10, border: "1px solid #3a3a3a", borderRadius: 0,
    background: "#0d0d0d", color: "#fff", fontSize: 15, fontFamily: sans, boxSizing: "border-box", outline: "none",
  };
  const card = (on: boolean): React.CSSProperties => ({
    flex: 1, minWidth: 0, textAlign: "left", cursor: "pointer", padding: "16px 14px 15px",
    border: on ? "1.5px solid #fff" : "1px solid #3a3a3a", background: on ? "#fff" : "transparent",
    color: on ? "#000" : "#fff", fontFamily: sans, transition: "background .15s,color .15s,border-color .15s",
  });

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Black Friday"
      className="ma-bf-box"
      onClick={close}
      style={{ position: "fixed", inset: 0, zIndex: 9999, background: "rgba(0,0,0,.62)", display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{ position: "relative", width: "100%", maxWidth: 460, maxHeight: "calc(100vh - 32px)", overflowY: "auto", background: "#000", color: "#fff", boxShadow: "0 30px 80px rgba(0,0,0,.5)", padding: "30px clamp(18px, 5vw, 26px) 24px", fontFamily: sans }}
      >
        <button type="button" aria-label="Close" onClick={close} style={{ position: "absolute", top: 10, right: 12, border: 0, background: "transparent", fontSize: 24, lineHeight: 1, cursor: "pointer", color: "#888" }}>×</button>
        <div style={{ textAlign: "center" }}>
          <img src="/archive-logo-script.png" alt="Mysterious Archive" style={{ width: 190, maxWidth: "60%", height: "auto", filter: "invert(1)" }} />
          <div style={{ fontFamily: serif, fontSize: "clamp(25px, 7.2vw, 34px)", letterSpacing: ".14em", whiteSpace: "nowrap", margin: "12px 0 4px", lineHeight: 1.1 }}>BLACK FRIDAY</div>
          <div style={{ fontSize: 10, letterSpacing: ".22em", color: "#9a9a9a", textTransform: "uppercase" }}>
            {code ? "Your code is ready" : "Choose your offer"}
          </div>
        </div>

        {code ? (
          <div style={{ textAlign: "center", marginTop: 22 }}>
            <p style={{ fontFamily: serif, fontSize: 19, margin: "0 0 16px" }}>
              {code.offer === "two" ? "50% off your whole order with any 2 pieces." : "25% off everything."}
            </p>
            <div style={{ display: "flex", alignItems: "stretch", justifyContent: "center", gap: 0 }}>
              <div style={{ padding: "13px clamp(12px, 3.5vw, 20px)", border: "1.5px dashed #fff", borderRight: 0, fontSize: "clamp(16px, 4.6vw, 22px)", letterSpacing: ".12em", fontWeight: 700, whiteSpace: "nowrap" }}>{code.code}</div>
              <button type="button" onClick={copy} style={{ border: "1.5px solid #fff", background: "#fff", color: "#000", padding: "0 16px", fontSize: 12, letterSpacing: ".16em", textTransform: "uppercase", cursor: "pointer", fontWeight: 700, minWidth: 80 }}>
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            <p style={{ fontSize: 12, color: "#9a9a9a", margin: "14px 0 0", letterSpacing: ".04em" }}>Use it at checkout. Ends Monday 30 Nov, 11:59 PM ET.</p>
            <button type="button" onClick={close} style={{ marginTop: 20, width: "100%", height: 48, border: "1px solid #fff", background: "transparent", color: "#fff", fontSize: 13, letterSpacing: ".2em", textTransform: "uppercase", cursor: "pointer" }}>Shop the archive</button>
          </div>
        ) : (
          <form onSubmit={submit} style={{ marginTop: 20 }}>
            <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
              <button type="button" aria-pressed={offer === "two"} onClick={() => { setOffer("two"); setErr(""); }} style={card(offer === "two")}>
                <span style={{ display: "block", fontSize: 10, letterSpacing: ".16em", textTransform: "uppercase", opacity: 0.7 }}>Buy any 2 pieces</span>
                <span style={{ display: "block", fontFamily: serif, fontSize: 30, margin: "8px 0 2px", lineHeight: 1 }}>50% off</span>
                <span style={{ display: "block", fontSize: 12, lineHeight: 1.35 }}>your whole order</span>
              </button>
              <button type="button" aria-pressed={offer === "all"} onClick={() => { setOffer("all"); setErr(""); }} style={card(offer === "all")}>
                <span style={{ display: "block", fontSize: 10, letterSpacing: ".16em", textTransform: "uppercase", opacity: 0.7 }}>Everything</span>
                <span style={{ display: "block", fontFamily: serif, fontSize: 30, margin: "8px 0 2px", lineHeight: 1 }}>25% off</span>
                <span style={{ display: "block", fontSize: 12, lineHeight: 1.35 }}>code CHROMEFRIDAY</span>
              </button>
            </div>
            {/* Email OR phone (Alex: "they must give either email or phone"): either one unlocks; both are kept if both are typed. */}
            <input type="email" name="email" placeholder="Email address" value={email} onChange={(e) => { setEmail(e.target.value); setErr(""); }} autoComplete="email" style={{ ...input, marginBottom: 0 }} />
            <div aria-hidden="true" style={{ display: "flex", alignItems: "center", gap: 10, margin: "7px 0", color: "#8a8a8a", fontSize: 10, letterSpacing: ".22em", textTransform: "uppercase" }}>
              <span style={{ flex: 1, height: 1, background: "#262626" }} />or<span style={{ flex: 1, height: 1, background: "#262626" }} />
            </div>
            <input type="tel" name="phone" placeholder="Phone number" value={phone} onChange={(e) => { setPhone(e.target.value); setErr(""); }} autoComplete="tel" style={{ ...input, marginBottom: 14 }} />
            {err ? <p role="alert" style={{ color: "#ff8a8a", fontSize: 13, margin: "0 0 12px", textAlign: "center" }}>{err}</p> : null}
            <button type="submit" disabled={busy} style={{ width: "100%", height: 50, border: 0, background: "#fff", color: "#000", fontSize: 13, fontWeight: 700, letterSpacing: ".2em", textTransform: "uppercase", cursor: busy ? "default" : "pointer", opacity: busy ? 0.6 : 1 }}>
              {busy ? "…" : "Unlock my code"}
            </button>
            <p style={{ fontSize: 11, color: "#8a8a8a", textAlign: "center", margin: "12px 0 0", lineHeight: 1.5 }}>One code per customer. Unsubscribe anytime.</p>
          </form>
        )}
      </div>
    </div>
  );
}
