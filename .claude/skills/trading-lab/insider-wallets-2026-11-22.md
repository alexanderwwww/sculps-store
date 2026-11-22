# "Insider" wallets, tested (2026-11-22)

Alex's question: do wallets that are publicly called insiders make big moves BEFORE big price moves, often enough for the
office to use them as a signal or a veto (not blind copying)? Every number here comes from code run on 2026-11-22
(`tools/supercomputer/engine/bin/insider-wallets.mjs`, pure parts in `src/strategy/insiderWallets.js`, test
`test/insider.test.mjs`). Wallet list, sources and every result: `tools/supercomputer/engine/proof/insider-wallets.json`.
Read `smart-money-2026-11-22.md` first: copying top-PnL Hyperliquid wallets already failed out of sample.

## Bottom line (read this first)

**The insider edge is a handful of famous trades, and the same wallets show none of it afterward.** The famous trades are
real and big: the 10 Oct 2025 whale's short, the 2 Mar 2025 reserve long. Take those days out and test every other large
move the same wallets made: nothing beats random. No wallet earns EDGE; one cell reaches t 2.7, which is what chance gives
when you test this many cells. The wallets are picked BECAUSE of one lucky or informed trade, so counting that trade only
proves they were picked well.

- **Recommendation: watch-list only.** Not a trade signal. As a veto it has no proven value either: if their moves do not
  predict price, standing aside when they disagree only cuts trades. Keep "do not fight a fresh $100M+ position from these
  addresses" as a cheap risk rule if Alex wants one, labelled as unproven.
- **Enough events to matter? No.** The four Hyperliquid wallets made 106 independent $1M+ moves (one per market per 24 h)
  outside their famous windows; three of them are now dead or idle (0xb317 liquidated 31 Jan 2026 and down $128.9M lifetime;
  0xe4d31c25 has not traded since 3 Mar 2025). Entity wallets (WLFI, Trump, market makers) move tokens on Ethereum rarely,
  and a transfer does not say buy or sell. RESULTS-EVM

## The wallets (ranked)

Ranked by verdict, then the 24 h excess t on independent events outside the famous window. "Independent" = one per market per
24 h. Excess = the move after the event in the wallet's direction minus the same at 100 random times within +-15 days.

RANK-TABLE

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

RESULTS-DETAIL

## Copy with the office bench (lab.js)

COPY-RESULT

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
  times (HL xyz:SP500, CL, GOLD before 27 Apr 2026) are left out.

## Files
- `tools/supercomputer/engine/bin/insider-wallets.mjs` (fetch / study), `src/strategy/insiderWallets.js`, `test/insider.test.mjs` (6 tests).
- `tools/supercomputer/engine/proof/insider-wallets.json` (wallets, sources, per-wallet results, pooled, ranking, office copy).
- Cache `engine/.cache/insider/` (gitignored).
