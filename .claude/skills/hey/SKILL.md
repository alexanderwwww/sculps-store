---
name: hey
description: hey — Alex's Jarvis-style voice bar for his Mac (small floating glass bar, always on top). He presses ⌘ Caps Lock (or ⌥ Space) and talks; hey types his words into his Claude Code chat on claude.ai/code and reads Claude's answer out loud. Load when he says hey, the voice bar, Jarvis, "talk to you", the talk key, or when a chat message starts with 🎙.
---
# hey (built 30 Nov 2026, build 3)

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
