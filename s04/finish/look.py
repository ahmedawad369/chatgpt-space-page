#!/usr/bin/env python3
"""look.py - the per-frame "real camera" look for the avatar clips.

One function does everything that has to be pixel-exact:

    render_frame(Y, U, V, rect, out_w, out_h, p, seed) -> (Y8, U8, V8)

  * Y, U, V   : the source frame as 8-bit planes (yuv420p, BT.709 limited range)
  * rect      : (x0, y0, x1, y1) float source rectangle in LUMA pixels (this is the
                framing: sub-pixel safe, because PIL resamples from the SOURCE
                with a float box -> one Lanczos pass does upscale + zoom + crop,
                nothing is rounded to whole pixels, so slow push-ins do not step)
  * p         : Look parameters (below)
  * seed      : integer, deterministic grain (temporal: different every frame)

Pipeline inside (all float32):
  1. resample Y with Lanczos, U/V with bicubic straight to full output resolution
     (chroma siting corrected for 4:2:0 "left" siting), no intermediate crop
  2. detail recovery: cored unsharp on luma only (only real edges are boosted, skin
     micro-texture and codec noise are not)
  3. YCbCr -> RGB (BT.709), grade in RGB:
        - warm white balance that protects skin (strong on neutral surfaces, weak on
          already-saturated skin tones)
        - lifted blacks + gentle filmic S-curve + highlight roll-off
        - slight global desaturation (AI skin is over-saturated)
  4. optical touches: very light highlight bloom ("pro-mist"), face-centred vignette
  5. back to YCbCr, add luminance grain (temporal, spatially correlated, strongest in
     the mid-tones, weaker in deep shadows and highlights) + a trace of chroma grain
  6. quantise to 8 bit with the grain acting as dither, 4:2:0 chroma downsample
"""
from dataclasses import dataclass, field, replace
import math
import numpy as np
from PIL import Image

# ----------------------------------------------------------------------------- params


@dataclass
class Look:
    # detail recovery (luma unsharp, cored)
    sharpen: float = 0.40        # amount
    sharpen_radius: float = 1.0  # gaussian sigma in OUTPUT pixels
    sharpen_core: float = 1.5    # detail below this (8-bit code values) is left alone
    # colour
    warm: float = 0.022          # +R / -B white-balance push (fraction)
    skin_protect: float = 0.65   # 0 = warm everything equally, 1 = no warming on saturated pixels
    sat: float = 0.96            # global saturation
    exposure: float = 0.955      # display-domain gain: the avatar's skin sits at ~93 % (hot); a real exposure puts it nearer 88 %
    lift: float = 0.020          # black lift (fraction of full scale, applied to display-referred luma)
    contrast: float = 0.14       # S-curve strength (0 = none)
    shoulder: float = 0.10       # highlight roll-off strength
    shadow_tint: float = 0.006   # cool shadows (B up / R down) very slightly
    # optics
    bloom: float = 0.035         # strength of highlight bloom
    bloom_sigma: float = 10.0
    bloom_thresh: float = 0.86
    vignette: float = 0.10       # corner darkening (fraction)
    vig_cx: float = 0.5          # vignette centre (fraction of frame)
    vig_cy: float = 0.34
    # grain
    grain: float = 1.4           # luma sigma in 8-bit code values at the mid-tones
    grain_chroma: float = 0.6
    grain_soft: float = 0.75     # spatial softness of the grain (gaussian sigma px)
    # wall colour match across the hard cuts (set per clip by finish.py; None = off).  RGB in 0..1, the same space as the
    # decoded source (BT.709 limited -> full).  Pixels close to wall_src get the gain wall_dst / wall_src (multiplicative, so the
    # wall's own gradient and noise survive); wall_tol = (full effect below, no effect above) distance in 8-bit RGB units.
    wall_src: tuple = None
    wall_dst: tuple = None
    wall_tol: tuple = (10.0, 30.0)
    # misc
    chroma_resample: str = "bicubic"


def replace_look(p, **kw):
    return replace(p, **kw)


NONE = Look(sharpen=0, warm=0, sat=1, lift=0, contrast=0, shoulder=0, shadow_tint=0, bloom=0,
            vignette=0, grain=0, grain_chroma=0)

_PIL = {"lanczos": Image.LANCZOS, "bicubic": Image.BICUBIC, "bilinear": Image.BILINEAR}

# BT.709 limited-range matrices
_KR, _KB = 0.2126, 0.0722
_KG = 1 - _KR - _KB


