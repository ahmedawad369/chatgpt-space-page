"""`avwatch watch`: video -> evidence report + images.

One decode pass at reduced resolution gives a YuNet face track, a mouth-region motion feature, face-region and full-frame
frame differences.  From those: lip-sync proxy (mouth motion vs speech-band loudness, lag scan with a circular-shift null),
face freeze, hard cuts (ffmpeg scene filter + frame-difference spikes), plus the ffmpeg measures (freeze/black/loudness).
Images: contact sheet, face+mouth strip, 6 large frames for reading text.  Optional: RapidOCR text, SyncNet.

It measures; it never claims to see quality.  Lag sign: lag > 0 means the MOUTH moves AFTER the sound.
"""
import concurrent.futures as cf
import math
import os
import re
import subprocess
import time

import numpy as np

from . import __version__
from . import measures
from .common import (MODELS, ROOT, YUNET, UserError, Timer, check_out_dir, decode_audio, jdump, log, mmss, need_file, probe,
                     safe_stem, span)

LONG_SIDE = 960                 # analysis resolution: long side
MAX_ANALYZE_S = 180.0           # all gray frames are held in memory: cap the analysed length
RAPID_ROOT = os.path.join(MODELS, "rapidocr")
SYNCNET_DIR = os.path.join(MODELS, "syncnet_v2")
SYNCNET_PT = os.path.join(SYNCNET_DIR, "syncnet_v2.model")
SYNCNET_ST = os.path.join(SYNCNET_DIR, "syncnet_v2.safetensors")
SYNCNET_SHA256 = "961e8696f888fce4f3f3a6c3d5b3267cf5b343100b238e79b2659bff2c605442"

# bands for the "verdict" on mouth/audio coupling (z against a circular-shift null)
Z_COUPLED, Z_WEAK, Z_INCONCLUSIVE = 5.0, 3.0, 2.0


def _cv2():
    import cv2
    return cv2


def analysis_size(info):
    w, h = info["w"], info["h"]
    if h >= w:
        H = LONG_SIDE
        W = int(round(LONG_SIDE * w / h / 2)) * 2
    else:
        W = LONG_SIDE
        H = int(round(LONG_SIDE * h / w / 2)) * 2
    return max(W, 64), max(H, 64)


