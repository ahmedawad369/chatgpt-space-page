"""Rule engine: rules/egyptian_rules.json -> per-word checks with a verdict (ok / suspect / unknown) and the numbers behind it.

Every check returns:
  dict(rule, check, word, asr_word, line, t0, t1, verdict, summary, evidence{...}, notes[...])
The PNG path is added by listen.py.
"""
import re

import numpy as np

from . import signal as sg
from .common import RULES_FILE, UserError, load_json, norm_ar, norm_ar_ta, mmss
from .phones import phones_in, phone_string

DEFAULT_TH = dict(
    phone=dict(g_min=0.50, g_over_dzh=2.0, dzh_min=0.50, dzh_over_g=2.0, weak_margin=0.70,
               q_stop_min=0.50, interdental_min=0.50, pad_s=0.06),
    deep=dict(glottal_min=0.50, uvular_min=0.50),
)


def load_rules(path=RULES_FILE):
    d = load_json(path)
    if not d or "rules" not in d:
        raise UserError(f"rules file {path} is missing or has no 'rules' list")
    return d


def rules_for_word(rules, word):
    """rules (dicts) that fire on this word"""
    n = norm_ar(word)
    nt = norm_ar_ta(word)
    out = []
    for r in rules["rules"]:
        skip = {norm_ar(s) for s in r.get("skip_words", [])}
        if n in skip:
            continue
        if any(norm_ar(w) == n or norm_ar_ta(w) == nt for w in r.get("words", [])):
            out.append(r)
            continue
        if any(l in n for l in r.get("letters", [])) and r.get("check") != "homograph":
            out.append(r)
    # a homograph rule supersedes the plain qaf rule for the same word
    if any(r["check"] == "homograph" for r in out):
        out = [r for r in out if r["check"] != "qaf"]
    return out


class Ctx:
    """everything a check needs about one audio file"""
    def __init__(self, y22, T, pm, lp, toks, th, deep=None):
        self.y22, self.T, self.pm, self.lp, self.toks = y22, T, pm, lp, toks
        self.th = th
        self.deep = deep            # dict(lp, toks, fs) from GlottalModel or None
        self.asr = None             # ASR words (set by listen) for neighbour attribution


def _base(rule, target, a, b):
    d = dict(rule=rule["id"], check=rule["check"], word=target["word"], line=target.get("line"), idx=target.get("idx"),
             asr_word=target.get("asr_word"), t0=round(a, 3), t1=round(b, 3), time=mmss(a))
    if target.get("located_by"):
        d["located_by"] = target["located_by"]
    if target.get("window_trim"):
        d["window_trim"] = target["window_trim"]
    return d


def _unaligned(rule, target):
    d = dict(rule=rule["id"], check=rule["check"], word=target["word"], line=target.get("line"), idx=target.get("idx"),
             asr_word=None, t0=None, t1=None, time="?", verdict="unknown",
             summary="expected word was not found in the transcript (not spoken, garbled, or Whisper heard something else); nothing to measure",
             evidence={}, notes=[])
    return d


