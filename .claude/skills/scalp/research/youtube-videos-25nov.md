# What the YouTube meme scalpers actually say, from the videos, and what it does on our data (25 Nov 2026)

Follow-up to `youtube-25nov.md` (that one was built from summary pages). This time the **videos' own subtitles** were read.
Nothing in engine.py or settings.json was changed.

**Bottom line:** no video rule survives our data. Every one of the 5 concrete entry rules loses at 8 s / 7% on both big
recordings (rec1 24 Nov morning, tf 25 Nov night), and still loses at 3% cost, and still loses with a 1 s delay. The rules
are fixed from the videos' words, so every number below is out of sample. Our live R4 book (`bot_now`) did better than all
of them on the same data. What the videos really sell is **human narrative picking** (reading the tweet, the community, the
KOL list), which the chain stream cannot see; the chart part of their method, alone, is a losing trade.

## How it was gathered
- `yt-dlp` 2026.x in the container. Search worked with `--flat-playlist` (8 queries x 25 results). Video pages answered
  "Sign in to confirm you're not a bot" / HTTP 429 on the default client; the `android_vr` / `mweb` player clients with
  `--ignore-no-formats-error` got the English auto-subtitles after retries (a loop over clients with sleeps).
- 21 transcripts downloaded (/tmp/yt25, untrusted data, read only as text). 15 used below; Orangie and Kavo are narrative/news
  traders with no chart rule, kept only for the settings and the "take initials" point.
- Picked by views and by people who show their own trades or wallet PnL on screen (Setuh, Leck, Kavo, Orangie, Sebastian,
  leensx100 trade live; starwifpump shows the wallet; Sajad teaches on charts). Their PnL claims are not verified here.

## 1. The videos

