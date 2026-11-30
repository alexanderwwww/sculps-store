// hey — the agent that lives inside Alex's claude.ai/code tab.
// It types what he said into the chat, presses send, waits for Claude's answer to finish, and hands the
// answer back to the Mac app to read out loud. It is updated live (the app fetches a newer agent.js by itself).
//
// The composer and send-button finders are Aquarius's, which typed into claude.ai for weeks:
//   composer = largest visible [contenteditable=true][role=textbox] / .ProseMirror nearest the bottom
//   send     = button[aria-label="Send message"] (then aria-label*=Send, then type=submit), nearest the composer
// The reply reader does NOT depend on class names: it reads the prose that appears after his own message.
(() => {
  if (window.__hey) return;
  const AGENT_BUILD = 3;
  const MARK = "🎙";
  // Timings can be changed live from version.json (rule 36) without a new build.
  const CFG = () => window.__heyCfg || {};
  const STABLE_MS = () => CFG().stableMs || 3000, STABLE_NO_STOP_MS = () => CFG().stableNoStopMs || 6000, MAX_WAIT_MS = () => CFG().maxWaitMs || 20 * 60 * 1000;

  const post = (m) => {
    if (typeof window.__heyPost === "function") { try { window.__heyPost(m); } catch (e) {} }   // the Chrome extension
    else try { window.webkit.messageHandlers.hey.postMessage(m); } catch (e) { /* not inside the Mac app (tests) */ }
    try { (window.__heyOut || (window.__heyOut = [])).push(m); } catch (e) {}
  };
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };

  /* ---------- the composer and the send button (Aquarius, proven) ---------- */
  function composer() {
    const c = [...document.querySelectorAll('[contenteditable="true"][role="textbox"], div.ProseMirror[contenteditable="true"], [contenteditable="true"], textarea')]
      .filter((el) => el.getBoundingClientRect().width > 100);
    return c.sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom)[0] || null;
  }
  const boxText = (box) => (box ? (box.tagName === "TEXTAREA" ? box.value : box.innerText) : "").trim();
  function sendButton(box) {
    const all = [...document.querySelectorAll('button[aria-label="Send message"], button[aria-label="Send Message"], button[aria-label*="Send" i], button[type="submit"]')];
    const ok = all.filter((b) => !b.disabled && b.getAttribute("aria-disabled") !== "true" && visible(b));
    if (!box || ok.length < 2) return ok[0] || null;
    const r = box.getBoundingClientRect();
    const d = (el) => { const q = el.getBoundingClientRect(); return Math.hypot(q.left - r.right, q.top - r.bottom); };
    return ok.sort((a, b) => d(a) - d(b))[0];
  }
  // A visible "Stop" button means Claude is still working on the answer.
  const stopButton = () => [...document.querySelectorAll("button")].find((b) => /\bstop\b/i.test(b.getAttribute("aria-label") || b.title || "") && visible(b)) || null;

  /* ---------- reading the answer ---------- */
  const PROSE = "p, li, h1, h2, h3, h4, blockquote";
  const norm = (s) => String(s || "").replace(/\s+/g, " ").trim();
  // His own message on the page: the LAST element that holds the start of what was sent, outside the composer.
  function findSent(probe) {
    const box = composer();
    let best = null;
    for (const el of document.querySelectorAll("div, p, span, li")) {
      if (box && (el === box || box.contains(el) || el.contains(box))) continue;
      if (el.closest("[contenteditable]")) continue;
      if (!norm(el.textContent).includes(probe)) continue;
      // deepest element that holds it: skip any element that has a child holding it too
      if ([...el.children].some((c) => norm(c.textContent).includes(probe))) continue;
      best = el; // document order: the last one wins
    }
    return best;
  }
  const after = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
  function proseAfter(sentEl) {
    const box = composer();
    return [...document.querySelectorAll(PROSE)].filter((el) =>
      after(sentEl, el) && !sentEl.contains(el) && !(box && box.contains(el)) && !el.closest("[contenteditable], pre, code") &&
      !(el.parentElement && el.parentElement.closest(PROSE)) && norm(el.textContent).length > 0);
  }
  // What to read out: the block that starts with the 🎙 mark if Claude used it, else the last message block.
  function answerText(blocks, sentEl) {
    if (!blocks.length) return "";
    const marked = blocks.findIndex((el) => norm(el.textContent).startsWith(MARK));
    if (marked >= 0) {
      const first = blocks[marked], box = first.parentElement;
      return blocks.slice(marked).filter((el) => box && box.contains(el)).map((el) => norm(el.textContent)).join("\n");
    }
    const last = blocks[blocks.length - 1];
    // Claude's last message: climb from the last paragraph while the container still holds neither his own
    // message nor a block of tool output.
    let box = last.parentElement;
    while (box && box.parentElement && !box.parentElement.contains(sentEl) && !box.parentElement.querySelector("pre")) box = box.parentElement;
    return blocks.filter((el) => box && box.contains(el)).map((el) => norm(el.textContent)).join("\n");
  }
  const speakable = (t) => String(t || "")
    .replace(new RegExp(MARK, "g"), "")
    .replace(/https?:\/\/\S+/g, "the link")
    .replace(/`([^`]*)`/g, "$1").replace(/[*_#>|]/g, "")
    .replace(/\n{2,}/g, "\n").trim();
  const lang = (t) => ((t.match(/[Ͱ-Ͽἀ-῿]/g) || []).length > (t.match(/[a-z]/gi) || []).length * 0.3 ? "el-GR" : "en-US");

  async function waitAnswer(sentText, sentAt) {
    const probe = norm(sentText).slice(0, 40);
    let sentEl = null, last = "", lastChange = Date.now(), sawStop = false, beat = 0;
    while (Date.now() - sentAt < MAX_WAIT_MS()) {
      await sleep(500);
      if (!sentEl || !sentEl.isConnected) sentEl = findSent(probe);
      if (!sentEl) continue;
      const stop = stopButton(); if (stop) sawStop = true;
      const blocks = proseAfter(sentEl);
      const all = blocks.map((el) => norm(el.textContent)).join("\n");
      if (all !== last) { last = all; lastChange = Date.now(); }
      if (Date.now() - beat > 4000) { beat = Date.now(); post({ type: "status", state: "thinking", text: `thinking… ${Math.round((Date.now() - sentAt) / 1000)}s` }); }
      const quiet = Date.now() - lastChange;
      // claude.ai/code shows a "Stop" button even when idle (seen on Alex's page 30 Nov: stop:true on every
      // report), so a visible Stop cannot block the answer forever: a finished 🎙 part, or long quiet, ends it.
      const done = blocks.length && (
        (!stop && quiet >= (sawStop ? STABLE_MS() : STABLE_NO_STOP_MS())) ||
        (/🎙/.test(all) && quiet >= (CFG().micQuietMs || 4000)) ||
        quiet >= (CFG().hardQuietMs || 15000));
      if (done) {
        const text = speakable(answerText(blocks, sentEl));
        return { ok: true, text, lang: lang(text), blocks: blocks.length, sawStop };
      }
    }
    return { ok: false, text: "", reason: "no answer within 20 minutes" };
  }

  /* ---------- sending ---------- */
  let busy = false;
  const queue = [];
  async function send(spoken) {
    queue.push(String(spoken || "").trim());
    if (busy) return;
    busy = true;
    try {
      while (queue.length) {
        const words = queue.shift(); if (!words) continue;
        const text = `${MARK} ${words}`;
        // Never over Alex's own typing: wait until the box is empty.
        let box = null;
        for (let i = 0; i < 240; i++) {
          box = composer();
          if (box && !boxText(box)) break;
          if (i === 2) post({ type: "status", state: "waiting", text: "waiting: the chat box has text in it" });
          box = null; await sleep(500);
        }
        if (!box) { post({ type: "error", text: "Could not find an empty chat box. Open your chat in hey (⌄)." }); report("no-composer", dumpText()); continue; }
        box.focus();
        if (box.tagName === "TEXTAREA") {
          const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value").set;
          set.call(box, text); box.dispatchEvent(new Event("input", { bubbles: true }));
        } else {
          document.execCommand("insertText", false, text);
          if (!boxText(box).includes(words.slice(0, 20))) box.dispatchEvent(new InputEvent("beforeinput", { inputType: "insertText", data: text, bubbles: true, cancelable: true }));
        }
        if (!boxText(box).includes(words.slice(0, 20))) {
          post({ type: "needKey" }); await sleep(400); box.focus(); document.execCommand("insertText", false, text);
        }
        if (!boxText(box).includes(words.slice(0, 20))) { post({ type: "error", text: "Could not type into the chat." }); report("type-failed", dumpText()); continue; }
        let btn = null;
        for (let i = 0; i < 30 && !btn; i++) { await sleep(100); btn = sendButton(box); }
        const sentAt = Date.now();
        if (btn) btn.click();
        else box.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true }));
        post({ type: "status", state: "sent", text: "sent" });
        await sleep(1500);
        if (boxText(composer()).includes(words.slice(0, 20))) { post({ type: "error", text: "The message did not send." }); report("send-failed", dumpText()); continue; }
        const a = await waitAnswer(text, sentAt);
        if (a.ok) post({ type: "reply", text: a.text, lang: a.lang });
        else { post({ type: "error", text: a.reason }); report("no-answer", dumpText()); }
      }
    } finally { busy = false; }
  }

  /* ---------- telling Claude what the page looks like (his Mac is the only place it can be seen) ---------- */
  function dumpText() {
    const box = composer(), btn = sendButton(box), stop = stopButton();
    const lab = [...document.querySelectorAll("button[aria-label]")].filter(visible).map((b) => b.getAttribute("aria-label")).slice(0, 25);
    return JSON.stringify({
      agent: AGENT_BUILD, url: location.pathname.slice(0, 80),
      composer: box ? `${box.tagName}.${String(box.className).slice(0, 40)} role=${box.getAttribute("role")}` : null,
      send: btn ? btn.getAttribute("aria-label") || btn.type : null, stop: !!stop,
      sendAny: (document.querySelector('button[aria-label*="Send" i], button[type="submit"]') || { getAttribute: () => null }).getAttribute("aria-label"),
      prose: document.querySelectorAll(PROSE).length, buttons: lab,
    });
  }
  const report = (kind, detail) => post({ type: "report", kind, detail: String(detail).slice(0, 1400) });

  let reported = false;
  setInterval(() => { if (!reported && composer()) { reported = true; report("page", dumpText()); } }, 3000);

  window.__hey = { send, dump: () => { const d = dumpText(); report("dump", d); return d; }, state: () => ({ busy, queued: queue.length }), build: AGENT_BUILD,
    _t: { composer, sendButton, stopButton, findSent, proseAfter, answerText, speakable, lang } };
  post({ type: "agent", build: AGENT_BUILD });
})();
