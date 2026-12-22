#!/usr/bin/env python3
"""make_spans.py - phrase_src.json (hand-written caption split) + the recording ASR + the clip audio  ->  phrases_s04.json with real caption spans.

  make_spans.py [--src phrases_src.json] [--asr /home/user/shorts/s04/voice/asr_large.json] [--meta /home/user/shorts/s04/voice/lines/meta.json]
                [--clips-dir /home/user/shorts/s04/clips] [--out phrases_s04.json] [--lines lines_S04_final.json] [--only 1,3,4,6,7,8,9,13,14,15]

For every recorded line (a clip exists):
  1. the ASR words (faster-whisper large, word timestamps, whole recording) that fall inside the line's cut [src_start, src_end] are aligned to the written
     (pack) words with a small DP (similarity of normalised Arabic spellings; the ASR mis-hears and mis-spells, the pack words are always the caption text);
  2. every phrase boundary gets a time estimate from the ASR word times (Whisper word times are fuzzy: a long pause is absorbed by a neighbouring word);
  3. the estimate is moved onto the audio itself: if a real pause (adaptive level VAD, pause >= 0.12 s) lies within 0.40 s the boundary is that pause (the
     previous phrase ends where the pause starts, the next one starts where it ends), otherwise the deepest level valley within +-0.30 s;
  4. the result is stored as "spans" (seconds of the ORIGINAL clip; finish_s04.py divides them by --speed when the clips were retimed).
Lines without a clip or excluded by --only (5 and 10: re-recorded, so the old ASR must not be applied) get no spans: finish_s04.py then maps the phrases onto the pauses of the new clip by itself.
The Arabic text is NEVER taken from the ASR; the ASR only gives times.  A report of every boundary (method, ASR time, final time) is printed and stored under "span_report".
"""
import argparse, difflib, json, os, re, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--src", default=os.path.join(HERE, "phrases_src.json"))
ap.add_argument("--asr", default="/home/user/shorts/s04/voice/asr_large.json")
ap.add_argument("--meta", default="/home/user/shorts/s04/voice/lines/meta.json")
ap.add_argument("--clips-dir", default="/home/user/shorts/s04/clips")
ap.add_argument("--out", default=os.path.join(HERE, "phrases_s04.json"))
ap.add_argument("--lines", default=os.path.join(HERE, "lines_S04_final.json"), help="the 12 spoken lines (text is checked against it)")
ap.add_argument("--only", default="1,3,4,6,7,8,9,13,14,15",
                help="lines whose clips were made from the recording the ASR belongs to (Dr. Awad re-records 2, 5 and 10: the old ASR of 5 and 10 must never be applied to the new clips)")
a = ap.parse_args()

TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def norm(w):
    w = TASHKEEL.sub("", w)
    w = re.sub(r"[،؟:…!.,?\"'\-«»()]", "", w)
    w = re.sub("[أإآٱ]", "ا", w)
    w = w.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي").replace("لأ", "لا")
    w = re.sub(r"^(ال)", "", w) if len(w) > 4 else w
    return w


def sim(x, y):
    x, y = norm(x), norm(y)
    if not x or not y:
        return 0.0
    r = difflib.SequenceMatcher(None, x, y).ratio()
    # Egyptian qaf -> hamza (وقياس / وإياس) and similar one-letter slips: reward a shared stem
    return r


