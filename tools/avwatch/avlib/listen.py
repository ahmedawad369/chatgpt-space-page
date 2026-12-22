"""`avwatch listen`: audio -> evidence report.

Pipeline: probe -> loudness/clipping/silence -> decode -> Whisper words (cached) -> align with the expected script ->
phone recogniser (IPA of what was pronounced) -> signal tracks -> rule checks (rules/egyptian_rules.json) -> PNGs -> report.
It measures; it does not hear.
"""
import copy
import os
import time

import numpy as np

from . import __version__
from . import asr as asr_mod
from . import expected as exp_mod
from . import measures, rules as rules_mod
from . import signal as sg
from .common import (CACHE_DIR, ROOT, UserError, Timer, ar_display, ascii_slug, check_out_dir, check_out_subdir, decode_audio, file_key,
                     jdump, load_json, load_thresholds, log, mmss, need_file, norm_ar, probe, safe_stem, span)
from .phones import FRAME_S, GlottalModel, PhoneModel, phone_string, phones_in

SILENT_PEAK = 1e-4


def merged_thresholds():
    th = copy.deepcopy(rules_mod.DEFAULT_TH)
    cal = load_thresholds()
    for k in ("phone", "deep"):
        th[k].update(cal.get(k, {}))
    sg.set_thresholds(cal.get("signal"))
    return th


def default_out(path):
    return os.path.join(ROOT, "out", safe_stem(path))


# --------------------------------------------------------------------------- phone cache
def _phones(pm, wav16, key, out_dir):
    p = os.path.join(out_dir, "phones_cache.npz")
    if os.path.exists(p):
        try:
            z = np.load(p, allow_pickle=False)
            if str(z["key"]) == key + ":" + pm.name and z["lp"].shape[1] == len(pm.id2tok):
                lp = z["lp"].astype(np.float32)
                return lp, pm.greedy(lp), "cached"
        except Exception:
            pass
    lp, toks = pm.run(wav16)
    try:
        tmp = f"{p}.{os.getpid()}.tmp"
        with open(tmp, "wb") as fh:                                  # temp file + rename: never a half-written cache
            np.savez_compressed(fh, key=np.array(key + ":" + pm.name), lp=lp.astype(np.float16))
        os.replace(tmp, p)
    except Exception:
        pass
    return lp, toks, "fresh"


# --------------------------------------------------------------------------- targets
def trim_to_speech(a, b, silences, edge=0.30, keep=0.08):
    """Whisper's word edges are only good to ~0.1-0.15 s, so a word window can start with the tail of the previous word. When a
    measured silence (ffmpeg silencedetect) sits within `edge` s of a window edge, the short fragment on the outer side of the
    silence belongs to the neighbouring word: cut it. At least `keep` s of the word must remain. -> (a, b, note|None)"""
    note = None
    for _ in range(3):
        moved = False
        for s0, s1 in silences:
            if s1 <= a or s0 >= b:
                continue
            if a < s0 and s0 - a < edge and s1 < b - keep and s1 > a:      # short fragment, then silence, then the word
                if s0 - a >= 0.05:
                    note = f"window starts at {s1:.2f} s: the first {s0 - a:.2f} s ({a:.2f}-{s0:.2f}) lie before a {s1 - s0:.2f} s silence and belong to the previous word"
                a, moved = s1, True
            elif s1 < b and b - s1 < edge and s0 > a + keep and s0 < b:   # the word, then silence, then a short fragment
                if b - s1 >= 0.05:
                    note = f"window ends at {s0:.2f} s: the last {b - s1:.2f} s ({s1:.2f}-{b:.2f}) lie after a {s1 - s0:.2f} s silence and belong to the next word"
                b, moved = s0, True
        if not moved:
            break
    return a, b, note


