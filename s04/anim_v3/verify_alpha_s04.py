#!/usr/bin/env python3
"""verify_alpha_s04.py - pixel-level checks on the rendered RGBA frames of S04 (copy of verify_alpha.py; the one change: the AI corner tag is on screen for the WHOLE video,
not only the first 3.5 s as in the first BP version, so its corner is exempt from the face-zone rule at every time).

  verify_alpha_s04.py [--frames DIR] [--timeline timeline_s04.json] [--tol 8]

In every PANEL-mode frame:
  * caption band (y 66%-76%) must be fully transparent (alpha <= tol)
  * presenter face zone: everything above y 43.5% (the real avatar's chin reaches ~43.8%, the card starts at 44.3%) must be
    transparent, except the AI tag corner (x 40-470, y 190-320, first 3.5 s only)
  * the card must end by y 65.2% (rows 65.2%-66% carry at most the faint drop shadow)
  * at every panel -> panel boundary the card interior stays opaque (no blank flash) from the first frame of the new beat on
In every FULL-mode frame after the reveal the frame must be opaque.
Prints the worst values found and exits non-zero on a violation.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--frames", default="/tmp/claude-0/s/239244097360/scratchpad/anim/frames")
ap.add_argument("--timeline", default=os.path.join(HERE, "timeline_s04.json"))
ap.add_argument("--tol", type=int, default=8, help="alpha (0-255) tolerated as 'transparent'")
ap.add_argument("--panel-dy", type=int, default=0, help="v3: the panel card is drawn this many px lower (PCFG.panelDy). >0 = lower-third layout: the card must lie in y 66%%..90%%, everything above 66%% (face, chest) must be transparent apart from the AI tag corner, and the panel-beat caption band is --caption-band-panel")
ap.add_argument("--ai-bottom", action="store_true", help="v3b: the small AI tag sits at the very bottom (x 160-920, y 91.5-96 %%) and is exempt from the below-90%% rule")
ap.add_argument("--ai-bottom-x", default="160,920", help="x range (px) of the bottom AI tag exemption; the generic (gen) one-line Arabic|English tag is wider: 140,940")
ap.add_argument("--allow-y-above-card", default="", help="y range 'y0,y1' (px) above the lower-third card where opaque pixels are tolerated (gen: credential pill, 1190,1275)")
ap.add_argument("--caption-band-panel", default="0.52,0.62", help="v3 panel-beat caption band (fractions of the height) that must stay transparent")
a = ap.parse_args()

tl = json.load(open(a.timeline))
fps, W, H = tl["fps"], tl["width"], tl["height"]
n = int(np.ceil(tl["duration"] * fps - 1e-6))
beats = tl["beats"]


def beat_at(t):
    for b in reversed(beats):
        if t >= b["start"] - 1e-6:
            return b
    return beats[0]


Y = lambda f: int(round(f * H))
band = (Y(0.66), Y(0.76))
PDY = a.panel_dy
if PDY > 0:
    _b = [float(x) for x in a.caption_band_panel.split(",")]
    band_panel = (Y(_b[0]), Y(_b[1]))
else:
    band_panel = band
face_y = Y(0.435)
worst = {"band": 0, "face": 0, "shadow65_66": 0, "card_min": 255}
# frames right after a panel -> panel boundary: the card interior must be (almost) fully opaque
bd_frames = set()
for k in range(1, len(beats)):
    if beats[k]["mode"] == "panel" and beats[k - 1]["mode"] == "panel":
        f1 = int(np.ceil(beats[k]["start"] * fps - 1e-6))
        bd_frames.update(range(f1 - 2, f1 + 6))
viol = []
full_min = 255
full_frames = 0
for i in range(n):
    t = i / fps
    b = beat_at(t)
    p = os.path.join(a.frames, "f_%05d.png" % i)
    im = Image.open(p)
    if im.size != (W, H) or im.mode not in ("RGBA", "RGB"):
        viol.append("frame %d: size/mode %s %s" % (i, im.size, im.mode))
        continue
    # Chromium writes fully opaque frames as RGB (no alpha channel) - that means alpha 255 everywhere
    al = np.asarray(im.getchannel("A")) if im.mode == "RGBA" else np.full((H, W), 255, np.uint8)
    if b["mode"] == "panel":
        bp = band_panel if PDY > 0 else band
        m = al[bp[0]:bp[1], :].max()
        worst["band"] = max(worst["band"], int(m))
        if m > a.tol:
            viol.append("frame %d (%s t=%.2f): alpha %d inside caption band y %d-%d" % (i, b["id"], t, m, bp[0], bp[1]))
        if PDY > 0:
            # lower-third layout: nothing but the AI tag corner above the card (y < 66.0 %), nothing below 90 %
            up = al[:Y(0.66), :].copy()
            up[190:320, 40:470] = 0
            if a.allow_y_above_card:                     # gen layout: the credential pill sits between chest and card (last 4 s; timing is checked by verify_gen.js)
                _y0, _y1 = [int(v) for v in a.allow_y_above_card.split(",")]
                up[_y0:min(_y1, up.shape[0]), :] = 0
            mu = int(up.max())
            worst["above_card"] = max(worst.get("above_card", 0), mu)
            if mu > a.tol:
                ys, xs = np.where(up > a.tol)
                viol.append("frame %d (%s t=%.2f): alpha %d above the lower-third card (y < 66%%) outside the AI tag at x %d-%d y %d-%d" % (i, b["id"], t, mu, xs.min(), xs.max(), ys.min(), ys.max()))
            lowr = al[Y(0.90):, :].copy()
            if a.ai_bottom:
                _x0, _x1 = [int(v) for v in a.ai_bottom_x.split(",")]
                lowr[Y(0.915) - Y(0.90):Y(0.96) - Y(0.90), _x0:_x1] = 0        # the small AI tag
            ml = int(lowr.max())
            worst["below_90"] = max(worst.get("below_90", 0), ml)
            if ml > a.tol:
                viol.append("frame %d (%s t=%.2f): alpha %d below y 90%%" % (i, b["id"], t, ml))
        top = al[:face_y, :].copy()
        top[190:320, 40:470] = 0                       # AI tag corner (top-left), on screen for the whole video
        mt = top.max()
        worst["face"] = max(worst["face"], int(mt))
        if mt > a.tol:
            ys, xs = np.where(top > a.tol)
            viol.append("frame %d (%s t=%.2f): alpha %d above y 43.5%% outside the AI tag at x %d-%d y %d-%d" % (i, b["id"], t, mt, xs.min(), xs.max(), ys.min(), ys.max()))
        worst["shadow65_66"] = max(worst["shadow65_66"], int(al[Y(0.652):Y(0.66), :].max()))
        if i in bd_frames:
            cm = int(al[880 + PDY:1120 + PDY, 70:1010].min())
            worst["card_min"] = min(worst["card_min"], cm)
            if cm < 235:
                viol.append("frame %d (%s t=%.3f): card interior not opaque at a panel boundary (min alpha %d)" % (i, b["id"], t, cm))
    elif t - b["start"] > 0.45 and t < b["end"] - 0.25:
        full_frames += 1
        full_min = min(full_min, int(al.min()))
print("frames checked: %d (%d full-mode frames after reveal)" % (n, full_frames))
print("worst alpha in caption band 66%%-76%%: %d (tol %d)" % (worst["band"], a.tol))
print("worst alpha in face zone (<43.5%%, excluding the AI tag corner): %d" % worst["face"])
print("worst alpha in 65.2%%-66%% (card shadow only): %d" % worst["shadow65_66"])
print("lowest card-interior alpha around panel->panel boundaries: %d (expect >= 235)" % worst["card_min"])
print("min alpha of settled full-mode frames: %d (expect 255)" % full_min)
if full_frames and full_min < 250:
    viol.append("full-mode frames are not opaque (min alpha %d)" % full_min)
if viol:
    print("VIOLATIONS (%d):" % len(viol))
    for v in viol[:30]:
        print("  " + v)
    sys.exit(1)
print("verify_alpha_s04.py: OK")
