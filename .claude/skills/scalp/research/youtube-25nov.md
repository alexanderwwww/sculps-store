# How meme scalpers pick entries, and what they refuse to buy (research, 25 Nov 2026)

Read-only web research. No trading or code was changed. The goal: find out why our bot loses buying 15-30% dips under the 5-minute high, using what
profitable or experienced Solana meme traders say, and turn each claim into something the chain stream can measure.

**How it was gathered:** YouTube transcripts were read through SozAI transcript pages and gist.ly summaries (YouTube itself was not fetched directly).
Trader profiles came from on-chain tracker write-ups. Two academic papers were read, one of them from its PDF. Every number below is quoted from its
source. Where a source gives no number, none is invented: the rule says "threshold: ours to fit". Sources that could not be read are listed at the end.

Labels: **[MANY]** = 3+ independent sources say it. **[FEW]** = 2 sources. **[ONE]** = one source. **[HYPE]** = marketing or unverified profit claims;
do not build on it.

---

## 1. Sources

| # | Title / author | URL | What it claims |
|---|---|---|---|
| 1 | "How I Turned $50 into $500,000 Trading Memecoins (Full Scalping Guide)", Setuh (YouTube, transcript) | https://sozai.app/transcript/turned-50-into-500000-trading-memecoins-scalping-guide/ | Pump.fun-only scalping. Filters: min mcap 7,000, insiders max 20%. Buys a **40-50% dip from ATH**. Exits the moment price is below average entry. Shows a bundle-spotting method. Profit claims unverified [HYPE]. |
| 2 | "How I Made $450,000 Trading Memecoins in 30 Days", Orangie (YouTube, transcript) | https://sozai.app/transcript/made-450000-trading-memecoins-30-days/ | Narrative/catalyst trader, not a scalper. Waits for active markets ("dead volume" avoided), rarely browses new pairs, admits "sometimes I'm exit liquidity". Takes profit in slices. |
| 3 | "Comment trader les Memecoins ? Formation Memecoins débutant", Alex Cooks (YouTube, FR transcript) | https://sozai.app/transcript/trader-memecoins-guide-debutant/ | GMGN filters: total fees paid >= 0.15 SOL (0.2 suggested), or the coin is likely bundled. Migrated coins need >= 2 SOL of fees. Avoid fresh-wallet holder lists and straight-up charts with no tracked wallets. Exit when momentum stalls or volume dies. |
| 4 | "5 Things I Wish I Knew Before Trading Memecoins", Ethan Prosper (YouTube, transcript) | https://sozai.app/transcript/wish-knew-before-trading-memecoins-mistakes/ | Avoid unnatural launch candles ("initial buys are super high. There's no sell"), fresh wallets that never sold, and single-candle moves ("50 to 150k in one candle is unrealistic"). "You should not be copy trading." Sponsored video. |
| 5 | "How He Turned $300 into $200,000 Trading Memecoins in 1 Trade", guest "Cottage" (Kick stream, transcript) | https://sozai.app/transcript/turned-300-into-200000-memecoin-trade/ | Holder, not scalper. Narrative and holder quality first. Avoid copy trading. Survivorship-biased [HYPE on returns]. |
| 6 | "Inside Soul Onchain Trading: Secrets from Top Traders" (YouTube UHs0tP2z6Tc, gist.ly AI summary) | https://gist.ly/youtube-summarizer/inside-soul-onchain-trading-secrets-from-top-traders | Cupsey: "throwing into anything with a pulse", cuts "nothing" coins at once, holds from seconds to a couple of hours, peaked at 300+ coins/day. Another trader ("Profits") estimates ~80% of big runners are "crime" (insider/multi-wallet). |
| 7 | Satsdats AMA, fomo "In the Trenches" ep. 16 (article summary) | https://fomo.family/blog/trading-strategies/satsdats-crypto-trading-blowups-onchain-strategy | Does not snipe launches under 100K mcap. Best results on 5-10M mcap. Exit: loses the 9-EMA on 1 h, "you cut". Cut losers fast, "Do not pray for breakeven". |
| 8 | "Degenesis: How to source memes to trade, perform DD, and size your bets", William Lee (Substack, Jun 2024) | https://boltzmannsoul.substack.com/p/degenesis-how-to-source-memes-to | Any holder > 5% is a red flag; top 10 > 30% on a young token is "very dangerous". Avoid curves that are "too smooth". Fast check "within 1 minute". Kelly sizing of ~1% of bankroll. |
| 9 | "How to trade memecoins" interview with "Mr. Krabs", David Z. Morris (Substack, partly paywalled) | https://davidzmorris.substack.com/p/how-to-trade-memecoins-interview | Skips pre-bonded pump.fun coins. Volume below market cap = "a lot of supply is concentrated". |
| 10 | "Cented, the '7-Second Trader'" (KuCoin News, data from cielo.finance and cookin.fun) | https://www.kucoin.com/news/flash/cented-the-7-second-trader-sparks-debate-over-meme-coin-ecosystem | Median hold 7 s, 308,666 trades in 357 days, win rate 62.3%, ~$33 per trade. Copying him with a **10 s delay and a 10 min hold returned -21.3%**. |
| 11 | "Cupsey Solana trader" profile (uwuu.ai, own tracking) | https://uwuu.ai/blog/cupsey-solana-trader | 30 days: 2,346 trades, 94.25% win rate, ~$191 per trade. Edge is "buying early, as one of the first buyers", exits "before the inevitable fade", cuts losers at once. The site sells copy trading [HYPE risk]. |
| 12 | Bubblemaps allegation on Cupsey (Crypto Briefing, search snippet only) | https://cryptobriefing.com/bubblemaps-alleges-cupsey-solana-wallet-scheme/ | Alleges a ~30-wallet cluster that sold into copy-trader demand (~$1.74M). An allegation, not a finding. It matters because copied buyers become the exit liquidity. |
| 13 | Low-cap Solana backtest, ketchupjl (personal blog) | https://ketchupjl.github.io/backtesting | 220+ tokens, 15 s candles. **Buy/sell ratio >= 1.6** in the 5 min before entry was the core filter. Raising it from 1.2 to 1.6 helped more than any TP/SL change. TP +50%, SL -25%, timeout 6 min. Tight exits (TP 20 / SL 10) gave >70% wins but low profit. "Most failed tokens collapse within the first 8 minutes." No fees or latency modelled. |
| 14 | "Predicting the success of new crypto-tokens: the Pump.fun case", Marino, Naviglio, Tarantelli, Lillo (arXiv 2602.14860) | https://arxiv.org/html/2602.14860v1 | 655,770 tokens, 0.63% graduated. Most informative predictor: reaching a given curve level in **fewer swaps** (trading intensity). A higher non-bot trade share also helps. 92.22% of tokens with 30+ swaps had at least one detected dump. |
| 15 | "Decompose Market Manipulation Strategies: Evidence from On-chain Meme Coin Market", Ding, Luo, Xu (SBFC 2025) | https://sbfc.sydney.edu.au/2025/papers/SBFC2025_4G3_P154.pdf | 6,000 pump.fun coins. Creators are the most frequent dumpers ("roughly half of cases"). Rat bots (creator wallets in the creation block) lengthen the pump and shorten the dump. Wash-trading bots raise participation ~98%, comment bots ~116%, with no gain in trader profit. Winners avoid "manipulated, crowded, high-profile coins" and start >50% of dumps in early projects. |
| 16 | Mobula docs, "Detecting snipers & bundlers" | https://docs.mobula.io/almanac/detecting-snipers-bundlers | Snipers buy "typically 0-3 blocks" after launch. A bundler cluster is 3+ wallets with the same funder, same block or similar sizes. Red flags: snipers > 20% combined, 10+ bundler wallets, top 10 > 50%. |
| 17 | "The life cycle of a memecoin", DEXTools (dev.to) | https://dev.to/dextools/the-life-cycle-of-a-memecoin-launch-to-survival-or-fade-75c | Distribution: "each upward push becomes slower and needs more volume", aggressive selling, weaker recoveries. Fade: lower highs, shrinking wallet activity, flatline. No numbers. |
| 18 | "Bundled supply: the silent memecoin risk in 2026", DEXTools (dev.to) | https://dev.to/dextools/bundled-supply-the-silent-memecoin-risk-in-2026-28ko | Same-block buys, shared funder, near-identical balances. The key window is the first 5 minutes. Sequence: insiders buy, redistribute, organic buyers arrive, insiders dump. |
| 19 | "How to trade meme coins", Solana Tracker blog | https://www.solanatracker.io/blog/how-to-trade-meme-coins | Re-enter after a dump **only on a confirmed floor, a higher low and a bounce on controlled volume**. Exit if the chart prints a lower high after entry. Cites Galaxy: median hold for full sellers fell to ~100 s from ~300 s. Vendor blog. |
| 20 | Rekt Fencer strategy (CoinGape) | https://coingape.com/trending/crypto-trader-shares-memecoin-trading-strategy | Copies early insider wallets. Keep bets small. No numbers usable here. Low value. |
| 21 | Gake vs Cented style (search summary of a uwuu.ai/TechFlow write-up; full page returned 403) | https://uwuu.ai/blog/cented-solana-trader | Gake: mcap usually above $100K, does not buy at launch, enters on pullbacks or catalyst breakouts, takes a slice of principal out quickly. Secondhand only. |

