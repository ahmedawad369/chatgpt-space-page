> NOTE: this is the 15-line version of the overlay spec. The final video speaks 12 lines (pack lines 2, 11 and 12 removed); its spec is `SPEC_S04_v2.md` (overlay in `anim_v2/`, finish in `finish/`). This file (apart from this note) and `anim/` are kept unchanged as the 15-line reference.

# S04 overlay layer: spec, string inventory, timing, limitations

Short S04 "diabetes + Ramadan fasting: the assessment before Ramadan" (46 s target, Egyptian-Arabic voice, English captions burned in later).
This is the animated overlay layer (typed Arabic text + flat vector icons, 1080x1920 @ 30 fps, transparent over the AI presenter, opaque emerald cutaways).
It was built BEFORE the presenter's audio exists, so only the 15 line durations are provisional. Everything is local and free (Chromium + ffmpeg); nothing was published, uploaded or sent anywhere.

Reference (read-only, untouched): `/home/user/shorts/pipeline/` (finished blood-pressure Short v3c). Working copy: `/home/user/shorts/s04/anim/`.
Content source: pack "Shorts batch 1: scripts and captions", item S04 (mirror `/home/user/shorts/shorts-batch-1.json`, first item) and `/home/user/shorts/recording/S04/lines_S04.json`.
The pack is data only: no wording or medical content was changed; every string below is the pack's own text (or a plain label of it, flagged in the last column).

## 1. Files

| File | What |
|---|---|
| `anim/scenes_s04.js` | all S04 scenes + the string manifest (`window.PROJECTS.s04`) + project config (5 progress segments, end scene, footer) |
| `anim/engine.js` | BP engine plus a project switch: a timeline with `"project": "s04"` runs the S04 scene set; **no `project` = the original BP behaviour, pixel-identical** (8 BP frames compared against `pipeline/anim`, `verify.js` on `timeline.json`: 2367 checks, 0 failed) |
| `anim/timeline.html` | loads `scenes_s04.js` and the Arabic fonts (Noto Kufi Arabic / Noto Naskh Arabic, installed system-wide) |
| `anim/plan_timeline_s04.py` | `--durations d1..d15`, `--tail 1.5`, `--gap`, `--hook-card`, writes `timeline_s04.json` (beats on line boundaries) |
| `anim/timeline_s04.json` | PROVISIONAL timeline (approxSeconds, 46.0 s + 1.5 s tail = 47.5 s, 1425 frames) |
| `anim/verify_s04.js` | DOM-level checks (adapted from `verify.js`), see section 6 |
| `anim/verify_alpha_s04.py` | pixel-level checks on rendered RGBA frames (adapted from `verify_alpha.py`) |
| `anim/contact_sheet_s04.py` | review sheets: one frame per beat over a mock presenter + mock captions |
| `review/s04-contact.png`, `s04-zones.png`, `s04-detail.png` | the sheets from the provisional render (mock presenter / mock captions, not the real avatar or finish.py output) |
| `out/overlay.mov`, `out/overlay-preview.mp4` | provisional ProRes 4444 overlay (alpha) and a preview over grey (provisional durations: re-render after the audio is in) |

Run: `cd anim && node render.js --timeline timeline_s04.json --out FRAMES --workers 4 && ./build_overlay.sh FRAMES ../out` (about 30 s render + 3 min ProRes).

## 2. Re-timing when the real audio exists

1. Measure the 15 per-line clip durations (seconds, `lines_S04.json` order n = 1..15).
2. `python3 plan_timeline_s04.py --durations d1,d2,...,d15 --tail 1.5 --out timeline_s04.json` (or `--durations durations.json`). Defaults: `--gap 0` (hard cuts like BP), `--hook-card 1.5` (clamped to line 1 minus 0.25 s).
3. `node verify_s04.js` (must end with `0 failed`), render, `python3 verify_alpha_s04.py --frames FRAMES`, `build_overlay.sh`.

Nothing else changes: scenes place events as "line n, fraction f of that line" (`evt(env, n, f)`), so beat boundaries are the exact line boundaries and sub-line events scale with the real line lengths.
Tested with two alternative duration sets (one with line 1 = 1.4 s): `verify_s04.js` 0 failed for both.

