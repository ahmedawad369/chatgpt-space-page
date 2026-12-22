#!/usr/bin/env bash
# build_s04.sh - ONE command from the 12 HeyGen clips to the finished S04 Short (local only: no HeyGen / vidIQ / Buffer / upload, no spending).
#
#   ./build_s04.sh CLIPS_LIST --out OUT_DIR [--speed 1.1] [--tail 1.5] [--dryrun] [options]
#
#   THE 12-LINE VERSION: the video speaks pack lines n = 1,3,4,5,6,7,8,9,10,13,14,15 (lines 2, 11 and 12 are removed; their HeyGen clips must NOT be used).
#   CLIPS_LIST   text file, one clip path per line, 12 lines, in lines_S04_final.json order (n = 1,3,4,5,6,7,8,9,10,13,14,15); blank lines and '#' lines are ignored
#                (clips_real.list = clip01 clip03 clip04 clip05 clip06 clip07 clip08 clip09 clip10 clip13 clip14 clip15 .mp4 in /home/user/shorts/s04/clips/;
#                 clip05 and clip10 are the RE-RECORDED lines and must be added there first; clips_dryrun.list = the dry-run fixtures)
#
# Steps (every step logs to OUT/logs/NN_*.log; the script stops at the first failure):
#   0  check the list (12 files exist, STAND-IN guard)
#   1  retime the clips 1.1x (ONLY with --speed 1.1; pilot recipe: setpts=PTS/1.1, -r 27.5, atempo=1.1, i.e. the clips_v6 treatment)
#   2  probe: finish_s04.py --analyze-only  -> trimmed per-line durations (whole frames at 30 fps) + face tracking   (OUT/durations.json)
#   3  plan_timeline_s04.py --lines lines_S04_final.json --durations durations.json --tail T  (anim_v2 planner: absent lines 2/11/12 -> no b4b beat)   (OUT/timeline_s04.json)
#   4  verify_s04.js (DOM checks of the overlay on that timeline; must report 0 failed)
#   5  render.js  (RGBA PNG frames)         6  verify_alpha_s04.py (pixel checks: caption band, face zone, opaque cutaways)
#   7  build_overlay.sh -> ProRes 4444 overlay.mov (+ preview over grey)
#   8  finish_s04.py: trim + framing + look + overlay + burned Arabic captions + audio (loudnorm -14 LUFS / TP -1.5) + 1.5 s end-card tail
#                     + Arabic and English .srt sidecars (12 lines; NO emergency numbers: they are not spoken, they are on-screen text only)
#   9  checks_s04.py (duration, frame count, loudness, true peak, A/V sync, SRT, caption/overlay band)               (OUT/checks.json)
#  10  frame_sheet_s04.py (contact sheets + caption-band crops to LOOK at)                                          (OUT/sheets/*.png)
#  11  real builds only (not --dryrun) and only when every check passed: OUT/deliver/ with the mp4 + both .srt
#
# Options:
#   --out DIR         output folder (required)
#   --name NAME       file stem (default s04-diabetes-ramadan)
#   --speed 1.0|1.1   retime the clips (default 1.0 = none).  1.1 reproduces the pilot's "_faster-1.1x" delivery
#   --tail SEC        end-card hold after line 15 (default 1.5; pack asks ~2 s of silence after line 15)
#   --hook-card SEC   length of the full-frame opening question card (default 1.5; clamped to line 1 length - 0.25 s; the presenter panel takes over after it)
#   --lines FILE      lines file (default lines_S04_final.json = the 12 spoken lines)
#   --dryrun          allow STAND-IN clips (file name contains STANDIN or lives in a standin/ folder): red banner burned in, output named DRYRUN_NOT_FOR_PUBLICATION_*, no deliver/ folder
#   --phrases FILE    caption phrase split (default phrases_s04.json)      --burn-lang ar|en  (default ar)
#   --jobs N          finish.py worker processes (default nproc)            --workers N  render.js browsers (default 4)
#   --reuse           reuse OUT/work_*/base.mkv + audio.wav (iterate on captions / overlay / encode only; the clips must not have changed)
#   --skip-overlay    reuse OUT/overlay/overlay.mov + OUT/timeline_s04.json from an earlier run (the durations must not have changed)
#   --stop-after N    stop after step N (2 probe, 3 plan, 4 verify, 5 render, 6 pixel checks, 7 overlay built) - for debugging; analysis only, nothing is delivered
#   --keep-work       keep the lossless base.mkv / retimed clips / PNG frames (big)
#   --floor-match     opt-in audio: add noise under clips whose room-noise floor is >4 dB below the median of all clips (the re-recorded lines 5 / 10 are ~10-15 dB
#                     quieter than the other clips, so without it the background hiss drops out for those lines); speech untouched. Measured, never auditioned.
#   --                everything after is passed to finish_s04.py unchanged (e.g. -- --caption-fs 56)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PDY="$(grep -oP 'panelDy:\s*\K[0-9]+' /home/user/shorts/s04/anim_v3/scenes_s04.js | head -1)"; PDY="${PDY:-0}"; AIBFLAG=""; grep -q "aiTagBottom: true" /home/user/shorts/s04/anim_v3/scenes_s04.js && AIBFLAG="--ai-bottom"   # v3: card shift (px) = lower-third layout; 0 = the old centre layout
ANIM=/home/user/shorts/s04/anim_v3          # working copy of anim/ for the 12-line version (anim/ itself is the untouched 15-line version)
LINES="$HERE/lines_S04_final.json"
NLINES=12

