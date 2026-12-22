#!/usr/bin/env python3
"""captions.py IN.srt|IN.vtt OUT.ass [options] -> styled burn-in captions (Arabic OK)
  --size WxH    video size (default 1080x1920)
  --words N     max words on screen at once (default 3; 0 keeps each cue whole)
  --font NAME   font family (default "DejaVu Sans", which covers Arabic)
  --fs PX       font size in pixels (default 5.5% of height vertical, 6% horizontal)
  --y FRAC      where the text sits, as a fraction of the height (default .65 / .90)
  --clip S E    keep only cues between S and E seconds, shifted to start at 0
  --color HEX   text colour (default FFFFFF)   --box  dark box behind the text
  --pop         small zoom-in as each caption appears
Burn in:  ffmpeg -i in.mp4 -vf "ass=OUT.ass:fontsdir=FONTDIR" ... out.mp4"""
import argparse, re

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--size", default="1080x1920")
ap.add_argument("--words", type=int, default=3)
ap.add_argument("--font", default="DejaVu Sans")
ap.add_argument("--fs", type=int)
ap.add_argument("--y", type=float)
ap.add_argument("--clip", nargs=2, type=float)
ap.add_argument("--color", default="FFFFFF")
ap.add_argument("--box", action="store_true")
ap.add_argument("--pop", action="store_true")
a = ap.parse_args()
W, H = map(int, a.size.lower().split("x"))
vertical = H > W
fs = a.fs or round(H * (0.055 if vertical else 0.06))
y = a.y or (0.65 if vertical else 0.90)

def secs(s):
    p = s.strip().replace(",", ".").split(":")
    return (int(p[-3]) * 3600 if len(p) > 2 else 0) + (int(p[-2]) * 60 if len(p) > 1 else 0) + float(p[-1])

cues = []
for block in re.split(r"\n\s*\n", open(a.src, encoding="utf-8-sig").read().strip()):
    lines = [l for l in block.splitlines() if l.strip()]
    for i, l in enumerate(lines):
        if "-->" in l:
            s, e = l.split("-->")
            text = re.sub(r"<[^>]+>", "", " ".join(lines[i + 1:])).strip()
            if text:
                cues.append((secs(s), secs(e.split()[0]), text))
            break

if a.clip:
    S, E = a.clip
    cues = [(max(s, S) - S, min(e, E) - S, t) for s, e, t in cues if e > S and s < E]

events = []
for s, e, t in cues:
    words = t.split()
    if a.words <= 0 or len(words) <= a.words:
        events.append((s, e, t)); continue
    chunks = [" ".join(words[i:i + a.words]) for i in range(0, len(words), a.words)]
    total, cur = sum(len(c) for c in chunks), s
    for c in chunks:
        d = (e - s) * len(c) / total
        events.append((cur, cur + d, c)); cur += d

def at(x):
    cs = max(0, round(x * 100)); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

c = a.color.lstrip("#").upper()
primary = f"&H00{c[4:6]}{c[2:4]}{c[0:2]}"
border, outline, outcol = (3, round(fs * 0.25), "&H80000000") if a.box else (1, max(3, round(fs * 0.07)), "&H00000000")
pop = r"{\fscx85\fscy85\t(0,90,\fscx100\fscy100)}" if a.pop else ""
with open(a.dst, "w", encoding="utf-8") as f:
    f.write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{a.font},{fs},{primary},&H0000FFFF,{outcol},&H80000000,-1,0,0,0,100,100,0,0,{border},{outline},0,2,{round(W * 0.06)},{round(W * 0.06)},{round(H * (1 - y))},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""")
    for s, e, t in events:
        t = t.replace("{", "(").replace("}", ")").replace("\\", "/")
        f.write(f"Dialogue: 0,{at(s)},{at(e)},Cap,,0,0,0,,{pop}{t}\n")
print(f"{len(events)} captions -> {a.dst} ({W}x{H}, {fs}px, {a.font})")
