# S04 overlay layer, 12-LINE VERSION (`anim_v2/`): spec, string inventory, timing, limitations

Supersedes `SPEC_S04.md` for the final video. `SPEC_S04.md` + `anim/` describe the 15-line version and are kept unchanged as the reference; everything in this file applies to `/home/user/shorts/s04/anim_v2/` (a copy of `anim/` with the edits below) and to the finishing stage in `/home/user/shorts/s04/finish/` (README there).
Local and free (Chromium + ffmpeg); nothing was published, uploaded or sent anywhere.

## 0. What changed against SPEC_S04.md (decisions by Dr. Awad)

| # | Change | Effect |
|---|---|---|
| 1 | **Line 2 removed** (`الإرشادات الكندية: تقييم قبل رمضان بشهر لتلات شهور.`) | No spoken or written "1 to 3 months before Ramadan" anywhere. Removed from the screen: the typed hook text `تقييم قبل رمضان بشهر لتلات شهور`, the source tag `الإرشادات الكندية`, the labels `3 شهور` / `شهر`, the axis / markers / bracket. The calendar stays only as a **neutral Ramadan marker**: calendar page + the word `رمضان` (no number, no timing). |
| 2 | **Lines 11 and 12 removed** (the spoken emergency numbers) | Beat 4b (full-frame emergency card) is dropped: beat 4a (lines 8-10) runs straight into beat 5 (lines 13-14). The numbers stay as **text only** (not spoken): exact string `الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)` in the static line of beat 5 and on the end card. Progress bar keeps 5 segments (one per pack beat). |

Final video = **12 spoken lines: n = 1, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 15.** Line numbers stay the pack's numbers. The HeyGen clips of lines 11 / 12 are not used.
The planner / verifier accept the gaps: `plan_timeline_s04.py --lines lines_S04_final.json` keeps, per beat, only the present lines and drops a beat that has none; `verify_s04.js` checks the 12-line mapping, that `removedLines = [2, 11, 12]`, that no `b4b` beat exists and that the removed strings are absent (section 6).

## 1. Files (`anim_v2/` unless noted)

| File | What |
|---|---|
| `scenes_s04.js` | scenes + string manifest. Changes vs `anim/`: manifest keys `hookSrc`, `hook3`, `hook1`, `hookText` gone; `buildTimeline` replaced by `buildRamadanMarker` (calendar + `رمضان` + pulse ring); `SC.hook` band now keeps the opening question `عندك سكر وناوي تصوم؟` instead of the typed hook text; `SC.b4b` removed; `SC.b5` banner starts at L13 @ 0.02 (it now follows a panel beat, was @ 0.08 behind the full-frame emergency card) |
| `plan_timeline_s04.py` | lines file may omit pack line numbers; durations = one per line of that file; writes `removedLines`, `removedBeats`; default `--lines ../finish/lines_S04_final.json` |
| `verify_s04.js` | 12-line mapping, forbidden-content checks, emergency string in b5 + end only (section 6) |
| everything else (`engine.js`, `lib.js`, `figures.js`, `scenes*.js`, `render.js`, `build_overlay.sh`, `verify_alpha_s04.py`, `timeline.html`, ...) | unchanged copies |
| `../finish/lines_S04_final.json` | the 12 spoken lines (entries copied verbatim from `recording/S04/lines_S04.json`) |

## 2. Beat -> line mapping (1.1x; first time column = the REAL clips incl. the re-recorded 5 and 10, second = the dry run with stand-ins)

| Engine beat | Mode | Pack beat | Lines (n) | Real clips start-end (s) | Dry run start-end (s) | On screen |
|---|---|---|---|---|---|---|
| hookq | full | 1 | 1 | 0.000-1.500 | 0.000-1.500 | typed question card `عندك سكر وناوي تصوم؟` + Ramadan marker, drawn from frame 0 (graphic-first, no avatar) |
| hook | panel | 1 | 1 | 1.500-1.767 | 1.500-1.767 | presenter + card with the Ramadan marker; the question stays in the card band. Short on purpose: line 1 (1.77 s) minus the 1.5 s card; `build_s04.sh --hook-card 1.2` makes the card shorter and the presenter panel longer (clamp: line 1 minus 0.25 s) |
| b2 | panel | 2 | 3, 4, 5 | 1.767-14.000 | 1.767-13.933 | three typed lines + `المصدر: Diabetes Canada`; footer starts |
| b3 | panel | 3 | 6, 7 | 14.000-21.833 | 13.933-21.767 | goal line + pill-box / meal-plate / glucose-meter icons |
| b4a | panel | 4 | 8, 9, 10 | 21.833-32.667 | 21.767-31.933 | two trigger boxes -> `تفطر + مساعدة طبية فورا` |
| ~~b4b~~ | - | 4 | ~~11, 12~~ | removed | removed | - |
| b5 | panel | 5 | 13, 14 | 32.667-40.433 | 31.933-39.700 | `ماتغيّرش دواك لوحدك` + question card + static emergency line (text only) |
| end | full | 5 | 15 + tail | 40.433-44.600 | 39.700-43.900 | recap, credential (last 4 s), emergency line (text only), sources, footer, AI pill |

