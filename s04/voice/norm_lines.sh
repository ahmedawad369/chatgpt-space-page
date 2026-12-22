#!/bin/bash
# usage: norm_lines.sh NN [NN...]  -> lines_norm/lineNN.wav : linear gain to -23 LUFS, then a gentle limiter at -2 dBFS
cd /home/user/shorts/s04/voice
for n in "$@"; do
  f=lines/line$n.wav
  I=$(ffmpeg -hide_banner -nostats -i $f -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
  G=$(python3 -c "print(round(-23.0-($I),2))")
  ffmpeg -hide_banner -loglevel error -y -i $f -af "volume=${G}dB,alimiter=limit=0.794:attack=2:release=40:level=disabled" -ar 48000 -ac 1 -c:a pcm_s16le lines_norm/line$n.wav
  echo "$n gain ${G} dB"
done
