# Open-source pump.fun bots, read and replayed (25 Nov 2026)

**Answer first:** none of the GitHub bots carries an edge that beats our costs. The four most distinctive entry/exit logics
were replayed on our recordings with the parameters their repos publish. All four lose at 8 s / 7 % (our GMGN world). The one
with a real sample (RIDE40, 148 trades) is -5.5 % a trade at 8 s / 7 %, -1.5 % at 8 s / 3 % and +1.3 % at 2 s / 3 %, but
-3.5 % without its best 3, and it flips sign from one recording to the next. The honest repos that published long tests
found the same: buying dips and copying top wallets lose after costs. What the repos do show is how they land fast, and
that puts a real round trip near 3-4 % at 0.1 SOL, against our ~7 % on GMGN.

Search: `gh search repos` for "pump.fun bot", "pumpfun sniper", "pumpswap trading bot", "solana memecoin scalper",
"pump.fun copy trading", "gmgn bot", "pumpfun", "pump-fun-bot", "solana sniper bot", "pump fun bonding curve" and
"solana copy trading", ranked by stars. Most high-star hits are star-farmed adverts: they link to Telegram, ship a "Windows
release" exe, or have keyword-stuffed names. Those were skipped as likely wallet drainers. 12 repos were cloned with
`--depth 1` into `/tmp/ghbots`. They were read only. Nothing was run, nothing was installed and no key was used.

## The repos