def build_targets(asr, exp, ewords, mapping, loose=None, silences=()):
    """Words the rules look at, each with its time span. With an expected script: the script's spelling at the time of the
    matched ASR word. Without: the ASR's spelling."""
    out = []
    if exp:
        for i, w in enumerate(ewords):
            j = mapping.get(i)
            d = dict(word=w["word"], line=w["line"], idx=i)
            if j is not None:
                a0, b0, tnote = trim_to_speech(float(asr[j][0]), float(asr[j][1]), silences)
                d.update(asr_word=asr[j][2], t0=a0, t1=b0, asr_idx=j)
                if tnote:
                    d["window_trim"] = tnote
            elif loose and i in loose:                           # position inferred from the neighbours
                g = loose[i]
                d.update(asr_word=asr[g["asr_idx"]][2] if g["asr_idx"] is not None else None, t0=g["t0"], t1=g["t1"],
                         asr_idx=g["asr_idx"], located_by=g["how"])
            out.append(d)
    else:
        for j, x in enumerate(asr):
            a0, b0, tnote = trim_to_speech(float(x[0]), float(x[1]), silences)
            d = dict(word=x[2], line=None, idx=j, asr_word=x[2], t0=a0, t1=b0, asr_idx=j)
            if tnote:
                d["window_trim"] = tnote
            out.append(d)
    return out


def assign_phones(asr, toks):
    """IPA string per ASR word: tokens go to the word that contains their centre (else the nearest word)."""
    res = [[] for _ in asr]
    spare = []
    for t in toks:
        c = (t["t0"] + t["t1"]) / 2
        k = None
        for j, w in enumerate(asr):
            if w[0] - 0.02 <= c <= w[1] + 0.02:
                k = j
                break
        if k is None:
            spare.append(t)
        else:
            res[k].append(t)
    return res, spare


# --------------------------------------------------------------------------- transcript gate
MIN_CHECK_DUR = 0.5          # shorter than this: Whisper output is unreliable (it writes subtitle credits for fragments)
LOW_PROB = 0.35              # per-word Whisper probability under which a word is flagged as low-confidence
MIN_SPEECH_OVERLAP = 0.3     # a word needs this fraction of its window inside detected speech to be checked


def gate_transcript(asr, regions, dur, exp):
    """Whisper writes text for non-speech (a tone became «اشتركوا في القناة», pink noise «شكرا») and for 0.25 s fragments.
    Keep only words that sit inside detected speech; say so loudly when everything was removed.
    -> (words used for checks, warnings, indices of removed words)"""
    warns, drop = [], []
    if not asr:
        if regions is not None and not regions:
            warns.append(dict(kind="no_speech", text="no speech detected (voice-activity detector) and the transcript is empty: nothing to check"))
        return asr, warns, drop
    if regions is not None:
        for j, w in enumerate(asr):
            if asr_mod.speech_overlap(float(w[0]), float(w[1]), regions) < MIN_SPEECH_OVERLAP:
                drop.append(j)
    keep = [w for j, w in enumerate(asr) if j not in set(drop)]
    text = " ".join(w[2] for w in asr)
    if regions is not None and not regions:
        warns.append(dict(kind="no_speech", text=(
            f"NO SPEECH DETECTED by the voice-activity detector, yet Whisper wrote «{text}». That transcript is almost certainly a Whisper "
            "hallucination on non-speech audio (tone, noise, music). No pronunciation check was run on it; do not read the transcript as what was said.")))
        return [], warns, list(range(len(asr)))
    if drop:
        dtxt = " ".join(asr[j][2] for j in drop[:12])
        warns.append(dict(kind="non_speech_words", text=(
            f"{len(drop)} of {len(asr)} transcript word(s) fall outside detected speech and were excluded from the pronunciation checks "
            f"(likely hallucinated or from noise): «{dtxt}»" + (" ..." if len(drop) > 12 else ""))))
    norm_text = norm_ar(text)
    for ph in asr_mod.HALLUCINATION_PHRASES:
        if len(norm_ar(ph)) >= 8 and norm_ar(ph) in norm_text:
            warns.append(dict(kind="known_hallucination", text=f"the transcript contains «{ph}», a phrase Whisper is known to invent on silence/fragments; check that it was really spoken"))
            break
    probs = [float(w[3]) for w in keep if len(w) > 3]
    if probs and len(keep) >= 3 and sum(1 for p_ in probs if p_ < LOW_PROB) > 0.5 * len(probs):
        warns.append(dict(kind="low_confidence", text=f"Whisper is unsure of most words (more than half have probability < {LOW_PROB}): the transcript, and every check that "
                                                        "depends on it, is unreliable (noisy, unclear or non-Arabic audio?)"))
    if dur < MIN_CHECK_DUR:
        warns.append(dict(kind="too_short", text=f"audio is only {dur:.2f} s: Whisper's output on such a fragment is unreliable, so pronunciation checks were not run"))
        return [], warns, list(range(len(asr)))
    return keep, warns, drop