# --------------------------------------------------------------------------- ج
def check_jeem(ctx, rule, target):
    a, b = target["t0"], target["t1"]
    pad = ctx.th["phone"]["pad_s"]
    th = ctx.th["phone"]
    pm, lp = ctx.pm, ctx.lp
    ev = dict(P_g=round(pm.max_post(lp, "ɡ", a - pad, b + pad), 3), P_dzh=round(pm.max_post(lp, "dʒ", a - pad, b + pad), 3),
              P_zh=round(pm.max_post(lp, "ʒ", a - pad, b + pad), 3),
              P_uvfric=round(max(pm.max_post(lp, t_, a - pad, b + pad) for t_ in ("ʁ", "ɣ", "χ", "x")), 3),
              phones=phone_string(phones_in(ctx.toks, a - pad, b + pad)), window_s=[round(a - pad, 3), round(b + pad, 3)])
    g, d = ev["P_g"], ev["P_dzh"]
    if g > th["g_min"] and g > th["g_over_dzh"] * d:
        pv = "g"
    elif d > th["dzh_min"] and d > th["dzh_over_g"] * g:
        pv = "dzh"
    else:
        pv = "unclear"
    ev["phone_reading"] = {"g": "[g]", "dzh": "[dʒ]", "unclear": "unclear"}[pv]
    # signal second opinion
    t0, t1 = sg.refine_window(ctx.T, max(0, a - 0.04), b + 0.04)
    runs, bs = sg.noise_runs(ctx.T, t0, t1), sg.bursts(ctx.T, t0, t1)
    sig = sg.jeem_signal(runs, bs, target["word"], sg.dips(ctx.T, t0, t1))
    ev["signal"] = dict(verdict=sig["verdict"], note=sig["note"], window_s=[round(t0, 3), round(t1, 3)],
                        runs=runs[:4], bursts=bs[:4])
    ev["_marks"] = [(r["t_start"], "cyan") for r in runs] + [(x["t"], "lime") for x in bs]
    fric = sig["verdict"] == "FRICATION_PRESENT"
    stop = sig["verdict"] in ("VELAR_STOP", "SOFT_STOP_NO_FRICATION")
    notes = []
    gcue = _asr_cue_jeem(target)
    if gcue:
        ev["asr_cue"] = gcue
    res = _base(rule, target, a, b)
    if pv == "dzh":
        verdict = "suspect"
        agree = "the signal check agrees (voiced post-alveolar frication)" if fric else \
                ("the signal check sees a stop here (disagrees)" if stop else "the signal check is inconclusive")
        summary = f"[dʒ]-like ج: P(dʒ)={d:.2f} vs P(ɡ)={g:.2f}; {agree}"
    elif pv == "g":
        if fric:
            verdict = "unknown"
            summary = f"phone model reads [g] (P(ɡ)={g:.2f}, P(dʒ)={d:.2f}) but the signal check sees voiced post-alveolar frication: methods disagree, look at the PNG"
        else:
            verdict = "ok"
            summary = f"[g]-like ج: P(ɡ)={g:.2f} vs P(dʒ)={d:.2f}; signal: {sig['verdict'].lower()}"
            if g < th["weak_margin"]:
                notes.append(f"weak margin: P(ɡ)={g:.2f} is under {th['weak_margin']} (word near the start of the audio or short); check the PNG")
    else:
        if fric and not sig["verdict"].endswith("?"):
            verdict = "suspect"
            summary = f"phone model unclear (P(ɡ)={g:.2f}, P(dʒ)={d:.2f}); the signal check sees voiced post-alveolar frication: possible [dʒ]/[ʒ]"
        elif max(g, d, ev["P_zh"], ev["P_uvfric"]) < 0.05:
            verdict = "unknown"
            ev["triage"] = "jeem_absent"
            summary = (f"NO ج-like sound read at all: ɡ, dʒ, ʒ and uvular/velar fricatives are all under 0.05 (P(ɡ)={g:.3f}, P(dʒ)={d:.3f}); "
                       f"the ج may be swallowed/dropped, or the word window is wrong. Signal: {sig['verdict'].lower()}. Look at the PNG")
        else:
            verdict = "unknown"
            if ev["P_uvfric"] >= 0.2 or ev["P_zh"] >= 0.2:
                ev["triage"] = "jeem_other_sound"
            summary = f"phone model unclear (P(ɡ)={g:.2f}, P(dʒ)={d:.2f}, P(ʒ)={ev['P_zh']:.2f}, P(uvular/velar fricative ʁ ɣ χ x)={ev['P_uvfric']:.2f}); signal: {sig['verdict'].lower()}. Look at the PNG"
    if target.get("located_by"):
        notes.append("the word was located by position, not matched in the transcript: confirm in the PNG that this window really holds the ج")
    res.update(verdict=verdict, summary=summary, evidence=ev, notes=notes)
    return res


def _asr_cue_jeem(target):
    """Whisper writes a [g]-realised ج as ق/غ/ك and a [dʒ] ج as ج (weak, free hint; unmeasured reliability)."""
    aw, w = target.get("asr_word"), target["word"]
    if not aw:
        return None
    na, nw = norm_ar_ta(aw), norm_ar_ta(w)
    if na == nw:
        return f"Whisper wrote «{aw}» with ج kept (weak hint of a [dʒ]-like ج when the audio is meant to be [g])"
    if len(na) == len(nw):
        diff = [(x, y) for x, y in zip(nw, na) if x != y]
        if diff and all(x == "ج" and y in "قغك" for x, y in diff):
            return f"Whisper wrote «{aw}» (ق/غ/ك for ج) (weak hint of a [g]-like ج)"
    return None


