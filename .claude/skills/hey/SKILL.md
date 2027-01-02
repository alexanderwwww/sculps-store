---
name: hey
description: hey — Alex's Jarvis-style voice bar, now a CHROME EXTENSION (switched 30 Nov 2026; the Mac app build 3 is the way back). A floating glass bar on his claude.ai/code tab: he presses ⌘ Caps Lock (or ⌥ Space / ⌘⇧9) and talks; hey types his words into the chat and reads Claude's 🎙 answer out loud, like ChatGPT voice mode. Load when he says hey, the voice bar, Jarvis, "talk to you", the talk key, or when a chat message starts with 🎙.
---
# hey

## 30 Nov 2026: Alex switched hey to a Chrome extension only (no Mac app)
"make it ONLY a Google Chrome extension … it must talk." The Mac app (build 3, below) stays published as the way back.

### hey ext build 1 (published 30 Nov 2026)
- Zip: https://kerberos.gardenbuddystore.workers.dev/media/hey-ext-1-77442f68345e1cb7.zip (downloaded back byte-identical). version.json on the hey worker carries `"ext": {build, zip, sha256, config}` (ext FIRST in the JSON: the Mac launcher's sed takes the LAST "build").
- Code: `tools/hey/ext/` — `build.mjs` (content.js = one IIFE: config + bar markup + `src/agent.js` + `ext/src/content.js`), `src/background.js`, `src/bar-shadow.html`, `BUILD`, `pack.sh [--publish]`. Test: `tools/hey/test/ext.test.mjs` (real Chromium, extension loaded, stand-in chat + stub worker) 34/34; agent loop 19/19.
- Install (clicks): download the zip → double-click it (a **hey** folder appears) → Chrome: chrome://extensions → Developer mode on (top right) → **Load unpacked** → pick the hey folder → open claude.ai/code (sign in) → the bar appears at the top → press ⌘ Caps Lock (or click the mic) → **Allow** the microphone for claude.ai once. Pin the hey icon (puzzle piece → pin).
- Ears: Chrome's webkitSpeechRecognition in the claude.ai tab — **Chrome sends the audio to Google to transcribe**. One language at a time: EN/ΕΛ chip on the bar (Chrome cannot run two recognisers at once, so no Auto here).
- Voice (ChatGPT voice-mode feel, Alex 30 Nov): speechSynthesis with the most natural voice: Google's network voices first ("Google US English", "Google UK English Female", Greek Google/el-GR), then enhanced/premium, then local; ⋯ menu lists voices per language, click = choose + a sample. Rate 1.0. Spoken **sentence by sentence (≤200 characters per piece)** because Chrome cuts long utterances at ~15 s (tested: 14-sentence answer → 8 pieces, all spoken).
- Conversation: ALWAYS chip = listens until hey is closed; after it speaks it listens again by itself (tested: two turns). While it talks the ears stay on: words that match what it is saying (≥60% of the words) are its own echo and ignored; anything else = he cut in → it stops at once and sends his words (tested). The talk key also stops it.
- Talk keys and what works where: ⌘ + Caps Lock inside the claude.ai page (keydown/keyup with metaKey; macOS sends Caps Lock as keydown when it turns ON and keyup when OFF, both handled, 400 ms de-bounce; tested in Chromium) — only while that tab has focus, and the Caps Lock light DOES toggle (a web page cannot put it back). **⌥ Space** (chrome.commands "talk") — while Chrome is the front app, any tab: it finds his claude.ai tab and starts listening there without switching tabs. **⌘⇧9** (chrome.commands "talk-anywhere", global:true — Chrome only allows Ctrl/⌘+Shift+0-9 as global) — from any app while Chrome is running. Changeable at chrome://extensions/shortcuts. Toolbar icon = bring the bar back + listen. Not proven: Google's recognition starting in a background (not visible) tab — Chrome may refuse; if so, ⌥ Space/⌘⇧9 only work while the claude tab is the visible one.
- Close (× on the bar): recognition aborted and never restarted, voice cancelled, bar removed, `on:false` stored (tested: nothing listens after close). The icon or a shortcut opens it again.
- Updates (rule 35, MV3 limit): an unpacked extension cannot replace its own files, and MV3 forbids downloaded code. So: timings (stableMs, stableNoStopMs, maxWaitMs, quietMs) come live from version.json `ext.config`; a new build shows an amber "build N ↓" chip on the bar (different in either direction) — one click downloads it; then chrome://extensions → reload. Build number on the bar ("b1") and in the ⋯ menu.
- Orders: same `cmd.json` as below (say/send/listen/stop/dump/reload), polled every 30 s by the extension. Reports: `push:hey-ext-*` in client_events (installed, ext-start, page, mic-denied, ears-error, cmd-done, dump-reply).
- Glass: in a web page backdrop-filter works, and on claude.ai's light page white type needs a dark glass: rgba(16,18,26,.62) + blur 18 + saturate 170%, rims kept. Looked at over the light chat.