**Total with the real clips (1.1x): 44.600 s = 1338 frames at 30 fps** (43.100 s of speech = 1293 frames, + 1.500 s tail; real line 5 = 4.733 s, real line 10 = 4.367 s). Dry-run total (stand-ins 5 = 4.667 s, 10 = 3.700 s): 43.900 s = 1317 frames (42.367 s + 1.533 s tail). At 1.0x about 10 % longer (about 48.4 s).
`footerFrom` = start of b2, `credentialFrom` = last 4 s (never before 0.15 s into the end beat). Sub-line events are "line n, fraction f" (`evt(env, n, f)`), so a different set of durations needs only `plan_timeline_s04.py` to be re-run.

## 3. Sub-line events (estimates until word timing exists; every one is "line n @ fraction f")

| Beat | Event | Placed at |
|---|---|---|
| hookq | Ramadan marker pops in: calendar 0.05-0.55 s, word 0.25-0.55 s, ring 0.5-1.3 s | beat-local seconds (the question card itself is complete at frame 0) |
| hook | marker + question band | static (marker idle pulse) |
| b2 | pill 1 / 2 / 3 | L3 @ 0.50 / L4 @ 0.30 / L5 @ 0.30 (empty dashed slots drawn from frame 0) |
| b3 | goal line / icon 1 (meds) / 2 (meal) / 3 (glucose) | L6 @ 0.20 / L7 @ 0.38 / 0.58 / 0.74 |
| b4a | box `هبوط سكر` / box `أعراض ارتفاع السكر` + `أو` + join / arrow / result | L8 @ 0.55 / L9 @ 0.42 / L10 @ 0.02 / L10 @ 0.32 |
| b5 | banner / question card / question 1 | L13 @ 0.02 / L13 @ 0.62 / L14 @ 0.40 |
| end | recap card pop 0.08 s, question 2 typed 0.15 s, emergency pill 0.3 s, sources print 0.4 s (fully visible by ~0.8 s) | beat-local seconds |

## 4. Every on-screen string, with pack source (rows 1-22 of SPEC_S04.md, minus the removed ones)

Unchanged: rows 1, 2 (AI tag / pill), 3 (`عندك سكر وناوي تصوم؟`: now also in the hook band), 7-14 (b2, b3, b4a strings, source row), 16-22 (b5 / end strings, footer, credential, sources print).
Changed:

| SPEC_S04 row | String | Now |
|---|---|---|
| 4 | `الإرشادات الكندية` | **removed** |
| 5 | `3 شهور` / `شهر` / `رمضان` | `3 شهور` and `شهر` **removed**; `رمضان` stays as the single label of the neutral marker (pack `hook.screen` names a typed `رمضان` label) |
| 6 | `تقييم قبل رمضان بشهر لتلات شهور` | **removed** |
| 15 | `الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)` | b5 band + end card only, exact string, **text only (not spoken)**; the b4b card is gone |

Numbers that can appear on screen: 1 and 2 (`نوع 1 أو 2`), 123 and 911 (emergency line), 2019 / 2021 (source print). No `3`. No image, logo or photo (vector shapes + typed text only).

## 5. Layout rules

Unchanged (SPEC_S04.md section 5): safe zone x 6-84 % / y 10-76 %, caption band 66-76 % empty in the overlay (panel beats and cutaways), nothing above 44 % in panel beats except the AI corner tag, card 44.9-65.7 %.
The Ramadan marker in the panel card: calendar centre y 966 px, word baseline y 1090 px (card band starts at 1147 px). In the opening card: marker at about y 750-1000 px, below the question card (y 480-680 px).

## 6. Verification (this build)