| Repo | Stars | Last commit | License | What it is |
|---|---|---|---|---|
| [chainstacklabs/pumpfun-bonkfun-bot](https://github.com/chainstacklabs/pumpfun-bonkfun-bot) | 1,102 | 2026-11-24 | Apache-2.0 | Python launch/migration sniper, the reference open-source bot |
| [1fge/pump-fun-sniper-bot](https://github.com/1fge/pump-fun-sniper-bot) | 300 | 2024-08-01 (archived) | none | Go block-0 sniper with Jito and creator vetting |
| [TreeCityWes/Pump-Fun-Trading-Bot-Solana](https://github.com/TreeCityWes/Pump-Fun-Trading-Bot-Solana) | 224 | 2024-05-26 | none | JS toy: scrapes the page, +25 % / -10 % |
| [WhoIsTyfur/makefun-memecoin-backtest-48h](https://github.com/WhoIsTyfur/makefun-memecoin-backtest-48h) | 1 | 2026-11-09 | MIT | make.fun bounty, "sprint to graduation" (**SPRINT**) |
| [A156413/u-riidzhsn-pump-fun-bot-sprint-…](https://github.com/A156413/u-riidzhsn-pump-fun-bot-sprint-make-bot-and-win-cb203fed) | 0 | 2026-11-24 | MIT | make.fun bounty, pullback rider (**PULLBK**) |
| [Omar08263/pumpfun-paper-sprint-bot](https://github.com/Omar08263/pumpfun-paper-sprint-bot) | 0 | 2026-11-24 | MIT | make.fun bounty, launch flip + 40-SOL migration ride (**RIDE40**) |
| [Iamendlesss/the-watchman](https://github.com/Iamendlesss/the-watchman) | 1 | 2026-11-11 | none | TS paper bot, rug gate and staged exits (**WATCH**) |
| [wahazzin/memecoin-trader](https://github.com/wahazzin/memecoin-trader) | 0 | 2026-11-24 | none | Pre-registered research over 47 days of recorded data: the most honest numbers found |
| [kaiserern/Kaiser.charon](https://github.com/kaiserern/Kaiser.charon) | 80 | 2026-10-25 | none | JS Telegram screener + ML gate, with its own backtest audit |
| [0xfnzero/sol-trade-sdk](https://github.com/0xfnzero/sol-trade-sdk) | 362 | 2026-11-22 | MIT | Rust landing SDK: multi-relay (Jito, Nextblock, ZeroSlot, Helius Sender…) |
| [mortdeus/solana-copy-sniper-mev-trading-bot](https://github.com/mortdeus/solana-copy-sniper-mev-trading-bot) | 4,522 | 2026-11-16 | BSD-3 | Node copy/sniper; the star count looks farmed (Telegram funnel); defaults 2x TP / 50 % SL |
| [h100envy/gem-search](https://github.com/h100envy/gem-search) | 235 | 2026-10-09 | MIT | Rug X-ray (bundles, linked wallets, dev history) |

Star counts and pushed dates are from the GitHub search API on 25 Nov. Last-commit dates are from the clones. The GitHub
REST metadata endpoint is blocked in this session, so the licenses come from the search results.

## Their logic, from the code

**Entries**
- **chainstack**: buys on the create event (`max_token_age` 0.001 s from detection) or on migration. Optional checks:
  skip mayhem coins, top holders ≤ 30 %. Default exit is time based (sell 15 s after the buy), or TP 40 % / SL 40 % / 15 s max.
- **1fge**: block 0. It buys only if the creator's own first buy was 0.5-2.5 SOL, it is the creator's first coin, and none of
  the creator's last 3 funders ever created a coin (an exchange counts as safe). Exit: when the creator sells (polled every 100 ms).
- **SPRINT** (WhoIsTyfur): curve real SOL 39-60, coin 40-120 slots old (16-48 s), ≥ 30 distinct buyers. The launch group
  (wallets that bought in the create slot or the next one) can pull ≤ 16 SOL by selling, and no single wallet can pull > 11 SOL.
  Holds to graduation. Floor exits: real SOL 20 under the entry, or 40 under the peak.
- **PULLBK** (A156413): age ≥ 240 s, price ≥ 1.8x the create price, price at 60-92 % of the 24-min high, ≥ 3 % off the 4-min
  low, 6-min net flow ≥ -0.5 SOL with ≥ 3 buyers and sold/bought ≤ 0.6, last 2 min net ≥ +0.2 SOL, creator has not sold.
  Exits: TP 80 %, SL 18 %, trail 8 % once up 10 %, creator sell, no trade for 480 s, 6-min net < -1 SOL, 8,000 s max.
- **WATCH** (the-watchman): decides 180 s after the create. Real SOL 25-40, ≥ 15 buyers, buys ≥ sells, top-10 ≤ 35 %,
  creator holds ≤ 20 % and has sold ≤ 25 %, buys within 2 slots of the create ("bundled") ≤ 25 %. Exits: graduation,
  creator sold ≥ 50 %, SL 25 %, sell half at 2x, then all at 4x or on a 25 % trail, time stop at 30 min if under +20 %.
- **RIDE40** (Omar): buy the trade on which the curve first holds 40 SOL. Exits: TP +100 %, SL -15 %, trail 30 % once up
  50 %, 2,000 s max, graduation. Its own sweeps say "buying the 2x cross is buying the top: 40 of 47 later 5x coins dipped
  below -25 % first."
- **Kaiser.charon**: mcap 50-100K, holders ≥ 300, liquidity ≥ $5K, SL -15 %, 15 % trailing TP, plus an ML "runner" gate.
- **Rug detection** across them: creator first-coin and funder history (1fge), launch-slot group and whale sellable SOL
  (SPRINT), top-10 / creator / bundled share (WATCH, wahazzin C1-C5), mayhem flag (chainstack), equal-size buyer sizes (wahazzin C3).

**Sizing**: fixed small stakes (0.0001-0.05 SOL) in the snipers. SPRINT stakes 45 % of equity with a drawdown governor.
WATCH stakes 3 % of the wallet, max 4 open, with a 35 % daily-loss halt.

## Results they claim, and whether they look real

| Repo | Claim | Verdict |
|---|---|---|
| SPRINT | +27 SOL on 7 trades (dev window) | Not real-world. The replay closes each position at the completing trade's price with no delay. It is 7 trades, tuned on those same 7. |
| RIDE40 (Omar) | +0.41 SOL over 133 round trips | Thin, and mostly launch-flip filler. |
| Kaiser.charon | STATUS: +52.6 SOL on 34 trades; audit: 1,146 dry-run trades, +5.1 SOL first half, **-3.9 SOL second half** | The audit is real and shows the edge decaying. The STATUS number is early and small. |
| wahazzin (47 days, pre-registered, sealed holdout) | Dip 40-50 % from a ≥ 5x high: **-18.8 % / -22.7 %** a trade. Copy top-50 wallets at 1/2/5 s: **-12.5 / -14.9 / -19.6 %** a trade. Rug gate C1-C5: no lower dead-rate. | Real and negative. The top wallets do keep winning (holdout +0.44 SOL a position), but copying them seconds late loses. This matches our own copy tests. |
| 1fge | Blog post, no numbers in the repo | Not verifiable. Archived in Aug 2024. |

## Our test (github_bots.py, parameters exactly as published, no tuning)

Data:

| Recording | Hours | Coins |
|---|---|---|
| tf.jsonl (25 Nov tourney feed) | 3.18 | 699 |
| rec1 | 2.32 | 1,788 |
| rec2-outside | 0.65 (the gzip ends early) | 499 |

Mayhem coins are excluded. `rec-1125-0838` was left out because stream.py is still writing it (it is not complete). Fills
use the first trade at or after signal + delay. Every exit trigger also fills at the first trade at or after trigger + delay.
A graduation exit uses the price after migration, not the completion price.

Out of sample: every rule and number comes from the repos, so all of it is out of sample for them.

### Pooled over the three files (H1 / H2 = first / second half of each file)

| Strategy | World | n | Win | Avg net | Median | H1 | H2 | Without best 3 |
|---|---|---|---|---|---|---|---|---|
| SPRINT | 8 s / 7 % | 4 | 25 % | -4.7 % | -30.2 % | n0 | n4 -4.7 % | -51.5 % |
| SPRINT | 8 s / 3 % | 4 | 25 % | -0.7 % | -26.2 % | n0 | n4 -0.7 % | -47.5 % |
| SPRINT | 2 s / 3 % | 4 | 25 % | +10.9 % | -45.0 % | n0 | n4 +10.9 % | -50.1 % |
| PULLBK | 8 s / 7 % | 21 | 24 % | -9.3 % | -8.8 % | n6 +1.3 % | n15 -13.5 % | -15.7 % |
| PULLBK | 8 s / 3 % | 21 | 29 % | -5.3 % | -4.8 % | n6 +5.3 % | n15 -9.5 % | -11.7 % |
| PULLBK | 2 s / 3 % | 21 | 43 % | -2.1 % | -3.1 % | n6 +8.8 % | n15 -6.5 % | -11.3 % |
| WATCH | 8 s / 7 % | 4 | 25 % | -1.9 % | -28.2 % | n2 +32.2 % | n2 -35.9 % | -46.3 % |
| WATCH | 8 s / 3 % | 4 | 25 % | +2.1 % | -24.2 % | n2 +36.2 % | n2 -31.9 % | -42.3 % |
| WATCH | 2 s / 3 % | 4 | 25 % | +0.5 % | -27.0 % | n2 +28.1 % | n2 -27.0 % | -43.5 % |
| RIDE40 | 8 s / 7 % | 148 | 27 % | **-5.5 %** | -17.2 % | n73 -3.3 % | n75 -7.6 % | -9.1 % |
| RIDE40 | 8 s / 3 % | 148 | 30 % | -1.5 % | -13.2 % | n73 +0.7 % | n75 -3.6 % | -5.1 % |
| RIDE40 | 2 s / 3 % | 150 | 28 % | +1.3 % | -15.6 % | n73 -0.9 % | n77 +3.3 % | -3.5 % |

### RIDE40 per file, average net (the only strategy with a sample)

| Recording | 8 s / 7 % | 8 s / 3 % | 2 s / 3 % |
|---|---|---|---|
| tf | n52, 13 % win, -20.7 % | -16.7 % | -12.3 % |
| rec1 | n67, 34 % win, +7.6 % (both halves positive, +0.2 % without best 3) | +11.6 % | +9.6 % |
| rec2 | n29, 34 % win, -8.5 % | -4.5 % | +6.0 % |

RIDE40 exits at 8 s: on rec1 about 25 stops, 30 trails, 9 graduations and 5 take-profits. tf and rec2 have the same mix.
It makes money only on the day a few coins graduate, and loses on the others: a regime bet, not an edge.

### What the other strategies did
- **PULLBK**: 21 trades. Losing in every world. Its second half is clearly negative.
- **SPRINT and WATCH**: about 1-2 signals per recording hour. 4 trades each cannot be judged. SPRINT's own author saw only
  7 a day. Their medians are -25 % to -45 %, and only one outlier keeps the averages near zero.

## Speed and landing: what they do, and the cost per trade it implies

- **Detection.** chainstack listens through Geyser gRPC, shreds, logs or blocks. With `extreme_fast_mode` it makes no RPC call
  between seeing the create and sending the buy. 1fge used Jito's Geyser and checked its exits every 100 ms. Ours is the free
  logsSubscribe socket plus the GMGN cursor, which gives us about 8 s.
- **Priority fee.** chainstack and 1fge both use a fixed 200,000 µlamports per CU. On a ~100K CU buy that is about 0.00002 SOL.
  wahazzin measured the real median at 0.00005 SOL a trade (p90 0.0015). the-watchman budgets 0.0005 a side.
- **Tips.** 1fge tips the 75th percentile of landed Jito tips, read live from Jito's tip stream, and drops the priority fee when
  the leader runs Jito. sol-trade-sdk sends the same signed transaction to many relays at once. Its minimum tips are coded per
  relay: Jito 0.00001 SOL, Helius Sender 0.0002, Nextblock / Temporal / Soyas 0.001. It also uses durable nonces and a
  prebuilt-transaction cache.
- **Cost at 0.1 SOL.** The pump.fun curve fee is 1.25 % a side (0.95 protocol + 0.30 creator in their code), so 2.5 % a round
  trip. Add priority and tip of 0.0001-0.0007 SOL a side, which is 0.2-1.4 %. The 0.00204 SOL token-account rent comes back if
  the account is closed after the sell (chainstack's `cleanup: after_sell`); otherwise it costs another 2 %. Slippage comes on
  top. In total, **about 3-4 % a round trip with our own sender, against ~7 % on GMGN.** Speed also moves the result: RIDE40
  goes from -5.5 % (8 s / 7 %) to -1.5 % (8 s / 3 %) to +1.3 % (2 s / 3 %). Even at the best world it is still not positive
  without its top 3 trades.

## What this changes for us
- Nothing to put into engine.py. No published logic survives 8 s / 7 %, and none is clearly positive at 2 s / 3 %.
- These things agree with our own findings: copying wallets late loses, dip buying loses, and edge decays inside two weeks
  (Kaiser's audit).
- Worth taking from the repos:
  - The landing stack: one signed transaction sent to several relays, a tip at the live 75th percentile, and the token account
    closed after each sell. That is the only lever that moved every strategy here by 4-6 points.
  - The cheap rug features (launch-group sellable SOL, whale sellable SOL, creator first-coin), as filters to test inside our
    own scalp rules.

Script: `tools/supercomputer/degen/research/github_bots.py FILE…` (takes under 10 s for all three files).
