# avwatch

A local command-line tool that turns audio and video into **evidence a text-and-image reader can use**: numbers, timestamps,
IPA phone read-outs, spectrogram PNGs, contact sheets. Built for checking Arabic-first health Shorts in **Egyptian colloquial Arabic**
(AI avatar, cloned voice), where "does it sound right?" cannot be answered by reading a transcript.

Everything runs locally. No API keys, no uploads. Models are open (Whisper, wav2vec2, YuNet, RapidOCR, optional SyncNet).

```
./avwatch listen FILE  [--expect EXPECTED] [--out DIR]     # audio: loudness, silences, ASR vs script, phones, pronunciation rules
./avwatch watch  VIDEO [--out DIR]                         # video: contact sheet, face/mouth strip, lip-sync proxy, freezes, cuts, OCR
./avwatch all    VIDEO [--expect EXPECTED] [--out DIR]     # both + one combined report.md
./avwatch selftest                                         # re-run the 5 calibration clips; does the tool reproduce the human verdicts?
```

## What this is, and is not

**It measures. It does not hear and it does not see.**

- `listen` reports what a phone recogniser *read* (IPA, with times), how much energy sits in which frequency band at the moment a ج
  or ق is spoken, and where Whisper's transcript differs from your script. Each pronunciation check ends in a verdict:
  - `suspect`: the measurements say "not the expected pronunciation". Go and listen there.
  - `unknown`: the measurements cannot decide (this is the honest answer for most ق checks, see below).
  - `ok`: the measurements agree with the expected pronunciation. **This is not proof**; it means nothing measurable contradicts it.
- `watch` reports how much the mouth region moves, whether that follows the audio loudness, where the picture freezes or cuts, and gives
  you images to look at. The lip-sync number is a **proxy** (mouth-region motion vs speech loudness), not a judgement of lip-sync quality,
  and never pass/fail.
- It cannot judge voice quality, naturalness, emotion, accent as a whole, or whether a clone "sounds like him". It cannot tell you that a
  clip sounds wrong for a reason it has no measurement for (see clip 2 below).
- A clean report is not a guarantee. A flagged report is not a verdict: it is a list of places to open the PNG or listen.

## Install

Needs Linux, `ffmpeg`/`ffprobe` on PATH, Python 3.13 (what the venv uses), ~15 GB free for models, 4 CPU cores, ~6 GB RAM (the optional `--deep` model needs ~4 GB more).

```bash
python3 -m venv venv
venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch torchaudio     # CPU wheels
venv/bin/pip install -r requirements.txt       # frozen from the working venv (torch lines may need the CPU index above)
```

Packages actually used (the rest of `requirements.txt` is what happened to be in the shared venv): `torch`, `transformers`, `faster-whisper`
(+ `ctranslate2`), `librosa`, `scipy`, `numpy`, `soundfile`, `matplotlib`, `opencv-python-headless`, `pillow`, `python-bidi`,
`arabic-reshaper` (Arabic text in PNG titles; added during this build), `rapidocr` + `onnxruntime`, `safetensors`, `python_speech_features`
(SyncNet only).

### Models (download once; each in its own directory under `models/`, treated as untrusted data)

| purpose | where | download |
|---|---|---|
| ASR + word times | `/home/user/shorts/voice/model-large` (faster-whisper large, int8). Override: `AVWATCH_WHISPER_DIR` | already on the box |
| phones (primary) | `models/w2v-xlsr53-espeak` | `huggingface_hub.snapshot_download('facebook/wav2vec2-xlsr-53-espeak-cv-ft', local_dir=...)` |
| face detector | `/home/user/shorts/s04/finish_v3/models/face_detection_yunet_2023mar.onnx`. Override: `AVWATCH_YUNET` | already on the box |
| OCR (aid) | `models/rapidocr` (PP-OCRv5 Arabic rec mobile + det + cls, ONNX) | RapidOCR model files |
| `--deep` glottal-stop model (optional, 2.2 GB) | `models/ma-w2vbert-arabic-phoneme` | `snapshot_download('MostafaMaroof/w2v-bert-2.0-arabic-phoneme-asr', ...)` |
| `--syncnet` (optional) | `models/syncnet_v2/syncnet_v2.model` (sha256 `961e8696...c605442` is checked) | Oxford VGG SyncNet v2 weights |

`cdn-lfs.huggingface.co` was not reachable from the build machine; models came via the normal HF proxy path.
The SyncNet weights are a legacy pickle: on first use avwatch verifies the pinned sha256, unpickles it once, writes
`syncnet_v2.safetensors`, and loads only the safetensors afterwards.

## Examples

