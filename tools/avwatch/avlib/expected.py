"""Expected text: parse the user's script, align it to the ASR words, compute agreement.

Accepted --expect inputs
  * a text file, one script line per line (plain Arabic, or avwatch --text inline)
  * recording/SXX/lines_SXX.json  ([{n, ar, ...}])
  * clone/el/SXX_el.txt           (IPA /.../ segments are replaced by the plain word from SXX_el_report.json "subs";
                                   those words are remembered as `ipa_words`)
  * clone/SXX/asr_report.json     (lines[].ar)
"""
import difflib
import json
import os
import re

from .common import UserError, load_json, norm_ar_ta, skeleton_class, split_words


def _read_text(path):
    for enc in ("utf-8-sig", "utf-16", "cp1256"):
        try:
            with open(path, encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except FileNotFoundError:
            raise UserError(f"expected-text file not found: {path}")
    raise UserError(f"cannot decode {path} (tried utf-8, utf-16, cp1256)")


IPA_WORDS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules", "ipa_words.json")
_IPA_SEG = re.compile(r"/[^/\s][^/]*/")


def ipa_key(ipa):
    """canonical key of an IPA segment: slashes and stress marks removed, ASCII g written as the IPA ɡ (U+0261)"""
    return ipa.strip().strip("/").replace("\u02c8", "").replace("\u02cc", "").replace("g", "\u0261")


def _lexicon():
    d = load_json(IPA_WORDS_FILE, {}) or {}
    return {ipa_key(k): v for k, v in d.get("words", {}).items()}


def _sibling_subs(path):
    """clone/el/SXX_el.txt -> (subs from SXX_el_report.json, report path or None)"""
    if not path:
        return [], None
    m = re.match(r"(S\d+)_el(?:_take\d+)?\.txt$", os.path.basename(path))
    if not m:
        return [], None
    rep = os.path.join(os.path.dirname(path), f"{m.group(1)}_el_report.json")
    if not os.path.exists(rep):
        return [], None
    r = load_json(rep)
    return (r or {}).get("subs", []), rep


def _substitute_ipa(rows, subs, lex):
    """Replace every /IPA/ segment by the plain Arabic word it stands for.
    Order: the pack's own *_el_report.json 'subs' (exact segment), then rules/ipa_words.json. A segment that maps to nothing is
    REPORTED (never silently dropped): its ج/ق checks cannot run, so the caller must show the warning."""
    resolved, unresolved = [], []
    by_key = {}
    for n, word, ipa_ in subs:
        seg = ipa_[ipa_.index("/"):] if "/" in ipa_ else ipa_
        pre = ipa_[:ipa_.index("/")] if "/" in ipa_ else ""
        if pre and word.startswith(pre):          # report stores 'و/ɡamʕeˈjja/' with the prefix outside the slashes
            word = word[len(pre):]
        by_key.setdefault(ipa_key(seg), word)
    lines = []
    for i, l in enumerate(rows):
        def rep_ipa(mm):
            seg = mm.group(0)
            k = ipa_key(seg)
            if k in by_key:
                resolved.append((seg, by_key[k], "pack report"))
                return by_key[k]
            if k in lex:
                resolved.append((seg, lex[k], "rules/ipa_words.json"))
                return lex[k]
            unresolved.append(dict(segment=seg, line=i + 1))
            return " "
        lines.append(dict(n=i + 1, text=_IPA_SEG.sub(rep_ipa, l)))
    return lines, resolved, unresolved


def load_expected(path=None, text=None):
    """-> dict(lines=[{n, text}], ipa_words=[plain words that the script typed as IPA], ipa_resolved, ipa_unresolved, source)"""
    lex = _lexicon()
    if text is not None:
        rows = [l.strip() for l in re.split(r"[\n]+", text) if l.strip()]
        if any(_IPA_SEG.search(l) for l in rows):
            lines, resolved, unresolved = _substitute_ipa(rows, [], lex)
        else:
            lines, resolved, unresolved = [dict(n=i + 1, text=l) for i, l in enumerate(rows)], [], []
        return dict(lines=lines, ipa_words=[w for _, w, _ in resolved], ipa_resolved=resolved, ipa_unresolved=unresolved, source="inline --text")
    if not path:
        return None
    if not os.path.exists(path):
        raise UserError(f"expected-text file not found: {path}\n  (use --expect FILE: a .txt with one script line per line, "
                        f"recording/SXX/lines_SXX.json or clone/el/SXX_el.txt; or --text \"...\")")
    if os.path.isdir(path):
        raise UserError(f"--expect must be a file, got a directory: {path}")
    low = path.lower()
    if low.endswith(".json"):
        d = load_json(path)
        arr = d.get("lines") if isinstance(d, dict) else d
        if not isinstance(arr, list) or not arr:
            raise UserError(f"{path}: JSON has no list of lines (expected [{{'n':1,'ar':'...'}},...] or {{'lines':[...]}})")
        lines = []
        for i, it in enumerate(arr):
            t = it.get("ar") or it.get("text") or it.get("line") if isinstance(it, dict) else str(it)
            if t:
                lines.append(dict(n=int(it.get("n", i + 1)) if isinstance(it, dict) else i + 1, text=t))
        if not lines:
            raise UserError(f"{path}: no 'ar'/'text' fields found in the JSON lines")
        return dict(lines=lines, ipa_words=[], ipa_resolved=[], ipa_unresolved=[], source=path)
    raw = _read_text(path)
    rows = [l.strip() for l in raw.splitlines() if l.strip()]
    if not rows:
        raise UserError(f"expected-text file is empty: {path}")
    notes = []
    if any(_IPA_SEG.search(l) for l in rows):
        subs, rep = _sibling_subs(path)
        if not rep:
            notes.append("script has /IPA/ segments but no sibling SXX_el_report.json was found: words are mapped from rules/ipa_words.json only")
        lines, resolved, unresolved = _substitute_ipa(rows, subs, lex)
    else:
        lines, resolved, unresolved = [dict(n=i + 1, text=l) for i, l in enumerate(rows)], [], []
    return dict(lines=lines, ipa_words=[w for _, w, _ in resolved], ipa_resolved=resolved, ipa_unresolved=unresolved, source=path, notes=notes)


def expected_words(exp):
    out = []
    for ln in exp["lines"]:
        for w in split_words(ln["text"]):
            out.append(dict(word=w, line=ln["n"], idx=len(out)))
    return out


def align(exp_words, asr):
    """Map expected word index -> ASR word index (difflib over class-normalised letters; ج/ق/غ/ك are one class)."""
    a = [skeleton_class(w["word"]) for w in exp_words]
    b = [skeleton_class(x[2]) for x in asr]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    m = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                m[i1 + k] = j1 + k
        elif tag == "replace":
            # pair up words inside a replaced block when they are similar enough (Whisper spells colloquial words its own way)
            used = set()
            for i in range(i1, i2):
                best, bj = 0.0, None
                for j in range(j1, j2):
                    if j in used:
                        continue
                    r = difflib.SequenceMatcher(None, a[i], b[j]).ratio()
                    if r > best:
                        best, bj = r, j
                if bj is not None and best >= 0.5:
                    m[i] = bj
                    used.add(bj)
    return m


def locate_gaps(exp_words, asr, mapping, dur, min_gap=0.15, max_per_word=1.5):
    """Words the alignment could not match (Whisper wrote something else, or nothing) still deserve a measurement when their
    place in the sentence is certain. For every run of unmatched expected words between two matched neighbours:
      * as many free ASR words as unmatched expected words -> paired in order (`how`='neighbours: Whisper wrote ...')
      * otherwise the audio gap between the neighbours is split by letter count (`how`='gap window', no ASR word).
    -> {expected index: dict(asr_idx|None, t0, t1, how)}.  Everything here is inferred position, and the report says so."""
    out = {}
    n = len(exp_words)
    used = set(mapping.values())
    i = 0
    while i < n:
        if i in mapping:
            i += 1
            continue
        k0 = i
        while i < n and i not in mapping:
            i += 1
        run = list(range(k0, i))                                   # unmatched expected indices k0..i-1
        prev_j = mapping[k0 - 1] if k0 - 1 in mapping else -1
        next_j = mapping[i] if i in mapping else len(asr)
        free = [j for j in range(prev_j + 1, next_j) if j not in used]
        if len(free) == len(run):
            for e, j in zip(run, free):
                out[e] = dict(asr_idx=j, t0=float(asr[j][0]), t1=float(asr[j][1]),
                              how=f"position between its neighbours (Whisper wrote «{asr[j][2]}» here)")
            continue
        g0 = float(asr[prev_j][1]) if prev_j >= 0 else 0.0
        g1 = float(asr[next_j][0]) if next_j < len(asr) else float(dur)
        gap = g1 - g0
        if gap < min_gap:
            continue
        w = [max(1, len(norm_ar_ta(exp_words[e]["word"]))) for e in run]
        tot, t = float(sum(w)), g0
        for e, wi in zip(run, w):
            span_ = gap * wi / tot
            if span_ >= min_gap:
                out[e] = dict(asr_idx=None, t0=round(t, 3), t1=round(min(t + span_, t + max_per_word), 3),
                              how="gap window between its neighbours (Whisper wrote no matching word)")
            t += span_
    return out


def agreement(exp_words, asr, mapping):
    """Fraction of expected words that Whisper wrote the same way (exact after normalisation) / class-equal."""
    n = len(exp_words)
    if n == 0:
        return dict(exact=None, lenient=None, n_expected=0, n_asr=len(asr), missing=[], differing=[])
    exact = lenient = 0
    missing, differing = [], []
    for i, w in enumerate(exp_words):
        j = mapping.get(i)
        if j is None:
            missing.append(w["word"])
            continue
        a, b = norm_ar_ta(w["word"]), norm_ar_ta(asr[j][2])
        if a == b:
            exact += 1
            lenient += 1
        elif skeleton_class(a) == skeleton_class(b):
            lenient += 1
            differing.append((w["word"], asr[j][2], "class-equal (ج/ق/غ/ك spelling)"))
        else:
            differing.append((w["word"], asr[j][2], "different"))
    return dict(exact=round(exact / n, 3), lenient=round(lenient / n, 3), n_expected=n, n_asr=len(asr),
                missing=missing, differing=[list(d) for d in differing])