Not readable: the Recapio digest of StarWifPump's "ULTIMATE Guide to Scalping Memecoins" (the summary never loaded), the Hugging Face "FullCryptoGuide"
(401), the TechFlow and CryptoRank articles (403), and the BullX Medium guide (403). From its search snippet only, the BullX guide said to wait several
30 s candles of buy > sell for confirmation, and warned that data can be "30 seconds to a minute behind".

---

## 2. Entry rules and NO-ENTRY patterns, translated to what our stream measures

Our inputs: every pump.fun/PumpSwap trade (price, SOL, side, wallet), 15 s/1 m candles, buy/sell split, top-10 holders, dev wallet sells, mcap.

### 2a. NO-ENTRY: bundled / insider launch (the rug setup)
- **Claim:** buys in the creation block or the first few blocks, wallets with near-identical SOL sizes, a shared funder, and holders that are all fresh
  wallets that never sold. These dump on later buyers. **[MANY]** (1, 3, 4, 15, 16, 18)
- **Measure:** in the coin's first slots, count the wallets buying within 0-3 slots of creation (Mobula: "0-3 blocks"; Ding: snipers = "first five
  blocks"). Flag if 3+ wallets bought within ~5% of the same SOL size (1: ".1 soul .1 soul .1 soul"), or if those early wallets still hold more than
  20% combined (16). A shared-funder check needs one RPC call per early wallet (a funder lookup), which is cheap for the top 10. **No entry while
  early-block wallets hold a large share and have not sold.**