# --------------------------------------------------------------------------- ق
def _velar_excess(ctx, word, a, b, target=None):
    """velar/uvular stop tokens read inside the word beyond those the spelling explains (ك, ج letters).
    Whisper's word edges are off by up to ~0.15 s, so a stop within 0.12 s of a word edge is attributed to the neighbouring ASR
    word when that word's spelling contains ك/ج/ق/غ (it can own the token)."""
    toks = phones_in(ctx.toks, a - 0.02, b + 0.02)
    thr = ctx.th["phone"]["q_stop_min"]
    stops = [t for t in toks if t["tok"] in ("q", "k", "ɡ", "ɢ") and t["peak"] >= thr]
    asr = getattr(ctx, "asr", None)
    j = (target or {}).get("asr_idx")
    if asr is not None and j is not None:
        own = lambda k: 0 <= k < len(asr) and any(c in norm_ar(asr[k][2]) for c in "كجقغ")
        keep = []
        for t in stops:
            c = (t["t0"] + t["t1"]) / 2
            if c - a < 0.12 and own(j - 1):
                continue
            if b - c < 0.12 and own(j + 1):
                continue
            keep.append(t)
        stops = keep
    n = norm_ar(word)
    allowed = sum(1 for c in n if c in "كج")
    return stops, max(0, len(stops) - allowed), toks


def _deep_window(ctx, a, b):
    if not ctx.deep:
        return None
    toks = [t for t in ctx.deep["toks"] if a - 0.03 <= (t["t0"] + t["t1"]) / 2 <= b + 0.03]
    glot = [t for t in toks if t["tok"] in ("<", "<<") and t["peak"] >= ctx.th["deep"]["glottal_min"]]
    uvu = [t for t in toks if t["tok"] in ("q", "qq") and t["peak"] >= ctx.th["deep"]["uvular_min"]]
    return dict(tokens=" ".join(f"{t['tok']}({t['peak']:.2f})" for t in toks), glottal=[(t["t0"], t["peak"]) for t in glot],
                uvular=[(t["t0"], t["peak"]) for t in uvu], _glot=len(glot), _uvu=len(uvu))


def check_qaf(ctx, rule, target):
    a, b = target["t0"], target["t1"]
    stops, excess, toks = _velar_excess(ctx, target["word"], a, b, target)
    cl = sg.closures(ctx.T, a, b + 0.03)
    ev = dict(phones=phone_string(toks), velar_uvular_tokens=[f"{t['tok']}@{t['t0']:.2f}({t['peak']:.2f})" for t in stops],
              P_q=round(ctx.pm.max_post(ctx.lp, "q", a - 0.02, b + 0.02), 3), P_glottal_espeak=round(ctx.pm.max_post(ctx.lp, "ʔ", a, b), 3),
              closures=cl[:3])
    ev["P_uvfric"] = round(max(ctx.pm.max_post(ctx.lp, t_, a - 0.02, b + 0.02) for t_ in ("ʁ", "ɣ", "χ", "x")), 3)
    deep = _deep_window(ctx, a, b)
    if deep:
        ev["deep"] = {k: v for k, v in deep.items() if not k.startswith("_")}
    res = _base(rule, target, a, b)
    notes = ["no model here can confirm a glottal stop from the espeak phone set (P(ʔ) stays under 0.02); the PNG is the evidence to look at"]
    if 0.3 <= ev["P_uvfric"] and not stops:
        notes.append(f"a velar/uvular fricative (x/χ/ɣ/ʁ) was read in the word with P={ev['P_uvfric']:.2f}, below the stop threshold: possibly a [x]-like ق; look at the PNG")
        ev["triage"] = "qaf_fricative"
    if target.get("located_by"):
        notes.append("the word was located by position, not matched in the transcript: confirm in the PNG")
    if excess >= 1:
        verdict = "suspect"
        summary = f"velar/uvular stop read inside the word ({', '.join(ev['velar_uvular_tokens'])}); colloquial ق is expected to be [ʔ]"
    elif deep and deep["_uvu"] and not deep["_glot"]:
        verdict = "suspect"
        summary = f"glottal-model read a uvular [q] at the ق ({deep['uvular'][0][1]:.2f}) and no ʔ"
    elif deep and deep["_glot"] and not deep["_uvu"]:
        verdict = "ok"
        summary = f"glottal-model emitted a ʔ token at the word (P={deep['glottal'][0][1]:.2f}) and no [q]; espeak model read no velar/uvular stop"
        notes = []
    else:
        verdict = "unknown"
        summary = "no velar/uvular stop read (consistent with [ʔ] or a dropped stop; cannot tell which)"
        if deep:
            summary += "; glottal-model: no ʔ token above threshold"
    res.update(verdict=verdict, summary=summary, evidence=ev, notes=notes)
    return res