# --------------------------------------------------------------------------- frame pass
def read_frames(path, W, H, limit_s=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if limit_s:
        cmd += ["-t", f"{limit_s}"]
    cmd += ["-i", path, "-an", "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-fps_mode", "passthrough", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=W * H * 3 * 8)
    n = W * H * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
    finally:
        p.stdout.close()
        p.wait()


class FaceTracker:
    """YuNet with ROI re-detection around the previous box (about 2x cheaper than full-frame detection every frame)."""
    def __init__(self, W, H):
        cv2 = _cv2()
        if not os.path.exists(YUNET):
            raise UserError(f"face detector model not found: {YUNET} (set AVWATCH_YUNET to a YuNet onnx file)")
        self.W, self.H = W, H
        self.det = cv2.FaceDetectorYN.create(YUNET, "", (W, H), 0.6, 0.3, 50)
        self.last = None

    def __call__(self, fr):
        faces = None
        if self.last is not None:
            x, y, w, h = self.last[:4]
            cx, cy, s = x + w / 2, y + h / 2, max(w, h) * 1.1
            x0, x1 = int(max(0, cx - s)), int(min(self.W, cx + s))
            y0, y1 = int(max(0, cy - s)), int(min(self.H, cy + s))
            roi = np.ascontiguousarray(fr[y0:y1, x0:x1])
            if roi.shape[0] > 8 and roi.shape[1] > 8:
                self.det.setInputSize((roi.shape[1], roi.shape[0]))
                _, f = self.det.detect(roi)
                if f is not None and len(f):
                    f = f.copy()
                    f[:, 0] += x0
                    f[:, 1] += y0
                    f[:, 4:14:2] += x0
                    f[:, 5:14:2] += y0
                    faces = f
        if faces is None:
            self.det.setInputSize((self.W, self.H))
            _, faces = self.det.detect(fr)
        if faces is None or len(faces) == 0:
            self.last = None
            return None
        self.last = max(faces, key=lambda r: r[2] * r[3])
        return self.last


def mouth_crop(gray, lm):
    """Roll-levelled, scale-normalised 64x40 crop centred on the mouth (cancels head translation/size/roll)."""
    cv2 = _cv2()
    re_, le, rm, lmm = lm[0:2], lm[2:4], lm[6:8], lm[8:10]
    c = (rm + lmm) / 2
    iod = max(np.linalg.norm(le - re_), 8.0)
    ang = math.degrees(math.atan2(le[1] - re_[1], le[0] - re_[0]))
    M = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), ang, 64.0 / (1.1 * iod))
    M[0, 2] += 32 - c[0]
    M[1, 2] += 20 - c[1]
    return cv2.warpAffine(gray, M, (64, 40), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def analyze(path, info, card=None):
    """One decode pass. card=(row0,row1) fractions of the height enables card-state tracking (template specific)."""
    cv2 = _cv2()
    from scipy.ndimage import median_filter
    W, H = analysis_size(info)
    cap_s = MAX_ANALYZE_S if (info["duration"] or 0) > MAX_ANALYZE_S else None
    tr = FaceTracker(W, H)
    grays, boxes, lms = [], [], []
    for fr in read_frames(path, W, H, cap_s):
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        f = tr(fr)
        grays.append(g)
        if f is None:
            boxes.append([np.nan] * 4)
            lms.append([np.nan] * 10)
        else:
            boxes.append(list(f[:4]))
            lms.append(list(f[4:14]))
    n = len(grays)
    if n < 2:
        raise UserError("video has fewer than 2 decodable frames: nothing to analyse")
    boxes, lms = np.array(boxes, float), np.array(lms, float)
    found = ~np.isnan(boxes[:, 0])
    fps = info["fps"] or 25.0
    face_ok = bool(found.sum() >= max(3, 0.05 * n))
    idx = np.arange(n)

    def fill(a):
        a = a.copy()
        for c in range(a.shape[1]):
            ok = ~np.isnan(a[:, c])
            if ok.any():
                a[:, c] = np.interp(idx, idx[ok], a[ok, c])
        return a

    if face_ok:
        boxes_f, lms_f = fill(boxes), fill(lms)
        lms_s = median_filter(lms_f, size=(5, 1), mode="nearest")     # zero-lag smoothing (an EMA would fake a sync offset)
        crops = np.zeros((n, 40, 64), np.float32)
        for i in range(n):
            crops[i] = mouth_crop(grays[i], lms_s[i])
        cen = crops[:, 10:34, 16:48]
        mouth_motion = np.r_[0, np.abs(np.diff(crops, axis=0)).mean(axis=(1, 2))]
        mouth_dark = (cen < 0.5 * np.median(cen.mean(axis=(1, 2)))).mean(axis=(1, 2))
        mouth_std = cen.std(axis=(1, 2))
    else:
        boxes_f = np.zeros((n, 4))
        lms_s = np.zeros((n, 10))
        crops = np.zeros((n, 40, 64), np.float32)
        mouth_motion = mouth_dark = mouth_std = np.zeros(n)
    full_diff, face_diff, card_diff = np.zeros(n), np.zeros(n), np.zeros(n)
    card_thumb = np.zeros((n, 24, 48), np.float32)
    if card:
        r0, r1 = int(card[0] * H), int(card[1] * H)
        c0, c1 = int((card[0] + 0.025) * H), int((card[1] - 0.02) * H)
    for i in range(n):
        if card:
            card_thumb[i] = cv2.resize(grays[i][c0:c1], (48, 24), interpolation=cv2.INTER_AREA)
        if i == 0:
            continue
        d = cv2.absdiff(grays[i], grays[i - 1])
        full_diff[i] = d.mean()
        if card:
            card_diff[i] = d[r0:r1].mean()
        if face_ok:
            x, y, w, h = boxes_f[i]
            x0, y0 = int(max(0, x)), int(max(0, y))
            x1, y1 = int(min(W, x + w)), int(min(H, y + h))
            face_diff[i] = d[y0:y1, x0:x1].mean() if x1 > x0 and y1 > y0 else 0
    return dict(n=n, fps=fps, found=found, face_ok=face_ok, boxes=boxes_f, lms=lms_s, mouth_motion=mouth_motion, mouth_dark=mouth_dark,
                mouth_std=mouth_std, full_diff=full_diff, card_diff=card_diff, face_diff=face_diff, scale=info["w"] / W, crops=crops,
                card_thumb=card_thumb, W=W, H=H, capped=cap_s is not None, analysed_s=n / fps)


def runs_from_mask(mask, fps, min_len_s):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if (j - i) / fps >= min_len_s:
                out.append([round(i / fps, 2), round(j / fps, 2)])
            i = j
        else:
            i += 1
    return out


def card_states(an, settle_s=0.25, settle_thr=0.8, new_thr=3.0, min_gap_s=0.5):
    """settled states of an on-screen card interior (template-specific; needs --card-region)"""
    th, fps, n = an["card_thumb"], an["fps"], an["n"]
    if not th.any():
        return []
    step = np.r_[0, np.abs(np.diff(th, axis=0)).mean(axis=(1, 2))]
    k = max(2, int(settle_s * fps))
    kept, ref, last_t = [], None, -9.0
    for i in range(k, n):
        if step[i - k + 1:i + 1].max() > settle_thr:
            continue
        if ref is None or np.abs(th[i] - ref).mean() > new_thr:
            if i / fps - last_t >= min_gap_s:
                kept.append(round(i / fps, 2))
                ref, last_t = th[i], i / fps
    return kept


def freeze_in_face(an, thr=0.25, min_s=0.4):
    """avatar frozen while the rest of the frame keeps changing: invisible to the full-frame freezedetect"""
    if not an["face_ok"]:
        return []
    return runs_from_mask((an["face_diff"] < thr) & an["found"], an["fps"], min_s)


def diff_cuts(an, min_gap_s=0.3):
    """hard cuts as one-frame spikes of the full-frame difference: catches same-avatar seams the ffmpeg scene filter misses.
    A cut frame must (a) exceed 2.5 grey levels, (b) be >= 2.2x both neighbours, (c) be >= 3x the local (+-12 frames) median.
    Validated on voice/avatar6 (seams 20.24/25.44/30.40 s found; the ones inside a frozen span are invisible by definition)."""
    d = an["full_diff"]
    fps = an["fps"]
    out, last = [], -9.0
    for i in range(1, len(d) - 1):
        if d[i] < 2.5:
            continue
        adj = max(d[i - 1], d[i + 1])
        loc = float(np.median(d[max(0, i - 12):i + 13]))
        if d[i] >= 2.2 * adj and d[i] >= 3.0 * max(loc, 0.3) and i / fps - last >= min_gap_s:
            fd = float(max(an["face_diff"][max(0, i - 1):i + 2])) if an["face_ok"] else 0.0
            kind = "cut" if (d[i] >= 15 or fd >= 15) else ("possible" if (not an["face_ok"] or fd >= 5.0) else "overlay")
            out.append((round(i / fps, 2), round(float(d[i]), 1), kind, round(fd, 1)))
            last = i / fps
    return out


def merge_runs(runs, gap=0.06):
    out = []
    for a, b in sorted(runs):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


# --------------------------------------------------------------------------- audio <-> mouth
def audio_envelope(wav16, fps, n):
    from scipy.signal import butter, sosfilt
    x = wav16.astype(np.float64)
    sos = butter(4, [100, 3500], btype="band", fs=16000, output="sos")
    xb = sosfilt(sos, x)
    half = int(16000 / fps / 2)
    env = np.empty(n)
    for i in range(n):
        c = int(i / fps * 16000)
        seg = xb[max(0, c - half):c + half + 1]
        env[i] = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-6) if len(seg) else -120
    return env


def zs(a):
    a = np.asarray(a, float)
    return (a - a.mean()) / (a.std() + 1e-9)


def lag_scan(feat, env, fps, max_lag_s=0.4):
    ml = int(round(max_lag_s * fps))
    lags = np.arange(-ml, ml + 1)
    f, e = zs(feat), zs(env)
    cs = []
    for L in lags:
        if L >= 0:
            a, b = f[L:], e[:len(e) - L]
        else:
            a, b = f[:L], e[-L:]
        cs.append(float(np.mean(a * b)))
    return lags, np.array(cs)


def sync_report(an, env, seed=0):
    fps, n = an["fps"], min(an["n"], len(env))
    k = np.ones(3) / 3
    fs, es = np.convolve(an["mouth_motion"][:n], k, "same"), np.convolve(env[:n], k, "same")
    lags, cs = lag_scan(fs, es, fps)
    pk = int(np.argmax(cs))
    best = int(lags[pk])
    rng = np.random.default_rng(seed)
    nulls = []
    lo, hi = int(2 * fps), n - int(2 * fps)
    if hi > lo:
        for _ in range(300):
            s = int(rng.integers(lo, hi))
            nulls.append(lag_scan(fs, np.roll(es, s), fps)[1].max())
    nulls = np.array(nulls) if nulls else np.array([0.0, 0.0])
    z = float((cs[pk] - nulls.mean()) / (nulls.std() + 1e-9))
    return dict(best_lag_frames=best, best_lag_ms=round(1000 * best / fps), peak_corr=round(float(cs[pk]), 3),
                corr_at_lag0=round(float(cs[list(lags).index(0)]), 3), null_mean=round(float(nulls.mean()), 3),
                null_p99=round(float(np.percentile(nulls, 99)), 3), z=round(z, 1), _curve=(lags, cs))


