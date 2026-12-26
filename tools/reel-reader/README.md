# reel-reader
Alex sends a reel link, Claude watches it.
`node tools/reel-reader/reel.mjs <url> [frames=8] [gapSeconds=4] [outDir]`
Opens the link in Aquarius's logged-in Chrome, presses play, saves the caption/comments and N screenshots (default /tmp/reels/<id>/). Claude then reads the frames (on-screen text carries most of the trading reels) and writes the notes.
Audio: `python3 tools/reel-reader/transcribe.py <url> [outDir]` downloads the video with sound (yt-dlp, or Alex's Chrome over the daytrader line when Instagram answers 429) and writes transcript.txt/.srt + frames (faster-whisper base, CPU). Tested 24 Nov 2026 on reel DgI6OW-S4oR, both paths.
reel.mjs limits: no audio (screenshots only). For public YouTube/TikTok/X links use the `watch` skill (yt-dlp + frames + transcript). Instagram cannot be downloaded without a login, so Instagram goes through this tool.
Needs the Aquarius link key (env AQ_LINK_KEY or tools/aquarius/.keys.json, gitignored).
