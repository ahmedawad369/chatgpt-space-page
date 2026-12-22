#!/usr/bin/env python3
"""review_before_after.py - writes the before/after evidence PNGs into /home/user/shorts/pipeline/review/

  review_before_after.py [--clip /path/c1.mp4] [--tag c1] [--frames 50,34]

BEFORE = plain Lanczos upscale of the same source rectangle (what you get with no finishing)
AFTER  = the finish look (look.Look defaults), same framing, same frame
All crops are at 100 % of the 1080x1920 output (no scaling) unless the file name says otherwise.
"""
import argparse, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import look as lk, framing  # noqa: E402

REVIEW = os.path.join(os.path.dirname(HERE), "review")
FONT = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 22)


def decode(path, n_max=400):
    j = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                       capture_output=True).stdout.decode().strip().split(",")
    w, h = int(j[0]), int(j[1])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                         capture_output=True).stdout
    fs = w * h * 3 // 2
    return w, h, np.frombuffer(raw, dtype=np.uint8).reshape(-1, fs)


def render(frames, w, h, idx, look, plan, u, seed=3):
    Y, U, V = lk.split_frame(frames[idx], w, h)
    rect = framing.rect_at(plan, u, w, h)
    y, uu, v = lk.render_frame(Y, U, V, rect, 1080, 1920, look, seed=seed)
    return Image.fromarray(lk.to_rgb8(y, uu, v))


def label(im, text):
    im = im.copy()
    d = ImageDraw.Draw(im)
    tw = d.textlength(text, font=FONT)
    d.rectangle((0, 0, tw + 16, 34), fill=(0, 0, 0))
    d.text((8, 5), text, font=FONT, fill=(255, 255, 255))
    return im


def side_by_side(ims, gap=8):
    w = sum(i.width for i in ims) + gap * (len(ims) - 1)
    out = Image.new("RGB", (w, max(i.height for i in ims)), (255, 255, 255))
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clip", default="/tmp/claude-0/s/239244097360/scratchpad/calm/c1.mp4")
    ap.add_argument("--tag", default="c1")
    ap.add_argument("--frames", default="50,34", help="source frame indices: [0] mouth open, [1] near-neutral")
    ap.add_argument("--face", default=None, help="head_top,eyes,mouth,chin override for another composition")
    a = ap.parse_args()
    if a.face:
        ht, ey, mo, ch = [float(x) for x in a.face.split(",")]
        framing.set_face(head_top=ht, eyes=ey, mouth=mo, chin=ch)
    os.makedirs(REVIEW, exist_ok=True)
    w, h, frames = decode(a.clip)
    f0, f1 = [int(x) for x in a.frames.split(",")]
    plan = framing.clip_plan(0)
    plan_b = framing.clip_plan(1)
    before, after = lk.NONE, lk.Look()

    # 1. eyes/nose/mouth crop 100 %, mouth open
    b = render(frames, w, h, f0, before, plan, 0.4)
    af = render(frames, w, h, f0, after, plan, 0.4)
    box = (250, 150, 830, 790)
    out = side_by_side([label(b.crop(box), "BEFORE plain Lanczos"), label(af.crop(box), "AFTER finish look")])
    p1 = os.path.join(REVIEW, "finish-before-after-face-%s-1.png" % a.tag)
    out.save(p1)

    # 2. skin / beard texture, 100 % and a 2x nearest zoom of the cheek, near-neutral frame
    b = render(frames, w, h, f1, before, plan_b, 0.5, seed=9)
    af = render(frames, w, h, f1, after, plan_b, 0.5, seed=9)
    box2 = (300, 420, 700, 760)
    c1 = side_by_side([label(b.crop(box2), "BEFORE (108% punch-in)"), label(af.crop(box2), "AFTER")])
    zb = b.crop((430, 520, 630, 680)).resize((400, 320), Image.NEAREST)
    za = af.crop((430, 520, 630, 680)).resize((400, 320), Image.NEAREST)
    c2 = side_by_side([label(zb, "BEFORE 200% nearest"), label(za, "AFTER 200% nearest")])
    out = Image.new("RGB", (max(c1.width, c2.width), c1.height + c2.height + 8), (255, 255, 255))
    out.paste(c1, (0, 0))
    out.paste(c2, (0, c1.height + 8))
    p2 = os.path.join(REVIEW, "finish-before-after-skin-%s-2.png" % a.tag)
    out.save(p2)

    # 3. whole frame at phone width (390 px)
    b = render(frames, w, h, f0, before, plan, 0.4)
    af = render(frames, w, h, f0, after, plan, 0.4)
    tw, th = 390, 693
    out = side_by_side([label(b.resize((tw, th), Image.LANCZOS), "BEFORE"), label(af.resize((tw, th), Image.LANCZOS), "AFTER")])
    p3 = os.path.join(REVIEW, "finish-before-after-phone-%s-3.png" % a.tag)
    out.save(p3)

    # 4. what was tried and rejected (face crop 100 %)
    from dataclasses import replace
    box4 = (330, 330, 790, 630)
    tmp = os.path.join("/tmp/claude-0/s/239244097360/scratchpad", "fin")
    os.makedirs(tmp, exist_ok=True)
    plain = render(frames, w, h, f1, before, plan, 0.4, seed=5)
    plain.save(os.path.join(tmp, "plain.png"))
    cas = os.path.join(tmp, "plain_cas.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "plain.png"), "-vf", "cas=0.7", cas], check=True)
    uns = os.path.join(tmp, "plain_unsharp.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, "plain.png"), "-vf", "unsharp=5:5:1.0:5:5:0.0", uns], check=True)
    variants = [
        ("plain Lanczos", plain),
        ("cas=0.7 (rejected: crunchy)", Image.open(cas).convert("RGB")),
        ("unsharp 5x5 1.0 (rejected)", Image.open(uns).convert("RGB")),
        ("cored unsharp .9 (rejected: halos)", render(frames, w, h, f1, replace(lk.NONE, sharpen=0.9, sharpen_radius=1.0), plan, 0.4, 5)),
        ("warm .05 no skin-protect (rejected: wall beige)", render(frames, w, h, f1, replace(after, warm=0.05, skin_protect=0.0, grain=0, bloom=0, vignette=0), plan, 0.4, 5)),
        ("grain 3.5 soft 0 (rejected: noisy skin)", render(frames, w, h, f1, replace(after, grain=3.5, grain_chroma=1.5, grain_soft=0.0), plan, 0.4, 5)),
        ("CHOSEN finish look", render(frames, w, h, f1, after, plan, 0.4, 5)),
    ]
    tiles = [label(im.crop(box4), t) for t, im in variants]
    cols = 2
    rows = (len(tiles) + cols - 1) // cols
    tw_, th_ = tiles[0].size
    sheet = Image.new("RGB", (cols * tw_ + (cols - 1) * 8, rows * th_ + (rows - 1) * 8), (255, 255, 255))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (tw_ + 8), (i // cols) * (th_ + 8)))
    p4 = os.path.join(REVIEW, "finish-before-after-tried-%s-4.png" % a.tag)
    sheet.save(p4)
    print("\n".join([p1, p2, p3, p4]))


if __name__ == "__main__":
    main()
