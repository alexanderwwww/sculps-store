# Mysterious Archive Black Friday ad (28 Nov 2026)
Code-made, no paid generation: every active piece cut out (rembg isnet) onto white, in rows that slide in opposite
directions; four cards over it: BLACK FRIDAY / 25% OFF · CODE CHROMEFRIDAY / BUY ANY 2 · 50% OFF / logo + site + ENDS MONDAY.
Put the cutouts in ./cut/*.png and the script logo in ./logo.png next to render.py, then:
`python3 render.py 1080 1920 out-9x16.mp4` (Reels/Stories) and `python3 render.py 1080 1350 out-4x5.mp4` (feed). 15 s, 30 fps.
- v3 (28 Nov, Alex "make the items moving like before" with his clean panels): single pieces are cut out of
  catalogue/mysterious-archive/reel-panels by white-background segmentation (scipy labels), then render.py makes the moving rows.
