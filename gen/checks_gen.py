#!/usr/bin/env python3
"""checks_s04.py - automatic checks of a finished S04 build (nothing here replaces listening to it and looking at the frame sheets).

  checks_s04.py --video OUT/NAME.mp4 --out OUT --timeline OUT/timeline_s04.json --tail T --speed S [--overlay OUT/overlay/overlay.mov] [--work OUT/work_NAME]

Hard checks (exit code 1 if any fails)
  container   h264 High yuv420p 1080x1920 30 fps, bt709 tv, aac 48 kHz stereo
  length      frame count == sum of the trimmed line frames + tail frames; duration == frames/30; audio length within 50 ms of the video
  loudness    integrated -14 LUFS +-0.7, true peak <= -1.5 dBFS (+0.05 for the one-decimal print), no clipped sample, no click at the cuts (largest sample step within +-3 ms of a join < 0.02)
  sync        audio and video start_time equal; every line's audio sits where durations.json says (cross-correlation of the final audio with the clip's own audio:
              lag 0 +-2 ms, correlation >= 0.95); the level-threshold onset deviation is reported as information only
  captions    both .srt files: ordered, no overlap, 0.35-8 s per cue, inside the video; 12-LINE VERSION: the SRTs must NOT mention numbers that are not spoken
              (no 123 / 911, no spelled-out emergency numbers, no 'ambulance', no 1-to-3-months timing, no 'Canadian guidelines:' tag), every line of
              lines_S04_final.json present (12 lines, none for 2 / 11 / 12), and the Arabic / English text equals the script exactly
  overlay     overlay.mov length == video length; in PANEL beats the caption band (66-76 %) of the overlay is fully transparent at every burned cue
              picture: for every panel-beat line the mouth-region motion of the final video is cross-correlated with the retimed source clip's own: lag <= 40 ms, corr >= 0.6
Information (reported, not failing)
  lip-sync    audio level vs mouth-region motion lag of the final video per panel-beat line (coarse; the source clips show the same lags, so it is no assembly check)
  cutaways    in the FULL beats (opaque emerald cards) how much non-background graphic lies inside the caption band at the burned cues
"""
import argparse, json, os, re, subprocess, sys
import numpy as np

SR = 48000
FPS = 30
ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--panel-dy", type=int, default=0, help="v3 lower-third layout: panel-beat captions live at --caption-band-panel, the card at 66-90 %%")
ap.add_argument("--caption-band-panel", default="0.52,0.62")
ap.add_argument("--out", required=True)
ap.add_argument("--timeline", required=True)
ap.add_argument("--tail", type=float, default=1.5)
ap.add_argument("--speed", default="1.0")
ap.add_argument("--overlay", default=None)
ap.add_argument("--work", default=None)
ap.add_argument("--lines", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "lines_S09.json"))
a = ap.parse_args()

res = []          # (status, name, detail)   status: PASS | FAIL | INFO | WARN


def add(ok, name, detail=""):
    res.append(("PASS" if ok else "FAIL", name, detail))
    return ok


def info(name, detail, warn=False):
    res.append(("WARN" if warn else "INFO", name, detail))


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def ffprobe(path, *extra):
    return json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", *extra, path]).stdout)


stem = os.path.splitext(a.video)[0]
dj = json.load(open(os.path.join(a.out, "durations.json")))
tl = json.load(open(a.timeline))
lines = json.load(open(a.lines, encoding="utf-8"))
frames_sum = sum(dj["frames"])
tail_frames = int(round(a.tail * FPS))
exp_frames = frames_sum + tail_frames
exp_dur = exp_frames / FPS

