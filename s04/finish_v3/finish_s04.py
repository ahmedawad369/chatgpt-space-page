#!/usr/bin/env python3
"""finish_s04.py - S04 (diabetes + Ramadan) version of the pilot's finish.py.  The original (/home/user/shorts/pipeline/finish/finish.py) is untouched.

  finish_s04.py --clips c1.mp4,...,c12.mp4 --overlay overlay.mov --tail 1.5 --lines lines_S04_final.json --phrases phrases_s04.json
                --no-burn-clips "" --chin-limit 0.425 --top-min 0.02 --out out/final.mp4        (build_s04.sh runs this for you)

DIFFERENCES from the pilot finish.py (everything else is the pilot recipe, unchanged):
  * speech window: the S04 clips carry real room noise (-42..-48 dB) in their 0.25 s / 0.35 s pads, so the pilot's silencedetect -45 dB found no
    silence at all (nothing was trimmed).  Now an adaptive level VAD is used (10 ms RMS, floor = 10th percentile, speech = floor + 6 dB, islands
    closed over pauses < 0.12 s; same stray-blip rule at the edges).  --vad silencedetect brings the old behaviour back.
  * captions: Arabic burned-in (--burn-lang ar, default) with Noto Sans Arabic Bold through libass (HarfBuzz + FriBidi): every phrase of
    phrases_s04.json is one caption cue, no re-splitting (the phrases are already 2-5 words); --burn-lang en burns the English phrases instead.
    Arabic + English .srt sidecars are always written.  phrases_s04.json may carry hand/ASR-checked "spans" per line (seconds of the ORIGINAL,
    un-retimed clip); --speed S divides them when the clips were retimed S x faster (build_s04.sh --speed 1.1).
  * 12-line version: the clips come in the order of lines_S04_final.json (pack lines 1,3,4,5,6,7,8,9,10,13,14,15; 2, 11, 12 are removed), c["n"] is the
    pack's line number.  The spoken emergency numbers are gone with lines 11 / 12, so no caption / SRT carries 123 / 911 (DIGIT_MAP below is kept only so that
    an older 15-line phrases file would still pass; it never triggers on the 12-line text).
  * --watermark TEXT burns a small red banner at the very top (y 1-4 %, above the safe zone) - used for stand-in dry runs so they can never pass as a deliverable.
  * face tracking cache: face_track.json next to measure_face.py (this folder), copy of the pilot's code.

What it does (everything local, nothing is uploaded, no paid tool is called):

  a. trims every clip to its speech (ffmpeg silencedetect, 0.10 s pad before / 0.12 s after, stray
     mouth-click blips at the edges are not allowed into the pad), hard-cut concatenates them,
     prints the final durations as JSON and writes <out dir>/durations.json (the animation
     timeline is built from these; every duration is a whole number of 30 fps frames)
  b. upscales 768x1344 -> 1080x1920 with ONE float-box Lanczos pass (look.py), gentle cored unsharp
     (already-upscaled 1080x1920 inputs are taken as they are, only a lighter sharpen is applied)
  c. natural-camera look (look.py): skin-protecting warm balance, filmic curve, lifted blacks,
     light bloom + vignette, temporal luma grain
  d. editor's rhythm (framing.py): alternate 100 % / 108 % framing + very slow push-in inside each
     clip, chin line fixed so the explainer panel never needs to move
  e. composites the alpha overlay (ProRes 4444 / any alpha format) over the graded video, then burns
     English captions (captions.py + libass) and writes final.en.srt / final.ar.srt sidecars
  f. audio: speech untouched (static per-clip gain match, +-3 dB max), 10-20 ms fades at the joins,
     optional room tone at -60 dBFS, two-pass loudnorm to -14 LUFS / TP -1.5
  g. encodes 1080x1920 30 fps h264 high yuv420p crf 18 faststart + aac 192k 48 kHz, then verifies

Work files go to <out dir>/work_<stem>/ (deleted unless --keep-work).

Overlay contract (what build_overlay.sh should deliver): 1080x1920, 30 fps, alpha channel (ProRes 4444 yuva444p10le or
any ffmpeg alpha format), colours converted with the BT.709 matrix and tagged (-colorspace bt709).  An untagged
overlay is assumed BT.709 (--overlay-matrix to change).  Its length should equal out/durations.json "total".

Useful flags: --analyze-only (just durations.json), --base-only (graded picture + audio, no overlay/captions),
--reuse-work (iterate on overlay/captions/encode without re-rendering), --no-look (plain upscale + framing),
--face HEAD_TOP,EYES,MOUTH,CHIN (other composition), --fps-mode blend (not recommended: ghosts the lips),
--no-room-tone, --no-level-match, --crf, --preset.   Face geometry for the panel layout is written to
durations.json under "face_safe" (panel_top_min = keep opaque graphics below this fraction of the height).
Helpers: make_test_overlay.py (synthetic RGBA overlay), review_before_after.py (evidence PNGs), verify_audio.py.
"""
import argparse, json, math, os, re, shutil, subprocess, sys, time
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CAPTIONS_PY = os.path.join(HERE, "captions.py")
LINES_S04 = os.path.join(HERE, "lines_S04_final.json")      # the 12 spoken lines (pack numbers 1,3,4,5,6,7,8,9,10,13,14,15)
AR_FONT_FILE = "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"
# the only text difference allowed between phrases_s04.json (burned captions / sidecars) and the recording script
DIGIT_MAP = [("واحد اتنين تلاتة", "123"), ("تسعة واحد واحد", "911")]
sys.path.insert(0, HERE)
import framing  # noqa: E402
import look as lk  # noqa: E402

OUT_W, OUT_H, FPS = framing.OUT_W, framing.OUT_H, 30
SR = 48000
SPF = SR // FPS            # 1600 audio samples per video frame


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode != 0:
        raise RuntimeError("command failed: %s\n%s" % (" ".join(map(str, cmd)), r.stderr.decode(errors="replace")[-2000:]))
    return r


# ============================================================================ probing / speech
def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path]).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    num, den = v["r_frame_rate"].split("/")
    return dict(w=int(v["width"]), h=int(v["height"]), fps=float(num) / float(den),
                rng=v.get("color_range", "tv"), matrix=v.get("color_space", "unknown"),
                vdur=float(v.get("duration") or j["format"]["duration"]),
                adur=float(a["duration"]) if a else 0.0, has_audio=a is not None,
                ch=int(a["channels"]) if a else 0)


def read_pcm(path, ch=2):
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"]).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, ch).T.copy()    # (ch, n)


def silences(path, noise_db=-45.0, min_d=0.06):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-vn", "-af", "silencedetect=noise=%gdB:d=%g" % (noise_db, min_d),
                        "-f", "null", "-"], capture_output=True)
    txt = r.stderr.decode(errors="replace")
    out, cur = [], None
    for m in re.finditer(r"silence_(start|end): (-?[\d.]+)", txt):
        if m.group(1) == "start":
            cur = max(0.0, float(m.group(2)))
        elif cur is not None:
            out.append((cur, float(m.group(2))))
            cur = None
    if cur is not None:
        out.append((cur, None))
    return out


VAD_MODE = "adaptive"       # "adaptive" (S04 default) | "silencedetect" (pilot)
VAD_REL_DB = 6.0


def vad_islands(path, dur, rel_db=None, min_pause=0.12, min_len=0.06):
    """adaptive level VAD for clips whose pads carry room noise: 10 ms hop / 25 ms window RMS of the mono mix at 16 kHz, floor = 10th percentile,
    speech = floor + rel_db; islands closed over pauses shorter than min_pause, islands shorter than min_len dropped.  -> [[start, end], ...] source seconds"""
    rel_db = VAD_REL_DB if rel_db is None else rel_db
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    hop, win = 160, 400
    n = (len(x) - win) // hop + 1
    if n < 3:
        return []
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    e = 20 * np.log10(np.sqrt((x[idx] ** 2).mean(1) + 1e-12) + 1e-9)
    thr = np.percentile(e, 10) + rel_db
    v = e > thr
    runs, i = [], 0
    while i < n:
        if v[i]:
            j = i
            while j < n and v[j]:
                j += 1
            runs.append([i, j])
            i = j
        else:
            i += 1
    merged = []
    for a in runs:
        if merged and (a[0] - merged[-1][1]) * 0.01 < min_pause:
            merged[-1][1] = a[1]
        else:
            merged.append(a)
    return [[a * 0.01, min(b * 0.01 + 0.015, dur)] for a, b in merged if (b - a) * 0.01 >= min_len]