### 2b. NO-ENTRY: one-candle vertical launch with no sells
- **Claim:** a single big green candle from launch with no sells, then a dump. **[FEW]** (1, 4)
- **Measure:** a 15 s bar where the price rose > X% (4 gives "50 to 150k in one candle") and the sell count was 0, inside the first minutes. Skip the
  coin until those wallets have distributed (top-10 share falling).

### 2c. NO-ENTRY: too little real fee or volume for the market cap
- **Claim:** total fees paid below 0.15 SOL (3) means a bundled coin. Volume below market cap means concentrated supply (9). A higher non-bot trade
  share predicts graduation (14). **[FEW]** for the fee and volume rule; the non-bot share is academic.
- **Measure:** cumulative SOL volume x fee rate approximates the "fees paid" number (3: >= 0.15 SOL on the curve, >= 2 SOL after migration).
  Also track the ratio of unique wallets to trades over the last 2 min: a low ratio means a few wallets churning, which is wash trading (15: wash
  bots draw in traders without improving their profit).

### 2d. NO-ENTRY: holder concentration
- **Claim:** any single non-LP holder > 5%, or top 10 > 30% on a young coin (8). Top 10 > 50% is a red flag (16). Above ~100-300K mcap, "no one has
  more than 5%" on a healthy coin (4). **[MANY]** on the idea; the thresholds disagree (30% vs 50%).
