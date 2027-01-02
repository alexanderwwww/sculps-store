// hey (Chrome extension) — the floating glass bar on claude.ai. He talks, it types into the chat, it answers out loud.
// The agent loop (agent.js, included before this file) types and reads; this file is the bar, the ears and the voice.
// Ears: Chrome's webkitSpeechRecognition (Chrome sends the audio to Google to transcribe). Voice: speechSynthesis.
(() => {
  if (window.top !== window || window.__heyExt) return;
  window.__heyExt = true;
  const CFG = window.__heyCfg || {};
  const BUILD = CFG.build || "0";
  const TEST = !!CFG.test;
  const store = {
    get: (k) => new Promise((r) => { try { chrome.storage.local.get(k, r); } catch (e) { r({}); } }),
    set: (o) => { try { chrome.storage.local.set(o); } catch (e) {} },
  };
  const bg = (m) => { try { chrome.runtime.sendMessage(m).catch(() => {}); } catch (e) {} };
  const report = (kind, detail) => bg({ type: "report", kind, detail: String(detail || "").slice(0, 1400) });

  /* ------------------------------------------------------------------ the bar */
  let host, root, $;
  const state = { on: true, always: false, lang: "en-US", voiceEn: "", voiceEl: "", open: false, x: null, y: 16 };
  function mount() {
    if (host && host.isConnected) return;
    host = document.createElement("div");
    host.id = "hey-bar";
    host.style.cssText = "position:fixed;z-index:2147483646;top:16px;left:50%;width:520px;height:60px;transform:translateX(-50%);";
    root = host.attachShadow({ mode: "open" });
    root.innerHTML = BAR_HTML;
    $ = (id) => root.getElementById(id);
    (document.body || document.documentElement).appendChild(host);
    place();
    $("mic").onclick = (e) => { e.stopPropagation(); talk("click"); };
    $("quit").onclick = (e) => { e.stopPropagation(); close(); };
    $("always").onclick = (e) => { e.stopPropagation(); setAlways(!state.always); };
    $("lang").onclick = (e) => { e.stopPropagation(); state.lang = state.lang === "en-US" ? "el-GR" : "en-US"; store.set({ lang: state.lang }); paint(); if (listening) { stopEars(); startEars(); } };
    $("exp").onclick = (e) => { e.stopPropagation(); state.open = !state.open; paint(); };
    $("menu").onclick = (e) => { e.stopPropagation(); toggleMenu(); };
    $("upd").onclick = (e) => { e.stopPropagation(); if (update && update.zip) window.open(update.zip, "_blank"); };
    // drag anywhere on the bar that is not a control
    $("row").addEventListener("pointerdown", (e) => {
      if (e.target.closest("button")) return;
      const r = host.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
      const move = (m) => { state.x = Math.max(0, Math.min(innerWidth - r.width, m.clientX - dx)); state.y = Math.max(0, Math.min(innerHeight - 60, m.clientY - dy)); place(); };
      const up = () => { removeEventListener("pointermove", move, true); removeEventListener("pointerup", up, true); store.set({ x: state.x, y: state.y }); };
      addEventListener("pointermove", move, true); addEventListener("pointerup", up, true);
    });
    paint();
  }
  function place() {
    if (!host) return;
    if (state.x == null) { host.style.left = "50%"; host.style.transform = "translateX(-50%)"; }
    else { host.style.left = state.x + "px"; host.style.transform = "none"; }
    host.style.top = (state.y ?? 16) + "px";
    host.style.height = state.open ? "340px" : "60px";
  }
  let mode = "idle", lineText = "hey", hint = false, moreText = "", update = null;
  function paint() {
    if (!root) return;
    const b = root.getElementById("body");
    ["idle", "listening", "thinking", "speaking", "needs"].forEach((k) => b.classList.toggle(k, k === mode));
    b.classList.toggle("always", state.always); b.classList.toggle("open", state.open);
    $("line").textContent = lineText; $("line").classList.toggle("hint", hint);
    $("more").textContent = moreText;
    $("build").textContent = "b" + BUILD;
    $("lang").textContent = state.lang === "el-GR" ? "ΕΛ" : "EN";
    $("upd").style.display = update && String(update.build) !== String(BUILD) ? "block" : "none";
    if (update) $("upd").textContent = "build " + update.build + " ↓";
    place();
    host.dataset.state = JSON.stringify({ mode, line: lineText, always: state.always, lang: state.lang, listening, speaking, open: state.open }); // tests read this
  }
  const say = (text, m, isHint) => { lineText = text; if (m) mode = m; hint = !!isHint; paint(); };

  /* the menu: voices (the most natural first) */
  function toggleMenu() {
    const menu = $("vmenu");
    if (menu.style.display === "block") { menu.style.display = "none"; state.open = false; paint(); return; }
    const all = speechSynthesis.getVoices();
    const list = (prefix) => rankVoices(all.filter((v) => v.lang.toLowerCase().startsWith(prefix)));
    const row = (v, key) => `<button class="vo${(state[key] || bestVoice(key === "voiceEl" ? "el-GR" : "en-US", true)?.name) === v.name ? " on" : ""}" data-k="${key}" data-n="${v.name.replace(/"/g, "&quot;")}">${v.name} <small>${v.lang}${v.localService ? "" : " · natural"}</small></button>`;
    menu.innerHTML = `<div class="mh">English voice</div>${list("en").slice(0, 8).map((v) => row(v, "voiceEn")).join("") || "<div class=mh>none</div>"}
      <div class="mh">Ελληνική φωνή</div>${list("el").slice(0, 6).map((v) => row(v, "voiceEl")).join("") || "<div class=mh>none on this Chrome</div>"}
      <div class="mh">hey ext build ${BUILD} · ⌘ Caps Lock or ${CFG.cmdKey || "the Chrome shortcut"} to talk</div>`;
    menu.querySelectorAll("button.vo").forEach((b) => b.onclick = (e) => {
      e.stopPropagation(); state[b.dataset.k] = b.dataset.n; store.set({ [b.dataset.k]: b.dataset.n });
      speakNow(b.dataset.k === "voiceEl" ? "Γεια σου, είμαι η φωνή σου." : "Hi, this is how I sound.", b.dataset.k === "voiceEl" ? "el-GR" : "en-US");
      toggleMenu(); toggleMenu();
    });
    menu.style.display = "block"; state.open = true; paint();
  }

  /* ------------------------------------------------------------------ the voice */
  // Natural first: Google's network voices ("Google US English", "Google UK English Female", Greek), then Apple's
  // enhanced ones, then anything local.
  function rankVoices(vs) {
    const score = (v) => (/^Google/.test(v.name) ? 100 : 0) + (!v.localService ? 40 : 0) + (/enhanced|premium|natural|neural/i.test(v.name) ? 30 : 0)
      + (/US English|UK English Female|Samantha|Melina/i.test(v.name) ? 10 : 0) + (v.default ? 1 : 0);
    return vs.slice().sort((a, b) => score(b) - score(a));
  }
  function bestVoice(lang, ignoreChoice) {
    const all = speechSynthesis.getVoices();
    const key = lang.startsWith("el") ? "voiceEl" : "voiceEn";
    if (!ignoreChoice && state[key]) { const v = all.find((x) => x.name === state[key]); if (v) return v; }
    return rankVoices(all.filter((v) => v.lang.toLowerCase().replace("_", "-").startsWith(lang.slice(0, 2).toLowerCase())))[0] || null;
  }
  // Chrome cuts a long utterance off after ~15 s, so the answer is spoken sentence by sentence.
  function chunks(text) {
    const out = [];
    for (const para of String(text).split(/\n+/)) {
      const parts = para.match(/[^.!?;·…]+[.!?;·…]*\s*/g) || [para];
      let cur = "";
      for (const s of parts) { if ((cur + s).length > 200 && cur) { out.push(cur.trim()); cur = ""; } cur += s; }
      if (cur.trim()) out.push(cur.trim());
    }
    return out.filter(Boolean);
  }
  let speaking = false, speakId = 0, spokenText = "";
  function stopSpeaking() { speakId++; speaking = false; try { speechSynthesis.cancel(); } catch (e) {} paint(); }
  function speakNow(text, lang, done) {
    stopSpeaking();
    const id = ++speakId, parts = chunks(text);
    spokenText = text.toLowerCase();
    speaking = true; paint();
    host && (host.dataset.lastSpoken = text.slice(0, 300));
    host && (host.dataset.chunks = String(parts.length));
    const v = bestVoice(lang);
    let i = 0;
    const next = () => {
      if (id !== speakId) return;
      if (i >= parts.length) { speaking = false; paint(); done && done(); return; }
      const u = new SpeechSynthesisUtterance(parts[i++]);
      u.lang = v ? v.lang : lang; if (v) u.voice = v; u.rate = CFG.rate || 1.0; u.pitch = 1.0;
      u.onend = () => setTimeout(next, 60);
      u.onerror = () => setTimeout(next, 60);
      if (TEST && CFG.fakeSpeakMs) { host.dataset.spokenChunks = (host.dataset.spokenChunks || "") + "|" + u.text; setTimeout(u.onend, CFG.fakeSpeakMs); return; }
      speechSynthesis.speak(u);
    };
    next();
  }
  function answer(text, lang) {
    moreText = text;
    say(text.split("\n")[0] || "…", "speaking");
    // In always-listen the ears stay on while it talks, so he can cut in (it ignores its own words).
    speakNow(text, lang, () => {
      say(state.always ? "listening…" : `hey · ⌘ Caps Lock to talk`, state.always ? "listening" : "idle");
      if (state.always && !listening) startEars();
    });
  }

  /* ------------------------------------------------------------------ the ears */
  let rec = null, listening = false, heard = "", quiet = 0, denied = false, oneShot = false;
  const SR = () => (TEST && window.__heyFakeSR) || window.webkitSpeechRecognition || window.SpeechRecognition;
  // Is this what hey itself is saying (the speakers into the mic)? Then it is not him.
  const isEcho = (t) => {
    if (!speaking) return false;
    const w = t.toLowerCase().split(/\s+/).filter((x) => x.length > 2);
    if (!w.length) return true;
    return w.filter((x) => spokenText.includes(x)).length / w.length >= 0.6;
  };
  function startEars() {
    const S = SR();
    if (!S) { say("This Chrome has no speech recognition.", "needs", true); return; }
    if (rec) return;
    denied = false; heard = "";
    rec = new S(); rec.continuous = true; rec.interimResults = true; rec.lang = state.lang;
    rec.onresult = (e) => {
      let t = ""; for (let i = 0; i < e.results.length; i++) t += e.results[i][0].transcript + " ";
      t = t.trim(); if (!t) return;
      if (isEcho(t)) return;
      if (speaking) stopSpeaking();          // he talked over it: it stops at once
      heard = t; say(t, "listening");
      clearTimeout(quiet); quiet = setTimeout(finish, CFG.quietMs || 1500);
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") { denied = true; say("Allow the microphone for claude.ai (the icon in the address bar), then press ⌘ Caps Lock again.", "needs", true); report("mic-denied", e.error); }
      else if (e.error !== "no-speech" && e.error !== "aborted") report("ears-error", e.error);
    };
    // Chrome ends a session after a while of silence: start again while he still wants to be heard.
    rec.onend = () => { const r = rec; rec = null; if (listening && !denied && r) setTimeout(() => { if (listening && !rec) startEars(); }, 250); };
    try { rec.start(); } catch (e) {}
    listening = true;
    if (!speaking) say(state.lang === "el-GR" ? "σε ακούω…" : "listening…", "listening");
  }
  function stopEars() {
    listening = false; clearTimeout(quiet);
    if (rec) { const r = rec; rec = null; r.onend = null; r.onresult = null; try { r.abort(); } catch (e) {} try { r.stop(); } catch (e) {} }
  }
  function finish() {
    const words = heard.trim(); heard = "";
    if (!state.always) stopEars();
    else if (rec) { const r = rec; rec = null; r.onend = null; try { r.abort(); } catch (e) {} if (listening) setTimeout(() => { if (listening && !rec) startEars(); }, 250); } // fresh session: the old words never go twice
    if (!words) { if (!state.always) say("didn't catch that · ⌘ Caps Lock to talk", "idle"); return; }
    send(words);
  }
  function send(words) {
    say(`“${words}”`, "thinking");
    if (window.__hey) window.__hey.send(words);
    else say("hey is not ready on this page yet. Reload the tab.", "needs", true);
  }
  // One key for everything: talking → send now; hey talking → stop; else → listen.
  let lastTalk = 0;
  const trace = (k) => { if (TEST) document.documentElement.dataset.heyTrace = (document.documentElement.dataset.heyTrace || "") + k + ","; };
  function talk(how) {
    trace("talk:" + how + ":L" + listening + ":S" + speaking + ":R" + !!rec + ":H" + !!heard);
    if (!state.on) { open(); }
    if (Date.now() - lastTalk < 400) return;   // Caps Lock gives keydown AND keyup on some systems: one press = one action
    lastTalk = Date.now();
    if (speaking) { stopSpeaking(); if (!state.always) { say("hey · ⌘ Caps Lock to talk", "idle"); return; } }
    if (listening && heard) { clearTimeout(quiet); finish(); return; }
    if (listening && !state.always) { stopEars(); say("hey · ⌘ Caps Lock to talk", "idle"); return; }
    if (!listening) startEars();
    host && (host.dataset.lastTalk = how);
  }
  function setAlways(on) {
    state.always = on; store.set({ always: on });
    if (on && !listening) startEars();
    if (!on) { stopEars(); say("hey · ⌘ Caps Lock to talk", "idle"); }
    paint();
  }
  // Closing hey: ears off completely (no session left running), voice off, bar gone. The toolbar icon brings it back.
  function close() {
    stopEars(); stopSpeaking();
    state.on = false; store.set({ on: false });
    if (host) { host.remove(); host = null; root = null; }
    window.__heyClosed = Date.now();
  }
  function open() {
    state.on = true; store.set({ on: true });
    mount(); say("hey · ⌘ Caps Lock to talk", "idle");
    if (state.always) startEars();
  }

  /* ------------------------------------------------------------------ keys and messages */
  // ⌘ + Caps Lock inside the page. macOS gives Caps Lock as keydown when it turns on and keyup when it turns off.
  const capsKey = (e) => {
    if ((e.key === "CapsLock" || e.code === "CapsLock") && e.metaKey) { e.preventDefault(); talk("cmd-capslock"); }
  };
  addEventListener("keydown", capsKey, true);
  addEventListener("keyup", capsKey, true);

  window.__heyPost = (m) => {
    if (m.type === "reply") answer(m.text, m.lang);
    else if (m.type === "status") { if (!speaking && !(listening && heard)) say(m.text, m.state === "waiting" ? "needs" : "thinking"); }
    else if (m.type === "error") { say(m.text, "needs", true); if (state.always && !listening) startEars(); }
    else if (m.type === "report") report(m.kind, m.detail);
  };
  chrome.runtime.onMessage.addListener((m, _s, reply) => {
    if (m.type === "talk") { if (!host) open(); talk(m.how || "command"); }
    if (m.type === "wake") open();
    if (m.type === "update") { update = m.info; paint(); }
    if (m.type === "cmd") runCmd(m.cmd);
    reply && reply({ ok: true, build: BUILD });
    return false;
  });
  function runCmd(c) {
    if (!c || !c.type) return;
    if (c.type === "say") answer(c.text || "", /[Ͱ-Ͽ]/.test(c.text || "") ? "el-GR" : "en-US");
    else if (c.type === "send") send(c.text || "");
    else if (c.type === "listen") { if (!host) open(); if (!listening) startEars(); }
    else if (c.type === "stop") { stopEars(); stopSpeaking(); say("hey · ⌘ Caps Lock to talk", "idle"); }
    else if (c.type === "dump") report("dump-reply", window.__hey ? window.__hey.dump() : "no agent");
    else if (c.type === "reload") location.reload();
    report("cmd-done", c.id + " " + c.type);
  }
  window.__heyT = { talk, close, open, setAlways, chunks, rankVoices, bestVoice, isEcho, state: () => ({ listening, speaking, rec: !!rec, on: state.on }) }; // tests

  (async () => {
    const s = await store.get(["on", "always", "lang", "voiceEn", "voiceEl", "x", "y", "update", "liveCfg"]);
    if (s.liveCfg && typeof s.liveCfg === "object") Object.assign(window.__heyCfg = window.__heyCfg || {}, s.liveCfg);   // timings changed live (version.json)
    Object.assign(state, { on: s.on !== false, always: !!s.always, lang: s.lang || "en-US", voiceEn: s.voiceEn || "", voiceEl: s.voiceEl || "", x: s.x ?? null, y: s.y ?? 16 });
    update = s.update || null;
    if (!state.on) return;
    mount();
    say("hey · ⌘ Caps Lock to talk", "idle");
    if (state.always) startEars();
    report("ext-start", `build ${BUILD} on ${location.pathname.slice(0, 60)} always ${state.always} lang ${state.lang}`);
  })();
  try { speechSynthesis.getVoices(); speechSynthesis.onvoiceschanged = () => {}; } catch (e) {}
})();
