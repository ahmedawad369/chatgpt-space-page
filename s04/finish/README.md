# S04 finishing stage (diabetes + Ramadan fasting assessment, Arabic-first Short) - 12-LINE VERSION

Local only: ffmpeg + Python + Node/Chromium. No HeyGen, vidIQ, Buffer, Gmail or Drive call, nothing is uploaded or published, nothing costs money.
`/home/user/shorts/pipeline/` (the pilot) is read-only reference and was not touched. `/home/user/shorts/s04/anim/` (the 15-line overlay) and `/home/user/shorts/recording/S04/lines_S04.json` are untouched too.

## What the video is now (design decisions by Dr. Awad, applied here)

* **12 spoken lines**: pack lines **1, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 15**. Removed: **line 2** (`الإرشادات الكندية: تقييم قبل رمضان بشهر لتلات شهور.`), **line 11** and **line 12** (the spoken emergency numbers). The HeyGen clips of lines 11 and 12 (`clip11.mp4`, `clip12.mp4`) exist but are **not used**.
* **No timing claim any more.** "1 to 3 months before Ramadan" is stated nowhere: not spoken, not in a caption, not on screen. The calendar graphic is only a neutral Ramadan marker (calendar page + the word `رمضان`). No `الإرشادات الكندية` tag, no `3 شهور` / `شهر` labels, no typed hook text.
* **Emergency numbers are on-screen text only, never spoken**: the exact string `الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)` stays in the static line of beat 5 and on the end card. The big full-frame emergency card (beat 4b) is gone: beat 4a (lines 8-10) runs straight into beat 5 (lines 13-14). The SRT files do not mention 123 / 911.
* The overlay for this version lives in **`/home/user/shorts/s04/anim_v2/`** (copy of `anim/` with the changes above; `anim/` stays as the 15-line reference). Lines file: `lines_S04_final.json` (12 entries, text identical to `lines_S04.json` **except line 5**, see next point).
* **Line 5 is captioned as Dr. Awad said it in the new recording (clip05), not as the pack wrote it.** Spoken: `الإرشادات دي للبالغين بسكر من النوع الأول أو التاني.` / "These guidelines are for adults with type 1 or type 2 diabetes." (pack: `والإرشادات دي للبالغين بسكر نوع واحد أو اتنين.`). The lines file carries the as-recorded text in `ar` / `en` and the pack text in `packAr` / `packEn` (`asRecorded: true`); `verify_s04.js` accepts a difference to the pack only for line 5 and only when `packAr` / `packEn` equal the original pack entry. Line 10 is unchanged (pack text). On screen, beat 2 still shows the pack's bullet `للبالغين بسكر نوع 1 أو 2` (digits 1 and 2): it says the same thing and is not tied to the old spelled wording.

## The one command (the real clips for lines 5 and 10 now exist)

```
cd /home/user/shorts/s04/finish
./build_s04.sh clips_real.list --out out_final --speed 1.1
```

