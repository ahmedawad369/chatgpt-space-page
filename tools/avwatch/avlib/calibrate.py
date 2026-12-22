"""`avwatch selftest`: run the five ground-truth clips and say whether the tool reproduces the human verdict.

Ground truth (native Egyptian listener, Dr. Ahmed): of the five ElevenLabs test clips only 1 and 5 sounded right.
Clip-level rule used here: a clip "passes" when the tool raises no `suspect` pronunciation flag on it.
This is tiny, noisy ground truth (5 clips, one listener, reasons for 2/3 unknown): see calibration.json["caveats"].
"""
import os
import time

from . import listen as L
from . import signal as sg
from .common import CALIBRATION_FILE, CLIPS_DIR, ROOT, UserError, jdump, load_json, log

T1 = "كل دقيقة بتفرق. ما تسوقش بنفسك."
T2 = "جلطة في المخ، وجمعية، وحاجة، وجرام."

CLIPS = [
    dict(file="1_line1_raw_Hefnyz.mp3", text=T1, human="right", note="plain Arabic, voice Hefnyz"),
    dict(file="2_line1_raw_Hefny.mp3", text=T1, human="not chosen", note="same text, other cloned voice (Hefny); reason unknown"),
    dict(file="3_line1_IPA_Hefnyz.mp3", text=T1, human="not chosen", note="same sentence typed as IPA; reason unknown"),
    dict(file="4_line2_raw_Hefnyz.mp3", text=T2, human="not chosen", note="plain Arabic ج (probably [dʒ])"),
    dict(file="5_line2_IPA_Hefnyz.mp3", text=T2, human="right", note="IPA ɡ typed for each ج word"),
]
# word-level labels are INFERRED from the clip-level human verdict (circular; see caveats)
WORD_LABELS = {("4_line2_raw_Hefnyz.mp3", "جلطة"): "dzh", ("4_line2_raw_Hefnyz.mp3", "وجمعية،"): "dzh", ("4_line2_raw_Hefnyz.mp3", "وحاجة،"): "dzh",
               ("4_line2_raw_Hefnyz.mp3", "وجرام."): "g", ("5_line2_IPA_Hefnyz.mp3", "جلطة"): "g", ("5_line2_IPA_Hefnyz.mp3", "وجمعية،"): "g",
               ("5_line2_IPA_Hefnyz.mp3", "وحاجة،"): "g", ("5_line2_IPA_Hefnyz.mp3", "وجرام."): "g"}

CAVEATS = [
    "Ground truth is 5 clips and one listener ('1 and 5 sounded right'); the reason clips 2 and 3 were rejected is unknown.",
    "Word-level labels (which ج was [g] or [dʒ]) are inferred from the clip-level verdict plus the model's own reading: circular, not independent.",
    "Signal thresholds were fitted on the same 8 events (4 [g] vs 4 [dʒ]); the margin on clip 5 'جلطة' is thin (12 ms of frication vs the 14 ms limit).",
    "The phone model never emits [ʔ], so ق can only be excluded (velar/uvular stop read), never confirmed, unless --deep is used.",
    "The 'تسوقش' flag on clip 3 rests on Whisper dropping the ق: one clip, an ASR-side cue, not an acoustic measurement.",
    "Clip 2 (other voice) is NOT reproduced: the tool raises no suspect flag on it, so a human-audible fault there is invisible to these measurements.",
]


def _clip_numbers(r):
    items = []
    for it in r["items"]:
        ev = it.get("evidence", {})
        d = dict(rule=it["rule"], word=it["word"], asr_word=it.get("asr_word"), verdict=it["verdict"], t0=it["t0"], t1=it["t1"])
        if it["check"] == "jeem":
            d.update(P_g=ev.get("P_g"), P_dzh=ev.get("P_dzh"), phone_reading=ev.get("phone_reading"), signal=ev["signal"]["verdict"])
        else:
            d.update(phones=ev.get("phones"), velar_tokens=ev.get("velar_uvular_tokens"), asr_keeps_qaf=ev.get("asr_keeps_qaf"))
        items.append(d)
    return items


def run_clips(fresh=False):
    out = []
    for c in CLIPS:
        p = os.path.join(CLIPS_DIR, c["file"])
        if not os.path.exists(p):
            raise UserError(f"calibration clip missing: {p}")
        r = L.listen(p, text=c["text"], out=os.path.join(ROOT, "out", "selftest", c["file"].split("_")[0]), no_cache=fresh)
        cnt = r["counts"]
        tool = "passes" if cnt["suspect"] == 0 else "flagged"
        human_ok = c["human"] == "right"
        out.append(dict(file=c["file"], human=c["human"], note=c["note"], suspect=cnt["suspect"], unknown=cnt["unknown"], ok=cnt["ok"],
                        tool=tool, matches_human=(tool == "passes") == human_ok, items=_clip_numbers(r)))
    return out


def _separation(clips):
    g, d = [], []
    for c in clips:
        for it in c["items"]:
            lab = WORD_LABELS.get((c["file"], it["word"]))
            if it["rule"] == "jeem_g" and lab:
                (g if lab == "g" else d).append((c["file"][:1], it["word"], it))
    return dict(
        g_labelled=[dict(clip=a, word=w, P_g=i["P_g"], P_dzh=i["P_dzh"], signal=i["signal"]) for a, w, i in g],
        dzh_labelled=[dict(clip=a, word=w, P_g=i["P_g"], P_dzh=i["P_dzh"], signal=i["signal"]) for a, w, i in d],
        min_P_g_among_g=min((i["P_g"] for _, _, i in g), default=None),
        max_P_g_among_dzh=max((i["P_g"] for _, _, i in d), default=None),
        min_P_dzh_among_dzh=min((i["P_dzh"] for _, _, i in d), default=None),
        max_P_dzh_among_g=max((i["P_dzh"] for _, _, i in g), default=None))


