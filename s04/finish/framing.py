#!/usr/bin/env python3
"""framing.py - per-clip framing of the avatar clips: size / eye-line / chin-line match + slow push-in, as float source rectangles.

Output is 1080x1920.  A zoom z shows (1/z) of the full source height (and of the matching 9:16 slice of the width: a 768x1344
source loses 6 px left and right at z = 1).  z can never be below 1: nothing outside the source is ever shown.

Why this is track based (v2):  the avatar clips do NOT share one composition.  Measured on the seven clips
(measure_face.py, fractions of the source height): head height (hair tip to chin) 0.286 .. 0.374, chin line 0.374 .. 0.406,
hair tips 0.025 .. 0.083 from the top, and the head leans toward the camera by up to 20 % inside a clip.  A single set of face
constants (v1) therefore cropped the hair of the tight clips when it punched in and let the chin drop behind the explainer card.
Now every clip is planned from its own per-frame head track:

  * zoom z (and a very slow push-in on top of it) is chosen per clip so that the head is as close as possible to ONE common head
    height on screen (size match across the hard cuts) - without cropping the hair tips (head-room clamp) and without letting the
    chin line fall below the explainer card (chin clamp).  Tight clips stay at z = 1.00 (there is no room to punch in);
    clips with head-room (c3, c1, c7) are brought up to the common size.
  * the rectangle is anchored on the CHIN of that clip, so the chin line sits at (about) the same screen height in every clip
    (eye-line match) and the card never needs to move.
  * a gentle, low-passed vertical follow cancels the slow drift of the head (leaning in/out) so the chin does not creep down
    into the card; it moves the picture by a few pixels per second at most (an operator's tilt, not a stabiliser).
  * every rectangle is a float: one Lanczos resampling does upscale + zoom + crop (no integer crop, no stepping).

Everything is returned per OUTPUT frame (plan["rects"]), together with where the face lines land on screen
(plan["screen"]), which finish.py reports in durations.json as face_safe.
"""
import math
import numpy as np

OUT_W, OUT_H = 1080, 1920

# legacy constants of the calm c1 composition (fractions of the SOURCE height).  Used only when no track is available
# (no opencv and no cached measurement) and by review_before_after.py for its c1 crops.
FACE = dict(head_top=0.082, eyes=0.235, mouth=0.333, chin=0.387, cx=0.495)

# ----- targets (fractions of the OUTPUT height) ------------------------------------------------------------------
TARGET_HEAD = 0.345      # common on-screen head height, hair tip to chin (the median clip at z = 1)
TARGET_CHIN = 0.385      # preferred chin line
CHIN_LIMIT = 0.395       # 95th percentile of the chin line must stay above this (explainer card starts at ~0.411)
TOP_MIN = 0.012          # the hair tips (not the hair mass) keep at least this much room above them
PUSH = 0.03              # slow push-in per clip when there is room for it


def set_face(head_top=None, eyes=None, mouth=None, chin=None, cx=None):
    """override the legacy face constants (fractions of the source height)"""
    for k, v in dict(head_top=head_top, eyes=eyes, mouth=mouth, chin=chin, cx=cx).items():
        if v is not None:
            FACE[k] = v


