# "Insider" wallets, tested (2026-11-22)

Alex's question: do wallets that are publicly called insiders make big moves BEFORE big price moves, often enough for the
office to use them as a signal or a veto (not blind copying)? Every number here comes from code run on 2026-11-22
(`tools/supercomputer/engine/bin/insider-wallets.mjs`, pure parts in `src/strategy/insiderWallets.js`, test
`test/insider.test.mjs`). Wallet list, sources and every result: `tools/supercomputer/engine/proof/insider-wallets.json`.
Read `smart-money-2026-11-22.md` first: copying top-PnL Hyperliquid wallets already failed out of sample.

## Bottom line (read this first)

**The insider edge is a handful of famous trades; the same wallets show none of it afterward.** The famous trades are real
and big (the 10 Oct 2025 whale's short, the 2 Mar 2025 reserve long). Take those days out and test every other large move the
same wallets made: nothing beats random. No wallet earns EDGE (0 of 11). Of 168 result cells with 20+ independent events, 22
have |t| >= 2 and they split 8 up / 14 down; one reaches |t| >= 3 and it points the WRONG way (WLFI treasury, 4 h, -188 bp).
That is what noise looks like when this many cells are tested. The wallets are on the list BECAUSE of one lucky or informed
trade, so counting that trade only proves they were picked well.

- **Recommendation: watch-list only.** Not a trade signal: copying every $1M+ add or inflow of all 11 wallets with the office
  bench (lab.js, wide bracket, fees in) lost -0.106R a trade over 1,213 trades (t -2.8), worse than random entries (-0.027R).
  The 53 copies of the three Hyperliquid "insiders" made +0.11R a trade, t under 0.7 for each: noise. Not a veto either: their
  moves do not predict price, so standing aside when they disagree only cuts trades. If Alex wants a rule anyway, "do not open
  against a fresh $100M+ position from these addresses" costs little, but it is unproven and must be labelled so.
- **Enough events to matter? No, not for the insiders.** The four Hyperliquid wallets made 106 independent $1M+ fills moves
  (one per market per 24 h) and 260 daily-position changes outside their famous windows. Three of the four are dead or idle:
  0xb317 was liquidated on 31 Jan 2026 and is down $128.9M lifetime; 0xe4d31c25 has not traded since 3 Mar 2025; 0x7ae4 is
  empty. The market makers have thousands of events (857 independent pooled) and still nothing: +7 bp at 1 h (t 2.1), 0 bp at
  24 h. A transfer does not say buy or sell, and these desks move inventory all day.

## The wallets (ranked)

Ranked by verdict, then the 24 h excess t on independent events outside the famous window. "Independent" = one per market per
24 h. Excess = the move after the event in the wallet's direction minus the same at 100 random times within +-15 days.

| # | Wallet | What it moved (events per market) | Data used | $1M+ moves | Independent | Excess 1h bp (t) | Excess 4h bp (t) | Excess 24h bp (t) | Hit 24h vs random | Famous window, 24h avg | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `0xad6e…8862` Cumberland | ETH 2204, 1000PEPE 124, 1000SHIB 34, LINK 29 | transfers | 2468 | 482 | +7 (+1.6) | +9 (+0.7) | +18 (+1.0) | 51% vs 51% | - | NONE |
| 2 | `0x5d2f…9bb7` alleged Trump insider (HL) | BTC 148, xyz:XYZ100 26, xyz:AAPL 7, ETH 2 | daily positions | 184 | 184 | +9 (+1.9) | +10 (+1.6) | +6 (+0.4) | 50% vs 49% | +201 bp (8 ev) | NONE |
| 3 | `0xb317…83ae` 1011 "Trump insider whale" (HL) | ETH 32, BTC 21, SOL 9 | daily positions | 62 | 62 | -27 (-2.5) | +9 (+0.5) | -19 (-0.5) | 48% vs 51% | +322 bp (4 ev) | NONE |
| 4 | `0x5be9…7dbb` WLFI treasury | ETH 78, BTC 49, WLFI 48, LINK 7 | transfers | 190 | 43 | -22 (-0.6) | -188 (-3.1) | -55 (-0.6) | 39% vs 51% | - | NONE (the -3.1 is the wrong way) |
| 5 | `0xf819…73aa` Wintermute 4 | ETH 2007, BTC 275, UNI 47, 1000PEPE 29 | transfers | 2453 | 372 | -2 (-0.5) | -2 (-0.2) | -25 (-1.1) | 50% vs 50% | - | NONE |
| 6 | `0x15ab…de48` Galaxy Digital | ETH 403, BTC 218, POL 9, UNI 6 | transfers | 661 | 275 | +10 (+1.3) | +7 (+0.7) | -36 (-1.5) | 50% vs 50% | - | NONE |
| 7 | `0xf584…d621` Jump Trading | ETH 555 | transfers | 555 | 159 | -10 (-1.9) | -19 (-1.9) | -47 (-2.0) | 48% vs 50% | - | NONE |
| 8 | `0xe4d3…2c62` reserve 50x whale (HL) | BTC 8, ETH 8, SOL 2 | daily positions | 18 | 18 | -16 (-1.3) | -12 (-0.5) | -76 (-1.2) | 33% vs 50% | (fills: 215 ev, +194 bp) | TOO FEW |
| 9 | `0x9484…22ce` Donald Trump | ETH 2 | transfers | 2 | 1 | - | - | - | - | - | TOO FEW |
| 10 | `0x7ae4…1028` HL ex-employee | (largest move far below $1M) | fills | 0 | 0 | - | - | - | - | - | TOO FEW |
| 11 | `0xd4b6…8342` DWF Labs | (no $1M+ move since Nov 2024 on this address) | transfers | 0 | 0 | - | - | - | - | - | TOO FEW |

For the Hyperliquid wallets the table uses the data with the most independent events (daily positions); their fills rows
are below. Coverage limits: Hyperliquid fills are capped near the 10,000 most recent (0xb317 from 20 Oct 2025, 0x5d2f from
23 Jul 2025); Blockscout token rows stop at 40,000 a wallet (Jump from 7 Mar 2026, Cumberland from 4 Jun 2025, Wintermute 4
from 19 Sep 2026; native ETH from internal transactions goes further back). WLFI and Galaxy are complete since Nov 2024.

Sources for every label (no private person de-anonymized; truncated addresses were resolved only against the public
Hyperliquid leaderboard, kept when exactly one address matched both ends):

| Wallet | Label and who labels it | Source |
|---|---|---|
| `0xb317d2bc2d3d2df5fa441b5bae0ab9d8b07283ae` (Hyperliquid) | "Trump insider whale" / BitcoinOG (1011short): ~$1.1B BTC+ETH short before the 10 Oct 2025 tariff post. Arkham label; Lookonchain; analyst Eye links it to ex-BitForex CEO Garrett Jin, who denies any Trump link. House Oversight cited this trade in its Hyperliquid probe. | [Cointegrity](https://cointegrity.substack.com/p/the-biggest-insider-trade-ever-recorded), [Decrypt](https://decrypt.co/344137/alleged-trump-insider-whale-denies-insider-trading-opens-new-340m-short), [Coinspeaker/Lookonchain](https://www.coinspeaker.com/trump-insider-whale-turns-bearish-closes-btc-eth-long-positions-at-10m-losses/amp/), [Benzinga (probe)](https://www.benzinga.com/markets/prediction-markets/26/09/62061946/hyperliquid-insider-trading-probe-crypto-short) |
| `0xe4d31c2541a9ce596419879b1a46ffc7cd202c62` (Hyperliquid) | 50x BTC+ETH long ~35 min before Trump's 2 Mar 2025 crypto-reserve post. Lookonchain, Spot On Chain ("0xe4d31c25"), Cointelegraph ("0xe4d…02c62"). | [Cointelegraph](https://cointelegraph.com/news/trader-banks-nearly-7-million-from-trumps-crypto-reserve-announcement), [The Block](https://www.theblock.co/post/344105/trader-makes-7-million-in-one-day-going-50x-long-bitcoin-ether-ahead-of-trumps-crypto-reserve-announcement), [Benzinga](https://benzinga.com/content/44088009/mystery-trader-bets-200m-on-crypto-what-do-they-know-that-you-dont) |
| `0x5d2f4460ac3514ada79f5d9838916e508ab39bb7` (Hyperliquid) | "Alleged Trump insider": BTC short at $96.5K on 22 Feb 2025, re-short near $94.4K. Lookonchain via CoinGape. | [CoinGape](https://coingape.com/trending/how-this-trump-insider-made-7-5m-on-the-trump-executive-order) |
| `0x7ae4c156e542ff63bcb5e34f7808ebc376c41028` (Hyperliquid) | Flagged as a "Hyperliquid team wallet" selling/shorting HYPE (Nov 2025); Hyperliquid says ex-employee fired Q1 2024. | [Cointelegraph](https://cointelegraph.com/news/hyperliquid-hype-shorting-address-former-employee) |
| `0x5be9a4959308a0d0c7bc0870e319314d8d957dbb` (Ethereum) | World Liberty Financial main multisig (Trump-family DeFi treasury). Arkham research; Ithildin; The Block. | [Arkham](https://info.arkm.com/research/world-liberty-fi-moving-usdc), [Ithildin](https://ithildin.pages.dev/dossiers/world-liberty-financial), [The Block](https://www.theblock.co/news/defi/2025-02-03-trump-backed-world-liberty-financial-moves-its-sizable-eth-and-wbtc-holdings-to-coinbase-338667) |
| `0x94845333028b1204fbe14e1278fd4adde46b22ce` (Ethereum) | "Donald Trump" (Etherscan public name tag; Arkham). NFT-royalty wallet. | [Etherscan](https://etherscan.io/address/0x94845333028b1204fbe14e1278fd4adde46b22ce), [The Block](https://www.theblock.co/news/business/2023-08-16-trumps-crypto-millions-can-now-be-tracked-on-arkham-245773) |
| `0xf584f8728b874a6a5c7a8d4d387c9aae9172d621` (Ethereum) | Jump Trading (Etherscan tag, Fund) | [Etherscan](https://etherscan.io/address/0xf584f8728b874a6a5c7a8d4d387c9aae9172d621) |
| `0xad6eaa735d9df3d7696fd03984379dae02ed8862` (Ethereum) | Cumberland (Etherscan tag, Fund) | [Etherscan](https://etherscan.io/address/0xad6eaa735d9df3d7696fd03984379dae02ed8862) |
| `0xd4b69e8d62c880e9dd55d419d5e07435c3538342` (Ethereum) | DWF Labs (Etherscan tag, Fund) | [Etherscan](https://etherscan.io/address/0xd4b69e8d62c880e9dd55d419d5e07435c3538342) |
| `0x15abb66ba754f05cbc0165a64a11cded1543de48` (Ethereum) | Galaxy Digital (Etherscan tag, Fund/Exchange). Checked because a GSR address was expected here: Etherscan says Galaxy, so it is filed as Galaxy and no GSR address is listed. | [Etherscan](https://etherscan.io/address/0x15abb66ba754f05cbc0165a64a11cded1543de48) |
| `0xf8191d98ae98d2f7abdfb63a9b0b812b93c873aa` (Ethereum) | Wintermute 4 (Etherscan label page) | [Etherscan](https://etherscan.io/accounts/label/wintermute) |

Listed but not testable (in the JSON with the reason):
- **Trump Media BTC treasury** (Arkham entity, "2028 Convertible Notes Collateral"): the addresses are only inside Arkham's
  app. Reported moves: Dec 2025 ~2,000 BTC, May 2026 2,650, Aug 2026 2,628, 5 Nov 2026 4,259 BTC to Crypto.com. Four events. [Arkham](https://info.arkm.com/announcements/trump-media-truth-social-is-now-on-arkham), [Decrypt](https://decrypt.co/368752/trump-media-moves-over-200-million-bitcoin-losses-arkham)
- **Barron Trump: no publicly attributed address exists.** Only an unconfirmed Arkham-flagged tie to the Solana $DJT memecoin. Not de-anonymized here.
- **$LIBRA cluster** (Hayden Davis/Kelsier; token promoted by Argentina's President Milei): 8 wallets drained ~$87-107M in hours (Bubblemaps, Nansen). Insiders of their own launch, one event, nothing the office trades. [Bubblemaps](https://blog.bubblemaps.io/the-libra-playbook-how-one-cluster-drained-87-million-in-a-single-hour/)
- **Listing front-runners** (GNS and BOME before Binance, WIF 16 h before the Binance perp, LIT on Hyperliquid 1 h before Robinhood per Kaiko): one-off wallets, used once, small caps. [Decrypt](https://decrypt.co/121651/trader-makes-100k-front-running-token-listing-binance), [Kaiko via Cointelegraph](https://cointelegraph.com/news/crypto-perps-volume-points-to-traders-front-running-robinhood-listings-kaiko)
- Not added: the Anthropic pre-IPO short (Lookonchain, 18 Nov 2026), the 0x97f8 S&P 500 short and the June 2026 "$213M in an hour"
  cluster. Big and timely, but nobody labels them insiders and no full address was published.

## The famous trades (the anecdotes, from the wallets' own data)

- **0xb317, 10 Oct 2025.** Ledger: $80M USDC deposited 2025-10-09 16:39 UTC. Daily positions (funding): BTC short averaged
  3,563 BTC over the 7 hours it was held on 9 Oct and 5,112 BTC on 10 Oct; 822 BTC on 11 Oct. Seen at 17:00 on 9 Oct, BTC went
  +97 bp in 1 h, +108 bp in 4 h, -134 bp in 24 h: the crash came 28 h later (-513 bp at 30 h). From Lookonchain's public post
  (10 Oct 15:30 UTC): -267 bp in 4 h, -839 bp in 6 h. So the move was public on-chain for a day before the crash, and a copier
  had to hold through a +1% move against him first. Its fills before 20 Oct are not served (the 10,000-fill cap).
- **0xe4d31c25, 2 Mar 2025.** ETH longs opened 14:24-15:06 UTC ($97.5M notional, 1,165 fills); ETH +210 bp 1 h and +1,344 bp
  4 h after the first open. BTC longs from 00:14 ($84.8M). Closed PnL $5.6M ETH + $1.7M BTC. Then the wallet stopped trading.
- **0x5d2f, Feb 2025.** It was already short ~253 BTC and 375 ETH from at least 18 Feb (funding history starts 22 Jan), added
  to 375 BTC by 23 Feb and held while BTC fell from ~$96K to ~$79K. The famous window's 8 daily events averaged +201 bp in 24 h.

These are what the stories are made of. They are three trades.

## Event-study numbers (outside the famous windows)

All outside the famous windows. bp = basis points of price in the wallet's direction, minus the random baseline. t on
independent events. "Pre 4h" = the move in the wallet's direction in the 4 h BEFORE the event (negative = it acted after the
price went against it).

| Wallet | Data, size | Events (ind) | 1h bp (t) | 4h bp (t) | 24h bp (t) | 24h halves | Adds only 24h | Pre 4h |
|---|---|---|---|---|---|---|---|---|
| 1011 whale 0xb317 | fills >= $1M | 717 (30) | +23 (+1.4) | +51 (+1.5) | +31 (+0.5) | +139 / -78 | +46 (+0.7, 22) | +27 |
| 1011 whale 0xb317 | fills >= $25M | 63 (22) | +11 (+0.5) | +49 (+1.1) | -13 (-0.2) | +72 / -97 | -10 (14) | +109 |
| 1011 whale 0xb317 | daily >= $1M | 62 (62) | -27 (-2.5) | +9 (+0.5) | -19 (-0.5) | +29 / -68 | +14 (+0.3, 42) | -2 |
| reserve whale 0xe4d31c25 | fills >= $1M | 253 (8) | -23 (-1.0) | -6 (-0.2) | +238 (+2.4) | +182 / +294 | +217 (7) | -58 |
| alleged insider 0x5d2f | fills >= $1M | 343 (69) | +6 (+0.7) | +3 (+0.2) | +12 (+0.5) | +28 / -3 | -10 (-0.4, 39) | -34 |
| alleged insider 0x5d2f | daily >= $5M | 77 (77) | +12 (+2.7) | +12 (+1.6) | +42 (+1.9) | +62 / +22 | +32 (+1.2, 41) | +5 |
| WLFI treasury | transfers >= $5M | 82 (31) | -53 (-2.5) | -202 (-2.8) | -21 (-0.1) | -233 / +178 | -366 (-2.0, 16) | +12 |
| Cumberland | transfers >= $25M | 64 (31) | +11 (+0.6) | -16 (-0.5) | -156 (-2.7) | -170 / -142 | -153 (-2.4, 29) | -6 |
| Jump | transfers >= $5M | 42 (24) | -11 (-0.9) | -18 (-0.8) | -116 (-1.6) | -145 / -86 | -116 (24) | +42 |

Pooled, outside the famous windows:

| Group | Events (ind) | 1h bp (t) | 4h bp (t) | 24h bp (t) | Adds only 24h |
|---|---|---|---|---|---|
| Hyperliquid flagged, fills >= $1M | 1313 (106) | +8 (+1.1) | +16 (+1.3) | +36 (+1.5) | +31 (+1.1) |
| Hyperliquid flagged, fills >= $25M | 81 (27) | +21 (+1.0) | +47 (+1.2) | +41 (+0.6) | +51 (+0.6) |
| Hyperliquid flagged, daily >= $1M | 264 (260) | -1 (-0.3) | +9 (+1.5) | -5 (-0.3) | -2 (-0.1) |
| Trump-linked (WLFI + Trump), >= $1M | 192 (43) | -22 (-0.6) | -188 (-3.1) | -55 (-0.6) | -178 (-1.4) |
| Market makers and funds, >= $1M | 6137 (857) | +7 (+2.1) | +6 (+0.8) | +0 (+0.0) | -4 (-0.3) |
| Market makers and funds, >= $25M | 292 (143) | +0 (+0.0) | +8 (+0.7) | -25 (-1.0) | -45 (-1.6) |

Reading it:
- The Hyperliquid "insiders" lean the right way at 4-24 h (+16 to +47 bp pooled) but never reach t 2, the halves flip
  (0xb317: +139 then -78 bp), and the biggest cells rest on 8-30 events. The one clean-looking cell (0x5d2f daily >= $5M,
  1 h +12 bp, t 2.7, both halves up) is 12 bp before fees of ~8 bp, measured from 00:00 UTC on positions held all day:
  not a trade.
- The reserve whale's +238 bp at 24 h is 8 events in 18 days of Feb 2025, then it stopped trading. Too few to mean anything.
- The Trump/WLFI and market-maker cells that pass |t| 2 are negative: after big inflows prices fell, after outflows they
  rose. With 168 cells tested that is noise, not a fade signal; the WLFI 24 h halves disagree (-154 / +39).
- 0x5d2f acts after the price went against it (pre 4h -34 to -120 bp: it buys dips and sells rips); 0xb317 chases
  (pre 4h +27 to +109 bp at the big sizes).

## Copy with the office bench (lab.js)

`L.trade` with the "wide" bracket every family pick ended on (stop 6 x ATR5m, 3R, 24 h), entry at the next 1m open after
the event (event time is already +60 s), fee 0.04%/side, against `L.randomLike` (5 seeds, same day, same stop %). Binance 1m
bars for the day before, of and after each event were read from the archive (the 180-day cache does not reach these trades).
Independent $1M+ adds or inflows only.

| Copied | Trades | Per day | Win | Avg net R | t | $ at $25 risk |
|---|---|---|---|---|---|---|
| All 11 wallets | 1213 | 1.6 | 35% | -0.106 | -2.81 | -3,059 |
| Random entries (same days, stops; 5 seeds) | 6065 | - | 38% | -0.027 | -1.53 | -690 a seed |
| 1011 whale 0xb317 | 22 | 0.03 | 45% | +0.211 | +0.67 | +108 |
| reserve whale 0xe4d31c25 | 7 | 0.01 | 29% | +0.195 | +0.28 | +23 |
| alleged insider 0x5d2f | 24 | 0.03 | 33% | +0.002 | +0.01 | +5 |
| WLFI treasury | 25 | 0.03 | 24% | -0.265 | -1.24 | -166 |
| Cumberland | 434 | 0.58 | 37% | -0.065 | -1.01 | -664 |
| Wintermute 4 | 344 | 0.46 | 36% | -0.142 | -2.12 | -1,136 |
| Galaxy Digital | 207 | 0.28 | 33% | -0.141 | -1.51 | -705 |
| Jump Trading | 149 | 0.20 | 34% | -0.143 | -1.35 | -529 |

The three Hyperliquid insiders together: 53 trades in 21 months (one every 12 days or so), +0.11R a trade, +$136 at $25. That is one
good week's noise, and with a $71 floor three stops still end the eval.

## How the office would poll it live (if Alex wants the watch-list)

- Hyperliquid wallets: `POST https://api.hyperliquid.xyz/info {"type":"clearinghouseState","user":<addr>}` every 60 s
  (weight 2 each; four wallets = 8 of the 1,200 a minute). Alert when a position's notional changes by >= $5M. Real time
  instead: the websocket subscription `{"method":"subscribe","subscription":{"type":"userFills","user":<addr>}}` (docs,
  websocket/subscriptions page). Same event rule as the study: `src/strategy/insiderWallets.js` `fillEvents`.
- Ethereum wallets: `GET https://eth.blockscout.com/api?module=account&action=tokentx&address=<addr>&page=1&offset=100&sort=desc`
  every 5 min, plus `txlistinternal` for the WLFI Safe (its ETH leaves as internal transactions). Price each token only after
  the spam check (market cap >= $100M on `api/v2/tokens/<contract>`, Binance price within 15%).
- Show it on the office screen as information ("0xb317-type wallet opened $X short BTC"), never as an entry.

## Pelosi method (trader-pelosi) and why it does not change this

The Pelosi skill reads House Clerk PTR filings, which arrive 30-45 days after the trade: "fast, not early". The lesson carries
over exactly: a public label is always written AFTER the trade that earned it. What can be tested is the wallet's NEXT moves,
and those are what failed here. There is nothing earlier to read than the chain itself, and the chain was read.

## Method (fixed before looking at results)

- Events: Hyperliquid fills (30-min bursts; event when the position change reaches $1M / $5M / $25M; time = that fill + 60 s);
  Hyperliquid daily positions from `userFunding` (whole life, beats the fill cap; time = next 00:00 UTC); Ethereum transfers
  (same-direction within 1 h, inflow = up, outflow = down, USD at the Binance price). Directions: buy/long = up, sell/short = down.
- Outcome: next 5m open (Binance USD-M archive; Hyperliquid 1h candles for its xyz: equities) to +1 h / +4 h / +24 h, signed.
- Baseline: 100 random times within +-15 days, same market and direction. Excess = outcome - baseline (strips the trend).
- Independence: per market, events within 24 h of the last kept one dropped; t-stats on independent events; chronological
  halves must agree. EDGE needs >= 30 independent, t >= 3 and both halves > 0; WEAK t >= 2; TOO FEW < 20.
- Famous windows (excluded from verdicts, shown apart): 0xb317 9-12 Oct 2025, 0xe4d31c25 1-4 Mar 2025, 0x5d2f 20 Feb-10 Mar
  2025, 0x7ae4 Nov 2025.
- Fees: a round trip costs ~8 bp (0.04%/side). Any edge under ~10 bp is not tradeable even if it were real.

## API facts read on 2026-11-22 (rule 15)

- Hyperliquid `userFillsByTime`: ~10,000 most recent fills only (0xb317's start 20 Oct 2025 though it began 9 Oct).
  `userFunding`: 500 rows a call, recent rows hourly (`nSamples` null), older rows DAILY with `szi` = the day's average
  position and `nSamples` = hours held; goes back to the first position. `candleSnapshot`: last 5,000 candles.
- Blockscout (Etherscan API needs a key here): page x offset <= 10,000, so paging is by `endblock`; internal rows carry
  `transactionHash` + `index`, token rows no log index. Spam tokens with real names ("TESLA AI", fake "UЅDC") are common.
- Binance archive: HL "LIT" = Binance LITUSDT checked by price (median gap < 3%), kept. Markets with no candles at the fill
  times (HL xyz:SP500, CL, GOLD before 27 Apr 2026) are left out, and so is XCN (Binance and Blockscout prices 38% apart).

## Files
- `tools/supercomputer/engine/bin/insider-wallets.mjs` (fetch / study), `src/strategy/insiderWallets.js`, `test/insider.test.mjs` (6 tests).
- `tools/supercomputer/engine/proof/insider-wallets.json` (wallets, sources, per-wallet results, pooled, ranking, office copy).
- Cache `engine/.cache/insider/` (gitignored).