def check_homograph(ctx, rule, target):
    """«تسوقش» = /ma tisuːʔʃ/ 'don't drive': the ق must be there."""
    a, b = target["t0"], target["t1"]
    aw = target.get("asr_word") or ""
    word_q = "ق" in norm_ar(target["word"])
    asr_has_q = "ق" in norm_ar(aw)
    asr_alt = bool(re.search(r"[غكج]", norm_ar(aw))) and not asr_has_q
    stops, excess, toks = _velar_excess(ctx, target["word"], a, b, target)
    cl = sg.closures(ctx.T, a, b + 0.03)
    ph = phone_string(toks)
    ev = dict(asr_spelling=aw, asr_keeps_qaf=asr_has_q, phones=ph, velar_uvular_tokens=[f"{t['tok']}@{t['t0']:.2f}({t['peak']:.2f})" for t in stops],
              ends_with_sh=bool(toks and any(t["tok"] == "ʃ" for t in toks[-2:])), word_dur_s=round(b - a, 2), closures=cl[:3])
    deep = _deep_window(ctx, a, b)
    if deep:
        ev["deep"] = {k: v for k, v in deep.items() if not k.startswith("_")}
    res = _base(rule, target, a, b)
    notes = ["expected /ma tisuːʔʃ/ 'don't drive': ق as a glottal stop, then ʃ; the PNG should show the closure between the long vowel and the ʃ"]
    dropped = word_q and (not asr_has_q) and (not asr_alt)
    if deep and deep["_uvu"] and not deep["_glot"]:
        verdict, summary = "suspect", f"glottal-model read a uvular [q] at the ق and no ʔ"
    elif excess >= 1:
        verdict, summary = "suspect", f"velar/uvular stop read at the ق ({', '.join(ev['velar_uvular_tokens'])})"
    elif dropped:
        verdict, summary = "suspect", f"ASR cue only: Whisper wrote «{aw}» without the ق (a dropped ق turns «ما تسوقش» into «ما تسوش»); confirm in the PNG"
    elif deep and deep["_glot"] and asr_has_q:
        verdict, summary = "ok", f"ASR kept the ق («{aw}») and the glottal-model emitted ʔ (P={deep['glottal'][0][1]:.2f})"
        notes = []
    else:
        verdict = "unknown"
        summary = (f"ASR kept the ق («{aw}»), no velar/uvular stop read; [ʔ] itself cannot be confirmed" if asr_has_q else
                   f"ASR wrote «{aw}» (ق as ك/غ/ج?); [ʔ] cannot be confirmed")
    res.update(verdict=verdict, summary=summary, evidence=ev, notes=notes)
    return res


def check_interdental(ctx, rule, target):
    a, b = target["t0"], target["t1"]
    pad = ctx.th["phone"]["pad_s"]
    forb = rule["forbid_phone"].split()[0]
    p = round(ctx.pm.max_post(ctx.lp, forb, a - 0.02, b + 0.02), 3)
    toks = phones_in(ctx.toks, a - 0.02, b + 0.02)
    read = [t for t in toks if t["tok"] == forb and t["peak"] >= ctx.th["phone"]["interdental_min"]]
    alt = [t["tok"] for t in toks if t["tok"] in rule["expect_phone"].split()]
    ev = dict(phones=phone_string(toks), **{f"P_{forb}": p}, expected_alternatives_read=alt)
    res = _base(rule, target, a, b)
    if read:
        verdict, summary = "suspect", f"interdental [{forb}] read in the word (P={p:.2f}); colloquial {rule['expect']} expected (is this an MSA-style word on purpose?)"
    elif alt and p < 0.2:
        verdict, summary = "ok", f"no [{forb}] read (P={p:.2f}); {', '.join(alt)} read instead (uncalibrated rule)"
    else:
        verdict, summary = "unknown", f"no [{forb}] read (P={p:.2f}) but the expected {rule['expect_phone']} was not clearly read either (uncalibrated rule)"
    res.update(verdict=verdict, summary=summary, evidence=ev, notes=["interdental rule is not calibrated on labelled audio"])
    return res


CHECKS = dict(jeem=check_jeem, qaf=check_qaf, homograph=check_homograph, interdental=check_interdental)


def run_check(ctx, rule, target):
    fn = CHECKS.get(rule["check"])
    if fn is None:
        raise UserError(f"rule {rule['id']}: unknown check '{rule['check']}' (known: {', '.join(CHECKS)})")
    if target.get("t0") is None:
        return _unaligned(rule, target)
    return fn(ctx, rule, target)
