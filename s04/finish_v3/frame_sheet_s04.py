#!/usr/bin/env python3
"""frame_sheet_s04.py - contact sheets of a finished S04 build, for LOOKING at (open the PNGs).

  frame_sheet_s04.py --video OUT/NAME.mp4 --out OUT/sheets --timeline OUT/timeline_s04.json --durations OUT/durations.json

  sheet_beats.png      two frames per overlay beat (early / late) + the last frame, labelled with time and beat
  sheet_captions.png   one frame per burned caption cue (middle of the cue), labelled with the line and cue number
  sheet_zones.png      four frames at 50 % size with the layout rules drawn on them: caption band 66-76 %, safe zone x 6-84 % / y 10-76 %, face zone (43.5 %),
                       card top (44.9 %), platform-button strip (x > 84 %, y > 78 %)
  band_NN.png          the caption band (y 62-80 %) at full resolution, two cues per image, for Arabic shaping / RTL / punctuation checks
"""
import argparse, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True)
ap.add_argument("--panel-dy", type=int, default=0, help="v3 lower-third layout (draws the lower-third card zone and the chest caption band)")
ap.add_argument("--out", required=True)
ap.add_argument("--timeline", required=True)
ap.add_argument("--durations", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
FPS = 30
tl = json.load(open(a.timeline))
dj = json.load(open(a.durations))
W, H = 1080, 1920
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
except Exception:
    F = FS = ImageFont.load_default()
nfr = int(round(tl["duration"] * FPS))
try:                                           # never ask for a frame the file does not have (checks_s04.py reports a frame-count mismatch on its own)
    nfr = min(nfr, int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", a.video],
                                      capture_output=True, text=True).stdout.strip()))
except ValueError:
    pass


