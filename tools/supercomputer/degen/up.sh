#!/bin/bash
# Bring the paper jobs back after a container restart (they resume from their own files). Safe to run any time: it starts only
# what is not running. PAPER ONLY: none of these opens a browser tab or sends an order.
#   bash /home/user/sculps-store/tools/supercomputer/degen/up.sh
#   tourney recorder  -> /home/user/degen-rec/tourney-feed.jsonl (appends)      log /tmp/tourney-record.log
#   tourney systems   -> re-reads the feed, journal .claude/skills/trading-why/tourney-journal.jsonl, board /tmp/tourney-status.json
#   snipe paper       -> journal .claude/skills/trading-why/snipe-journal.jsonl, open picks /home/user/degen-rec/snipe-open.json
# Stop one: touch /tmp/<name>-off (tourney-record-off, tourney-off, snipe-off) and kill it; up.sh then leaves it down.
D=/home/user/sculps-store/tools/supercomputer/degen
cd "$D" || exit 1
start() {  # name, pattern, command, log
  if [ -e "/tmp/$1-off" ]; then echo "$1: off by request"; return; fi
  if pgrep -f "$2" >/dev/null; then echo "$1: running"; return; fi
  setsid nohup $3 >> "$4" 2>&1 < /dev/null &
  echo "$1: started (pid $!)"
}
if [ ! -e /tmp/tourney-status-final.json ]; then
  start tourney-record "tourney.py --record" "python3 -u tourney.py --record" /tmp/tourney-record.log
  start tourney "python3 -u tourney.py$" "python3 -u tourney.py" /tmp/tourney.log
else
  echo "tourney: finished (/tmp/tourney-status-final.json)"
fi
start snipe "snipe.py$" "python3 -u snipe.py" /tmp/snipe.log
