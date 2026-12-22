#!/usr/bin/env bash
# build_overlay.sh - turn the rendered RGBA PNG frames into
#   out/overlay.mov          ProRes 4444 with a real alpha channel (yuva444p10le) - overlay it on the presenter video
#   out/overlay-preview.mp4  the overlay burned over a mid-grey (or over BG_VIDEO) so a human can watch it
#
# usage: build_overlay.sh [FRAMES_DIR] [OUT_DIR]
#   env: FPS=30  PRORES_BPM=500 (ProRes bits per macroblock; lower = smaller file)  BG_VIDEO=/path/avatar.mp4 (optional; used instead of the grey)  BG_COLOR=0x808080
# overlay it yourself with:
#   ffmpeg -i presenter.mp4 -i out/overlay.mov -filter_complex "[0:v][1:v]overlay=format=auto:shortest=1" ... out.mp4
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMES="${1:-/tmp/claude-0/s/239244097360/scratchpad/anim/frames}"
OUT="${2:-$HERE/../out}"
FPS="${FPS:-30}"
BG_COLOR="${BG_COLOR:-0x808080}"
mkdir -p "$OUT"
N=$(ls "$FRAMES"/f_*.png | wc -l)
[ "$N" -gt 0 ] || { echo "no frames in $FRAMES" >&2; exit 1; }
echo "build_overlay: $N frames @ ${FPS} fps from $FRAMES"

ffmpeg -hide_banner -loglevel error -y -framerate "$FPS" -start_number 0 -i "$FRAMES/f_%05d.png" \
  -vf format=rgba -c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le -bits_per_mb "${PRORES_BPM:-500}" -alpha_bits 8 -vendor apl0 -an "$OUT/overlay.mov"
echo "build_overlay: wrote $OUT/overlay.mov ($(du -h "$OUT/overlay.mov" | cut -f1))"
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt,width,height,r_frame_rate,nb_frames -of default=nw=1 "$OUT/overlay.mov" | sed 's/^/  /'

DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/overlay.mov")
if [ -n "${BG_VIDEO:-}" ]; then
  ffmpeg -hide_banner -loglevel error -y -i "$BG_VIDEO" -i "$OUT/overlay.mov" \
    -filter_complex "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=$FPS,format=yuv420p[bg];[bg][1:v]overlay=format=auto:shortest=1,format=yuv420p[v]" \
    -map "[v]" -an -c:v libx264 -crf 18 -preset medium -movflags +faststart -t "$DUR" "$OUT/overlay-preview.mp4"
else
  ffmpeg -hide_banner -loglevel error -y -f lavfi -i "color=c=$BG_COLOR:s=1080x1920:r=$FPS" -i "$OUT/overlay.mov" \
    -filter_complex "[0:v][1:v]overlay=format=auto:shortest=1,format=yuv420p[v]" \
    -map "[v]" -an -c:v libx264 -crf 18 -preset medium -movflags +faststart -t "$DUR" "$OUT/overlay-preview.mp4"
fi
echo "build_overlay: wrote $OUT/overlay-preview.mp4 ($(du -h "$OUT/overlay-preview.mp4" | cut -f1))"
