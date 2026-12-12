// ΑΠΟΛΛΩΝ
// THE GENERIC CURSOR (Alex, 24 Nov 2026: "you hardcoded Kraken and made it suck"). One page driver for every venue: it
// knows no site. It finds controls by the words a person sees (exact words, or a pattern of words), fills an input by the
// words of its label, reads label -> number pairs and tables off the page, and refuses anything ambiguous. The words of a
// given site live in x/settings.json (page_words), never here.
// Served by the daytrader worker as part of the page agent (tools/daytrader/src/x.mjs -> window.__scxRun), so it runs in
// the page's own world on every trading tab, reached through the extension's background (DevTools Runtime.evaluate): it
// answers in a BACKGROUND tab, needs no content script, and a change ships with an AGENT_V bump, no reinstall.
// Self-contained on purpose: it is sent as source text (fn.toString()), so it may use nothing from outside but `c` and `H`.
//   H.setValue(el, value)  the React-proof typing of cursor/src/page/hands.js (passed in as source too)
//   H.glide(el, label)     optional: the glass cursor glides there first (content scripts only)
//   H.build, H.v           what to report on ping
// Commands: ping, controls, inputs, query, click, fill, read, values, tables, clear.
export async function genericCursor(c, H) {
  H = H || {};
  const txt = (e) => (e ? (e.innerText || e.textContent || (e.getAttribute && e.getAttribute("aria-label")) || "").replace(/\s+/g, " ").trim() : "");
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const visible = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  // really shown to a person: has a size, not hidden or see-through, and (onScreen) inside the window and not covered
  const shown = (e, onScreen = true) => {
    const r = e.getBoundingClientRect(); if (!r.width || !r.height) return false;
    const st = getComputedStyle(e); if (st.visibility !== "visible" || +st.opacity < 0.05) return false;
    if (!onScreen) return true;
    if (r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return false;
    const h = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)));
    return !!h && (h === e || e.contains(h) || h.contains(e));
  };
  const describe = (e) => { const r = e.getBoundingClientRect();
    return { tag: e.tagName.toLowerCase(), text: txt(e).slice(0, 160), aria: e.getAttribute("aria-label"), role: e.getAttribute("role"), testid: e.getAttribute("data-testid") || e.getAttribute("data-name"),
      value: "value" in e && e.tagName !== "BUTTON" ? String(e.value).slice(0, 60) : undefined, checked: e.type === "checkbox" ? e.checked : undefined, selected: e.getAttribute("aria-selected") || undefined,
      disabled: !!e.disabled || e.getAttribute("aria-disabled") === "true" || undefined, inForm: !!e.closest("form") || undefined, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }; };
  const num = (s) => { const m = String(s).replace(/[−–]/g, "-").match(/-?\$?\s*-?[\d,]*\.?\d+/); if (!m) return null; const v = parseFloat(m[0].replace(/[$,\s]/g, "")); return isFinite(v) ? v : null; };
  const nums = (s) => (String(s).replace(/[−–]/g, "-").match(/-?[\d,]*\.?\d+/g) || []).map((x) => parseFloat(x.replace(/,/g, ""))).filter((v) => isFinite(v));
  const re = (p) => new RegExp(p, "i");
  // the root to look in: the LAST shown element matching `within` (the dialog on top), or the page
  const rootOf = (within) => { if (!within) return document; const all = [...document.querySelectorAll(within)].filter((x) => shown(x, false)); if (!all.length) throw new Error(`no "${within}" on the page`); return all[all.length - 1]; };
  const CLICKABLE = 'button,[role="button"],[role="tab"],[role="switch"],[role="checkbox"],[role="option"],[role="menuitem"],label,a,span,div';
  // By words: exact text (text) or a pattern (match), the innermost element only, really shown, and never a guess between
  // two: more than one hit is refused.
  const findBy = (want, root) => {
    const ok = typeof want === "string" ? (t) => t.toLowerCase() === want.replace(/\s+/g, " ").trim().toLowerCase() : (t) => want.test(t);
    const hits = [...root.querySelectorAll(CLICKABLE)].filter((e) => ok(txt(e))).filter((e, _, a) => !a.some((o) => o !== e && e.contains(o))).filter((e) => shown(e));
    if (hits.length > 1) throw new Error(`"${want.source || want}" matches ${hits.length} controls: ${hits.slice(0, 4).map((h) => `"${txt(h).slice(0, 30)}"`).join(", ")}`);
    return hits[0] || null;
  };
  // rows (table rows or ARIA rows) that show every one of `words`: a number word matches any number in the row
  const rowsWith = (words) => [...document.querySelectorAll('tr,[role="row"]')].filter((r) => shown(r, false)).filter((r) => {
    const t = txt(r), ns = nums(t);
    return words.every((w) => { const n = typeof w === "number" ? w : /^-?[\d,]*\.?\d+$/.test(String(w).trim()) ? parseFloat(String(w).replace(/,/g, "")) : null;
      return n != null ? ns.some((v) => Math.abs(v - n) <= Math.abs(n) * 1e-6 + 1e-9) : new RegExp(`(^|[^A-Za-z])${String(w).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^A-Za-z]|$)`, "i").test(t); });
  });
  const DANGER = 'table,tr,[role="row"],[class*="position" i]';
  const FORBID = /withdraw|transfer|deposit|settings|security|api key|password|log ?out|sign ?out|funding|earn|stake|convert/i;
  const press = (e, pointer) => {
    const a = e.closest("a"), href = a ? a.getAttribute("href") : e.getAttribute("href");
    if (FORBID.test(txt(e) + " " + (e.getAttribute("aria-label") || "")) || /withdraw|transfer|deposit|settings|security|funding/i.test(href || "")) throw new Error(`refused to press "${txt(e).slice(0, 40)}"`);
    if (href && !/^(#|javascript:)/.test(href)) throw new Error(`refused to follow a link "${txt(e).slice(0, 40)}"`);
    if (!pointer) { e.click(); return; }
    // what a mouse sends (tab strips that select on pointer down ignore a bare click)
    const r = e.getBoundingClientRect(), o = { bubbles: true, cancelable: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, buttons: 1, pointerType: "mouse", isPrimary: true, pointerId: 1 };
    e.dispatchEvent(new PointerEvent("pointerdown", o)); e.dispatchEvent(new MouseEvent("mousedown", o));
    e.dispatchEvent(new PointerEvent("pointerup", { ...o, buttons: 0 })); e.dispatchEvent(new MouseEvent("mouseup", { ...o, buttons: 0 })); e.dispatchEvent(new MouseEvent("click", { ...o, buttons: 0 }));
  };
  // the input that belongs to a label: label for / aria-labelledby / inside / the first real field after it in the page
  const FIELD = 'input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=range]),textarea,[contenteditable="true"]';
  const inputFor = (l) => {
    if (!l) return null; if (l.control && l.control.matches(FIELD)) return l.control;
    const lab = l.closest("label") || l; if (lab.htmlFor) { const x = document.getElementById(lab.htmlFor); if (x) return x; }
    if (l.id) { const x = document.querySelector(`[aria-labelledby~="${CSS.escape(l.id)}"]`); if (x) return x; }
    const inside = lab.querySelector && lab.querySelector(FIELD); if (inside) return inside;
    for (const f of document.querySelectorAll(FIELD)) if (l.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING && visible(f)) return f;
    return null;
  };
  const labelOf = (i) => { const l = (i.labels && i.labels[0]) || (i.getAttribute("aria-labelledby") && document.getElementById(i.getAttribute("aria-labelledby").split(" ")[0]));
    return txt(l) || i.getAttribute("aria-label") || i.getAttribute("placeholder") || ""; };
  const POPUP = '[role="dialog"],[role="alertdialog"],[aria-modal="true"],[class*="modal" i],[class*="popup" i],[class*="cookie" i],[class*="banner" i],[id*="cookie" i]';
  const DISMISS = /^(×|✕|x|close|dismiss|got it|ok|okay|accept|accept all|allow all|i agree|agree|continue|no thanks|not now|maybe later|skip|later|understood)$/i;
  const TRADEWORD = /\b(buy|sell|long|short|place|order|trade|close position|withdraw|transfer|deposit|confirm)\b/i;
  const clearPopups = () => { const out = [];
    for (const box of [...document.querySelectorAll(POPUP)].filter((b) => shown(b, false))) {
      if (TRADEWORD.test(txt(box).slice(0, 400))) continue; // a trade confirmation: never dismissed here
      const b = [...box.querySelectorAll('button,[role="button"],a,[aria-label]')].find((x) => shown(x) && (DISMISS.test(txt(x)) || /close|dismiss/i.test(x.getAttribute("aria-label") || "")));
      if (b) { try { press(b); out.push(txt(box).slice(0, 60)); } catch (e) {} }
    } return out; };
  const glide = async (e, label) => { if (H.glide) { try { await H.glide(e, label); } catch (x) {} } };

  switch (c.type) {
    case "ping": return { ok: true, cursor: "generic", v: H.v, build: H.build, host: location.host, url: location.pathname + location.search, tabInFront: !document.hidden };
    case "controls": return { url: location.pathname, controls: [...rootOf(c.within).querySelectorAll('button,[role="button"],[role="tab"],[role="switch"],[role="checkbox"],input,select,label')].filter(visible).slice(0, +c.max || 250).map(describe) };
    case "inputs": return { url: location.pathname, inputs: [...rootOf(c.within).querySelectorAll(FIELD)].filter(visible).map((i) => ({ label: labelOf(i), ...describe(i) })) };
    case "query": return { url: location.pathname, els: [...document.querySelectorAll(c.selector || "input")].slice(0, +c.max || 40).map(describe) };
    case "read": {
      const all = [...document.querySelectorAll(c.selector || "main")].filter((x) => shown(x, false)), e = c.last ? all[all.length - 1] : all[0];
      if (!e) return { error: `no "${c.selector}" on the page`, count: 0 };
      const full = e.innerText || e.textContent || "", max = +c.max || 8000;
      return { count: all.length, length: full.length, truncated: full.length > max, text: full.slice(0, max) };
    }
    case "clear": return { cleared: clearPopups() };
    // every short caption on the page with the number printed beside it ({label, value}), and every control whose whole
    // text is an amount of money (the account balance is often a button: "4,951.38 USD"), top of the page first
    case "values": {
      const out = [], seen = new Set();
      for (const el of document.querySelectorAll("span,div,dt,dd,th,td,label,p,button")) {
        if (el.children.length > 2 || !visible(el)) continue;
        const t = txt(el); if (!t || t.length > 40 || /\d/.test(t)) continue;
        let v = null;
        for (let s = el.nextElementSibling, i = 0; s && i < 2 && v == null; s = s.nextElementSibling, i++) { const n = txt(s); if (n.length < 40 && /\d/.test(n)) v = num(n); }
        if (v == null && el.parentElement && el.parentElement.children.length <= 4) { const rest = txt(el.parentElement).replace(t, "").trim(); if (rest.length < 40 && /\d/.test(rest)) v = num(rest); }
        if (v == null || seen.has(t + v)) continue; seen.add(t + v);
        out.push({ label: t.replace(/:$/, ""), value: v, inForm: !!el.closest("form"), top: Math.round(el.getBoundingClientRect().top) });
      }
      const MONEY = /^(\$\s?-?[\d,]+(\.\d+)?|-?[\d,]+\.\d{2}\s*(USD|USDC|USDT)|\$\s?-?[\d,]+(\.\d+)?\s*(USD|USDC)?)$/i;
      const money = [...document.querySelectorAll('button,[role="button"],a,span,div')].filter((e) => e.children.length <= 2 && visible(e) && MONEY.test(txt(e)))
        .filter((e, _, a) => !a.some((o) => o !== e && e.contains(o) && txt(o) === txt(e)))
        .map((e) => ({ text: txt(e), value: num(txt(e)), control: e.matches('button,[role="button"],a'), inForm: !!e.closest("form"), top: Math.round(e.getBoundingClientRect().top) }))
        .sort((a, b) => a.top - b.top);
      return { url: location.pathname, values: out, money };
    }
    // every shown table / ARIA grid: header cells and body rows as text; plus the "No open ..." captions (an empty list
    // says so in words, which is different from "cannot tell")
    case "tables": {
      const tables = [];
      for (const t of document.querySelectorAll('table,[role="table"],[role="grid"]')) {
        if (!shown(t, false)) continue;
        const rows = [...t.querySelectorAll('tr,[role="row"]')].map((r) => [...r.querySelectorAll('th,td,[role="columnheader"],[role="cell"],[role="gridcell"]')].map(txt)).filter((r) => r.length);
        if (rows.length) tables.push({ headers: rows[0], rows: rows.slice(1) });
      }
      const notes = [...document.querySelectorAll("div,span,p,td")].filter((e) => e.children.length === 0 && visible(e) && /^no (open )?[a-z ]{3,30}\.?$/i.test(txt(e))).map(txt);
      return { url: location.pathname, tables, notes };
    }
    case "click": {
      const root = rootOf(c.within);
      let e = null;
      if (c.row) { // a control inside the ONE row that shows all of c.row's words (an order's Cancel, a position's Close)
        const rows = rowsWith(c.row); if (rows.length > 1 && !c.first) return { error: `${rows.length} rows show ${JSON.stringify(c.row)}: refusing to guess` };
        if (!rows.length) return { error: `no row shows ${JSON.stringify(c.row)}` };
        const want = c.match ? re(c.match) : String(c.text || "");
        e = [...rows[0].querySelectorAll('button,[role="button"],a,span,div')].filter((b) => (typeof want === "string" ? txt(b).toLowerCase() === want.toLowerCase() : want.test(txt(b))))
          .filter((b, _, a) => !a.some((o) => o !== b && b.contains(o)))[0] || null;
        if (!e) return { error: `no "${c.match || c.text}" in the row showing ${JSON.stringify(c.row)}` };
      } else if (c.point) {
        e = document.elementFromPoint(+c.point[0], +c.point[1]); if (e) e = e.closest('button,[role="button"],[role="tab"],a,label,input') || e;
      } else e = c.selector ? root.querySelector(c.selector) : findBy(c.match ? re(c.match) : String(c.text || ""), root);
      let cleared = [];
      if (!e && !c.row) { cleared = clearPopups(); if (cleared.length) { await wait(400); e = c.selector ? root.querySelector(c.selector) : findBy(c.match ? re(c.match) : String(c.text || ""), root); } }
      if (!e) return { error: `no "${c.match || c.text || c.selector}" on the page`, cleared, controls: [...root.querySelectorAll('button,[role="button"],[role="tab"],label')].filter(visible).slice(0, 80).map((x) => txt(x).slice(0, 40)) };
      if (c.expect && !re(c.expect).test(txt(e))) return { error: `that is "${txt(e).slice(0, 60)}", not ${c.expect}`, found: describe(e) };
      if (!c.allowRow && !c.row && e.closest(DANGER) && /^(market|limit|reverse|close|buy|sell|long|short|cancel)\b/i.test(txt(e))) return { error: `refused "${txt(e).slice(0, 40)}": it sits in a list or positions row (pass allowRow to mean it)` };
      if (e.disabled || e.getAttribute("aria-disabled") === "true") return { error: `"${txt(e).slice(0, 40)}" is disabled`, found: describe(e) };
      await glide(e, c.label || txt(e).slice(0, 40));
      press(e, !!c.pointer); await wait(+c.wait || 400);
      return { clicked: describe(e), cleared };
    }
    case "fill": {
      const root = rootOf(c.within);
      let e = c.selector ? root.querySelector(c.selector) : null;
      if (!e && (c.label || c.labelMatch)) {
        const want = c.labelMatch ? re(c.labelMatch) : null, exact = String(c.label || "").replace(/\s+/g, " ").trim().toLowerCase();
        const caps = [...root.querySelectorAll("label,span,div,p")].filter((x) => x.children.length <= 1 && visible(x)).filter((x) => (want ? want.test(txt(x)) : txt(x).toLowerCase() === exact))
          .filter((x, _, a) => !a.some((o) => o !== x && x.contains(o)));
        const ins = [...new Set(caps.map(inputFor).filter(Boolean))];
        if (ins.length > 1) return { error: `${ins.length} boxes are labelled ${c.labelMatch || c.label}: ${caps.slice(0, 4).map((x) => `"${txt(x)}"`).join(", ")}` };
        e = ins[0] || null;
      }
      if (!e) return { error: `no input for ${c.selector || c.labelMatch || c.label}` };
      if (e.readOnly || e.disabled) return { error: `the box for ${c.selector || c.labelMatch || c.label} is read-only or disabled`, found: describe(e) };
      await glide(e, c.label || String(c.value));
      if (e.isContentEditable) { e.focus(); const sel = getSelection(), r = document.createRange(); r.selectNodeContents(e); sel.removeAllRanges(); sel.addRange(r);
        if (!document.execCommand("insertText", false, String(c.value))) e.textContent = String(c.value); e.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: String(c.value) })); }
      else if (H.setValue) H.setValue(e, String(c.value));
      else { const set = Object.getOwnPropertyDescriptor(e.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype, "value").set; set.call(e, String(c.value)); e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); }
      await wait(+c.wait || 400);
      const now = (e.isContentEditable ? e.innerText : e.value || "").trim(), want = String(c.value).trim(), a = num(now), b = num(want);
      const stuck = now === want || (b != null && a != null && Math.abs(a - b) <= Math.abs(b) * 1e-9 + 1e-12) || (e.isContentEditable && now.includes(want));
      if (!stuck) return { error: `typed "${want}" but the box shows "${now.slice(0, 60)}"`, filled: describe(e) };
      return { filled: { ...describe(e), label: labelOf(e), value: now.slice(0, 200) } };
    }
  }
  return { error: `unknown command ${c.type} (generic cursor)` };
}
