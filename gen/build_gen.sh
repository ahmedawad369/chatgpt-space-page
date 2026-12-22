#!/usr/bin/env bash
# build_gen.sh - ONE command from the HeyGen avatar video of a cloned-voice pack (S02..S14) to the finished Short. Local only: no HeyGen / vidIQ / Buffer / upload, no spending.
#
#   ./build_gen.sh PACK --avatar AVATAR.mp4 --out OUT_DIR [--speed 1.1] [--tail 1.5] [--keep-work] [--stop-after N] [--reuse] [--skip-overlay] [-- <finish_s04.py flags>]
#
#   PACK      S02 | S03 | S05 | ... (needs /home/user/shorts/recording/PACK/lines_PACK.json, clone/PACK/lines/meta.json and gen/layouts/layout_PACK.json)
#   AVATAR    the ONE continuous HeyGen avatar video made from the whole-pack cloned-voice audio (clone/PACK/PACK_full.wav)
#
# Steps (each logs to OUT/logs/NN_*.log; stops at the first failure):
#   0  slice the avatar video into per-line clips at the audio cut points (slice_clips.py)
#   1  retime x1.1 (setpts=PTS/1.1, -r 27.5, atempo=1.1: same treatment as S04)
#   2  probe: finish_s04.py --analyze-only -> trimmed per-line durations (whole 30 fps frames) + face tracking
#   3  plan_timeline_gen.py (layout + durations -> timeline_gen.json)
#   4  verify_gen.js (DOM checks: allowed strings only, sizes, safe zone, AI tag always on, credential last 4 s ...)
#   5  render.js (RGBA frames)    6 verify_alpha_s04.py (pixel checks: face zone and caption band empty, card in the lower third)
#   7  build_overlay.sh (ProRes 4444)
#   8  finish_s04.py: framing + look + overlay + audio (loudnorm -14 LUFS, TP -1.5) + end tail, NOTHING burned as captions (Dr. Awad removed the white subtitles),
#      Arabic + English .srt sidecars are still written
#   9  checks_gen.py     10 frame_sheet_s04.py     11 OUT/deliver/ (only when every hard check passed)
set -euo pipefail
GEN=/home/user/shorts/gen; FIN=/home/user/shorts/s04/finish_v3; ANIM=$GEN/anim
PACK="${1:-}"; [ -n "$PACK" ] || { sed -n 2,20p "${BASH_SOURCE[0]}"; exit 2; }; shift
AVATAR="" OUT="" SPEED="1.1" TAIL="1.5" KEEP=0 STOP=99 REUSE=0 SKIPOV=0 EXTRA=() JOBS="$(nproc)" WORKERS=4 PDY=420
while [ $# -gt 0 ]; do
  case "$1" in
    --avatar) AVATAR="$2"; shift 2;;
    --out) OUT="$2"; shift 2;;
    --speed) SPEED="$2"; shift 2;;
    --tail) TAIL="$2"; shift 2;;
    --keep-work) KEEP=1; shift;;
    --stop-after) STOP="$2"; shift 2;;
    --reuse) REUSE=1; shift;;
    --skip-overlay) SKIPOV=1; shift;;
    --jobs) JOBS="$2"; shift 2;;
    --workers) WORKERS="$2"; shift 2;;
    --) shift; EXTRA=("$@"); break;;
    *) echo "unknown option $1" >&2; exit 2;;
  esac
done
[ -f "$AVATAR" ] || { echo "--avatar FILE required" >&2; exit 2; }
[ -n "$OUT" ] || { echo "--out DIR required" >&2; exit 2; }
LINES="/home/user/shorts/recording/$PACK/lines_$PACK.json"; LAYOUT="$GEN/layouts/layout_$PACK.json"
[ -f "$LINES" ] && [ -f "$LAYOUT" ] || { echo "missing $LINES or $LAYOUT" >&2; exit 2; }
mkdir -p "$OUT/logs"; OUT="$(cd "$OUT" && pwd)"; LOG="$OUT/logs"
T0=$(date +%s); step() { echo; echo "=== [$(( $(date +%s) - T0 )) s] $*"; }; fail() { echo "BUILD STOPPED: $*" >&2; exit 1; }
NAME="$(echo "$PACK" | tr 'A-Z' 'a-z')_clone_v1"; [ "$SPEED" = "1.0" ] || NAME="${NAME}_x${SPEED}"
NL=$(python3 -c "import json,sys;print(len(json.load(open(sys.argv[1],encoding='utf-8'))))" "$LINES")

