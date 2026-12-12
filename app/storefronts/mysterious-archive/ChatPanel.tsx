/**
 * The on-page chat behind "Make an offer" (Alex, 4 Dec 2026), built like
 * Vestiaire Collective's chat: white, the piece on top, bubbles, the box to
 * write in at the bottom. A bottom sheet on phones, a side panel on desktop.
 *
 * The customer writes first. Then the chat asks for the number to text back
 * (country picker, United States first, any country allowed) and confirms.
 * Nothing is asked before the message, and there is no account.
 */
import { useEffect, useMemo, useRef, useState } from "react";

type Piece = { variantId: string; title: string; image: string | null };
type Bubble = { from: "ma" | "me"; text: string };
type Stage = "compose" | "phone" | "done";
type Saved = { bubbles: Bubble[]; stage: Stage; draft: string; id: string; token: string };
type Lib = typeof import("libphonenumber-js/min");

const HELLO = "Welcome to Mysterious Archive. Make your offer on this piece, or ask us anything about it.";
const ASK_PHONE = "What is the best number to text you on?";
const GOT_IT = "Got it. We'll text you shortly from our number.";

const SendIcon = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 19V5" />
    <path d="m5 12 7-7 7 7" />
  </svg>
);

export default function ChatPanel({ piece, query, onClose }: { piece: Piece; query: string; onClose: () => void }) {
  const storeKey = `ma_chat_v1_${piece.variantId}`;
  const [bubbles, setBubbles] = useState<Bubble[]>([{ from: "ma", text: HELLO }]);
  const [stage, setStage] = useState<Stage>("compose");
  const [draft, setDraft] = useState(""); // the first message, held until the phone step is done
  const [text, setText] = useState("");
  const [chat, setChat] = useState({ id: "", token: "" });
  const [country, setCountry] = useState("US");
  const [phone, setPhone] = useState("");
  const [trap, setTrap] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lib, setLib] = useState<Lib | null>(null);
  const [shown, setShown] = useState(false);
  const threadRef = useRef<HTMLDivElement | null>(null);
  const sheetRef = useRef<HTMLDivElement | null>(null);
  const textRef = useRef<HTMLTextAreaElement | null>(null);
  const phoneRef = useRef<HTMLInputElement | null>(null);

  // Reopening the chat on the same piece shows the same conversation.
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(storeKey);
      if (raw) {
        const s = JSON.parse(raw) as Saved;
        if (Array.isArray(s.bubbles) && s.bubbles.length) {
          setBubbles(s.bubbles);
          setStage(s.stage);
          setDraft(s.draft ?? "");
          setChat({ id: s.id ?? "", token: s.token ?? "" });
        }
      }
    } catch {}
    void import("libphonenumber-js/min").then(setLib).catch(() => {});
    const t = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(t);
  }, [storeKey]);

  useEffect(() => {
    try {
      const s: Saved = { bubbles, stage, draft, id: chat.id, token: chat.token };
      sessionStorage.setItem(storeKey, JSON.stringify(s));
    } catch {}
  }, [bubbles, stage, draft, chat, storeKey]);

  // Lock the page behind, close on Escape, and tell the rest of the page a chat is open.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const before = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.body.dataset.maChat = "1";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = before;
      delete document.body.dataset.maChat;
    };
  }, [onClose]);

  // Phones: keep the sheet inside the part of the screen the keyboard leaves free.
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return;
    const fit = () => {
      const el = sheetRef.current;
      if (!el) return;
      el.style.setProperty("--ma-vvh", `${Math.round(vv.height)}px`);
      el.style.setProperty("--ma-vvb", `${Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop))}px`);
    };
    fit();
    vv.addEventListener("resize", fit);
    vv.addEventListener("scroll", fit);
    return () => {
      vv.removeEventListener("resize", fit);
      vv.removeEventListener("scroll", fit);
    };
  }, []);

  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [bubbles, stage, error]);

  useEffect(() => {
    if (!text && textRef.current) textRef.current.style.height = "auto";
  }, [text]);

  useEffect(() => {
    if (stage === "phone") phoneRef.current?.focus();
    else textRef.current?.focus({ preventScroll: true });
  }, [stage]);

  const countries = useMemo(() => {
    if (!lib) return [{ iso: "US", name: "United States", dial: "1" }];
    let names: Intl.DisplayNames | null = null;
    try {
      names = new Intl.DisplayNames(["en"], { type: "region" });
    } catch {}
    const all = lib.getCountries().map((iso) => ({ iso: iso as string, name: names?.of(iso) ?? iso, dial: lib.getCountryCallingCode(iso) as string }));
    all.sort((a, b) => a.name.localeCompare(b.name));
    const us = all.find((c) => c.iso === "US");
    return us ? [us, ...all.filter((c) => c.iso !== "US")] : all;
  }, [lib]);
  const dial = countries.find((c) => c.iso === country)?.dial ?? "1";

  const format = (raw: string, iso: string, previous: string) => {
    let digits = raw.replace(/[^\d+]/g, "").replace(/(?!^)\+/g, "");
    // Backspace over a bracket or a space takes the digit before it.
    if (raw.length < previous.length && digits === previous.replace(/[^\d+]/g, "")) digits = digits.slice(0, -1);
    digits = digits.slice(0, 18);
    if (!lib) return { value: digits, iso };
    const typer = new lib.AsYouType(iso as never);
    const value = typer.input(digits);
    // A number typed with its own +code picks its country by itself.
    const found = digits.startsWith("+") ? typer.getCountry() : undefined;
    return { value, iso: found ?? iso };
  };

  const onPhone = (raw: string) => {
    const next = format(raw, country, phone);
    setPhone(next.value);
    if (next.iso !== country) setCountry(next.iso);
    if (error) setError("");
  };

  const post = async (op: string, fields: Record<string, string>) => {
    try {
      const res = await fetch(`/archive/api/${op}${query}`, { method: "POST", body: new URLSearchParams(fields), credentials: "same-origin", headers: { "content-type": "application/x-www-form-urlencoded" } });
      return (await res.json()) as { ok: boolean; reason?: string; field?: string; id?: string; token?: string; phone?: string };
    } catch {
      return { ok: false, reason: "No connection. Tap send again." };
    }
  };

  const sendText = async () => {
    const body = text.trim();
    if (!body || busy) return;
    setError("");
    if (stage === "compose") {
      setDraft(body);
      setText("");
      setBubbles((b) => [...b, { from: "me", text: body }, { from: "ma", text: ASK_PHONE }]);
      setStage("phone");
      return;
    }
    // After the number is in, anything more is added to the same chat.
    setBusy(true);
    const r = await post("chat-more", { id: chat.id, token: chat.token, message: body });
    setBusy(false);
    if (r.ok) {
      setText("");
      setBubbles((b) => [...b, { from: "me", text: body }]);
    } else setError(r.reason ?? "That did not send. Tap send again.");
  };

  const sendPhone = async () => {
    if (busy) return;
    if (lib ? !lib.isValidPhoneNumber(phone, country as never) : phone.replace(/\D/g, "").length < 7) {
      setError("Enter a valid phone number.");
      phoneRef.current?.focus();
      return;
    }
    setBusy(true);
    setError("");
    const r = await post("chat-send", { variantId: piece.variantId, message: draft, phone, country, pageUrl: window.location.href, company: trap });
    setBusy(false);
    if (r.ok) {
      const pretty = r.phone || (phone.startsWith("+") ? phone : `+${dial} ${phone}`);
      setChat({ id: r.id ?? "", token: r.token ?? "" });
      setBubbles((b) => [...b, { from: "me", text: pretty }, { from: "ma", text: GOT_IT }]);
      setStage("done");
    } else {
      setError(r.reason ?? "That did not send. Tap send again.");
    }
  };

  const title = piece.title.replace(/^Chrome Hearts\s*/, "");
  const canFollowUp = stage !== "done" || Boolean(chat.id);

  return (
    <div className={`ma-chat-back${shown ? " is-open" : ""}`} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="ma-chat" role="dialog" aria-modal="true" aria-label="Chat with Mysterious Archive" ref={sheetRef}>
        <div className="ma-chat-grab" aria-hidden="true" />
        <div className="ma-chat-head">
          <strong>Mysterious Archive</strong>
          <button type="button" className="ma-chat-x" onClick={onClose} aria-label="Close chat">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
          </button>
        </div>
        <div className="ma-chat-piece">
          {piece.image && <img src={piece.image} alt="" />}
          <div>
            <span>Chrome Hearts</span>
            <strong>{title}</strong>
          </div>
        </div>

        <div className="ma-chat-thread" ref={threadRef} aria-live="polite">
          {bubbles.map((b, i) => (
            <div key={i} className={`ma-chat-row ma-chat-${b.from}`}>
              <p>{b.text}</p>
            </div>
          ))}
        </div>

        {error && <p className="ma-chat-error" role="alert">{error}</p>}

        {stage === "phone" ? (
          <form className="ma-chat-bar ma-chat-phonebar" onSubmit={(e) => { e.preventDefault(); void sendPhone(); }} noValidate>
            <label className="ma-chat-country">
              <span aria-hidden="true">{country} +{dial}</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
              <select aria-label="Country" value={country} onChange={(e) => { const iso = e.target.value; setCountry(iso); setPhone(format(phone.startsWith("+") ? "" : phone, iso, "").value); setError(""); phoneRef.current?.focus(); }}>
                {countries.map((c) => (
                  <option key={c.iso} value={c.iso}>{c.name} (+{c.dial})</option>
                ))}
              </select>
            </label>
            <input
              ref={phoneRef}
              className="ma-chat-tel"
              type="tel"
              inputMode="tel"
              autoComplete="tel-national"
              name="phone"
              aria-label="Phone number"
              placeholder={country === "US" ? "(201) 555-0123" : "Phone number"}
              value={phone}
              onChange={(e) => onPhone(e.target.value)}
            />
            {/* Not for people: a field only a bot fills in. */}
            <input className="ma-chat-trap" type="text" name="company" tabIndex={-1} autoComplete="off" aria-hidden="true" value={trap} onChange={(e) => setTrap(e.target.value)} />
            <button type="submit" className="ma-chat-send" disabled={busy || !phone} aria-label="Send phone number"><SendIcon /></button>
          </form>
        ) : canFollowUp ? (
          <form className="ma-chat-bar" onSubmit={(e) => { e.preventDefault(); void sendText(); }}>
            <textarea
              ref={textRef}
              rows={1}
              maxLength={1500}
              name="message"
              aria-label="Your message"
              placeholder={stage === "done" ? "Add a message" : "Write your offer or message"}
              value={text}
              onChange={(e) => { setText(e.target.value); if (error) setError(""); e.target.style.height = "auto"; e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`; }}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && window.matchMedia("(hover:hover)").matches) { e.preventDefault(); void sendText(); } }}
            />
            <button type="submit" className="ma-chat-send" disabled={busy || !text.trim()} aria-label="Send message"><SendIcon /></button>
          </form>
        ) : null}
      </div>
    </div>
  );
}