`verify_s04.js` (anim_v2): everything of SPEC_S04.md section 6 on the 12-line timeline, plus
* the lines file is exactly n = 1,3,4,5,6,7,8,9,10,13,14,15 and each entry equals the original `lines_S04.json` entry (ar, en, beat), except an `asRecorded` entry (only line 5 may be one): there `packAr` / `packEn` / beat must equal the original pack entry and `ar` / `en` hold what Dr. Awad actually said; `timeline.removedLines = [2,11,12]`; no `b4b` beat; 12 lines / 12 clips in the timeline; adjacency between consecutive present lines;
* **removed content absent**: in the rendered text at every 0.1 s sample (regexes for the Canadian-guidelines tag, the timing claim, month labels, `months` / `before Ramadan`), in `scenes_s04.js`, in the timeline JSON and in the manifest (needles: the full line-2 sentence, `الإرشادات الكندية`, `3 شهور`, `بشهر`, `لتلات`, `1 to 3 months`, `months before Ramadan`); manifest keys `hookSrc hook3 hook1 hookText` gone; `SC.b4b` not defined;
* **numbers on screen** limited to 1, 2, 123, 911, 2019, 2021;
* **emergency text only in b5 and the end card** (nothing with `123` / `911` / `الإسعاف` in any other beat; exact string opaque in b5 at 50 % / 80 % and in the end card).
Result: **9396 checks passed, 0 failed** on the real-clip timeline (44.600 s, scratch analysis run, `build_s04.sh ... --stop-after 4`); on the dry-run timeline 9242-9243 passed and 1-2 failed, every failure being the determinism flake below (tolerated by the wrapper after `check_determinism.js` reported 0/255).
Known flake: section 9 (byte-exact determinism) differs by 1/255 on a blurred card shadow in roughly one run in three; `build_s04.sh` tolerates exactly that failure after `check_determinism.js` (max 2/255) and stops on anything else.
`verify_alpha_s04.py` on the rendered frames: caption band alpha 0, face zone alpha 0, card interior opaque at panel -> panel cuts (incl. the new b4a -> b5 cut), settled full-mode frames opaque.

## 7. Known limitations, pack inconsistencies and risks

Depends on the real audio: all durations (re-run by `build_s04.sh`), sub-line event fractions (section 3), the `--hook-card` length (1.5 s default; the presenter panel before beat 2 is only about 0.27 s at the dry-run line-1 length).

Of SPEC_S04.md section 7 still valid: 1 (AI tag wording: pack says AI voice, the v3c tag says Dr. Awad's own voice), 2 (source row repeated in b3 / b4a), 3, 5, 8, 9, 10, 11, 12. Changed:
* 4: the pack's "question card + calendar beside him after 1.5 s" is reduced to the neutral marker + the question in the band.
* 6 (time-sensitive claim): **no longer applies to the video** - the "1 to 3 months before Ramadan" window is not stated any more, so nothing in the video expires on 2027-01-08. The pack item itself (YouTube description / claims[]) may still carry it: check before posting.
* 7 (digit-by-digit numbers): **moot** - the numbers are not spoken.
New:
* **The emergency numbers are only on screen (beat 5 for about 7 s, the end card for about 4 s).** Nobody listening without looking, and no caption / SRT, gets them. That is the decision taken; the burned captions and both SRT files do not contain them by design (they must not mention numbers that are not spoken).
* **Lost antecedent (needs a human read).** Line 2 was the only place that introduced "the assessment" and "the (Canadian) guidelines". Spoken lines that now refer to them without an introduction: line 4 `التقييم شخصي` ("the assessment is personal"), line 5 `الإرشادات دي للبالغين ...` ("these guidelines are for adults ...", as recorded), line 10 `الإرشادات بتنصح ...` ("the guidelines advise ..."), line 14 `إمتى أعمل التقييم` ("when should I be assessed"). On screen the only trace is `المصدر: Diabetes Canada` (b2 / b3 / b4a) and the sources print on the end card. Nothing was changed (lines 5 and 10 are now recorded, so the wording can only change by another recording); Dr. Awad should decide whether the first mention of the guidelines needs a few words, e.g. in line 3 / 4.
* **Line 5 as recorded differs from the pack** (`الإرشادات دي للبالغين بسكر من النوع الأول أو التاني.` vs pack `والإرشادات دي للبالغين بسكر نوع واحد أو اتنين.`): the captions / SRT follow the recording; the on-screen bullet `للبالغين بسكر نوع 1 أو 2` (pack wording, digits) is unchanged and consistent in meaning. A local Whisper-large pass over the new clips (not by ear) reads clip05 as exactly the as-recorded wording; it reads clip10 as `الارشادات بتنصح انك تفطر وتطفو مساعدة طبية` (`وتطفو` is probably `وتطلب` misheard, and the final `فورًا` is not transcribed), so the line-10 caption text (pack text) is unconfirmed and needs one listen.
* **Room-noise floor of the new clips 5 / 10 is 10-15 dB lower than the others** (see `finish/README.md`, optional `--floor-match`).
* `ماتغيّرش دواك لوحدك` etc. as before.