def align(pack, asr):
    """DP: maximise the summed similarity of matched pairs (a pair counts only if sim >= 0.5).  -> list, for each pack word the index of its ASR word or None"""
    m, k = len(pack), len(asr)
    S = np.zeros((m + 1, k + 1))
    B = np.zeros((m + 1, k + 1), dtype=int)
    for i in range(1, m + 1):
        for j in range(1, k + 1):
            sc = sim(pack[i - 1], asr[j - 1][2])
            best, bk = S[i - 1][j], 1          # skip pack word
            if S[i][j - 1] > best:
                best, bk = S[i][j - 1], 2      # skip asr word
            if sc >= 0.5 and S[i - 1][j - 1] + sc > best:
                best, bk = S[i - 1][j - 1] + sc, 3
            S[i][j], B[i][j] = best, bk
    out, i, j = [None] * m, m, k
    while i > 0 and j > 0:
        if B[i][j] == 3:
            out[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif B[i][j] == 1:
            i -= 1
        else:
            j -= 1
    return out


def env_db(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    hop, win = 160, 400
    n = (len(x) - win) // hop + 1
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    return 20 * np.log10(np.sqrt((x[idx] ** 2).mean(1) + 1e-12) + 1e-9)


def gaps_of(e, rel=6.0, min_pause=0.12, min_len=0.06):
    thr = np.percentile(e, 10) + rel
    v = e > thr
    runs, i, n = [], 0, len(v)
    while i < n:
        if v[i]:
            j = i
            while j < n and v[j]:
                j += 1
            runs.append([i, j]); i = j
        else:
            i += 1
    merged = []
    for r in runs:
        if merged and (r[0] - merged[-1][1]) * 0.01 < min_pause:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    isl = [[r[0] * 0.01, r[1] * 0.01 + 0.015] for r in merged if (r[1] - r[0]) * 0.01 >= min_len]
    return isl, [(isl[k][1], isl[k + 1][0]) for k in range(len(isl) - 1)]


def main():
    src = json.load(open(a.src, encoding="utf-8"))["lines"]
    asr = json.load(open(a.asr, encoding="utf-8"))
    meta = json.load(open(a.meta))
    words = [(w[0], w[1], w[2].strip()) for seg in asr for w in seg["words"]]
    only = set(int(x) for x in a.only.split(",") if x)
    lines = json.load(open(a.lines, encoding="utf-8"))
    out, report = [], {}
    for item in src:
        n = item["n"]
        phr = item["phrases"]
        entry = {"n": n, "phrases": phr}
        clip = os.path.join(a.clips_dir, "clip%02d.mp4" % n)
        if (only and n not in only) or not os.path.exists(clip) or str(n) not in meta:
            out.append(entry)
            print("line %2d: no clip -> no spans (finish_s04.py maps the phrases onto the pauses of the new clip)" % n)
            continue
        m = meta[str(n)]
        s0 = m["src_start"]
        e = env_db(clip)
        isl, gaps = gaps_of(e)
        dur = len(e) * 0.01
        # pack words (caption text, in order) and the phrase each belongs to
        pack, pid = [], []
        for k, p in enumerate(phr):
            for w in p["ar"].split():
                pack.append(w); pid.append(k)
        # ASR words of this cut, in clip-relative seconds
        aw = [(b - s0, c - s0, t) for (b, c, t) in words if b >= m["src_start"] - 0.35 and c <= m["src_end"] + 0.35 and t]
        al = align(pack, aw)
        # a time estimate for the START of every pack word (matched: ASR start; unmatched: interpolated)
        t_start = [aw[j][0] if j is not None else None for j in al]
        t_end = [aw[j][1] if j is not None else None for j in al]
        sp0, sp1 = isl[0][0], isl[-1][1]
        bounds = []
        notes = []
        for k in range(1, len(phr)):
            i = pid.index(k)                       # first pack word of phrase k
            prev_end = next((t_end[q] for q in range(i - 1, -1, -1) if t_end[q] is not None), None)
            nxt_start = next((t_start[q] for q in range(i, len(pack)) if t_start[q] is not None), None)
            if prev_end is not None and nxt_start is not None:
                est = 0.5 * (prev_end + nxt_start); how = "asr"
            elif prev_end is not None:
                est = prev_end; how = "asr(prev)"
            elif nxt_start is not None:
                est = nxt_start; how = "asr(next)"
            else:                                   # nothing aligned: proportional to characters
                tot = sum(len(w) for w in pack)
                est = sp0 + (sp1 - sp0) * sum(len(w) for w in pack[:i]) / tot; how = "chars"
            est = min(max(est, sp0 + 0.15), sp1 - 0.15)
            # real pause near the estimate?
            cand = [(max(0.0, g0 - est, est - g1), g0, g1) for (g0, g1) in gaps if max(0.0, g0 - est, est - g1) <= 0.40]   # distance from the estimate to the pause
            if cand:
                _, g0, g1 = min(cand)
                bounds.append((g0, g1)); notes.append("%s %.2f -> pause %.2f-%.2f" % (how, est, g0, g1))
            else:
                lo, hi = max(int((est - 0.30) * 100), 0), min(int((est + 0.30) * 100), len(e) - 1)
                sm = np.convolve(e, np.ones(5) / 5, mode="same")
                seg = sm[lo:hi + 1] + 8.0 * np.abs(np.arange(lo, hi + 1) * 0.01 - est)
                tb = (lo + int(np.argmin(seg))) * 0.01
                bounds.append((tb, tb)); notes.append("%s %.2f -> valley %.2f" % (how, est, tb))
        # enforce order and a minimum phrase length of 0.25 s
        spans = []
        cur = sp0
        for k in range(len(phr)):
            end = bounds[k][0] if k < len(bounds) else sp1
            nxt_start = bounds[k][1] if k < len(bounds) else None
            if end < cur + 0.25 and k < len(bounds):
                end = cur + 0.25
                nxt_start = max(nxt_start, end)
            spans.append([round(cur, 3), round(max(end, cur + 0.1), 3)])
            if nxt_start is not None:
                cur = nxt_start
        entry["spans"] = spans
        entry["span_source"] = "ASR word times (faster-whisper large) aligned to the pack words + audio pauses / level valleys; seconds of the original (1.0x) clip"
        out.append(entry)
        report[str(n)] = dict(matched="%d/%d pack words" % (sum(x is not None for x in al), len(pack)), speech=[round(sp0, 3), round(sp1, 3)], boundaries=notes, spans=spans)
        print("line %2d  matched %2d/%2d words  speech %.2f-%.2f  | %s" % (n, sum(x is not None for x in al), len(pack), sp0, sp1, "; ".join(notes) or "(one phrase)"))
        for k, sp in enumerate(spans):
            print("          [%.2f - %.2f] %s" % (sp[0], sp[1], phr[k]["ar"]))
    # exact-text check against the 12-line script (no digit substitution any more: the emergency numbers are not spoken, so no caption carries them)
    assert [e["n"] for e in out] == [l["n"] for l in lines], "phrases_src.json and the lines file must hold the same line numbers in the same order"
    for entry, ln in zip(out, lines):
        a_ = re.sub(r"\s+", "", "".join(p["ar"] for p in entry["phrases"]))
        b_ = re.sub(r"\s+", "", ln["ar"])
        assert not re.search(r"123|911", a_), "line %d: an emergency number in a caption" % ln["n"]
        assert a_ == b_, "line %d: phrases differ from the script:\n %s\n %s" % (ln["n"], a_, b_)
        e_ = re.sub(r"\s+", "", "".join(p["en"] for p in entry["phrases"]))
        assert e_ == re.sub(r"\s+", "", ln["en"]), "line %d: English differs:\n %s\n %s" % (ln["n"], e_, ln["en"])
        for p in entry["phrases"]:
            nw = len(p["ar"].split())
            if nw < 2 or nw > 5:
                print("  note: line %d phrase %r has %d word(s)" % (ln["n"], p["ar"], nw))
    json.dump(dict(out=None) if False else out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(report, open(os.path.splitext(a.out)[0] + "_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