## How Claude answers a 🎙 message (Alex, 30 Nov: like ChatGPT voice mode)
Answer conversationally, short, like a person talking — not a report. Do the work as usual, then end with the spoken part starting with 🎙: one to four plain sentences, no lists, tables, code or links (say "the link"), Greek if he spoke Greek. hey reads only that part out loud.

# The Mac app (built 30 Nov 2026, build 3) — the way back

## Alex's decisions (his words, settled)
- "Like Jarvis… I can talk to you… you perform tasks here on your chat… a macOS app." Form chosen by him: **small floating glass bar**, always on top, no big window. Working name **hey** (he may rename).
- **Talk key: ⌘ Caps Lock** (his final choice, after ⌘ L and ⌘ Space). **⌥ Space always works too** (no permission needed) and is the way in until ⌘ Caps Lock is allowed. Changeable in the bar's ⋯ menu → Talk key (⌘ Caps Lock, ⌥ Space, ⌘ Space, ⌘ L).
- Two modes: press once = one line (1.5 s of quiet ends it); **Always listen** (menu) stays on until hey is closed, no wake word; the mic is off while hey speaks so it never hears itself.
- **Closing hey stops listening completely** (× on the bar or menu → Close hey): mic released, recognition stopped, nothing in the background.
- Commands may ask Claude to act on his Windows PC (reach / Supercomputer): hey only sends the words; nothing is filtered.
- English + Greek: Language menu Auto (both recognisers on the same audio, the higher-confidence one wins) / English / Ελληνικά. Answers in Greek are read with a Greek voice.

## How Claude must answer a 🎙 message
Messages from the bar arrive as `🎙 <what he said>`. hey reads out the part of the reply that starts with 🎙 (and the paragraphs after it in the same message); without the mark it reads the last message. So: **end every reply to a 🎙 message with a short spoken part that starts with 🎙**, plain words, no tables, no code, links said as "the link". Keep it to what he needs to hear.

