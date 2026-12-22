#!/usr/bin/env python3
"""make_test_overlay.py - a small synthetic RGBA overlay (ProRes 4444 with alpha) to test finish.py's compositing.

  make_test_overlay.py --durations 2.77,3.1,... --out /path/overlay_test.mov

Panel y 41.5..63 % (below the presenter's chin, --panel-top), step pill, a soft shadow (partial alpha),
a full-frame opaque cutaway on clip 5, all animated as a function of time.  Colours are the
channel's emerald/gold so a wrong YUV matrix would show as a colour shift."""
import argparse, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("--durations", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--cutaway", type=int, default=5, help="clip number that gets a full-frame opaque cutaway (0 = none)")
ap.add_argument("--panel-top", type=float, default=0.415, help="top of the explainer card as a fraction of the height (durations.json face_safe.panel_top_min)")
a = ap.parse_args()
D = [float(x) for x in a.durations.split(",")]
W, H, FPS = 1080, 1920, 30
F = lambda sz, b=True: ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-%s.otf" % ("Bold" if b else "Regular"), sz)
bounds = np.cumsum([0] + D)
total = int(round(sum(D) * FPS))
EM, EM2, GOLD, CREAM = (15, 76, 58), (18, 99, 75), (212, 175, 55), (246, 241, 227)


def ease(u):
    u = min(max(u, 0), 1)
    return 1 - (1 - u) ** 3


_BD = []


def backdrop():
    """radial emerald gradient + dark vignette exactly like engine.js full mode (8-bit, no dither: this is what bands after x264)"""
    if not _BD:
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xs / W - 0.5) * W / H * 1.0) ** 2 + (ys / H - 0.42) ** 2) / (0.85 * (W / H) ** 0.0)
        t = np.clip(r / 0.85, 0, 1)[..., None]
        c0, c1, c2 = np.array([23, 113, 90], np.float32), np.array([15, 76, 58], np.float32), np.array([8, 46, 36], np.float32)
        col = np.where(t < 0.55, c0 + (c1 - c0) * (t / 0.55), c1 + (c2 - c1) * ((t - 0.55) / 0.45))
        v = np.clip((np.sqrt(((xs / W - 0.5) * W / H) ** 2 + (ys / H - 0.5) ** 2) / 0.78 - 0.55) / 0.45, 0, 1)[..., None] * 0.55
        col = col * (1 - v) + np.array([2, 19, 14], np.float32) * v
        _BD.append(np.clip(np.rint(col), 0, 255).astype(np.uint8))
    return _BD[0]


def frame(t):
    i = int(np.searchsorted(bounds, t, side="right") - 1)
    i = min(i, len(D) - 1)
    lt, dur = t - bounds[i], D[i]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    k = ease(lt / 0.3) * ease((dur - lt) / 0.2)
    if (i + 1) == a.cutaway:
        bg = Image.fromarray(backdrop(), "RGB").convert("RGBA")          # the engine's smooth radial emerald (banding test)
        d = ImageDraw.Draw(bg)
        d.rounded_rectangle((90, 520, 990, 1250), 48, fill=EM2 + (255,), outline=GOLD + (255,), width=6)
        d.text((W // 2, 800), "FULL CUTAWAY", font=F(96), fill=CREAM + (255,), anchor="mm")
        d.text((W // 2, 960), "opaque, no alpha", font=F(48, False), fill=GOLD + (255,), anchor="mm")
        bg.putalpha(Image.eval(Image.new("L", (W, H), 255), lambda v: int(v * ease(lt / 0.25) * ease((dur - lt) / 0.2))))
        return bg
    y0, y1 = int(H * a.panel_top), int(H * 0.63)
    off = int((1 - k) * 80)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((50, y0 + 14 + off, 1030, y1 + 22 + off), 56, fill=(0, 0, 0, int(110 * k)))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(18)))
    pn = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(pn)
    d.rounded_rectangle((40, y0 + off, 1040, y1 + off), 56, fill=EM + (int(238 * k),), outline=GOLD + (int(255 * k),), width=4)
    d.rounded_rectangle((80, y0 + 34 + off, 310, y0 + 100 + off), 33, fill=GOLD + (int(255 * k),))
    d.text((195, y0 + 67 + off), "STEP %d/7" % (i + 1), font=F(36), fill=EM + (int(255 * k),), anchor="mm")
    d.text((W // 2, (y0 + y1) // 2 + 20 + off), "TEST PANEL", font=F(88), fill=CREAM + (int(255 * k),), anchor="mm")
    im = Image.alpha_composite(im, pn)
    # thin gold progress bar near y 9 %
    pb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(pb).rounded_rectangle((60, 170, 60 + int(960 * (t / (bounds[-1] + 1e-9))), 180), 5, fill=GOLD + (230,))
    return Image.alpha_composite(im, pb)


enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
                        "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuva444p10le",
                        "-c:v", "prores_ks", "-profile:v", "4444", "-alpha_bits", "16", "-vendor", "apl0", "-pix_fmt", "yuva444p10le",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", a.out], stdin=subprocess.PIPE)
for n in range(total):
    enc.stdin.write(np.asarray(frame((n + 0.5) / FPS), dtype=np.uint8).tobytes())
enc.stdin.close()
sys.exit(enc.wait())