- **Measure:** we already read top 10 by RPC. Exclude the bonding curve / pool account, then veto on the max single holder share and the top-10 sum.
  Fit the threshold to our data; quote 30/50% only as the source range.

### 2e. NO-ENTRY: creator / large early holder is the seller
- **Claim:** creators start roughly half of dumps; the party with the biggest cheap inventory starts the dump; rat bots shorten the dump phase, so it
  comes hard at the peak. **[MANY]** (15 academic; dev-sell red flag also in 3 and the GMGN-style guides)
- **Measure:** we already veto on dev sells. Extend it to **creation-block wallets and the top-5 earliest buyers**: if any of them sells more than a
  small slice of their bag in the last 60 s, no entry, and exit if holding. That is the measurable form of "the dump is starting".

### 2f. NO-ENTRY: distribution top (the pattern our dip-buyer walks into)
- **Claim:** in distribution, each push is slower and needs more volume, the tape shows aggressive selling, and recoveries after dips are weaker.
  Then fade: lower highs and shrinking wallet activity. **[FEW]** (17 describes it; 19 says to exit on a lower high; 2 and 3 say to leave on dying
  volume). No source gives numbers.
- **Measure:** over the last 3-5 min of 15 s or 1 m bars: (i) **the last swing high is lower than the one before** (lower high); (ii) the SOL volume
  needed per +1% of price is rising push after push; (iii) the sell share of volume on down legs is rising; (iv) unique buyers per minute are falling.
  Two or more = distribution, **never buy the dip**. This is exactly "a 15-30% pullback under the 5-min high" after a top: on chain, what follows
  that pullback is whether the next high is lower.

### 2g. Dip entry is allowed ONLY as a confirmed second leg
- **Claim:** re-enter after a dump only on a confirmed floor, then a **higher low**, then a bounce on controlled volume (19). Setuh buys deeper
  (40-50% from ATH) but only in early new pairs with filters, and exits the instant price is below his average (1). Gake waits for pullbacks or
  catalyst breakouts (21). **[FEW]** for the higher-low condition; the 40-50% number is **[ONE]**.
- **Measure:** after the drop from the 5-min high, require (i) a low, (ii) a bounce, (iii) a second low **above** the first (higher low), and (iv) buy
  share >= sell share on the bounce. Buy at the break of the bounce high, not in the falling knife. Our current rule buys at step (i).

### 2h. Entry needs buyers clearly dominating
- **Claim:** a buy/sell ratio >= 1.6 over the 5 min before entry beat any TP/SL tweak (13). Buy volume > sell volume over several 30 s candles (BullX
  snippet). Trading intensity, meaning fewer swaps to reach a curve level, is the best success predictor (14). **[FEW]** (13 is one author's backtest
  with no fees; 14 is academic but predicts graduation, not a 90 s scalp).
