#!/usr/bin/env python3
"""plan_timeline.py - turn the 7 avatar-clip durations into timeline.json for the overlay engine.

  plan_timeline.py --durations d1,d2,d3,d4,d5,d6,d7 [--gap 0.0] [--tail 0.0] [--out timeline.json] [--step3-mode full|panel]

Clip n starts where clip n-1 ends (hard cuts; --gap adds silence between clips and the previous beat is extended to cover it).
Beats are derived from the clip times; clip 5 is split into three sub-beats at 0-38%, 38-72%, 72-100% of its duration
(STEP 4 cuff size, STEP 5 rest 5 min, STEP 6 don't talk). The split points fall inside the real speech pauses of clip 5
(measured with silencedetect on the trimmed clip: 17.21-17.45 s and 18.59-19.0 s for the 4.3333 s clip starting at 15.7 s).
Default durations are the real trimmed clip durations from finish.py (out/durations.json): 3.6667,4.2667,3.3333,4.4333,4.3333,3.1667,2.1333.
--tail SECONDS holds the end card for that long after the last clip (the presenter video must be held / padded by finish.py for the same time:
the small print needs about 3 s to be readable). The engine animates panels in during the first ~0.3 s of a beat, cross-dissolves panel to panel
cuts (no blank card), and animates out in the last ~0.2 s only before a full-frame cutaway.
"""
import argparse
import json
import os
import sys

DEFAULT_DURATIONS = [3.6667, 4.2667, 3.3333, 4.4333, 4.3333, 3.1667, 2.1333]
SPLIT = (0.38, 0.72)          # sub-beat boundaries inside clip 5

# On-screen labels (SPEC.md "Medical content that may appear on screen" / illustration brief); the scenes draw them.
LABELS = {
    "hook": "BP WRONG? 7 STEPS",
    "step1": "30 min before: no coffee, smoking, exercise",
    "step2": "Back supported, feet flat on the floor",
    "step3": "Bare arm, supported. Cuff at heart level.",
    "step4": "Use the right cuff size",
    "step5": "Rest 5 min",
    "step6": "Don't talk",
    "step7": "2 readings, 1 min apart. Write them down.",
    "end": "Save this for next time",
}


def r3(x):
    return round(x + 0.0, 3)


def plan(durations, gap=0.0, step3_mode="full", tail=0.0, split_times=None, warps=None):
    if len(durations) != 7:
        raise ValueError("need exactly 7 clip durations, got %d" % len(durations))
    if any(d <= 0 for d in durations):
        raise ValueError("clip durations must be positive")
    clips, t = [], 0.0
    for i, d in enumerate(durations):
        clips.append({"n": i + 1, "start": r3(t), "end": r3(t + d)})
        t += d + gap
    total = r3(clips[-1]["end"] + tail)

    c = clips
    c5s, c5e = c[4]["start"], c[4]["end"]
    d5 = c5e - c5s
    cut1, cut2 = r3(c5s + d5 * SPLIT[0]), r3(c5s + d5 * SPLIT[1])
    if split_times:                                   # absolute seconds from the start of clip 5 (real pauses of the recording)
        cut1, cut2 = r3(c5s + split_times[0]), r3(c5s + split_times[1])

    def beat(bid, mode, s, e, clip, step):
        return {"id": bid, "scene": bid, "mode": mode, "start": s, "end": e, "clip": clip,
                "step": step, "of": 7, "label": LABELS[bid]}

    beats = [
        beat("hook", "panel", c[0]["start"], c[1]["start"], 1, None),
        beat("step1", "panel", c[1]["start"], c[2]["start"], 2, 1),
        beat("step2", "panel", c[2]["start"], c[3]["start"], 3, 2),
        beat("step3", step3_mode, c[3]["start"], c[4]["start"], 4, 3),
        beat("step4", "panel", c5s, cut1, 5, 4),
        beat("step5", "panel", cut1, cut2, 5, 5),
        beat("step6", "panel", cut2, c5e if gap == 0 else c[5]["start"], 5, 6),
        beat("step7", "panel", c[5]["start"], c[6]["start"], 6, 7),
        beat("end", "full", c[6]["start"], total, 7, None),
    ]
    # hook ends where clip 2 starts (covers any gap); same for the others via the lines above.
    if warps:                                         # {beat id: [[authored s, beat-local s], ...]}
        for b in beats:
            if b["id"] in warps:
                b["warp"] = warps[b["id"]]
    return {"fps": 30, "width": 1080, "height": 1920, "duration": total, "tail": tail, "clips": clips, "beats": beats}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--durations", help="7 comma-separated clip durations in seconds (default %s)" % ",".join(map(str, DEFAULT_DURATIONS)))
    ap.add_argument("--gap", type=float, default=0.0, help="seconds of silence between clips (default 0.0 = hard cuts)")
    ap.add_argument("--tail", type=float, default=0.0, help="seconds to hold the end card after the last clip (default 0)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "timeline.json"))
    ap.add_argument("--step3-mode", choices=["full", "panel"], default="full", help="STEP 3 (heart-level arm) as a full cutaway (default) or a panel")
    ap.add_argument("--split-times", help="clip-5 sub-beat cut points in seconds from the start of clip 5, e.g. 1.85,3.62 (default: fractions %s)" % (SPLIT,))
    ap.add_argument("--warps", help="JSON file {beat id: [[authored s, beat-local s], ...]} (time warp so key moments land on the spoken words)")
    a = ap.parse_args()
    durs = DEFAULT_DURATIONS if not a.durations else [float(x) for x in a.durations.split(",")]
    try:
        st = [float(x) for x in a.split_times.split(",")] if a.split_times else None
        wp = json.load(open(a.warps)) if a.warps else None
        tl = plan(durs, a.gap, a.step3_mode, a.tail, st, wp)
    except ValueError as e:
        sys.exit("plan_timeline.py: " + str(e))
    with open(a.out, "w") as f:
        json.dump(tl, f, indent=2)
        f.write("\n")
    print("wrote %s: %d beats, duration %.3f s (%d frames at %d fps)" % (a.out, len(tl["beats"]), tl["duration"], int(round(tl["duration"] * tl["fps"])), tl["fps"]))
    for b in tl["beats"]:
        print("  %-6s %-5s %7.3f -> %7.3f  (clip %d)" % (b["id"], b["mode"], b["start"], b["end"], b["clip"]))


if __name__ == "__main__":
    main()