```bash
# an audio take against the script (script = one line per line; or recording/SXX/lines_SXX.json; or clone/el/SXX_el.txt)
./avwatch listen /home/user/shorts/clone/el/audio_S02/S02_el_Hefnyz_v1.mp3 --expect /home/user/shorts/clone/el/S02_el.txt
# a finished video: everything
./avwatch all /home/user/shorts/gen/work/S02/out/deliver/s02_clone_v1_x1.1.mp4 --expect /home/user/shorts/clone/el/S02_el.txt
# no script: Whisper's own spelling is used for the rules (a ج that Whisper writes as ق/غ is then invisible to the ج rule)
./avwatch listen take.mp3
# inline script, heavy glottal-stop model, a spectrogram for every checked word
./avwatch listen take.mp3 --text "كل دقيقة بتفرق. ما تسوقش بنفسك." --deep --png-all
# video with a lower-third card at 65-89% of the frame height (S02 template): enables card-state tracking
./avwatch watch video.mp4 --card-region 0.655,0.89 --syncnet
```

Paths with spaces and Arabic characters work. Output goes to `out/<file name>/` unless `--out` is given; avwatch refuses to write into
`clone/`, `gen/`, `deliver/`, `s04/`, `recording/`. User mistakes (missing file, bad format, missing script file, no audio/video stream)
give a one-line `avwatch: error: ...` and exit code 2, never a stack trace.

### Reading `listen` output

`report.md` starts with a summary table (duration, LUFS / true peak, clipping, silences, ASR agreement with the script, number of flags, one row
per rule with its ok/suspect/unknown counts, and **read first**: the number of items that deserve a look before anything else), then a
**Warnings about the input and the transcript** block when there is one (see "Transcript gate" and "IPA in scripts" below), then
**Pronunciation evidence**. Evidence is ordered by triage, not by time: suspects; then every ج / «تسوقش» that is not clearly `ok` and any
`unknown` with a measured deviation (a ق read as a fricative, a ج with no ج-like sound at all); then the uninformative `unknown` ق items;
then `ok`. A short "read first" list sits above the details. Each item with a `mm:ss` time, the numbers, the IPA read in the word window, the signal
verdict, an ASR cue, and a ~900x500 spectrogram PNG: spectrogram 0-8 kHz with the phones the recogniser read on top (green = the
sounds being checked), plus an HF-noise/voicing panel. A PNG is made for **every ج word and every «تسوقش»-type word**, and for anything
suspect or unknown (`--png-all`: every checked word). Then the transcript with the phones per word, and where Whisper differs from the
script. `report.json` has all of it; `asr_words.json` and `phones_cache.npz` are cached next to it.

Time: about 1.8x real time on a fresh 37 s file (Whisper large ~50 s, phones ~12 s, rest ~5 s) on the shared 4-core box; about 15 s when Whisper words are cached. Whisper
words are cached in `cache/asr_<key>.json` and next to the output; for `.../audio_SXX/*.mp3` the sibling `asr_words.json` is reused automatically
when it is newer than the audio and fits its length.

### Transcript gate (Whisper invents text)

Whisper writes text for audio that contains no speech (measured here: a 440 Hz tone became «اشتركوا في القناة», pink noise «اشتركوا في القناة»,
a 0.25 s cut of real speech a subtitle credit). Before any rule runs, `listen` now
- runs the Silero voice-activity detector that ships inside faster-whisper (offline) and drops every transcript word that is less than 30 % inside
  detected speech from the checks (shown with † in the transcript table);
- if no speech is detected at all, runs **no** pronunciation check and prints a `no_speech` warning at the top of the report and on the console;
- skips the checks on audio shorter than 0.5 s (`too_short` warning), warns when Whisper's own word probabilities are low for most words
  (`low_confidence`) and when the transcript contains a phrase Whisper is known to invent (`known_hallucination`, a hint only).
Not tested: speech over music, speech in room noise, non-Arabic speech. The detector can miss quiet or whispered speech (those words would then be
dropped from the checks with a `non_speech_words` warning, never silently).

### IPA in scripts

A script may type a word as `/ɡamʕeˈjja/` (the packs do this for ج words). Each segment is mapped back to the plain Arabic word, first from the
pack's `SXX_el_report.json` (`subs`) next to the script, then from `rules/ipa_words.json` (seeded from all 11 packs and the calibration clips; add
entries for new words). A segment that maps to nothing is **not checked**, and the report says so in a warning at the top (`ipa_unmapped`, with the
segments and lines); a missing pack report gives an `ipa_map` note. Earlier builds dropped such words silently. `--text` accepts IPA the same way.

### Words that cannot be located in the transcript