LIST="" OUT="" NAME="s04-diabetes-ramadan" SPEED="1.0" TAIL="1.5" HOOKCARD="1.5" DRYRUN=0 PHRASES="$HERE/phrases_s04.json" BURN="ar"
JOBS="$(nproc)" WORKERS=4 REUSE=0 SKIPOV=0 KEEP=0 STOP=99 FLOORMATCH=0 EXTRA=()
while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="$2"; shift 2;;
    --name) NAME="$2"; shift 2;;
    --speed) SPEED="$2"; shift 2;;
    --tail) TAIL="$2"; shift 2;;
    --hook-card) HOOKCARD="$2"; shift 2;;
    --lines) LINES="$2"; shift 2;;
    --dryrun) DRYRUN=1; shift;;
    --phrases) PHRASES="$2"; shift 2;;
    --burn-lang) BURN="$2"; shift 2;;
    --jobs) JOBS="$2"; shift 2;;
    --workers) WORKERS="$2"; shift 2;;
    --reuse) REUSE=1; shift;;
    --skip-overlay) SKIPOV=1; shift;;
    --keep-work) KEEP=1; shift;;
    --floor-match) FLOORMATCH=1; shift;;
    --stop-after) STOP="$2"; shift 2;;
    --) shift; EXTRA=("$@"); break;;
    -h|--help) sed -n 2,40p "${BASH_SOURCE[0]}"; exit 0;;
    -*) echo "unknown option $1" >&2; exit 2;;
    *) [ -z "$LIST" ] && LIST="$1" || { echo "unexpected argument $1" >&2; exit 2; }; shift;;
  esac
done
[ -n "$LIST" ] && [ -f "$LIST" ] || { echo "usage: build_s04.sh CLIPS_LIST --out OUT_DIR [--speed 1.1] [--dryrun]   (see the header of this script)" >&2; exit 2; }
[ -n "$OUT" ] || { echo "--out OUT_DIR is required" >&2; exit 2; }
case "$SPEED" in 1.0|1|1.1) ;; *) echo "--speed must be 1.0 or 1.1 (the phrase spans are scaled by 1/speed; other values were not tested)" >&2; exit 2;; esac
mkdir -p "$OUT/logs"; OUT="$(cd "$OUT" && pwd)"
LOG="$OUT/logs"
T0=$(date +%s)
step() { echo; echo "=== [$(( $(date +%s) - T0 )) s] $*"; }
fail() { echo "BUILD STOPPED: $*" >&2; exit 1; }

