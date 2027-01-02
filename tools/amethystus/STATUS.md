# SUPERCOMPUTER office (amethystus) · STATUS, build 5 (v2: three rooms), 2026-11-22

Build 4 is live (the coordinator deployed it). Build 5 (this) is NOT deployed: Perla stays home, food deliveries,
the couple's buttons made small and moved onto the HOME room. The daytrader worker serves `/bigpositions` and `/house/*`
(its version before them, to go back to: `0518643c-db92-4ddf-9d6a-21175562d199`).

## The screen
All three rooms at once, full screen. On a computer: the OFFICE big on the left, RADAR over HOME on the right, the
radar board and the portrait panel under the office (fills 1920x1080 and 1440x900; letterboxed only on very wide or
tall windows, over a blurred copy of the office). On a phone the rooms stack full width and the page scrolls; Perla's
link (`?who=perla`) starts with HOME. Pixels stay crisp at any size: each room is drawn at an integer multiple of its
art (768x512) and the browser smooths that down to the box.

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
  the worker's), so Alex's screen and Perla's phone show the same people in the same places.
- ALEX goes everywhere: his desk about a third of the time, the radar screens and table, the radar lounge, TV on the
  couch, kitchen, fridge, his room, a nap in bed. He walks door to door between the rooms (4 s corridors off screen).
- PERLA stays at HOME, always (Alex): TikTok on the couch (phone glow + the TikTok close-up), skincare and makeup at the
  vanity (mirror lights, sparkles, her vanity frames), stretching, kitchen, fridge, bedroom. When Alex sits on the couch
  she often joins him (watching TV, movie night with popcorn, cuddling, napping; a kiss now and then); when he naps she
  often lies down next to him (the bedroom dims).
- FOOD, part of their free will: in about 45% of 20-minute windows a courier comes in the front door with a bag, hands
  it over by the kitchen and leaves; the meal lands on the coffee table and both come to the couch to eat it. Always a
  different meal from the one before (pizza night: pizza + sodas; BBQ night: BBQ tray + fries; cheese and charcuterie
  + pretzels; movie snacks: popcorn, chips, candy; donuts and brownies; hot chocolate and cookies; fries and sodas), cut
  from refs/v2/house-props-labeled.png. The plates stay a minute after they finish. The kitchen island has something on
  it about half the time (cookies, donuts, brownies, candy jar, a pizza box, hot chocolate, nuts).
- Fireplace breathes and sparks, the tree twinkles, candles flicker, the TV glows when someone watches.
- The couple's buttons (Alex changed his mind twice; latest: keep them, small, on the HOME room): one compact pixel row
  along the bottom of the home view, all visible at once: CUDDLE, FOOD, NAP, SLEEP, KISS, MOVIE on both screens, plus
  MAKEUP and SKIN on Perla's link. A press overrides free will for a while (cuddle 90 s, kiss 25 s, nap 150 s, sleep 240
  s, movie 180 s, makeup/skincare 60 s, food = a delivery right now, a different meal from the last). If Alex is at the
  office he gets up and walks home first. The other screen gets a toast over the home ("Perla: cuddle? ❤") and a chime
  when SOUND is on. Queue: daytrader `POST /house/action {who, action}`, `GET /house/events?after=ts` (last 50, CORS
  open), polled every 2.5 s. Seen working live: Alex's presses on build 4 (08:31-08:36 Athens) showed on this page.
  Visual only: nothing in it reaches trading, the extension link, `decide()` or armed orders.
- The portrait (CAM) under the office: her close-ups (TikTok, vanity), his smoke break, the couple (with the meal in
  the corner when they eat: "ALEX + PERLA · PIZZA NIGHT"), else it follows Perla around the house. Beside it, in words,
  what each of them is doing.

## Proof (run here)
- `node --test test/*.test.mjs`: 52 pass, including world.js over 12-24 h of simulated time: Perla never leaves home,
  Alex reaches all three rooms, deliveries 15-40 a day and never the same meal twice in a row, courier in and out, food
  on the table, both eat on the couch, island food, sleep together, smoke only at the desk, the buttons (walk home,
  cuddle, latest press wins, makeup is Perla's, she stays home whatever is pressed, ORDER FOOD = a different meal).
- `node --test tools/daytrader/test/big.test.mjs`: 6 pass.
- `node test/e2e.mjs`: 37/37 against live data (trading functions unchanged); its whale check now accepts every venue
  and verb the online watcher reports (an ETH-chain "SENT TO EXCHANGE" line failed the old Kraken/Hyperliquid-only check).
- `node test/shoot-v2.mjs shots/v2`: 13 views in Chromium against live data, no console errors; it moves the world
  clock to a moment that shows each view and counts the buttons on screen (6 on his, 8 on hers, all visible).

## Screenshots (`shots/v2/`, deviceScaleFactor 1)
office.png (1920x1080, Alex at his desk, Perla doing makeup) · office-smoke.png · radar.png (1440x900, Alex reading the
radar screens) · home.png (1920, movie night) · delivery.png (1920, the courier coming in with the bag, Alex walking to
the couch) · food.png (1920, pizza night on the couch, pizza and sodas on the table) · food-charcuterie.png (1440, and a
pizza box on the kitchen island) · sleep.png (1440) · button-walk-home.png (1920: "Perla: cuddle? ❤", Alex leaving his
desk, the buttons on the home room) · phone.png (Alex, 390x844, whole page) · phone-perla.png (her link, whole page,
pizza night) · phone-perla-top.png (her first screen: home with her 8 buttons, skincare portrait) · button-cuddle.png
(her phone: "Alex: cuddle? ❤", cuddling on the couch).

## Not done / not proven
- Build 5 is not deployed; Alex reviews the screenshots first. `deploy/build.sh` packs it (about 8 MB).
- The old room switcher idea (tabs, keys 1/2/3, remember the room) was replaced by Alex's "all three at once".
- Big money flows: none yet on a quiet Sunday morning (no wallet moved $2M+ between two reads); the screen says so.
- People are not perfect top-down: the couch "from behind" frames sit on the long couch section (the map's couch is
  ambiguous); some walks cut a corner through furniture; the courier is the office sheet's CHART character, a little
  chibi next to Alex and Perla.
- On a phone the button row covers the bottom of the bedroom (the bed and their heads stay visible).
- No wine sprite on the props sheet, so the charcuterie comes with pretzels, not wine.
- Smoking uses Alex's sheet frames, so during the 7 s break the CHIEF's face is Alex's sprite (no beard), then the
  painted CHIEF again.
- On a phone the office is 390 px wide: everything is there, text is small (pinch to zoom works).
- The office's v1 art (art/office-bg.png, walkers.png, build-art.py) is kept but no longer loaded.
