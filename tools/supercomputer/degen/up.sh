#!/bin/bash
# Bring the paper jobs back after a container restart (they resume from their own files). Safe to run any time: it starts only
# what is not running. PAPER ONLY: none of these opens a browser tab or sends an order.
#   bash /home/user/sculps-store/tools/supercomputer/degen/up.sh
#   tourney recorder  -> /home/user/degen-rec/tourney-feed.jsonl (appends)      log /tmp/tourney-record.log
#   tourney systems   -> re-reads the feed, journal .claude/skills/trading-why/tourney-journal.jsonl, board /tmp/tourney-status.json
#   snipe paper       -> journal .claude/skills/trading-why/snipe-journal.jsonl, open picks /home/user/degen-rec/snipe-open.json
# Stop one: touch /tmp/<name>-off (tourney-record-off, tourney-off, snipe-off, cupsey-off) and kill it; up.sh then leaves it down.
D=/home/user/sculps-store/tools/supercomputer/degen
cd "$D" || exit 1
PY="([^ ]*/)?python3( -u)? ([^ ]*/)?"  # a pattern matches the python process itself (argv[0] = python3), with or without -u or a path
# bug hunt 26 Nov: every pattern ends with "$" at the job's own last argument. Unanchored, "perp_paper.py" also matched an agent's
# "perp_paper.py --once/--dry2", "stream.py --record" any short test recording, "engine.py --night --show" a test run with --hours:
# up.sh then said "running" and the real job stayed down until the next restart.
start() {  # name, pattern, command, log
  # Patterns are anchored on the interpreter ($PY): a bare "tourney.py --start" also matched any shell whose command line held that text (an agent
  # running grep/ps on it, a bash -c wrapper, a test replay of another feed), and up.sh then said "running" and started nothing.
  if [ -e "/tmp/$1-off" ]; then echo "$1: off by request"; return; fi
  # Alex 27 Nov: "stop trading memes". The file survives a container rebuild (/tmp does not); delete it to bring them back.
  if [ -e "$D/memes-off" ] && [ "$1" != daytrade ] && [ "$1" != x-run ]; then echo "$1: memes off"; return; fi
  if pgrep -f "^$PY$2" >/dev/null; then echo "$1: running"; return; fi
  setsid nohup $3 >> "$4" 2>&1 < /dev/null &
  echo "$1: started (pid $!)"
}
if [ ! -e /tmp/tourney-status-final.json ]; then
  # "--record$": the plain pattern also matched tournament 2's recorder ("tourney.py --record --start ..."), so this one never restarted
  start tourney-record "tourney.py --record$" "python3 -u tourney.py --record" /tmp/tourney-record.log
  start tourney "tourney.py$" "python3 -u tourney.py" /tmp/tourney.log
else
  echo "tourney: finished (/tmp/tourney-status-final.json)"
fi
start snipe "snipe.py$" "python3 -u snipe.py" /tmp/snipe.log
# 25 Nov: a container restart at ~06:05 Athens took the night paper trader, Supercomputer X (the 16:46 Nasdaq trade) and Grok down
# for 20 min. They come back here too. The night engine is PAPER (--night, no --live); x/run.py --live is Alex's Hyperliquid bot.
start night "engine.py --night --show$" "env DEGEN_RPC_FILE=/root/.solana_rpc.helius python3 -u engine.py --night --show" /tmp/degen-night.log
cd "$D/.." && start x-run "x/run.py --live$" "python3 -u x/run.py --live" /tmp/x-run.log
start grok "grokworker.py$" "python3 -u grokworker.py" /tmp/grokworker.log
# inspector round 9: the 15:00-19:00 peak badge sat in the page and a YouTube reload wiped it for good. The watcher re-adds it to
# the active tab (a read every 15 s, an injection only when it is gone; no tab is opened).
start peakbadge "peakbadge.py --watch$" "python3 -u peakbadge.py --watch" /tmp/peakbadge.log
# 25 Nov 10:00: paper variants side by side (settings paper_variants), own status/journal, no pop-ups; they all feed memory.jsonl
cd "$D"; for V in loose wide; do mkdir -p /tmp/pv-$V; DEGEN_TMP=/tmp/pv-$V DEGEN_JOURNAL=/home/user/degen-rec/paper-$V.jsonl start night-$V "engine.py --night --variant $V --show$" "env DEGEN_TMP=/tmp/pv-$V DEGEN_GROK_DIR=/tmp DEGEN_JOURNAL=/home/user/degen-rec/paper-$V.jsonl DEGEN_RPC_FILE=/root/.solana_rpc.helius python3 -u engine.py --night --variant $V --show" /tmp/pv-$V.log; done
# 25 Nov 11:00: more days of data for the 70% research (only 2 days recorded so far). A new 3-hour file each time it ends.
# Disk guard (inspector 25 Nov: ~5 GB free, the recordings add ~20 MB an hour, the tournament feeds ~35 MB): under 2 GB free
# no new recording starts (the trading books, journals and the tournament keep running).
if [ "$(df -Pk /home/user | awk 'NR==2{print $4}')" -lt 2000000 ]; then echo "rec: NOT started, under 2 GB free on disk"; else
# inspector 25 Nov 19:40: "a new 3-hour file each time it ends" needed someone to run up.sh; the 15:59 file ended 18:59 and the
# next began 19:40. --rotate: one process, a new file every 3 h (name from the UTC time), stops itself under 2 GB free.
cd "$D"; start rec "stream.py --record /home/user/degen-rec/rec-%m%d-%H%M.jsonl.gz --hours 3 --rotate$" "env DEGEN_RPC_FILE=/root/.solana_rpc.helius python3 -u stream.py --record /home/user/degen-rec/rec-%m%d-%H%M.jsonl.gz --hours 3 --rotate" /tmp/rec.log
fi
# 25 Nov 11:50 (Alex: "test all next 1000 with the rules you learned, paper"): tournament 2, from tourney2-start.txt, all systems incl. r4 / older_dip
# Alex 25 Nov 12:10: "trade 1,000 coins and test systems, don't stop if you don't find something": when a 1,000-coin run
# finishes, its board is kept (tourney2-final-<start>.json) and the next 1,000 start at once.
if [ -e /tmp/tourney2-status-final.json ]; then
  cp /tmp/tourney2-status-final.json /home/user/degen-rec/tourney2-final-$(cat /home/user/degen-rec/tourney2-start.txt).json
  pkill -f "^${PY}tourney.py --record --start [0-9]+ --feed /home/user/degen-rec/tourney2-feed.jsonl"
  # inspector 25 Nov: start() below ran pgrep right after this pkill, saw the dying recorder as "running" and started none, so
  # the next 3,000 waited for a feed until the next container restart. Wait (max 10 s) until it is really gone.
  for i in $(seq 20); do pgrep -f "^${PY}tourney.py --record --start [0-9]+ --feed /home/user/degen-rec/tourney2-feed.jsonl" >/dev/null || break; sleep 0.5; done
  rm -f /tmp/tourney2-status-final.json /tmp/tourney2-status.json; date +%s > /home/user/degen-rec/tourney2-start.txt
  # gzip the finished feed in the background (~35 MB an hour of plain JSON, ~4x smaller; read it with gzip.open, like tourney-feed.jsonl.gz)
  F2=/home/user/degen-rec/tourney2-feed-$(date -u +%m%d-%H%M).jsonl
  mv /home/user/degen-rec/tourney2-feed.jsonl "$F2" 2>/dev/null && (nice gzip -6 "$F2" &)