def _ipa_path_check():
    """clip 5 was generated from a script typed with IPA. Feed that IPA script itself (not the plain Arabic) and check that no ج word
    is silently dropped: all four ج words must be checked and no IPA segment may stay unmapped."""
    try:
        t = "جلطة في المخ، و/ɡamʕeˈjja/، و/ˈħaːɡa/، و/ɡraːm/."
        r = L.listen(os.path.join(CLIPS_DIR, "5_line2_IPA_Hefnyz.mp3"), text=t, out=os.path.join(ROOT, "out", "selftest", "5_ipatext"),
                     write=False)
        n_j = sum(1 for i in r["items"] if i["rule"] == "jeem_g")
        unm = [w for w in r.get("warnings", []) if w["kind"] == "ipa_unmapped"]
        okk = n_j == 4 and not unm
        return (f"IPA-typed script path (clip 5, script with /ɡamʕeˈjja/ etc.): {n_j} ج words checked (expected 4), "
                f"{'no' if not unm else 'SOME'} unmapped IPA segments -> {'OK' if okk else 'FAIL'}")
    except Exception as e:
        return f"IPA-typed script path: could not run ({type(e).__name__}: {e})"


def selftest(write=False, fresh=False):
    t0 = time.time()
    th = L.merged_thresholds()
    clips = run_clips(fresh)
    n_ok = sum(1 for c in clips if c["matches_human"])
    print("")
    print("avwatch selftest: 5 ElevenLabs test clips, human verdict (Dr. Ahmed: only 1 and 5 sounded right) vs the tool")
    print("rule: a clip 'passes' when the tool raises no SUSPECT pronunciation flag on it")
    print("")
    print(f"{'clip':<26}{'human':<12}{'tool':<9}{'suspect':>8}{'unknown':>8}{'ok':>4}  reproduces?")
    for c in clips:
        print(f"{c['file']:<26}{c['human']:<12}{c['tool']:<9}{c['suspect']:>8}{c['unknown']:>8}{c['ok']:>4}  {'YES' if c['matches_human'] else 'NO'}")
    print("")
    for c in clips:
        for it in c["items"]:
            if it["verdict"] == "suspect":
                extra = (f"P_g={it['P_g']} P_dzh={it['P_dzh']} signal={it['signal']}" if it["rule"] == "jeem_g" else f"ASR wrote «{it['asr_word']}»")
                print(f"  clip {c['file'][0]} SUSPECT {it['rule']} «{it['word']}» @{it['t0']:.2f}s  {extra}")
    sep = _separation(clips)
    print("")
    print(f"ج phone separation on the clips: [g]-labelled min P(ɡ) = {sep['min_P_g_among_g']}, [dʒ]-labelled max P(ɡ) = {sep['max_P_g_among_dzh']}; "
          f"[dʒ]-labelled min P(dʒ) = {sep['min_P_dzh_among_dzh']}, [g]-labelled max P(dʒ) = {sep['max_P_dzh_among_g']}")
    ref = load_json(CALIBRATION_FILE)
    drift = []
    if ref and not write:
        old = {(c["file"], i["word"], i["rule"]): i for c in ref.get("clips", []) for i in c["items"]}
        for c in clips:
            for i in c["items"]:
                o = old.get((c["file"], i["word"], i["rule"]))
                if o and o.get("verdict") != i["verdict"]:
                    drift.append(f"clip {c['file'][0]} «{i['word']}» {i['rule']}: verdict {o['verdict']} (calibration.json) -> {i['verdict']} now")
                elif o and i.get("P_g") is not None and abs((o.get("P_g") or 0) - i["P_g"]) > 0.05:
                    drift.append(f"clip {c['file'][0]} «{i['word']}»: P(ɡ) {o['P_g']} -> {i['P_g']}")
        print("")
        print("drift against calibration.json: " + ("none" if not drift else ""))
        for d in drift:
            print("  " + d)
    ipa_line = _ipa_path_check()
    print("")
    print(ipa_line)
    n_pass_all = sum(1 for c in CLIPS if c["human"] == "right")
    n_flag_all = 5 - n_pass_all
    print("")
    print(f"baselines (no measurement at all): 'pass every clip' matches the human on {n_pass_all}/5, 'flag every clip' on {n_flag_all}/5; "
          f"the tool matches on {n_ok}/5")
    print("HOW MUCH THIS PROVES: little. 5 clips, one listener, reasons for 2 and 3 unknown; the ج thresholds were fitted on these same clips "
          "(word labels inferred from the tool's own reading), so agreement here is not independent evidence. The tool does NOT reproduce "
          "clip 2" + ("" if not clips[1]["matches_human"] else " (it is flagged here, check why)") + ": a clean report must never be read as 'sounds fine'.")
    summary = f"reproduces the human verdict on {n_ok}/5 clips (1 and 5 pass; 3 and 4 flagged" + \
              ("; 2 NOT reproduced: no suspect flag raised)" if not clips[1]["matches_human"] else "; 2 flagged)")
    print("")
    print("RESULT: " + summary)
    print(f"({time.time() - t0:.0f} s)")
    if write:
        cal = dict(version=1, generated=time.strftime("%Y-%m-%d %H:%M:%S"),
                   ground_truth="Dr. Ahmed Awad, native Egyptian listener: of five clips only 1 and 5 sounded right",
                   thresholds=dict(phone=th["phone"], deep=th["deep"], signal=dict(sg.TH)),
                   clips=clips, separation=sep, result=summary, caveats=CAVEATS)
        jdump(cal, CALIBRATION_FILE)
        print(f"wrote {CALIBRATION_FILE}")
    return 0 if n_ok >= 4 else 1