## 3. Beat -> line mapping (pack beat -> engine beat), provisional timing

The pack has 5 beats; two are split into two engine beats so the graphics follow the speech. Every beat boundary is a line boundary (except hookq -> hook, see below).

| Engine beat | Mode | Pack beat | Lines (n) | Provisional start-end (s) | On screen |
|---|---|---|---|---|---|
| hookq | full | 1 | 1 | 0.00-1.50 | typed question card + calendar timeline, drawn from frame 0 (graphic-first, no avatar) |
| hook | panel | 1 | 1-2 | 1.50-6.00 | presenter + card with the calendar timeline, source tag, typed hook text in the band |
| b2 | panel | 2 | 3-5 | 6.00-17.00 | three typed lines + source row; footer starts |
| b3 | panel | 3 | 6-7 | 17.00-23.00 | goal line + pill-box / meal-plate / glucose-meter icons |
| b4a | panel | 4 | 8-10 | 23.00-30.50 | two trigger boxes -> `تفطر + مساعدة طبية فورا` |
| b4b | full | 4 | 11-12 | 30.50-37.00 | emergency card (typed while the numbers are spoken) |
| b5 | panel | 5 | 13-14 | 37.00-43.10 | `ماتغيّرش دواك لوحدك` + question card + static emergency line |
| end | full | 5 | 15 + tail | 43.10-47.50 | recap, credential (last 4 s), emergency line, sources, footer, AI pill |

