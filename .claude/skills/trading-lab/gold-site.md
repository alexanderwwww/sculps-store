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
- Uploads (12 Dec): "+" button in Training attaches photos, videos, any file, up to 200 MB each; shown inline (video plays on phone).
  R2 is switched off on the account, so files live in Neon: gold_files + gold_file_chunks (1 MB bytea chunks), msg.files = [{id,name,type}].
  Served at /api/file/<id> with byte ranges (8 MB per response) and 8 chunks per DB read. Two limits found and fixed in testing: a worker
  request can only make ~50 sub-requests (1 read per chunk cut files at 49 MB), and parseInt hex decoding ran out of CPU at ~90 MB.
  Tested: 150 MB video from the phone uploads in ~10 s, plays, downloads byte-identical; range across a chunk boundary exact.
  The database was 1.1 GB before any video; every video adds its own size there.
- 12 Dec 20:08: Alex "test the system there so I can correct you". node tools/gold/post_days.mjs 10 20 posted the last 10 trading days
  (30 Nov - 11 Dec) as Claude messages, every trade drawn (arrow entry->exit, LONG/SHORT HERE and OUT/WON/LOST labels), sized 20 micro
  (Alex: "should be 20"). His corrections arrive as author "alex" messages; read them with /api/messages and code exactly what he draws.
- 12 Dec: Alex 'it's New York time, no Athens time'. Site shows America/New_York everywhere (axis, labels, day posts); the session windows are still computed in Athens internally. Day posts use 48h windows.
- 12 Dec: Alex 'we don't need bot and training, just the bot, and I draw on the chart of the bot'. Now ONE page: stats, day chips (each = 48h window ending 3h after that day's 16:00 Athens close), the bot's trades as position boxes on the chart, drawing tools + Send + uploads on the same chart, thread below. Money shown at 20 micro (stored at 4, x5). Old two-tab page saved in scratchpad goldsite/page-two-tabs.html. Separate Claude day posts removed.