step "0. slice the avatar video into $NL per-line clips"
if [ "$SKIPOV" -eq 1 ] && [ -s "$OUT/clips/clips.list" ]; then echo "  reusing $OUT/clips"; else python3 "$GEN/slice_clips.py" "$PACK" "$AVATAR" "$OUT/clips" >"$LOG/00_slice.log" 2>&1 || { tail "$LOG/00_slice.log" >&2; fail "slice failed"; }; fi
mapfile -t CLIPS < "$OUT/clips/clips.list"; [ "${#CLIPS[@]}" -eq "$NL" ] || fail "${#CLIPS[@]} clips, $NL lines"
mapfile -t LNUM < <(python3 -c "import json,sys; print(*[l['n'] for l in json.load(open(sys.argv[1],encoding='utf-8'))],sep=chr(10))" "$LINES")

USE=("${CLIPS[@]}")
if [ "$SPEED" != "1.0" ]; then
  step "1. retime x$SPEED"
  [ "$SPEED" = "1.1" ] || fail "only 1.1 is wired"
  mkdir -p "$OUT/work_clips"; USE=()
  for i in "${!CLIPS[@]}"; do
    n=$(printf '%02d' "${LNUM[$i]}"); o="$OUT/work_clips/clip${n}_x1.1.mp4"
    if [ ! -s "$o" ] || [ "$o" -ot "${CLIPS[$i]}" ]; then
      ffmpeg -v error -y -i "${CLIPS[$i]}" -filter_complex "[0:v]setpts=PTS/1.1[v];[0:a]atempo=1.1[a]" -map "[v]" -map "[a]" -r 27.5 \
        -c:v libx264 -crf 12 -preset medium -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
        -c:a aac -b:a 256k -ar 48000 "$o" >"$LOG/01_retime_$n.log" 2>&1 || fail "retime failed ($LOG/01_retime_$n.log)"
    fi
    USE+=("$o")
  done
fi
CLIPARG="$(IFS=,; echo "${USE[*]}")"
FINARGS=(python3 "$FIN/finish_s04.py" --clips "$CLIPARG" --lines "$LINES" --phrases /nonexistent --speed "$SPEED" --no-burn-clips "" --no-burn-all
         --chin-limit 0.425 --top-min 0.02 --jobs "$JOBS" --out "$OUT/$NAME.mp4")
[ "${#EXTRA[@]}" -eq 0 ] || FINARGS+=("${EXTRA[@]}")

if [ "$SKIPOV" -eq 1 ] && [ -s "$OUT/overlay/overlay.mov" ] && [ -s "$OUT/timeline_gen.json" ] && [ -s "$OUT/durations.json" ]; then
  step "2-7. --skip-overlay: reusing durations.json, timeline_gen.json, overlay.mov"