# --------------------------------------------------------------------------- main
def listen(path, expect=None, text=None, out=None, deep=False, png_all=False, no_cache=False, threads=2, quiet=False,
           write=True, return_internals=False):
    tm = Timer()
    path = need_file(path, "audio/video file")
    out = check_out_dir(out or default_out(path))
    png_dir = os.path.join(out, "png")
    th = merged_thresholds()
    with tm.run("probe + loudness"):
        info = probe(path)
        if not info["has_audio"]:
            raise UserError(f"{os.path.basename(path)} has no audio stream: nothing to listen to (use 'watch' for the picture)")
        am = measures.audio_measures(path, info)
        notes = measures.audio_notes(am, info)
    exp = exp_mod.load_expected(expect, text) if (expect or text is not None) else None
    warnings = []
    if exp:
        for n in exp.get("notes", []):
            warnings.append(dict(kind="ipa_map", text=n))
        if exp.get("ipa_unresolved"):
            segs = ", ".join(f"{u['segment']} (line {u['line']})" for u in exp["ipa_unresolved"])
            warnings.append(dict(kind="ipa_unmapped", text=(
                f"{len(exp['ipa_unresolved'])} IPA segment(s) in the script could not be mapped to an Arabic word and are NOT CHECKED: {segs}. "
                "Their ج/ق checks did not run, so a clean report does not cover these words. Add them to rules/ipa_words.json, "
                "keep the pack's SXX_el_report.json next to the script, or give the plain Arabic script.")))
        elif exp.get("ipa_resolved"):
            log(f"[avwatch]   {len(exp['ipa_resolved'])} IPA segment(s) in the script mapped back to Arabic words")
    key = file_key(path)
    with tm.run("decode"):
        wav16 = decode_audio(path, 16000)
        if len(wav16) == 0:
            raise UserError(f"decoded 0 audio samples from {path}")
        y22 = decode_audio(path, sg.SR)
    dur = len(wav16) / 16000.0
    silent = bool(np.abs(wav16).max(initial=0.0) < SILENT_PEAK)
    very_short = dur < 0.5
    res = dict(tool="avwatch", version=__version__, file=path, key=key, generated=time.strftime("%Y-%m-%d %H:%M:%S"),
              duration_s=round(dur, 3), info=info, audio=am, audio_notes=[dict(severity=s, text=t) for s, t in notes],
              expected_source=exp["source"] if exp else None, silent=silent, very_short=very_short)
    items, asr, ph_words, toks, spare = [], [], [], [], []
    asr_all = []
    asr_src = None
    agree = None
    ctx = None
    if silent:
        if not any("silent" in t for _, t in notes):
            notes.append(("warn", "audio is silent: ASR, phone and pronunciation checks skipped"))
        else:
            notes.append(("note", "ASR, phone and pronunciation checks skipped"))
        res["audio_notes"] = [dict(severity=s, text=t) for s, t in notes]
        asr_src = "skipped (silent)"
    else:
        with tm.run("ASR words"):
            asr, asr_src = asr_mod.get_words(path, wav16, out, threads=4, use_cache=not no_cache)
        log(f"[avwatch]   ASR: {len(asr)} words, source: {asr_src}")
        regions = asr_mod.speech_regions(wav16)
        res["speech_regions"] = [[round(a, 2), round(b, 2)] for a, b in regions] if regions is not None else None
        asr_all = asr
        asr, gate_warn, non_speech = gate_transcript(asr_all, regions, dur, exp)
        warnings.extend(gate_warn)
        res["asr_non_speech_idx"] = non_speech
        with tm.run("phone recognition"):
            pm = PhoneModel(threads=threads)
            lp, toks, pstat = _phones(pm, wav16, key, out)
        with tm.run("signal tracks"):
            T = sg.tracks(y22)
        deepctx = None
        if deep:
            with tm.run("glottal-stop model (--deep)"):
                gm = GlottalModel(threads=threads)
                glp, gtoks, gfs = gm.run(wav16)
                deepctx = dict(lp=glp, toks=gtoks, fs=gfs)
        ctx = rules_mod.Ctx(y22, T, pm, lp, toks, th, deepctx)
        ctx.asr = asr
        ewords = exp_mod.expected_words(exp) if exp else []
        mapping = exp_mod.align(ewords, asr) if exp else {}
        agree = exp_mod.agreement(ewords, asr, mapping) if exp else None
        loose = exp_mod.locate_gaps(ewords, asr, mapping, dur) if exp else {}
        targets = build_targets(asr, exp, ewords, mapping, loose, am.get("silences", []))
        rl = rules_mod.load_rules()
        with tm.run("rule checks"):
            for tg in targets:
                for r in rules_mod.rules_for_word(rl, tg["word"]):
                    it = rules_mod.run_check(ctx, r, tg)
                    it["rule_name"] = r.get("name", r["id"])
                    it["rule_expect"] = r.get("expect")
                    items.append(it)
        ph_words, spare = assign_phones(asr_all, toks)
        # pictures: every ج word and every homograph, plus every suspect / unknown (or everything with --png-all)
        with tm.run("spectrogram PNGs"):
            check_out_subdir(out, "png")                 # a pre-made 'png' link into a protected folder is refused
            for n, it in enumerate(items):
                if it["t0"] is None:
                    continue
                want = png_all or it["check"] in ("jeem", "homograph") or it["verdict"] != "ok"
                if not want:
                    continue
                a, b = it["t0"], it["t1"]
                fn = f"L{it['line'] or 0:02d}_w{it['idx']:03d}_{it['rule']}_{int(round(a * 10)):04d}.png"
                fn = fn.replace("..", ".")
                ev = it.get("evidence", {})
                title = (f"{ar_display(it['word'])}   [{it['rule']}]  verdict: {it['verdict']}   "
                         f"{mmss(a)}-{mmss(b)}  phones: {ev.get('phones', ev.get('phone_reading', ''))}")
                try:
                    pad = 0.22
                    sg.render_word_png(y22, T, a - pad, b + pad, os.path.join(png_dir, fn), title=title,
                                       marks=ev.get("_marks"), phones=phones_in(toks, a - pad, b + pad), word_span=(a, b))
                    it["png"] = os.path.join("png", fn)
                except Exception as e:                      # a picture must never kill the report
                    it["png_error"] = f"{type(e).__name__}: {e}"
        for it in items:                                     # private plot helper must not leak into json
            it.get("evidence", {}).pop("_marks", None)
    ns = set(res.get("asr_non_speech_idx", []))
    res.update(asr=dict(source=asr_src, n_words=len(asr_all), n_words_checked=len(asr), words=asr_all, non_speech_idx=sorted(ns)),
               agreement=agree, items=items, warnings=warnings,
               phones=dict(model="facebook/wav2vec2-xlsr-53-espeak-cv-ft (greedy CTC, 20 ms frames)", tokens=toks),
               timings_s=tm.t, thresholds=th, deep=bool(deep))
    cnt = dict(suspect=sum(1 for i in items if i["verdict"] == "suspect"), unknown=sum(1 for i in items if i["verdict"] == "unknown"),
               ok=sum(1 for i in items if i["verdict"] == "ok"), checks=len(items),
               audio=sum(1 for s, _ in notes if s == "warn"), audio_notes=len(notes), warnings=len(warnings))
    cnt["by_rule"] = _by_rule(items)
    cnt["priority"] = sum(1 for i in items if triage_rank(i) <= 1)
    res["counts"] = cnt
    res["flags"] = cnt["suspect"] + cnt["unknown"] + cnt["audio"] + cnt["warnings"]
    res["phone_transcript"] = _phone_lines(asr_all, ph_words, ns) if asr_all else []
    if write:
        jdump(res, os.path.join(out, "report.json"))
        with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
            f.write(render_md(res, out))
        log(f"[avwatch] report: {os.path.join(out, 'report.md')}")
    res["out_dir"] = out
    if return_internals:
        res["_ctx"] = ctx
    return res