def grab(times):
    """-> list of PIL images (RGB, 1080x1920), in the order of `times`"""
    fr = sorted(set(min(max(int(round(t * FPS)), 0), nfr - 1) for t in times))
    expr = "+".join("eq(n,%d)" % f for f in fr)
    tmp = os.path.join(a.out, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vf", "select='%s'" % expr, "-fps_mode", "passthrough", os.path.join(tmp, "g_%04d.png")], check=True)
    imgs = {f: Image.open(os.path.join(tmp, "g_%04d.png" % (i + 1))).convert("RGB") for i, f in enumerate(fr)}
    out = [imgs[min(max(int(round(t * FPS)), 0), nfr - 1)].copy() for t in times]
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    return out


def sheet(items, cols, tw, path, label_h=22):
    """items: list of (image, label)"""
    th = int(tw * H / W)
    rows = (len(items) + cols - 1) // cols
    sh = Image.new("RGB", (cols * tw, rows * (th + label_h)), (24, 24, 24))
    d = ImageDraw.Draw(sh)
    for i, (im, lab) in enumerate(items):
        x, y = (i % cols) * tw, (i // cols) * (th + label_h)
        sh.paste(im.resize((tw, th), Image.LANCZOS), (x, y + label_h))
        d.text((x + 4, y + 2), lab, fill=(255, 235, 140), font=FS)
    sh.save(path)


# ---------------------------------------------------------------- beats
times, labels = [], []
for b in tl["beats"]:
    L = b["end"] - b["start"]
    for frac, tag in ((0.0, "start+"), (0.8, "late")):
        t = b["start"] + (min(0.5, 0.4 * L) if frac == 0.0 else frac * L)
        times.append(t)
        labels.append("%s %s  t=%.2f  L%s" % (b["id"], tag, t, ",".join(str(l["n"]) for l in b["lines"])))
times.append(tl["duration"] - 1.0 / FPS)
labels.append("LAST FRAME  t=%.2f" % (tl["duration"] - 1.0 / FPS))
imgs = grab(times)
sheet(list(zip(imgs, labels)), 6, 270, os.path.join(a.out, "sheet_beats.png"))
print("sheet_beats.png: %d frames" % len(imgs))

# ---------------------------------------------------------------- captions
cues = [c for c in dj.get("captions", []) if c["burned"]]
ct = [0.5 * (c["start"] + c["end"]) for c in cues]
cimgs = grab(ct)
if cues:   # v3d: with no burned captions there is nothing to show
    sheet([(im, "L%d  %.2f-%.2f  %s" % (c["clip"], c["start"], c["end"], "")) for im, c in zip(cimgs, cues)], 8, 216, os.path.join(a.out, "sheet_captions.png"))
print("sheet_captions.png: %d cues" % len(cues))

# ---------------------------------------------------------------- zones (4 representative frames at 50 %)
pick = []
_ids = [x["id"] for x in tl["beats"]]
_want = ("hookq", "b2", "b5", "end")
if not all(w in _ids for w in _want):          # generic (gen) timelines have other beat ids: first, second, second-to-last, last
    _want = (_ids[0], _ids[min(1, len(_ids) - 1)], _ids[max(len(_ids) - 2, 0)], _ids[-1])
for bid in _want:
    b = next(x for x in tl["beats"] if x["id"] == bid)
    cs = [c for c in cues if b["start"] <= 0.5 * (c["start"] + c["end"]) < b["end"]]
    pick.append((0.5 * (cs[len(cs) // 2]["start"] + cs[len(cs) // 2]["end"])) if cs else b["start"] + 0.5 * (b["end"] - b["start"]))
zi = grab(pick)
zw, zh = 540, 960
sh = Image.new("RGB", (4 * zw, zh + 22), (24, 24, 24))
d = ImageDraw.Draw(sh)
for k, (im, t) in enumerate(zip(zi, pick)):
    im = im.resize((zw, zh), Image.LANCZOS)
    dd = ImageDraw.Draw(im)
    Y = lambda f: int(f * zh)
    X = lambda f: int(f * zw)
    dd.rectangle([X(0.06), Y(0.10), X(0.84), Y(0.76)], outline=(0, 255, 255), width=1)           # safe zone
    dd.line([0, Y(0.66), zw, Y(0.66)], fill=(255, 0, 255), width=1)                              # caption band
    dd.line([0, Y(0.76), zw, Y(0.76)], fill=(255, 0, 255), width=1)
    dd.line([0, Y(0.435), zw, Y(0.435)], fill=(255, 255, 0), width=1)                            # face zone / chin
    dd.line([0, Y(0.449), zw, Y(0.449)], fill=(255, 140, 0), width=1)                            # card top
    dd.rectangle([X(0.84), Y(0.78), zw, zh], outline=(255, 60, 60), width=1)                     # platform buttons
    if a.panel_dy > 0:
        dd.line([0, Y(0.52), zw, Y(0.52)], fill=(0, 255, 0), width=1)                            # v3 panel-beat caption band 52-62 %
        dd.line([0, Y(0.62), zw, Y(0.62)], fill=(0, 255, 0), width=1)
        dd.line([0, Y(0.668), zw, Y(0.668)], fill=(255, 140, 0), width=1)                        # v3 card top 66.8 %
        dd.line([0, Y(0.876), zw, Y(0.876)], fill=(255, 140, 0), width=1)                        # v3 card bottom 87.6 %
    sh.paste(im, (k * zw, 22))
    d.text((k * zw + 4, 2), "t=%.2f  magenta 66-76%% caption band, cyan safe zone, yellow 43.5%% face, orange 44.9%% card" % t, fill=(255, 235, 140), font=FS)
sh.save(os.path.join(a.out, "sheet_zones.png"))
print("sheet_zones.png")

# ---------------------------------------------------------------- caption band crops, two cues per image
y0, y1 = (int(0.48 * H), int(0.80 * H)) if a.panel_dy > 0 else (int(0.62 * H), int(0.80 * H))
for k in range(0, len(cues), 2):
    pair = [(cimgs[i], cues[i]) for i in (k, k + 1) if i < len(cues)]
    band = Image.new("RGB", (W, (y1 - y0) * len(pair) + 24 * len(pair)), (24, 24, 24))
    dd = ImageDraw.Draw(band)
    for j, (im, c) in enumerate(pair):
        yy = j * (y1 - y0 + 24)
        dd.text((4, yy + 3), "L%d  %.2f-%.2f  band 66-76%% = rows %d-%d of this crop" % (c["clip"], c["start"], c["end"], int(0.66 * H) - y0, int(0.76 * H) - y0), fill=(255, 235, 140), font=FS)
        crop = im.crop((0, y0, W, y1))
        cd = ImageDraw.Draw(crop)
        cd.line([0, int(0.66 * H) - y0, W, int(0.66 * H) - y0], fill=(255, 0, 255), width=1)
        cd.line([0, int(0.76 * H) - y0, W, int(0.76 * H) - y0], fill=(255, 0, 255), width=1)
        band.paste(crop, (0, yy + 24))
    band.save(os.path.join(a.out, "band_%02d.png" % (k // 2 + 1)))
print("band_NN.png: %d images" % ((len(cues) + 1) // 2))
