#!/usr/bin/env python3
"""plan_timeline_s04.py (anim_v2) - turn the per-line clip durations of S04 into timeline_s04.json for the overlay engine.

anim_v2 = the 12-LINE version: the lines file may leave out some of the pack's line numbers (final video: n = 1,3,4,5,6,7,8,9,10,13,14,15; lines 2, 11 and
12 are removed). Line numbers stay the pack's numbers (n), only the PRESENT ones get a clip / a time. A beat whose lines are all absent is dropped (b4b);
every other beat keeps only its present lines; the 'hook' panel runs from the end of the question card to the start of the next present line.

  plan_timeline_s04.py [--durations d1,...,dN | durations.json] [--tail 1.5] [--gap 0.0] [--hook-card 1.5]
                       [--lines /home/user/shorts/s04/finish/lines_S04_final.json] [--out timeline_s04.json]

  --durations  one clip duration in seconds per line of the lines file, in file order (12 for the final video). Either a comma list or a JSON file holding a list
               of numbers (or an object with "durations": [...]). Default = PROVISIONAL: the approxSeconds of the lines file.
  --tail       seconds the end card is held after the last line (the presenter video must be held / padded by the finishing stage for the same time).
  --gap        seconds of silence inserted between clips (default 0 = hard cuts, like the blood-pressure Short); the previous beat is extended over it.
  --hook-card  length of the graphic-first opening question card (pack: the avatar enters at about 1.5 s); clamped to line 1's length - 0.25 s.

Beat -> line mapping (the pack has 5 beats; two of them are split in two engine beats so that the graphics follow the speech):

  engine beat  scene   mode   pack beat  lines    what is on screen
  hookq        hookq   full   1          1        typed question card + neutral Ramadan marker (calendar + 'رمضان'; no timing claim) (0 .. hook-card); drawn from frame 0
  hook         hook    panel  1          1(-2)    the Ramadan marker beside the presenter + the question in the band (until the next present line starts)
  b2           b2      panel  2          3-5      three typed lines + 'المصدر: Diabetes Canada'                      (footer starts here)
  b3           b3      panel  3          6-7      goal line + pill-box / meal-plate / glucose-meter icons
  b4a          b4a     panel  4          8-10     low sugar OR high-sugar symptoms -> 'تفطر + مساعدة طبية فورا'
  b4b          b4b     full   4          11-12    (REMOVED in anim_v2: lines 11-12 are not spoken; the beat is dropped when they are absent)
  b5           b5      panel  5          13-14    'ماتغيّرش دواك لوحدك' + 'اسأل دكتورك:' + first question + static emergency line (text only, not spoken)
  end          end     full   5          15+tail  recap card (both questions), credential lower third (last 4 s only), emergency line, sources

Every beat boundary is a line boundary (the speech is the clock). Inside a beat the scenes place events at "line n, fraction f", so a new set of durations only
needs this script to be re-run. timeline_s04.json also carries footerFrom (start of beat 2) and credentialFrom (last 4 s of the whole video, but not before
0.15 s into the end beat).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LINES_JSON = "/home/user/shorts/s04/finish/lines_S04_final.json"
FPS = 30

# id, scene, mode, pack beat, first line, last line, progress step (1..5)
BEATS = [
    ("hookq", "hookq", "full", 1, 1, 1, 1),
    ("hook", "hook", "panel", 1, 1, 2, 1),
    ("b2", "b2", "panel", 2, 3, 5, 2),
    ("b3", "b3", "panel", 3, 6, 7, 3),
    ("b4a", "b4a", "panel", 4, 8, 10, 4),
    ("b4b", "b4b", "full", 4, 11, 12, 4),
    ("b5", "b5", "panel", 5, 13, 14, 5),
    ("end", "end", "full", 5, 15, 15, 5),
]


def r3(x):
    return round(x + 0.0, 3)


def load_lines(path):
    lines = json.load(open(path, encoding="utf-8"))
    ns = [l["n"] for l in lines]
    if ns != sorted(set(ns)) or not ns or ns[0] != 1 or ns[-1] != 15 or any(n < 1 or n > 15 for n in ns):
        raise ValueError("%s: line numbers must be unique, ascending, within 1..15, and include 1 (hook) and 15 (end card); got %s" % (path, ns))
    return lines


def plan(durations, lines, gap=0.0, tail=0.0, hook_card=1.5, provisional=False):
    if len(durations) != len(lines):
        raise ValueError("need exactly %d clip durations (one per line of the lines file: n = %s), got %d" % (len(lines), ",".join(str(l["n"]) for l in lines), len(durations)))
    if any(d <= 0 for d in durations):
        raise ValueError("clip durations must be positive")
    if gap < 0 or tail < 0:
        raise ValueError("--gap and --tail must be >= 0")
    # clip / line times (clips in lines-file order, keyed by the pack's line number n)
    clips, t = [], 0.0
    for l, d in zip(lines, durations):
        clips.append({"n": l["n"], "start": r3(t), "end": r3(t + d)})
        t += d + gap
    total = r3(clips[-1]["end"] + tail)
    ls = {c["n"]: c for c in clips}
    present = set(ls)

    # every engine beat must sit inside one pack beat (checked against the lines file); a beat keeps only its present lines, a beat without any is dropped
    pack_of = {l["n"]: l["beat"] for l in lines}
    kept = []
    for bid, scene, mode, pb, a, z, step in BEATS:
        ns = [n for n in range(a, z + 1) if n in present]
        for n in ns:
            if pack_of[n] != pb:
                raise ValueError("beat %s: line %d belongs to pack beat %d, not %d (lines file changed?)" % (bid, n, pack_of[n], pb))
        if ns:
            kept.append((bid, scene, mode, pb, ns, step))
    dropped = [b[0] for b in BEATS if b[0] not in [k[0] for k in kept]]
    ids = [k[0] for k in kept]
    for need in ("hookq", "hook", "b2", "end"):
        if need not in ids:
            raise ValueError("beat %s has no present line - the lines file must keep at least line 1 (hook), one line of 3-5 (b2) and line 15 (end)" % need)

    t1 = min(hook_card, ls[1]["end"] - ls[1]["start"] - 0.25)
    t1 = r3(max(t1, 0.8))
    t1 = min(t1, r3(ls[1]["end"] - 0.1))              # never past the end of line 1 (very short line 1)

    first_after_hook = kept[2][4][0]                    # first present line after the hook beats (line 3 in the final video)
    beats = []
    for k, (bid, scene, mode, pb, ns, step) in enumerate(kept):
        if bid == "hookq":
            s, e = 0.0, t1
        elif bid == "hook":
            s, e = t1, ls[first_after_hook]["start"]
        else:
            s = ls[ns[0]]["start"]
            e = total if k + 1 == len(kept) else ls[kept[k + 1][4][0]]["start"]
        b = {"id": bid, "scene": scene, "mode": mode, "start": r3(s), "end": r3(e), "packBeat": pb, "step": step, "of": 5,
             "lines": [{"n": n, "start": ls[n]["start"], "end": ls[n]["end"]} for n in ns]}
        if bid == "hookq":
            b["instant"] = True                       # graphic-first: fully drawn from frame 0, no entrance animation
        beats.append(b)
    foot = [b for b in beats if b["id"] == "b2"][0]["start"]
    cred = r3(max(total - 4.0, beats[-1]["start"] + 0.15))
    return {
        "project": "s04", "fps": FPS, "width": 1080, "height": 1920, "duration": total, "tail": tail, "gap": gap,
        "provisional": provisional, "hookCard": t1, "footerFrom": foot, "credentialFrom": cred,
        "removedBeats": dropped, "removedLines": [n for n in range(1, 16) if n not in present],
        "clips": clips,
        "lines": [{"n": l["n"], "packBeat": l["beat"], "ar": l["ar"], "en": l["en"], "start": ls[l["n"]]["start"], "end": ls[l["n"]]["end"]} for l in lines],
        "beats": beats,
    }


def parse_durations(arg):
    if os.path.isfile(arg):
        j = json.load(open(arg))
        if isinstance(j, dict):
            j = j.get("durations") or j.get("clips")
        return [float(x if not isinstance(x, dict) else x.get("duration", x.get("dur"))) for x in j]
    return [float(x) for x in arg.split(",") if x.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--durations", help="one clip duration (s) per line of the lines file, comma-separated, or a JSON file (default: PROVISIONAL approxSeconds of the lines file)")
    ap.add_argument("--tail", type=float, default=1.5, help="seconds to hold the end card after the last line (default 1.5)")
    ap.add_argument("--gap", type=float, default=0.0, help="seconds of silence between clips (default 0.0 = hard cuts)")
    ap.add_argument("--hook-card", type=float, default=1.5, help="seconds of the graphic-first opening question card (default 1.5)")
    ap.add_argument("--lines", default=LINES_JSON, help="lines file (the pack lines that are spoken; beat -> line mapping, approxSeconds). Default: the 12-line lines_S04_final.json")
    ap.add_argument("--out", default=os.path.join(HERE, "timeline_s04.json"))
    a = ap.parse_args()
    try:
        lines = load_lines(a.lines)
        prov = not a.durations
        durs = [float(l["approxSeconds"]) for l in lines] if prov else parse_durations(a.durations)
        tl = plan(durs, lines, a.gap, a.tail, a.hook_card, prov)
    except (ValueError, OSError, KeyError) as e:
        sys.exit("plan_timeline_s04.py: " + str(e))
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(tl, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("wrote %s: %d beats, duration %.3f s (%d frames at %d fps)%s" % (a.out, len(tl["beats"]), tl["duration"], int(round(tl["duration"] * tl["fps"])), tl["fps"],
                                                                         "  [PROVISIONAL timing from approxSeconds]" if prov else ""))
    print("  removed lines %s, dropped beats %s" % (tl["removedLines"], tl["removedBeats"]))
    print("  footer from %.3f s (beat 2), credential lower third from %.3f s (last 4 s)" % (tl["footerFrom"], tl["credentialFrom"]))
    for b in tl["beats"]:
        print("  %-6s %-5s %7.3f -> %7.3f  pack beat %d  lines %s" % (b["id"], b["mode"], b["start"], b["end"], b["packBeat"], ",".join(str(l["n"]) for l in b["lines"])))


if __name__ == "__main__":
    main()
