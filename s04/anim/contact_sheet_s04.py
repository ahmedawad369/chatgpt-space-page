#!/usr/bin/env python3
"""contact_sheet_s04.py - review images from the rendered S04 overlay frames, composited over a MOCK presenter + MOCK English captions at phone size.

  contact_sheet_s04.py [--frames DIR] [--timeline timeline_s04.json] [--review DIR]

writes (REVIEW dir, default ../review):
  s04-contact.png   one settled frame per beat at 390 px wide (mock presenter behind the panel beats, mock captions in the caption band)
  s04-zones.png     the same with the layout guides: face zone, caption band 66-76 %, safe zone, platform UI, card box
  s04-detail.png    the same frames at 540 px wide (4 per row) for reading the small print

The presenter and the captions are stand-ins (the real avatar clip and finish.py captions are not available yet): the captions are the English
line text from lines_S04.json in finish.py's caption style (Inter Bold 72 px, <= 2 lines in 68 % of the width, bottom edge at 76 %).
"""
import argparse
import json
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--frames", default="/tmp/claude-0/s/239244097360/scratchpad/s04/frames")
ap.add_argument("--timeline", default=os.path.join(HERE, "timeline_s04.json"))
ap.add_argument("--review", default=os.path.join(HERE, "..", "review"))
a = ap.parse_args()
os.makedirs(a.review, exist_ok=True)
tl = json.load(open(a.timeline))
fps, W, H = tl["fps"], tl["width"], tl["height"]
lines = {l["n"]: l for l in tl["lines"]}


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


def line_at(t):
    for l in tl["lines"]:
        if l["start"] - 1e-6 <= t < l["end"] - 1e-6:
            return l
    return tl["lines"][-1]


def wrap(txt, fnt, max_w):
    words, out, cur = txt.split(), [], ""
    for w in words:
        c = (cur + " " + w).strip()
        if fnt.getlength(c) <= max_w or not cur:
            cur = c
        else:
            out.append(cur); cur = w
    out.append(cur)
    return out


def chunks(txt, fnt, max_w, max_words=5):
    """phrase chunks like finish.py: <= 5 words and <= 2 lines of max_w each"""
    ws, out, cur = txt.split(), [], []
    for w in ws:
        cand = cur + [w]
        if len(cand) > max_words or len(wrap(" ".join(cand), fnt, max_w)) > 2:
            out.append(" ".join(cur)); cur = [w]
        else:
            cur = cand
    if cur:
        out.append(" ".join(cur))
    return out


def mock_caption(im, t):
    """caption in finish.py style: Inter Bold 72, white, dark outline, centred, <= 2 lines, block bottom edge at 76 % of the height.
    The English line text is split into <= 5-word chunks shown one after the other, proportionally to the line's duration (the real timing comes from finish.py)."""
    if t >= lines[15]["end"]:
        return im
    fnt = font(72, True)
    ln = line_at(t)
    cs = chunks(ln["en"], fnt, W * 0.68 * 0.98)
    k = min(len(cs) - 1, int((t - ln["start"]) / max(1e-6, ln["end"] - ln["start"]) * len(cs)))
    ls = wrap(cs[k], fnt, W * 0.68 * 0.98)
    d = ImageDraw.Draw(im)
    lh = 86
    y = int(0.76 * H) - lh * len(ls) + 4
    for j, s in enumerate(ls):
        d.text((W // 2, y + j * lh), s, font=fnt, fill=(255, 255, 255), anchor="ma", stroke_width=6, stroke_fill=(10, 10, 10))
    return im


def frame_at(t, bg, caption=True):
    i = int(round(t * fps))
    i = max(0, min(i, int(round(tl["duration"] * fps)) - 1))
    im = Image.open(os.path.join(a.frames, "f_%05d.png" % i)).convert("RGBA")
    base = bg.convert("RGBA")
    out = base
    out.alpha_composite(im)           # full-mode beats cover the whole frame (opaque emerald); panel beats leave the presenter visible
    out = out.convert("RGB")
    if caption:
        out = mock_caption(out, t)
    return out, i


def guides(im):
    d = ImageDraw.Draw(im, "RGBA")
    Y = lambda f: int(f * H)
    d.rectangle((0, Y(0.08), W, Y(0.30)), outline=(80, 200, 255, 255), width=4)                 # face zone
    d.rectangle((0, Y(0.66), W, Y(0.76)), fill=(255, 60, 60, 60), outline=(255, 60, 60, 255), width=4)   # caption band 66-76 %
    d.rectangle((int(0.06 * W), Y(0.10), int(0.84 * W), Y(0.76)), outline=(255, 230, 60, 255), width=4)  # safe zone
    d.rectangle((int(0.85 * W), 0, W, Y(1)), fill=(0, 0, 0, 70))                                # right platform UI
    d.rectangle((0, Y(0.78), W, H), fill=(0, 0, 0, 70))                                         # bottom platform UI
    d.rectangle((40, Y(0.449), 1040, Y(0.657)), outline=(120, 255, 120, 255), width=3)          # panel card box (44.9-65.7 %)
    return im


bg = mock_presenter()
beats = tl["beats"]
LABEL = {"hookq": "1a question card + timeline (full)", "hook": "1b presenter + calendar timeline",
         "b2": "2 personal assessment / type 1 or 2", "b3": "3 the aim + 3 icons", "b4a": "4a two triggers -> break the fast",
         "b4b": "4b emergency card (full)", "b5": "5 don't change meds + questions", "end": "end card: recap, credential, sources"}


def settled(b):
    dur = b["end"] - b["start"]
    return b["start"] + min(dur * 0.88, dur - 0.1)


def sheet(path, with_guides, tw, cols):
    th = int(H * tw / W)
    rows = (len(beats) + cols - 1) // cols
    pad, cap = 10, 58
    S = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + cap + pad) + pad), (24, 24, 24))
    d = ImageDraw.Draw(S)
    for k, b in enumerate(beats):
        t = settled(b)
        im, i = frame_at(t, bg)
        if with_guides:
            im = guides(im)
        tile = im.resize((tw, th), Image.LANCZOS)
        x = pad + (k % cols) * (tw + pad)
        y = pad + (k // cols) * (th + cap + pad)
        S.paste(tile, (x, y))
        d.text((x + 4, y + th + 6), "%s  %s  t=%.2fs (f%d)" % (b["id"], b["mode"], t, i), fill=(230, 230, 230), font=font(15, True))
        d.text((x + 4, y + th + 26), LABEL.get(b["id"], b["id"]), fill=(160, 200, 180), font=font(13))
        d.text((x + 4, y + th + 42), "lines " + ",".join(str(l["n"]) for l in b["lines"]), fill=(150, 150, 150), font=font(12))
    S.save(path)
    print("wrote", path, S.size)


sheet(os.path.join(a.review, "s04-contact.png"), False, 390, 4)
sheet(os.path.join(a.review, "s04-zones.png"), True, 390, 4)
sheet(os.path.join(a.review, "s04-detail.png"), False, 540, 4)
