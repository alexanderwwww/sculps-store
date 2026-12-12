# gold. (Alex's gold-bot dashboard + training room), built 12 Dec 2026

URL: https://gold.gardenbuddystore.workers.dev  (Cloudflare worker "gold", code tools/gold, open, no lock: rule 34)
- Bot tab: last-month profit / win rate / worst day (Alex's 3 numbers), day chips with each day's result, the 30-min gold chart
  (Athens time) with every trade drawn: LONG/SHORT HERE, OUT, WON/LOST.
- Training tab: Alex draws on the chart (Line, Level, Box, Long, Short, Arrow, Text, Brush, Erase, Undo, Clear, 5 colours),
  mouse or touch, writes a note, presses Send. Messages show in a thread; "Open on chart" puts the drawings back.
- Claude reads Alex's drawings exactly (time in seconds UTC + price) with:  curl -s https://gold.gardenbuddystore.workers.dev/api/messages?limit=5
  and answers with drawings: POST /api/messages {"author":"claude","text":"...","t_from":ms,"t_to":ms,"drawings":[{type,color,pts:[{t,p}],stop?,text?}]}
  Drawing types: trend, hline, box, long, short (pts[0]=entry, pts[1]=target, stop), arrow, text, brush.
- Data in Neon: gold_candles (30-min XAUUSD spot, Jun 2025 -> 11 Dec 2026), gold_trades (current version + 04:00 trade, 4 micro),
  gold_msgs. Reload after a new backtest: python3 tools/gold/export_gold.py (from the scratchpad sim folder) then node tools/gold/load.mjs <json>.
- Deploy: cd tools/gold && npx wrangler deploy (secret DATABASE_URL already set). Simulation: node tools/gold/sim.cjs (laptop + phone
  touch, draws, sends, reads back, reopens). Passed 12 Dec with 0 page errors; test messages deleted after.