# ----------------------------------------------------------------------------- helpers
def split_frame(buf, w, h):
    """one yuv420p frame (bytes/ndarray) -> Y (h,w), U, V (h/2,w/2) uint8 views"""
    a = np.frombuffer(buf, dtype=np.uint8) if not isinstance(buf, np.ndarray) else buf
    y = a[: w * h].reshape(h, w)
    u = a[w * h: w * h + w * h // 4].reshape(h // 2, w // 2)
    v = a[w * h + w * h // 4: w * h + w * h // 2].reshape(h // 2, w // 2)
    return y, u, v


def _resample_plane(plane, rect, out_w, out_h, resample, scale_div=1, shift_x=0.0):
    x0, y0, x1, y1 = [c / scale_div for c in rect]
    box = (x0 + shift_x, y0, x1 + shift_x, y1)
    im = Image.fromarray(plane.astype(np.float32), mode="F")
    # PIL requires the box inside the image
    box = (max(0.0, box[0]), max(0.0, box[1]), min(float(im.width), box[2]), min(float(im.height), box[3]))
    return np.asarray(im.resize((out_w, out_h), resample, box=box), dtype=np.float32)


def _kernel(sigma):
    r = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    return (k / k.sum()).astype(np.float32), r


def _conv_sep(arr, sigma):
    k, r = _kernel(sigma)
    h, w = arr.shape
    pad = np.pad(arr, ((0, 0), (r, r)), mode="edge")
    out = np.zeros_like(arr)
    for i, kv in enumerate(k):
        out += kv * pad[:, i:i + w]
    pad = np.pad(out, ((r, r), (0, 0)), mode="edge")
    out2 = np.zeros_like(arr)
    for i, kv in enumerate(k):
        out2 += kv * pad[i:i + h, :]
    return out2


def _gauss(arr, sigma):
    """gaussian blur of a float32 2-D array: exact separable convolution for small sigma,
    shrink-blur-enlarge (bilinear) for large sigma (bloom)"""
    if sigma <= 0:
        return arr
    if sigma <= 4.0:
        return _conv_sep(arr, sigma)
    f = int(sigma // 2.5)
    h, w = arr.shape
    small = np.asarray(Image.fromarray(arr, mode="F").resize((w // f, h // f), Image.BOX), dtype=np.float32)
    small = _conv_sep(small, sigma / f)
    return np.asarray(Image.fromarray(small, mode="F").resize((w, h), Image.BILINEAR), dtype=np.float32)


_VIG_CACHE = {}


def _vignette(w, h, cx, cy, strength):
    key = (w, h, cx, cy, strength)
    if key not in _VIG_CACHE:
        xs = (np.arange(w, dtype=np.float32) / w - cx) * (w / h)   # aspect-corrected, units of frame height
        ys = (np.arange(h, dtype=np.float32) / h - cy)
        r2 = xs[None, :] ** 2 + ys[:, None] ** 2
        rmax2 = ((0.5 + abs(0.5 - cx)) * (w / h)) ** 2 + (0.5 + abs(0.5 - cy)) ** 2
        t = np.clip(r2 / rmax2, 0, 1)
        # smooth, starts late: 1 - strength * t^1.6
        _VIG_CACHE[key] = (1.0 - strength * t ** 1.6).astype(np.float32)
        if len(_VIG_CACHE) > 4:
            _VIG_CACHE.pop(next(iter(_VIG_CACHE)))
    return _VIG_CACHE[key]


def _scurve(x, c):
    """gentle S-curve around mid-grey 0.5 (c in 0..~0.4): blend identity with smoothstep"""
    if c <= 0:
        return x
    s = x * x * (3 - 2 * x)
    return x + c * (s - x)


def _shoulder(x, k):
    """soft roll-off above 0.75 so white shirts are not a flat 100 percent"""
    if k <= 0:
        return x
    t = 0.75
    over = np.maximum(x - t, 0.0)
    return x - k * over * over / (1 - t + 1e-6) * 1.0


# ----------------------------------------------------------------------------- core
def render_frame(Y, U, V, rect, out_w, out_h, p: Look, seed=0, chroma_shift=0.25):
    # 1. geometry: single resampling pass from the source
    y = _resample_plane(Y, rect, out_w, out_h, Image.LANCZOS)
    # chroma plane sits at half resolution; "left" siting -> +0.25 chroma px in x (-0.25 for a horizontally flipped clip)
    u = _resample_plane(U, rect, out_w, out_h, _PIL[p.chroma_resample], scale_div=2, shift_x=chroma_shift)
    v = _resample_plane(V, rect, out_w, out_h, _PIL[p.chroma_resample], scale_div=2, shift_x=chroma_shift)

    # 2. detail recovery on luma (cored unsharp)
    if p.sharpen > 0:
        blur = _gauss(y, p.sharpen_radius)
        d = y - blur
        core = p.sharpen_core
        d = np.sign(d) * np.maximum(np.abs(d) - core, 0.0) + np.clip(d, -core, core) * 0.35
        y = y + p.sharpen * d

    # 3. to RGB float 0..1 (display referred, BT.709 limited -> full)
    yn = (y - 16.0) / 219.0
    cb = (u - 128.0) / 224.0
    cr = (v - 128.0) / 224.0
    r = yn + 2 * (1 - _KR) * cr
    b = yn + 2 * (1 - _KB) * cb
    g = (yn - _KR * r - _KB * b) / _KG
    rgb = np.stack([r, g, b], axis=0)
    np.clip(rgb, -0.05, 1.08, out=rgb)

    # wall colour match (hard cuts between clips with a different wall tint): selective, multiplicative gain
    if p.wall_src is not None and p.wall_dst is not None:
        ws = np.asarray(p.wall_src, dtype=np.float32)[:, None, None]
        wd = np.asarray(p.wall_dst, dtype=np.float32)[:, None, None]
        dist = np.sqrt(((rgb - ws) ** 2).sum(axis=0)) * 255.0
        lo, hi = p.wall_tol
        m = np.clip((hi - dist) / (hi - lo), 0.0, 1.0)
        m = m * m * (3.0 - 2.0 * m)
        m = _gauss(m, 0.7)
        rgb = rgb * (1.0 + m[None] * (wd / np.maximum(ws, 1e-3) - 1.0))

    # saturation (about luma)
    if p.sat != 1.0:
        l = (_KR * rgb[0] + _KG * rgb[1] + _KB * rgb[2])
        rgb = l[None] + (rgb - l[None]) * p.sat

    # skin-protecting warm white balance
    if p.warm:
        mx = rgb.max(axis=0)
        mn = rgb.min(axis=0)
        sat = np.clip((mx - mn) / np.maximum(mx, 1e-3), 0, 1)
        w = p.warm * (1.0 - p.skin_protect * np.clip(sat / 0.45, 0, 1))
        rgb[0] *= 1.0 + w
        rgb[2] *= 1.0 - w * 1.1

    # tone: exposure, black lift, S-curve, shoulder
    if p.exposure != 1.0:
        rgb = rgb * p.exposure
    lum = np.clip(_KR * rgb[0] + _KG * rgb[1] + _KB * rgb[2], 0, 1.05)
    if p.contrast or p.shoulder:
        lum_t = _shoulder(_scurve(np.clip(lum, 0, 1), p.contrast), p.shoulder)
        ratio = np.where(lum > 1e-4, lum_t / np.maximum(lum, 1e-4), 1.0)
        # apply the curve as a gain on RGB so hue/saturation are preserved (chroma follows luma)
        rgb = rgb * np.minimum(ratio, 4.0)[None]
    if p.lift:
        rgb = p.lift + rgb * (1 - p.lift)
    if p.shadow_tint:
        lum2 = np.clip(_KR * rgb[0] + _KG * rgb[1] + _KB * rgb[2], 0, 1)
        sh = (1.0 - lum2) ** 3
        rgb[2] += p.shadow_tint * sh
        rgb[0] -= p.shadow_tint * 0.5 * sh

    # 4. optics
    if p.bloom > 0:
        lum3 = np.clip(_KR * rgb[0] + _KG * rgb[1] + _KB * rgb[2], 0, 1)
        hi = np.clip((lum3 - p.bloom_thresh) / (1.0 - p.bloom_thresh), 0, 1)
        glow = _gauss(hi * lum3, p.bloom_sigma)
        rgb = rgb + p.bloom * glow[None] * np.array([1.0, 0.97, 0.9], dtype=np.float32)[:, None, None]
    if p.vignette > 0:
        rgb = rgb * _vignette(out_w, out_h, p.vig_cx, p.vig_cy, p.vignette)[None]

    # 5. back to YCbCr (full float), grain
    np.clip(rgb, 0, 1, out=rgb)
    ly = _KR * rgb[0] + _KG * rgb[1] + _KB * rgb[2]
    cbn = (rgb[2] - ly) / (2 * (1 - _KB))
    crn = (rgb[0] - ly) / (2 * (1 - _KR))
    Yf = 16.0 + 219.0 * ly
    Uf = 128.0 + 224.0 * cbn
    Vf = 128.0 + 224.0 * crn
    if p.grain > 0:
        rng = np.random.default_rng(seed)
        n = rng.standard_normal((out_h, out_w), dtype=np.float32)
        if p.grain_soft > 0:
            n = _gauss(n, p.grain_soft)
            n /= max(float(n.std()), 1e-6)
        amp = 0.30 + 0.70 * np.clip(4.0 * ly * (1.0 - ly), 0, 1)  # mid-tone weighted
        Yf = Yf + p.grain * amp * n
        if p.grain_chroma > 0:
            nc = rng.standard_normal((2, out_h, out_w), dtype=np.float32)
            nc = np.stack([_gauss(nc[0], 1.4), _gauss(nc[1], 1.4)])
            nc /= max(float(nc.std()), 1e-6)
            Uf = Uf + p.grain_chroma * nc[0]
            Vf = Vf + p.grain_chroma * nc[1]

    # 6. quantise, 4:2:0 downsample (left siting: [1 2 1]/4 horizontally on even columns, mean of 2 rows)
    Y8 = np.clip(np.rint(Yf), 16, 235).astype(np.uint8)
    return Y8, _down420(Uf), _down420(Vf)


def _down420(c):
    h, w = c.shape
    # horizontal [1 2 1]/4 at even columns
    pad = np.pad(c, ((0, 0), (1, 1)), mode="edge")
    hz = 0.25 * pad[:, 0:w:2] + 0.5 * pad[:, 1:w + 1:2] + 0.25 * pad[:, 2:w + 2:2]
    vt = 0.5 * (hz[0:h:2] + hz[1:h:2])
    return np.clip(np.rint(vt), 16, 240).astype(np.uint8)


def source_rgb(Y, U, V):
    """source planes (Y h x w, U/V h/2 x w/2, uint8, BT.709 limited) -> float RGB 0..1 at luma resolution (for measuring the wall)"""
    h, w = Y.shape
    u = np.asarray(Image.fromarray(U.astype(np.float32), mode="F").resize((w, h), Image.BILINEAR), dtype=np.float32)
    v = np.asarray(Image.fromarray(V.astype(np.float32), mode="F").resize((w, h), Image.BILINEAR), dtype=np.float32)
    yn = (Y.astype(np.float32) - 16.0) / 219.0
    cb = (u - 128.0) / 224.0
    cr = (v - 128.0) / 224.0
    r = yn + 2 * (1 - _KR) * cr
    b = yn + 2 * (1 - _KB) * cb
    g = (yn - _KR * r - _KB * b) / _KG
    return np.clip(np.stack([r, g, b], axis=0), 0.0, 1.0)


def _box(a, r):
    """(2r+1) x (2r+1) box mean of a float32 2-D array (edge padded), via cumulative sums"""
    h, w = a.shape
    p = np.pad(a.astype(np.float64), r, mode="edge")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    out = (c[k:k + h, k:k + w] - c[0:h, k:k + w] - c[k:k + h, 0:w] + c[0:h, 0:w]) / (k * k)
    return out.astype(np.float32)


def measure_wall(planes, top_frac=0.45):
    """median colour (RGB 0..1) of the flat, dark wall pixels in the top part of the frame, over a few (Y,U,V) frames.
    Flat = local luma std < 2 code values in a 9 x 9 box; dark = luma 25..130 (excludes lit shelf edges, shirt, skin)."""
    px = []
    for Y, U, V in planes:
        h, w = Y.shape
        rgb = source_rgb(Y, U, V)
        g = Y.astype(np.float32)
        m = _box(g, 4)
        m2 = _box(g * g, 4)
        sd = np.sqrt(np.maximum(m2 - m * m, 0))
        flat = (sd < 2.0) & (g > 25) & (g < 130)
        flat[int(top_frac * h):] = False
        px.append(rgb[:, flat].T)
    px = np.concatenate(px, axis=0)
    return tuple(float(x) for x in np.median(px, axis=0)), int(len(px))


def to_rgb8(Y8, U8, V8):
    """yuv420p planes -> RGB uint8 (for review PNGs only; BT.709 limited)"""
    h, w = Y8.shape
    u = np.asarray(Image.fromarray(U8).resize((w, h), Image.BICUBIC), dtype=np.float32)
    v = np.asarray(Image.fromarray(V8).resize((w, h), Image.BICUBIC), dtype=np.float32)
    yn = (Y8.astype(np.float32) - 16) / 219.0
    cb = (u - 128) / 224.0
    cr = (v - 128) / 224.0
    r = yn + 2 * (1 - _KR) * cr
    b = yn + 2 * (1 - _KB) * cb
    g = (yn - _KR * r - _KB * b) / _KG
    return np.clip(np.rint(np.stack([r, g, b], axis=-1) * 255), 0, 255).astype(np.uint8)