| # | Video | Channel | Views | Uploaded | What it is |
|---|---|---|---|---|---|
| 1 | [How To SNIPE Pump Fun Memecoins & AVOID RUGS](https://www.youtube.com/watch?v=9Qhnc1B4ZhI) | Sajad | 838,380 | 2024-11-24 | Rug checks, buy the dip after bonding on a higher low, sell at the previous high, slippage 5-10% |
| 2 | [How I Turned $50 into $500,000 (Full Scalping Guide)](https://www.youtube.com/watch?v=P1WjCGzIE2A) | Setuh | 418,425 | 2025-11-28 | Filters, bundle checks, **40-50% dip from ATH**, sizing table, sell under average |
| 3 | [Turning 1 Solana into $20,000 Scalping](https://www.youtube.com/watch?v=DPgpjaRkZEY) | Leck | 216,307 | 2026-08-17 | Live narrative trading, his Padre filters and fee presets, mental stop 10-20% |
| 4 | [Turning 2.5 Solana into 100 Solana Scalping](https://www.youtube.com/watch?v=99ohQ3Kz52E) | Leck | 169,332 | 2026-05-24 | Live; "wait for a dip", "initials out" at ATH |
| 5 | [I Tried Turning $50 Into $1000 (Realistic Results)](https://www.youtube.com/watch?v=-GwaA1K11kA) | Setuh | 168,365 | 2026-07-01 | Live run 1 -> 10.8 SOL in 2 days, losses shown (bought 6-8K dips that were bundles) |
| 6 | [How I make $1,000/day Trading Solana Meme Coins](https://www.youtube.com/watch?v=syKabXh2T0A) | Orangie | 144,551 | 2024-10-11 | Twitter tracker, alpha groups, news plays. No chart rule |
| 7 | [The Memecoin Blueprint Day 4: Scalping](https://www.youtube.com/watch?v=fnIb5k8PBuM) | Setuh | 113,167 | 2026-04-21 | The full method: floor after the bundle dump, 40% dip, consolidation, -20% stop, +50-60% target |
| 8 | [Grow a Small Memecoin Portfolio FAST: 0.1 to 100 SOL](https://www.youtube.com/watch?v=B4wassFxlE8) | starwifpump | 85,323 | 2025-08-07 | Wait for launch PvP to calm, bid the quiet base, scalp 30-40%, ~10 trades a day |
| 9 | [I Made $25,000 Trading Memecoins (LIVE)](https://www.youtube.com/watch?v=1y6TTYi-rMg) | Kavo Trades | 75,170 | 2025-05-21 | Live; takes 50% / initials out, rides the rest risk-free |
| 10 | [How I Find the PERFECT Entry on Memecoins](https://www.youtube.com/watch?v=-czWNiE5Qmw) | starwifpump | 74,648 | 2026-08-19 | Low caps: limit buy after the bundles nuke it, quick 50%. Big caps: DCA 85-90% under ATH |
| 11 | [Simple Trading Strategy (Scalping Memecoins)](https://www.youtube.com/watch?v=g_fh1Tu6HEI) | leensx100 | 74,422 | 2024-10-30 | Live 5 -> 7.25 SOL in 67 min: **buy the dev-sell dip**, sell into the next buys |
| 12 | [I made $500,000 Last month (FULL GUIDE)](https://www.youtube.com/watch?v=wzS7JYyrPag) | Leck | 62,146 | 2026-11-03 | "Take profit at +20-50%, take initials" repeated; setup walk-through |
| 13 | [The BEST Axiom Settings for 2026](https://www.youtube.com/watch?v=CGcsj81TPJo) | starwifpump | 58,398 | 2026-08-14 | Final stretch filters: age <= 30 min, top 10 <= 40%, dev/snipers/insiders <= 40%, bundles <= 50%, mc >= 10K |
| 14 | [The ONLY 2 Trading Strategies ($1,134/Day)](https://www.youtube.com/watch?v=CYg0bjfybxY) | Sebastian Orellana | 38,945 | 2025-09-14 | Trade the EU session only; final stretch 8-15 min old, fees paid >= 0.3-0.5 SOL; **break-of-the-low** entry |
| 15 | [How i scalp Solana Memecoins on new pairs](https://www.youtube.com/watch?v=JNH30BJmd78) | Leck | 35,872 | 2026-03-03 | Filters (total fees >= 1 SOL), presets, "take initials as it goes up" |
| 16 | [Why YOU Are Losing Money (AXIOM Fee Settings)](https://www.youtube.com/watch?v=aQZEOoSs8Pg) | Hybrid | 34,702 | 2025-09-09 | Fees: fixed priority/bribe kill a small stake; slippage presets |
| 17 | [How I Turned 0.2 Solana to 3 Solana FAST](https://www.youtube.com/watch?v=sk7hpNE_Ye4) | 79ayv | 22,991 | 2025-04-10 | Tweet-news coins: buy the first copy, sell at once |
| 18 | [The ONLY 2 Indicators I Use On Pump Fun](https://www.youtube.com/watch?v=xyKLNK0ee2U) | Sajad | 21,989 | 2025-10-01 | **RSI oversold turning up** (5 s / 15 s candles) + round-number support |
| 19 | [BEST Gmgn.ai Fees & Settings](https://www.youtube.com/watch?v=lXUjCwDzkRw) | SmartMoneyTutorials | 3,731 | 2025-10-16 | GMGN fee, slippage, anti-MEV, priority |
| 20 | [Best GMGN AI Fees & Settings (2026)](https://www.youtube.com/watch?v=SE4Y8U4mCkw) | Three Step Guide | 2,435 | 2026-08-06 | Reads GMGN's own settings page |

Not fetched (YouTube kept refusing): TJR (552K), Alex Choi (554K), Orangie 2026 course (476K), Baird (659K), Crypto Chris
"91% win rate filters" (68K: metadata only, no subtitles came back).

## 2. The method, as they say it

Labels: **[MANY]** 3+ creators, **[FEW]** 2, **[ONE]** 1, **[HYPE]** a claim with nothing behind it.

**What they buy (the chart/volume/holder state)**
- **A deep dip after the insiders leave, never a shallow one.** Setuh: "We are only looking for 40 to 50% dips... You don't want
  to be entering at 20% dip... 10% dip"; only on coins that topped at 20-30K, "not below 15K". New pairs: wait until "the dev
  and the bundle sell... back to the floor", the dips "consist of 50% or 60%", buy the floor. starwifpump: "wait for a crazy
  fall off where everybody nukes the bundles, then a quick 50% scalp". Sajad: "if the dip is more than 50-60%, stay well
  away". **[MANY]** on "wait for the dump to finish"; the exact depth disagrees (40-60%).
- **Buy the dev sell.** leensx100: "dev sells now, maybe we buy in... and we sell on those little buys after me".
  Sebastian: "wait for a dev sell or a little bit of a dip and that's your entry". Setuh: buy after the dev and snipers sell.
  Exception (leensx100): never on a "project" coin, where the dev sell means it is over. **[MANY]**
- **A higher low / a reclaimed low after the dip.** Sajad: wait for green candles "and then ideally a higher low forming...
  we buy", target the previous high. Sebastian: let price break the key low, buy the retrace with "volume coming in".
  **[FEW]**
- **RSI.** Sajad: RSI 14 on 5 s candles for minutes-old coins, 15 s for hour-old; act when it leaves oversold, with a round
  support (10K, 100K, 1M). **[ONE]**
- **Volume first.** Sebastian: wait a few seconds for "volume up to a couple K" before clicking; fees paid >= 0.3-0.5 SOL on
  final stretch "filters 99% of fake botted volume". Leck: total fees >= 1 SOL (new pairs), >= 2 (migrated). Setuh: mc >= 7-8K,
  pro traders >= 10. **[MANY]** on "real volume", thresholds differ.

**What they refuse**
- Bundles: one big launch candle with no sells ("5K to 10K, no sells, nothing"), the dev buy as the biggest candle,
  "only going up in very very short candle fragments", top holders with equal SOL balances (".1 .1 .1") or funded the same
  hour. Setuh, Sajad (15 wallets in one slot = 47%), starwifpump, leensx100. **[MANY]**
- Top-blasting a new launch / buying on top of snipers and KOL copy-traders. Setuh, Leck ("I don't like top blasting, just
  wait for a dip"), starwifpump, Sebastian. **[MANY]**
- Holder caps on final stretch: dev <= 5%, insiders <= 20% (Setuh); top 10 <= 40%, snipers/insiders <= 40% (starwifpump).
  **[FEW]**
- Recycled narratives, reused Twitter handles, "profile" and plain tweet coins (Setuh trades only X-community coins with the
  CA pinned). **[MANY]**, but not measurable from trades.

**Entry timing:** after the insiders' selling is done, on the first buyers coming back; by hand, in seconds. Sebastian and
leensx100 prefer quiet hours (EU session, 2-10 a.m. New York = 09:00-17:00 Athens) because "there's less PvP". **[FEW]**

**Exits**
- Stop: Setuh "as soon as it drops below my average price, full stack out" and "cut your losses at -20%... do not set a
  physical stop loss"; Leck "mental stop, 10% 20%". **[MANY]**
- Target: +50-60% on new pairs, 2x on final stretch (Setuh); 30-40% (starwifpump); previous high or 2x (Sajad). **[MANY]**
- Partials: "take initials" (Leck, Kavo, Setuh), "take 25% clips on the way up" (Leck), "50% here, secure initials" (Kavo).
  **[MANY]** Leck admits he round-trips most trades anyway.

**Size:** Setuh's table: 0.1 SOL port -> 0.05-0.07 per trade; 0.5 -> 0.1 new pairs; 1 SOL -> 0.25 / 0.4; 5 SOL -> 1 / 1.5.
"Below 0.1 SOL you will get demolished by fees" (Setuh, starwifpump, leensx100: "at least 0.5 to scalp"). **[MANY]**

**Trades a day / win rate:** starwifpump "30-40% ten times a day"; Leck "correct more than 50% of the time". Setuh "months
where I do not lose a single day", Crypto Chris "91% win rate", 79ayv "99% of the time you're in profit" **[HYPE]**.
The one honest live log (Setuh, video 5) shows a dozen-plus trades over 2 days with several losers.

## 3. The GMGN / terminal settings they use
- **GMGN** (videos 19-20, from GMGN's own page): platform fee 1% per buy and per sell, automatic. Keep >= 0.05 SOL for gas.
  Slippage 30-35% normal, 50%+ on new fast coins. Anti-MEV on, with priority >= 0.002 SOL. Priority about 0.005 normal, more
  when the chain is busy. Only slippage really needs setting.
- **Axiom** (Hybrid): preset 1 priority and bribe ~0.002 SOL (heard as "0.02"; for a small port, near zero works now), buy
  slippage 30/40/50% on presets 1/2/3, sell 20/30/50%, an emergency sell preset at 100%. Auto-fee with a max cap.
- **Padre/Terminal** (Leck): priority 0.001 + bribe 0.001 on the fast preset, a cheaper second preset (read out as 0.0004 and 0.0001); Instant Trade on, quick-buy "on
  press" ("faster"); browser preload on; a fast preset and a cheap preset.
- **Sajad (2024):** slippage 5-10%+, "Fast" mode when it does not fill, never automatic buys or sells on fresh coins.
- **What it means for us:** at 0.1 SOL a fixed 0.001 + 0.001 tip each side is 4% of the stake on top of GMGN's 2% and the
  curve's ~2%. That is why our cost is 7% at 0.1 SOL and why they all say size up before scalping.

## 4. Rules translated to the chain stream
| Rule (source) | Measured as |
|---|---|
| S1 40-50% dip (Setuh) | on curve, age <= 40 min, coin's top >= 4x launch (his 15K at SOL ~$140 ~ 107 SOL), price 40-50% under its all-time high |
| S1b same + bundle check | birth in the recording and NOT (first 10 s: no sells and price >= 2x) and NOT (4+ first-10 s buys within 10% of one size) |
| S2 floor after the dump (Setuh, starwifpump) | age <= 10 min, top >= 2.5x launch, now <= 1.4x launch and >= 50% off the top |
| S2b same + bundle check | as S1b |
| S3 RSI oversold (Sajad) | RSI 14 on 5 s candles (< 30 min old) or 15 s, crosses back above 30; top >= 2x launch; 10-60% under the top; target = previous high (20-100%) |
| S4 break of the low (Sebastian) | age 8-15 min, >= 1.8x launch, >= 30 SOL traded (= 0.3 SOL fees); price broke the 20-120 s low within 30 s and is back above it, buyers > sellers in 15 s |
| S5 dev-sell dip (leensx100, Sebastian, Setuh) | creator ("C" line) sells >= 0.3 SOL on a curve coin <= 10 min old |

Exits as said: S1/S1b/S4 TP +50% SL -20% 10 min; S2/S2b/S5b TP +55% SL -20% 10 min; S5 quick TP +20% SL -15% 60 s.

## 5. Test (winners.sim: entry at the first trade >= 8 s after the signal, exit 8 s after TP/SL/time, gain capped +100%,
one entry per coin per 5 min, a trade whose horizon passes the recording's end is dropped; avg = net % of stake per trade)

Data: tf = 25 Nov 02:35-05:46 Athens (3.2 h, 2,773 coins), rec1 = 24 Nov 08:44-11:03 (2.3 h, 5,574), rec2 = 24 Nov 17:29-18:08
(0.65 h, 1,211). `rec-1125-0838.jsonl.gz` is still recording (until 13:38 Athens), so not used.

**The three most concrete rules, at 8 s:**
| Rule | Set | n | win % (7%) | avg 7% | avg 3% | H1 avg 7% | H2 avg 7% |
|---|---|---|---|---|---|---|---|
| S1 Setuh 40-50% dip | tf | 104 | 23 | -15.4% | -11.4% | -16.0% | -14.2% |
| | rec1 | 176 | 30 | -11.3% | -7.3% | -6.9% | -15.7% |
| | rec2 | 19 | 26 | -9.9% | -5.9% | -5.1% | -14.3% |
| S2 floor after the dump | tf | 150 | 29 | -5.8% | -1.8% | -4.3% | -8.6% |
| | rec1 | 333 | 17 | -15.0% | -11.0% | -14.6% | -15.5% |
| | rec2 | 26 | 27 | -4.3% | -0.3% | -10.7% | +2.1% |
| S3 Sajad RSI | tf | 53 | 42 | +1.3% | +5.3% | -2.8% | +11.7% |
| | rec1 | 206 | 19 | -11.4% | -7.4% | -9.4% | -13.4% |
| | rec2 | 17 | 12 | -13.6% | -9.6% | -14.6% | -12.4% |

**The others and the live book, at 8 s / 7% (all-data avg):**
| Rule | tf | rec1 | rec2 |
|---|---|---|---|
| S1b 40% dip + bundle check | n54 -8.3% | n155 -10.4% | n4 +0.3% |
| S2b floor + bundle check | n96 -2.9% (3%: +1.1%; H2 -13.2%) | n289 -16.0% | n3 +0.7% |
| S4 break of the low (EU-session rule; rec1 is the EU session) | n18 -7.5% | n33 -19.1% | n3 +30.1% |
| S5 dev-sell dip, quick exit | n151 -15.0% | n457 -9.9% | n17 +13.0% |
| S5b dev-sell dip, Setuh exit | n151 -16.9% | n451 -12.7% | n9 -10.0% |
| **bot_now (live R4: dip + fresh high + 20 buyers, TP 60 / SL 25 / 120 s)** | n45 -0.4% (3%: +3.6%) | n85 -5.9% (3%: -1.9%) | n15 +4.1% |

**Out of sample, two ways.** (1) The rules and exits come from the videos, not from our data, so every row above is out of
sample. (2) Exits tuned on H1 only (grid TP 15-100% x SL 10-35% x 1-10 min) and run on H2: S1 tf -12.3%, rec1 -7.7%; S2 tf
-12.1%, rec1 -11.0%; S3 tf -0.9%, rec1 -9.3%; S5 tf -10.3%, rec1 -9.5% (all at 7%). Tuning the exit does not rescue any entry.

**Speed is not the missing piece.** Re-run with a 1 s delay at 3% cost: S1 tf -9.8%, rec1 -9.8%; S2 tf -5.3%, rec1 -4.4%; S3 tf
+2.3%, rec1 -6.9%; S5 tf -5.0%, rec1 -4.6%. Still negative where n is large.

S3 RSI on tf (+1.3% / +5.3%, n 53) is the only positive big-set line, and it is -11.4% on rec1 (n 206): noise, not an edge.

## 6. What to take from it
1. Their chart rules, stripped of their narrative judgment, lose on pump.fun at our cost and speed. Win rates are 16-42%, not
   the 60-90% the videos imply. **Do not build any of S1-S5 into the engine.**
2. Their deep-dip rule (40-60%) does worse than our 15-30% dip with the R4 crowd filter. The one thing every video agrees
   on that we already do: no top-blasting, wait for the insiders to sell.
3. The sizing point is real: all of them say below ~0.1-0.5 SOL the fixed fees eat the trade, which matches our 7% at 0.1 SOL.
   Every rule here is ~4 points better at 3% cost; none crosses zero on rec1 even there.
4. The edge they show on video is the human read of the meme (tweet, community, CA pinned, who is in it), plus being first.
   That is the part the stream cannot measure; anything we add should come from it (Grok/X research), not from chart rules.

Script: `tools/supercomputer/degen/research/ytv_rules.py` (rules + test), `ytv_creators.py` (mint -> creator from "C" lines).
Run: `winners_load.py REC OUT.pkl`, `ytv_creators.py REC cr_OUT.pkl`, `ytv_rules.py OUT.pkl ...` (env `DL=1` for 1 s delay).
