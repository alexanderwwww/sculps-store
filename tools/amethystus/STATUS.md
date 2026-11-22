# SUPERCOMPUTER office (amethystus) · STATUS, build 4 (v2: three rooms), 2026-11-22

Not deployed (the office worker `supercomputer-office` still serves build 3). The daytrader worker IS deployed with the
two new endpoints the page reads (`/bigpositions`, `/house/*`); its previous version, to go back to: `0518643c-db92-4ddf-9d6a-21175562d199`.

## The screen
All three rooms at once, full screen. On a computer: the OFFICE big on the left, RADAR over HOME on the right, the
radar board and the home panel under the office (fills 1920x1080 and 1440x900; letterboxed only on very wide or tall
windows, over a blurred copy of the office). On a phone the rooms stack full width and the page scrolls; Perla's link
(`?who=perla`) starts with HOME and her buttons. Pixels stay crisp and even at any size: each room is drawn at an
integer multiple of its art (768x512) and the browser smooths that down to the box.

## OFFICE (Alex's office-v2 picture, everything that worked in build 3 still works)
- New art: Chrome Hearts gothic office (office-v2) and the v2 sheet (long-haired CHIEF). The room is snapped to 768x512
  (twice the old detail; the old 384x256 snap smeared the marble). Seven workers at their desks, the same jobs.
- Desk monitors are drawn into the angled screens (quads measured on the picture), the wall chart, ticker, LIVE DESK
  line, dialogue box, menu (RUN/PAUSE/STOP, TEST 1%, LIMITS, GROK, SOUND), Net profit, extension link, `decide()`,
  armed orders (`checkOrders`) and whale feeds are unchanged code. e2e (`node test/e2e.mjs`): all 36 checks pass,
  including the fake-extension contract, fills/closes, PAUSE from Kraken and the day stop.
- Workers still get up and walk notes to the CHIEF's desk (new aisle routes for this picture); their empty seats are
  baked plates (art/v2/plates.png) that keep the painted chair.
- ALEX is the CHIEF: when he is at his desk the painted CHIEF sits there; when he leaves, the chair is empty (a plate
  mirrored from the tufted leather). Smoke breaks at the desk: a few seconds every minute or two (about 7 s in every
  100 s window, 85% of windows), his own smoking frames behind the laptop, smoke rising from his mouth; the ashtray smokes.

## RADAR (Alex's radar-room picture), live data
- Source: daytrader `/bigpositions` (new): the top 100 Hyperliquid accounts by account value (leaderboard re-read every
  6 h as a stream; it is 38 MB, never parsed whole), 20 accounts read per minute with `clearinghouseState`, so each is
  fresh every 5 min; flows = a wallet's exposure in a coin moving by $2M+. CORS is open, but the leaderboard is too big
  for a browser every 5 min, so the worker does it. Plus `/insiders` (the insider watch).
- Big curved screen: BIG MONEY with total longs vs shorts, the 5 biggest wallets on the left, the coins they hold on
  the right, a link per position (green long, red short, thicker = bigger) with money dots flowing along it; the latest
  $2M+ move at the bottom ("QUIET: NO $2M MOVES YET" until one happens).
- Side screens: LONGS and SHORTS (biggest positions, 2 a page, paging every 4 s), L/S (total and per coin), INSIDER
  (latest insider-watch event and its age). The radar table sweeps and lights a blip per big position.
- Two analysts sit at the radar desks (backs from the approved v1 sheet, recoloured). No whale icons anywhere.
- The RADAR board (under the office) says it all in words: biggest longs/shorts with entry, liquidation, leverage and
  wallet, long vs short per coin, money moving + insider events, the Athens time of the read.

