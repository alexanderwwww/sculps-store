# Whale engine · sources (every one called live from this container on 2026-11-21, 21:00-21:30 UTC)

Nothing below is from memory. Each line says what was sent, what came back, and where the meaning of a field comes from.
Node 22 built-in `WebSocket` and `fetch`; in this sandbox they need `NODE_USE_ENV_PROXY=1` (bin scripts set it themselves).

## Live and keyless

### Hyperliquid (the only source with WHO + side + price on every trade)
- WS `wss://api.hyperliquid.xyz/ws`, send `{"method":"subscribe","subscription":{"type":"trades","coin":"BTC"}}`.
  Reply `{"channel":"trades","data":[{"coin","side":"B"|"A","px","sz","time"(ms),"hash","tid","users":[a,b]}]}`.
- `users` = `[buyer, seller]`: docs `hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions`
  (`users: [string, string] // [buyer, seller]`). Checked live: info `userFills` for `users[0]` of trade tid 944591352924729
  (a side "A" trade) returned that wallet's own fill with `"side":"B"` ("Close Short"), and for users[0] of tid 444512375503342
  (side "B") `"side":"B"`, "Open Long". `side` = the taker's side.
- HIP-3 markets: `{"type":"perpDexs"}` returned `[null,"xyz","flx","vntl","hyna","km","abcd","cash","para","mkts","io"]`;
  `{"type":"meta","dex":"xyz"}` lists 147 markets incl. `xyz:NVDA`, `xyz:GOLD`, `xyz:TSLA`, `xyz:AAPL`, `xyz:SP500`, `xyz:SILVER`.
  Subscribing trades with `"coin":"xyz:NVDA"` streamed real NVDA trades with both wallets (e.g. 57.641 @ 131.08).
- Main perps (`{"type":"meta"}`, 235 markets): BTC, ETH, SOL, XRP, PAXG present; no GOLD/NVDA on the main dex.
- Positions: info POST `https://api.hyperliquid.xyz/info` `{"type":"clearinghouseState","user":addr}` (and `"dex":"xyz"` for HIP-3)
  -> `marginSummary.accountValue`, `assetPositions[].position{coin,szi,entryPx,positionValue,liquidationPx,leverage}`.
- Leaderboard: `GET https://stats-data.hyperliquid.xyz/Mainnet/leaderboard` -> 38 MB, 46,454 rows `{ethAddress, accountValue, windowPerformances, displayName}`.
  It is real but NOT trusted for ranking: its top row listed accountValue 58,264,450 while live clearinghouseState for the same
  address said 5,750.93 (spot and vault equity both empty). The engine uses it only as a candidate list and ranks by live state.
- Candles (used for checks): `{"type":"candleSnapshot","req":{"coin":"BTC","interval":"1m","startTime":ms}}`.
- Limits: docs say 1200 weight/min per IP; the engine spaces info calls at 3/s (`settings.hyperliquid.infoPerSec`).

### Kraken (anonymous prints on Alex's exact markets)
- Spot WS v2 `wss://ws.kraken.com/v2`, `{"method":"subscribe","params":{"channel":"trade","symbol":["BTC/USD",...],"snapshot":true}}`
  -> `{"channel":"trade","type":"update","data":[{symbol,side,price,qty,ord_type,trade_id,timestamp}]}`. `side` = "The side of the
  taker order" (docs.kraken.com/api/docs/websocket-v2/trade). Live: BTC/USD, ETH/USD, SOL/USD, XRP/USD, PAXG/USD, NVDAx/USD.
- Futures WS `wss://futures.kraken.com/ws/v1`, `{"event":"subscribe","feed":"trade","product_ids":["PF_XAUUSD"]}` -> `trade_snapshot`
  then `{"feed":"trade",product_id,uid,side,type,time,qty,price,seq}`; `side` = "the taker side", `type` fill|liquidation|termination|block
  (docs.kraken.com/api/docs/futures-api/websocket/trade). Live: PF_XBTUSD, PF_XAUUSD (prop GOLD), PF_NVDAXUSD, PF_ETHUSD, PF_SOLUSD, PF_XRPUSD.
- Market discovery: `GET api.kraken.com/0/public/AssetPairs` (BTC is `wsname` "XBT/USD" there, "BTC/USD" on WS v2) plus
  `?aclass_base=tokenized_asset` (NVDAx/USD only appears there); `GET futures.kraken.com/derivatives/api/v3/tickers` (218 symbols).
- Threshold warm-up: `GET api.kraken.com/0/public/Trades?pair=PAXG/USD&count=1000` (1000 rows; NVDAx/USD answers "Unknown asset pair"
  on REST, so NVDA spot warms from the WS snapshot only); `GET futures.kraken.com/derivatives/api/v3/history?symbol=PF_XAUUSD` (100 rows).

### Bitcoin: mempool.space
- WS `wss://mempool.space/api/v1/ws`, send `{"track-mempool":true}` -> `{"mempool-transactions":{sequence,added,removed,mined,replaced}}`
  with full esplora transactions (vin[].prevout.scriptpubkey_address/value, vout[]). Message format read in the server source
  `github.com/mempool/mempool/blob/master/backend/src/api/websocket-handler.ts` (`client['track-mempool']` -> `response['mempool-transactions']`).