else
  step "2. probe (finish_s04.py --analyze-only)"
  "${FINARGS[@]}" --tail "$TAIL" --analyze-only >"$LOG/02_probe.log" 2>&1 || { tail -20 "$LOG/02_probe.log" >&2; fail "probe failed"; }
  grep -E "^clip |durations" "$LOG/02_probe.log" | cut -c1-200 | head -20
  [ "$STOP" -gt 2 ] || exit 0
  step "3. plan_timeline_gen.py"
  python3 "$GEN/plan_timeline_gen.py" --layout "$LAYOUT" --lines "$LINES" --durations "$OUT/durations.json" --tail "$TAIL" --out "$OUT/timeline_gen.json" | tee "$LOG/03_plan.log"
  [ "$STOP" -gt 3 ] || exit 0
  step "4. verify_gen.js"
  node "$ANIM/verify_gen.js" --timeline "$OUT/timeline_gen.json" >"$LOG/04_verify.log" 2>&1 || { tail -15 "$LOG/04_verify.log"; fail "verify_gen.js reports failures (see $LOG/04_verify.log)"; }
  tail -2 "$LOG/04_verify.log"
  [ "$STOP" -gt 4 ] || exit 0
  step "5. render.js ($WORKERS workers)"
  rm -rf "$OUT/frames"
  node "$ANIM/render.js" --timeline "$OUT/timeline_gen.json" --out "$OUT/frames" --workers "$WORKERS" >"$LOG/05_render.log" 2>&1 || { tail -20 "$LOG/05_render.log" >&2; fail "render failed"; }
  tail -2 "$LOG/05_render.log"
  [ "$STOP" -gt 5 ] || exit 0
  step "6. verify_alpha_s04.py"
  python3 "$FIN/../anim_v3/verify_alpha_s04.py" --frames "$OUT/frames" --timeline "$OUT/timeline_gen.json" --panel-dy "$PDY" --ai-bottom --ai-bottom-x 140,940 --allow-y-above-card 1190,1275 2>&1 | tee "$LOG/06_alpha.log" | tail -8
  [ "${PIPESTATUS[0]}" -eq 0 ] || fail "verify_alpha failed"
  [ "$STOP" -gt 6 ] || exit 0
  step "7. build_overlay.sh"
  "$ANIM/build_overlay.sh" "$OUT/frames" "$OUT/overlay" >"$LOG/07_overlay.log" 2>&1 || { tail -20 "$LOG/07_overlay.log" >&2; fail "build_overlay failed"; }
  tail -3 "$LOG/07_overlay.log"
  [ "$KEEP" -eq 1 ] || rm -rf "$OUT/frames"
fi
[ "$STOP" -gt 7 ] || exit 0

step "8. finish_s04.py"
F2=("${FINARGS[@]}" --tail "$TAIL" --overlay "$OUT/overlay/overlay.mov" --keep-work)
[ "$REUSE" -eq 0 ] || F2+=(--reuse-work)
"${F2[@]}" >"$LOG/08_finish.log" 2>&1 || { tail -30 "$LOG/08_finish.log" >&2; fail "finish failed ($LOG/08_finish.log)"; }
grep -E "overlay:|WARNING|loudness|duration|done in" "$LOG/08_finish.log" | cut -c1-200

step "9. checks_gen.py"
CHK=0
python3 "$GEN/checks_gen.py" --video "$OUT/$NAME.mp4" --out "$OUT" --timeline "$OUT/timeline_gen.json" --tail "$TAIL" --speed "$SPEED" \
  --overlay "$OUT/overlay/overlay.mov" --work "$OUT/work_$NAME" --lines "$LINES" --panel-dy "$PDY" 2>&1 | tee "$LOG/09_checks.log" || CHK=$?

step "10. frame sheets"
python3 "$FIN/frame_sheet_s04.py" --video "$OUT/$NAME.mp4" --out "$OUT/sheets" --timeline "$OUT/timeline_gen.json" --durations "$OUT/durations.json" --panel-dy "$PDY" 2>&1 | tee "$LOG/10_sheets.log" | tail -4 || true

[ "$KEEP" -eq 1 ] || rm -rf "$OUT/work_$NAME" "$OUT/work_clips"
if [ "$CHK" -eq 0 ]; then
  mkdir -p "$OUT/deliver"; cp "$OUT/$NAME.mp4" "$OUT/$NAME.ar.srt" "$OUT/$NAME.en.srt" "$OUT/deliver/" 2>/dev/null || true
  step "DONE: $OUT/deliver/.  Still to do by a person: listen, look at $OUT/sheets/, decide about publishing."
else
  fail "checks reported problems (exit $CHK): no deliver/ folder.  See $LOG/09_checks.log"
fi
echo "total $(( $(date +%s) - T0 )) s"