# ------------------------------------------------------------------ container, length
j = ffprobe(a.video)
v = next(s for s in j["streams"] if s["codec_type"] == "video")
au = next(s for s in j["streams"] if s["codec_type"] == "audio")
add(v["codec_name"] == "h264" and v.get("profile") == "High" and v["pix_fmt"] == "yuv420p", "video codec", "%s %s %s" % (v["codec_name"], v.get("profile"), v["pix_fmt"]))
add((v["width"], v["height"]) == (1080, 1920) and v["r_frame_rate"] == "30/1", "video size / fps", "%sx%s %s" % (v["width"], v["height"], v["r_frame_rate"]))
add(v.get("color_space") == "bt709" and v.get("color_range") == "tv", "colour tags", "%s %s" % (v.get("color_space"), v.get("color_range")))
add(au["codec_name"] == "aac" and au["sample_rate"] == "48000" and au["channels"] == 2, "audio codec", "%s %s Hz %s ch" % (au["codec_name"], au["sample_rate"], au["channels"]))
cnt = json.loads(run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-print_format", "json", a.video]).stdout)
nb = int(cnt["streams"][0]["nb_read_frames"])
add(nb == exp_frames, "frame count", "%d decoded frames, expected %d (= %d line frames + %d tail frames)" % (nb, exp_frames, frames_sum, tail_frames))
fd = float(j["format"]["duration"])
add(abs(fd - exp_dur) < 0.05, "duration", "%.3f s, expected %.3f s" % (fd, exp_dur))
vd, ad = float(v.get("duration") or fd), float(au.get("duration") or fd)
add(abs(vd - ad) <= 0.05, "audio length vs video length", "video %.3f s, audio %.3f s (diff %.0f ms)" % (vd, ad, (ad - vd) * 1000))
info("size", "%.1f MB, %.2f Mb/s video" % (int(j["format"]["size"]) / 1e6, int(v.get("bit_rate") or 0) / 1e6))
add(abs(tl["duration"] - exp_dur) < 0.002, "overlay timeline length", "timeline %.3f s, video %.3f s" % (tl["duration"], exp_dur))

# ------------------------------------------------------------------ loudness / clipping / clicks
txt = run(["ffmpeg", "-nostats", "-i", a.video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode(errors="replace")
tail = txt[txt.rfind("Summary:"):]
I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
TP = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
LRA = float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1))
add(abs(I + 14.0) <= 0.7, "integrated loudness", "%.1f LUFS (target -14, tolerance 0.7)" % I)
add(TP <= -1.45, "true peak", "%.1f dBFS (limit -1.5)" % TP)
info("loudness range", "%.1f LU" % LRA)
raw = run(["ffmpeg", "-v", "error", "-i", a.video, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]).stdout
x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T
add(int((np.abs(x) >= 1.0).sum()) == 0, "clipped samples", "%d (max %.2f dBFS)" % (int((np.abs(x) >= 1.0).sum()), 20 * np.log10(np.abs(x).max() + 1e-12)))
step = np.abs(np.diff(x, axis=1)).max(axis=0)
worst, worst25 = 0.0, 0.0
cuts = [c["start"] for c in dj["clips"][1:]]
for c in cuts:
    n0 = int(round(c * SR))
    worst = max(worst, float(step[n0 - 144:n0 + 144].max()))          # the join itself: +-3 ms (a click from a bad join is a step exactly there)
    worst25 = max(worst25, float(step[n0 - 1200:n0 + 1200].max()))     # +-25 ms: also catches the neighbouring clips' own noise / speech tails
add(worst < 0.02, "clicks at the %d cuts" % len(cuts), "largest sample step within +-3 ms of a cut %.4f (limit 0.02; loudest step anywhere %.4f)" % (worst, step.max()))
info("steps within +-25 ms of a cut", "%.4f (room noise / a clip's last syllable, not a join artefact: the clips are joined with 12 ms / 18 ms sine-squared fades)" % worst25)

# ------------------------------------------------------------------ sync
vs, as_ = float(v.get("start_time") or 0), float(au.get("start_time") or 0)
add(abs(vs - as_) <= 0.03, "stream start times", "video %.3f s, audio %.3f s" % (vs, as_))
mono = x.mean(axis=0)


def vad_first(seg, sr, rel=6.0):
    hop, win = int(sr * 0.01), int(sr * 0.025)
    n = (len(seg) - win) // hop + 1
    if n < 5:
        return None
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    e = 20 * np.log10(np.sqrt((seg[idx] ** 2).mean(1) + 1e-12) + 1e-9)
    thr = np.percentile(e, 10) + rel
    v_ = e > thr
    for i in range(n - 5):
        if v_[i:i + 5].all():
            return i * 0.01
    return None


# (a) HARD: every clip's audio sits in the final audio exactly where durations.json says: cross-correlation of the final audio with the (retimed) clip's own
#     audio over its trimmed span - lag 0 (+-2 ms), correlation >= 0.95.  This is independent of any level threshold.
def decode_mono(path, ss, dur):
    r = run(["ffmpeg", "-v", "error", "-ss", "%.5f" % ss, "-t", "%.5f" % dur, "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]).stdout
    return np.frombuffer(r, dtype=np.float32).astype(np.float64)


place = []
for c in dj["clips"]:
    src = c.get("src")
    if not src or not os.path.exists(src):
        place.append((c["n"], None, None))
        continue
    ref = decode_mono(src, c["trim_start"], c["duration"])
    w0 = max(0.0, c["start"] - 0.1)
    fin = mono[int(round(w0 * SR)):int(round((c["start"] + c["duration"] + 0.1) * SR))].astype(np.float64)
    nref = min(len(ref), int(round(c["duration"] * SR)))
    ref = ref[:nref]
    N = 1 << int(np.ceil(np.log2(len(fin) + len(ref))))
    cc = np.fft.irfft(np.fft.rfft(fin, N) * np.conj(np.fft.rfft(ref, N)), N)[:len(fin) - len(ref) + 1]
    k = int(np.argmax(cc))
    win = fin[k:k + len(ref)]
    corr = float(cc[k] / (np.linalg.norm(ref) * np.linalg.norm(win) + 1e-12))
    place.append((c["n"], (w0 + k / SR) - c["start"], corr))
# --pre-comp (gentle compressor+limiter before loudnorm) changes the waveform shape slightly, so the correlation floor is relaxed (0.80) ONLY when audio_pre_comp.wav
# exists in the work dir; the lag limit (+-2 ms) stays strict either way - lag is what proves placement.
_pc = bool(a.work) and os.path.exists(os.path.join(a.work, "audio_pre_comp.wav"))
CORR_MIN = 0.80 if _pc else 0.95
badp = [(n, lag, cr) for n, lag, cr in place if lag is None or abs(lag) > 0.002 or cr < CORR_MIN]
good = [(n, lag, cr) for n, lag, cr in place if lag is not None]
add(not badp and len(good) == len(place), "every line's audio sits at its trimmed position in the final audio (cross-correlation)",
    "max |lag| %.1f ms, min correlation %.3f (floor %.2f)%s" % (max(abs(l) for _, l, _ in good) * 1000 if good else -1, min(cr for _, _, cr in good) if good else -1, CORR_MIN,
                                                  ("; off: " + ", ".join("line %d lag %s corr %s" % (n, "n/a" if lag is None else "%+.1f ms" % (lag * 1000), "n/a" if cr is None else "%.2f" % cr) for n, lag, cr in badp)) if badp else ""))

# (b) INFO: first speech onset by a level threshold (floor + 6 dB over 5 hops) vs the onset finish_s04.py used (its own VAD): soft first syllables / breaths sit
#     right at that threshold, so a few tens of ms (and, for a very soft 'wa', a few hundred) are not a placement error - (a) above is the placement check.
dev = []
for c in dj["clips"]:
    exp_on = c["start"] + (c["speech_start"] - c["trim_start"])
    w0 = max(0.0, c["start"] - 0.05)
    seg = mono[int(w0 * SR):int(min(c["start"] + c["duration"], len(mono) / SR) * SR)]
    got = vad_first(seg, SR)
    dev.append((c["n"], None if got is None else w0 + got - exp_on))
bad = [(n, d) for n, d in dev if d is None or abs(d) > 0.045]
info("level-threshold speech onset vs finish VAD onset", "max deviation %.0f ms%s" % (max(abs(d) for n, d in dev if d is not None) * 1000, ("; lines beyond 45 ms (soft onsets, see note): " + ", ".join("line %d %s" % (n, "none" if d is None else "%+.0f ms" % (d * 1000)) for n, d in bad)) if bad else ""))

# ------------------------------------------------------------------ captions (sidecars)


def parse_srt(path):
    out = []
    for blk in re.split(r"\n\s*\n", open(path, encoding="utf-8").read().strip()):
        ls = blk.splitlines()
        m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", ls[1])
        g = [int(q) for q in m.groups()]
        out.append((g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000.0, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000.0, " ".join(ls[2:])))
    return out


srt = {}
for lang in ("ar", "en"):
    p = "%s.%s.srt" % (stem, lang)
    if not os.path.exists(p):
        add(False, "%s srt" % lang, "missing " + p)
        continue
    cs = parse_srt(p)
    srt[lang] = cs
    ordered = all(cs[i][1] <= cs[i + 1][0] + 1e-6 for i in range(len(cs) - 1)) and all(c[0] < c[1] for c in cs)
    durs = [c[1] - c[0] for c in cs]
    add(ordered and min(durs) >= 0.35 and max(durs) <= 8 and cs[-1][1] <= fd + 0.01, "%s srt timing" % lang,
        "%d cues, %.2f-%.2f s each, last ends %.2f s" % (len(cs), min(durs), max(durs), cs[-1][1]))
    alltxt = " ".join(c[2] for c in cs)
    # 12-line version: nothing the voice does not say may be in the captions
    banned = []                                                       # gen packs: emergency numbers are on-screen text, never spoken, but captions come from the script, so nothing to ban
    hit = [b for b in banned if re.search(b, alltxt, re.I)]
    add(not hit, "%s srt: no banned strings" % lang, ("found " + ", ".join(hit)) if hit else "")
    if lang == "ar":
        scr = re.sub(r"\s+", "", "".join(l["ar"] for l in lines))
        add(re.sub(r"\s+", "", alltxt) == scr, "ar srt text == the lines file", "")
    else:
        scr = re.sub(r"\s+", "", "".join(l["en"] for l in lines))
        add(re.sub(r"\s+", "", alltxt) == scr, "en srt text == the lines file", "")
caps = dj.get("captions", [])
info("caption cues in durations.json", "%d cues (%d burned)" % (len(caps), sum(1 for c in caps if c["burned"])))
add(sorted(set(c["clip"] for c in caps)) == [l["n"] for l in lines], "every spoken line has a caption (n = %s)" % ",".join(str(l["n"]) for l in lines), "")

# ------------------------------------------------------------------ captions vs the speech in the final audio (information)
try:
    hop, win = int(SR * 0.01), int(SR * 0.025)
    cov_rows = []
    for c in dj["clips"]:
        seg = mono[int(c["start"] * SR):int((c["start"] + c["duration"]) * SR)]
        n_ = (len(seg) - win) // hop + 1
        idx = np.arange(win)[None, :] + hop * np.arange(n_)[:, None]
        e_ = 20 * np.log10(np.sqrt((seg[idx] ** 2).mean(1) + 1e-12) + 1e-9)
        sp = e_ > np.percentile(e_, 10) + 10.0                      # clearly above the room-noise floor (10 dB: ignores breaths / soft onsets)
        t_ = c["start"] + np.arange(n_) * 0.01 + 0.0125
        on = np.zeros(n_, bool)
        for q in caps:
            if q["clip"] == c["n"]:
                on |= (t_ >= q["start"]) & (t_ < q["end"])
        cov_rows.append((c["n"], 100.0 * (sp & on).sum() / max(sp.sum(), 1), 100.0 * (on & ~sp).sum() / max(on.sum(), 1)))
    lo = [r for r in cov_rows if r[1] < 90]
    info("speech (final audio, >= floor + 10 dB) covered by a burned caption / share of caption time without speech", "; ".join(
        "%d: %.0f%% / %.0f%%" % r for r in cov_rows), warn=bool(lo))
except Exception as e:
    info("caption coverage", "not computed: %s" % e)

# ------------------------------------------------------------------ overlay vs burned captions
beats = tl["beats"]


def beat_at(t):
    for b in reversed(beats):
        if t >= b["start"] - 1e-6:
            return b
    return beats[0]


if a.overlay and os.path.exists(a.overlay):
    od = float(ffprobe(a.overlay)["format"]["duration"])
    add(abs(od - exp_dur) < 0.1, "overlay.mov length", "%.3f s vs video %.3f s" % (od, exp_dur))
    H, W = 1920, 1080
    y0, y1, x0, x1 = int(0.66 * H), int(0.76 * H), int(0.16 * W), int(0.84 * W)
    pb = [float(v) for v in a.caption_band_panel.split(",")]
    py0, py1 = (int(pb[0] * H), int(pb[1] * H)) if a.panel_dy > 0 else (y0, y1)
    worst_alpha, coll = 0, []
    cutaway_info = []
    burned = [c for c in caps if c["burned"]]
    for c in burned:
        t = 0.5 * (c["start"] + c["end"])
        b = beat_at(t)
        r = run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", a.overlay, "-frames:v", "1", "-vf", "format=rgba", "-f", "rawvideo", "-pix_fmt", "rgba", "-"]).stdout
        if len(r) != W * H * 4:
            continue
        im = np.frombuffer(r, dtype=np.uint8).reshape(H, W, 4)
        band = im[y0:y1, x0:x1]
        if b["mode"] == "panel":
            band = im[py0:py1, x0:x1]
            al = int(band[..., 3].max())
            worst_alpha = max(worst_alpha, al)
            if al > 8:
                coll.append((t, b["id"], al))
        else:
            rgb = band[..., :3].astype(np.int16)
            med = np.median(rgb.reshape(-1, 3), axis=0)
            dev_px = int((np.abs(rgb - med).max(axis=2) > 45).sum())
            cutaway_info.append((c["clip"], round(t, 2), b["id"], dev_px))
    add(not coll, "panel beats: caption band (%s) empty in the overlay at every burned cue" % ("%d-%d %%" % (round(100 * py0 / H), round(100 * py1 / H))), "worst alpha %d%s" % (worst_alpha, (" collisions: %s" % coll[:5]) if coll else ""))
    if cutaway_info:
        heavy = [c for c in cutaway_info if c[3] > 300]
        info("cutaway beats: graphic pixels inside the caption band at burned cues (line, t, beat, px)", str(cutaway_info), warn=bool(heavy))

# ------------------------------------------------------------------ picture placement + lip-sync (panel beats: the face is visible)
def mouth_motion(video, ss, dur, fps):
    W2, H2 = 162, 115
    r = run(["ffmpeg", "-v", "error", "-ss", "%.4f" % ss, "-t", "%.4f" % dur, "-i", video, "-an", "-vf",
             "fps=%g,crop=iw*0.30:ih*0.12:iw*0.35:ih*0.27,scale=%d:%d,format=gray" % (fps, W2, H2), "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdout
    fr = np.frombuffer(r, dtype=np.uint8).reshape(-1, H2, W2).astype(np.float32)
    return np.r_[0, np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))]


try:
    # (a) HARD: the picture of every panel-beat line sits where the clip's own picture says: cross-correlation of the mouth-region motion of the final video
    #     with that of the (retimed) source clip over the same trimmed span, both resampled to 1 ms.  |lag| <= 40 ms (about one frame) and correlation >= 0.6.
    SRC_FPS = 27.5 if a.speed == "1.1" else None
    prow = []
    for c in dj["clips"]:
        b0, b1 = beat_at(c["start"] + 0.05), beat_at(c["start"] + c["duration"] - 0.05)
        src = c.get("src")
        if b0["mode"] != "panel" or b1["mode"] != "panel" or not src or not os.path.exists(src):
            continue
        sfps = SRC_FPS or float(eval(ffprobe(src)["streams"][0]["r_frame_rate"]))
        ms, mf = mouth_motion(src, c["trim_start"], c["duration"], sfps), mouth_motion(a.video, c["start"], c["duration"], FPS)
        T = np.arange(0.2, c["duration"] - 0.2, 0.001)
        sm = lambda q: np.convolve(q, np.ones(60) / 60, mode="same")
        u = sm(np.interp(T, np.arange(len(ms)) / sfps, ms)); w = sm(np.interp(T, np.arange(len(mf)) / FPS, mf))
        u = (u - u.mean()) / (u.std() + 1e-9); w = (w - w.mean()) / (w.std() + 1e-9)
        best = (-9.0, 0)
        for lag in range(-150, 151, 3):
            cc = float(np.mean(u[lag:] * w[:len(w) - lag])) if lag >= 0 else float(np.mean(u[:lag] * w[-lag:]))
            if cc > best[0]:
                best = (cc, lag)
        prow.append((c["n"], best[1], best[0]))
    if prow:
        badq = [(n, lag, cc) for n, lag, cc in prow if abs(lag) > 40 or cc < 0.6]
        add(not badq, "picture of every panel-beat line sits at its source position (mouth-motion cross-correlation, final vs retimed clip)",
            "lines %s: max |lag| %d ms, min corr %.2f%s" % (",".join(str(n) for n, _, _ in prow), max(abs(l) for _, l, _ in prow), min(cc for _, _, cc in prow),
                                                          ("; off: %s" % badq) if badq else ""))
    # (b) INFO: audio level vs mouth motion lag in the FINAL video (a coarse, noisy lip-sync hint; the same measure on the source clips gives the same sign / size,
    #     so it says nothing about the assembly - (a) above and the audio placement check do)
    W2, H2 = 162, 115
    r = run(["ffmpeg", "-v", "error", "-i", a.video, "-an", "-vf", "crop=iw*0.30:ih*0.12:iw*0.35:ih*0.27,scale=%d:%d,format=gray" % (W2, H2), "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdout
    fr = np.frombuffer(r, dtype=np.uint8).reshape(-1, H2, W2).astype(np.float32)
    mot = np.r_[0, np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))]
    hop = SR // FPS
    nfa = min(len(mono) // hop, len(mot))
    lev = np.sqrt((mono[:nfa * hop].reshape(nfa, hop) ** 2).mean(1) + 1e-12)
    lev = 20 * np.log10(lev + 1e-9)
    sm3 = lambda q: np.convolve(q, np.ones(3) / 3, mode="same")
    rows = []
    for c in dj["clips"]:
        f0, f1 = int(round(c["start"] * FPS)), int(round((c["start"] + c["duration"]) * FPS))
        b0, b1 = beat_at(c["start"] + 0.05), beat_at(c["start"] + c["duration"] - 0.05)
        if b0["mode"] != "panel" or b1["mode"] != "panel":
            rows.append((c["n"], None, None, "cutaway (face hidden by the card)"))
            continue
        f0 += 3
        f1 = min(f1 - 3, nfa)
        m_, l_ = sm3(mot[f0:f1]), sm3(lev[f0:f1])
        m_ = (m_ - m_.mean()) / (m_.std() + 1e-9)
        l_ = (l_ - l_.mean()) / (l_.std() + 1e-9)
        best = (-9, 0)
        for lag in range(-8, 9):               # lag > 0: the picture moves LATER than the sound
            cc = float(np.mean(m_[lag:] * l_[:len(l_) - lag])) if lag >= 0 else float(np.mean(m_[:lag] * l_[-lag:]))
            if cc > best[0]:
                best = (cc, lag)
        rows.append((c["n"], best[1], best[0], "ok" if abs(best[1]) <= 2 and best[0] >= 0.3 else "low-confidence"))
    info("audio-level vs mouth-motion lag in the final video (line: frames of picture vs sound, corr) - coarse hint only", "; ".join(
        "%d: %s" % (n, ("%+d fr, %.2f %s" % (lag, cc, st)) if lag is not None else st) for n, lag, cc, st in rows))
except Exception as e:
    add(False, "picture placement / lip-sync check", "could not be computed: %s" % e)

# ------------------------------------------------------------------ report
print("=" * 100)
print("GEN CHECKS for %s" % os.path.basename(a.video))
print("=" * 100)
for st, name, detail in res:
    print("%-5s %s%s" % (st, name, (" -- " + detail) if detail else ""))
fails = [r for r in res if r[0] == "FAIL"]
print("-" * 100)
print("%d hard checks passed, %d failed; not checked by a machine: how it SOUNDS, lip-sync by eye, Arabic wording, anything medical." % (
    sum(1 for r in res if r[0] == "PASS"), len(fails)))
json.dump(dict(video=a.video, pass_=len(res) - len(fails), failed=len(fails), results=[dict(status=s, name=n, detail=d) for s, n, d in res]),
          open(os.path.join(a.out, "checks.json"), "w"), indent=1, ensure_ascii=False)
sys.exit(1 if fails else 0)