# ------------------------------------------------------------------ 0. the list
step "0. clips list $LIST"
mapfile -t CLIPS < <(grep -v '^[[:space:]]*\(#\|$\)' "$LIST" | sed 's/[[:space:]]*$//')
mapfile -t LNUM < <(python3 -c "import json,sys; print(*[l['n'] for l in json.load(open(sys.argv[1],encoding='utf-8'))],sep=chr(10))" "$LINES")
NLINES="${#LNUM[@]}"
[ "${#CLIPS[@]}" -eq "$NLINES" ] || fail "the list holds ${#CLIPS[@]} paths, $NLINES are needed (one per line of $(basename "$LINES"): n = ${LNUM[*]})"
MISSING=0; STANDIN=0
for i in "${!CLIPS[@]}"; do
  n="${LNUM[$i]}"; p="${CLIPS[$i]}"
  if [ ! -f "$p" ]; then echo "  line $n: MISSING  $p"; MISSING=$((MISSING+1)); continue; fi
  case "$p" in *STANDIN*|*/standin/*) STANDIN=$((STANDIN+1)); echo "  line $n: STAND-IN  $p";; *) echo "  line $n: ok  $p  ($(ffprobe -v error -show_entries format=duration -of csv=p=0 "$p" | cut -c1-5) s)";; esac
done
[ "$MISSING" -eq 0 ] || fail "$MISSING clip(s) missing - for the real build the clips of the lines Dr. Awad re-records (5 and 10) must exist first (put them in /home/user/shorts/s04/clips/ as clip05.mp4 / clip10.mp4)"
if [ "$STANDIN" -gt 0 ] && [ "$DRYRUN" -eq 0 ]; then fail "$STANDIN STAND-IN clip(s) in the list: stand-ins are test fixtures and can only be used with --dryrun"; fi
WM=""
if [ "$DRYRUN" -eq 1 ]; then NAME="DRYRUN_NOT_FOR_PUBLICATION_$NAME"; WM="STAND-IN TEST BUILD - NOT FOR PUBLICATION"; echo "  DRY RUN: output prefix $NAME, banner '$WM'"; fi
[ "$SPEED" = "1" ] && SPEED="1.0"
[ "$SPEED" = "1.0" ] || NAME="${NAME}_faster-${SPEED}x"
cp "$LIST" "$OUT/clips.list"

# ------------------------------------------------------------------ 1. retime (optional)
USE=("${CLIPS[@]}")
if [ "$SPEED" != "1.0" ]; then
  step "1. retime x$SPEED  (setpts=PTS/$SPEED, -r 27.5, atempo=$SPEED)"
  [ "$SPEED" = "1.1" ] || fail "only 1.1 is wired (-r 27.5)"
  mkdir -p "$OUT/work_clips"; USE=()
  for i in "${!CLIPS[@]}"; do
    n=$(printf '%02d' "${LNUM[$i]}"); o="$OUT/work_clips/clip${n}_x1.1.mp4"
    if [ ! -s "$o" ] || [ "$o" -ot "${CLIPS[$i]}" ]; then
      ffmpeg -v error -y -i "${CLIPS[$i]}" -filter_complex "[0:v]setpts=PTS/1.1[v];[0:a]atempo=1.1[a]" -map "[v]" -map "[a]" -r 27.5 \
        -c:v libx264 -crf 12 -preset medium -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
        -c:a aac -b:a 256k -ar 48000 "$o" >"$LOG/01_retime_$n.log" 2>&1 || fail "retime of ${CLIPS[$i]} failed (see $LOG/01_retime_$n.log)"
    fi
    USE+=("$o")
  done
  echo "  $NLINES retimed clips in $OUT/work_clips"
else
  step "1. no retime (--speed 1.0)"
fi
CLIPARG="$(IFS=,; echo "${USE[*]}")"

FIN=(python3 "$HERE/finish_s04.py" --clips "$CLIPARG" --lines "$LINES" --phrases "$PHRASES" --burn-lang "$BURN" --speed "$SPEED"
     --no-burn-clips "" --chin-limit 0.425 --top-min 0.02 --jobs "$JOBS" --out "$OUT/$NAME.mp4")
[ -z "$WM" ] || FIN+=(--watermark "$WM")
[ "$PDY" -eq 0 ] || FIN+=(--timeline "$OUT/timeline_s04.json" --panel-dy "$PDY")
[ "$FLOORMATCH" -eq 0 ] || FIN+=(--floor-match)
[ "${#EXTRA[@]}" -eq 0 ] || FIN+=("${EXTRA[@]}")

# ------------------------------------------------------------------ 2-7. durations -> overlay
if [ "$STOP" -lt 2 ]; then exit 0; fi
if [ "$SKIPOV" -eq 1 ] && [ -s "$OUT/overlay/overlay.mov" ] && [ -s "$OUT/timeline_s04.json" ] && [ -s "$OUT/durations.json" ]; then
  step "2-7. --skip-overlay: reusing durations.json, timeline_s04.json and overlay/overlay.mov"
else
  step "2. probe: trimmed durations + face tracking (finish_s04.py --analyze-only)"
  "${FIN[@]}" --tail "$TAIL" --analyze-only >"$LOG/02_probe.log" 2>&1 || { tail -20 "$LOG/02_probe.log" >&2; fail "probe failed"; }
  grep -E "^clip |durations" "$LOG/02_probe.log" | cut -c1-230
  if [ "$STOP" -le 2 ]; then echo "stopped after step $STOP"; exit 0; fi
  step "3. plan_timeline_s04.py"
  # verify_s04.js insists on a whole number of 30 fps frames and plan_timeline_s04.py rounds all times to 1 ms, so the TOTAL frame count must be a
  # multiple of 3 (0.1 s) and the tail a 3-decimal number: the tail is lengthened by 0-2 frames when needed (1.500 -> 1.500 / 1.533 / 1.567 s) and the
  # exact frame durations (frames/30, not the 4-decimal ones of durations.json) go to the planner.
  python3 - "$OUT" "$TAIL" >"$OUT/tail.txt" <<'PY'
import json, sys
out, tail = sys.argv[1], float(sys.argv[2])
fr = json.load(open(out + "/durations.json"))["frames"]
tf = int(round(tail * 30))
while (sum(fr) + tf) % 3:
    tf += 1
json.dump({"durations": [f / 30.0 for f in fr]}, open(out + "/durations_plan.json", "w"))
print("%.3f" % (round((sum(fr) + tf) / 30.0, 3) - round(sum(fr) / 30.0, 3)))
PY
  TAIL_USED="$(cat "$OUT/tail.txt")"
  echo "  tail $TAIL s -> $TAIL_USED s (total frame count made a multiple of 3 for the overlay planner)"
  python3 "$ANIM/plan_timeline_s04.py" --lines "$LINES" --durations "$OUT/durations_plan.json" --tail "$TAIL_USED" --hook-card "$HOOKCARD" --out "$OUT/timeline_s04.json" | tee "$LOG/03_plan.log"
  if [ "$STOP" -le 3 ]; then echo "stopped after step $STOP"; exit 0; fi
  step "4. verify_s04.js (overlay DOM checks on the real timeline)"
  node "$ANIM/verify_s04.js" --timeline "$OUT/timeline_s04.json" --lines "$LINES" >"$LOG/04_verify_s04.log" 2>&1 || true
  tail -4 "$LOG/04_verify_s04.log"
  if ! grep -Eq ", 0 failed" "$LOG/04_verify_s04.log"; then
    # the only tolerated failure: byte-exact determinism of a screenshot (1 LSB raster differences in a blurred shadow); everything else stops the build
    if [ "$(grep -c 'FAIL:' "$LOG/04_verify_s04.log")" -eq "$(grep -c 'FAIL: seek(.*not deterministic' "$LOG/04_verify_s04.log")" ]; then
      node "$HERE/check_determinism.js" "$OUT/timeline_s04.json" "$ANIM" | tee "$LOG/04b_determinism.log" || fail "overlay is not deterministic beyond 1-2 LSB (see $LOG/04b_determinism.log)"
    else
      fail "verify_s04.js reports failures (see $LOG/04_verify_s04.log)"
    fi
  fi
  if [ "$STOP" -le 4 ]; then echo "stopped after step $STOP"; exit 0; fi
  step "5. render.js ($WORKERS workers)"
  rm -rf "$OUT/frames"
  node "$ANIM/render.js" --timeline "$OUT/timeline_s04.json" --out "$OUT/frames" --workers "$WORKERS" >"$LOG/05_render.log" 2>&1 || { tail -20 "$LOG/05_render.log" >&2; fail "render failed"; }
  tail -3 "$LOG/05_render.log"
  if [ "$STOP" -le 5 ]; then echo "stopped after step $STOP"; exit 0; fi
  step "6. verify_alpha_s04.py (pixel checks)"
  python3 "$ANIM/verify_alpha_s04.py" --frames "$OUT/frames" --timeline "$OUT/timeline_s04.json" --panel-dy "$PDY" $AIBFLAG 2>&1 | tee "$LOG/06_verify_alpha.log" | tail -8
  [ "${PIPESTATUS[0]}" -eq 0 ] || fail "verify_alpha_s04.py failed"
  if [ "$STOP" -le 6 ]; then echo "stopped after step $STOP"; exit 0; fi
  step "7. build_overlay.sh (ProRes 4444 + preview)"
  "$ANIM/build_overlay.sh" "$OUT/frames" "$OUT/overlay" >"$LOG/07_overlay.log" 2>&1 || { tail -20 "$LOG/07_overlay.log" >&2; fail "build_overlay failed"; }
  cat "$LOG/07_overlay.log"
  [ "$KEEP" -eq 1 ] || rm -rf "$OUT/frames"
fi
if [ "$STOP" -le 7 ]; then echo "stopped after step $STOP"; exit 0; fi

# ------------------------------------------------------------------ 8. finish
TAIL_USED="$(cat "$OUT/tail.txt")"
step "8. finish_s04.py (look, framing, overlay, burned $BURN captions, audio, sidecars)"
F2=("${FIN[@]}" --tail "$TAIL_USED" --overlay "$OUT/overlay/overlay.mov" --keep-work)
[ "$REUSE" -eq 0 ] || F2+=(--reuse-work)
"${F2[@]}" >"$LOG/08_finish.log" 2>&1 || { tail -30 "$LOG/08_finish.log" >&2; fail "finish failed (see $LOG/08_finish.log)"; }
grep -E "cue clip|captions:|overlay:|WARNING|loudness|duration|done in" "$LOG/08_finish.log" | cut -c1-200

# ------------------------------------------------------------------ 9. checks
step "9. checks_s04.py"
CHK=0
python3 "$HERE/checks_s04.py" --video "$OUT/$NAME.mp4" --out "$OUT" --timeline "$OUT/timeline_s04.json" --tail "$TAIL_USED" --speed "$SPEED" \
  --overlay "$OUT/overlay/overlay.mov" --work "$OUT/work_$NAME" --lines "$LINES" --panel-dy "$PDY" 2>&1 | tee "$LOG/09_checks.log" || CHK=$?

# ------------------------------------------------------------------ 10. frame sheets
step "10. frame sheets"
python3 "$HERE/frame_sheet_s04.py" --video "$OUT/$NAME.mp4" --out "$OUT/sheets" --timeline "$OUT/timeline_s04.json" --durations "$OUT/durations.json" --panel-dy "$PDY" 2>&1 | tee "$LOG/10_sheets.log" | tail -5

if [ "$KEEP" -eq 0 ]; then rm -rf "$OUT/work_$NAME" "$OUT/work_clips"; fi

# ------------------------------------------------------------------ 11. deliver (real builds only)
if [ "$DRYRUN" -eq 1 ]; then
  step "DRY RUN finished: $OUT/$NAME.mp4 is a TEST FIXTURE (stand-in clips, red banner) - never deliver or publish it"
elif [ "$CHK" -eq 0 ]; then
  mkdir -p "$OUT/deliver"; cp "$OUT/$NAME.mp4" "$OUT/$NAME.ar.srt" "$OUT/$NAME.en.srt" "$OUT/deliver/"
  step "DONE: $OUT/deliver/ (mp4 + ar.srt + en.srt).  Still to do by a person: listen to it, read the frame sheets in $OUT/sheets/, then decide about publishing."
else
  fail "checks reported problems (exit $CHK): no deliver/ folder was made.  See $LOG/09_checks.log"
fi
echo "total $(( $(date +%s) - T0 )) s"