# --------------------------------------------------------------------------- report
def triage_rank(it):
    """0 = suspect; 1 = unknown that carries real evidence of a deviation or could not be measured for a ج (read these first);
    2 = unknown that cannot tell (most ق: no model here can confirm [ʔ]); 3 = ok"""
    v = it["verdict"]
    if v == "suspect":
        return 0
    if v == "ok":
        return 3
    if it["check"] in ("jeem", "homograph"):
        return 1                                     # a ج / the 'don't drive' word that is not clearly right is always worth a look
    if it.get("evidence", {}).get("triage"):
        return 1
    return 2


def _by_rule(items):
    out = {}
    for it in items:
        d = out.setdefault(it["rule"], dict(ok=0, suspect=0, unknown=0, not_located=0))
        d[it["verdict"]] += 1
        if it["t0"] is None:
            d["not_located"] += 1
    return out


def _phone_lines(asr, ph_words, non_speech=()):
    """phrase grouping by pauses > 0.35 s: [{t0, t1, words:[{w, ipa, t0, t1}]}]"""
    lines, cur = [], []
    for j, w in enumerate(asr):
        if cur and w[0] - asr[cur[-1]][1] > 0.35:
            lines.append(cur)
            cur = []
        cur.append(j)
    if cur:
        lines.append(cur)
    out = []
    for g in lines:
        out.append(dict(t0=asr[g[0]][0], t1=asr[g[-1]][1],
                        words=[dict(w=asr[j][2], ipa=phone_string(ph_words[j]), t0=asr[j][0], t1=asr[j][1], prob=asr[j][3],
                                    non_speech=(j in non_speech)) for j in g]))
    return out


