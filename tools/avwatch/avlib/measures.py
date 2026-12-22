"""ffmpeg-based measurements: loudness (EBU R128), true peak, clipping, silences, freezes, black frames."""
import math
import re
import subprocess

import numpy as np

from .common import sh


def _num(s):
    s = s.strip()
    if s in ("-inf", "inf", "nan"):
        return float("-inf") if s == "-inf" else float("nan")
    return float(s)


def audio_measures(path, info, silence_db=-45, silence_min=0.25):
    """Loudness / peak / clipping / silences of the audio stream. Returns {} + 'no_audio' when the file has none."""
    if not info.get("has_audio"):
        return {"no_audio": True}
    out = {"no_audio": False}
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", path, "-vn", "-af",
            f"ebur128=peak=true,silencedetect=n={silence_db}dB:d={silence_min}", "-f", "null", "-"])
    log = r.stderr
    summ = log[log.rfind("Summary:"):] if "Summary:" in log else ""

    def g(pat):
        m = re.search(pat, summ)
        return _num(m.group(1)) if m else None
    out["lufs_integrated"] = g(r"I:\s+(-?[\d.]+|-inf) LUFS")
    out["lra"] = g(r"LRA:\s+([\d.]+|-inf) LU")
    out["true_peak_dbfs"] = g(r"Peak:\s+(-?[\d.]+|-inf) dBFS")
    sil, start = [], None
    for m in re.finditer(r"silence_(start|end): (-?[\d.]+)", log):
        if m.group(1) == "start":
            start = float(m.group(2))
        elif start is not None:
            sil.append([max(0.0, start), float(m.group(2))])
            start = None
    if start is not None:
        sil.append([max(0.0, start), info["duration"]])
    out["silences"] = [[round(a, 2), round(b, 2)] for a, b in sil]
    out["silence_params"] = f"{silence_db} dB, >= {silence_min} s"

    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-vn", "-f", "f32le", "-ac", "2", "-ar", "48000", "-"],
                       capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    x = x[: (len(x) // 2) * 2].reshape(-1, 2)
    if len(x):
        hot = np.abs(x) >= 0.999
        longest = 0
        for c in range(2):
            d = np.diff(np.concatenate([[0], hot[:, c].astype(np.int8), [0]]))
            s, e = np.where(d == 1)[0], np.where(d == -1)[0]
            if len(s):
                longest = max(longest, int((e - s).max()))
        out["clip_samples"] = int(hot.sum())
        out["clip_longest_run"] = longest
        pk = float(np.abs(x).max())
        out["sample_peak_dbfs"] = round(20 * math.log10(max(pk, 1e-9)), 2)
        out["rms_dbfs"] = round(20 * math.log10(max(float(np.sqrt(np.mean(x.astype(np.float64) ** 2))), 1e-9)), 2)
        out["all_zero"] = bool(pk == 0.0)
    else:
        out.update({"clip_samples": 0, "clip_longest_run": 0, "sample_peak_dbfs": None, "rms_dbfs": None, "all_zero": True})
    return out


def video_measures(path, info, scene_thr=0.30):
    """One ffmpeg video pass: full-frame freeze, black frames, hard scene cuts (ffmpeg scene score)."""
    if not info.get("has_video"):
        return {}
    r = sh(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", path, "-an", "-vf",
            f"freezedetect=n=-60dB:d=0.4,blackdetect=d=0.1:pix_th=0.10,select='gt(scene,{scene_thr})',showinfo", "-f", "null", "-"])
    fr = re.findall(r"freeze_(start|duration|end): ([\d.]+)", r.stderr)
    freezes, cur = [], {}
    for k, v in fr:
        cur[k] = float(v)
        if k == "end":
            freezes.append([round(cur["start"], 2), round(cur["end"], 2)])
            cur = {}
    if "start" in cur:
        freezes.append([round(cur["start"], 2), round(info["duration"], 2)])
    black = [[float(a), float(b)] for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)]
    cuts = [round(float(t), 2) for t in re.findall(r"pts_time:(-?[\d.]+)", r.stderr) if float(t) > 0.05]
    return {"full_frame_freezes": freezes, "black_frames": black, "ffmpeg_scene_cuts": cuts, "scene_threshold": scene_thr}


def audio_notes(m, info):
    """Plain audio flags derived from the measurements. Each: (severity, text). Thresholds are conventions, not calibrated."""
    notes = []
    if m.get("no_audio"):
        return [("warn", "no audio stream")]
    sp = m.get("sample_peak_dbfs")
    if m.get("all_zero") or (sp is not None and sp < -60):
        notes.append(("warn", "audio is silent or near-silent: sample peak below -60 dBFS"))
        return notes
    if (info.get("duration") or 0) < 0.4:
        notes.append(("note", "clip is shorter than 0.4 s: integrated loudness (LUFS) is not defined for it"))
    tp = m.get("true_peak_dbfs")
    if tp is not None and tp > -1.0:
        notes.append(("warn", f"true peak {tp:.1f} dBTP is above -1.0 (risk of inter-sample clipping after lossy encoding)"))
    if m.get("clip_samples", 0) > 0:
        notes.append(("warn", f"{m['clip_samples']} samples at full scale (longest run {m['clip_longest_run']}): digital clipping"))
    dur = info.get("duration") or 0
    for a, b in m.get("silences", []):
        d = b - a
        if a <= 0.05 and d >= 0.6:
            notes.append(("note", f"leading silence {d:.2f} s ({a:.2f}-{b:.2f})"))
        elif b >= dur - 0.05 and d >= 1.0:
            notes.append(("note", f"trailing silence {d:.2f} s ({a:.2f}-{b:.2f})"))
        elif d >= 1.2 and a > 0.05 and b < dur - 0.05:
            notes.append(("note", f"long internal pause {d:.2f} s ({a:.2f}-{b:.2f})"))
    return notes
