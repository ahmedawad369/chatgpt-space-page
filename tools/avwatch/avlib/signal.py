"""Signal-level measurements (no ML): band energies, HF-noise runs, stop bursts, closures, word-window refinement,
and the spectrogram PNG renderer.  Ported from scout/signal_proto.py.

Nothing here hears anything.  It measures energy in frequency bands over time and draws pictures of it.
"""
import numpy as np

SR = 22050            # analysis rate (Nyquist 11 kHz covers every frication cue we use)
HOP = 44              # 2.0 ms frame step
WIN = 256             # 11.6 ms Hann window (wideband: good for bursts)

# Defaults; calibration.json["thresholds"]["signal"] overrides them (see avlib/calibrate.py).
TH = dict(
    noise_hf_ratio=0.45,      # frame is "HF-noise dominated" if E(2.5-8k)/E(total) >= this
    noise_merge_ms=6,
    noise_min_ms=8,
    fric_min_ms=14,           # a run this long = frication, not just a burst release (TTS affricates: 16-26 ms)
    fric_peak_hf=0.60,
    velar_cen_max=4000,       # burst centroid <= this and post-burst HF ratio < velar_post_hf -> velar-like
    velar_post_hf=0.35,
    fric_voiced_lf_hf=-10.0,  # voiced frication keeps a voice bar under the noise (s sh f t-release are <= -13 dB)
    cen_lo=2200, cen_hi=5500, # centroid window of post-alveolar frication
    burst_rise_db=18,
    burst_pre_db=20,
)


def set_thresholds(d):
    if d:
        TH.update({k: v for k, v in d.items() if k in TH})


def _librosa():
    import librosa
    return librosa


def load_audio_22k(path):
    from .common import decode_audio
    return decode_audio(path, sr=SR)


def fr_axis():
    return _librosa().fft_frequencies(sr=SR, n_fft=WIN)