## Architecture
- `tools/hey/app/hey.app` (bundle id us.blackreaper.hey): a bash launcher (`Contents/MacOS/hey`). It takes the newest source from https://hey.gardenbuddystore.workers.dev (`version.json` lists a sha256 per file; a file that does not match is refused; **different build in either direction = taken**), else the copy already on the Mac, else the bundle's `Resources/src`. It compiles `main.swift` (only when main.swift or shell-Info.plist changed) into `~/Library/Application Support/hey/HeyShell.app`, signs it ad hoc, opens it with the path of hey.app, and exits.
- **HeyShell.app bundle id `us.blackreaper.hey.shell` FOREVER**: his claude.ai sign-in (WKWebsiteDataStore.default) and the mic / speech / Accessibility permissions live under it.
- `src/main.swift`: NSPanel bar (borderless, nonactivating, floating, all Spaces) showing `src/bar.html` in a transparent WKWebView; a second panel with claude.ai/code (parked at x=-30000 when folded so the page keeps running; `inactiveSchedulingPolicy = .none` on macOS 14+), last /code/ session URL remembered. SFSpeechRecognizer on-device when supported (else Apple's servers, said on the bar). AVSpeechSynthesizer, best-quality voice for the language. Carbon hotkeys (⌥ Space, ⌘ Space, ⌘ L); ⌘ Caps Lock = NSEvent flagsChanged monitors (global one needs Accessibility), Caps Lock put back with IOHIDSetModifierLockState.
- `src/agent.js` (injected into the chat page): Aquarius's proven composer/send finders; never types over his own text (waits until the box is empty); waits for the answer (no visible Stop button + 3 s quiet, or 6 s if the page never shows Stop; 20 min cap); reads prose after his message, skips <pre>/code; cleans links/markdown; reports the page shape once (`page` report).
- Glass (flip-ui): no material; rims .52/.30 white, 1px ring, a 10% smoke so white type survives a white desktop, type with its own shadow. Mint = listening, violet = thinking, blue = speaking, amber = needs him.
- Rebuilding main.swift changes the ad-hoc signature, so macOS may ask for the mic again and the Accessibility switch may need turning off/on. **Ship fixes in agent.js / bar.html when possible** (no recompile).

## Line back and orders (rule 35)
- Reports: HeyShell / launcher POST to `https://kerberos.gardenbuddystore.workers.dev/push/log` (form kind/detail) → Neon `client_events`, kind `push:hey-*` (start, agent, page, dump-reply, compile-N, mic-fail, hotkey-fail, ax-granted, update, cmd-done…). Read: `select kind,detail,created_at from client_events where kind like 'push:hey%' order by created_at desc limit 20`.
- Orders: write `tools/hey/worker/public/cmd.json` = `{"id":"<new unique id>","type":"say|send|reload|dump|listen|stop|open|chat|update","text":"…","url":"…"}` and deploy `cd tools/hey/worker && env -u CLOUDFLARE_WORKER_NAME npx wrangler deploy --config ./wrangler.toml`. hey polls every 10 s; each id runs once; the id present at start is never replayed. `dump` makes the agent report the chat page's shape (the way to see his real claude.ai DOM).
- Publish a new build: `tools/hey/pack.sh --publish` (tests, zip, R2, worker, live byte check). Installed bars restart themselves on the next 30-min check (never mid-sentence).
- Worker assets need `html_handling = "none"` (else /src/bar.html is redirected and the sha check refuses it).

## Build 3 (30 Nov 2026)
- Zip: https://kerberos.gardenbuddystore.workers.dev/media/hey-3-44f219f17a383e93.zip (downloaded back byte-identical). Live source: https://hey.gardenbuddystore.workers.dev/version.json (build 3, every file byte-identical).
- Tests (pack.sh): check-swift (names/braces only, there is no Mac here), plists, launcher syntax, banned-words grep; agent loop in Chromium against a stand-in chat 19/19 (English, Greek, tool output skipped, long paused stream not cut, 🎙 part read, his typing never overwritten, no Stop button, two lines in order, links cleaned, page report, signed-out error); bar page 7/7 + screenshots over clutter light/dark (looked at); launcher on Linux with stand-ins for Apple's tools 19/19 (bundle source, build once, live update sha-checked both directions, tampered file refused, compile error sent to Claude + plain alert, missing tools → Apple's installer). Also ran the packed launcher against the LIVE worker: bundle build 0 → fetched build 3, all shas OK.
- NOT proven (only his Mac can): main.swift compiling with Apple's swiftc (if it fails, the error arrives as push:hey-compile-N and a fixed main.swift on the worker lands when he reopens hey), mic + speech recognition, the voices, the hotkeys incl. ⌘ Caps Lock and Caps Lock restore, the real claude.ai/code DOM (Cloudflare blocks it from here; the `page` report shows it on first use), typing into the parked chat window.
- Way back: this is the first build. Remove: quit hey, delete hey.app and ~/Library/Application Support/hey.

## Install (Alex, clicks only)
1. Open the zip link; double-click the zip in Downloads → **hey** appears. Drag it into **Applications**.
2. Open hey (first time: right-click → Open → Open). The first start takes about a minute (it builds itself). If a box asks to install Apple's tools: click Install, wait, open hey again.
3. The bar appears at the top of the screen. Click the words on the bar → your chat opens → sign in with **email** (Google sign-in does not work inside apps) → open the chat you want hey to talk to.
4. Press ⌥ Space and talk. Allow the Microphone and Speech Recognition when macOS asks.
5. For ⌘ Caps Lock: click the amber line on the bar → System Settings opens at Accessibility → switch on **HeyShell**.

## 30 Nov 2026: Alex: "trash app lol fuck it" after first voice test (transcribed "lolacus"). PARKED. Do not work on hey until he raises it.
