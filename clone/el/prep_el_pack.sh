#!/usr/bin/env bash
# prep_el_pack.sh PACK  -- switch a pack to the ElevenLabs audio: back up the old HeyGen-voice folder once, put the new full WAV in place,
# reuse the ASR words already computed for the same audio, and cut the per-line windows (cut_pack.py). Local, free.
set -euo pipefail
P="$1"; C=/home/user/shorts/clone; EL=$C/el/audio_$P
[ -s "$EL/${P}_el_Hefnyz_v1.mp3" ] && [ -s "$EL/asr_words.json" ] || { echo "missing mp3 or asr_words for $P" >&2; exit 2; }
mkdir -p $C/old_hgvoice
[ -d "$C/old_hgvoice/$P" ] || cp -a "$C/$P" "$C/old_hgvoice/$P"
ffmpeg -v error -y -i "$EL/${P}_el_Hefnyz_v1.mp3" -ac 1 -ar 44100 -c:a pcm_s16le "$C/$P/${P}_full.wav"
cp "$EL/asr_words.json" "$C/$P/asr_words.json"
rm -f "$C/$P/lines/"*.wav
python3 "$C/cut_pack.py" "$P"
