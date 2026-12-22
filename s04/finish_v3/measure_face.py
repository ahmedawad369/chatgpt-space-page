#!/usr/bin/env python3
"""measure_face.py - per-clip, per-frame head geometry of the avatar clips (needs opencv; the result is cached).

  measure_face.py --clips c1.mp4,...,c7.mp4 [--out face_track.json] [--debug-dir DIR]

For every source frame: eye line, mouth line, chin line and top of the hair, as FRACTIONS OF THE SOURCE HEIGHT
(x as a fraction of the width), plus the inter-pupil distance in source pixels.

  eyes, mouth  YuNet face landmarks (opencv FaceDetectorYN + models/face_detection_yunet_2023mar.onnx)
  chin         eyes + B * IPD, with B calibrated once on the calm c1 reference measurement (framing.FACE_REF)
  head top     measured directly: first row (scanning down from the top of the frame, inside a column band of the head)
               that is no longer flat wall, i.e. local luma std above a threshold; the 15th percentile over the band
               columns, so a single curl does not decide.  This is the line the head-room clamp must protect.
All series are median-filtered over 5 frames (the landmarks jitter with every blink/phoneme).

finish.py imports track_clip() and uses the cache (face_track.json next to this file, keyed by file name, size and
mtime) - it only needs opencv when a clip is not in the cache yet.
"""
import argparse, hashlib, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "face_detection_yunet_2023mar.onnx")
CACHE = os.path.join(HERE, "face_track.json")

# reference measurement of the calm c1 clip (fractions of the source height) - the calibration of chin / hair top
# against the landmarks.  Eyes-to-chin and eyes-to-hair in inter-pupil units were derived from it.
B_CHIN = 1.49      # chin line = eye line + B * IPD
KEY_VERSION = 3


def _decode(path):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate",
                                   "-of", "json", path], capture_output=True).stdout)["streams"][0]
    w, h = int(j["width"]), int(j["height"])
    num, den = j["r_frame_rate"].split("/")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         capture_output=True).stdout
    return w, h, float(num) / float(den), np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w, 3)


def _med(x, k=5):
    x = np.asarray(x, dtype=float)
    pad = np.pad(x, (k // 2, k // 2), mode="edge")
    return np.array([np.median(pad[i:i + k]) for i in range(len(x))])


def hair_top(gray, cx, cy, u, h):
    """y (pixels) of the top of the hair for one frame; gray = float32 luma"""
    import cv2
    x0, x1 = int(max(cx - 0.9 * u, 0)), int(min(cx + 0.9 * u, gray.shape[1]))
    y1 = int(max(cy - 0.7 * u, 20))                      # search above the eyebrows only
    band = gray[:y1, x0:x1]
    m = cv2.blur(band, (7, 7))
    m2 = cv2.blur(band * band, (7, 7))
    sd = np.sqrt(np.maximum(m2 - m * m, 0))
    tops = []
    for c in range(sd.shape[1]):
        col = sd[:, c] > 5.0
        # three consecutive textured rows = hair (a lone noisy pixel is not)
        run = col[:-2] & col[1:-1] & col[2:]
        idx = np.nonzero(run)[0]
        tops.append(idx[0] + 1 if len(idx) else y1)
    return float(np.percentile(tops, 15))


def _load_cache():
    """tolerant read (two builds may run at once; a half-written / corrupt cache is just a cache miss)"""
    try:
        return json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    except (ValueError, OSError):
        return {}


def _save_cache(cache):
    tmp = "%s.%d.tmp" % (CACHE, os.getpid())
    with open(tmp, "w") as f:
        json.dump(cache, f)
    os.replace(tmp, CACHE)


def track_clip(path, force=False, debug_dir=None):
    """-> dict(fps, n, w, h, head_top[], eyes[], mouth[], chin[], cx[], ipd[]) (fractions of the source dims; ipd in px)"""
    st = os.stat(path)
    key = "%s|%d|%d|v%d" % (os.path.basename(path), st.st_size, int(st.st_mtime), KEY_VERSION)
    cache = _load_cache()
    if not force and key in cache:
        return cache[key]
    import cv2
    w, h, fps, frames = _decode(path)
    det = cv2.FaceDetectorYN.create(MODEL, "", (w, h), 0.6, 0.3, 5000)
    rows = []
    last = None
    for f in frames:
        _, faces = det.detect(f)
        if faces is not None and len(faces):
            r = faces[int(np.argmax(faces[:, -1]))]
            ec = ((r[4] + r[6]) / 2, (r[5] + r[7]) / 2)
            u = float(np.hypot(r[4] - r[6], r[5] - r[7]))
            mo = (r[10] + r[12]) / 2, (r[11] + r[13]) / 2
            last = (ec[0], ec[1], u, mo[1])
        if last is None:
            raise RuntimeError("no face found in " + path)
        rows.append(last)
    a = np.array(rows)
    cx, ey, u, my = [_med(a[:, i]) for i in range(4)]
    tops = []
    for k, f in enumerate(frames):
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        tops.append(hair_top(g, cx[k], ey[k], u[k], h))
    tops = _med(tops)
    chin = ey + B_CHIN * u
    out = dict(fps=fps, n=len(frames), w=w, h=h, head_top=(tops / h).round(5).tolist(), eyes=(ey / h).round(5).tolist(),
               mouth=(my / h).round(5).tolist(), chin=(chin / h).round(5).tolist(), cx=(cx / w).round(5).tolist(), ipd=u.round(2).tolist())
    cache = _load_cache()
    cache[key] = out
    _save_cache(cache)
    if debug_dir:
        os.makedirs(debug_dir, exist_ok=True)
        dbg(path, frames, out, debug_dir)
    return out


def dbg(path, frames, t, outdir):
    import cv2
    tiles = []
    n = len(frames)
    for k in (3, n // 2, n - 4):
        im = frames[k].copy()
        h, w = im.shape[:2]
        for key, col in (("head_top", (0, 0, 255)), ("eyes", (0, 255, 0)), ("mouth", (0, 255, 255)), ("chin", (255, 200, 0))):
            y = int(t[key][k] * h)
            cv2.line(im, (0, y), (w, y), col, 2)
        tiles.append(cv2.resize(im[:, w // 6: w * 5 // 6], None, fx=0.5, fy=0.5))
    cv2.imwrite(os.path.join(outdir, "track_%s.png" % os.path.splitext(os.path.basename(path))[0]), np.hstack(tiles))


def summary(t):
    s = {}
    for k in ("head_top", "eyes", "mouth", "chin"):
        v = np.array(t[k])
        s[k] = (round(float(np.median(v)), 4), round(float(v.min()), 4), round(float(v.max()), 4))
    v = np.array(t["chin"]) - np.array(t["head_top"])
    s["head_h"] = (round(float(np.median(v)), 4), round(float(v.min()), 4), round(float(v.max()), 4))
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--debug-dir", default=None)
    a = ap.parse_args()
    for p in a.clips.split(","):
        p = os.path.abspath(p)
        t = track_clip(p, force=a.force, debug_dir=a.debug_dir)
        s = summary(t)
        print("%s n=%d  " % (os.path.basename(p), t["n"]) + "  ".join("%s %.3f [%.3f..%.3f]" % ((k,) + v) for k, v in s.items()))