* `clips_real.list`: 12 paths in `lines_S04_final.json` order: `/home/user/shorts/s04/clips/clip01 clip03 clip04 clip05 clip06 clip07 clip08 clip09 clip10 clip13 clip14 clip15 .mp4`. `clip05.mp4` (5.48 s) and `clip10.mp4` (5.08 s) are the re-recorded lines and are in that folder; the build refuses to start while a listed file is missing.
* `--speed 1.1` reproduces the pilot's `_faster-1.1x` delivery (clips retimed `setpts=PTS/1.1, -r 27.5, atempo=1.1`, exactly the `clips_v6` treatment, *before* the durations are measured, so overlay, captions and SRT follow the faster pace). Without `--speed` the clips are used at 1.0x (the whole video is then about 10 % longer). Which of the two is published is Dr. Awad's call.
* Result: `out_final/deliver/s04-diabetes-ramadan_faster-1.1x.mp4`, `.ar.srt`, `.en.srt` (only if every hard check passed), plus `checks.json`, `durations.json`, `timeline_s04.json`, `sheets/*.png` (look at them), `logs/`.
* Stand-in clips are refused unless `--dryrun` is given (any path containing `STANDIN` or lying in a `standin/` folder). A `--dryrun` build burns a red banner "STAND-IN TEST BUILD - NOT FOR PUBLICATION" at the top of every frame, is named `DRYRUN_NOT_FOR_PUBLICATION_*` and never gets a `deliver/` folder.
* Optional audio flag **`--floor-match`** (not in the command above; see "Known limits"): `./build_s04.sh clips_real.list --out out_final --speed 1.1 --floor-match`.
* The dry run that proved the mechanics: `./build_s04.sh clips_dryrun.list --out out_dryrun --dryrun --speed 1.1 --keep-work` (line 5 = copy of clip 4, line 10 = copy of clip 9, in `standin/`; the other ten lines are the real clips).

Options: `--name`, `--tail 1.5`, `--hook-card 1.5` (length of the full-frame opening question card; clamped to line 1 minus 0.25 s), `--lines FILE`, `--phrases`, `--burn-lang ar|en`, `--jobs`, `--workers`, `--reuse` (reuse `base.mkv`+`audio.wav` of an earlier run, needs `--keep-work` then), `--skip-overlay` (reuse overlay + durations), `--keep-work`, `--floor-match`, `--stop-after N` (2 probe, 3 plan, 4 verify, 5 render, 6 pixel checks, 7 overlay; analysis only, nothing is delivered), `-- <flags for finish_s04.py>` (e.g. `-- --caption-fs 56`). `./build_s04.sh --help` prints the header.

`phrases_s04.json` is already regenerated for the as-recorded line 5 (`python3 make_spans.py`, default `--only`, so lines 5 and 10 have no `spans`): both are timed from the pauses of the new clips, see "Caption timing" below. Line 5 phrases: `الإرشادات دي للبالغين` / `بسكر من النوع الأول أو التاني.` (the second has 6 words, one over the 2-5 guide; it still fits one caption line).

## What the script does (each step logs to `OUT/logs/NN_*.log`, stops at the first failure)

| # | step | tool | output |
|---|---|---|---|
| 0 | list check: 12 files, stand-in guard | bash | `clips.list` |
| 1 | optional 1.1x retime | ffmpeg | `work_clips/` |
| 2 | probe: speech window of every clip (adaptive level VAD), face tracking, per-line frames | `finish_s04.py --analyze-only` | `durations.json` |
| 3 | overlay timeline from the trimmed durations (+ tail, see below); absent lines 2 / 11 / 12 -> no b4b beat | `anim_v2/plan_timeline_s04.py` | `timeline_s04.json` |
| 4 | DOM-level overlay checks (incl. "removed strings are absent"), must end `0 failed` | `anim_v2/verify_s04.js` | log |
| 5 | RGBA frames | `anim_v2/render.js` | `frames/` (deleted afterwards unless `--keep-work`) |
| 6 | pixel checks: caption band empty, face zone empty, cutaways opaque | `anim_v2/verify_alpha_s04.py` | log |
| 7 | ProRes 4444 overlay + preview over grey | `anim_v2/build_overlay.sh` | `overlay/overlay.mov`, `overlay-preview.mp4` |
| 8 | finish: trim, framing, natural-camera look, overlay, burned Arabic captions, audio (loudnorm -14 LUFS, TP -1.5), end-card tail, SRT sidecars | `finish_s04.py` | `NAME.mp4`, `NAME.ar.srt`, `NAME.en.srt` |
| 9 | checks: container, frame count, duration, loudness / true peak, clipping, clicks at the joins, audio placement (cross-correlation with each clip), picture placement (mouth-motion cross-correlation with each clip), SRT (no 123 / 911, text == script), caption band vs overlay, caption coverage (info) | `checks_s04.py` | `checks.json` |
| 10 | frame sheets | `frame_sheet_s04.py` | `sheets/` |
| 11 | real builds only, checks green: `deliver/` | bash | mp4 + 2 srt |