# ----------------------------------------------------------------------------- frame tracks
def tracks(y, sr=SR):
    librosa = _librosa()
    FR = fr_axis()
    S = np.abs(librosa.stft(y, n_fft=WIN, hop_length=HOP, window="hann", center=True)) ** 2

    def band(lo, hi):
        m = (FR >= lo) & (FR < hi)
        return S[m].sum(0) + 1e-12
    db = lambda x: 10 * np.log10(x)
    E_tot, E_lf, E_mf, E_hf = band(60, sr / 2 - 1), band(60, 800), band(800, 2500), band(2500, 8000)
    E_mh = band(800, 8000)
    t = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=HOP)
    # normalised autocorrelation peak (25 ms window): voicing / periodicity
    w = int(0.025 * sr)
    lo, hi = int(0.0025 * sr), int(0.012 * sr)
    yp = np.pad(y, (w // 2, w // 2))
    per = np.zeros(S.shape[1])
    # vectorised FFT autocorrelation, in chunks of frames (bounded memory)
    n = S.shape[1]
    nfft = 1 << int(np.ceil(np.log2(2 * w)))
    CH = 1500
    for c0 in range(0, n, CH):
        c1 = min(n, c0 + CH)
        idx = np.minimum(np.arange(c0, c1)[:, None] * HOP + np.arange(w)[None, :], len(yp) - 1)
        X = yp[idx]
        X = X - X.mean(axis=1, keepdims=True)
        F = np.fft.rfft(X, nfft, axis=1)
        ac = np.fft.irfft(F * np.conj(F), nfft, axis=1)[:, :w]
        e0 = ac[:, 0]
        valid = e0 > 1e-9
        pc = np.zeros(c1 - c0)
        pc[valid] = ac[valid, lo:hi].max(axis=1) / (e0[valid] + 1e-12)
        per[c0:c1] = pc
    return dict(t=t, S=S, FR=FR, E_mh=db(E_mh), E_tot=db(E_tot), E_lf=db(E_lf), E_mf=db(E_mf), E_hf=db(E_hf),
                hf_ratio=E_hf / E_tot, per=per)


def _spec_stats(T, i0, i1, f_lo=1500, f_hi=10000):
    FR = T["FR"]
    P = T["S"][:, i0:i1 + 1].mean(1)
    m = (FR >= f_lo) & (FR <= f_hi)
    f, p = FR[m], P[m] + 1e-15
    cen = float((f * p).sum() / p.sum())
    spr = float(np.sqrt(((f - cen) ** 2 * p).sum() / p.sum()))
    flat = float(np.exp(np.mean(np.log(p))) / p.mean())
    return cen, spr, flat


def refine_window(T, t0, t1, min_gap_ms=150):
    """ASR word spans often include the preceding pause and the previous word's tail. Trim to the speech after the last
    >=150 ms silence in the span (keeping >=120 ms of speech) and to the speech before the next such gap."""
    t = T["t"]
    step = (t[1] - t[0]) * 1000
    sil = T["E_tot"] < (T["E_tot"].max() - 50)
    i0, i1 = int(np.searchsorted(t, t0)), min(int(np.searchsorted(t, t1)), len(t) - 1)
    gaps_, a = [], None
    for i in range(i0, i1 + 1):
        if sil[i] and a is None:
            a = i
        if (not sil[i] or i == i1) and a is not None:
            if (i - a) * step >= min_gap_ms:
                gaps_.append((t[a], t[i]))
            a = None
    n0, n1 = t0, t1
    for ga, gb in gaps_:
        if gb <= t1 - 0.12:
            n0 = max(n0, gb - 0.01)
    for ga, gb in gaps_:
        if ga >= n0 + 0.12:
            n1 = min(n1, ga + 0.01)
            break
    return float(n0), float(n1)


# ----------------------------------------------------------------------------- events
def noise_runs(T, t0, t1):
    """HF-noise-dominated stretches inside [t0,t1] (fricatives, affricate frication, burst releases)."""
    t = T["t"]
    step = (t[1] - t[0]) * 1000
    gate = T["E_tot"] > (T["E_tot"].max() - 55)
    flag = (T["hf_ratio"] >= TH["noise_hf_ratio"]) & gate
    idx = np.where((t >= t0) & (t <= t1))[0]
    runs, cur = [], None
    gap = int(TH["noise_merge_ms"] / step)
    for i in idx:
        if flag[i]:
            if cur and i - cur[1] <= gap + 1:
                cur[1] = i
            else:
                if cur:
                    runs.append(cur)
                cur = [i, i]
    if cur:
        runs.append(cur)
    out = []
    for a, b in runs:
        dur = (b - a + 1) * step
        if dur < TH["noise_min_ms"]:
            continue
        cen, spr, flat = _spec_stats(T, a, b)
        pre = T["E_tot"][max(0, a - int(40 / step)):a + 1]
        rise = float(T["E_hf"][min(len(t) - 1, a + int(6 / step))] - T["E_hf"][max(0, a - int(6 / step))])
        out.append(dict(t_start=round(float(t[a]), 3), t_end=round(float(t[b]), 3), dur_ms=round(dur, 1),
                        peak_hf=round(float(T["hf_ratio"][a:b + 1].max()), 2),
                        mean_hf=round(float(T["hf_ratio"][a:b + 1].mean()), 2),
                        centroid_hz=round(cen), spread_hz=round(spr), flatness=round(flat, 3),
                        mean_periodicity=round(float(T["per"][a:b + 1].mean()), 2),
                        lf_minus_hf_db=round(float((T["E_lf"][a:b + 1] - T["E_hf"][a:b + 1]).mean()), 1),
                        onset_rise_db_6ms=round(rise, 1),
                        closure_dip_db=round(float(T["E_tot"][a:b + 1].max() - pre.min()), 1)))
    return out


def bursts(T, t0, t1):
    """Stop releases: abrupt rise of 0.8-8 kHz energy out of a closure (>=18 dB in 6 ms or >=26 dB in 20 ms)."""
    t = T["t"]
    step = (t[1] - t[0]) * 1000
    E = T["E_mh"]
    n = len(E)
    k1, k2 = max(1, int(6 / step)), max(2, int(20 / step))
    d1 = np.full(n, -99.0)
    d1[k1:] = E[k1:] - E[:-k1]
    d2 = np.full(n, -99.0)
    d2[k2:] = E[k2:] - E[:-k2]
    cand = [i for i in range(n) if t0 <= t[i] <= t1 and (d1[i] >= TH["burst_rise_db"] or d2[i] >= 26)]
    out, last = [], -10 ** 9
    for i in cand:
        if i - last < int(30 / step):
            continue
        a = max(0, i - int(25 / step))
        foot = a + int(np.argmin(E[a:i + 1]))
        pre_min = E[foot]
        post_pk = E[foot:foot + int(60 / step)].max()
        if post_pk - pre_min < TH["burst_pre_db"]:
            continue
        half = pre_min + (post_pk - pre_min) / 2
        j = foot
        while j < n - 1 and E[j] < half:
            j += 1
        b0, b1 = j, min(n - 1, j + int(10 / step))
        cen, spr, flat = _spec_stats(T, b0, b1, 700, 10000)
        post_hf = float(T["hf_ratio"][b0:b0 + int(40 / step)].max())
        place = "velar_like" if (cen <= TH["velar_cen_max"] and post_hf < TH["velar_post_hf"]) else \
                ("alveolar/palatal-like" if post_hf >= 0.45 else "ambiguous")
        voicebar = float(T["per"][max(0, foot - int(30 / step)):foot + 1].mean())
        out.append(dict(t=round(float(t[j]), 3), closure_depth_db=round(float(post_pk - pre_min), 1),
                        burst_centroid_hz=round(cen), burst_flatness=round(flat, 3), post_hf_peak=round(post_hf, 2),
                        closure_periodicity=round(voicebar, 2), place=place))
        last = i
    return out


def dips(T, t0, t1, key="E_mh", min_depth=20.0):
    """Closure-like dips flanked (within 70 ms) by louder stretches: shows a stop closure even when the release is soft."""
    t = T["t"]
    step = (t[1] - t[0]) * 1000
    i0, i1 = np.searchsorted(t, t0), np.searchsorted(t, t1)
    e = T[key][i0:i1 + 1]
    if len(e) < 20:
        return []
    out, w = [], int(70 / step)
    for j in range(3, len(e) - 3):
        if e[j] <= e[j - 1] and e[j] < e[j + 1]:
            l, r = e[max(0, j - w):j].max(), e[j + 1:j + 1 + w].max()
            depth = min(l, r) - e[j]
            if depth >= min_depth:
                gi = i0 + j
                hf_after = float(T["hf_ratio"][gi:gi + int(60 / step)].max())
                out.append(dict(t=round(float(t[gi]), 3), depth_db=round(float(depth), 1), hf_ratio_after=round(hf_after, 2)))
    return out


def closures(T, t0, t1, min_depth=15.0):
    """Stop-closure descriptors (EXPLORATORY, not validated; used only to print numbers next to a ق picture)."""
    t = T["t"]
    step = (t[1] - t[0]) * 1000
    i0, i1 = int(np.searchsorted(t, t0)), min(int(np.searchsorted(t, t1)), len(t) - 1)
    e = T["E_mh"]
    lf = T["E_lf"]
    per = T["per"]
    hf = T["hf_ratio"]
    k = max(1, int(6 / step))
    sm = np.convolve(e, np.ones(k) / k, "same")
    w = int(70 / step)
    out = []
    for j in range(i0 + 3, i1 - 3):
        if not (sm[j] <= sm[j - 1] and sm[j] < sm[j + 1]):
            continue
        l, r = sm[max(0, j - w):j].max(), sm[j + 1:j + 1 + w].max()
        depth = min(l, r) - sm[j]
        if depth < min_depth:
            continue
        thr = min(l, r) - 12.0
        a = j
        while a > 0 and sm[a] < thr:
            a -= 1
        b = j
        while b < len(sm) - 1 and sm[b] < thr:
            b += 1
        pre = slice(max(0, a - int(40 / step)), max(1, a))
        vb = float(lf[a:b + 1].mean() - lf[pre].mean())
        pm = slice(max(0, a - int(40 / step)), b + int(40 / step) + 1)
        out.append(dict(t=round(float(t[j]), 3), depth_db=round(float(depth), 1), dur_ms=round(float((b - a) * step), 1),
                        voice_bar_db=round(vb, 1), per_in=round(float(per[a:b + 1].mean()), 2),
                        per_min_pm40=round(float(per[pm].min()), 2),
                        rise_db=round(float(sm[j:j + int(25 / step) + 1].max() - sm[j]), 1),
                        hf_after=round(float(hf[b:b + int(40 / step) + 1].max()), 2)))
    out.sort(key=lambda d: d["t"])
    merged = []
    for d in out:
        if merged and d["t"] - merged[-1]["t"] < 0.06:
            if d["depth_db"] > merged[-1]["depth_db"]:
                merged[-1] = d
        else:
            merged.append(d)
    return merged


# ----------------------------------------------------------------------------- jeem signal verdict
STRONG_FRIC = set("سصزشثظذ")      # letters that legitimately produce strong HF noise
WEAK_FRIC = set("فخغحه")


def jeem_signal(runs, bs, word, dp=()):
    """Turn events into a hedged signal-level reading for a ج word. Never claims to hear."""
    from .common import norm_ar
    w = norm_ar(word).replace("ة", "")
    n_strong = sum(1 for c in w if c in STRONG_FRIC)
    n_weak = sum(1 for c in w if c in WEAK_FRIC)
    fr = [r for r in runs if r["dur_ms"] >= TH["fric_min_ms"] and r["peak_hf"] >= TH["fric_peak_hf"]
          and TH["cen_lo"] <= r["centroid_hz"] <= TH["cen_hi"] and r["lf_minus_hf_db"] >= TH["fric_voiced_lf_hf"]]
    velar = [b for b in bs if b["place"] == "velar_like"]
    excess = len(fr) - n_strong
    if excess >= 1:
        v = "FRICATION_PRESENT" if n_weak == 0 else "FRICATION_PRESENT?"
        msg = (f"{len(fr)} voiced post-alveolar-like HF-noise run(s) (word has {n_strong} strong-fricative letters, {n_weak} weak), "
               f"longest {max(r['dur_ms'] for r in fr):.0f} ms, centroid ~{fr[0]['centroid_hz']} Hz")
    elif velar:
        v = "VELAR_STOP"
        msg = (f"velar-like burst at {velar[0]['t']:.2f}s (centroid {velar[0]['burst_centroid_hz']} Hz, "
               f"post-burst HF {velar[0]['post_hf_peak']}), no unexplained frication")
    elif bs:
        v = "STOP_NONVELAR_OR_AMBIGUOUS"
        msg = f"{len(bs)} burst(s), none velar-like; {len(fr)} frication run(s)"
    elif [d for d in dp if d["hf_ratio_after"] < 0.25]:
        d0 = [d for d in dp if d["hf_ratio_after"] < 0.25][0]
        v = "SOFT_STOP_NO_FRICATION"
        msg = f"closure-like dip {d0['depth_db']} dB at {d0['t']:.2f}s with smooth release (HF ratio after {d0['hf_ratio_after']}); no unexplained frication"
    else:
        v = "UNDETERMINED"
        msg = "no burst and no unexplained frication found (soft voiced stop? bad word window?)"
    return dict(verdict=v, n_fric_runs=len(fr), n_strong_fric_letters=n_strong, note=msg)


# ----------------------------------------------------------------------------- rendering
def render_word_png(y, T, t0, t1, out, title="", marks=None, phones=None, word_span=None, sr=SR, size=(9.0, 5.0), dpi=100):
    """~900x500 PNG: linear-frequency wideband spectrogram 0-8 kHz (phone labels on top) + HF/total ratio and periodicity.
    marks: [(time, colour)]; phones: [{tok,t0,t1}]; word_span: (a,b) shaded."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Noto Sans Arabic", "DejaVu Sans"]
    librosa = _librosa()
    t0 = max(0.0, t0)
    t1 = min(len(y) / sr, t1)
    if t1 - t0 < 0.05:
        t1 = min(len(y) / sr, t0 + 0.05)
    seg = y[int(t0 * sr):int(t1 * sr)]
    S = np.abs(librosa.stft(seg, n_fft=WIN, hop_length=22, window="hann"))
    D = librosa.amplitude_to_db(S, ref=np.max(S) + 1e-12, top_db=60)
    fig, ax = plt.subplots(2, 1, figsize=size, sharex=True, gridspec_kw={"height_ratios": [3.2, 1.1]})
    ax[0].imshow(D, origin="lower", aspect="auto", extent=[t0, t1, 0, sr / 2000], cmap="magma")
    ax[0].set_ylim(0, 8)
    ax[0].set_ylabel("kHz", fontsize=8)
    ax[0].set_title(title, fontsize=9)
    if word_span:
        for a in ax:
            a.axvspan(word_span[0], word_span[1], color="yellow", alpha=0.07)
    for k in (phones or []):
        c = (k["t0"] + k["t1"]) / 2
        if t0 <= c <= t1:
            hi = k["tok"] in ("dʒ", "ɡ", "ʒ", "tʃ", "q", "ʔ", "θ", "ð")
            ax[0].axvline(k["t0"], color="lime" if hi else "cyan", lw=1.2 if hi else 0.5, alpha=0.7)
            ax[0].text(c, 7.85, k["tok"], color="lime" if hi else "white", fontsize=11 if hi else 8,
                       ha="center", va="top", fontfamily="DejaVu Sans")
    m = (T["t"] >= t0) & (T["t"] <= t1)
    tt = T["t"][m]
    ax[1].plot(tt, T["hf_ratio"][m], "r", lw=1, label="HF/total (2.5-8 kHz)")
    ax[1].plot(tt, T["per"][m], "k", lw=0.8, label="periodicity (voicing)")
    ax[1].set_ylim(0, 1)
    ax[1].legend(fontsize=6, loc="upper right")
    ax[1].set_xlabel("seconds (file time)", fontsize=8)
    step = 0.05 if (t1 - t0) <= 1.2 else 0.1
    for a in ax:
        a.set_xlim(t0, t1)
        a.set_xticks(np.arange(np.ceil(t0 / step) * step, t1, step))
        a.grid(axis="x", alpha=0.25)
        a.tick_params(labelsize=6)
        for mk in (marks or []):
            if t0 <= mk[0] <= t1:
                a.axvline(mk[0], color=mk[1], lw=1, alpha=0.8, ls="--")
    plt.tight_layout()
    plt.savefig(out, dpi=dpi)
    plt.close(fig)
