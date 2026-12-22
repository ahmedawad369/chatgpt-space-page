# Pilot Short: "Measure your blood pressure right" (explainer pipeline spec)

Channel: Dr. Ahmed Awad, family physician (Edmonton). Arabic-first health channel, Egyptian colloquial speech, English captions.
Format: YouTube Short / Reel / TikTok, 9:16, 1080x1920, 30 fps, about 25-32 s.

## What we are making
A realistic AI presenter (the doctor's avatar, already generated as 7 lip-synced talking-head clips, one per spoken line) plus
animated medical illustrations that EXPLAIN each step. The avatar clips carry the voice track. The illustrations are a
transparent overlay track rendered locally (HTML/SVG -> PNG frames -> ffmpeg), so they are free, exact (numbers and text are never
garbled like in AI images), Arabic- and English-capable and re-renderable when timings change.

Hard rules:
- DO NOT call any mcp__vidIQ__* tool or any other paid/credit-spending tool. Everything here is local (Node + Playwright + ffmpeg + Python/PIL).
- Do not publish, upload or post anything. Write files only under /home/user/shorts/pipeline/ (code, outputs) and the scratchpad for temporary frames.
- Use absolute paths. Never edit the source clips; copy them.
- The presenter is AI-generated; the voice is Dr. Awad's OWN recording (v3c wording). The finished video carries a small on-screen tag for
  the WHOLE video: "AI-generated presenter / Dr. Awad's own voice" as a corner tag while he is on screen (panel beats), and a one-line pill
  "AI-generated presenter, Dr. Awad's own voice" above the caption band during the emerald cutaways and on the end card. The claims must be exact.
- End-card small print (v3c): "Sources: Hypertension Canada guideline 2025 (Goupil et al., Can Fam Physician) and MyHealth.Alberta.ca",
  "General information, not medical advice." MyHealth.Alberta ("High Blood Pressure: Checking Your Blood Pressure at Home", Healthwise,
  current as of 2024-07-31) says: rest quietly at least 5 minutes; no caffeine, smoking or exercise for at least 30 minutes; do not move, talk or
  text; arm on a table at heart level; wait one minute and take it again; write the numbers down. It says "back straight" (the guideline says back supported).

## The 7 spoken lines (one avatar clip each) - see lines.json
1. "Measuring your blood pressure wrong? 7 things in 30 seconds."   (hook)
2. "Half an hour before: no coffee, no cigarettes, no exercise."     -> STEP 1
3. "Sit with your back supported and your feet flat on the floor."   -> STEP 2
4. "Bare arm, supported, with the cuff at heart level."               -> STEP 3
5. "The right cuff size. Rest 5 minutes, and don't talk."            -> STEP 4 (cuff size), STEP 5 (rest 5 min), STEP 6 (no talking)  [three sub-beats inside one clip]
6. "Measure twice, a minute apart, and write them down."             -> STEP 7
7. "Save this video for next time."                                  -> end card (CTA)

Clip durations are only known after rendering (about 2.5 to 4.5 s each). So the timeline must be computed from a list of 7 durations.

## Medical content that may appear on screen (ONLY these; every item is source-verified)
Source: Hypertension Canada guideline, primary care: Goupil R, et al. Can Fam Physician 2025;71(7-8):467-482 (also the AAFP summary, Am Fam Physician 2026;114(4):436-438).
Also MyHealth.Alberta.ca (wrongly sized cuff, talking, or an arm below heart level can falsely raise a reading).
- Use a validated automatic upper-arm device.
- Seated, back supported, feet flat on the floor, legs uncrossed.
- Bare upper arm, supported (e.g. on a table), middle of the cuff at heart level.
- No caffeine, tobacco or exercise for 30 minutes beforehand.
- Rest first (the guideline says 1-5 minutes; this Short says 5 minutes) and do not talk during the measurement.
- Right cuff size: a cuff that is too small can give a higher number.
- Take 2 readings about 1 minute apart and write them down (home protocol).
Do NOT show: any specific BP numbers as if they were a patient's result or advice (use blanks or clearly labelled "example" placeholders only if really needed), any drug, any diagnosis,
any claim of benefit, any testimonial, any patient-like person, any brand/product logo. No "you will..." promises.
Required text elsewhere: lower-third "Dr. Ahmed Awad - Family Physician" (first ~3 s), end card: "General information, not medical advice." and the source line
"Source: Hypertension Canada guideline 2025 (Goupil et al., Can Fam Physician)". AI tag: "AI-generated presenter and voice".

## Visual identity
Emerald and gold (HEFNYZ Command Centre theme): deep emerald #0B3B2E / #0F4C3A, mid emerald #12634B, gold #D4AF37 / #E8C766, cream #F6F1E3, ink #10211C, soft red for "no" #D9534F, green for "ok" #3FB37F.
Fonts installed: Inter (Latin, use this for English), Amiri and Noto Sans Arabic / Noto Kufi (Arabic, check fc-list). Preload fonts; wait for document.fonts.ready before the first frame.
Style: clean, flat-vector medical explainer with soft shadows and a premium feel (not childish, not clip-art). Smooth easing (easeOutCubic / spring), no jitter.
One idea per beat, big and readable at phone size (view your frames downscaled to 390 px wide before calling anything done). Max 6-7 words of on-screen text per beat.

## Layout and safe zones (1080x1920)
The presenter is full-bleed underneath, face in the top third (face roughly y 8%-30%). The overlay has two modes:
- "panel": a rounded explainer card (about x 40..1040, y 31%..62% of the height = ~595 px tall) under the presenter's chin, with a STEP n/7 pill, one illustration, one short label. The presenter's face stays visible above it.
- "full": an opaque full-frame cutaway (emerald background) used for 1-2 hero beats (for example the heart-level arm illustration, and the end card).
- English captions are burned in later by the finishing stage in the band y 64%-74%; keep that band free in panel mode (the card ends at 62%).
- Platform UI covers the right ~15% and the bottom ~22% (title/buttons): keep important text inside x 6%-84% and y 10%-76%. The end card's small print may sit at y 76%-84%.
- Persistent small elements: a thin gold progress bar (7 segments, one per step) near y 9% is allowed.

## Illustration brief (draw as inline SVG, animated as a pure function of time t)
- Hook (clip 1): large animated "7" counter with the text "STEPS" and a clock ring "30 s"; a pulsing heart + ECG line; on-screen text <= 7 words e.g. "BP WRONG? 7 STEPS". Lower-third and AI tag.
- Step 1 (clip 2): coffee cup, cigarette and running shoe, each gets a red "no" slash one after another, and a 30-minute clock whose hand sweeps. Label: "30 min before: no coffee, smoking, exercise".
- Step 2 (clip 3): side view of a seated person (simple, faceless, neutral skin tone) on a chair: back against the backrest, both feet flat on the floor, legs not crossed. Green check marks on back and feet.
- Step 3 (clip 4): front/side view of a person at a table, bare upper arm resting on the table with a cuff on it; a dashed horizontal "heart level" line from the heart to the middle of the cuff; the arm slides up/down and settles on the line with a check; a faint red "too low" ghost arm before it settles. Label: "Bare arm, supported. Cuff at heart level." This is the hero "full" beat if time allows.
- Step 4 (first third of clip 5): three cuffs (S, M, L) around an arm silhouette; the middle one fits and gets a check; the too-small one is marked with a warning "too small can read high".
- Step 5 (middle third of clip 5): a 5:00 timer ring that counts down/fills, label "Rest 5 min".
- Step 6 (last third of clip 5): a mouth/speech bubble with a slash, label "Don't talk".
- Step 7 (clip 6): a log sheet with two blank rows "1" and "2", a 1:00 timer between them, a pencil writing dashes; label "2 readings, 1 min apart. Write them down."
- End card (clip 7): emerald full frame, large bookmark "Save" icon with a gentle pop, "Save this for next time", "Dr. Ahmed Awad - Family Physician", source line, "General information, not medical advice.", "AI-generated presenter and voice".
Anatomy/devices must be plausible and uncluttered: a simple, correct upper-arm cuff on the upper arm (not on the forearm or wrist), heart at chest level, feet flat.

## Timeline format (the engine must produce / consume this)
timeline.json:
{ "fps": 30, "width": 1080, "height": 1920, "duration": <sum>,
  "clips": [ {"n":1,"start":0.0,"end":3.1}, ... 7 entries ... ],
  "beats": [ {"id":"hook","scene":"hook","mode":"panel|full","start":0.0,"end":3.1, ...params}, ... ] }
plan_timeline.py --durations d1,d2,d3,d4,d5,d6,d7 [--gap 0.0] writes timeline.json: clip n starts where clip n-1 ends (hard cuts), beats are derived from clip times
(clip 5 gets three sub-beats at 0-38%, 38-72%, 72-100% of its duration). Panels animate in during the first ~0.3 s of their beat and out in the last ~0.2 s.
render.js reads timeline.json and writes numbered RGBA PNG frames; build_overlay.sh turns them into overlay.mov (ProRes 4444 yuva444p10le or equivalent alpha format ffmpeg can overlay)
and a preview.mp4 over a mid-grey (or the supplied avatar video) so humans can check it.
Rendering must be deterministic: window.seek(t) draws the exact frame for time t from pure functions (no setInterval, no CSS transitions running in real time, no Math.random without a seed).