def _f(x, d=1, unit=""):
    return "n/a" if x is None else f"{x:.{d}f}{unit}"


def render_md(r, out):
    am, c, ag = r["audio"], r["counts"], r["agreement"]
    L = []
    L.append(f"# avwatch listen: {os.path.basename(r['file'])}")
    L.append("")
    L.append("> avwatch **measures** audio. It does not hear it. Every verdict below is a number from a phone recogniser or a signal "
             "measurement, with the time to look at. `suspect` = go and look/listen there; `unknown` = the measurements cannot decide; "
             "`ok` = measurements agree with the expected pronunciation (not proof). Details and calibration limits: README.")
    L.append("")
    L.append("## Summary")
    L.append("")
    L.append("| item | value |")
    L.append("|---|---|")
    L.append(f"| duration | {r['duration_s']:.2f} s ({mmss(r['duration_s'])}) |")
    if am.get("no_audio"):
        L.append("| loudness | no audio |")
    else:
        lu = am.get("lufs_integrated")
        if lu is not None and (lu <= -69 or r["duration_s"] < 0.4):
            L.append("| loudness (LUFS) / LRA | not measurable (silent or shorter than 0.4 s) |")
        else:
            L.append(f"| loudness (LUFS) / LRA | {_f(lu)} LUFS / {_f(am.get('lra'))} LU |")
        L.append(f"| true peak / sample peak | {_f(am.get('true_peak_dbfs'))} dBTP / {_f(am.get('sample_peak_dbfs'))} dBFS |")
        L.append(f"| clipping | {am.get('clip_samples', 0)} samples at full scale (longest run {am.get('clip_longest_run', 0)}) |")
        sil = am.get("silences", [])
        L.append(f"| silences ({am.get('silence_params', '')}) | {len(sil)}" +
                 (": " + ", ".join(span(a, b) for a, b in sil[:8]) + (" ..." if len(sil) > 8 else "") if sil else "") + " |")
    if ag and ag.get("exact") is not None:
        L.append(f"| ASR agreement with expected text | exact {ag['exact']:.0%}, lenient {ag['lenient']:.0%} (ج/ق/غ/ك spellings counted equal) "
                 f"of {ag['n_expected']} expected words; {len(ag['missing'])} not found in the transcript |")
    elif ag:
        L.append("| ASR agreement with expected text | not computed (the script has no words) |")
    else:
        L.append("| ASR agreement with expected text | not computed (no --expect) |")
    L.append(f"| pronunciation checks | {c['checks']} run: **{c['suspect']} suspect**, {c['unknown']} unknown, {c['ok']} ok |")
    for rid, d in c.get("by_rule", {}).items():
        nl = f", {d['not_located']} not located" if d["not_located"] else ""
        L.append(f"| &nbsp;&nbsp;rule `{rid}` | {d['ok']} ok, {d['suspect']} suspect, {d['unknown']} unknown{nl} |")
    L.append(f"| **read first** | **{c.get('priority', 0)}** item(s): every suspect, every ج / «تسوقش» that is not clearly ok, and any unknown with a measured deviation |")
    L.append(f"| audio flags | {c['audio']} warning(s), {c['audio_notes'] - c['audio']} note(s) |")
    if c.get("warnings"):
        L.append(f"| **input / transcript warnings** | **{c['warnings']}** (see the section directly below the table) |")
    L.append(f"| **flags total** | **{r['flags']}** (suspect {c['suspect']} + unknown {c['unknown']} + audio warnings {c['audio']} + input/transcript warnings {c.get('warnings', 0)}) |")
    L.append(f"| transcript source | {r['asr']['source']}; {r['asr']['n_words']} words" +
             (f" ({r['asr']['n_words'] - r['asr'].get('n_words_checked', r['asr']['n_words'])} outside detected speech or not checked)"
              if r['asr'].get('n_words_checked') is not None and r['asr']['n_words_checked'] != r['asr']['n_words'] else "") + " |")
    L.append(f"| run time | {sum(r['timings_s'].values()):.0f} s |")
    L.append("")
    if r.get("warnings"):
        L.append("## Warnings about the input and the transcript (read before the findings)")
        L.append("")
        for w in r["warnings"]:
            L.append(f"- **{w['kind']}**: {w['text']}")
        L.append("")
    if r["silent"]:
        L.append("**The audio is silent.** Nothing further to report.")
        L.append("")
    if r["very_short"] and not r["silent"]:
        L.append(f"**Very short clip ({r['duration_s']:.2f} s):** phone and signal evidence is unreliable on such a short input.")
        L.append("")
    # audio flags
    if r["audio_notes"]:
        L.append("## Audio flags")
        L.append("")
        for n in r["audio_notes"]:
            L.append(f"- [{n['severity']}] {n['text']}")
        L.append("")
    # pronunciation flags first
    first = sorted((i for i in r["items"] if triage_rank(i) <= 1), key=lambda i: (triage_rank(i), i["t0"] if i["t0"] is not None else 1e9))
    L.append("## Pronunciation evidence")
    L.append("")
    if first:
        L.append("**Read first** (suspect, or a ج / «تسوقش» that is not clearly right, or an unknown with a measured deviation):")
        L.append("")
        for i in first:
            tt = f"{mmss(i['t0'])}" if i["t0"] is not None else "not located"
            L.append(f"- {i['verdict'].upper()} {tt} «{i['word']}» ({i['rule']}): {i['summary'][:150]}")
        L.append("")
        L.append("Everything else follows, `ok` last. `unknown` ق items are the least informative: no model here can confirm or exclude [ʔ].")
        L.append("")
    elif r["items"]:
        L.append("Nothing needs a first look: no suspect, and every ج is ok. (`ok` is a measurement agreeing with the expected sound, not proof.)")
        L.append("")
    if not r["items"]:
        L.append("No word in this audio matched a pronunciation rule" + (" (no transcript words)." if not r["asr"]["n_words"] else "."))
        L.append("")
    for it in sorted(r["items"], key=lambda i: (triage_rank(i), i["t0"] if i["t0"] is not None else 1e9)):
        L.append(_item_md(it))
    # transcript with phones
    if r["phone_transcript"]:
        L.append("## Transcript with phones (what the phone recogniser read, not what was meant)")
        L.append("")
        L.append("| time | Whisper words | phones read (IPA, per word) |")
        L.append("|---|---|---|")
        for ln in r["phone_transcript"]:
            words = " ".join((w["w"] + " †") if w.get("non_speech") else w["w"] for w in ln["words"])
            ph = " ‖ ".join(f"{w['ipa'] or '·'}" for w in ln["words"])
            L.append(f"| {mmss(ln['t0'])}-{mmss(ln['t1'])} | {words} | `{ph}` |")
        L.append("")
        if r["asr"].get("non_speech_idx"):
            L.append("† = word outside detected speech (likely hallucinated or noise), excluded from the checks.")
            L.append("")
        L.append("Phones are greedy CTC read-outs of wav2vec2-xlsr-53-espeak (20 ms frames, `ɡ` = voiced velar stop, `dʒ` = affricate, `ʔ` is "
                 "essentially never emitted by this model even when present). Words are separated by `‖`.")
        L.append("")
    if ag and (ag["differing"] or ag["missing"]):
        L.append("## Where the transcript differs from the expected text")
        L.append("")
        for w, a, why in ag["differing"][:60]:
            L.append(f"- expected «{w}» -> Whisper «{a}» ({why})")
        for w in ag["missing"][:60]:
            L.append(f"- expected «{w}»: not found in transcript")
        L.append("")
        L.append("Whisper writes a [g]-pronounced ج as ق/غ and may drop colloquial endings; a difference is a prompt to look, not an error by itself.")
        L.append("")
    L.append("## Method")
    L.append("")
    L.append(f"- avwatch {r['version']}; transcript and word times: faster-whisper large int8 (`language=ar`, beam 5); phones: {r['phones']['model']}; "
             "signal: 2 ms-hop band energies (burst/frication/closure detectors).")
    L.append(f"- thresholds: phone {r['thresholds']['phone']}; signal {sg.TH}.")
    L.append(f"- stage times (s): {r['timings_s']}")
    L.append("")
    return "\n".join(L)