- Balance lookup: `GET mempool.space/api/address/<addr>` -> chain_stats.funded_txo_sum - spent_txo_sum.
- Labels: Bitwise BITB custody addresses, published by Bitwise at `https://www.bitwiseetfs.com/single-asset/bitb` (bitbetf.com redirects
  there). The page embeds `{"active":bool,"address":..,"balance":BTC}` for 266 addresses (67 active, 36,112 BTC in total on 2026-11-21);
  mempool.space confirmed the sampled addresses exist and have history. Cached in `labels/btc-bitwise-bitb.json`.
  Bitwise became the first ETF to publish its addresses on 2024-01-24 (CoinDesk, The Block). **No other ETF or exchange BTC address list was
  found that is published by the owner**, so all other BTC moves are "transfer".

### XRP Ledger
- WS `wss://xrplcluster.com` and `wss://s1.ripple.com` (clio), `{"id":1,"command":"subscribe","streams":["transactions"]}`.
  Messages: xrplcluster sends `tx_json`, s1 sends `transaction`; both carry `meta.delivered_amount`, `close_time_iso`, `hash`.
  Partial-payment spam seen live: Amount 1,000,000,000,000 drops, delivered 250,099 drops; only delivered_amount is used.
- Balance: POST `https://xrplcluster.com/` `{"method":"account_info","params":[{"account":..,"ledger_index":"validated"}]}`.
- Labels: `GET https://api.xrpscan.com/api/v1/names/well-known` (3,559 names; 1,263 match the exchange-name pattern, e.g. Binance
  rEb8TK3gBgk5auZkwc6sHnwrGVJH8DuaLh). xrpscan is a third-party explorer; its names are its own attributions.

### Ethereum
- WS `wss://ethereum-rpc.publicnode.com` (also `wss://eth.drpc.org` worked): `eth_subscribe newHeads` then `eth_getBlockByNumber(n,true)` on
  the same socket; `eth_subscribe logs {address:[USDC,USDT], topics:[Transfer]}`.
  Failed keyless: `wss://ethereum.callstaticrpc.com`, `wss://eth-mainnet.public.blastapi.io` (non-101).
- Tokens: USDC `0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48`, USDT `0xdAC17F958D2ee523a2206206994597C13D831ec7`; `decimals()` (0x313ce567)
  returned 6 for both and `symbol()` "USDC" via eth_call. Transfer topic `0xddf252ad…3ef` was topic0 on 329 of 364 live logs from those
  contracts (the other 35 were Approval `0x8c5be1e5…`).
- Labels: `raw.githubusercontent.com/brianleect/etherscan-labels/main/data/etherscan/combined/combinedAllLabels.json` (29,945 labeled
  addresses scraped from Etherscan; 376 with an exchange label). A community scrape of unknown freshness: labels are only as good as it is.

### Solana
- WS `wss://solana-rpc.publicnode.com` supports `blockSubscribe` keyless. `maxSupportedTransactionVersion: 0` returns
  `{"UnsupportedTransactionVersion":1}` for every block; `1` works. With `transactionDetails:"accounts"` and filter
  `{mentionsAccountOrProgram: System Program}` it streams ~9-10 MB/s (1.25 GB in the first 2-minute test), so the engine caps it with
  `settings.solana.maxMinutes`. `api.mainnet-beta.solana.com` answers blockSubscribe "Method not found"; `solana.drpc.org` "not available on free plan".
- USDC mint `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v` (getTokenSupply on api.mainnet-beta: 8.65B, 6 decimals), USDT mint
  `Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB` (3.84B, 6 decimals). publicnode refuses getTokenSupply without a token ("Indexed requests").
- No keyless, published Solana exchange address list found: Solana moves are unlabeled. Swaps are detected from the fee payer's own
  SOL and USDC/USDT balance change (price = stable / SOL, the real executed price).

### Prediction-test data
- Coinbase Exchange `GET api.exchange.coinbase.com/products/<COIN>-USD/candles?granularity=60&start&end` -> `[time, low, high, open, close, volume]`
  (300 bars per call). Same source the build-1 model was trained on.

## Needs a key or a plan (not used)
- Solana at sane bandwidth: Helius (enhanced WebSocket `transactionSubscribe` with account filters) or Triton/QuickNode — API key.
- Ethereum labels with entity names (Arkham, Nansen) — paid API keys. Etherscan's own label API — Pro plan.
- BTC exchange cold wallets with owner attribution (Arkham, Glassnode, CryptoQuant exchange flows) — paid.
- Stocks/gold outside crypto venues in real time with identity: none exists publicly; US equities block trades are anonymous by design.
  The keyless proxies used here are Hyperliquid HIP-3 (`xyz:NVDA`, `xyz:GOLD`, with wallets) and Kraken (`NVDAx/USD`, `PF_NVDAXUSD`, `PF_XAUUSD`, anonymous).
