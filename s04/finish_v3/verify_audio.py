#!/usr/bin/env python3
"""verify_audio.py FINAL.mp4 [durations.json] - click / level check at the hard cuts of the finished file.

For every cut it reports the room-tone level around the join and the largest sample-to-sample step in a
+-25 ms window, compared with the largest step anywhere in the speech (a click would be many times bigger
than the surrounding material).  Also prints integrated loudness / true peak / clipped samples."""
import json, os, re, subprocess, sys
import numpy as np

SR = 48000
f = sys.argv[1]
dj = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(f)), "durations.json")
dur = json.load(open(dj))["durations"]
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T
db = lambda v: 20 * np.log10(v + 1e-12)
step = np.abs(np.diff(x, axis=1)).max(axis=0)
print("samples %d (%.3f s)   clipped(|x|>=1.0): %d   max |x| = %.2f dBFS" % (x.shape[1], x.shape[1] / SR, int((np.abs(x) >= 1.0).sum()), db(np.abs(x).max())))
print("largest sample step anywhere (speech): %.4f" % step.max())
cuts = np.cumsum(dur)[:-1]
worst = 0.0
for i, c in enumerate(cuts):
    a, b = int((c - 0.025) * SR), int((c + 0.025) * SR)
    s = step[a:b].max()
    rms = db(np.sqrt(np.mean(x[:, int((c - 0.05) * SR):int((c + 0.05) * SR)] ** 2)))
    pk = db(np.abs(x[:, a:b]).max())
    worst = max(worst, s)
    print("cut %d at %7.3f s: room-tone rms %6.1f dBFS, peak %6.1f dBFS, max step %.5f  (%.4f of speech max)" % (i + 1, c, rms, pk, s, s / step.max()))
print("verdict: worst step at a cut = %.5f  -> %s" % (worst, "no clicks" if worst < 0.02 else "CHECK: possible click"))
txt = subprocess.run(["ffmpeg", "-nostats", "-i", f, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True).stderr.decode()
tail = txt[txt.rfind("Summary:"):]
print("integrated %s LUFS, true peak %s dBFS, LRA %s LU" % (re.search(r"I:\s+(-?[\d.]+)", tail).group(1), re.search(r"Peak:\s+(-?[\d.]+)", tail).group(1),
                                                         re.search(r"LRA:\s+(-?[\d.]+)", tail).group(1)))