def ease(u):
    """cosine ease in/out, 0..1"""
    u = min(max(u, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def base_window(src_w, src_h):
    """(w, h) in source pixels of the 100 % framing"""
    w = src_h * OUT_W / OUT_H
    if w <= src_w:
        return w, float(src_h)
    return float(src_w), src_w * OUT_H / OUT_W      # narrower than 9:16: keep full width


# ============================================================================== legacy single-composition API (v1)
def rect_for(z, src_w, src_h, screen_y=None, anchor=None):
    """source rectangle (x0,y0,x1,y1) at zoom z with `anchor` (source fractions) drawn at screen x = 0.5 and
    y = screen_y (output fraction; default = where it sits at 100 %)."""
    ax, ay = anchor if anchor else (FACE["cx"], FACE["chin"])
    bw, bh = base_window(src_w, src_h)
    w, h = bw / z, bh / z
    base_y0 = (src_h - bh) / 2.0
    sy = (ay * src_h - base_y0) / bh if screen_y is None else screen_y
    x0 = ax * src_w - 0.5 * w
    y0 = ay * src_h - sy * h
    x0 = min(max(x0, 0.0), src_w - w)
    y0 = min(max(y0, 0.0), src_h - h)
    return (x0, y0, x0 + w, y0 + h)


def clip_plan(index, zoom_a=1.00, zoom_b=1.08, push=0.03, chin_y=None):
    """legacy v1 plan: even -> A, odd -> B, constant face geometry (kept for the review scripts / no-track fallback)"""
    punch = index % 2 == 1
    z0 = zoom_b if punch else zoom_a
    return dict(punch=punch, z0=z0, z1=z0 + push, chin_y=chin_y)


def max_zoom(src_w, src_h, chin_y=None, headroom=0.015):
    bw, bh = base_window(src_w, src_h)
    base_y0 = (src_h - bh) / 2.0
    chin_screen = (FACE["chin"] * src_h - base_y0) / bh if chin_y is None else chin_y
    span = (FACE["chin"] - FACE["head_top"]) * src_h / bh
    return max(1.0, (chin_screen - headroom) / span)


def rect_at(plan, u, src_w, src_h):
    """source rectangle of a plan at progress u (0..1 over the clip's output frames)"""
    if "rects" in plan:
        n = len(plan["rects"])
        return plan["rects"][min(max(int(round(u * (n - 1))), 0), n - 1)]
    z = plan["z0"] + (plan["z1"] - plan["z0"]) * ease(u)
    z = min(z, max_zoom(src_w, src_h, plan.get("chin_y")))
    return rect_for(z, src_w, src_h, screen_y=plan.get("chin_y"))


def face_lines(plan, u, src_w=768, src_h=1344):
    """where head-top / eyes / mouth / chin land on screen (fractions of output height) at progress u (legacy constants)"""
    x0, y0, x1, y1 = rect_at(plan, u, src_w, src_h)
    h = y1 - y0
    return {k: round((FACE[k] * src_h - y0) / h, 4) for k in ("head_top", "eyes", "mouth", "chin")}


# ============================================================================== v2: plan from a head track
def _lowpass(x, fps, hz):
    """zero-phase gaussian smoothing, sigma = 1/(2 pi hz) seconds"""
    sig = max(fps / (2 * math.pi * hz), 0.5)
    r = int(math.ceil(3 * sig))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    p = np.pad(np.asarray(x, dtype=float), r, mode="edge")
    return np.convolve(p, k, mode="valid")


def _sample(track, key, ts, nframes, fps_out, flip=False):
    """track series resampled to the output frames (output frame k <- source frame covering its mid-time)"""
    arr = np.asarray(track[key], dtype=float)
    idx = np.floor((ts + (np.arange(nframes) + 0.5) / fps_out) * track["fps"] + 1e-6).astype(int)
    v = arr[np.clip(idx, 0, len(arr) - 1)]
    return 1.0 - v if (flip and key == "cx") else v


def plan_from_track(track, ts, nframes, fps_out, src_w, src_h, index=0, push=PUSH, target_head=None, target_chin=None,
                    chin_limit=None, top_min=None, follow=0.6, flip=False, zoom_cap=1.18):
    """per-clip plan: zoom + chin anchor chosen from the clip's own head track -> dict(rects=[...per output frame...], screen=...)"""
    target_head = TARGET_HEAD if target_head is None else target_head
    target_chin = TARGET_CHIN if target_chin is None else target_chin
    chin_limit = CHIN_LIMIT if chin_limit is None else chin_limit
    top_min = TOP_MIN if top_min is None else top_min
    bw, bh = base_window(src_w, src_h)
    top = _sample(track, "head_top", ts, nframes, fps_out)
    chin = _sample(track, "chin", ts, nframes, fps_out)
    eyes = _sample(track, "eyes", ts, nframes, fps_out)
    mouth = _sample(track, "mouth", ts, nframes, fps_out)
    cx = _sample(track, "cx", ts, nframes, fps_out, flip=flip)
    # source fractions are of the SOURCE height; the base window is the full height when src is >= 9:16
    base_y0 = (src_h - bh) / 2.0 / src_h
    base_f = bh / src_h
    head_med = float(np.median(chin - top))
    chin_med = float(np.median(chin))
    cx_med = float(np.median(cx))
    chin_lp = _lowpass(chin, fps_out, 0.8)
    cx_lp = _lowpass(cx, fps_out, 0.8)
    u = np.linspace(0.0, 1.0, nframes) if nframes > 1 else np.zeros(1)

    def build(z0, yc, pushv):
        """rects for every output frame: zoom z(u) = z0 + pushv*ease(u), chin median anchored on screen height yc"""
        rects, scr = [], []
        for k in range(nframes):
            z = z0 + pushv * ease(u[k])
            h_f = base_f / z                                  # rect height as a fraction of the source height
            y0 = chin_med - yc * h_f + follow * (chin_lp[k] - chin_med)
            y0 = min(max(y0, base_y0), base_y0 + base_f - h_f)
            h_px = h_f * src_h
            w_px = bw / z
            x0 = (cx_med + follow * (cx_lp[k] - cx_med)) * src_w - 0.5 * w_px
            x0 = min(max(x0, 0.0), src_w - w_px)
            rects.append((x0, y0 * src_h, x0 + w_px, y0 * src_h + h_px))
            s = lambda a: (a[k] - y0) / h_f
            scr.append((s(top), s(eyes), s(mouth), s(chin)))
        return rects, np.array(scr)

    best = None
    for z0 in np.arange(1.0, zoom_cap + 1e-9, 0.005):
        for yc in np.arange(0.36, 0.4101, 0.0025):
            rects, scr = build(z0, yc, 0.0)
            chin_s, top_s = scr[:, 3], scr[:, 0]
            c95 = float(np.percentile(chin_s, 95))
            t05 = float(np.percentile(top_s, 5))
            head = float(np.median(scr[:, 3] - scr[:, 0]))
            cost = ((head - target_head) / 0.02) ** 2 + 0.3 * ((float(np.median(chin_s)) - target_chin) / 0.01) ** 2
            cost += 10 * (max(0.0, c95 - chin_limit) / 0.003) ** 2 + 4 * (max(0.0, top_min - t05) / 0.003) ** 2
            if best is None or cost < best[0]:
                best = (cost, float(z0), float(yc))
    _, z0, yc = best
    # slow push-in only while the constraints still hold at the end zoom
    pushv = 0.0
    for p in np.arange(push, -1e-9, -0.005):
        rects, scr = build(z0, yc, float(p))
        if np.percentile(scr[:, 3], 95) <= chin_limit + 0.004 and np.percentile(scr[:, 0], 5) >= top_min - 0.004:
            pushv = float(p)
            break
    rects, scr = build(z0, yc, pushv)
    chin_s, top_s, eyes_s, mouth_s = scr[:, 3], scr[:, 0], scr[:, 1], scr[:, 2]
    summary = dict(z0=round(z0, 4), z1=round(z0 + pushv, 4), push=round(pushv, 4), chin_anchor=round(yc, 4),
                   head_h=round(float(np.median(chin_s - top_s)), 4),
                   top_min=round(float(top_s.min()), 4), top_p5=round(float(np.percentile(top_s, 5)), 4),
                   eyes_med=round(float(np.median(eyes_s)), 4), mouth_med=round(float(np.median(mouth_s)), 4), mouth_max=round(float(mouth_s.max()), 4),
                   chin_med=round(float(np.median(chin_s)), 4), chin_p95=round(float(np.percentile(chin_s, 95)), 4), chin_max=round(float(chin_s.max()), 4),
                   flipped=bool(flip))
    return dict(punch=z0 > 1.0 + 1e-6, z0=z0, z1=z0 + pushv, chin_y=yc, rects=rects, screen=scr, summary=summary)


if __name__ == "__main__":
    print(base_window(768, 1344))
