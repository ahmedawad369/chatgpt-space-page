#!/usr/bin/env python3
"""contact_sheet.py - review images from the rendered overlay frames, composited over a mock presenter at phone size.

  contact_sheet.py [--frames DIR] [--timeline timeline.json] [--review DIR]

writes (in REVIEW dir, default ../review):
  engine-contact.png     every beat at 390 px wide (settled frame), over a mock presenter
  engine-zones.png       the same with the layout guides: face zone, caption band 64%-74%, safe zone, platform UI
  engine-arm-motion.png  3 mid-animation frames of the heart-level arm beat (STEP 3)
"""
import argparse
import json
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--frames", default="/tmp/claude-0/s/239244097360/scratchpad/anim/frames")
ap.add_argument("--timeline", default=os.path.join(HERE, "timeline.json"))
ap.add_argument("--review", default=os.path.join(HERE, "..", "review"))
a = ap.parse_args()
os.makedirs(a.review, exist_ok=True)
tl = json.load(open(a.timeline))
fps, W, H = tl["fps"], tl["width"], tl["height"]


def font(sz, bold=False):
    for p in ("/usr/share/fonts/opentype/inter/Inter-%s.otf" % ("Bold" if bold else "Medium"),
              "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def mock_presenter():
    """Stylised stand-in for the avatar (not a real person): wall gradient, head/neck/shoulders in the top third."""
    bg = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / H
        px.line([(0, y), (W, y)], fill=(int(96 - 40 * k), int(88 - 38 * k), int(80 - 36 * k)))
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((120, 520, 960, 2200), radius=260, fill=(34, 40, 52))        # jacket / torso
    d.polygon([(420, 520), (660, 520), (540, 760)], fill=(226, 222, 214))             # shirt V
    d.rectangle((470, 430, 610, 580), fill=(196, 150, 120))                           # neck
    d.ellipse((380, 130, 700, 540), fill=(206, 160, 130))                             # head
    d.pieslice((372, 112, 708, 380), 180, 360, fill=(48, 38, 32))                     # hair
    d.ellipse((450, 300, 490, 322), fill=(60, 44, 38)); d.ellipse((590, 300, 630, 322), fill=(60, 44, 38))
    d.arc((470, 400, 610, 460), 20, 160, fill=(120, 70, 66), width=6)
    return bg.filter(ImageFilter.GaussianBlur(5))


def frame_at(t, bg):
    i = int(round(t * fps))
    i = max(0, min(i, int(round(tl["duration"] * fps)) - 1))
    im = Image.open(os.path.join(a.frames, "f_%05d.png" % i)).convert("RGBA")
    out = bg.convert("RGBA")
    out.alpha_composite(im)
    return out.convert("RGB"), i


def guides(im):
    d = ImageDraw.Draw(im, "RGBA")
    Y = lambda f: int(f * H)
    d.rectangle((0, Y(0.08), W, Y(0.30)), outline=(80, 200, 255, 255), width=4)                 # face zone
    d.rectangle((0, Y(0.64), W, Y(0.74)), fill=(255, 60, 60, 60), outline=(255, 60, 60, 255), width=4)   # caption band
    d.rectangle((int(0.06 * W), Y(0.10), int(0.84 * W), Y(0.76)), outline=(255, 230, 60, 255), width=4)  # safe zone
    d.rectangle((int(0.85 * W), 0, W, Y(1)), fill=(0, 0, 0, 70))                                # right platform UI
    d.rectangle((0, Y(0.78), W, H), fill=(0, 0, 0, 70))                                         # bottom platform UI
    d.rectangle((40, Y(0.31), 1040, Y(0.62)), outline=(120, 255, 120, 255), width=3)            # panel card box
    return im


bg = mock_presenter()
TW = 390
TH = int(H * TW / W)
beats = tl["beats"]


def settled(b):
    dur = b["end"] - b["start"]
    return b["start"] + min(dur * 0.8, dur - 0.28)


def sheet(path, with_guides):
    cols = 5
    rows = (len(beats) + cols - 1) // cols
    pad, cap = 10, 40
    S = Image.new("RGB", (cols * (TW + pad) + pad, rows * (TH + cap + pad) + pad), (24, 24, 24))
    d = ImageDraw.Draw(S)
    for k, b in enumerate(beats):
        t = settled(b)
        im, i = frame_at(t, bg)
        if with_guides:
            im = guides(im)
        tile = im.resize((TW, TH), Image.LANCZOS)
        x = pad + (k % cols) * (TW + pad)
        y = pad + (k // cols) * (TH + cap + pad)
        S.paste(tile, (x, y))
        d.text((x + 4, y + TH + 6), "%s  %s  t=%.2fs (f%d)" % (b["id"], b["mode"], t, i), fill=(230, 230, 230), font=font(15, True))
        d.text((x + 4, y + TH + 24), b["label"], fill=(160, 200, 180), font=font(12))
    S.save(path)
    print("wrote", path, S.size)


sheet(os.path.join(a.review, "engine-contact.png"), False)
sheet(os.path.join(a.review, "engine-zones.png"), True)

# 3 mid-animation frames of the arm beat
b3 = [b for b in beats if b["id"] == "step3"][0]
dur3 = b3["end"] - b3["start"]
times = [b3["start"] + x for x in (1.15, 1.95, 2.9)]
labels = ["arm low: cuff below the heart-level line", "arm lifting onto the table", "settled: cuff middle on the line, check"]
M = 540
MH = int(H * M / W)
S = Image.new("RGB", (3 * (M + 10) + 10, MH + 56), (24, 24, 24))
d = ImageDraw.Draw(S)
for k, t in enumerate(times):
    im, i = frame_at(t, bg)
    S.paste(im.resize((M, MH), Image.LANCZOS), (10 + k * (M + 10), 10))
    d.text((14 + k * (M + 10), MH + 16), "%s  (t=%.2fs, frame %d)" % (labels[k], t, i), fill=(230, 230, 230), font=font(15, True))
p = os.path.join(a.review, "engine-arm-motion.png")
S.save(p)
print("wrote", p, S.size)