def _item_md(it):
    mark = {"suspect": "SUSPECT", "unknown": "unknown", "ok": "ok"}[it["verdict"]]
    t = f"{mmss(it['t0'])}-{mmss(it['t1'])}" if it["t0"] is not None else "not located"
    head = f"### {mark}  {t}  «{it['word']}»  ({it['rule']}"
    if it.get("line"):
        head += f", line {it['line']}"
    head += ")"
    L = [head, "", f"- {it['summary']}"]
    if it.get("located_by"):
        L.append(f"- **position inferred**: {it['located_by']}. The word was not matched in the transcript, so this window is a best guess; "
                 f"check the picture before trusting the numbers")
    if it.get("window_trim"):
        L.append(f"- window adjusted: {it['window_trim']}")
    if it.get("asr_word") and norm_ar(it["asr_word"]) != norm_ar(it["word"]) and not it.get("located_by"):
        L.append(f"- Whisper wrote «{it['asr_word']}»")
    ev = it.get("evidence", {})
    names = {"P_g": "P(ɡ)", "P_dzh": "P(dʒ)", "P_zh": "P(ʒ)", "P_uvfric": "P(ʁ/ɣ/χ/x)", "P_q": "P(q)", "P_glottal_espeak": "P(ʔ) espeak"}
    nums = [f"{names.get(k, k.replace('P_', 'P(') + (')' if k.startswith('P_') else ''))}={v}" for k, v in ev.items() if k.startswith("P_")]
    if nums:
        L.append("- numbers: " + ", ".join(nums))
    if ev.get("phones") is not None:
        L.append(f"- phones in the word window: `{ev['phones']}`")
    sig = ev.get("signal")
    if sig:
        L.append(f"- signal check: **{sig['verdict']}**: {sig['note']}")
    if ev.get("asr_cue"):
        L.append(f"- ASR cue: {ev['asr_cue']}")
    if ev.get("closures"):
        cl = ev["closures"][0]
        L.append(f"- closure-like dip: {cl}")
    if ev.get("deep"):
        L.append(f"- glottal model tokens: `{ev['deep']['tokens']}`")
    for n in it.get("notes", []):
        L.append(f"- note: {n}")
    if it.get("png"):
        L.append(f"- picture: ![{it['rule']}]({it['png']})  (`{it['png']}`)")
    elif it.get("png_error"):
        L.append(f"- picture failed: {it['png_error']}")
    L.append("")
    return "\n".join(L)