If the alignment cannot match an expected word (Whisper wrote something else, e.g. «بيجيب» heard as «بإيه»), it is placed by position between its
matched neighbours: paired with the one free Whisper word there, or, if Whisper wrote nothing there, the audio gap between the neighbours is split by
letter count. Such items say **position inferred** and must be confirmed in the PNG. Only a word with no usable gap is still reported as "not located".
Word windows are also trimmed when a measured silence (>= 0.25 s, -45 dB) sits within 0.3 s of the window edge: the short fragment on the far side of
the silence belongs to the neighbouring word (this removed a false ق suspect on S09 «الرقم», where the previous word's final k leaked into the window).

### Reading `watch` output

`contact_sheet.jpg` (one image, ~2036x1711: 24 frames with timestamps and flag colours, a strip of 12 face crops at speech moments, an
audio/mouth-motion timeline), `faces.jpg` (face crops with the normalised mouth crop under each), `frames_big.jpg` (six larger frames for reading
text), `sync.png`, and `report.md`/`report.json`: resolution/fps/codec facts, A/V duration and start-offset mismatch, full-frame freezes
(ffmpeg), **face-region** freezes (an avatar can freeze while a card keeps moving), black frames, cuts (ffmpeg scene filter plus a frame-difference
spike detector for same-avatar seams), the lip-sync proxy, and on-screen text read by RapidOCR (an aid: it misreads small or stylised text).
`--no-ocr` skips OCR; `--syncnet` adds a learned lip-sync score on a 10 s excerpt (~8 s here; on the S02 video: confidence 8.18, offset -80 ms; read the confidence first).
A 37 s 1080x1920 video takes ~35 s; analysis is capped at the first 180 s of longer videos (all frames are held in memory).

Lip-sync proxy: correlation of mouth-region motion with the 100-3500 Hz loudness envelope over lags of +-0.4 s, compared with 300 circularly
shifted copies of the audio (z-score). z >= 5 coupled, 3-5 weak, 2-3 inconclusive, < 2 no coupling. Lag > 0 means the mouth moves after the sound.
**Absolute lag is not reliable** (the scouts saw -200 / 0 / +125 ms on videos that SyncNet scores as matched) and z itself ranged 1.1-8.0 on matched videos, so the proxy only ever raises a `note`, never a warning. `--syncnet` is the better second opinion (read its confidence LSE-C first: matched 5-9, mismatched 0.8-1.3, frozen face 0.1).

## The rules (`rules/egyptian_rules.json`)

| rule | check | what is measured | what the verdicts mean |
|---|---|---|---|
| `jeem_g` | ج -> [g] | phone posteriors P(ɡ) vs P(dʒ) in the word window (+-60 ms), plus a signal check for voiced post-alveolar frication | `ok` [g]-like; `suspect` [dʒ]-like (or phone model unclear but frication present); `unknown` if the two methods disagree |
| `qaf_glottal` | ق in colloquial words -> [ʔ] | velar/uvular stop tokens (q/k/ɡ) inside the word beyond those the spelling explains; closure descriptors | `suspect` if a velar/uvular stop is read; otherwise `unknown`, because **no espeak-based model can confirm [ʔ]**. With `--deep` the second model's `<` (= ʔ) token upgrades it to `ok` |
| `tisuqsh_dont_drive` | «تسوقش» = /ma tisuːʔʃ/ "don't drive" (the homograph of «تسوش» "you don't shop") | same as ق, plus: did Whisper keep the ق in its spelling? | `suspect` if the ق is dropped in the ASR spelling (**ASR-side cue only**) or a velar stop is read |
| `th_to_t_s`, `dh_to_d_z` | ث -> t/s, ذ -> d/z | P(θ) / P(ð) in the word window | **uncalibrated**: never tested on labelled audio |

Add a rule by adding an entry (letters or word list, a `check` type from `jeem` / `qaf` / `homograph` / `interdental`, an `expect`, `skip_words`); new
check types go in `avlib/rules.py` (`CHECKS`).

## Calibration, and what it does and does not show

`./avwatch selftest` reruns the five test clips (copied to `calibration/clips/`; ground truth: a native Egyptian listener said **only 1 and 5
sounded right**) and writes/compares `calibration.json` (thresholds, per-clip numbers, ج separation, caveats). Rule: a clip passes when no `suspect` flag is raised.

```
clip                      human       tool      suspect unknown  ok  reproduces?
1_line1_raw_Hefnyz.mp3    right       passes          0       3   0  YES
2_line1_raw_Hefny.mp3     not chosen  passes          0       3   0  NO
3_line1_IPA_Hefnyz.mp3    not chosen  flagged         1       2   0  YES   (ASR dropped the ق of «تسوقش»)
4_line2_raw_Hefnyz.mp3    not chosen  flagged         3       0   1  YES   (جلطة / جمعية / حاجة read [dʒ]: P(dʒ) 0.82-0.85, P(ɡ) <= 0.003)
5_line2_IPA_Hefnyz.mp3    right       passes          0       0   4  YES   (all four ج read [g]: P(ɡ) 0.57 / 0.89 / 0.91 / 0.91)
RESULT: reproduces the human verdict on 4/5 clips
```

`selftest` also (a) feeds clip 5 its IPA-typed script to check that no ج word is dropped on that path, (b) prints the no-measurement baselines
('pass every clip' matches the human on 2/5, 'flag every clip' on 3/5, the tool on 4/5) and (c) states that the agreement is not independent evidence.

**The tool does not reproduce the listener on clip 2, and this build does not try to.** Raising sensitivity until clip 2 is flagged would be fitting
five clips; no threshold was changed after validation. Treat a clean report as "none of these measurements saw a problem", never as "sounds right".
The clip-3 flag depends only on Whisper spelling «تسوش» for «تسوقش» (one clip, an ASR cue); thresholds and word labels were derived from the same clips.
The verdicts were checked to survive delivery-style degradation (loudnorm to -14 LUFS plus AAC 96 kbit/s, added pink noise): clip 4 stays 3 suspect, clip 5
stays 4 ok, clip 1 stays 0 suspect.

Honest reading of that:

- **The ج check is the only well-supported one**: on the 8 ج words in clips 4 and 5 the phone model separates [g] from [dʒ] with no overlap
  (min P(ɡ) among [g] words 0.567, max P(ɡ) among [dʒ] words 0.003). But the labels of those 8 words are inferred from the clip-level verdict and the
  model's own reading (circular), and the thresholds were fitted on the same words. The weakest [g] word (clip 5 «جلطة», P(ɡ) 0.57, the first word of the file)
  sits near the 0.5 line; the signal check's frication margin there is 12 ms against a 14 ms limit. Expect borderline cases on other voices.
- **False negatives (misses)**: clip 2 (a different cloned voice, human: not chosen) raises **no** suspect flag. Whatever was wrong with it is not
  something these measurements see. With `--deep`, clip 2's ق are all read as [ʔ] exactly like clip 1, so the reason is not ق/ج. Do not treat a
  clean report as "sounds fine".
- **ق is mostly `unknown` by design.** Without `--deep` nothing can confirm [ʔ]. With `--deep` (second model, 2 s on a 4 s clip): clip 1 and 2: `<`
  (ʔ) found at دقيقة / بتفرق / تسوقش (P 0.84-0.99); clip 3: found at دقيقة / بتفرق but **not** at تسوقش. That single contrast is the entire evidence for the
  «تسوقش» check; it is n = 1 and, without `--deep`, rests only on Whisper's spelling.
- **False positives**: the 3 `suspect` on clip 4 and the 1 on clip 3 are all in clips the listener rejected, so none show as false alarms *here*; but
  5 clips cannot give a false-positive rate. On the 37 s S02 video the tool raised 1 suspect ق flag before a neighbour-attribution fix (a «k» of the
  previous word «كل» attributed to «دقيقة» because Whisper's word edges are off by ~0.15 s); that is the typical failure of the ق check:
  timing errors of the ASR leak neighbouring stops into the window. Full-pack results are in the next section.
- Thresholds are conventions where no labelled data exists (loudness/true-peak > -1 dBTP, silences < -45 dB for >= 0.25 s, freeze runs of 0.4 s). They are not calibrated.
- Word-level timing comes from Whisper and is only good to ~0.1-0.15 s; very short words and fast speech make windows inexact.

## Behaviour on the real packs (no ground truth)

Run on the 11 full-pack ElevenLabs audios (`clone/el/audio_SXX/SXX_el_Hefnyz_v1.mp3`: S02, S03, S05-S10, S12-S14; 473 s in all; script = `SXX_el.txt`; **not
confirmed by ear**, so these numbers show what gets flagged, not whether the flags are right):

| rule | checks | ok | suspect | unknown |
|---|---|---|---|---|
| `jeem_g` | 29 | 23 | 0 | 6 |
| `qaf_glottal` | 66 | 0 | 7 | 59 |
| `tisuqsh_dont_drive` | 1 | 0 | 0 | 1 |
| `th_to_t_s` / `dh_to_d_z` | 6 / 4 | 4 / 4 | 1 / 0 | 1 / 0 |

(Re-run after the validation fixes below; the first build counted 28 / 22 for ج because IPA words of S08 were dropped and S13 «بيجيب» was not located.)

- The 6 `jeem_g` unknowns: S03 «الإجابة», S06 «جتلك» / «جلطة»: the phone model reads neither [g] nor [dʒ] but a uvular fricative `ʁ` (Whisper then writes غ; these look like a
  lenited or reduced ج, worth a listen); S07 «والنتايج» and S10 «بتعالج»: the phone model says [g] but the signal check sees frication (word-final ج); S13 «بيجيب» (0:00.9):
  **no ج-like sound at all** is read in the word (all of ɡ, dʒ, ʒ, uvular fricatives < 0.05; phones `r b i iː b`), so the ج may be swallowed; this word was located by position
  (Whisper wrote «بإيه»), so look at its PNG. No ج was read as [dʒ]. None of these is confirmed by ear.
- The 7 `qaf_glottal` suspects (S05 تقدّم, S06 مقابل, S08 أرقام, S10 بيتقرر, S12 القومي / قرار, S14 أقل) are words where a uvular/velar stop was read at the ق
  (P 0.55-0.96; S09 الرقم is no longer one: the k came from the previous word). Many are formal-register words where a speaker may use [q] on purpose; they are "listen here" flags, not errors. 59 other ق stay `unknown`.
- S13 «إثبات» is read with [θ] (P 0.81): an MSA-style word, so this is a flag to confirm that it was intended.
- Speed with the pack's own `asr_words.json` reused: 19-27 s per 32-53 s file (phone model ~12 s + signal + PNGs). Fresh Whisper adds ~50 s per 40 s of audio.
- Files over 50 s (S05 51 s, S13 53 s) run the phone model in 30 s chunks. On S03 (47.8 s) with the chunk size forced down to 12 s, chunked and single-pass phone posteriors differ by
  0.0003 on average and the ɡ/k stop tokens come out at identical times (one extra `q` token appeared; token-sequence similarity 0.89, the rest being vowel noise).


## What was tried and not used

- Allosaurus (universal phone recogniser): very noisy; its Egyptian (`arz`) inventory has no dʒ at all and it missed جلطة. Not used.
- `lv60-espeak`: separates [g]/[dʒ] as well as xlsr-53 but is slightly noisier and slower; still loadable (`PhoneModel("lv60-espeak")`).
- PySceneDetect: not exercised. The ffmpeg scene score alone missed same-avatar seams (avatar6 test), hence the frame-difference spike detector.
- `whisper-turbo-egy` word timestamps: never tested; the large model's are used.
- Card-state tracking for the S02 template (rows 0.655-0.89) is off by default (false positives on other layouts); use `--card-region`.

## Known limits

See the list at the end of the final build report; short form: tiny ground truth (5 clips, one listener); ق cannot be confirmed without `--deep`;
`--deep` handles audio up to 60 s; clips over 50 s run the phone model in 30 s chunks with 2 s overlap (checked on a forced small chunk size,
not compared on a native 50 s+ file); face tracking assumes one main face; the lip-sync proxy cannot judge sync, only coupling; OCR misreads
small text; memory grows with video length (capped at 180 s analysed); SyncNet runs only on a 10 s excerpt (~8 s measured).

Open after the validation round (not fixed, by design or for lack of data):
- clip 2 is still not reproduced and thresholds were deliberately not retuned (see Calibration);
- the speech gate was tested on a tone, pink noise and a 0.25 s fragment, and on the 11 packs (no word wrongly dropped there); not on music, room noise or
  non-Arabic speech;
- words placed "by position" are inferred windows: a wrong window gives a wrong verdict, hence the PNG note;
- the silence-based window trim only fires next to a >= 0.25 s silence; a leaked neighbour stop inside continuous speech is still possible
  (neighbour attribution by spelling covers some of those);
- IPA words missing from both the pack report and `rules/ipa_words.json` are reported but not checked;
- the protected-folder guard resolves symlinks (tested on a stand-in folder, never end-to-end against the real source folders).

## Layout

```
avwatch, avwatch.py     CLI (wrapper uses venv/bin/python)
avlib/                  common, measures (ffmpeg), asr, expected, phones, signal, rules, listen, watch, combined, calibrate
rules/                  egyptian_rules.json
calibration/clips/      the 5 ground-truth clips;  calibration.json = thresholds + per-clip numbers
scout/                  scout reports and prototypes this tool was built from (reference only)
tests/test_smoke.py     venv/bin/python -m unittest discover -s tests   (AVWATCH_FAST=1 skips model tests)
models/ out/ cache/ venv/   ignored by git
```