fi
cd "$D"; T2=$(cat /home/user/degen-rec/tourney2-start.txt 2>/dev/null)
if [ -n "$T2" ] && [ ! -e /tmp/tourney2-status-final.json ]; then
  start tourney2-record "tourney.py --record --start [0-9]+ --feed /home/user/degen-rec/tourney2-feed.jsonl" "python3 -u tourney.py --record --start $T2 --feed /home/user/degen-rec/tourney2-feed.jsonl --coins 3000" /tmp/tourney2-record.log
  start tourney2 "tourney.py --start [0-9]+ --feed /home/user/degen-rec/tourney2-feed.jsonl" "python3 -u tourney.py --start $T2 --feed /home/user/degen-rec/tourney2-feed.jsonl --journal /home/user/sculps-store/.claude/skills/trading-why/tourney2-journal.jsonl --status-file /tmp/tourney2-status.json --size 0.45 --cost 0.06 --show --chain --coins 3000 --only final_stretch,fs_read_whale,fs_read_stall,fs_read_flow_trail_stall_whale,smart_pb --dumpgate" /tmp/tourney2.log
fi
# 25 Nov 18:20: meme perp SHORT paper (research/perp-shorts-25nov.md: failed 24 h breakout on 1h, TP/SL 8%, 24 h; test weeks 109 trades 67% win +1.81%). PAPER ONLY.
cd "$D"; start perp "perp_paper.py$" "python3 -u perp_paper.py" /tmp/perp-paper.log
# 26 Nov: CUPSEY COPY, Alex's "second wallet": a PAPER copy of Cupsey (kolscan 2fg5QD1e..rx6f), 1 SOL a trade, his buy + 9 s in, his
# sell + 9 s out, real cost. Journal /home/user/degen-rec/cupsey-paper.jsonl, open positions cupsey-paper-state.json (resumed), board
# /tmp/cupsey-status.json. Skill note .claude/skills/scalp/cupsey.md. PAPER ONLY: no order, no tab, no signing.
# 27 Nov (Alex: "fuck cupsey and all, go full volume on the winning stuff"): cupsey off, tourney2 runs only the 4 leaders
[ -e /tmp/cupsey-off ] || cd "$D"; start cupsey "cupsey_copy.py --show$" "env DEGEN_RPC_FILE=/root/.solana_rpc.helius python3 -u cupsey_copy.py --show" /tmp/cupsey-copy.log
# 27 Nov 2026: daytrade = PAPER Nasdaq footprint scalps (Hyperliquid xyz:XYZ100 public trades -> 1m/5m footprint candles -> 7 frozen
# systems, each its own paper book). Status /tmp/daytrade-status.json, journal .claude/skills/trading-why/daytrade-journal.jsonl,
# log /tmp/daytrade.log, prints recorded to /home/user/degen-rec/xyz100-trades-YYYYMMDD.jsonl. --tv = the TradingView PAPER
# mirror (1 MNQZ2026), blocked while /tmp/daytrade-tv-halt exists. No exchange order, no signing. Skill: .claude/skills/daytrade.
# + the level radar (system "radar", radar.py, frozen model radar_model.json), signals to /tmp/daytrade-signals.jsonl.
# 12 Dec 2026: WITHOUT --tv. The bot laptop's TradingView panel becomes Alex's Lucid account (Tradovate broker) for X's futures job
# (x/futures.py + x/tvfut.py, the ONLY job that may touch TradingView now). The paper mirror checked only the words "Paper Trading" on
# the page, never the broker, so it could have placed on the funded account. Its own paper journal keeps running.
cd "$D/.."; start daytrade "daytrade/bot.py$" "python3 -u /home/user/sculps-store/tools/supercomputer/daytrade/bot.py" /tmp/daytrade.log
