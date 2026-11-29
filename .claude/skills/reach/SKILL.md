---
name: reach
description: reach — Alex's web remote desktop. Full control of his Windows PC from a browser on his Mac (screen, mouse, clicks, scroll, keyboard), and an HTTP API so Claude can see and drive the PC. Use when he says reach, remote desktop, "control my PC", "see my Windows screen", or when Claude needs to look at or click on his PC.
---
# reach (built 2026-11-26)

Name: **reach**, lowercase. Code: `tools/reach`.

## What he does
1. On the PC: download https://reach.gardenbuddystore.workers.dev/download/reach.exe and double-click it.
   (First run only: Windows may say "Windows protected your PC" -> More info -> Run anyway.)
2. The black window shows his link and copies it to the clipboard. It is also in `reach-link.txt` next to the exe.
3. On the Mac: open the link. Keep the PC window open; closing it stops sharing.

Link format: `https://reach.gardenbuddystore.workers.dev/r/<room>`; room = 40 random chars, made on first run,
kept in `%APPDATA%\reach\room.txt` so the link never changes. No password: the link is the key (AGENTS rule 34).

## Claude driving the PC (rule 35)
- `GET  /api/<room>/status` -> `{host, build, w, h, viewers}`
- `GET  /api/<room>/shot` -> fresh JPEG of the whole screen (all monitors)
- `POST /api/<room>/input` JSON event or array. Coordinates are 0..1 over the screen.
  `{"t":"click","x":0.5,"y":0.3,"b":0,"n":2}` (b 0 left 1 middle 2 right, n clicks) ·
  `{"t":"txt","s":"hello\n"}` · `{"t":"k","vk":13,"tap":true,"m":2}` (Windows virtual key; m: 1 Shift 2 Ctrl 4 Alt 8 Win) ·
  `{"t":"w","dy":-360}` (120 per notch, negative = down) · `{"t":"m","x":..,"y":..}` · `{"t":"release"}`
Ask Alex for the link (or `reach-link.txt`) to know the room.

## Release a new host build
Edit `tools/reach/host/BUILD` (number), then `tools/reach/build.sh`. Every running reach.exe checks
`/download/version.txt` at start and every 10 min and swaps itself to the published build, up OR down.
Build number shows in the PC window title and in the viewer bar. Deploy always with `-c wrangler.toml`.

## Tests (run before every release)
`node tools/reach/test/e2e.mjs` (Xvfb + Linux host + headless Chromium against the LIVE relay: frames, fps,
clicks, right-click, shift-click, typing, Cmd shortcuts, wheel, API shot/click/text, silent-host watchdog, recovery)
and `node tools/reach/test/update.mjs` (self-update up, down, refuses a broken file). Build the Linux test binaries first:
`cd host && go build -ldflags "-X main.build=1" -o ../test/out/reach-linux . && go build -o ../test/out/xprobe ./xprobe
&& go build -ldflags "-X main.build=2" -o ../test/out/reach-linux-b2 .` ; `go test` checks the Win32 struct layouts.

## Limits (Windows rules, not bugs)
- Real Ctrl+Alt+Del cannot be sent by a normal program; the button sends Ctrl+Shift+Esc (Task Manager).
- UAC prompts and the lock screen are on the secure desktop: not visible or clickable. Windows run "as administrator"
  ignore clicks from reach unless reach also runs as administrator.
- reach keeps the PC awake while it runs.
- Mac mapping: Cmd = Ctrl; Cmd+Left/Right = Home/End; Cmd+Up/Down = Ctrl+Home/End; Option+Left/Right = word jump;
  Cmd+Q = Alt+F4. Fullscreen lets Cmd+W/Cmd+T reach the PC (Chrome). "Paste Mac text" types the Mac clipboard.

## Alex's PC (26 Nov 02:33 Athens)
- Room link: https://reach.gardenbuddystore.workers.dev/r/dgon2tracyf7pw22346aj5yoqfpezldmnt4bu2ey (Windows, 1920x1080, build 1). Screen capture, typing and Ctrl+T proven on real Windows (26 Nov 02:40).

- 29 Nov 2026 21:45 PC time: every mouse click (any x,y) landed on the taskbar clock and opened the Windows notification panel on Alex's screen; keyboard (Esc) still worked. Do not click blind: after ONE click that does not land where intended, stop touching the PC and tell Alex. Fix the click mapping before the next session.
- 29 Nov 2026 21:46: reach clicks now take x,y as 0..1 fractions of the screen (e.g. {"t":"click","x":0.5,"y":0.5}); pixel values clamp to the bottom-right clock. Mouse move and wheel take fractions too.
- MFFU dashboard chat widget (Home/Messages/Help) has no way to send a message; support is reached elsewhere.