## HOME (Alex's purple house map) and the couple
- ALEX and PERLA live by free will: a seeded schedule (20 s slots, the same seed on every screen, the clock synced to
  the worker's), so Alex's screen and Perla's phone show the same people in the same places. They walk along paths and
  through doors between the rooms (corridors are 4 s off screen).
- Alex: his desk about a third of the time, the radar screens/table, the radar lounge, TV on the couch, kitchen, fridge, his room.
- Perla: TikTok on the couch (phone glow + the TikTok close-up), skincare and makeup at the vanity (mirror lights,
  sparkles, her 4 vanity frames), stretching, kitchen, fridge, bedroom, the radar lounge with the snacks, visiting Alex
  at his desk (hearts). When Alex is on the couch she often joins him: the couple from behind, watching TV, kissing now
  and then.
- Fireplace breathes and sparks, the tree twinkles, candles flicker, the TV glows when someone watches.
- Buttons, on both screens (Perla's link adds MAKEUP and SKINCARE): CUDDLE (couch, hearts), ORDER FOOD (a courier walks
  in the front door with a bag, food appears on the coffee table and stays 5 min; in-game only, never a real order),
  NAP (couch, Zz), SLEEP (both in bed, heads on the pillows, the bedroom dims), KISS (kiss frames, hearts), MOVIES
  (couch, a movie glow that changes colour, popcorn). If Alex is at the office he gets up and walks home first. The
  other screen gets a toast ("Perla: cuddle? ❤") and a chime when SOUND is on.
- The queue: daytrader `POST /house/action {who, action}`, `GET /house/events?after=ts` (last 50, CORS open), polled
  every 2.5 s. Visual only: nothing in it reaches trading, the extension link, `decide()` or armed orders.
- The CAM window (home panel): her close-ups (TikTok, vanity), his smoke break, the couple; otherwise it follows Perla.

## Proof (run here)
- `node --test test/*.test.mjs`: 47 pass (art, world: 12 h of free will, buttons, courier, smoke; radar shaping; the
  old brain/contract/data/workers tests). `node --test tools/daytrader/test/big.test.mjs`: 6 pass (leaderboard stream
  on split chunks, positions, flows, aggregate, house queue).
- The worker endpoints were run locally (`wrangler dev`, scheduled runs: 60 accounts read from the real leaderboard),
  then deployed and read live: `/bigpositions` 100 of 100 accounts read; `/house/action` rejects bad input;
  `/insiders`, `/office/orders`, `/api/five` still answer 200.
- `node test/shoot-v2.mjs`: every view opened in Chromium against live data, no console errors.
- Frame time in headless Chromium: 16.7 ms at 1920x1080 (dpr 1); 1440x900 at dpr 2 median 16.7 ms.

## Screenshots (`shots/v2/`, deviceScaleFactor 1)
office.png (1920x1080, Alex at his desk, Perla doing makeup) · office-smoke.png (his smoke break) · radar.png
(1440x900) · home.png (1920, movie night) · cuddle.png (mid-action) · toast-walk-home.png (1920: "Perla: cuddle? ❤",
Alex leaving his desk) · food.png (courier at the couch, food on the table) · sleep.png · phone.png (Alex's screen,
390x844, whole page) · phone-perla.png (her link, whole page) · phone-perla-top.png (her first screen, makeup CAM).

## Not done / not proven
- Not deployed (the office); Alex reviews the screenshots first. `deploy/build.sh` packs v2 (8.2 MB) when it is time.
- The old room switcher idea (tabs, keys 1/2/3, remember the room) was replaced by Alex's "all three at once".
- Big money flows: none yet on a quiet Sunday morning (no wallet moved $2M+ between two reads); the screen says so.
- People are not perfect top-down: the couch "from behind" frames sit on the long couch section (the map's couch is
  ambiguous); some walks cut a corner through furniture; the courier is the office sheet's CHART character, a little
  chibi next to Alex and Perla.
- Smoking uses Alex's sheet frames, so during the 7 s break the CHIEF's face is Alex's sprite (no beard), then the
  painted CHIEF again.
- On a phone the office is 390 px wide: everything is there, text is small (pinch to zoom works).
- The office's v1 art (art/office-bg.png, walkers.png, build-art.py) is kept but no longer loaded.
