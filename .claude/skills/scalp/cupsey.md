# CUPSEY COPY, the "second wallet" (26 Nov 2026). PAPER ONLY.
Alex 26 Nov: copy Cupsey on paper, 1 SOL a trade, 9 s late, his sell + 9 s, real cost, own book. No order, no tab, no signing.

## The wallet (rule 15: found, not guessed)
- `2fg5QD1eD7rzNNCsvnhmXFm5hqNgwTTG8p7kQ6f3rx6f`. Sources: kolscan.io/leaderboard (read 26 Nov: name "Cupsey", twitter x.com/Cupseyy,
  the only kolscan entry with his name); uwuu.ai/trader/2fg5.. ("Cupsey's tracked wallet"); kols.json; research/cupsey (735 trips from GMGN/kolscan).
- No other address is credited to him in public. Bubblemaps (blog + X, 9 Nov 2026) says ~30 side wallets sold into his public buys, and links
  him to serial deployer "3z4vj..", but names none of them in full: nothing to copy there, and nothing guessed.
- On chain 26 Nov: the wallet holds ~405 SOL (getBalance, public node). getSignaturesForAddress is flooded with other people's FAILED txs
  that list his account (60,000 in 30 min, one success, signed by someone else), so his own history cannot be paged on a public node.
- **He did not trade pump.fun / PumpSwap in our tape.** 0 trades in the 24-26 Nov merge (4.11M de-duplicated trades, 372K wallets,
  scratchpad dyn/pc/trades.pkl), 0 in a grep of every recording, 0 in `cupsey_copy.py --replay` over all recordings. His last trip in
  research/cupsey/feat_oct.json is 16 Nov (a week after the Bubblemaps post). kolscan monthly P&L: Sep -201, Oct -136 SOL, Nov nearly idle.

## What copying would have done
- Tape (24-26 Nov): n = 0. Nothing to measure; the book waits for him.
- His last real month (23 Oct-16 Nov, 152 trips, GMGN 1 s candles, research/cupsey): copy at 9 s in / his sell + 9 s out at ~6.5% cost:
  **12% wins, -27% mean, -41 SOL at 1 SOL a trade**. His Aug winning stretch (583 trips): 16% wins, -128 SOL. His buy IS the move
  (median +58% in the second after it), so the copy buys his top and sells after him.

## The job: degen/cupsey_copy.py (up.sh job "cupsey", pattern `cupsey_copy.py --show$`)
- Same chain stream as stream.py (ChainStream), DEGEN_RPC_FILE=/root/.solana_rpc.helius, falls back to the public node (Helius is out of
  quota: it answers nothing / 429). Read-only.
- His FIRST buy of a coin (>= 0.01 SOL; 0.000 SOL dust events ignored) opens 1 SOL at the first print >= +9 s, times our own impact
  (sim.py model). His adds are counted, not copied. A sell inside our 9 s lag does not cancel the copy (the buy was already sent).
- His first sell closes at the first print >= his sell + 9 s. No print within 60 s: last print ("stale_fill"). Never sold in 24 h: "timeout".
- Cost: curve 6% round trip; PumpSwap 5.6 / 4.7 / 3.0% by cap (< 2K / < 10K / more SOL); gross capped +300%.
- Restarts and drops: open positions in /home/user/degen-rec/cupsey-paper-state.json are resumed. A restart, a socket drop or 20 s of silence
  marks open positions blind; each is checked against his token balance (getTokenAccountsByOwner, processed, buys older than 20 s).
  Balance 0 = he sold while we were blind: closed at now + 9 s, `"blind": true`. A pending fill that fell in a blind spell is skipped.
- Journal /home/user/degen-rec/cupsey-paper.jsonl (rows ev open / close / skip), board /tmp/cupsey-status.json (all, seen_by_stream,
  blind_closes, outages in Athens time), log /tmp/cupsey-copy.log. Toasts: blue COPY BUY, green/red close, sub line "CUPSEY COPY · ...".
  Toasts ONLY from the live job on the real Cupsey wallet with --show and the real journal (inspector 26 Nov: a test on other
  wallets popped fake "CUPSEY COPY" toasts). --replay or --wallets runs write /tmp/cupsey-replay*, never the live book.
- Stop: touch /tmp/cupsey-off and kill it.

## Tested 26 Nov before start (replay mode, same Book class as live)
- `--replay rec-1125-2058 --wallets sssssv2i..` (an active wallet, Cupsey is absent): 192 trades, matches research/proven/sim.py trade for
  trade (median |net diff| 0.000, p90 0.014, fill times identical).
- `--gap-at` 5-min stream gap: 3 blind closes from the tape's balance, the rest stayed open. `--until` / `--from` crash + 2 min down:
  13 positions resumed from the state file, 2 blind closes, the rest kept.
- Live 150 s on three active wallets (scratchpad journal): 44 buys seen, 18 opens, 11 closes, 2 blind closes after public-node drops.
- Then started with up.sh on Cupsey's wallet.
