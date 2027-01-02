// ΑΠΟΛΛΩΝ
// The hands: act on ONE page element without touching Alex's mouse. Technique (as in Aquarius's hands): React keeps
// the input's value in its own tracker, so the native value setter + a bubbling InputEvent is what makes Kraken's form
// accept a typed value; Kraken's buttons are react-aria "pressables", which treat a plain element.click() as a
// virtual press. Both were proven on the REAL signed-out pro.kraken.com form (test/real-probe.mjs).
import { isForbidden } from "../lib/parse.js";
import { textOf } from "./read.js";

export class Halted extends Error { constructor() { super("halted"); this.halted = true; } }

export function setValue(el, value) {
  if (!el || el.disabled) return false;
  const v = String(value);
  const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const set = Object.getOwnPropertyDescriptor(proto, "value").set;
  const key = (type, k) => el.dispatchEvent(new KeyboardEvent(type, { key: k, bubbles: true, cancelable: true, composed: true }));
  el.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerType: "mouse" }));
  el.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  el.focus();
  el.dispatchEvent(new PointerEvent("pointerup", { bubbles: true, pointerType: "mouse" }));
  el.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
  try { el.select(); } catch {}
  // First the whole number at once (Kraken's price boxes reformat while typing and ate digits key by key: "59500" became
  // "595.0" on 22 Nov 2026). If the box then holds the number, done; otherwise type it key by key.
  const same = () => { const a = parseFloat(String(el.value).replace(/[^0-9.\-]/g, "")), b = parseFloat(v.replace(/[^0-9.\-]/g, "")); return isNaN(b) ? el.value === v : Math.abs(a - b) <= Math.abs(b) * 1e-9 + 1e-12; };
  key("keydown", v.slice(-1)); el.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "insertReplacementText", data: v }));
  set.call(el, v); el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: v })); key("keyup", v.slice(-1)); el.dispatchEvent(new Event("change", { bubbles: true }));
  if (same()) return true;
  // type it the way a keyboard does: one character at a time, each with key + beforeinput + input
  set.call(el, "");
  el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "deleteContentBackward" }));
  let cur = "";
  for (const ch of v) {
    key("keydown", ch);
    el.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "insertText", data: ch }));
    cur += ch; set.call(el, cur);
    el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: ch }));
    key("keyup", ch);
  }
  el.dispatchEvent(new Event("change", { bubbles: true }));
  return same();
}

// Never presses withdraw / transfer / deposit / settings, whatever asks.
export function press(el) {
  if (!el) return false;
  const a = el.closest("a"); const href = a ? a.getAttribute("href") : el.getAttribute("href");
  if (isForbidden(textOf(el) + " " + (el.getAttribute("aria-label") || ""), href)) throw new Error(`refused to press "${textOf(el)}"`);
  if (href && !/^(#|javascript:)/.test(href)) throw new Error(`refused to follow a link "${textOf(el)}"`);
  el.click();
  return true;
}

// Kraken's layout tabs (flexlayout) select on pointer down/up, not on click: send the pair a mouse would.
export function pressTab(el) {
  if (!el) return false;
  const r = el.getBoundingClientRect(); const o = { bubbles: true, cancelable: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0, buttons: 1, pointerType: "mouse", isPrimary: true, pointerId: 1 };
  el.dispatchEvent(new PointerEvent("pointerdown", o)); el.dispatchEvent(new MouseEvent("mousedown", o));
  el.dispatchEvent(new PointerEvent("pointerup", { ...o, buttons: 0 })); el.dispatchEvent(new MouseEvent("mouseup", { ...o, buttons: 0 }));
  el.dispatchEvent(new MouseEvent("click", { ...o, buttons: 0 }));
  return true;
}

export const center = (el) => { const r = el.getBoundingClientRect(); return { x: r.left + Math.min(r.width / 2, 28), y: r.top + r.height / 2 }; };
// In a tab that is not in front Chrome fires timers about once a minute after five minutes, so a wait made of 40 ms ticks
// took minutes (22 Nov 2026, Kraken). Hidden: one timer for the whole wait.
export const wait = (ms, isHalted) => new Promise((res, rej) => {
  const t0 = performance.now(), hidden = typeof document !== "undefined" && document.hidden;
  const tick = () => { if (isHalted && isHalted()) return rej(new Halted()); const left = ms - (performance.now() - t0); if (left <= 0) return res(); setTimeout(tick, hidden ? left : Math.min(40, left)); };
  tick();
});
export async function until(fn, ms, isHalted, every = 120) {
  const t0 = Date.now();
  for (;;) { if (isHalted && isHalted()) throw new Halted(); const v = fn(); if (v) return v; if (Date.now() - t0 > ms) return null; await wait(every, isHalted); }
}
