#!/usr/bin/env python3
"""frame_decor.py SRC.png OUT_PREFIX  -> frames a 2160x3840 decor/look image exactly like the approved look D.
Target (of 1080x1920): inter-pupil distance 124.187 px, eye line y=487.06, eye-centre x=551.75.
Writes OUT_PREFIX_framed.jpg (1080x1920), OUT_PREFIX_framed_dark.jpg (bottom 20 % darkened, smoothstep to 22 %), OUT_PREFIX_meas.json.
If the crop box leaves the source image the missing strip is reported (never silently invented)."""
import json, sys
import cv2, numpy as np
from PIL import Image
MODEL = "/home/user/shorts/s04/finish_v3/models/face_detection_yunet_2023mar.onnx"
src, pre = sys.argv[1], sys.argv[2]
IPD_T, EYE_Y_T, CX_T = 124.187, 487.06, 551.75
im = Image.open(src).convert("RGB"); W, H = im.size
bgr = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
det = cv2.FaceDetectorYN.create(MODEL, "", (W, H), 0.6, 0.3, 5000)
_, faces = det.detect(bgr)
if faces is None or len(faces) == 0:
    sys.exit("no face found")
f = max(faces, key=lambda r: r[2] * r[3])
re_, le = f[4:6], f[6:8]            # YuNet: right-eye (image-left) then left-eye
ipd = float(np.hypot(*(re_ - le))); eye_y = float((re_[1] + le[1]) / 2); cx = float((re_[0] + le[0]) / 2)
s = IPD_T / ipd
box = [cx - CX_T / s, eye_y - EYE_Y_T / s, 1080 / s, 1920 / s]
l, t, w, h = box
miss = dict(left=max(0, -l), top=max(0, -t), right=max(0, l + w - W), bottom=max(0, t + h - H))
meas = dict(src=src, size=[W, H], score=float(f[-1]), ipd=ipd, eye_y=eye_y, cx=cx, scale=s, crop=box, outside_px=miss)
print(json.dumps(meas))
if any(v > 0.5 for v in miss.values()):
    print("WARNING: crop box leaves the image:", miss)
canvas = Image.new("RGB", (int(round(max(w, 1))), int(round(max(h, 1)))), (0, 0, 0))
cr = im.crop((int(round(max(l, 0))), int(round(max(t, 0))), int(round(min(l + w, W))), int(round(min(t + h, H)))))
canvas.paste(cr, (int(round(max(-l, 0))), int(round(max(-t, 0)))))
fr = canvas.resize((1080, 1920), Image.LANCZOS)
fr.save(pre + "_framed.jpg", quality=93)
a = np.asarray(fr).astype(np.float32)
y = np.arange(1920, dtype=np.float32) / 1920.0
# bottom 20 %: smoothstep ramp from y=0.80 down to the last row, final brightness factor 0.22 (measured on the earlier C2 pair: matches within 2 %)
d = np.clip((y - 0.80) / 0.20, 0, 1); d = d * d * (3 - 2 * d)
fac = 1.0 - 0.78 * d
Image.fromarray(np.clip(a * fac[:, None, None], 0, 255).astype(np.uint8)).save(pre + "_framed_dark.jpg", quality=93)
json.dump(meas, open(pre + "_meas.json", "w"))