def speech_window(path, dur, pad_in, pad_out, noise_db):
    """-> dict(speech=(s,e), voiced=[(s,e),...], trim=(ts,te))  all in source seconds"""
    if VAD_MODE == "adaptive":
        sounds = vad_islands(path, dur)
    else:
        sil = silences(path, noise_db)
        sil = [(s, dur if e is None else min(e, dur)) for s, e in sil]
        sounds, t = [], 0.0
        for s, e in sil:
            if s - t > 0.004:
                sounds.append([t, s])
            t = e
        if dur - t > 0.004:
            sounds.append([t, dur])
    if not sounds:
        raise RuntimeError("no speech found in " + path)
    # stray blips (lip click / breath tick) at the very edges: shorter than 0.10 s and detached by >= 0.08 s
    blip_before = blip_after = None
    while len(sounds) > 1 and sounds[-1][1] - sounds[-1][0] < 0.10 and sounds[-1][0] - sounds[-2][1] >= 0.08:
        blip_after = sounds.pop()[0]
    while len(sounds) > 1 and sounds[0][1] - sounds[0][0] < 0.10 and sounds[1][0] - sounds[0][1] >= 0.08:
        blip_before = sounds.pop(0)[1]
    s0, s1 = sounds[0][0], sounds[-1][1]
    ts = max(0.0, s0 - pad_in)
    te = min(dur, s1 + pad_out)
    if blip_after is not None:
        te = min(te, max(s1 + 0.04, blip_after - 0.020))
    if blip_before is not None:
        ts = max(ts, min(s0 - 0.04, blip_before + 0.012))
    return dict(speech=(s0, s1), voiced=[tuple(x) for x in sounds], trim=(ts, te))


# ============================================================================ video rendering
_G = {}


def _render_task(k):
    g = _G
    n, ts, src_fps = g["n"], g["ts"], g["src_fps"]
    u = k / max(n - 1, 1)
    rect = framing.rect_at(g["plan"], u, g["sw"], g["sh"])
    t_src = (ts + (k + 0.5) / FPS) * src_fps
    nf = g["nsrc"]
    if g["blend"]:
        pos = t_src - 0.5
        i0 = int(math.floor(pos))
        f = pos - i0
        a = g["frames"][min(max(i0, 0), nf - 1)]
        b = g["frames"][min(max(i0 + 1, 0), nf - 1)]
        buf = (a.astype(np.float32) * (1 - f) + b.astype(np.float32) * f)
    else:
        buf = g["frames"][min(max(int(math.floor(t_src + 1e-6)), 0), nf - 1)]
    Y, U, V = lk.split_frame(buf, g["sw"], g["sh"])
    shift = 0.25
    if g["flip"]:                               # mirrored clip: flip the three planes, the 4:2:0 siting flips with them
        Y, U, V = Y[:, ::-1], U[:, ::-1], V[:, ::-1]
        shift = -0.25
    y8, u8, v8 = lk.render_frame(Y, U, V, rect, OUT_W, OUT_H, g["look"], seed=g["seed0"] + k, chroma_shift=shift)
    return y8.tobytes() + u8.tobytes() + v8.tobytes()


def decode_frames(path, sw, sh):
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-an", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]).stdout
    fsz = sw * sh * 3 // 2
    n = len(raw) // fsz
    return np.frombuffer(raw, dtype=np.uint8)[: n * fsz].reshape(n, fsz)


def render_base(clips, args, look_params, base_path):
    """render every clip's frames through look.render_frame and pipe them into one lossless file"""
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "%dx%d" % (OUT_W, OUT_H), "-r", str(FPS),
         "-i", "-", "-c:v", "ffv1", "-level", "3", "-slices", "4", "-threads", "4", "-pix_fmt", "yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", base_path],
        stdin=subprocess.PIPE)
    ctx = get_context("fork")
    gframe = 0
    t0 = time.time()
    for i, c in enumerate(clips):
        frames = decode_frames(c["path"], c["w"], c["h"])
        lp = look_params if c["w"] == 768 else lk.replace_look(look_params, sharpen=look_params.sharpen * args.upscaled_sharpen_factor)
        if c.get("wall_src") is not None:
            lp = lk.replace_look(lp, wall_src=c["wall_src"], wall_dst=c["wall_dst"])
        _G.update(n=c["frames"], ts=c["ts"], src_fps=c["fps"], plan=c["plan"], sw=c["w"], sh=c["h"], nsrc=len(frames),
                  frames=frames, blend=(args.fps_mode == "blend"), look=lp, seed0=args.seed * 1000003 + gframe, flip=c.get("flip", False))
        with ctx.Pool(args.jobs) as pool:
            for chunk in pool.imap(_render_task, range(c["frames"]), chunksize=2):
                enc.stdin.write(chunk)
        gframe += c["frames"]
        log("  clip %d/%d rendered (%d frames, %.0fs elapsed)" % (i + 1, len(clips), c["frames"], time.time() - t0))
        _G.clear()
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError("base encode failed")


# ============================================================================ audio
def ebur128(path_or_pcm, is_pcm=False):
    """integrated loudness (LUFS) and true peak of a file, via ffmpeg ebur128"""
    cmd = ["ffmpeg", "-nostats", "-i", path_or_pcm, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]
    txt = subprocess.run(cmd, capture_output=True).stderr.decode(errors="replace")
    tail = txt[txt.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    lra = re.search(r"LRA:\s+(-?[\d.]+) LU", tail)
    return (float(i.group(1)) if i else None, float(tp.group(1)) if tp else None, float(lra.group(1)) if lra else None)


def room_tone(n, level_db, seed=7):
    """pink-ish, band-limited noise at level_db dBFS RMS (stereo, decorrelated)"""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(2):
        x = rng.standard_normal(n).astype(np.float64)
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(n, 1.0 / SR)
        shape = 1.0 / np.sqrt(np.maximum(f, 40.0))                       # pink-ish
        shape *= 1.0 / (1.0 + (f / 5500.0) ** 2) ** 1.5                      # rolls off above ~5 kHz
        shape *= 1.0 - np.exp(-(f / 70.0) ** 2)                              # no rumble below ~70 Hz
        x = np.fft.irfft(X * shape, n)
        x *= 10 ** (level_db / 20.0) / (np.sqrt(np.mean(x ** 2)) + 1e-12)
        out.append(x.astype(np.float32))
    return np.stack(out)


def _env_db(x, fr=960):
    """20 ms RMS (dB, both channels pooled) of a (2, n) float array"""
    n = x.shape[1] // fr
    if n < 1:
        return np.array([-120.0])
    e = np.sqrt(np.mean(x[:, :n * fr].reshape(x.shape[0], n, fr).astype(np.float64) ** 2, axis=(0, 2)))
    return 20 * np.log10(e + 1e-12)


def _quiet_psd(x, fr=960, pct=15):
    """mean power spectrum of the quietest `pct` % of the 20 ms frames of a (2, n) segment, normalised to unit total power (frequency grid of fr samples)"""
    n = x.shape[1] // fr
    m = x[:, :n * fr].astype(np.float64).reshape(x.shape[0], n, fr).mean(axis=0)          # mono, (n, fr)
    e = np.sqrt(np.mean(m ** 2, axis=1))
    q = m[e <= np.percentile(e, pct)]
    P = np.mean(np.abs(np.fft.rfft(q * np.hanning(fr), axis=1)) ** 2, axis=0)
    return P / (P.sum() + 1e-30)


def floor_match_bed(segs, args, n_total):
    """--floor-match (opt-in): the S04 clips were rendered at very different room-noise floors (the first ten clips sit at about -44 .. -52 dB,
    the re-recorded lines 5 / 10 at -57 .. -61 dB, almost digital silence).  Joined as they are, the background hiss would drop by 10-15 dB for the length
    of those lines and come back after them.  For every clip whose own noise floor (10th percentile of its 20 ms RMS) is more than 4 dB under the
    median floor of all clips, noise is added under that clip, just enough to bring its floor up to the median.  The noise takes the spectral shape of the
    quietest frames of the clips that are already at the median (smoothed), and its level changes over 50 ms at the joins.  Speech itself is not touched.
    Returns (bed (2, n_total) float32 or None, info)"""
    fr = 960
    floors = [float(np.percentile(_env_db(s), 10)) for s in segs]
    target = float(np.median(floors))
    refs = [i for i, f in enumerate(floors) if f >= target - 4.0]
    need = [i for i, f in enumerate(floors) if f < target - 4.0]
    info = dict(floors_before=[round(f, 1) for f in floors], target=round(target, 1), refs=refs, matched=need)
    if not need:
        return None, info
    shape_p = np.mean([_quiet_psd(segs[i]) for i in refs], axis=0)
    k = np.ones(9) / 9.0
    shape_p = np.convolve(np.pad(shape_p, 4, mode="edge"), k, mode="valid")                 # smooth over ~9 bins (450 Hz)
    f_ref = np.fft.rfftfreq(fr, 1.0 / SR)
    f_full = np.fft.rfftfreq(n_total, 1.0 / SR)
    amp_shape = np.sqrt(np.interp(f_full, f_ref, shape_p))
    amp_shape *= 1.0 - np.exp(-(f_full / 70.0) ** 2)                                         # no rumble below ~70 Hz
    rng = np.random.default_rng(21)
    bed = []
    for _ in range(2):
        x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n_total)) * amp_shape, n_total)
        bed.append(x / (np.sqrt(np.mean(x ** 2)) + 1e-12))
    bed = np.stack(bed)                                                                       # unit RMS, stereo, decorrelated
    env = np.zeros(n_total)
    pos = 0
    for i, s in enumerate(segs):
        ln = s.shape[1]
        if i in need:
            add = 10 ** (target / 10.0) - 10 ** (floors[i] / 10.0)                           # missing noise POWER (linear, RMS^2)
            env[pos:pos + ln] = np.sqrt(max(add, 0.0))
        pos += ln
    w = int(0.05 * SR)
    env = np.convolve(env, np.ones(w) / w, mode="same")                                       # 50 ms level change at the joins
    return (bed * env[None]).astype(np.float32), info


