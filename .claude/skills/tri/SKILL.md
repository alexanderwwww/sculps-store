---
name: tri
description: tri — Alex's liquid-glass isosceles triangle widget (Chrome extension, tools/tri) that sits over any chart; move, resize, change the apex angle, rotate (Shift 15°), flip, and draw lines inside that show their screen angle. Load when he says the triangle, tri, angles, or the glass triangle.
---
# tri (build 1, 27 Nov 2026)

Alex, 27 Nov: "liquid glass isosceles triangle, clear inside, I put it wherever I want, draw lines inside, any angle, flip it.
I measure the angles for where it will fall and rise." His method (screenshot of BTC 5m on Kraken Prop): two trend lines
forming a wedge; where they cross and how steep they are tells him the next trend.

- Code: tools/tri/ext (MV3: tri.js injected by the toolbar button or Alt+Shift+T; press again hides; state saved per site).
- Look: interior fully clear and click-through (chart stays usable); glass only on an 11 px rim (backdrop blur 24, saturate 1.7,
  tint 6% white, rim light on top, inner edge line for thickness, hairline for white charts) — flip-ui numbers.
- Controls: drag the rim = move; corner dot = size; top dot = height (apex angle); ring above = rotate (Shift 15° steps, [ ] 1°,
  Shift+[ ] 0.1°); toolbar: ✎ Lines (D), ↶ undo, ⌫ clear, ⇋ flip, ⇵ flip, 0°, ✕. Readout: rotation, apex and base angles.
- Lines: drawn in Lines mode inside the triangle, clipped to it, turn and flip with it; each shows its angle ON SCREEN
  (↗ rising / ↘ falling from flat); Shift snaps to 15°.
- Test: `node tools/tri/test/e2e.mjs` (real Chromium, 18 checks, screenshots). Published zip:
  https://kerberos.gardenbuddystore.workers.dev/media/tri-1-7eb6fcd5e5ed8eac.zip
- Next if he wants it: auto-draw his two trend lines (swing highs / swing lows) and the wedge apex on the live candles.
