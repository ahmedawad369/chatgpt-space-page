"""`avwatch all`: listen + watch on one video, plus one combined report at <out>/report.md."""
import os

from . import listen as L
from . import watch as W
from .common import UserError, check_out_dir, jdump, mmss, need_file, probe, safe_stem, span


def run_all(path, expect=None, text=None, out=None, deep=False, png_all=False, ocr=True, syncnet=False, card_region=None, no_cache=False):
    path = need_file(path, "video file")
    info = probe(path)
    if not info["has_video"]:
        raise UserError(f"{os.path.basename(path)} has no video stream: use 'listen' for audio-only files")
    out = check_out_dir(out or L.default_out(path))
    wr = W.watch(path, out=out, ocr=ocr, syncnet=syncnet, card_region=card_region, no_cache=no_cache, sub="watch")
    lr = None
    if info["has_audio"]:
        lr = L.listen(path, expect=expect, text=text, out=os.path.join(out, "listen"), deep=deep, png_all=png_all, no_cache=no_cache)
    else:
        from .common import log
        log("[avwatch] video has no audio stream: listen part skipped")
    res = dict(tool="avwatch", file=path, listen=_slim(lr), watch=_slim(wr),
               flags_total=(lr["flags"] if lr else 0) + wr["n_flags"], out_dir=out)
    jdump(res, os.path.join(out, "report.json"))
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as f:
        f.write(render(res, lr, wr))
    return res


def _slim(r):
    if r is None:
        return None
    return {k: v for k, v in r.items() if k not in ("asr", "phones", "_ctx")}


def render(res, lr, wr):
    info = wr["info"]
    L_ = [f"# avwatch all: {os.path.basename(res['file'])}", ""]
    L_.append("> avwatch **measures**; it does not hear or see. Read the pictures and the numbers; every `suspect`/`unknown` is a place to look or listen. "
              "Sub-reports: `listen/report.md` (audio, pronunciation, spectrogram PNGs) and `watch/report.md` (contact sheet, face strip, sync, cuts, OCR).")
    L_.append("")
    L_.append("## Summary")
    L_.append("")
    L_.append("| item | value |")
    L_.append("|---|---|")
    L_.append(f"| file | {info['w']}x{info['h']} @ {info['fps']:.0f} fps, {info['vcodec']}, {info['duration']:.1f} s |")
    if lr:
        am, c = lr["audio"], lr["counts"]
        L_.append(f"| loudness / true peak | {am.get('lufs_integrated')} LUFS / {am.get('true_peak_dbfs')} dBTP; clipping {am.get('clip_samples', 0)} samples |")
        ag = lr["agreement"]
        L_.append("| ASR vs expected text | " + (f"exact {ag['exact']:.0%}, lenient {ag['lenient']:.0%} of {ag['n_expected']} words" if ag else "no --expect given") + " |")
        L_.append(f"| pronunciation | {c['checks']} checks: **{c['suspect']} suspect**, {c['unknown']} unknown, {c['ok']} ok; "
                  f"**read first: {c.get('priority', 0)}** (suspects and any ج/«تسوقش» not clearly ok) |")
        if c.get("warnings"):
            L_.append(f"| **input / transcript warnings** | **{c['warnings']}**: " + " ".join(f"[{w['kind']}] {w['text']}" for w in lr.get("warnings", [])) + " |")
    else:
        L_.append("| audio | none (listen skipped) |")
    L_.append(f"| lip-sync proxy | **{wr['sync']['verdict']}** ({wr['sync']['short']}) |")
    L_.append(f"| picture flags | {wr['n_flags']} warning(s) (freezes, black frames, A/V mismatch, sync) |")
    L_.append(f"| cuts | {sum(1 for c in wr['cuts'] if c['kind'] == 'cut')} picture cuts, {sum(1 for c in wr['cuts'] if c['kind'] == 'possible')} possible, {sum(1 for c in wr['cuts'] if c['kind'] == 'overlay')} graphic changes |")
    L_.append(f"| **flags total** | **{res['flags_total']}** |")
    L_.append("")
    L_.append("## Open these")
    L_.append("")
    L_.append("- `watch/contact_sheet.jpg` (one image: 24 frames, face strip, timeline), `watch/faces.jpg`, `watch/frames_big.jpg`, `watch/sync.png`")
    if lr:
        L_.append(f"- `listen/report.md` and `listen/png/` ({sum(1 for i in lr['items'] if i.get('png'))} spectrogram PNGs)")
    L_.append("")
    L_.append("![contact sheet](watch/contact_sheet.jpg)")
    L_.append("")
    L_.append("## Picture flags")
    L_.append("")
    for f in sorted(wr["flags"], key=lambda f: (f["severity"] != "warn", f["t"])) or []:
        L_.append(f"- [{f['severity']}] {mmss(f['t']) if f['t'] else 'file'}: {f['text']}")
    if not wr["flags"]:
        L_.append("- none")
    L_.append("")
    if lr:
        L_.append("## Audio flags")
        L_.append("")
        for n in lr["audio_notes"] or [dict(severity="-", text="none")]:
            L_.append(f"- [{n['severity']}] {n['text']}")
        L_.append("")
        L_.append("## Pronunciation: suspect and unknown only (all items in `listen/report.md`)")
        L_.append("")
        shown = [i for i in lr["items"] if i["verdict"] in ("suspect", "unknown")]
        if not shown:
            L_.append("- none")
        for it in sorted(shown, key=lambda i: (i["verdict"] != "suspect", i["t0"] if i["t0"] is not None else 1e9)):
            t = f"{mmss(it['t0'])}" if it["t0"] is not None else "not located"
            png = f" ([png](listen/{it['png']}))" if it.get("png") else ""
            L_.append(f"- **{it['verdict'].upper()}** {t} «{it['word']}» ({it['rule']}): {it['summary']}{png}")
        L_.append("")
    L_.append(f"Stage times: listen {lr['timings_s'] if lr else '-'}; watch {wr['timings_s']}")
    L_.append("")
    return "\n".join(L_)
