#!/usr/bin/env python3
"""plan_timeline_s04.py - turn the 15 per-line clip durations of S04 into timeline_s04.json for the overlay engine.

  plan_timeline_s04.py [--durations d1,...,d15 | durations.json] [--tail 1.5] [--gap 0.0] [--hook-card 1.5]
                       [--lines /home/user/shorts/recording/S04/lines_S04.json] [--out timeline_s04.json]

  --durations  the 15 clip durations in seconds, in lines_S04.json order (n = 1..15). Either a comma list or a JSON file holding a list of 15
               numbers (or an object with "durations": [...]). Default = PROVISIONAL: the approxSeconds of lines_S04.json (2.0, 4.0, 4.0, ... = 46.0 s).
  --tail       seconds the end card is held after the last line (the presenter video must be held / padded by the finishing stage for the same time).
  --gap        seconds of silence inserted between clips (default 0 = hard cuts, like the blood-pressure Short); the previous beat is extended over it.
  --hook-card  length of the graphic-first opening question card (pack: the avatar enters at about 1.5 s); clamped to line 1's length - 0.25 s.

Beat -> line mapping (the pack has 5 beats; two of them are split in two engine beats so that the graphics follow the speech):

  engine beat  scene   mode   pack beat  lines    what is on screen
  hookq        hookq   full   1          1        typed question card + calendar timeline (0 .. hook-card); drawn from frame 0
  hook         hook    panel  1          1-2      calendar timeline beside the presenter + typed hook text + 'الإرشادات الكندية' source tag
  b2           b2      panel  2          3-5      three typed lines + 'المصدر: Diabetes Canada'                      (footer starts here)
  b3           b3      panel  3          6-7      goal line + pill-box / meal-plate / glucose-meter icons
  b4a          b4a     panel  4          8-10     low sugar OR high-sugar symptoms -> 'تفطر + مساعدة طبية فورا'
  b4b          b4b     full   4          11-12    emergency card 'الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)'
  b5           b5      panel  5          13-14    'ماتغيّرش دواك لوحدك' + 'اسأل دكتورك:' + first question + static emergency line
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
LINES_JSON = "/home/user/shorts/recording/S04/lines_S04.json"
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
    if [l["n"] for l in lines] != list(range(1, 16)):
        raise ValueError("%s: expected lines n = 1..15 in order" % path)
    return lines


def plan(durations, lines, gap=0.0, tail=0.0, hook_card=1.5, provisional=False):
    if len(durations) != 15:
        raise ValueError("need exactly 15 clip durations, got %d" % len(durations))
    if any(d <= 0 for d in durations):
        raise ValueError("clip durations must be positive")
    if gap < 0 or tail < 0:
        raise ValueError("--gap and --tail must be >= 0")
    # clip / line times
    clips, t = [], 0.0
    for i, d in enumerate(durations):
        clips.append({"n": i + 1, "start": r3(t), "end": r3(t + d)})
        t += d + gap
    total = r3(clips[-1]["end"] + tail)
    ls = {c["n"]: c for c in clips}

    # every engine beat must sit inside one pack beat (checked against lines_S04.json)
    pack_of = {l["n"]: l["beat"] for l in lines}
    for bid, _, _, pb, a, z, _ in BEATS:
        for n in range(a, z + 1):
            if pack_of[n] != pb:
                raise ValueError("beat %s: line %d belongs to pack beat %d, not %d (lines_S04.json changed?)" % (bid, n, pack_of[n], pb))

    t1 = min(hook_card, ls[1]["end"] - ls[1]["start"] - 0.25)
    t1 = r3(max(t1, 0.8))

    beats = []
    for k, (bid, scene, mode, pb, a, z, step) in enumerate(BEATS):
        if bid == "hookq":
            s, e = 0.0, t1
        elif bid == "hook":
            s, e = t1, ls[3]["start"]
        else:
            s = ls[a]["start"]
            nxt = BEATS[k + 1] if k + 1 < len(BEATS) else None
            e = total if nxt is None else ls[nxt[4]]["start"]
        b = {"id": bid, "scene": scene, "mode": mode, "start": r3(s), "end": r3(e), "packBeat": pb, "step": step, "of": 5,
             "lines": [{"n": n, "start": ls[n]["start"], "end": ls[n]["end"]} for n in range(a, z + 1)]}
        if bid == "hookq":
            b["instant"] = True                       # graphic-first: fully drawn from frame 0, no entrance animation
        beats.append(b)
    foot = beats[2]["start"]
    cred = r3(max(total - 4.0, beats[-1]["start"] + 0.15))
    return {
        "project": "s04", "fps": FPS, "width": 1080, "height": 1920, "duration": total, "tail": tail, "gap": gap,
        "provisional": provisional, "hookCard": t1, "footerFrom": foot, "credentialFrom": cred,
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
    ap.add_argument("--durations", help="15 comma-separated clip durations in seconds, or a JSON file (default: PROVISIONAL approxSeconds of lines_S04.json)")
    ap.add_argument("--tail", type=float, default=1.5, help="seconds to hold the end card after the last line (default 1.5)")
    ap.add_argument("--gap", type=float, default=0.0, help="seconds of silence between clips (default 0.0 = hard cuts)")
    ap.add_argument("--hook-card", type=float, default=1.5, help="seconds of the graphic-first opening question card (default 1.5)")
    ap.add_argument("--lines", default=LINES_JSON, help="lines_S04.json (beat -> line mapping, approxSeconds)")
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
    print("  footer from %.3f s (beat 2), credential lower third from %.3f s (last 4 s)" % (tl["footerFrom"], tl["credentialFrom"]))
    for b in tl["beats"]:
        print("  %-6s %-5s %7.3f -> %7.3f  pack beat %d  lines %s" % (b["id"], b["mode"], b["start"], b["end"], b["packBeat"], ",".join(str(l["n"]) for l in b["lines"])))


if __name__ == "__main__":
    main()