hookq -> hook happens at the hook-card time (1.5 s, the pack's "avatar enters at about 1.5 s"), inside line 1 (0-2.0 s): the real line-1 length decides whether 1.5 s is still right.
`footerFrom` = start of b2 (6.00 s). `credentialFrom` = 43.50 s (last 4 s of the video, never before 0.15 s into the end beat).

Provisional line boundaries (approxSeconds): 0 / 2.0 / 6.0 / 10.0 / 13.6 / 17.0 / 19.7 / 23.0 / 25.4 / 27.5 / 30.5 / 34.1 / 37.0 / 40.0 / 43.1 / 46.0.

### Sub-line events (estimates until word timing exists; every one is "line n @ fraction f")

| Beat | Event | Placed at |
|---|---|---|
| hookq | timeline draws: axis 0-0.45 s, markers 0.3/0.42 s, labels 0.25-0.85 s, bracket 0.6-1.0 s, source chip 0.85 s | beat-local seconds (the card itself is complete at frame 0) |
| hook | typed hook text in the band | L2 @ 0.30 |
| b2 | pill 1 `التقييم شخصي عند دكتورك` / pill 2 / pill 3 | L3 @ 0.50 / L4 @ 0.30 / L5 @ 0.30 (empty dashed slots are drawn from frame 0) |
| b3 | goal line / icon 1 (meds) / icon 2 (meal) / icon 3 (glucose) | L6 @ 0.20 / L7 @ 0.38 / 0.58 / 0.74 |
| b4a | box `هبوط سكر` / box `أعراض ارتفاع السكر` + `أو` + join / arrow / result | L8 @ 0.55 / L9 @ 0.42 / L10 @ 0.02 / L10 @ 0.32 |
| b4b | `الإسعاف:` / `123 (مصر)` / `/ 911 (كندا وأمريكا)` | beat start + 0.3 s / L11 @ 0.45 / L12 @ 0.25 |
| b5 | banner / question card / question 1 | L13 @ 0.08 / L13 @ 0.62 / L14 @ 0.40 |
| end | recap card pop 0.08 s, question 2 typed 0.15 s, emergency pill 0.3 s, sources print 0.4 s (fully visible by ~0.8 s) | beat-local seconds |

## 4. Every on-screen string, with pack source

All text is SVG `<text direction="rtl">` (Arabic lines) or LTR (English lines); Latin / digits inside Arabic lines render left-to-right. The manifest in `scenes_s04.js` (`M`) holds exactly these strings; `verify_s04.js` fails if any other text is ever visible and checks 25 of them verbatim against the pack item.

| # | String (exact) | Where / when | Pack source | Note |
|---|---|---|---|---|
| 1 | `AI-generated presenter` + `Dr. Awad's own voice` | corner tag, 2 lines, panel beats (presenter visible), opaque from frame 0 | coordinator brief (v3c tag) | pack wording differs, see section 7 |
| 2 | `AI-generated presenter, Dr. Awad's own voice` (+ `AI` badge) | one-line pill above the caption band during hookq, b4b, end card | coordinator brief (v3c pill) | cross-faded with the corner tag at mode edges |
| 3 | `عندك سكر وناوي تصوم؟` | hookq: full-frame typed question card | `hook.screen`, `beats[0].onScreen` | only in 0-1.5 s (not kept beside the presenter, see 7) |
| 4 | `الإرشادات الكندية` | plain-text chip above the bracket (hookq + hook) | `hook.screen` "plain-text source tag" | no logo, no brand colours |
| 5 | `3 شهور` / `شهر` / `رمضان` | calendar timeline labels (hookq + hook) | `hook.screen`: "bracket from a typed '3 شهور' label to a typed 'شهر' label before a typed 'رمضان' label" | the only digit in the hook is the `3` of the label |
| 6 | `تقييم قبل رمضان بشهر لتلات شهور` | hook: typed in the card band | `hook.onScreen`, `beats[0].onScreen` | `بشهر لتلات شهور` in gold |
| 7 | `التقييم شخصي عند دكتورك` | b2 pill 1 | `beats[1].onScreen` / `visual` | |
| 8 | `ممكن دكتورك ينصحك تصوم أو لأ` | b2 pill 2 | `beats[1].onScreen` / `visual` | |
| 9 | `للبالغين بسكر نوع 1 أو 2` | b2 pill 3 | `beats[1].onScreen` / `visual` | digits 1 and 2 (type 1 or 2) |
| 10 | `المصدر: Diabetes Canada` | card band source row in b2, b3, b4a | `beats[1].onScreen` / `visual` | pack puts it in beat 2 only; repeated in b3 / b4a, see 7 |
| 11 | `الهدف: تقليل خطر هبوط السكر` | b3 header (`الهدف:` gold) | `beats[2].onScreen` | |
| 12 | `الأدوية` / `الأكل` / `قياس السكر` | b3 icon labels (pill-box, meal-plate, generic glucose-meter; blank screen, no brand, no digits) | `beats[2].onScreen` "الأدوية · الأكل · قياس السكر" | plain labels of the pack's three icons |
| 13 | `هبوط سكر` / `أو` / `أعراض ارتفاع السكر` | b4a two trigger boxes + connector | `beats[3].onScreen`, `visual` ("two typed boxes") | `أو` is the connector word of the pack's "[...] أو [...]" |
| 14 | `تفطر + مساعدة طبية فورا` | b4a result box (arrow from both boxes) | `beats[3].onScreen`, `visual` | no red X, no glucose numbers |
| 15 | `الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)` | b4b emergency card (typed while spoken), b5 band, end card | `beats[3].onScreen`, `visual`, `beats[4].visual` | exact string; digits gold/emphasised; verify checks the exact text in all three places |
| 16 | `ماتغيّرش دواك لوحدك` | b5 banner, end recap | `beats[4].onScreen` | claims[7]: NOT a source quote (general safety precaution) |
| 17 | `اسأل دكتورك:` | b5 + end recap | `beats[4].onScreen` | |
| 18 | `إمتى أعمل التقييم؟` | b5 question card, end recap | `beats[4].onScreen` | |
| 19 | `وعلاجي محتاج يتعدّل ولا لأ؟` | end recap only | `beats[4].onScreen` | b5 panel (lines 13-14) holds question 1 only: question 2 is line 15, which is under the end card |
| 20 | `معلومات عامة للتثقيف، مش بديل لدكتورك` | footer, steady from beat 2 (6.0 s) to the last frame: card band row (panel beats) / pill above the AI pill (cutaways) | `beats[1..4].visual` "Standard footer" | cross-fades with the card shell, never off screen |
| 21 | `د. أحمد عوض، طبيب أسرة (MBBCh, MSc, LMCC, CCFP)` | credential lower third, last 4 s only (end card) | `beats[4].visual` "credentials exactly" | exact string |
| 22 | `Sources: Diabetes Canada, Ramadan and Diabetes;` / `position statement, Can J Diabetes 2019;` / `IDF-DAR Practical Guidelines 2021.` / `Emergency numbers: Government of Canada,` / `Parks Canada, MedlinePlus (NIH).` | end-card small print, 31 px, fully visible ~0.8 s into the end card | `claims[0,1,5,8,9,10].source` (names only; the Alberta page of claims[9] is not named, the pack marks it as carried over from an earlier pass) | derived label of the real sources; no URLs (pack: URLs only in the YouTube description) |

No number other than 1, 2, 3, 123 and 911 appears anywhere; no image, logo or photo (only vector shapes + typed text; the engine's grey noise tile used as film grain is the only `<image>`).

## 5. Layout rules (unchanged from the BP Short unless stated)

- Safe zone x 6-84 %, y 10-76 %. Caption band 66-76 % (finish.py `--caption-y 0.76`: block bottom edge at 76 %) holds no overlay pixel in panel beats. Nothing above 44 % in panel beats except the AI corner tag.
- Panel card x40 y862 w1000 h400 (44.9-65.7 %), label band y1147-1262. Panel stage 844x262, full-mode stage 844x738.
- Mock-caption check (contact sheet): 2-line captions at 72 px occupy y 1284-1459, below the card.
- Text sizes at 390 px width: smallest are the v3c AI tag (29.6 px = 10.7 px) and the credential (30.1 px = 10.9 px); end-card sources 31 px (11.2 px); footer 33 px (11.9 px); body lines 36-58 px.

Geometry changes against the BP engine (all behind the S04 project switch, BP output unchanged):
1. **Arabic fonts and right-to-left layout**: all text uses `direction="rtl"` + `unicode-bidi:isolate`, text blocks are right-aligned / centred on the safe-zone centre x = 486, accent bars sit on the right (RTL start) side. This is the only change that Arabic needed.
2. **Card shell shadow clipped at y = 1266** (`shellClipY`): the BP engine's card drop shadow reaches alpha 59/255 into rows 1267-1281 (the caption band); `verify_alpha.py` flags that for BP too. In S04 it is cut so the band is fully transparent (pixel check: worst alpha in band 0).
3. **Footer** (new, S04 only): row in the card band + pill above the AI pill, complementary cross-fade with the card shell so it is never off screen (`engine.js` passes the shell visibility `shP` to the project footer).
4. **5 progress segments** instead of 7 (one per pack beat; the end card fills them all).
5. **First beat drawn from frame 0** (`instant`), so the graphic-first card is complete in the very first frame.

## 6. Verification (this build)

`node verify_s04.js` -> **6251 checks passed, 0 failed** (default provisional timeline); two alternative duration sets also 0 failed. Checks:
timeline/line mapping (all 15 lines covered, beats on line boundaries, pack beat matches `lines_S04.json`); frame-exact beat boundaries; safe zone, caption band, face zone and 10.5 px @ 390 px for every non-decorative text at 4-6 times per beat; AI tag fully opaque (corner tag in panel beats, pill in cutaways) at every 0.1 s sample incl. frame 0 and the last frame; footer absent before beat 2 and opaque from beat 2 to the end; credential exact string absent before the last 4 s and opaque from +0.5 s to the end; end-card sources >= 30 px and fully visible 0.8 s / 1.0 s into the end card; exact emergency string in b4b / b5 / end; no empty card at panel -> panel cuts; every visible text is a manifest string and every manifest string is shown; 25 manifest strings found verbatim in the pack item; RTL glyph-position check (digit / Latin runs left-to-right, Arabic runs right-to-left, runs in reading order, `direction="rtl"` on every Arabic line); no raster / foreign elements; determinism (same pixels for the same t); console clean. A mutation test (RTL removed, rogue text added) made the verifier fail as expected, so the checks do bite.
`python3 verify_alpha_s04.py` on the rendered frames -> OK (caption band alpha 0, face zone alpha 0, card opaque at panel -> panel cuts, full-mode frames opaque).
Frames were also rendered to PNG and looked at (contact sheets + crops at 1.3, 4, 5.5, 6.1-8.5, 9, 14, 20-22, 28-35, 36, 40, 42, 45.5 s).

## 7. Known limitations, pack inconsistencies and risks

Depends on the real audio:
- the 15 line durations (re-run `plan_timeline_s04.py`); all sub-line event fractions in section 3 are estimates (no word-level timing): re-check the digits reveal in b4b against the spoken `واحد اتنين تلاتة` / `تسعة واحد واحد`, the b3 icons against `الأدوية والأكل وقياس السكر`, and the hook-card switch at 1.5 s against the real line-1 length;
- the line-15 pause (pack: about 2 s of silence after it) vs `--tail 1.5`: the end beat is line 15 + tail, so a longer pause only needs a longer `--tail` (the presenter video must be held for the same time by the finishing stage);
- caption phrases / splits for `finish.py` (the captions come from the pack's `captionEn` cues, `//`-separated); `finish.py` in `pipeline/finish` is BP-specific (`lines.json`, `--no-burn-clips`) and was NOT adapted or run here. The caption-block rule (bottom edge 76 %) is respected by the overlay (band empty).

Pack inconsistencies / risks:
1. **AI tag wording.** The pack's own tag is `مقدّم وصوت بالذكاء الاصطناعي | AI-generated presenter & voice` (Arabic + English, voice AI-generated); the brief says to copy v3c: `AI-generated presenter` / `Dr. Awad's own voice` (voice is the doctor's own). Built as instructed; the two are not the same statement about the voice. Decide before posting; the pack's YouTube description also says the voice is AI-made.
2. **Source on screen only in beat 2.** Beats 3 and 4a (aim, discussion topics, break-the-fast advice) and the emergency card carry claims whose pack source is Diabetes Canada / government pages, but the pack shows a source line only in beat 2. I repeat `المصدر: Diabetes Canada` in the band of b3 and b4a (same string, derived from `claims[2..4]`): this is an addition to the pack's on-screen list; one line (`bandSource` in `scenes_s04.js`) removes it. The emergency numbers' sources (travel.gc.ca, PHAC / Parks Canada, MedlinePlus) are only in the end-card small print.
3. **`ماتغيّرش دواك لوحدك`** is labelled NOT A SOURCE QUOTE in the pack (claims[7]); it is shown as a large banner and in the recap as the pack asks, with no source attached.
4. **Pack layout vs the face-zone rule.** The pack says the question card and the calendar stay "beside him" after 1.5 s; the face-zone rule (nothing above 44 % over the presenter) and the 262 px stage mean only the calendar timeline + typed hook text stay (hook beat); the question card `عندك سكر وناوي تصوم؟` is shown only full-frame in 0-1.5 s. In beat 5 the pack's card holds both questions; the panel holds question 1, the end card (line 15) holds both.
5. **End card covers the presenter for line 15 + tail** (as in BP v3c). The pack imagines the avatar still on screen with the credential lower third "for the last 4 seconds only"; here the credential sits on the end card (still the last 4 s only, exact string). If the presenter should stay visible, the end beat must become a panel beat (card ends at 65.7 %, the credential would not fit above the footer rows).
6. **Time-sensitive claim.** The pack's own open check: Ramadan 2027 ~ 2027-02-08, so the 1-3 month window ends ~ 2027-01-08 (publish before). The system date of this session is 2026-12-18.
7. **Digit-by-digit numbers.** The pack asks to test-render the voice for `123` / `911` (not `مية تلاتة وعشرين`); the on-screen card shows digits only, so a mis-read number would contradict it audibly.
8. **Open QC checks from the pack that need the real avatar frames**: generated text / logos / readable digits on the avatar, the platform AI label in the upload flow, no source URLs on screen (none are shown).
9. **Arabic typography**: Noto Kufi Arabic / Noto Naskh Arabic bounding boxes are taller than the glyphs (the verifier uses the real boxes, so it is conservative); the digits inside the emergency line are enlarged 1.25-1.3x for legibility (same string). `ماتغيّرش` and `يتعدّل` carry shadda as in the pack and render correctly.
10. **Card shadow cut**: the shadow under the card stops 4 px below the card edge (alpha about 28 %): invisible against video, but it is a hard stop if ever viewed on a flat background.
11. Mock presenter / mock captions in the contact sheets are stand-ins; legibility over the real avatar clip (clothes, background) is not yet seen.
12. `out/overlay.mov` is large (ProRes 4444, about 340 MB) and is provisional.