- **Measure:** buy SOL / sell SOL over 5 min >= 1.6 (13's number; refit on our data). SOL per trade rising (bigger tickets, not dust).

### 2i. Do not follow known wallets late
- **Claim:** copy trading loses (4, 5). Cented copied with a 10 s delay returned -21.3% (10). Cupsey's alleged side wallets sold into copiers (12).
  **[MANY]** (and our own replay found median -20% at 8 s late).
- **Measure:** if a coin's volume in the last 60 s is mostly tagged-KOL wallets plus small followers, we are the followers. No entry 8 s after a KOL
  buy.

### 2j. Volume must be alive
- **Claim:** "dead volume" is avoided (2). Exit when volume dies (3). Most failed tokens collapse within 8 minutes (13). **[MANY]**
- **Measure:** SOL per minute and trades per minute, last 60 s vs the prior 2 min. Falling = no entry.

---

## 3. Speed, size and exits

**Speed**
- Top scalpers hold seconds: Cented's median hold is 7 s (10). Galaxy's median hold for full sellers is ~100 s (19). Cupsey's holds run from seconds
  to hours (6). **[MANY]** fast traders exist; their edge is being first.
- Delay kills copying: 10 s delay gave -21.3% (10). One author could typically not enter before "150% growth" by hand (8). **[FEW]**
- Data lag: candle data can be "30 seconds to a minute behind" (BullX snippet). **[ONE]**
- **For us:** an 8 s fill is slower than the traders whose moves we see. Rules that need being first (KOL follow, launch snipe) are structurally
  closed to us. Rules that wait for confirmation (higher low, distribution veto) survive latency better because they trade slower structure.

**Position size**
- Setuh (1) gives a table: a 1 SOL portfolio means max 0.25 SOL on new pairs and 0.4 SOL on final stretch. Under 0.1 SOL, "you shouldn't be trading"
  because of fees. **[ONE]**
- Alex Cooks (3): do not trade below ~0.10 SOL per coin because fees eat it. Beginner max 0.5 SOL. **[FEW]** with (1) on "fees kill tiny size".
- Lee (8): Kelly ~1% of bankroll per meme for lottery holds. **[ONE]**
- Satsdats (7): "most people are playing with too much". **[ONE]**
- **For us:** two sources independently say ~0.1 SOL is the floor where fees dominate. That matches our 7% round trip at 0.1 SOL.

**Exits**
- Cut losers immediately: (1) "as soon as it went down below my average price", (6) cuts "nothing" fast, (7) "Do not pray for breakeven", (11)
  "refusing to let small losses become large ones". **[MANY]**
- Exit on a lower high after entry (19). Exit when momentum or volume stalls (3). **[FEW]**
- Take a slice early: sell the initial stake at +50% (3). Sell half at 2x (8). Gake takes principal out early (21). Orangie sells in clips (2).
  **[MANY]**, but these are for holds, not 90 s scalps.
- Tight TP/SL gives a high win rate and low profit (13: TP 20 / SL 10 gave >70% wins with low expectancy). A timeout helps because dead coins bleed
  (13: 6 min). **[ONE]**, but it matches our own finding that -8% sits inside the noise.
- Trailing stops react too slowly on memes (19). **[ONE]**

---

## 4. Summary by strength

| Rule | Strength |
|---|---|
| Veto bundled/sniped launches (same-slot buys, equal sizes, fresh unsold wallets) | stated-by-many |
| Veto on holder concentration (single > 5%, top 10 > 30-50%) | stated-by-many (thresholds differ) |
| Creator / earliest wallets selling = dump starting, never buy | stated-by-many (incl. academic) |
| Never copy wallets late | stated-by-many (+ our replay) |
| Volume must be alive; exit when it dies | stated-by-many |
| Cut losers at once | stated-by-many |
| Distribution = slower pushes, more volume per push, weaker bounces, then lower highs | stated-by-few, no numbers |
| Dip only after a higher low and a bounce with buyers back | stated-by-few |
| Buy/sell >= 1.6 over 5 min | stated-by-one (backtest, no fees) |
| Fees paid >= 0.15 SOL or the coin is bundled | stated-by-one |
| Buy 40-50% dips from ATH | stated-by-one, inside a [HYPE] video |
| Big returns from any single strategy ($50 to $500K, 94% win rate) | marketing hype / unverified |

**Bottom line for our bot:** no source buys a plain 15-30% dip under the high. The ones who buy dips first demand a confirmed higher low (19), or a
much deeper dip on a fresh filtered coin with an instant stop below entry (1). Every source that describes tops describes our entry zone as
distribution. Test 2f and 2g (lower-high veto, higher-low trigger) and 2e (early-holder selling veto) on rec1 with the same 8 s / 7% harness before
anything goes live.
