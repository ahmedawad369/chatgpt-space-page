"""Shared helpers: paths, ffmpeg decoding, Arabic text normalisation, timing, user-facing errors."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "models")
RULES_FILE = os.path.join(ROOT, "rules", "egyptian_rules.json")
CALIBRATION_FILE = os.path.join(ROOT, "calibration.json")
CLIPS_DIR = os.path.join(ROOT, "calibration", "clips")
CACHE_DIR = os.path.join(ROOT, "cache")
WHISPER_DIR = os.environ.get("AVWATCH_WHISPER_DIR", "/home/user/shorts/voice/model-large")
YUNET = os.environ.get("AVWATCH_YUNET", "/home/user/shorts/s04/finish_v3/models/face_detection_yunet_2023mar.onnx")

# Directories that hold the user's source material. avwatch only ever READS from them.
PROTECTED = ["/home/user/shorts/clone", "/home/user/shorts/gen", "/home/user/shorts/deliver",
             "/home/user/shorts/s04", "/home/user/shorts/recording"]


class UserError(Exception):
    """A mistake the user can fix (bad path, empty file...). Printed as one line, no stack trace."""


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Timer:
    def __init__(self):
        self.t = {}

    def run(self, name):
        tm = self

        class _C:
            def __enter__(s):
                s.t0 = time.time()
                log(f"[avwatch] {name} ...")
                return s

            def __exit__(s, *e):
                tm.t[name] = round(time.time() - s.t0, 1)
                log(f"[avwatch] {name} done in {tm.t[name]} s")
        return _C()


# --------------------------------------------------------------------------- files / ffmpeg
def need_file(path, what="file"):
    if not path:
        raise UserError(f"no {what} given")
    if not os.path.exists(path):
        raise UserError(f"{what} not found: {path}")
    if os.path.isdir(path):
        raise UserError(f"{what} is a directory, expected a file: {path}")
    if os.path.getsize(path) == 0:
        raise UserError(f"{what} is empty (0 bytes): {path}")
    return os.path.abspath(path)


def _inside_protected(path):
    """the protected directory that `path` is in (after resolving symlinks in every component), or None"""
    real = os.path.realpath(path)
    for p in PROTECTED:
        rp = os.path.realpath(p)
        if real == rp or real.startswith(rp + os.sep):
            return p
    return None


def check_out_dir(out):
    """Validate BEFORE creating anything. Symlinks are resolved (a link to clone/ is clone/); an existing sub-folder that is
    a link into a protected folder is caught by calling this again on the sub-folder (see check_out_subdir)."""
    out = os.path.abspath(out)
    p = _inside_protected(out)
    if p:
        raise UserError(f"refusing to write output inside {p} (read-only source material; --out resolves to {os.path.realpath(out)}); choose another --out")
    if os.path.exists(out) and not os.path.isdir(out):
        raise UserError(f"--out is not a directory: {out}")
    os.makedirs(out, exist_ok=True)
    return out


def check_out_subdir(parent, name):
    """parent/name, created, after the same protected-folder check on the resolved path (guards pre-made symlinked sub-folders)"""
    return check_out_dir(os.path.join(parent, name))


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(path):
    """ffprobe summary. Raises UserError if the file is not readable media."""
    r = sh(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path])
    if r.returncode != 0 or not r.stdout.strip():
        why = (r.stderr.strip().splitlines() or ["unknown format"])[-1][-120:]
        raise UserError(f"cannot read {os.path.basename(path)} as audio/video (ffprobe: {why})")
    j = json.loads(r.stdout)
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = j.get("format", {})
    info = {"path": path, "format": fmt.get("format_name"), "size_mb": round(int(fmt.get("size", 0)) / 1e6, 2),
            "duration": float(fmt["duration"]) if fmt.get("duration") not in (None, "N/A") else None,
            "has_video": v is not None, "has_audio": a is not None}
    if v:
        num, den = (v.get("r_frame_rate") or "0/1").split("/")
        fps = float(num) / float(den) if float(den) else 0.0
        info.update({"w": v["width"], "h": v["height"], "fps": fps, "vcodec": v.get("codec_name"),
                     "pix_fmt": v.get("pix_fmt"), "nb_frames": int(v.get("nb_frames") or 0),
                     "video_start": float(v.get("start_time") or 0),
                     "video_duration": float(v["duration"]) if v.get("duration") not in (None, "N/A") else None,
                     "vbitrate_kbps": round(int(v["bit_rate"]) / 1000) if v.get("bit_rate") not in (None, "N/A") else None})
    if a:
        info["audio"] = {"codec": a.get("codec_name"), "sr": int(a.get("sample_rate") or 0), "ch": a.get("channels"),
                         "start": float(a.get("start_time") or 0),
                         "duration": float(a["duration"]) if a.get("duration") not in (None, "N/A") else None,
                         "bitrate_kbps": round(int(a["bit_rate"]) / 1000) if a.get("bit_rate") not in (None, "N/A") else None}
    if info["duration"] is None:
        cands = [x for x in (info.get("video_duration"), (info.get("audio") or {}).get("duration")) if x]
        info["duration"] = max(cands) if cands else 0.0
    return info


def decode_audio(path, sr=16000, ch=1):
    """ffmpeg -> float32 array, mono (or [n,ch])."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise UserError(f"ffmpeg could not decode the audio of {path}: {r.stderr.decode(errors='replace')[:300]}")
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    if ch > 1:
        x = x.reshape(-1, ch)
    return x