The finish recipe is the pilot's (`finish.py`): `--clips ... --overlay overlay.mov --tail 1.5 --lines lines_S04_final.json --phrases phrases_s04.json --no-burn-clips "" --chin-limit 0.425 --top-min 0.02`, loudnorm two-pass -14 LUFS / TP -1.5, end-card tail with the room tone running on, 1080x1920 30 fps h264 High crf 18 + aac 192k 48 kHz.

## Files

| file | what |
|---|---|
| `build_s04.sh` | the one-command wrapper (above) |
| `finish_s04.py` | copy of the pilot `finish.py` with the S04 changes (list below); the original is unchanged |
| `framing.py`, `look.py`, `measure_face.py`, `models/`, `captions.py`, `verify_audio.py` | unmodified copies of the pilot helpers (`measure_face.py` caches in `face_track.json` here) |
| `lines_S04_final.json` | the 12 spoken lines (copied from `recording/S04/lines_S04.json`; line 5 replaced by the as-recorded wording, pack text kept in `packAr` / `packEn`) |
| `phrases_src.json` | the hand-written caption split of the 12 lines (Arabic + English chunk per phrase, 2-5 words) |
| `make_spans.py` | adds real caption times (`spans`) to it from the recording ASR + the clip audio -> `phrases_s04.json` (+ `phrases_s04_report.json`); default `--only 1,3,4,6,7,8,9,13,14,15` (lines 5 / 10 are re-recorded, the old ASR must not be applied to them) |
| `phrases_s04.json` | what `finish_s04.py` reads (generated; re-run `make_spans.py` after editing `phrases_src.json`) |
| `checks_s04.py`, `frame_sheet_s04.py`, `check_determinism.js` | step 9, step 10, the tolerance test behind step 4 |
| `clips_real.list`, `clips_dryrun.list` | the two clip lists (12 paths each) |
| `standin/` | the two stand-in clips (copies of clips 4 and 9, made before the real clips 5 / 10 existed) and a warning file: TEST FIXTURES ONLY |
| `out_dryrun/` | the dry-run build (stand-ins, banner, not deliverable) |
| `../anim_v2/` | the 12-line overlay engine (`scenes_s04.js`, `plan_timeline_s04.py`, `verify_s04.js`, ...) |
| `../SPEC_S04_v2.md` | spec of the 12-line overlay (beat -> line table, strings, verification, limits); `../SPEC_S04.md` is the 15-line original |

## What differs from the pilot finish.py

