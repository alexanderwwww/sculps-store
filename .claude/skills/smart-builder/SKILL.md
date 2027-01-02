---
name: smart-builder
description: How to build Alex's tools practically, once, without dumb per-case hardcoding. Load before building or changing any app, extension, cursor, widget or bot for Alex, and whenever he says "dumb builder", "you hardcode", "it should work everywhere" or "build it one time".
---
# smart-builder (Alex, 2026-11-22: "Stop being dumb builder. Build a skill smart builder so you can be practical. You hardcode stuff that don't make sense, for example making a cursor work only on one tab.")

## The rules
1. **Build the capability, not the case.** A tool is a general engine (the cursor, the command line, the widget) plus separate business logic (which site, which trade). Never tie the engine to one site, one tab or one symbol. "What we do with it is a different business."
2. **One standard component, reused everywhere.** One cursor, one command line, one widget, the same on every tab. A copy of a component per site is how one copy breaks while the other works.
3. **Old copies must never answer.** Every build announces its build number on every request; the server serves only the newest build seen for that site (daytrader /agent/next?build=). Two installed copies cannot fight again.
4. **Every build reports itself.** ping returns the build and whether the cursor started; any start-up error goes to /diag with the build and the site. Diagnose from evidence, never by asking Alex to check things.
5. **Test on the real page, not only a stand-in.** Load the real site in Playwright with the extension and route the command line to a fake queue, so the test never races Alex's own tab. A stand-in page only proves your assumptions.
6. **Read before you write.** Selectors, API fields and flags come from the live page or the real response (rule 15). Prefer stable hooks (data-name, aria-label, roles) and structure over guessed class names.
7. **Ship once, finished.** Before a build reaches Alex: unit tests, the end-to-end stand-in, the real-page check, and a screenshot you looked at. One build that works beats five that each fix one thing.
8. **Never hand Alex the debugging.** If something does not show on his screen, find out why from the line and /diag; tell him one action at most.
9. **Settings, not constants.** Thresholds, lists, names, timings: read live or make them a setting (rule 36).

## What this cost (so it is never repeated)
- Builds 700-701: the TradingView cursor was a copy of the Kraken widget; an old 700 folder left installed kept answering commands without a cursor, and Alex saw clicks with no cursor. Fixed in 702: newest-build-only line, same cursor and line on every tab, start-up errors to /diag.
- Builds 1-8 on Kraken: the same two-copies problem (build 1 and build 8 both answering).
- Build 702 (2026-11-22): ping said `cursor: true` and Alex still saw nothing. The cursor existed but was drawn in Kraken's
  STOPPED look (grey, 55% opacity), invisible on TradingView's white chart. "The object exists" is not "he can see it":
  check computed opacity/filter and look at a screenshot of the real page before saying the cursor is there. Fixed in 703.
- Build 703 / agent line (2026-11-22, first real Hyperliquid scalp): commands froze. (1) The glide awaited animation
  frames, which Chrome stops in a tab not in front, so every later command hung and would all fire when Alex looked back.
  Never make a step wait on frames or on the tab being visible: give every wait its own clock. (2) The queue was
  read-modify-written from many requests: a shared queue lives inside ONE Durable Object, atomic, with a ttl so nothing
  fires late. (3) A running Durable Object kept its old code after deploy for minutes: prove a deploy reached it (a `ver`
  op) and name the object by code version.