def build_audio(clips, args, workdir):
    segs, gains = [], []
    # per-clip speech loudness (for the static gain match)
    for c in clips:
        pcm = read_pcm(c["path"], 2)
        a = int(round(c["ts"] * SR))
        n = c["frames"] * SPF
        seg = np.zeros((2, n), dtype=np.float32)
        take = pcm[:, a:a + n]
        seg[:, :take.shape[1]] = take
        c["_seg"] = seg
        tmp = os.path.join(workdir, "seg_tmp.wav")
        write_wav(tmp, seg)
        c["lufs"] = ebur128(tmp)[0]
    vals = [c["lufs"] for c in clips if c["lufs"] is not None]
    target = float(np.median(vals)) if vals else -20.0
    for c in clips:
        g = 0.0
        if args.level_match and c["lufs"] is not None:
            g = float(np.clip(target - c["lufs"], -args.level_match_max, args.level_match_max))
        c["gain_db"] = g
        seg = c["_seg"] * (10 ** (g / 20.0))
        # 12 ms in, 18 ms out - sine-squared, inside the digital-silence pads so inaudible, kills any click
        fi, fo = int(0.012 * SR), int(0.018 * SR)
        seg[:, :fi] *= (np.sin(0.5 * np.pi * np.arange(fi) / fi) ** 2)[None]
        seg[:, -fo:] *= (np.cos(0.5 * np.pi * np.arange(fo) / fo) ** 2)[None]
        segs.append(seg)
        del c["_seg"]
    ainfo_fm = None
    if getattr(args, "floor_match", False):
        bed_fm, ainfo_fm = floor_match_bed(segs, args, sum(s.shape[1] for s in segs))
        if bed_fm is not None:
            segs_fm, pos = [], 0
            for s in segs:
                segs_fm.append(s + bed_fm[:, pos:pos + s.shape[1]])
                pos += s.shape[1]
            segs = segs_fm
            ainfo_fm["floors_after"] = [round(float(np.percentile(_env_db(s), 10)), 1) for s in segs]
        args._floor_match_info = ainfo_fm
    prog = np.concatenate(segs, axis=1)
    tail_n = int(round(max(0.0, getattr(args, "tail", 0.0)) * SR))
    if args.room_tone is not None and tail_n > 0:
        # v6: the room tone bed runs on through the end-card tail (the old separate pink-noise tail was ~30 dB quieter than the bed,
        # so the room tone seemed to switch off at the end of the speech) and fades out slowly over the last 0.6 s
        prog = np.concatenate([prog, np.zeros((prog.shape[0], tail_n), dtype=np.float32)], axis=1)
        args._tail_in_audio = True
    if args.room_tone is not None:
        rt = room_tone(prog.shape[1], args.room_tone)
        edge = int(0.05 * SR)
        rt[:, :edge] *= np.linspace(0, 1, edge)[None]
        if tail_n == 0:
            rt[:, -edge:] *= np.linspace(1, 0, edge)[None]
        else:
            fo0 = int(0.6 * SR)
            rt[:, -fo0:] *= (np.cos(0.5 * np.pi * np.arange(fo0) / fo0) ** 2)[None]
        prog = prog + rt
        if tail_n > 0:
            # the floor the listener actually hears between words is the clips' own room noise (louder than the synthetic bed), so the
            # tail noise is matched to the 10th percentile of the 20 ms RMS of the program part, starts 0.1 s early (sine ramp, covers the
            # clip-end fade) and fades out over the last 0.6 s
            body = prog[:, :-tail_n]
            nfr = body.shape[1] // 960
            env = np.sqrt(np.mean(body[:, :nfr * 960].reshape(2, nfr, 960).astype(np.float64) ** 2, axis=(0, 2)))
            floor_db = 20 * np.log10(np.percentile(env, 10) + 1e-12)
            lead = int(0.1 * SR)
            tn = room_tone(tail_n + lead, floor_db - 0.5, seed=13)
            tn[:, :lead] *= (np.sin(0.5 * np.pi * np.arange(lead) / lead) ** 2)[None]
            fo = int(0.6 * SR)
            tn[:, -fo:] *= (np.cos(0.5 * np.pi * np.arange(fo) / fo) ** 2)[None]
            prog[:, -(tail_n + lead):] += tn
            args._tail_floor_db = float(floor_db)
    pre = os.path.join(workdir, "audio_pre.wav")
    write_wav(pre, prog)
    if getattr(args, "pre_comp", False):
        pre_c = os.path.join(workdir, "audio_pre_comp.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", pre, "-af",
             "acompressor=threshold=-21dB:ratio=3:attack=6:release=120:makeup=1,alimiter=limit=0.42:attack=3:release=60:level=disabled,"
             "atrim=start=0.003,asetpts=N/SR/TB,apad=pad_dur=0.003",   # alimiter look-ahead delays the audio by its attack (3 ms): cut it back so lines stay at their placed position
             "-ar", str(SR), "-c:a", "pcm_f32le", pre_c])
        pre = pre_c
    # two-pass loudnorm
    # loudnorm limits the true peak BEFORE the AAC encode, which can overshoot by ~0.1-0.2 dB: aim a bit lower so the FINAL file is <= args.tp
    I, TP, LRA = args.lufs, args.tp - 0.3, 11.0
    r = subprocess.run(["ffmpeg", "-nostats", "-i", pre, "-af", "loudnorm=I=%g:TP=%g:LRA=%g:print_format=json" % (I, TP, LRA), "-f", "null", "-"],
                       capture_output=True)
    txt = r.stderr.decode(errors="replace")
    m = json.loads(txt[txt.rfind("{"):txt.rfind("}") + 1])
    flt = ("loudnorm=I=%g:TP=%g:LRA=%g:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true:print_format=summary,"
           "aresample=%d" % (I, TP, LRA, m["input_i"], m["input_tp"], m["input_lra"], m["input_thresh"], m["target_offset"], SR))
    out = os.path.join(workdir, "audio.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", pre, "-af", flt, "-ar", str(SR), "-c:a", "pcm_s24le", out])
    return out, dict(pre_lufs=float(m["input_i"]), pre_tp=float(m["input_tp"]), target_lufs=target, floor_match=ainfo_fm)


def write_wav(path, pcm):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(pcm.shape[0]), "-i", "-",
                          "-c:a", "pcm_f32le", path], stdin=subprocess.PIPE)
    p.communicate(np.ascontiguousarray(pcm.T).astype(np.float32).tobytes())
    if p.returncode != 0:
        raise RuntimeError("wav write failed")