1. **Speech detection.** The S04 clips keep the recording's room noise (-42..-48 dB) in their 0.25 s / 0.35 s pads, so the pilot's `silencedetect -45 dB` finds no silence and would trim nothing (12 x 0.6 s of dead air). `finish_s04.py` uses an adaptive level VAD (10 ms RMS, floor = 10th percentile + 6 dB, pauses < 0.12 s closed, the pilot's stray-blip rule kept) and pads of 0.12 s before / 0.15 s after (`--pad-in/--pad-out`; `--vad silencedetect` = pilot behaviour). Checked against the cut points of `voice/lines/meta.json` (start within 0.02 s except line 14, where a 50 ms click at 0.26 s is deliberately left out and speech starts at 0.48 s).
2. **Captions.** Arabic burned in (Noto Sans Arabic Bold, 60 px, libass with HarfBuzz/FriBidi, bottom edge at 76 % so a two-line block stays in the 66-76 % band, x 16-84 %); each phrase of `phrases_s04.json` is one cue, not re-split. English is **not** burned; both `.srt` files are written from the same cue times. An English chunk with `""` continues over the next Arabic phrase. The ASS style uses **Encoding -1** (libass auto-detects the base direction): the pilot's value 1 is treated as left-to-right by libass, which put a final `.` `،` `:` `…` at the wrong end of every Arabic line (found in the first dry run, reproduced on a grey test card, fixed).
3. **Caption timing** per phrase: (a) the `spans` of `phrases_s04.json` where the old recording is used (ASR word times aligned to the pack words, moved onto the real pauses / level valleys of the audio; seconds of the *original* clip, divided by `--speed`), (b) otherwise the phrases are mapped onto the real speech islands of the clip (characters as weights) - this is what lines 5 and 10 get. With the real clips: line 5 has a pause between its two phrases (two islands, phrase boundary at the pause); line 10 is one unbroken island of 4.1 s, so its three phrases are split by character count (approximate, check `sheets/sheet_captions.png`).
4. **Digits.** None: the two spelled emergency numbers were spoken in lines 11 / 12, which are removed. `finish_s04.py` still carries the old `DIGIT_MAP` but it never fires on the 12-line text; `checks_s04.py` fails the build if an SRT contains 123 / 911 / ambulance / a month-timing phrase.
5. **Tail / frame arithmetic.** `verify_s04.js` demands a whole number of frames and the planner rounds to 1 ms, so the total frame count must be a multiple of 3. The wrapper therefore lengthens the tail by 0-2 frames when needed (1.500 -> 1.500 / 1.533 / 1.567 s) and feeds the planner exact `frames/30` durations. The value used is in `OUT/tail.txt`. `finish_s04.py` snaps the tail to whole frames (otherwise the audio ends 16 samples before the last frame and `-shortest` drops that frame: found in the first dry run).
6. `--watermark` for stand-in builds; `--speed`, `--burn-lang`, `--vad`, `--vad-rel` options; clips are paired with the lines file by position and carry the pack's line number (`n`).

## Known limits (see the report that came with this folder)

* Nobody here can hear: loudness / peak / placement / lip-sync are *measured*, not listened to. Listen to the whole file with sound before anything is published.
* **Wording of the re-recorded lines was not heard by a person here.** A local Whisper-large pass over the new clips: clip05 = `الارشادات دي للبالغين بسكر من النوع الاول او التاني` (equals the as-recorded wording); clip10 = `الارشادات بتنصح انك تفطر وتطفو مساعدة طبية` (`وتطفو` probably a mis-hearing of `وتطلب`, final `فورًا` not transcribed). Captions for line 10 use the pack text: listen once to confirm "and" (not "or") and the last word.
* The dry run (`out_dryrun/`) uses stand-ins for lines 5 and 10 that say a different sentence than their caption; it proves mechanics only and is not the deliverable.
* **Room-noise floor.** Clips 5 and 10 were rendered with a much quieter noise floor (10th percentile of the 20 ms level -60 / -57 dB) than the other clips (-44 .. -52 dB). Measured in the final audio the floor under lines 5 / 10 is 10-14 dB lower than under the rest (line 14 is 5 dB lower). `--floor-match` adds noise (spectral shape of the quieter frames of the ten matching clips, 50 ms level changes at the joins) under clips more than 4 dB below the median floor, bringing the spread of the per-line floors from 14.3 dB to 4.9 dB in the harness test; speech is untouched. It was measured, not listened to: without it the hiss drops out under those lines, with it a synthetic noise is added.
* If an existing clip is regenerated, re-run `python3 make_spans.py` (its `spans` belong to the clip audio they were measured on) or delete that line's `spans`.
* The overlay's sub-line events are placed at fixed fractions of a line (SPEC_S04_v2.md section 3); with the real speech some of them come a few tenths of a second before the word.
* `verify_s04.js` section 9 (byte-exact determinism) is flaky by 1/255 on a blurred card shadow in about one run in three; the wrapper tolerates exactly that failure and nothing else (`check_determinism.js`).