def speech_vs_mouth(an, env, fps, speech_db_above_floor=18, still_pct=25):
    n = min(an["n"], len(env))
    e = env[:n]
    floor = np.percentile(e, 5)
    speech = e > floor + speech_db_above_floor
    mm = np.convolve(an["mouth_motion"][:n], np.ones(3) / 3, "same")
    if speech.any():
        still = mm < np.percentile(mm[speech], still_pct)
        active = mm > np.percentile(mm[speech], 60)
    else:
        still = active = np.zeros(n, bool)
    return dict(speech_frac=round(float(speech.mean()), 3),
                p_mouth_still_given_speech=round(float((still & speech).sum() / max(speech.sum(), 1)), 3),
                speech_but_mouth_still=runs_from_mask(still & speech, fps, 0.4),
                mouth_moving_in_silence=runs_from_mask(active & ~speech, fps, 0.4)), speech


def windowed_corr(an, env, fps, lag, win_s=4.0, hop_s=2.0, min_face=0.9):
    n = min(an["n"], len(env))
    mm = np.convolve(an["mouth_motion"][:n], np.ones(3) / 3, "same")
    es = np.roll(np.convolve(env[:n], np.ones(3) / 3, "same"), lag)
    out, w, h = [], int(win_s * fps), int(hop_s * fps)
    for s_ in range(0, n - w + 1, max(h, 1)):
        if an["found"][s_:s_ + w].mean() < min_face:
            out.append((round(s_ / fps, 1), None))
            continue
        out.append((round(s_ / fps, 1), round(float(np.mean(zs(mm[s_:s_ + w]) * zs(es[s_:s_ + w]))), 2)))
    return out


def sync_verdict(sr, an, found_pct):
    """plain-language reading; never pass/fail"""
    if not an["face_ok"]:
        return "not assessable", f"no face detected (found in {found_pct:.0f}% of frames): mouth motion cannot be measured (animation, b-roll or back view?)"
    if found_pct < 50:
        return "not assessable", f"face found in only {found_pct:.0f}% of frames: too little mouth data"
    z, lag = sr["z"], sr["best_lag_ms"]
    side = "mouth moves AFTER the sound" if lag > 0 else ("mouth moves BEFORE the sound" if lag < 0 else "no lag")
    if z >= Z_COUPLED:
        v = "coupled"
        t = f"mouth-region motion follows the speech loudness envelope (z={z}, peak corr {sr['peak_corr']}); best lag {lag:+d} ms ({side}; absolute lag is unreliable, +-200 ms between clips that SyncNet scores as matched)"
    elif z >= Z_WEAK:
        v, t = "weakly coupled", f"weak coupling (z={z}, peak corr {sr['peak_corr']}); best lag {lag:+d} ms"
    elif z >= Z_INCONCLUSIVE:
        v, t = "inconclusive", f"inconclusive (z={z}): the mouth feature barely rises above chance"
    else:
        v, t = "not coupled", f"no measurable coupling (z={z}, peak corr {sr['peak_corr']}): the mouth region does not follow the audio envelope; look at the face strip (frozen/hidden mouth, wrong audio, a non-face scene, or just a weak proxy)"
    return v, t


# --------------------------------------------------------------------------- stills
_caps = {}