# ============================================================================ captions
def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def balance_two_lines(text, max_chars=34):
    """one cue per clip, long cues split into two balanced lines for the sidecar files"""
    if len(text) <= max_chars:
        return text
    words = text.split(" ")
    best, bi = None, 1
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        score = abs(len(a) - len(b)) + (0 if a[-1] in ",:;.?!،؟" else 15)
        if best is None or score < best:
            best, bi = score, i
    return " ".join(words[:bi]) + "\n" + " ".join(words[bi:])


def write_sidecars(cues, out_stem):
    """cues: list of dict(start, end, en, ar) on the absolute timeline - the SAME times as the burned captions.
    An empty text (an Arabic phrase whose English chunk simply continues) extends the previous cue of the same line."""
    for lang in ("en", "ar"):
        items = []
        for c in cues:
            if c.get(lang, "").strip():
                items.append(dict(clip=c["clip"], start=c["start"], end=c["end"], text=c[lang].strip()))
            elif items and items[-1]["clip"] == c["clip"]:
                items[-1]["end"] = max(items[-1]["end"], c["end"])
        with open("%s.%s.srt" % (out_stem, lang), "w", encoding="utf-8") as f:
            for i, it in enumerate(items, 1):
                f.write("%d\n%s --> %s\n%s\n\n" % (i, srt_time(it["start"]), srt_time(it["end"]),
                                                     balance_two_lines(it["text"], 34 if lang == "en" else 30)))


def text_width(font, txt):
    return font.getlength(txt)


