#!/usr/bin/env python3
"""dialect_check.py  AUDIO_OR_VIDEO [--out report.json] [--win 6] [--hop 3]

Machine evidence about the DIALECT of the speech in a file (it does not hear like a person):
  * badrex/mms-300m-arabic-dialect-identifier (ADI-17: 17 Arabic country dialects) run on overlapping windows of the speech parts
  * prints P(Egyptian) per window, the mean over windows and the share of windows whose top-1 label is Egyptian.
A high P(EGY) says the model thinks the sound is Egyptian Arabic; it is NOT proof that it sounds natural to an Egyptian listener.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--out", help="write json report (one file only) or directory (several files)")
ap.add_argument("--win", type=float, default=6.0)
ap.add_argument("--hop", type=float, default=3.0)
ap.add_argument("--floor-db", type=float, default=-38.0, help="skip windows whose RMS is below this (dBFS)")
ap.add_argument("--model", default="badrex/mms-300m-arabic-dialect-identifier")
ap.add_argument("--timeline", help="timeline_gen.json: classify each script line separately (line n = its start .. next line start)")
ap.add_argument("--lines", help="recording/SXX/lines_SXX.json (text shown next to each line in the per-line table)")
a = ap.parse_args()

import torch
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification
fe = AutoFeatureExtractor.from_pretrained(a.model)
model = AutoModelForAudioClassification.from_pretrained(a.model).eval()
id2label = model.config.id2label
labels = [id2label[i] for i in range(len(id2label))]
egy_idx = [i for i, l in enumerate(labels) if l.upper().startswith("EG")]
assert egy_idx, labels
egy = egy_idx[0]
SR = 16000

def load(path):
    with tempfile.TemporaryDirectory() as d:
        w = os.path.join(d, "x.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "wav", w], check=True)
        import wave
        with wave.open(w, "rb") as f:
            raw = f.readframes(f.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0

def analyse(path):
    x = load(path)
    W, H = int(a.win * SR), int(a.hop * SR)
    rows = []
    starts = list(range(0, max(1, len(x) - W // 2), H))
    for s in starts:
        seg = x[s:s + W]
        if len(seg) < SR * 2:
            continue
        rms = float(np.sqrt(np.mean(seg ** 2)) + 1e-9)
        db = 20 * np.log10(rms)
        if db < a.floor_db:
            continue
        inp = fe(seg, sampling_rate=SR, return_tensors="pt")
        with torch.no_grad():
            p = torch.softmax(model(**inp).logits[0], -1).numpy()
        top = int(p.argmax())
        rows.append({"t0": round(s / SR, 2), "t1": round(min(len(x), s + W) / SR, 2), "rms_db": round(db, 1),
                     "p_egy": round(float(p[egy]), 4), "top1": labels[top], "p_top1": round(float(p[top]), 4),
                     "probs": {labels[i]: round(float(p[i]), 4) for i in np.argsort(-p)[:4]}})
    n = len(rows)
    mean = np.mean([r["p_egy"] for r in rows]) if n else float("nan")
    share = sum(1 for r in rows if r["top1"] == labels[egy]) / n if n else float("nan")
    avgp = np.mean([[r["probs"].get(l, 0.0) for l in labels] for r in rows], axis=0) if n else None
    dist = {}
    for r in rows:
        dist[r["top1"]] = dist.get(r["top1"], 0) + 1
    return {"file": path, "duration_s": round(len(x) / SR, 2), "windows": n, "mean_p_egy": round(float(mean), 4),
            "share_top1_egy": round(float(share), 3), "top1_counts": dist, "rows": rows}

def per_line(path):
    x = load(path)
    tl = json.load(open(a.timeline, encoding="utf-8"))
    st = [(l["n"], l["start"]) for l in tl["lines"]]
    txt = {}
    if a.lines:
        d = json.load(open(a.lines, encoding="utf-8"))
        L = d if isinstance(d, list) else d.get("lines", d)
        txt = {(q.get("n") or i + 1): (q.get("ar") or q.get("text") or "") for i, q in enumerate(L)}
    rows = []
    for k, (n, t0) in enumerate(st):
        t1 = st[k + 1][1] if k + 1 < len(st) else len(x) / SR
        seg = x[int(t0 * SR):int(t1 * SR)]
        if len(seg) < SR * 1.0:
            continue
        inp = fe(seg, sampling_rate=SR, return_tensors="pt")
        with torch.no_grad():
            p = torch.softmax(model(**inp).logits[0], -1).numpy()
        top = int(p.argmax())
        rows.append({"n": n, "t0": round(t0, 2), "t1": round(t1, 2), "p_egy": round(float(p[egy]), 3), "top1": labels[top],
                     "p_top1": round(float(p[top]), 3), "p_msa": round(float(p[labels.index("MSA")]) if "MSA" in labels else 0.0, 3),
                     "text": txt.get(n, "")})
    return {"file": path, "lines": rows}

if a.timeline:
    out = per_line(a.files[0])
    for r in out["lines"]:
        print("L%02d %5.1f-%5.1f  P(EGY)=%.2f P(MSA)=%.2f top=%-10s  %s" % (r["n"], r["t0"], r["t1"], r["p_egy"], r["p_msa"], r["top1"], r["text"][:70]))
    if a.out:
        json.dump(out, open(a.out, "w"), ensure_ascii=False, indent=1)
    sys.exit(0)

res = []
for f in a.files:
    r = analyse(f)
    res.append(r)
    print("%-60s windows=%2d  mean P(EGY)=%.3f  top-1 EGY in %3.0f%%  top-1 counts=%s" % (
        os.path.basename(f)[:60], r["windows"], r["mean_p_egy"], 100 * r["share_top1_egy"], r["top1_counts"]))
    sys.stdout.flush()
if a.out:
    if len(res) == 1 and not os.path.isdir(a.out):
        json.dump(res[0], open(a.out, "w"), ensure_ascii=False, indent=1)
    else:
        os.makedirs(a.out, exist_ok=True)
        for r in res:
            json.dump(r, open(os.path.join(a.out, os.path.basename(r["file"]) + ".dialect.json"), "w"), ensure_ascii=False, indent=1)