def grab(path, t, w=None):
    """one full-res frame at time t (cv2 seek, ffmpeg fallback); steps back if t is at/after the last frame"""
    cv2 = _cv2()
    cap = _caps.get(path)
    if cap is None:
        cap = _caps[path] = cv2.VideoCapture(path)
    im = None
    for back in (0.0, 0.3, 0.6, 1.0):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(t - back, 0) * 1000)
        ok, fr = cap.read()
        if ok and fr is not None:
            im = fr
            break
    if im is None:
        for back in (0.0, 0.3, 0.6, 1.0):
            r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(t - back, 0):.3f}", "-i", path, "-frames:v", "1",
                                "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
            if r.stdout:
                im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)
                break
    if im is None:
        return None
    if w:
        im = cv2.resize(im, (w, int(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
    return im


def _font(sz):
    from PIL import ImageFont
    import matplotlib.font_manager as fm
    return ImageFont.truetype(fm.findfont("DejaVu Sans"), sz)


def label(im, text, xy=(4, 4), sz=15, color=(255, 255, 255), bg=(0, 0, 0)):
    from PIL import Image, ImageDraw
    cv2 = _cv2()
    pil = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(pil)
    f = _font(sz)
    b = d.textbbox(xy, text, font=f)
    d.rectangle([b[0] - 3, b[1] - 2, b[2] + 3, b[3] + 2], fill=bg)
    d.text(xy, text, font=f, fill=color)
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def pick_times(info, an, n=24):
    dur = info["duration"]
    ev = [t + 0.1 for t in card_states(an)]
    k = min(len(ev), n // 3)
    ev = [ev[int(i * len(ev) / k)] for i in range(k)] if k else []
    uni = [(i + 0.5) * dur / (n - k) for i in range(n - k)]
    times = sorted(set(round(min(t, max(dur - 0.05, 0)), 2) for t in uni + ev))
    return times, set(round(min(t, max(dur - 0.05, 0)), 2) for t in ev)


def flags_at(t, am, vm, an, fps):
    f = []
    if any(a <= t <= b for a, b in am.get("silences", [])):
        f.append("SIL")
    if any(a <= t <= b for a, b in vm.get("full_frame_freezes", [])):
        f.append("FREEZE")
    if any(a <= t <= b for a, b in vm.get("black_frames", [])):
        f.append("BLACK")
    i = min(int(t * fps), an["n"] - 1)
    if an["face_ok"] and not an["found"][i]:
        f.append("NOFACE")
    return f


def _face_crop(im, an, i, size):
    cv2 = _cv2()
    sc = an["scale"]
    x, y, w, h = an["boxes"][i] * sc
    cx, cy, s_ = x + w / 2, y + h * 0.55, max(w, h) * 0.78
    x0, y0 = int(max(0, cx - s_)), int(max(0, cy - s_))
    x1, y1 = int(min(im.shape[1], cx + s_)), int(min(im.shape[0], cy + s_))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return np.full((size, size, 3), 24, np.uint8)
    return cv2.resize(im[y0:y1, x0:x1], (size, size), interpolation=cv2.INTER_AREA)


def _speech_idx(an, speech, k):
    cand = np.where((speech if speech is not None else True) & an["found"])[0] if an["face_ok"] else np.array([], int)
    if len(cand) == 0:
        cand = np.arange(an["n"])
    return cand[np.linspace(0, len(cand) - 1, k).astype(int)]


def contact_sheet(path, info, an, am, vm, env, speech, out_jpg, n=24, cols=8, tile_w=250, strip_n=12):
    """ONE image, about 2036x1711 (under the ~3.6 MP viewer limit): header / 8x3 frame grid / face strip / audio+mouth timeline"""
    cv2 = _cv2()
    fps, dur = an["fps"], info["duration"]
    times, evset = pick_times(info, an, n)
    tile_h = int(tile_w * info["h"] / info["w"])
    gap = 4
    rows = math.ceil(len(times) / cols)
    W = cols * (tile_w + gap) + gap
    grid = np.full((rows * (tile_h + gap) + gap, W, 3), 24, np.uint8)
    COL = {"SIL": (255, 160, 60), "FREEZE": (60, 60, 255), "BLACK": (60, 60, 255), "NOFACE": (0, 140, 255), "CARD": (0, 220, 255)}
    for k, t in enumerate(times):
        im = grab(path, t, tile_w)
        if im is None:
            continue
        fl = flags_at(t, am, vm, an, fps) + (["CARD"] if t in evset else [])
        im = label(im, f"{t:5.1f}s" + "".join(" " + x for x in fl), (3, 3), 14)
        if fl:
            cv2.rectangle(im, (0, 0), (im.shape[1] - 1, im.shape[0] - 1), COL[fl[0] if fl[0] != "SIL" or len(fl) == 1 else fl[1]], 3)
        r, c = divmod(k, cols)
        y, x = gap + r * (tile_h + gap), gap + c * (tile_w + gap)
        grid[y:y + im.shape[0], x:x + tile_w] = im[:tile_h, :tile_w]
    # face strip
    strip = min(176, (W - gap) // strip_n - gap)
    strip_img = np.full((strip + 22, W, 3), 24, np.uint8)
    if an["face_ok"]:
        for k, i in enumerate(_speech_idx(an, speech, strip_n)):
            im = grab(path, i / fps)
            if im is None:
                continue
            fc = label(_face_crop(im, an, int(i), strip), f"{i / fps:.1f}s", (3, 3), 14)
            xx = gap + k * (strip + gap)
            strip_img[0:strip, xx:xx + strip] = fc
        cv2.putText(strip_img, "face strip (evenly spaced speech moments; look at mouth shape / eyes / artefacts)", (6, strip + 17),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    else:
        cv2.putText(strip_img, "no face detected in this video", (6, strip // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 1)
    # timeline
    TH = 130
    tl = np.full((TH, W, 3), 24, np.uint8)
    px = lambda t: int(gap + t / max(dur, 1e-6) * (W - 2 * gap))
    for a_, b_ in am.get("silences", []):
        cv2.rectangle(tl, (px(a_), 0), (px(b_), TH - 1), (20, 50, 80), -1)
    for a_, b_ in vm.get("full_frame_freezes", []):
        cv2.rectangle(tl, (px(a_), 0), (px(b_), 12), (60, 60, 255), -1)
    sm = lambda v: np.convolve(v, np.ones(5) / 5, "same")
    ts = np.arange(an["n"]) / fps
    for t in times:
        cv2.line(tl, (px(t), 14), (px(t), TH - 16), (90, 150, 90), 1)
    if env is not None and len(env) == an["n"]:
        e = np.clip((sm(env) - env.min()) / (env.max() - env.min() + 1e-9), 0, 1)
        cv2.polylines(tl, [np.c_[[px(t) for t in ts], (TH - 18 - e * (TH - 36)).astype(int)].astype(np.int32)], False, (60, 140, 255), 2)
    if an["face_ok"]:
        mm = np.clip(sm(an["mouth_motion"]) / (np.percentile(sm(an["mouth_motion"]), 98) + 1e-9), 0, 1)
        cv2.polylines(tl, [np.c_[[px(t) for t in ts], (TH - 18 - mm * (TH - 36)).astype(int)].astype(np.int32)], False, (60, 60, 255), 2)
    for t in range(0, int(dur) + 1, 5):
        cv2.putText(tl, f"{t}s", (px(t) + 2, TH - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        cv2.line(tl, (px(t), TH - 16), (px(t), TH - 11), (200, 200, 200), 1)
    cv2.putText(tl, "orange=audio dB (100-3500Hz)  red=mouth-region motion  brown band=silence  red bar=full-frame freeze  green ticks=frames above",
                (6, 11), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (210, 210, 210), 1)
    lufs = am.get("lufs_integrated")
    head_txt = (f"{os.path.basename(path)}  {dur:.1f}s  {info['w']}x{info['h']}@{info['fps']:.0f}  "
                + (f"{lufs:.1f} LUFS  TP {am.get('true_peak_dbfs', 0):.1f}  clip {am.get('clip_samples', 0)}  sil {len(am.get('silences', []))}  "
                   if lufs is not None else "no audio  ")
                + f"face {an['found'].mean() * 100:.0f}%")
    head = label(np.full((46, W, 3), 12, np.uint8), head_txt, (6, 12), 17, bg=(12, 12, 12))
    sheet = np.vstack([head, grid, strip_img, tl])
    cv2.imwrite(out_jpg, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return sheet.shape


def faces_strip(path, info, an, speech, out_jpg, k=10, face_px=200):
    """face crops with the normalised mouth crop (what the motion feature sees, 64x40 upscaled) under each"""
    cv2 = _cv2()
    if not an["face_ok"]:
        return None
    fps = an["fps"]
    idx = _speech_idx(an, speech, k)
    gap = 4
    mw, mh = face_px, int(face_px * 40 / 64)
    W = k * (face_px + gap) + gap
    img = np.full((face_px + mh + 3 * gap + 20, W, 3), 24, np.uint8)
    for j, i in enumerate(idx):
        im = grab(path, i / fps)
        if im is None:
            continue
        x = gap + j * (face_px + gap)
        img[gap:gap + face_px, x:x + face_px] = label(_face_crop(im, an, int(i), face_px), f"{i / fps:.1f}s", (3, 3), 15)
        mc = cv2.resize(np.clip(an["crops"][int(i)], 0, 255).astype(np.uint8), (mw, mh), interpolation=cv2.INTER_CUBIC)
        img[2 * gap + face_px:2 * gap + face_px + mh, x:x + mw] = cv2.cvtColor(mc, cv2.COLOR_GRAY2BGR)
    cv2.putText(img, "top: face crops at speech moments.  bottom: normalised mouth crop (roll-levelled, grey) used for the motion feature",
                (6, img.shape[0] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    cv2.imwrite(out_jpg, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return img.shape


def frames_big(path, info, out_jpg, times, tile_w=540):
    """6 frames, 3x2, for reading on-screen text (long edge ~1.9k px for a 9:16 video)"""
    cv2 = _cv2()
    tiles = []
    for t in times:
        im = grab(path, t, tile_w)
        if im is not None:
            tiles.append(label(im, f"{t:.1f}s", (4, 4), 18))
    if not tiles:
        return None
    th, tw = tiles[0].shape[:2]
    cols = 3
    rows = math.ceil(len(tiles) / cols)
    img = np.full((rows * (th + 4) + 4, cols * (tw + 4) + 4, 3), 24, np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, cols)
        img[4 + r * (th + 4):4 + r * (th + 4) + th, 4 + c * (tw + 4):4 + c * (tw + 4) + tw] = t
    cv2.imwrite(out_jpg, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return img.shape


def plot_sync(an, env, sr, speech, out_png, title=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fps, n = an["fps"], min(an["n"], len(env))
    t = np.arange(n) / fps
    fig, ax = plt.subplots(3, 1, figsize=(14, 7), gridspec_kw={"height_ratios": [2, 2, 1.4]})
    ax[0].plot(t, env[:n], lw=.8, color="#1f77b4")
    ax[0].fill_between(t, env[:n].min(), env[:n], where=speech, alpha=.2)
    ax[0].set_ylabel("audio dB (100-3500Hz)")
    ax[0].set_title(title)
    ax[1].plot(t, an["mouth_motion"][:n], lw=.8, color="#d62728", label="mouth motion")
    ax[1].legend(loc="upper right")
    ax[1].set_ylabel("mouth-region motion")
    lags, cs = sr["_curve"]
    ax[2].plot(lags / fps * 1000, cs, color="#d62728", label=f"peak {sr['peak_corr']} @ {sr['best_lag_ms']} ms (z={sr['z']})")
    ax[2].axvline(0, color="k", lw=.5)
    ax[2].set_xlabel("lag ms  (>0: mouth after sound)  |  top 2 panels: seconds")
    ax[2].legend(fontsize=7)
    ax[2].set_ylabel("corr")
    fig.tight_layout()
    fig.savefig(out_png, dpi=80)
    plt.close(fig)


# --------------------------------------------------------------------------- OCR (aid only)
_ocr = None


def ocr_frames(path, times):
    """RapidOCR with the Arabic PP-OCRv5 mobile recogniser (ONNX). Misreads small/stylised text: treat as a hint."""
    global _ocr
    if not os.path.isdir(RAPID_ROOT):
        raise UserError(f"OCR models not found at {RAPID_ROOT} (see README, 'Models')")
    from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
    if _ocr is None:
        _ocr = RapidOCR(params={"Global.model_root_dir": RAPID_ROOT, "Global.log_level": "warning", "Rec.lang_type": LangRec.ARABIC,
                                "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.MOBILE})
    res = []
    for t in times:
        im = grab(path, t, 1080)
        if im is None:
            continue
        r = _ocr(im)
        res.append(dict(t=round(t, 2), lines=[dict(text=a, score=round(float(b), 2)) for a, b in zip(r.txts or [], r.scores or [])]))
    return res


def dedupe_ocr(res, min_score=0.5):
    seen = {}
    for fr in res:
        for ln in fr["lines"]:
            if ln["score"] < min_score or len(ln["text"].strip()) < 2:
                continue
            k = re.sub(r"\s+", "", ln["text"])
            d = seen.setdefault(k, dict(text=ln["text"], first_t=fr["t"], times=[], best=ln["score"]))
            d["times"].append(fr["t"])
            d["best"] = max(d["best"], ln["score"])
    return sorted(seen.values(), key=lambda d: d["first_t"])


# --------------------------------------------------------------------------- SyncNet (optional)
def _load_syncnet():
    """The Oxford weights are a legacy pickle (torch.load(weights_only=True) cannot read them). So: verify the pinned sha256,
    unpickle ONCE with weights_only=False, write safetensors, and from then on load only the safetensors."""
    import hashlib
    import importlib.util
    import torch
    spec = importlib.util.spec_from_file_location("syncnet_model", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "syncnet_model.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    net = m.S(num_layers_in_fc_layers=1024)
    own = net.state_dict()
    if os.path.exists(SYNCNET_ST):
        from safetensors.torch import load_file
        st = load_file(SYNCNET_ST)
    else:
        if not os.path.exists(SYNCNET_PT):
            raise UserError(f"SyncNet weights not found at {SYNCNET_PT} (see README, 'Models')")
        with open(SYNCNET_PT, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        if h != SYNCNET_SHA256:
            raise UserError(f"SyncNet weights sha256 mismatch ({h}); refusing to unpickle an unknown file")
        st = torch.load(SYNCNET_PT, map_location="cpu", weights_only=False)
        from safetensors.torch import save_file
        save_file({k: v.contiguous() for k, v in st.items()}, SYNCNET_ST)
        log(f"[avwatch] converted SyncNet weights to {SYNCNET_ST}")
    for k, v in st.items():
        own[k].copy_(v)
    net.eval()
    return net


def syncnet_excerpt(path, info, start=0.0, dur=10.0, vshift=15):
    """SyncNet v2 on a ~10 s excerpt (~2 s of CPU per video second).  offset < 0: audio late; conf (LSE-C): matched clips 5-9,
    mismatched 0.8-1.3, frozen face 0.1.  Read conf first."""
    import torch
    cv2 = _cv2()
    from python_speech_features import mfcc
    from scipy.ndimage import median_filter
    torch.set_num_threads(4)
    net = _load_syncnet()
    W, H = analysis_size(info)
    cs = 0.4
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start}", "-t", f"{dur}", "-i", path, "-an", "-vf", f"fps=25,scale={W}:{H}:flags=area",
                           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, bufsize=W * H * 3 * 8)
    frames = []
    while True:
        b = pr.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        frames.append(np.frombuffer(b, np.uint8).reshape(H, W, 3))
    pr.wait()
    n = len(frames)
    if n < 30:
        return dict(error=f"excerpt too short ({n} frames)")
    tr = FaceTracker(W, H)
    boxes = np.array([[np.nan] * 4 if (r := tr(f)) is None else list(r[:4]) for f in frames], float)
    ok = ~np.isnan(boxes[:, 0])
    if ok.mean() < 0.8:
        return dict(error=f"face found in only {ok.mean() * 100:.0f}% of the excerpt frames")
    idx = np.arange(n)
    for c in range(4):
        boxes[:, c] = np.interp(idx, idx[ok], boxes[ok, c])
    cx, cy, bs = boxes[:, 0] + boxes[:, 2] / 2, boxes[:, 1] + boxes[:, 3] / 2, np.maximum(boxes[:, 2], boxes[:, 3]) / 2
    cx, cy, bs = [median_filter(a, size=13, mode="nearest") for a in (cx, cy, bs)]
    ims = np.zeros((n, 224, 224, 3), np.uint8)
    for i, f in enumerate(frames):
        pad = int(bs[i] * (1 + 2 * cs)) + 4
        fp = cv2.copyMakeBorder(f, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(110, 110, 110))
        mx, my, b_ = cx[i] + pad, cy[i] + pad, bs[i]
        ims[i] = cv2.resize(fp[int(my - b_):int(my + b_ * (1 + 2 * cs)), int(mx - b_ * (1 + cs)):int(mx + b_ * (1 + cs))], (224, 224))
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{start}", "-t", f"{dur}", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                       capture_output=True)
    a16 = np.frombuffer(r.stdout, np.int16)
    mf = np.stack(list(zip(*mfcc(a16, 16000)))).astype(np.float32)
    nfr = min(n, mf.shape[1] // 4)
    last = nfr - 5
    imt = torch.from_numpy(ims[:nfr].astype(np.float32)).permute(3, 0, 1, 2)[None]
    cct = torch.from_numpy(mf)[None, None]
    fl, al, bsz = [], [], 20
    with torch.no_grad():
        for i in range(0, last, bsz):
            j = range(i, min(last, i + bsz))
            fl.append(net.forward_lip(torch.cat([imt[:, :, v:v + 5] for v in j], 0)))
            al.append(net.forward_aud(torch.cat([cct[:, :, :, v * 4:v * 4 + 20] for v in j], 0)))
    fl, al = torch.cat(fl), torch.cat(al)
    win = 2 * vshift + 1
    alp = torch.nn.functional.pad(al, (0, 0, vshift, vshift))
    d = torch.stack([torch.nn.functional.pairwise_distance(fl[[i], :].repeat(win, 1), alp[i:i + win, :]) for i in range(len(fl))], 1)
    md = d.mean(1)
    mn, ix = md.min(0)
    off = vshift - ix.item()
    return dict(start_s=start, dur_s=dur, frames=int(nfr), offset_frames=int(off), offset_ms=int(off * 40),
                conf_LSE_C=round(float((md.median() - mn).item()), 2), min_dist_LSE_D=round(float(mn.item()), 2),
                face_found_pct=round(float(ok.mean() * 100), 1))


# --------------------------------------------------------------------------- main
def default_out(path):
    return os.path.join(ROOT, "out", safe_stem(path))


def parse_card_region(s):
    if not s:
        return None
    try:
        a, b = [float(x) for x in s.split(",")]
        assert 0 <= a < b <= 1
        return (a, b)
    except Exception:
        raise UserError("--card-region must look like 0.655,0.89 (two fractions of the frame height, top < bottom)")


def watch(path, out=None, ocr=True, syncnet=False, card_region=None, no_cache=False, write=True, sub=None):
    """`sub`: write into <out>/<sub> (used by `all`)"""
    tm = Timer()
    path = need_file(path, "video file")
    out = check_out_dir(out or default_out(path))
    if sub:
        out = check_out_dir(os.path.join(out, sub))
    card = parse_card_region(card_region) if isinstance(card_region, str) else card_region
    with tm.run("probe"):
        info = probe(path)
    if not info["has_video"]:
        raise UserError(f"{os.path.basename(path)} has no video stream: nothing to watch (use 'listen' for the audio)")
    if info["w"] < 64 or info["h"] < 64:
        raise UserError(f"video is only {info['w']}x{info['h']} px: too small to analyse")
    warns = []
    if (info["duration"] or 0) > MAX_ANALYZE_S:
        warns.append(f"video is {info['duration']:.0f} s: face/sync analysis covers only the first {MAX_ANALYZE_S:.0f} s (memory guard)")
    with tm.run("ffmpeg measures (parallel with frame pass)"):
        pool = cf.ThreadPoolExecutor(max_workers=2)
        fam = pool.submit(measures.audio_measures, path, info)
        fvm = pool.submit(measures.video_measures, path, info)
        t0 = time.time()
        an = analyze(path, info, card)
        am, vm = fam.result(), fvm.result()
        pool.shutdown()
    log(f"[avwatch]   frames analysed: {an['n']} ({an['W']}x{an['H']}), face found {an['found'].mean() * 100:.0f}%")
    fps = an["fps"]
    has_audio = info["has_audio"] and not am.get("no_audio")
    env, speech, sr, svm, win = None, None, None, None, []
    verdict = ("no audio", "the video has no audio stream: nothing to compare the mouth with")
    with tm.run("audio/mouth sync"):
        if has_audio:
            wav16 = decode_audio(path, 16000)
            if np.abs(wav16).max(initial=0) < 1e-4:
                verdict = ("no audio", "audio track is silent: nothing to compare the mouth with")
                has_audio = False
            else:
                env = audio_envelope(wav16, fps, an["n"])
                if an["face_ok"] and an["n"] > int(5 * fps):
                    sr = sync_report(an, env)
                    svm, speech = speech_vs_mouth(an, env, fps)
                    win = windowed_corr(an, env, fps, sr["best_lag_frames"])
                    verdict = sync_verdict(sr, an, float(an["found"].mean() * 100))
                    plot_sync(an, env, sr, speech, os.path.join(out, "sync.png"), title=os.path.basename(path))
                elif not an["face_ok"]:
                    verdict = sync_verdict({"z": 0, "best_lag_ms": 0, "peak_corr": 0}, an, float(an["found"].mean() * 100))
                    svm, speech = speech_vs_mouth(an, env, fps)
                else:
                    verdict = ("not assessable", f"video too short ({info['duration']:.1f} s) for a lag scan with a null (needs more than 5 s)")
                    svm, speech = speech_vs_mouth(an, env, fps)
    with tm.run("images"):
        shp = contact_sheet(path, info, an, am if has_audio else {"no_audio": True}, vm, env, speech, os.path.join(out, "contact_sheet.jpg"))
        fsh = faces_strip(path, info, an, speech, os.path.join(out, "faces.jpg"))
        dur = info["duration"]
        big_t = [round(min((i + 0.5) * dur / 6, max(dur - 0.05, 0)), 2) for i in range(6)]
        bsh = frames_big(path, info, os.path.join(out, "frames_big.jpg"), big_t)
    cards = card_states(an) if card else []
    ocr_res, ocr_lines, ocr_err = None, [], None
    if ocr:
        with tm.run("OCR (RapidOCR, aid only)"):
            try:
                ocr_res = ocr_frames(path, sorted(set(big_t + [t + 0.1 for t in cards[:10]])))
                ocr_lines = dedupe_ocr(ocr_res)
            except UserError as e:
                ocr_err = str(e)
            except Exception as e:
                ocr_err = f"OCR failed: {type(e).__name__}: {e}"
    sn = None
    if syncnet:
        with tm.run("SyncNet (10 s excerpt)"):
            try:
                st = max(0.0, min((info["duration"] - 10) / 2, 20.0)) if info["duration"] > 10 else 0.0
                sn = syncnet_excerpt(path, info, st, min(10.0, info["duration"] - st), 15)
            except UserError as e:
                sn = dict(error=str(e))
            except Exception as e:
                sn = dict(error=f"{type(e).__name__}: {e}")
    # cuts
    cuts = [dict(t=t, source="ffmpeg scene", kind="cut") for t in vm.get("ffmpeg_scene_cuts", [])]
    for t, sc, kind, fd in diff_cuts(an):
        if not any(abs(c["t"] - t) < 0.2 for c in cuts):
            cuts.append(dict(t=t, source=f"frame-diff spike {sc} (face region {fd})", kind=kind))
    cuts.sort(key=lambda c: c["t"])
    # A/V consistency
    av = {}
    a_dur = (info.get("audio") or {}).get("duration")
    v_dur = info.get("video_duration")
    if has_audio and a_dur and v_dur:
        av = dict(audio_s=round(a_dur, 3), video_s=round(v_dur, 3), diff_s=round(a_dur - v_dur, 3),
                  audio_start=info["audio"]["start"], video_start=info["video_start"])
    face_frozen = merge_runs(freeze_in_face(an))
    vm["full_frame_freezes"] = merge_runs(vm.get("full_frame_freezes", []))
    flags = []

    def flag(sev, t, text):
        flags.append(dict(severity=sev, t=t, text=text))
    dur_v = info["duration"] or 0
    for a, b in vm.get("full_frame_freezes", []):
        if b >= dur_v - 0.15 and b - a <= 2.5:
            flag("note", a, f"final hold: picture identical for the last {b - a:.1f} s ({span(a, b)}); fine if it is an intended end card")
        else:
            flag("warn", a, f"full-frame freeze {span(a, b)} ({b - a:.1f} s): picture identical")
    for a, b in vm.get("black_frames", []):
        flag("warn", a, f"black frames {span(a, b)}")
    for a, b in face_frozen:
        if b >= dur_v - 0.15 and b - a <= 2.5:
            continue                                   # same trailing hold as above
        flag("warn", a, f"face region frozen {span(a, b)} ({b - a:.1f} s) while other parts may still move (avatar stuck?)")
    if av and abs(av["diff_s"]) > 0.12:
        flag("warn", 0, f"audio/video duration mismatch: audio {av['audio_s']} s vs video {av['video_s']} s ({av['diff_s']:+.2f} s)")
    if av and abs(av["audio_start"] - av["video_start"]) > 0.05:
        flag("note", 0, f"stream start offset: audio starts at {av['audio_start']:.3f} s, video at {av['video_start']:.3f} s")
    if has_audio and verdict[0] in ("not coupled", "inconclusive", "weakly coupled"):
        flag("note", 0, f"lip-sync proxy: {verdict[0]} (z varies 1-8 even on videos SyncNet scores as matched: look at the face strip, or run --syncnet)")
    if svm and svm["speech_but_mouth_still"]:
        tot = sum(b - a for a, b in svm["speech_but_mouth_still"])
        if tot >= 1.0:
            flag("note", svm["speech_but_mouth_still"][0][0], f"speech while the mouth region is nearly still: {len(svm['speech_but_mouth_still'])} span(s), {tot:.1f} s in total")
    if not an["face_ok"]:
        flag("note", 0, "no face detected in this video")
    elif an["found"].mean() < 0.9:
        flag("note", 0, f"face found in only {an['found'].mean() * 100:.0f}% of frames")
    if has_audio:
        for s, t_ in measures.audio_notes(am, info):
            if s == "warn":
                flag("warn", 0, t_)
    for w in warns:
        flag("note", 0, w)
    if sn and not sn.get("error") and sn["conf_LSE_C"] < 3.0:
        flag("warn", sn["start_s"], f"SyncNet confidence {sn['conf_LSE_C']} (matched clips 5-9, mismatched 0.8-1.3)")
    res = dict(tool="avwatch", version=__version__, file=path, generated=time.strftime("%Y-%m-%d %H:%M:%S"), info=info,
               audio=am if has_audio else {"no_audio": True}, video_measures=vm, face=dict(
                   found_pct=round(float(an["found"].mean() * 100), 1), detected=an["face_ok"],
                   box_center_x_range_px=[int((an["boxes"][:, 0] + an["boxes"][:, 2] / 2).min() * an["scale"]), int((an["boxes"][:, 0] + an["boxes"][:, 2] / 2).max() * an["scale"])],
                   box_w_px_median=int(np.median(an["boxes"][:, 2]) * an["scale"]),
                   face_roi_motion_pct_05_50_95=[round(float(np.percentile(an["face_diff"], p)), 2) for p in (5, 50, 95)],
                   freeze_runs=face_frozen),
               sync=dict(verdict=verdict[0], text=verdict[1], short=(f"z={sr['z']}, best lag {sr['best_lag_ms']:+d} ms" if sr else verdict[1][:80]), metrics={k: v for k, v in (sr or {}).items() if k != "_curve"}, windows_4s=win,
                         speech_vs_mouth=svm), syncnet=sn, cuts=cuts, av=av, card_states=cards, ocr=dict(frames=ocr_res, lines=ocr_lines, error=ocr_err),
               images=dict(contact_sheet="contact_sheet.jpg", contact_sheet_shape=list(shp), faces="faces.jpg" if fsh else None,
                           frames_big="frames_big.jpg" if bsh else None, sync_plot="sync.png" if sr else None),
               flags=flags, n_flags=sum(1 for f in flags if f["severity"] == "warn"), analysis=dict(frames=an["n"], size=[an["W"], an["H"]], capped=an["capped"]),
               timings_s=tm.t)
    res["out_dir"] = out
    if write:
        jdump(res, os.path.join(out, "report.json"))
        with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
            f.write(render_md(res))
        log(f"[avwatch] report: {os.path.join(out, 'report.md')}")
    return res


def render_md(r):
    info, fc, sy = r["info"], r["face"], r["sync"]
    L = [f"# avwatch watch: {os.path.basename(r['file'])}", ""]
    L.append("> avwatch **measures** a video: motion in the mouth region, frame differences, ffmpeg detectors. It does not judge picture quality or "
             "'see' artefacts; the images below are for the reader to look at. The lip-sync figure is a proxy (see README).")
    L.append("")
    L.append("## Summary")
    L.append("")
    L.append("| item | value |")
    L.append("|---|---|")
    a = info.get("audio") or {}
    L.append(f"| picture | {info['w']}x{info['h']} @ {info['fps']:.2f} fps, {info['vcodec']} ({info.get('pix_fmt')}), {info.get('vbitrate_kbps') or '?'} kb/s, {info['nb_frames'] or '?'} frames |")
    L.append(f"| audio | " + (f"{a.get('codec')} {a.get('sr')} Hz {a.get('ch')} ch" if a else "none") + " |")
    L.append(f"| duration | {info['duration']:.2f} s (file {info['size_mb']} MB) |")
    if r["av"]:
        av = r["av"]
        L.append(f"| A/V durations | audio {av['audio_s']} s, video {av['video_s']} s, diff {av['diff_s']:+.3f} s; start audio {av['audio_start']:.3f} / video {av['video_start']:.3f} |")
    L.append(f"| face | {'found in %.0f%% of frames (median box %d px wide)' % (fc['found_pct'], fc['box_w_px_median']) if fc['detected'] else 'none detected'} |")
    L.append(f"| lip-sync proxy | **{sy['verdict']}**: {sy['text']} |")
    vm = r["video_measures"]
    L.append(f"| full-frame freezes | {len(vm.get('full_frame_freezes', []))}" + (": " + ", ".join(span(a_, b_) for a_, b_ in vm['full_frame_freezes']) if vm.get("full_frame_freezes") else "") + " |")
    L.append(f"| black frames | {len(vm.get('black_frames', []))} |")
    L.append(f"| face-region freezes | {len(fc['freeze_runs'])}" + (": " + ", ".join(span(a_, b_) for a_, b_ in fc['freeze_runs']) if fc["freeze_runs"] else "") + " |")
    L.append(f"| cuts / scene changes | {sum(1 for c in r['cuts'] if c['kind'] == 'cut')} picture cuts, {sum(1 for c in r['cuts'] if c['kind'] == 'possible')} possible cuts (weak spikes), {sum(1 for c in r['cuts'] if c['kind'] == 'overlay')} on-screen graphic changes |")
    am = r["audio"]
    if not am.get("no_audio"):
        L.append(f"| loudness | {am.get('lufs_integrated')} LUFS, true peak {am.get('true_peak_dbfs')} dBTP, clip samples {am.get('clip_samples')} |")
    L.append(f"| on-screen text lines (OCR aid) | {len(r['ocr']['lines'])}" + (f" (OCR error: {r['ocr']['error']})" if r["ocr"].get("error") else "") + " |")
    L.append(f"| **flags** | **{r['n_flags']}** warning(s), {len(r['flags']) - r['n_flags']} note(s) |")
    L.append(f"| run time | {sum(r['timings_s'].values()):.0f} s |")
    L.append("")
    L.append("## Images (open these)")
    L.append("")
    im = r["images"]
    L.append(f"- `{im['contact_sheet']}`: contact sheet {im['contact_sheet_shape'][1]}x{im['contact_sheet_shape'][0]}: 24 frames with timestamps (orange = silence, red = freeze), a face strip, and an audio/mouth timeline.")
    if im["faces"]:
        L.append(f"- `{im['faces']}`: face crops at speech moments with the normalised mouth crop under each.")
    if im["frames_big"]:
        L.append(f"- `{im['frames_big']}`: six larger frames for reading on-screen text.")
    if im["sync_plot"]:
        L.append(f"- `{im['sync_plot']}`: audio envelope, mouth motion and the lag/correlation curve.")
    L.append("")
    L.append(f"![contact sheet]({im['contact_sheet']})")
    L.append("")
    L.append("## Flags")
    L.append("")
    if r["flags"]:
        for f in sorted(r["flags"], key=lambda f: (f["severity"] != "warn", f["t"])):
            L.append(f"- [{f['severity']}] {mmss(f['t']) if f['t'] else 'file'}: {f['text']}")
    else:
        L.append("- none")
    L.append("")
    L.append("## Lip-sync proxy")
    L.append("")
    L.append(f"{sy['text']}.")
    m = sy["metrics"]
    if m:
        L.append("")
        L.append(f"- peak correlation {m['peak_corr']} at lag {m['best_lag_ms']:+d} ms (frames: {m['best_lag_frames']:+d}); correlation at lag 0: {m['corr_at_lag0']}; "
                 f"null (circularly shifted audio) mean {m['null_mean']}, p99 {m['null_p99']}; z = {m['z']}.")
        L.append("- lag sign: positive = the mouth moves after the sound. Absolute lag is only reliable to about +-150 ms; z is the figure to trust "
                 f"(z >= {Z_COUPLED:g} coupled, {Z_WEAK:g}-{Z_COUPLED:g} weak, {Z_INCONCLUSIVE:g}-{Z_WEAK:g} inconclusive, below {Z_INCONCLUSIVE:g} no coupling).")
    sv = sy["speech_vs_mouth"]
    if sv:
        L.append(f"- speech frames {sv['speech_frac']:.0%}; mouth nearly still during {sv['p_mouth_still_given_speech']:.0%} of speech frames; "
                 f"still-while-speaking spans: {', '.join(span(a_, b_) for a_, b_ in sv['speech_but_mouth_still'][:10]) or 'none'}; "
                 f"mouth moving in silence: {', '.join(span(a_, b_) for a_, b_ in sv['mouth_moving_in_silence'][:10]) or 'none'}")
    lowwin = [w for w in sy["windows_4s"] if w[1] is not None and w[1] < 0.1]
    if lowwin:
        L.append(f"- 4 s windows with correlation under 0.1 (face present): starts at {', '.join(mmss(w[0]) for w in lowwin[:12])}")
    if r.get("syncnet"):
        s = r["syncnet"]
        L.append("")
        if s.get("error"):
            L.append(f"- SyncNet: {s['error']}")
        else:
            L.append(f"- SyncNet (excerpt {s['start_s']:.0f}-{s['start_s'] + s['dur_s']:.0f} s): confidence LSE-C {s['conf_LSE_C']} (matched clips 5-9, mismatched 0.8-1.3, frozen face 0.1), "
                     f"offset {s['offset_ms']:+d} ms (negative = audio late); LSE-D {s['min_dist_LSE_D']}.")
    L.append("")
    L.append("## Cuts / scene changes")
    L.append("")
    pc = [c for c in r["cuts"] if c["kind"] == "cut"]
    ps = [c for c in r["cuts"] if c["kind"] == "possible"]
    ov = [c for c in r["cuts"] if c["kind"] == "overlay"]
    L.append("Picture cuts (strong one-frame change incl. the face): " + (", ".join(f"{mmss(c['t'])} ({c['source']})" for c in pc) if pc else "none found"))
    if ps:
        L.append("")
        L.append("Possible cuts (weak spike, could also be a fast gesture or a head jump): " + ", ".join(f"{mmss(c['t'])} ({c['source']})" for c in ps))
    if ov:
        L.append("")
        L.append("Graphic/overlay changes (big frame difference but the face region stays calm: a card or caption changing): " + ", ".join(mmss(c["t"]) for c in ov))
    L.append("")
    L.append("Detectors: ffmpeg scene score > 0.30, plus a one-frame spike detector on the frame difference (it finds seams between clips of the same avatar, which the scene score misses). A seam inside a frozen span is invisible.")
    L.append("")
    L.append("## On-screen text (OCR, an aid: it misreads small or stylised text)")
    L.append("")
    if r["ocr"]["lines"]:
        for d in r["ocr"]["lines"]:
            L.append(f"- {mmss(d['first_t'])} (x{len(d['times'])}, score {d['best']:.2f}): {d['text']}")
    elif r["ocr"].get("error"):
        L.append(f"OCR not available: {r['ocr']['error']}")
    elif r["ocr"]["frames"] is None:
        L.append("OCR was not run.")
    else:
        L.append("no text read.")
    L.append("")
    if r["card_states"]:
        L.append(f"Card states (template tracking): {', '.join(mmss(t) for t in r['card_states'])}")
        L.append("")
    L.append("## Method")
    L.append("")
    an = r["analysis"]
    L.append(f"- one decode at {an['size'][0]}x{an['size'][1]} ({an['frames']} frames{', capped' if an['capped'] else ''}); YuNet face tracker; mouth feature = mean absolute frame difference of a roll-levelled 64x40 mouth crop; "
             "sync = correlation with the 100-3500 Hz loudness envelope over +-0.4 s lags, null from 300 circular shifts.")
    L.append(f"- stage times (s): {r['timings_s']}")
    L.append("")
    return "\n".join(L)