def split_chunks(text, font, max_w, max_words=5):
    """caption chunks: break after punctuation first, merge short neighbours (<= max_words words), and split any
    remaining chunk that does not fit on <= 2 balanced lines of max_w px"""
    def wrap(ws):
        lines, cur = [], ""
        for w in ws:
            t = (cur + " " + w).strip()
            if text_width(font, t) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
        return lines

    def ok(ws):
        wl = wrap(ws)
        return len(wl) <= 2 and all(text_width(font, l) <= max_w for l in wl) and not (len(wl) == 2 and len(wl[1].split()) == 1 and len(ws) > 2)

    phrases, cur = [], []
    for w in text.split():
        cur.append(w)
        if w[-1] in ",:;.?!":
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    merged = []
    for ph in phrases:
        if merged and len(merged[-1]) + len(ph) <= max_words and ok(merged[-1] + ph):
            merged[-1] = merged[-1] + ph
        else:
            merged.append(ph)
    out = []
    for ph in merged:
        if ok(ph) and len(ph) <= max_words:
            out.append(ph)
            continue
        # split into k balanced parts (k = fewest that satisfy the word limit), minimise the longest part
        k = max(2, -(-len(ph) // max_words))
        best = None
        import itertools
        for cuts in itertools.combinations(range(1, len(ph)), k - 1):
            parts = [ph[i:j] for i, j in zip((0,) + cuts, cuts + (len(ph),))]
            if not all(ok(p) and len(p) <= max_words + 1 for p in parts):
                continue
            sc = max(len(" ".join(p)) for p in parts) + sum(0 if p[-1][-1] in ",:;.?!" else 3 for p in parts[:-1])
            if best is None or sc < best[0]:
                best = (sc, parts)
        out += best[1] if best else [ph]
    return [" ".join(c) for c in out]


def speech_islands(path, dur, noise_db=-38.0, min_d=0.12):
    """voiced islands (source seconds) separated by real pauses: adaptive VAD (S04) or silencedetect -38 dB / 0.12 s (pilot)"""
    if VAD_MODE == "adaptive":
        return vad_islands(path, dur, min_pause=min_d)
    sil = [(s, dur if e is None else min(e, dur)) for s, e in silences(path, noise_db, min_d)]
    out, t = [], 0.0
    for s, e in sil:
        if s - t > 0.004:
            out.append([t, s])
        t = e
    if dur - t > 0.004:
        out.append([t, dur])
    return out


def assign_islands(isl, weights):
    """map len(weights) phrases onto the speech islands, in order -> list of (start, end).
    Too many islands: blips (< 0.2 s) go first, then the pair with the smallest gap is merged.  Too few: the longest island is split
    in proportion to the characters of the phrases that share it."""
    isl = [list(x) for x in isl]
    n = len(weights)
    while len(isl) > n:
        short = [i for i, x in enumerate(isl) if x[1] - x[0] < 0.2]
        if short:
            isl.pop(min(short, key=lambda i: isl[i][1] - isl[i][0]))
            continue
        i = min(range(len(isl) - 1), key=lambda i: isl[i + 1][0] - isl[i][1])
        isl[i][1] = isl[i + 1][1]
        isl.pop(i + 1)
    if len(isl) < n:
        # distribute phrases over islands proportionally to the total length, then split each island by characters
        tot = sum(x[1] - x[0] for x in isl)
        cum = np.cumsum([0] + list(weights)) / float(sum(weights))
        share = np.zeros(len(isl), dtype=int)
        for k in range(n):
            mid = (cum[k] + cum[k + 1]) / 2
            acc, j = 0.0, 0
            for j, x in enumerate(isl):
                acc += (x[1] - x[0]) / tot
                if mid <= acc + 1e-9:
                    break
            share[j] += 1
        out, k = [], 0
        for j, x in enumerate(isl):
            ws = weights[k:k + share[j]]
            k += share[j]
            if not ws:
                continue
            c2 = np.cumsum([0] + list(ws)) / float(sum(ws))
            for q in range(len(ws)):
                out.append((x[0] + (x[1] - x[0]) * c2[q], x[0] + (x[1] - x[0]) * c2[q + 1]))
        return out
    return [tuple(x) for x in isl]


def norm_ws(t):
    return re.sub(r"\s+", "", t)


def same_text(phrase_join, line_text, lang):
    """phrase text == recording-script text, ignoring white space; for Arabic the two emergency numbers may be digits (DIGIT_MAP)"""
    a, b = norm_ws(phrase_join), norm_ws(line_text)
    if lang == "ar":
        for src, dst in DIGIT_MAP:
            if norm_ws(src) in b and dst in a:
                b = b.replace(norm_ws(src), dst)
    return a == b


def phrase_cues(clips, lines, phrases, font, max_w, hold=0.10, last_hold=0.18, min_dur=0.55, gap=0.04, speed=1.0):
    """cues from the REAL pauses: the lines_S04.json phrases (phrases_s04.json) are mapped one-to-one onto the speech islands of each clip
    (or onto the hand/ASR-checked "spans" of the phrases file, seconds of the original clip, divided by `speed`).
    -> list of dict(clip, start, end, en, ar) on the absolute timeline"""
    by_n = {p["n"]: p["phrases"] for p in phrases}
    cues = []
    if len(clips) != len(lines):
        raise SystemExit("%d clips but %d script lines" % (len(clips), len(lines)))
    for c, ln in zip(clips, lines):
        if ln.get("n") != c["n"]:
            raise SystemExit("clip %d is paired with script line n=%s" % (c["n"], ln.get("n")))
        ph = by_n.get(c["n"])
        if not ph:
            ph = [dict(ar=ln.get("ar", ""), en=ln.get("en", ""))]
        for lang in ("en", "ar"):                    # the phrase split must not change the approved text
            if not same_text("".join(p[lang] for p in ph), ln.get(lang, ""), lang):
                raise SystemExit("phrases clip %d (%s) does not add up to the script line:\n  %s\n  %s" % (
                    c["n"], lang, norm_ws("".join(p[lang] for p in ph)), norm_ws(ln.get(lang, ""))))
        raw = speech_islands(c["path"], c["src_dur"])
        weights = [max(len(p["ar"]), 1) for p in ph]
        fixed = {q["n"]: q["spans"] for q in phrases if q.get("spans")}.get(c["n"])      # optional checked spans (seconds of the ORIGINAL clip), one per phrase
        if fixed is not None and len(fixed) != len(ph):
            raise SystemExit("phrases file clip %d: %d spans for %d phrases" % (c["n"], len(fixed), len(ph)))
        spans = [(x[0] / speed, x[1] / speed) for x in fixed] if fixed is not None else assign_islands(raw, weights)
        c["span_source"] = "phrases-file spans" if fixed is not None else "speech islands"
        rel = [(max(s - c["ts"], 0.0), min(e - c["ts"], c["duration"])) for s, e in spans]
        starts = [s for s, _ in rel]
        ends = []
        for i, (s, e) in enumerate(rel):
            nxt = rel[i + 1][0] - gap if i + 1 < len(rel) else c["duration"]
            e2 = e + (hold if i + 1 < len(rel) else last_hold)
            e2 = max(e2, s + min_dur)                 # nothing flashes by: hang through the following pause
            ends.append(min(e2, nxt))
        # a cue that still cannot reach 0.35 s (no pause to hang through) is merged into its predecessor
        items = [dict(start=starts[i], end=ends[i], en=ph[i]["en"], ar=ph[i]["ar"]) for i in range(len(ph))]
        merged = []
        for it in items:
            if merged and it["end"] - it["start"] < 0.35:
                m = merged[-1]
                m["end"] = it["end"]
                m["en"] += " " + it["en"]
                m["ar"] += " " + it["ar"]
            else:
                merged.append(it)
        for it in merged:
            cues.append(dict(clip=c["n"], start=c["start"] + it["start"], end=c["start"] + it["end"], en=it["en"], ar=it["ar"]))
    return cues


def burn_list(cues, font, max_w, skip_clips, lang="en"):
    """what is burned in: the cues of every clip except skip_clips (the end card carries its own headline), each phrase split in
    time only when it does not fit two lines of the safe column.  Arabic (S04): every phrase of the phrases file is one cue, as written."""
    out = []
    if lang == "ar":
        for c in cues:
            if c["clip"] not in skip_clips and c["ar"]:
                out.append((c["start"], c["end"], c["ar"]))
        return out
    for c in cues:
        if c["clip"] in skip_clips or not c["en"]:
            continue
        chunks = split_chunks(c["en"], font, max_w)
        # v6 (1.1x pace): a chunk on screen for < 0.6 s is too fast to read - prefer fewer, longer chunks (up to 8 words on <= 2 lines)
        while len(chunks) > 1:
            wt = np.array([len(x) + 1 for x in chunks], dtype=float)
            if ((c["end"] - c["start"]) * wt / wt.sum()).min() >= 0.6:
                break
            alt = None
            for mw in (6, 7, 8):
                cand = split_chunks(c["en"], font, max_w, max_words=mw)
                if len(cand) < len(chunks):
                    alt = cand
                    break
            if alt is None:
                break
            chunks = alt
        if len(chunks) == 1:
            out.append((c["start"], c["end"], chunks[0]))
            continue
        w = np.array([len(x) + 1 for x in chunks], dtype=float)
        cum = np.concatenate([[0], np.cumsum(w)]) / w.sum()
        for i, t in enumerate(chunks):
            out.append((c["start"] + (c["end"] - c["start"]) * cum[i], c["start"] + (c["end"] - c["start"]) * cum[i + 1], t))
    return out


def _ass_secs(s):
    h, m, r = s.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(r)


def _ass_at(x):
    cs = max(0, int(round(x * 100)))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def lift_panel_cues(txt, args):
    """v3 lower-third layout: while a PANEL beat is on screen (presenter + explainer card in y 66.8-87.6 %) the burned captions sit on his chest (bottom edge --caption-y-panel);
    in full-frame beats (opening card, end card) they stay at --caption-y.  A cue that crosses a beat boundary is split there so every piece sits in the right place.
    The SRT sidecars are not touched (same text, same times)."""
    if not args.timeline or not os.path.exists(args.timeline):
        raise SystemExit("--panel-dy needs --timeline (timeline_s04.json)")
    beats = sorted(json.load(open(args.timeline))["beats"], key=lambda b: b["start"])
    mv_panel = int(round(OUT_H * (1.0 - args.caption_y_panel)))
    def pieces(s, e):
        cuts = sorted({s, e} | {b["start"] for b in beats if s < b["start"] < e} | {b["end"] for b in beats if s < b["end"] < e})
        out = []
        for a0, a1 in zip(cuts[:-1], cuts[1:]):
            mid = 0.5 * (a0 + a1)
            b = next((x for x in beats if x["start"] - 1e-6 <= mid < x["end"] + 1e-6), beats[-1])
            out.append((a0, a1, b["mode"] == "panel"))
        return out
    res = []
    n_up = 0
    for line in txt.split("\n"):
        if not line.startswith("Dialogue:") or ",Cap," not in line:
            res.append(line)
            continue
        head, rest = line.split(":", 1)
        f = rest.lstrip().split(",", 9)
        s, e = _ass_secs(f[1]), _ass_secs(f[2])
        for a0, a1, panel in pieces(s, e):
            if a1 - a0 < 0.02:
                continue
            g = list(f)
            g[1], g[2] = _ass_at(a0), _ass_at(a1)
            if panel:
                g[7] = str(mv_panel)
                n_up += 1
            res.append("Dialogue: " + ",".join(g))
    log("captions: %d cue pieces lifted to the chest area (bottom edge %.2f) in panel beats; full-frame beats keep %.2f" % (n_up, args.caption_y_panel, args.caption_y))
    return "\n".join(res)


def make_ass(cues, out_dir, args):
    from PIL import ImageFont
    srt = os.path.join(out_dir, "captions_burn.srt")
    with open(srt, "w", encoding="utf-8") as f:
        for i, (s, e, t) in enumerate(cues, 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, srt_time(s), srt_time(e), t))
    ass = os.path.join(out_dir, "captions_burn.ass")
    font = args.caption_font or ("Noto Sans Arabic" if args.burn_lang == "ar" else "Inter")
    run([sys.executable, CAPTIONS_PY, srt, ass, "--font", font, "--fs", str(args.caption_fs),
         "--y", str(args.caption_y), "--words", "0"])
    # keep the text inside x 16 %..84 % (symmetric, so it stays centred on the presenter and clear of the platform buttons)
    txt = open(ass, encoding="utf-8").read()
    ml = round(OUT_W * 0.16)
    def fix(m):
        f = m.group(0).split(",")
        f[17] = str(args.caption_shadow)            # Shadow
        f[19], f[20] = str(ml), str(ml)             # MarginL, MarginR
        f[22] = "-1"                                # Encoding -1 = libass auto-detects the base direction per line (first strong letter).  The pilot's value 1 is treated as LEFT-TO-RIGHT
                                                    # by libass: Arabic words still shape / run right-to-left, but a final '.', '،', ':' or '…' lands at the wrong end (seen in the first dry run)
        return ",".join(f)
    txt = re.sub(r"^Style: Cap,.*$", fix, txt, flags=re.M)
    if args.watermark:
        # red banner at the very top (y ~1-4 %, above the 10 % safe line, clear of the AI tag corner at y >= 190 px) for the whole video
        wm = args.watermark.replace("{", "(").replace("}", ")")
        txt = txt.replace("\n[Events]", "Style: Wm,Inter,34,&H00FFFFFF,&H0000FFFF,&H00201CD8,&H00201CD8,-1,0,0,0,100,100,0,0,3,8,0,8,40,40,22,1\n\n[Events]")
        txt = txt.rstrip("\n") + "\nDialogue: 1,0:00:00.00,9:59:59.00,Wm,,0,0,0,,%s\n" % wm
    if args.panel_dy > 0:
        txt = lift_panel_cues(txt, args)
    open(ass, "w", encoding="utf-8").write(txt)
    return ass


# ============================================================================ final assembly
def final_encode(base, overlay, ass, audio, out, args, total_frames):
    inputs = ["-i", base]
    chain = []
    cur = "[0:v]"
    tail = max(0.0, getattr(args, "tail", 0.0))
    if tail > 0:
        # hold the last presenter frame under the end card (the card is opaque, so the held frame is never seen)
        chain.append("%stpad=stop_mode=clone:stop_duration=%.4f[bt]" % (cur, tail))
        cur = "[bt]"
    if overlay:
        inputs += ["-i", overlay]
        ov_matrix = args.overlay_matrix
        # composite in RGB with explicit matrices on both sides (the overlay and the base are both converted
        # with the SAME matrix so emerald/gold are not shifted)
        chain.append("%sscale=in_color_matrix=bt709:in_range=tv:out_range=pc:flags=accurate_rnd+full_chroma_int+bicubic,format=gbrp10le[b]" % cur)
        chain.append("[1:v]scale=%d:%d:in_color_matrix=%s:in_range=tv:out_range=pc:flags=accurate_rnd+full_chroma_int+bicubic,format=gbrap10le[%s]"
                     % (OUT_W, OUT_H, ov_matrix, "o0" if args.overlay_grain > 0 else "o"))
        if args.overlay_grain > 0:
            # the opaque backdrops (emerald cutaways, end card) are grain-free gradients: after x264 they show contour steps.  Add the same
            # kind of temporal luma grain to the OVERLAY layer (colour planes only, alpha untouched), so it appears exactly where the overlay is
            # opaque and the presenter's own grain is not doubled where it is transparent.
            chain.append("color=c=0x808080:s=%dx%d:r=%d:d=%.4f,format=gray10le,noise=alls=%d:allf=t+u:all_seed=%d,gblur=sigma=%.2f:planes=1,format=gbrap10le[gr]"
                         % (OUT_W, OUT_H, FPS, total_frames / FPS + 0.5, args.overlay_grain_strength, args.seed, args.overlay_grain_soft))
            chain.append("[o0][gr]blend=all_mode=grainmerge:c3_opacity=0:all_opacity=%.3f:shortest=1[o]" % args.overlay_grain)
        chain.append("[b][o]overlay=format=gbrp:eof_action=pass:shortest=0[c]")
        cur = "[c]"
        rgb = True
    else:
        rgb = False
    if ass:
        chain.append("%sass=%s:fontsdir=/usr/share/fonts[s]" % (cur, ass.replace(":", "\\:")))
        cur = "[s]"
    if rgb:
        chain.append("%sscale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+bicubic+error_diffusion,format=yuv420p[v]" % cur)
    else:
        chain.append("%sformat=yuv420p[v]" % cur)
    aidx = 2 if overlay else 1
    amap = "%d:a" % aidx
    if tail > 0 and getattr(args, "_tail_in_audio", False):
        pass            # the audio file already carries the tail (room tone bed)
    elif tail > 0:
        chain.append("[%d:a]aformat=sample_rates=48000:channel_layouts=stereo[a0]" % aidx)
        chain.append("anoisesrc=color=pink:amplitude=0.0012:duration=%.4f:sample_rate=48000,aformat=sample_rates=48000:channel_layouts=stereo[an]" % tail)
        chain.append("[a0][an]concat=n=2:v=0:a=1[aout]")
        amap = "[aout]"
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-i", audio, "-filter_complex", ";".join(chain),
           "-map", "[v]", "-map", amap,
           "-frames:v", str(total_frames), "-r", str(FPS),
           "-c:v", "libx264", "-profile:v", "high", "-preset", args.preset, "-crf", str(args.crf), "-pix_fmt", "yuv420p",
           "-x264-params", "aq-mode=3:ref=4:bframes=3", "-g", "60",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", out]
    run(cmd)


def verify(out, expect_frames, expect_dur):
    j = json.loads(run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", out]).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next(s for s in j["streams"] if s["codec_type"] == "audio")
    lufs, tp, lra = ebur128(out)
    rep = dict(video=dict(codec=v["codec_name"], profile=v.get("profile"), size="%sx%s" % (v["width"], v["height"]), pix_fmt=v["pix_fmt"],
                          fps=v["r_frame_rate"], frames=int(v.get("nb_frames", 0)), colorspace=v.get("color_space"), range=v.get("color_range")),
               audio=dict(codec=a["codec_name"], rate=a["sample_rate"], channels=a["channels"], bitrate=a.get("bit_rate")),
               duration=float(j["format"]["duration"]), expect_duration=expect_dur, expect_frames=expect_frames,
               size_mb=round(int(j["format"]["size"]) / 1e6, 2), loudness=dict(integrated_lufs=lufs, true_peak_dbfs=tp, lra=lra))
    return rep


# ============================================================================ wall colour match
def match_walls(clips, args):
    """measure the wall colour of every clip (flat dark pixels in the upper part of 5 frames) and give every clip whose wall differs from
    the common target (median of the clips, or --wall-target) a selective gain (look.py wall_src / wall_dst)"""
    walls = []
    for c in clips:
        frames = decode_frames(c["path"], c["w"], c["h"])
        idx = np.linspace(0, len(frames) - 1, 5).astype(int)
        w, npx = lk.measure_wall([lk.split_frame(frames[i], c["w"], c["h"]) for i in idx])
        c["wall"] = w
        walls.append(w)
        del frames
    if args.wall_target:
        target = tuple(float(x) / 255.0 for x in args.wall_target.split(","))
    else:
        target = tuple(float(x) for x in np.median(np.array(walls), axis=0))
    for c in clips:
        c["wall_dst"] = target
        dmax = max(abs(a - b) for a, b in zip(c["wall"], target)) * 255.0
        c["wall_src"] = c["wall"] if dmax > 2.5 else None
        log("clip %d wall %s -> target %s  (%s)" % (c["n"], tuple(round(x * 255) for x in c["wall"]), tuple(round(x * 255) for x in target),
                                                    "gain applied" if c["wall_src"] else "already matched"))


# ============================================================================ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clips", required=True, help="comma separated clip files, in order")
    ap.add_argument("--overlay", default=None, help="alpha overlay (overlay.mov); skipped with a note if missing")
    ap.add_argument("--lines", default=LINES_S04, help="lines file (lines_S04_final.json): the 12 spoken lines, entries n, ar, en; one clip per entry, in order")
    ap.add_argument("--out", default=os.path.join(HERE, "out", "final.mp4"))
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    # trimming
    ap.add_argument("--pad-in", type=float, default=0.12, help="seconds kept before the first speech (S04 default 0.12; pilot 0.10)")
    ap.add_argument("--pad-out", type=float, default=0.15, help="seconds kept after the last speech (S04 default 0.15; pilot 0.12)")
    ap.add_argument("--silence-db", type=float, default=-45.0, help="only with --vad silencedetect")
    ap.add_argument("--vad", choices=["adaptive", "silencedetect"], default="adaptive", help="speech detection: adaptive level VAD (S04, clips with room noise in the pads) or the pilot's silencedetect")
    ap.add_argument("--vad-rel", type=float, default=6.0, help="adaptive VAD: speech = 10th-percentile level + this many dB")
    ap.add_argument("--speed", type=float, default=1.0, help="the given clips were retimed this many times faster than the clips the phrases file spans refer to (build_s04.sh --speed 1.1)")
    # framing
    ap.add_argument("--zoom-a", type=float, default=1.00)
    ap.add_argument("--zoom-b", type=float, default=1.08)
    ap.add_argument("--push", type=float, default=0.03, help="slow push-in per clip (zoom added over the clip)")
    ap.add_argument("--face", default=None, metavar="HEAD_TOP,EYES,MOUTH,CHIN",
                    help="legacy: one fixed face geometry (fractions of the source height) for ALL clips; implies --no-track")
    ap.add_argument("--no-track", action="store_true", help="do not measure each clip's head (v1 behaviour: alternate 100 %%/108 %%, fixed face constants)")
    ap.add_argument("--target-head", type=float, default=framing.TARGET_HEAD, help="common on-screen head height (hair tip to chin, fraction of the height)")
    ap.add_argument("--target-chin", type=float, default=framing.TARGET_CHIN)
    ap.add_argument("--chin-limit", type=float, default=framing.CHIN_LIMIT, help="95th percentile of the chin line must stay above this (card top is ~0.41)")
    ap.add_argument("--top-min", type=float, default=framing.TOP_MIN, help="room kept above the hair tips")
    ap.add_argument("--follow", type=float, default=0.6, help="gain of the slow vertical/horizontal follow that cancels head drift (0 = locked off)")
    ap.add_argument("--flip", default="", help="clip numbers to mirror horizontally (e.g. 1,3,5) so the bookshelf stays on the same side across the cuts")
    ap.add_argument("--no-wall-match", action="store_true", help="do not colour-match the wall of the clips to one target")
    ap.add_argument("--wall-target", default=None, metavar="R,G,B", help="wall colour (0-255) to match to; default = median wall colour of the clips")
    ap.add_argument("--fps-mode", choices=["hold", "blend"], default="hold", help="24->30 fps: hold nearest source frame (exact lip-sync) or blend")
    # look
    ap.add_argument("--no-look", action="store_true", help="plain Lanczos + framing only (the 'before')")
    ap.add_argument("--sharpen", type=float, default=None)
    ap.add_argument("--grain", type=float, default=None)
    ap.add_argument("--vignette", type=float, default=None)
    ap.add_argument("--warm", type=float, default=None)
    ap.add_argument("--upscaled-sharpen-factor", type=float, default=0.5, help="sharpen multiplier for inputs that are already 1080x1920")
    ap.add_argument("--seed", type=int, default=11)
    # audio
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--tp", type=float, default=-1.5)
    ap.add_argument("--pre-comp", action="store_true", help="gentle compressor + limiter on the program audio BEFORE loudnorm (ElevenLabs voice has a higher peak-to-loudness ratio than HeyGen audio, so -14 LUFS at TP -1.5 is otherwise out of reach)")
    ap.add_argument("--room-tone", type=float, default=-60.0, help="dBFS RMS of the room tone bed (use 'none' via --no-room-tone)")
    ap.add_argument("--no-room-tone", action="store_true")
    ap.add_argument("--level-match", dest="level_match", action="store_true", default=True)
    ap.add_argument("--no-level-match", dest="level_match", action="store_false")
    ap.add_argument("--level-match-max", type=float, default=3.0)
    ap.add_argument("--floor-match", action="store_true", help="opt-in: add noise under clips whose room-noise floor is >4 dB below the median floor of all clips (the re-recorded S04 lines 5 / 10 are ~15 dB quieter than the other ten), so the background hiss does not drop out and return at the joins; speech untouched")
    # overlay / captions
    ap.add_argument("--overlay-matrix", default="bt709", help="matrix the overlay.mov was encoded with if it is untagged")
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--no-burn-all", action="store_true", help="v3d: cues + .srt sidecars are still written, but NOTHING is burned into the picture")
    ap.add_argument("--burn-lang", choices=["ar", "en"], default="ar", help="language of the burned-in captions (sidecars: always both)")
    ap.add_argument("--caption-font", default=None, help="default: Noto Sans Arabic (ar) / Inter (en)")
    ap.add_argument("--caption-fs", type=int, default=60)
    ap.add_argument("--watermark", default="", help="small red banner at the top of every frame (stand-in / dry-run builds)")
    ap.add_argument("--caption-y", type=float, default=0.76, help="BOTTOM edge of the caption block as a fraction of the height (captions.py semantics); "
                    "0.76 -> a two-line block spans about 66-76 %%, under the explainer card and above the platform buttons")
    ap.add_argument("--timeline", default="", help="v3: timeline_s04.json (beat modes) - needed with --panel-dy to place the captions per beat")
    ap.add_argument("--panel-dy", type=int, default=0, help="v3: the explainer card is drawn this many px lower (lower-third layout). >0: captions of PANEL beats are lifted to --caption-y-panel, "
                    "captions of full-frame beats stay at --caption-y")
    ap.add_argument("--caption-y-panel", type=float, default=0.62, help="v3: BOTTOM edge (fraction of the height) of the caption block while the presenter + lower-third card are on screen "
                    "(0.62 -> a two-line block spans about 52-62 %%, on his chest: below the chin line 43.8 %%, above the card at 66.8 %%)")
    ap.add_argument("--phrases", default=os.path.join(HERE, "phrases_s04.json"), help="per-line phrase split (Arabic + English) used for the caption cues")
    ap.add_argument("--no-burn-clips", default="", help="clip numbers whose captions are NOT burned in; they stay in the SRT sidecars (S04: none, line 15 is captioned over the end card)")
    ap.add_argument("--overlay-grain", type=float, default=1.0, help="grain on the overlay layer (0 = off), scale 1.0 = same level as the presenter's grain")
    ap.add_argument("--overlay-grain-strength", type=int, default=5, help="ffmpeg noise strength (1-100) before the 0.6 px softening")
    ap.add_argument("--overlay-grain-soft", type=float, default=0.6)
    ap.add_argument("--caption-shadow", type=int, default=2)
    # encode
    ap.add_argument("--tail", type=float, default=0.0, help="hold the last frame (end card) this many seconds after the last clip; the overlay must be planned with the same plan_timeline.py --tail; room tone is added to the audio")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--base-only", action="store_true", help="stop after the graded base video (no overlay/captions)")
    ap.add_argument("--reuse-work", action="store_true", help="reuse base.mkv / audio.wav in the work dir (iterate on captions/overlay/encode only)")
    ap.add_argument("--analyze-only", action="store_true", help="only trim analysis: print/write durations.json and stop")
    args = ap.parse_args()
    if args.no_room_tone:
        args.room_tone = None
    global VAD_MODE, VAD_REL_DB
    VAD_MODE, VAD_REL_DB = args.vad, args.vad_rel
    # the tail is a whole number of frames (the wrapper passes e.g. 1.533 = 3-decimal rounding of 46 frames): the tpad, the room-tone tail and the expected
    # frame count must all agree, otherwise the audio ends 16 samples before the last video frame and '-shortest' drops that frame (found in the first dry run)
    args.tail = round(max(0.0, args.tail) * FPS) / FPS

    if args.face:
        ht, ey, mo, ch = [float(x) for x in args.face.split(",")]
        framing.set_face(head_top=ht, eyes=ey, mouth=mo, chin=ch)
        args.no_track = True
    flips = set(int(x) for x in args.flip.replace(" ", "").split(",") if x)
    skip_burn = set(int(x) for x in args.no_burn_clips.replace(" ", "").split(",") if x)
    if args.no_track:
        log("face geometry assumed for ALL clips (source fractions): %s" % framing.FACE)
    out = os.path.abspath(args.out)
    out_dir = os.path.dirname(out)
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(out)[0]
    workdir = args.workdir or os.path.join(out_dir, "work_" + os.path.basename(stem))
    os.makedirs(workdir, exist_ok=True)

    paths = [os.path.abspath(p) for p in args.clips.split(",") if p.strip()]
    for p in paths:
        if not os.path.exists(p):
            sys.exit("missing clip: " + p)
    lines = json.load(open(args.lines, encoding="utf-8")) if args.lines and os.path.exists(args.lines) else []
    if lines and len(lines) != len(paths):
        sys.exit("%d clips but %d lines in %s (n = %s): one clip per spoken line, in that order" % (len(paths), len(lines), args.lines, ",".join(str(l["n"]) for l in lines)))

    # ---- a. analysis + trimming --------------------------------------------------
    t0 = time.time()
    clips, start = [], 0.0
    for i, p in enumerate(paths):
        pr = probe(p)
        if not pr["has_audio"]:
            sys.exit("clip has no audio: " + p)
        if pr["rng"] == "pc":
            log("warning: %s is full range; treated as limited range" % p)
        dur = max(pr["vdur"], pr["adur"])
        sw = speech_window(p, pr["adur"] or dur, args.pad_in, args.pad_out, args.silence_db)
        ts, te = sw["trim"]
        nfr = max(1, int(round((te - ts) * FPS)))
        nline = lines[i]["n"] if lines else i + 1            # the pack's line number (12-line video: 1,3,4,5,6,7,8,9,10,13,14,15)
        c = dict(n=nline, path=p, w=pr["w"], h=pr["h"], fps=pr["fps"], ts=ts, te=ts + nfr / FPS, frames=nfr, duration=nfr / FPS,
                 speech=sw["speech"], voiced=sw["voiced"], start=start, src_dur=dur, flip=nline in flips)
        c["sp_rel"] = (c["speech"][0] - ts, min(c["speech"][1] - ts, c["duration"]))
        if args.no_track:
            c["plan"] = framing.clip_plan(i, args.zoom_a, args.zoom_b, args.push)
        else:
            import measure_face
            c["track"] = measure_face.track_clip(p)
            c["plan"] = framing.plan_from_track(c["track"], ts, nfr, FPS, c["w"], c["h"], index=i, push=args.push, target_head=args.target_head,
                                                target_chin=args.target_chin, chin_limit=args.chin_limit, top_min=args.top_min,
                                                follow=args.follow, flip=c["flip"])
        start += c["duration"]
        clips.append(c)
        sm = c["plan"].get("summary")
        log("clip %d: %s  speech %.3f-%.3f  trim %.3f-%.3f  -> %d frames = %.3f s  %s" % (
            nline, os.path.basename(p), sw["speech"][0], sw["speech"][1], ts, te, nfr, c["duration"],
            ("zoom %.3f->%.3f  head %.3f  top %.3f  chin med %.3f p95 %.3f max %.3f  mouth max %.3f%s" % (
                sm["z0"], sm["z1"], sm["head_h"], sm["top_p5"], sm["chin_med"], sm["chin_p95"], sm["chin_max"], sm["mouth_max"], "  FLIPPED" if c["flip"] else ""))
            if sm else "[%s %.2f..%.2f]" % ("punch" if c["plan"]["punch"] else "wide", c["plan"]["z0"], c["plan"]["z1"])))
    total_frames = sum(c["frames"] for c in clips)
    total = total_frames / FPS
    durations = [round(c["duration"], 4) for c in clips]
    if args.no_track:
        face = [dict(n=c["n"], start=framing.face_lines(c["plan"], 0, c["w"], c["h"]), end=framing.face_lines(c["plan"], 1, c["w"], c["h"])) for c in clips]
        chin = max(max(f["start"]["chin"], f["end"]["chin"]) for f in face)
        mouth_max = max(max(f["start"]["mouth"], f["end"]["mouth"]) for f in face)
        chin_p99 = chin
    else:
        chin = max(c["plan"]["summary"]["chin_max"] for c in clips)
        mouth_max = max(c["plan"]["summary"]["mouth_max"] for c in clips)
        chin_p99 = max(float(np.percentile(c["plan"]["screen"][:, 3], 99)) for c in clips)
    ptm = round(chin_p99 + (0.02 if args.no_track else 0.006), 3)
    meta = dict(fps=FPS, width=OUT_W, height=OUT_H, durations=durations, frames=[c["frames"] for c in clips], total=round(total, 4),
                durations_arg=",".join("%.4f" % d for d in durations),
                face_safe=dict(chin_bottom=round(chin, 4), chin_p99=round(chin_p99, 4), mouth_max=round(mouth_max, 4), panel_top_min=ptm,
                               panel_top_min_px=int(math.ceil(ptm * OUT_H)),
                               panel_top_min_by_clip=[round(float(np.percentile(c["plan"]["screen"][:, 3], 99)) + 0.006, 3) if "screen" in c["plan"] else None for c in clips],
                               caption_band=[round(args.caption_y - 0.10, 2), args.caption_y],
                               note="keep opaque overlay graphics below panel_top_min x height (chin line of every clip, 99th percentile, + 0.6 %) or they hide the lips/chin"),
                clips=[dict(n=c["n"], src=c["path"], trim_start=round(c["ts"], 4), trim_end=round(c["te"], 4), speech_start=round(c["speech"][0], 4),
                            speech_end=round(c["speech"][1], 4), duration=round(c["duration"], 4), frames=c["frames"],
                            start=round(c["start"], 4), framing=c["plan"].get("summary") or ("punch" if c["plan"]["punch"] else "wide"),
                            flipped=c["flip"]) for c in clips])
    print(json.dumps(dict(durations=durations, total=meta["total"], durations_arg=meta["durations_arg"])))
    # --reuse-work: keep what the full run measured (audio / wall match) instead of dropping it from durations.json
    prev = os.path.join(out_dir, "durations.json")
    if args.reuse_work and os.path.exists(prev):
        try:
            old_meta = json.load(open(prev))
            for k in ("audio", "wall_match"):
                if k in old_meta:
                    meta[k] = old_meta[k]
        except Exception:
            pass
    with open(prev, "w") as f:
        json.dump(meta, f, indent=1)

    if args.analyze_only:
        return

    # ---- b-d. picture --------------------------------------------------------------
    p = lk.NONE if args.no_look else lk.Look()
    over = {k: v for k, v in dict(sharpen=args.sharpen, grain=args.grain, vignette=args.vignette, warm=args.warm).items() if v is not None}
    if over and not args.no_look:
        p = lk.replace_look(p, **over)
    base = os.path.join(workdir, "base.mkv")
    reuse = args.reuse_work and os.path.exists(base) and os.path.exists(os.path.join(workdir, "audio.wav"))
    if reuse:
        log("reusing base.mkv and audio.wav from %s" % workdir)
    else:
        if not args.no_look and not args.no_wall_match:
            match_walls(clips, args)
            meta["wall_match"] = dict(target=[round(x * 255, 1) for x in clips[0]["wall_dst"]] if clips[0].get("wall_dst") else None,
                                      clips=[dict(n=c["n"], wall=[round(x * 255, 1) for x in c["wall"]], corrected=c.get("wall_src") is not None) for c in clips])
        log("rendering %d frames with %d workers ..." % (total_frames, args.jobs))
        render_base(clips, args, p, base)
        log("base done in %.0fs" % (time.time() - t0))

    # ---- f. audio ---------------------------------------------------------------------
    if reuse:
        audio = os.path.join(workdir, "audio.wav")
    else:
        audio, ainfo = build_audio(clips, args, workdir)
        meta["audio"] = dict(ainfo, gains_db=[round(c["gain_db"], 2) for c in clips], clip_lufs=[round(c["lufs"], 1) if c["lufs"] else None for c in clips],
                             room_tone_db=args.room_tone)

    if args.base_only:
        run(["ffmpeg", "-v", "error", "-y", "-i", base, "-i", audio, "-c:v", "libx264", "-crf", str(args.crf), "-preset", "fast", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", out])
        print(json.dumps(dict(out=out)))
        return

    # ---- e. captions + sidecars -----------------------------------------------------------
    ass = None
    cues = []
    if lines and not args.no_captions:
        from PIL import ImageFont
        font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", args.caption_fs)
        phrases = json.load(open(args.phrases, encoding="utf-8")) if args.phrases and os.path.exists(args.phrases) else []
        cues = phrase_cues(clips, lines, phrases, font, OUT_W * 0.68 * 0.98, speed=args.speed)
        write_sidecars(cues, stem)
        burn = burn_list(cues, font, OUT_W * 0.68 * 0.98, skip_burn, args.burn_lang)
        if args.burn_lang == "ar":              # width check with the real shaping engine (raqm): more than 2 lines of the 68 % column would leave the caption band
            afont = ImageFont.truetype(AR_FONT_FILE, args.caption_fs, layout_engine=ImageFont.Layout.RAQM)
            for (a, b, t) in burn:
                w = afont.getlength(t, direction="rtl", language="ar")
                if w > 2 * OUT_W * 0.68 * 0.92:
                    log("WARNING: caption %.2f-%.2f is %d px wide (> 2 lines of the safe column): %s" % (a, b, w, t))
        ass = None if args.no_burn_all else make_ass(burn, workdir, args)
        for cu in cues:
            log("  cue clip %2d  %6.2f-%6.2f  %-48s %s%s" % (cu["clip"], cu["start"], cu["end"], cu["ar"], cu["en"], "   [not burned]" if cu["clip"] in skip_burn else ""))
        log("captions: %d cues, %d burned (%s)" % (len(cues), len(burn), ass))
        meta["captions"] = [dict(clip=cu["clip"], start=round(cu["start"], 3), end=round(cu["end"], 3), en=cu["en"], ar=cu["ar"], burned=(cu["clip"] not in skip_burn) and not args.no_burn_all) for cu in cues]
        meta["caption_span_source"] = {str(c["n"]): c.get("span_source") for c in clips}
    overlay = args.overlay if args.overlay and os.path.exists(args.overlay) else None
    if args.overlay and not overlay:
        log("note: overlay %s does not exist yet - building the video without it" % args.overlay)
    if overlay:
        ovp = probe(overlay)
        ovd = ovp["vdur"]
        log("overlay: %dx%d %.2f fps, %.3f s (video %.3f s)%s" % (ovp["w"], ovp["h"], ovp["fps"], ovd, total,
            "  WARNING duration mismatch" if abs(ovd - total - max(0.0, args.tail)) > 0.1 else ""))
        if ovp["matrix"] not in ("unknown", "unspecified"):
            args.overlay_matrix = {"bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "bt470bg"}.get(ovp["matrix"], "bt709")
        else:
            log("note: overlay is not colour-tagged, assumed %s" % args.overlay_matrix)
    log("final encode ...")
    out_frames = total_frames + int(round(max(0.0, args.tail) * FPS))
    final_encode(base, overlay, ass, audio, out, args, out_frames)
    rep = verify(out, out_frames, out_frames / FPS)
    meta["verify"] = rep
    with open(os.path.join(out_dir, "durations.json"), "w") as f:
        json.dump(meta, f, indent=1)
    log(json.dumps(rep, indent=1))
    log("done in %.0fs -> %s" % (time.time() - t0, out))
    if not args.keep_work:
        shutil.rmtree(workdir, ignore_errors=True)
    print(json.dumps(dict(out=out, durations_json=os.path.join(out_dir, "durations.json"))))


if __name__ == "__main__":
    main()