def file_key(path):
    """cheap content key: size + sha1 of first and last 256 kB"""
    h = hashlib.sha1()
    sz = os.path.getsize(path)
    h.update(str(sz).encode())
    with open(path, "rb") as f:
        h.update(f.read(262144))
        if sz > 524288:
            f.seek(-262144, 2)
            h.update(f.read())
    return h.hexdigest()[:16]


def full_hash(path):
    """sha1 of the whole file (cache entries carry it so two different files can never share a cache by accident)"""
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_stem(path):
    s = os.path.splitext(os.path.basename(path))[0]
    s = re.sub(r"\s+", "_", s.strip())
    s = re.sub(r"[/\\:*?\"<>|]", "_", s)
    return s or "clip"


def mmss(t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return "?"
    t = max(0.0, float(t))
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


def span(a, b):
    return f"{mmss(a)}-{mmss(b)}"


def jdump(obj, path):
    def conv(o):
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=conv)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        raise UserError(f"{path} is not valid JSON: {e}")


# --------------------------------------------------------------------------- Arabic text
_TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def norm_ar(s):
    """letters only, tashkeel/tatweel removed, alef/ya/ta-marbuta variants unified"""
    s = _TASHKEEL.sub("", s or "")
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا").replace("ى", "ي")
    s = s.replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"[^\u0621-\u064A]", "", s)


def norm_ar_ta(s):
    """like norm_ar but also ة -> ه (the way a transcript may spell it)"""
    return norm_ar(s).replace("ة", "ه")


def skeleton_class(s):
    """for matching: Whisper writes a [g]-realised ج as ق/غ/ك, so these four letters are one class"""
    return re.sub(r"[جقغك]", "#", norm_ar_ta(s))


def split_words(text):
    return [w for w in re.split(r"[\s\u2026]+", text or "") if norm_ar(w)]


def load_thresholds():
    cal = load_json(CALIBRATION_FILE, {}) or {}
    return cal.get("thresholds", {})


def ar_display(s):
    """Arabic text prepared for matplotlib/PIL drawing (letter shaping + bidi). Falls back to the raw string."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(s))
    except Exception:
        return s


def ascii_slug(s, n=24):
    s = re.sub(r"[^A-Za-z0-9]+", "_", s or "").strip("_")
    return (s or "w")[:n]
