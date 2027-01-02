# lessons.md — every mistake already paid for, one line each

Format: **what happened** -> RULE that stops it. [source]. Each one cost Alex time, credits or a build. Read the section that matches the job before you write a prompt, spend, or say "it works".

Cite key: [xugc skill] = `.claude/skills/xugc/SKILL.md` (section named) | [bible §n] = `design/xugc/real-life/05-directors-bible.md` | [recipe Dn] = `00-real-life-recipe.md` | [judge-doc §n] = `04-judge-evaluation.md` | [audio §n] = `03-audio-voice.md` | [fal] = `08-fal-api.md` | [kling-mcp] = `09-kling-mcp.md` | [AGENTS r#] = `AGENTS.md` | [shipping] = `.claude/skills/shipping/SKILL.md` | [filter.js] [presets.js] [google.js] = `tools/xugc/*.js` | [style/x.md] = `tools/xugc/assets/style/x.md` | [SKILL.md] = parent skill. "unsourced detail" marks where Alex's brief named a failure but no repo file records its details.

---

## A. The wrong thing was generated

1. **First real clip: a man in a robe instead of an inflatable, every person the same, thin audio, no breaking-news text.** -> Product class decides physics; different people each with a job; sound audible from frame one; captions burned on afterwards [xugc skill Build 5; style/realism-rules.md].
2. **Klan-like robe: wrong product + crowd + captions.** The robed figure, a crowd standing around it and text drawn in the picture read as hate-group/cult imagery. -> No hooded or robed figures that resemble hate-group imagery, no white pointed hoods, no cloaked ritual figures, no group-chant scenes, no group symbols [bible §6 content rules; bible 12.2a]; no crowd unless asked and then every person listed [bible 12.3 C8]; no text in the picture [style/never-do.md]; the judge treats it as hard-fail UNSAFE [judge-doc §3 rule 5, §10.4]. The Black Reaper is a skull-faced black-hooded decoration and is allowed under the resolved rule: skull face, lantern and ghost-souls always visible; never a white/pointed or faceless hood, several hooded figures together, crosses, fire or flags; ordinary people filming, never ritual poses [SKILL.md hooded-figures rule].
3. **Test 1 had no references, test 2 used infographic references with a selfie look; both failed the brief.** -> The fix is rules, not more prompt length: lock the product with ONE clean reference, place it deliberately [xugc skill Realism rules].
4. **Product assumed wrong for a whole day (Reaper).** -> Read the real product page and LOOK at 2-3 real photos and the real size before writing [SKILL.md step 1].
5. **Projector drawn the size of the car, on the car boot.** -> Never state or imply a size not in the product record; anchor scale to something in the product photos [listing-images/references/bad-examples.md #1].
6. **A Crawling Zombie with no legs came back kneeling in eight panels.** -> Describe the product as it physically is, not as its category [listing-images/references/prompt-spine.md].
7. **Product described as a fraction of people ("a quarter of the product's height") produced specks for weeks.** -> Say people stand close to the lens, taller than half the frame, and the product sits beyond them [listing-images/references/prompt-spine.md].
8. **Mask carried red chevrons that read as a film killer; Meta pulls those ads.** -> Blank plain masks, no markings, no franchise or lookalike by name or look [listing-images/references/bad-examples.md #2; bible §6 content rules].
9. **Slouched limp-arm horror figure.** -> Say the pose in the prompt and ban the bad ones by name; stillness is the fear [listing-images/references/bad-examples.md #3].
10. **Every person in the first real clip looked the same.** -> Six strangers described the same way become six clones; name each person differently with a job; 2-3 clear ones beat a crowd of twelve [xugc skill Build 5; style/realism-rules.md #5; style/crowd-realism.md].

## B. Reference photos and copied text

11. **Carousel text copied into the video ("SIXTEEN FEET FOUR" and a silhouette were pasted in).** -> Raw product photos, carousels, infographics NEVER reach the video model; they go to the image model only, which makes clean text-free 9:16 stills; only those stills reach the video model [xugc skill Session 2026-10-02 reference rule; style/realism-rules.md #3; google.js CLEAN].
12. **A photo with writing on it gets pasted into the video, writing and all.** -> Check every photo before using it; no text, diagram or scale graphic [style/realism-rules.md #3].
13. **Old green photo fed back as a reference "to keep the scene" dragged the old composition in.** -> Never use an old picture as a reference; write the scene fresh [listing-images/references/bad-examples.md #4].
14. **Naked references bleed lighting and framing.** -> Every reference gets a job sentence [bible §0.4].
15. **Prompt text asked for "copy the carousel text/logos/labels".** -> `filter.js` blocks CAROUSEL_TEXT; never ask a model for text, describe by shape and colour [filter.js lint].
16. **References used with no clean-frame sentence.** -> Always add "No text, captions, letters, logos or graphics in the picture." [filter.js COPIED_TEXT_RISK].
17. **Wrong label or colour on a take.** -> Regenerate, do not patch in the prompt; add one concrete colour sentence only if it repeats [bible §4 rule 10].
18. **Two products (or four) in one image job.** -> One product per job, one reference attached once [listing-images/SKILL.md rule 3].

## C. Physics and class errors

19. **Inflatable physics wrongly applied to a stake prop.** A fabric/rigid figure on a stake got blower, tethers, inflating and "no legs" wording. -> `inflatable-physics.md` applies ONLY to inflatables; a fabric prop on a stake is not an inflatable: write what it is and what it is not [SKILL.md Always + anatomy block 4; style/inflatable-physics.md]. (unsourced detail: which product it happened on.)
20. **Inflatable asked to "stand up instantly" or inflate in a distilled model.** -> Show the finished state [style/realism-rules.md #2]; if inflation is shown, write a real 3-6 s fill, nothing stands before airflow [bible 12.3 C9].
21. **Scale shrinks big products.** -> Size in human terms every time, one adult at the base [bible §4 rule 5; style/realism-rules.md #7].
22. **Impossible physics: plugged-in product with no cable, a box that opens itself, an object that floats.** -> Every beat has a physical cause then effect; a beat with an effect and no cause is rejected before rendering [bible 12.2a; recipe §6 beats].
23. **Product morphs during rotation.** -> Keep rotations under 90 degrees per shot [bible §6 all engines].
24. **Contradictions: indoors and a lawn; selfie and a neighbour filming; a studio and a phone.** -> Remove contradictions; if the look setting does not match the story set it to None [style/realism-rules.md #6; xugc skill Realism rules].
25. **Duration vs content: unbox + assemble + demo + reaction in 8 s.** -> One state change per beat, default 1 beat per 2 s, split into clips [bible 12.3 C1].
26. **Time of day vs light ("at night, sunny").** -> Pick one; lighting words follow the time [bible 12.3 C3].
27. **A 15-second story with four cuts written into one prompt becomes mush.** -> One clip is one shot, 5-10 s; several shots = several clips joined afterwards [style/realism-rules.md #1].

## D. Look, hands, faces, people

28. **"Cinematic, 8K, epic" produces an ad, not UGC.** -> Describe the phone, not the cinema; filter blocks CINEMATIC_WORDS [bible §0.5; filter.js].
29. **Fake-looking frames (too clean, airbrushed, symmetric, studio-lit, no noise).** -> Phone look block + 2 clutter cues; remove "cinematic" [bible §10 fix table; style/iphone-look.md; training/02-behavior.md AI-tell table].
30. **Melted/extra fingers, hands that change shape.** -> "Natural hands, five fingers visible, holding the product by its {part}"; no fine finger choreography; a second finger-action beat is forbidden [bible §4 rule 8; style/never-do.md].
31. **Product floats with no weight.** -> Caption grips: fingers wrap, thumb on cap, fumbles and re-grips [training/02-behavior.md].
32. **Face drifts to a different person across shots.** -> Identity locked by image + same wardrobe sentence verbatim; one face sentence only; never re-describe the face differently [bible §0.6, §4 rules 1, 2, 9].
33. **Never blinks, gaze locked on lens, only the mouth moves.** -> Blink and glance cues, weight shifts, gestures [training/02-behavior.md AI-tell table].
34. **Crowd frozen, synchronised, semicircle, copy-paste people, no phones when others film.** -> Crowd-realism block with at least 3 filming at different angles, half-in-frame people, varied reactions [style/crowd-realism.md; style/never-do.md].
35. **Minors' close faces.** -> Hands, backs of heads, silhouettes only; filter blocks MINOR_FACE [bible 8.9; filter.js].
36. **Same person speaking in two Veo clips sounds like two people (no voice lock).** -> One speaking on-camera Veo clip per ad; one speaker, one engine per ad [recipe D5; bible §9.4].
37. **Gaze/eyeline flips across cuts.** -> Keep screen direction constant; jump cuts are native in selfie speech [bible §9.6].

## E. Prompt construction and caps

38. **Presets assumed a handheld product and a woman.** `presets.js` writes `{part}` hand grips, a default "relaxed woman in her late twenties", and POV/selfie beats for every product. -> Read the product class and persona first; override the defaults per intake; yard props and inflatables have no held `{part}` [presets.js fill() and PARTMAP; SKILL.md step 1 and Always].
39. **Preset `review` puts "I have used it every day for a week" in a synthetic person's mouth.** -> Personal-use claims are blocked (deceptive testimonial); demo-voiced versions only [recipe D7; presets.js review beat 2; audio §1.8].
40. **Prompts over the word cap were silently trimmed, and the trim cut the timed actions.** -> Filter now never cuts timed actions, hands, clean-frame, solo sentence or quoted speech; it drops other sentences from the end [xugc skill Build 12 "filter cutting actions"; filter.js repair protectedS]. Drop SFX words and adjectives first [SKILL.md].
41. **300-word prompts.** -> Seedance 60-100 words; Veo 60-120 plus dialogue; Kling master of 2 sentences plus shots [bible §0.3, §5; filter.js ENGINES].
42. **More than ~8 requirements: 4-5 get honoured at random.** -> Keep to few requirements per shot [bible §6 Seedance avoid].
43. **Two camera moves in one shot -> jitter.** -> Delete the second move [bible §10 fix 6; filter.js TWO_CAMERA_MOVES].
44. **Negative lists on Veo.** -> Write what you want present [bible §5.1, §6].
45. **Aspect/duration/resolution restated in Seedance text.** -> Set them in API fields [bible §5.2; filter.js ASPECT_IN_PROMPT].
46. **Wrong aspect.** -> Everything is 9:16 vertical; Kling v3_0 image_to_video has no aspect argument, the ratio follows the first image, so feed 9:16 frames [kling-mcp image_to_video]; listing images are square 1:1 (a 16:9 picture in a square frame is grey bands) [listing-images/SKILL.md rule 2]; check with ffprobe [judge-doc §5].
47. **Text drawn in the picture (captions, subtitles, titles, numbers, logos).** -> Never prompt for text; burn captions afterwards; OCR a frame every 0.5 s before our captions are burned [style/realism-rules.md #10; audio §7 check 13].
48. **The word "subtitles"/"caption" in a Veo prompt risks burned-in text.** -> State the positive form; never write the word; if text appears, regenerate [bible §5.1; recipe D6].
49. **Emotion word with no visible behaviour.** -> Give a visible trigger [bible 12.5; filter.js EMOTION_NO_TRIGGER].
50. **Copying another app's model wholesale.** -> Do not carry another app's assumptions (Fiverr pacing arrived in flip) [AGENTS r6; shipping "Him"].
51. **Do not say "golden ratio" to an image model; Gemini failed.** -> Give the moment of the frame instead [xugc skill Settled].

## F. Engine, API and money

52. **Veo reference mode needs 8 s.** Reference images, first/last frames, 1080p and 4k all require `durationSeconds` 8; up to 3 reference images; `personGeneration` allow_adult for image modes. -> The unit is an 8 s clip; 4 s and 6 s only for reference-free b-roll [bible §1; recipe D3; google.js clip()].
53. **Veo files expire in 2 days.** -> Download every `done` take on launch/at once [recipe §11.8]. Kling result URLs expire in 24 h [kling-mcp].
54. **Guessing flags, endpoints, field names (AGENTS rule 15): LTX trainer run died because `process_dataset.py` needs `--model-path` (the transformer FILE), `--text-encoder-path`, `--video-vae-path`, `--audio-vae-path`; guessed folder and left three out.** -> Read the tool's source or `--help`, run it where it can run, then write the command; if it cannot be checked here, say so BEFORE he spends [AGENTS r15; xugc skill THE RULE, Build 11].
55. **Wan training failed: RunPod torch 2.4 vs musubi needing >= 2.5.** -> Preflight (torch usable, GPU visible) before a 60 GB download; pin the commit that was read [xugc skill Build 13].
56. **First $5 training failed silently; error box was hidden.** -> Always use `showErr` for red messages; a visible last-run report; a wrong flag must fail early and loudly [xugc skill Build 10, Build 9].
57. **Fal prices and billing.** Fal bills only successful outputs and never HTTP >= 500, queue wait is free [fal]. Google bills from the moment the video starts, whatever happens next, so cancel/timeout/download failure still count [xugc skill Build 12; google.js onStarted]. -> Reserve the worst case at Approve, count a job as paid when the vendor starts it, never auto-retry `rejected`/`failed`, mark unknown submits `unknown` and keep max cost reserved [recipe §11.3, §11.5].
58. **Fal status/result URLs built by hand are wrong.** -> Use the returned `status_url` / `response_url`, never build them [fal gotcha].
59. **Fal files are public by default.** -> Set retention via the lifecycle header; keys never in the bundle or logs [fal; recipe §11.9].
60. **Seedance: realistic human faces in input images can be rejected [S]; audio refs must be MP3 3-8 s; Seedance 2.5 audio notation and API id unconfirmed.** -> Route Seedance to face-free shots until the face test passes; verify at integration; trust nothing from Seedance until read from the vendor console [recipe D4, D13; audio §2.2].
61. **Kling: `图片1` tokens for input images; v3_0 has no aspect arg on image_to_video; with video_1, `enable_audio` must be false; every call is charged, never submit trial jobs.** -> Read `who_am_i` and the schema first [kling-mcp].
62. **Alex will not pay $6 per ad.** -> Scout cheap, final on the winner; price shown before spending; failed calls still count; worst case on the Approve screen [xugc skill Session 2026-10-02; recipe §11.1, D1].
63. **Judging the scout as if it were the final.** -> A re-render is a new sample; the final is always judged on its own [recipe D1].
64. **Spending before he says go.** -> Never; every paid call needs his OK and a stated price [xugc skill Build 5 "Never again"; SKILL.md Always].
65. **Sending videos in chat.** -> The video appears in the app, not in chat [xugc skill Build 5].
66. **Nano Banana/Gemini frames: one product per job, references once, look at every frame.** -> `render -> look -> place`; about one in three comes back with a carried-over headline or error [listing-images/references/prompt-spine.md "Running the job"].
67. **Never overwrite a file in R2 (cached immutable for a year).** -> Always a new filename [listing-images/SKILL.md rule 5].
68. **Training on outputs.** -> Veo/Seedance/Kling outputs are never training data; LoRA data must be own footage, releases, licensed stock [recipe D20; xugc skill Plan 4].
69. **Voice law.** -> Engine-invented, stock, or a clone with a signed release; never a real creator or public figure; never strip SynthID/C2PA [recipe §10.9; orch §8.7].

## G. Sound and audio

70. **A real -19 dB take sounded silent because the app played it muted.** -> The app plays unmuted; check the file has an audio track, then listen on the sound button before judging [xugc skill Realism rules #8; style/realism-rules.md #8].
71. **First real LTX clip: near-silence at 0-2 s and 10-15 s.** -> Sound described second by second and audible from frame one; LTX audio is always post-processed with the floor layer [xugc skill Build 5; audio §2.4].
72. **Too-clean silence, constant-level room tone, studio-dry voice in a bathroom, foley 80+ ms off the frame, repeating loops, vocoder fizz above 12 kHz.** -> Living noise floor, room-matched reverb, foley within +/-40 ms, no loops [training/04-sound.md synthetic-audio list].
73. **Music requested from an engine, or sudden volume jump.** -> "no music" in every prompt; music in post only, licensed [bible §5.2; recipe §10.5; style/never-do.md].
74. **Mixing engines across one speaker is the loudest seam.** -> One speaker, one engine per ad [bible §9.4].
75. **Each clip has its own tone and level.** -> Level-match to -16 LUFS per clip, constant room-tone bed, 40-80 ms audio fades at cuts, finished ad two-pass loudnorm -14 LUFS / -1.5 dBTP [recipe D9; orch §8.4].

## H. Process (AGENTS section 3 and shipping, as they touch generation)

76. **Never send him something you have not run (rule 1).** -> Run it; nothing in the real-life docs ran until the first real clip, so mark CHECK-ON-MAC items and run them [AGENTS r1; judge-doc preface; audio preface].
77. **A syntax check is not a test (rule 2).** -> If it has a loop, a test drives the loop [AGENTS r2; shipping].
78. **Never assume an edit landed (rule 3).** -> Assert the anchor exists, check the result; after a range replace, count what should still be there [AGENTS r3; shipping; xugc skill Build 10].
79. **Never design something you cannot see (rule 4).** -> Look at the frame before saying anything about it; render and open anything he will look at [AGENTS r4; shipping "Before packing"].
80. **Answer the question he asked (rule 5).** [AGENTS r5].
81. **Never report success you have not verified (rule 7).** -> Quote what you saw in frames; "it's fixed" after an edit is a guess [AGENTS r7; style/realism-rules.md #9; xugc skill Build 5 "Never again: judging a video fine without comparing it to the brief frame by frame"].
82. **Do not hand work back to him (rule 9).** [AGENTS r9].
83. **Never guess about a running system (rule 12).** -> Run the request, read the row, fetch the page [AGENTS r12].
84. **Stale caches are the app (rule 13).** -> Put the build number on screen and state it [AGENTS r13; shipping].
85. **NEVER GUESS. Read the source, run it, then write it (rule 15).** Training/rental flags never "from memory" or "from the README summary"; the first paid run is as cheap as possible and unable to fail silently [AGENTS r15].
86. **A preview that flatters is worse than none.** -> Do not trust a second opinion that agrees with you; render the real thing [shipping "Tests and previews that lie"]. Applies to judging: the judge scores from a defect list, not from prose [judge-doc §1.3].
87. **Fix failed twice at the same layer -> the layer is wrong.** -> Stop tuning; a field that fails identically twice is a spec problem, simplify it [shipping "The one pattern"; judge-doc §10.6; recipe §4.5].
88. **Name the assumption in one sentence and prove it or mark it unproven, in writing, to him.** -> [shipping "The one pattern"].
89. **He thinks out loud; build only when he says build.** -> Answer short and wait unless he says build/make/do/go [AGENTS section 1].
90. **Never ship a partial build without saying exactly what it is (build 13 came before the UI).** [xugc skill Build 13+14].
91. **Never tell him to run something in a terminal; put it in the app.** [AGENTS section 1; shipping "Him"]. (The filter one-liner in SKILL.md is for the agent, not for him.)
92. **Customer-facing copy is confident, never apologetic.** A late or failed email is fixed and sent as if nothing happened [AGENTS section 1].
93. **Never invent a fact.** Sizes, power, what is in the box come from the product record [listing-images/SKILL.md rule 6; bible 12.4].
94. **His Mac is an Intel MacBook Air (2020), 8 GB.** -> Build x64; Mac-side judge work is ffmpeg gates, small Whisper, OCR; captioning runs on the rented GPU [shipping "His Mac is Intel"; recipe D12].
95. **Ads that look best still fail on Meta/TikTok policy.** -> No medical/cure/guarantee claims, no unverified superlatives, no franchise or celebrity [bible §6; recipe forbidden.default; listing-images/references/bad-examples.md #2].

---

## Compact pre-flight (tick every line before paying)
- [ ] Product class and real size read from the real page and photos (A/B/C/D).
- [ ] Only clean text-free frames attached; each reference has a job sentence.
- [ ] One shot, one action, one camera idea, one speech line; beats on 0 / 1.17 / 3.06 / 4.94 / 6.11 / 8.00.
- [ ] Hands sentence, clean-frame sentence, one-person sentence present (or crowd listed by role).
- [ ] Sound paragraph: never silent, deep hit at 4.94, no music.
- [ ] No text, no logo not on the product, no hooded/robed hate-adjacent look, no testimonial claim, no apology.
- [ ] Inside the engine's word cap and field rules; `filter.js` returned ok.
- [ ] Price stated and Alex said go. Then render, then judge frame by frame (judge.md), then say what you saw.

## Scale is told by the real number and the camera angle, never by exaggeration (Alex, 2026-10-02)
"16 feet / 5 metres is not a crazy big giant." The Scream is 16 ft 4 in: about 2.8 adults stacked, head level with the upstairs windows, deflated about the length of a parked car. Write the true size and a parked car / door / person as the scale cue. The drama comes from the CAMERA: low angle, close to the base, looking up along the figure, wide phone lens. Never write "towering", "colossal", "covers the lawn", "gigantic" for a yard prop.

## Approved ad (2026-10-07): Scream inflation, posted by Alex
- Recipe that worked: Nano Banana Pro end frame (product photos as reference, adults for scale) -> edit to a start frame (flat glowing heap) -> Kling 3.0 pro 10 s start/end frames, sound on (blower, wind, couple reacting). 31 credits total.
- Caption style Alex wants (his own winning image): separate red boxes per line, big white Anton caps on top ("I FOUND THE MOST / RIDICULOUSLY TALL / HALLOWEEN SCARE ONLINE"), glowing red SHOP NOW pill under it, sky extended above the video so nothing covers the product. Burned on with ffmpeg, never drawn by the model. A full-width news banner was rejected.
- Higgsfield has no music model: an original music-box + drone + boom track made in numpy was mixed under the Kling audio.

## 2026-11-02: Sofia's Christmas costume ad (Greek shop, Thessaloniki)
- **Stop asking permission (Alex, furious: "you asked me six times, stop with the permission").** A small Higgsfield spend on his own prepaid account (cents of credits, shown after) is not a question. State the price in the result, not before. Still ask before money that is large or irreversible.
- **The ad is her real voice, never a clone.** Take the recording she made (66 s store video, Greek), cut a 29.5 s window on a word boundary, clean the street noise, feed it to Higgsfield Intone with her face and the shop picture. Higgsfield dubbing has no Greek, so nothing is translated or synthesized. She says exactly what she said: no added script, no tricks, no pirouettes.
- **Her written Viber text is on-screen captions**, not speech.
- **The Gemini/ChatGPT pictures were wrong in one way: adult-size mascot suits that look American.** Real Greek shop stock for school parties is CHILDREN'S costumes (3 to 5 years), on small hangers in clear plastic covers, packed in plain cardboard boxes (about 5 elves in bags with blank header cards), with the Panagia icon and a red votive lamp on the wall, tile floor, a sewing machine on the counter. Text-only prompts on `gpt_image_2_5` at quality low (0.25 credits each) with her two face references did this right first time.
- **Face references are her own photos only** (selfie without glasses, a frame with the burgundy glasses from her store video), never an earlier AI output.
- **Real best-seller data for Greek Christmas costumes is not on the open web** (Skroutz publishes categories, retailer pages return 403). The one real signal: a Thessaloniki tailor (CNN Greece) says Santa suit first, elf with bells second, Nutcracker for school plays. Ask her what sells.
- Rate limit: `generate_image_batch` rejected 2 of 6 with 429 (never charged); resubmit those alone.

- **Alex's video rule (2026-11-02): no `generate_video` call at all without his word "generate", price checks included.** His budget is small (he had 193 credits, then 385; 210 for one 30 s Intone ad was refused). The cheap way that looks real: 3 talking shots of about 8 s at 480p, cut with still pictures and her real voice running underneath. Candidates with 480p and an audio reference: Seedance 2.5, Grok Video 1.5, Wan 3.0 / Prime, MiniMax H3 Max. Intone (best lip-sync) is 720p minimum: 49 credits for 6.4 s, 210 for 29.5 s.

## 2026-12-10: Chrome Hearts 22K Cocktail ring (Mysterious Archive): jewellery is never redrawn by a model
- **New angles generated from his 8 photos invented a different ring** (rectangular plate, a "CH plus" cross, fluted shank) on Nano Banana Pro and GPT Image, with the references attached. -> Never ask a model for an unseen angle of intricate jewellery. Use his real photos or real footage; the model may touch only what he asked to change.
- **First pilot went out with no `medias` field: 5 text-only jobs, 8 credits wasted.** -> Before any reference job, check that every request carries `medias` with `role: image_references`.
- **"Make the top gold" on Nano Banana Pro and Seedream painted part of the claws gold too.** Alex: "it's only the square with the mark cross flower." -> On this ring, ONLY the cushion plate with the floral cross is 22K gold. The four claws, the talons, the ribbed band and the stamp are silver. Never accept a frame where gold touches a claw.
- **A local silver-to-gold recolour of the filmed plate looked blotchy and fake** ("you really suck at that"). -> Do not fake a metal by recolouring; show the real metal from his own photos.
- **Nano Banana Pro cannot swap a hand in place.** It either returns the same pink hand or re-poses the fingers and rotates the ring. Per-frame stills cannot keep a hand consistent through a moving clip.
- **What he asked for in the end, and what works: "make a video with these 5 frames and keep it consistent."** -> Build the reel locally from his real photos: one shot per photo in his order, a 9:16 crop, slow push-in or a pan along the engraving, a small organic handheld shake (about 3.5 px and 0.18 degrees), 180-degree motion blur, straight cuts, about 2 s a shot, 10 s total. It costs 0 credits and every pixel of the ring is his photo. Script: `tools/photo-reel/reel.py`.

### 2026-12-10 (evening): gold top on Alex's own ring video, the method that holds
- Alex's ask: his own iPhone video (5ed8a077-2949.mov, 720x1280, 30 fps, 393 frames) with ONLY the square cushion plate turned 22K gold, everything else untouched. His own edited frame (IMG_0640) is exactly frame 34 of that video (homography 356/378 inliers).
- Nano Banana Pro cannot edit a video frame in place, tested 6 times (12 credits): given [frame, his gold frame] it returns a copy of his gold frame; given [frame, gold close-up] it re-composes the shot; given the frame alone it moves the hand and ring and paints a copper-orange gold. Its frames can never be pasted into his video. Do not spend credits re-trying this.
- What holds: the gold goes on the REAL plate pixels of every frame. Colour model = a 2D look-up (source L x distance-to-edge -> Lab) learned from his own gold frame 34 (scripts in the scratchpad: goldmap2.py / goldmap3.py). The engraving, light, blur and grain stay his.
- The plate is traced by SAM 2.1 small (CPU, ~3 s per frame) seeded with his exact gold area on frame 34; where the tracker loses the plate, the gold area is carried to a face-on frame with a SIFT homography on the flower engraving (planar plate) and the tracker is re-seeded there. The tracker grabs the band or a claw when the plate is hidden (frames 187-195, 288-347 here): only segments checked by eye are used.
- Edge: the look-up's dark orange band at the plate edge read as a painted outline on other angles. Use 1/3 of the band width at half strength (k=3, strength 0.5).
- Output keeps his exact timing (constant 30 fps, 393 frames) and copies his audio untouched.

### 2026-12-10 (night): the gold top done right, in one render
- Alex's ask: his own phone video plus his gold frame, rendered in Higgsfield. What worked: **Higgsfield `kling4_0`, `mode: video-edit`, 720p, `duration: 13`, 9:16**, the source video as `video_references` and his gold frame as `image_references`, one edit instruction (change only the plate face and its side walls; claws, fins, band, its lettering, hand, motion and timing unchanged). Result: same framing and motion frame for frame, 24 fps, 13.04 s; plate gold on every visible frame including the fast turn at 9 s; claws silver; band lettering intact. 39 credits, about 3 minutes.
- Rejected in the same batch: `gemini_omni_flash_1_2` `mode: edit` (31.5 credits). It re-generated the motion and framing, so it was no longer his video.
- Quotes for this 13 s clip on 2026-12-10: `kling_video_edit` pro 26, `gemini_omni_flash_1_2` edit 31.5, `kling4_0` video-edit 39, `hf_mult_replace_object` 98, `seedance_2_5` video_edit 99.
- Lesson: for "change one part of my real video", go straight to a video-edit engine with the source video and his edited frame. Frame-by-frame tracing took the whole evening and still missed a fast turn.
- Put his original sound back on the render: `ffmpeg -i render.mp4 -i source.mp4 -map 0:v -map 1:a -c copy -shortest out.mp4`.

### 2026-12-10 (late): colour of the gold top, done on Higgsfield, not by hand
- Alex sent IMG_0549 (the real ring: pale champagne 22K gold, flower lines a soft darker gold, dark grey marble table) and said the Kling gold was "too gold, like 40 karat" and the mark "not so dark". He also asked to swap the wooden background for the marble in that photo.
- I measured both in Lab: photo gold L50 69, C50 37, hue 93, flower lines L ~56. Kling gold C50 48 (40-57), hue 84, lines L ~33. Then I built a local grade (plate-only, 0 pixels changed outside). It worked on most frames, but where the plate was in shadow the dark, low-chroma grooves were skipped by a chroma gate and turned blacker. Alex stopped it: "make the higgsfield do it, you cannot do it alone".
- Rule from this: when Alex asks to change how a real or approved video looks (colour, background), go straight to a Higgsfield video-edit with his photo as the reference, state the credits and run it. Do not hand-grade or hand-track first; he has rejected that three times now (tracing, tracking, grading).
- Re-edit settings: kling4_0, mode video-edit, 720p, 13 s, 9:16. The base video is the approved render's job id (148c0fb8-…) as video_references, and his photo as image_references. 39 credits. The prompt says three numbered changes, each "matching the reference photo", and repeats that everything else stays frame for frame. The filter's clean-frame line is rewritten so the ring's own engraved lettering is kept.
- Result (10 Dec, 22:30 Athens): Higgsfield Kling 4.0 re-edit (job 8572bd58-…, 39 credits; 11.5 left) gave the photo's pale gold (hue 93, matches) and swapped the wood for the marble. Motion matched the approved render (motion-curve correlation 0.98, no glitch frames). Alex: "the gold is fine… the cross inside is too black… must be a little less dark because it looks fake." With no credits for a second pass, only the flower lines were lightened (35% of their darkness), and the gold got a touch more yellow (hue −5°, chroma ×1.12) on the plate only. Tool: tools/ring-video/lines.py, mode apply_yuv.
- Two traps found while doing it, now fixed in the tool:
  1. A loose "gold" mask (C>8) also grabbed the band's warm silver and the engraved lettering. Keep a blob only when it contains real gold seeds (C>20, hue 78-110, L>40). That gave 158 edited frames, exactly the moments the top is in view.
  2. Decoding to RGB and encoding back with ffmpeg 6.1 defaults tinted the WHOLE clip (decode used bt709, encode used bt601: B −3.3). Even explicit bt709 on both ends left a −2 shift. The cure is to apply the edit as a delta on the original YUV bytes, so every pixel away from the plate stays bit-exact (band-only frames: mean shift 0.0, |diff| p50 1 = encoder noise only). Never round-trip a delivered video through RGB.
- Next reference (IMG_0539, a polished champagne-gold top, hallmark lines thin and light). Alex asked for "one frame from our video" first. Nano Banana Pro (2k, 9:16, 2 credits; job 32971005-…) took frame 0 of the final video as image 1 and the cropped photo as image 2: "change only the gold top… hallmark thin and light… everything else stays". It kept the hand, claws, marble and framing, and gave a shinier champagne gold with light rose-gold lines. Output is 1536x2752 (not exactly 9:16). If he approves the look, this frame is the reference for the next 13 s Kling 4.0 video-edit (39 credits; 9.5 left, so a top-up is needed).
- Alex approved the frame ("Yes exactly"). Ready for the full pass, waiting on a credit top-up (balance 9.5, needs 39): kling4_0 video-edit, 720p, 13 s, 9:16; base video = job 8572bd58-… (marble render); image reference = the Nano Banana frame job 32971005-…; prompt in scratchpad gold2/edit_prompt_v3.txt.final (passed the filter, lettering line kept).

## 2026-12-10 22:52 Athens: full pass from one approved frame drifts after 1.5 s
- Kling 4.0 video-edit (job 0956fa90, 39 credits), base = the marble render 8572bd58, one image reference = the approved Nano Banana frame 32971005 (made from frame 0).
- Checked against the base frame by frame: motion correlation 0.991, no glitches, hand, claws, marble and band lettering unchanged.
- The look held only while the angle matched the reference: 0.0 to about 1.5 s match the approved frame (gold L 81 C 20, hallmark lines L 59). From 1.9 s on the hallmark is as dark as before (lines L 19 to 44) and the gold goes back to yellow (C 27 to 34).
- Lesson: one reference frame from the first second does not carry a whole video. Give the edit references from every angle the plate shows (start, middle, end), made in the approved look, before paying for a full pass.
- Sent to Alex as is with the drift stated. He declined the next upload, so the fix (2 more Nano Banana frames at 184 and 296 + one more 39-credit pass) waits for his word.
- 23:10 Athens, reference frames for the later angles (frames 184 and 296 of the marble base):
  - Nano Banana Pro with the approved FULL frame as image 2 copied that frame's composition (start angle) instead of editing image 1. 4 credits lost.
  - With only a close-up of the ring top as image 2, it reshaped the plate on 184 and left 296 unchanged. 4 more credits lost.
  - What worked: recolor only the gold top of the real frames to the approved frame's numbers (tools/ring-video/anchor_tint.py): hue 80, chroma 20, surface L about 82, cross lines lifted and given the approved warm line colour (hue 72, chroma 26). Geometry untouched, nothing else moved by more than 1 grey level.
  - Alex: "Before you do the video I must approve the frame colors." Sheet sent for approval; the next pass (base 8572bd58, image refs = approved frame + the two recolored frames, prompt gold2/edit_prompt_v4.txt) waits for his word.
- 23:37 Athens, LAW from Alex: never edit his videos or images locally (no tracing, masks, grading, recolor), Higgsfield only (AGENTS.md rule 39). The local recolor video (k5) was stopped and never sent.
- Kling 4.0 video-edit pass 2 (job fcc8b587, 39 credits): base 8572bd58 + image refs [approved start frame, two recolored frames]. FAILED like pass 1: only frame 0 kept the light cross; measured off-look in 139 of 144 frames. References alone do not hold the look in video-edit.
- Frames that WORK on Higgsfield for any angle: Nano Banana Pro 2k 9:16, refs = [the video frame, IMG_0539 crop a6570829], the exact prompt of job 32971005 ("Edit image 1. Change only the square gold top plate ... like in image 2 ... Everything else in image 1 stays exactly the same ..."). Jobs 3fc5a463 (7.7 s) and 03df87e6 (12.3 s): angle kept, cross light.
- Do NOT pass a full scene frame as a style reference (it copies that composition), and do not pass a close-up of a different angle (it reshapes the plate).
- Next pass priced: kling4_0 video-edit with start_image = 32971005 and end_image = 03df87e6 pinned, plus all three frames as references, 39 credits (quote PFRmVGeQEz38tQKEaIoORA). Genjutsu replace-object priced 98 credits at 720p.

## 2026-12-11 00:50 Athens — ring: light cross from start to end, 0 credits (Alex: "Fix the frames yourself… with 19 credits… just edit the part exactly where the black mark is")
- Base = Higgsfield pass 1 (job 0956fa90, kling4_v3.mp4): its start already matched the approved frame and it has the shine; the marble render (kling4_v2) gave a flat cream look (v6, never sent).
- Script: tools/ring-video/hallmark_video.py `<out> 22 82 0.72` (gold C 22, hue 82, cross lines = 0.72 x the gold right around them).
  - Gold top: hue + chroma only (shine kept), pixels weighted by gold colour inside the traced top; per-frame numbers smoothed over ±5 frames, chroma never boosted.
  - Cross: the densest cluster of engraved lines inside the top's convex hull; each line pixel lifted to 0.72 x its local gold (closing 31 px), so light and shade end the same; lifted pixels take the warm line colour in a/b (hue-angle blending turned near-black spots blue).
  - Guards that each fixed a real defect: a traced top must be big and compact AND the base render must show the top within 4 frames (pass 1's yellowish skin and the warm-lit band lettering were read as gold); skin = pinkish AND bright around (the shaded face of the top is brownish but dark).
- Proof on the final render (ring_v21): 313 frames, sound kept; 0 luma bytes changed away from the top; band lettering frames 84-130 untouched; cross line/gold ratio p10-p90 0.63-0.77; checked every frame of the hard moments (1.8-2.0 s, 7.5-8.5 s).
- Left as Higgsfield rendered it: an orange reflection on the lower bevel at 11.2-11.6 s (touching it risked the finger next to it).
