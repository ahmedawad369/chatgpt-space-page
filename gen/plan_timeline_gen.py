#!/usr/bin/env python3
"""plan_timeline_gen.py - layout_SXX.json + lines_SXX.json + real clip durations -> timeline_gen.json for the generic overlay ("project": "gen").

  plan_timeline_gen.py --layout layout_S09.json --lines lines_S09.json --durations durations.json --tail 1.5 --out timeline_gen.json

layout: { "pack": "S09", "gen": {tagAr, tagEn, footer, credential, desc}, "beats": [ {"beat": 1, "rows": [...], "band": {"kind": "src|emerg|text", "text": "..."}} ] }
  beat = the pack beat number (the "beat" field of the lines file); every pack beat has exactly one layout beat; its lines are the lines of that pack beat.
  row  = {kind, text|label+text|badge+text|bars, [line n, f fraction of that line], [static], [gold]}; without "line" the rows of a beat are spread over its lines in order.
Every beat boundary is a line boundary (the speech is the clock).  The first beat is "instant" (graphic-first, drawn from frame 0).  The last beat is held for --tail seconds.
"""
import argparse, json, math, sys

FPS = 30

def r3(x):
    return round(x + 0.0, 3)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--layout", required=True)
    ap.add_argument("--lines", required=True)
    ap.add_argument("--durations", required=True, help="durations.json of finish_s04.py --analyze-only (or a JSON list of seconds), one per line in file order")
    ap.add_argument("--tail", type=float, default=1.5)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lay = json.load(open(a.layout, encoding="utf-8"))
    lines = json.load(open(a.lines, encoding="utf-8"))
    d = json.load(open(a.durations))
    durs = d["durations"] if isinstance(d, dict) else d
    if "frames" in (d if isinstance(d, dict) else {}):
        durs = [f / FPS for f in d["frames"]]
    if len(durs) != len(lines):
        sys.exit("need %d durations, got %d" % (len(lines), len(durs)))
    clips, t = {}, 0.0
    for l, du in zip(lines, durs):
        clips[l["n"]] = {"n": l["n"], "start": r3(t), "end": r3(t + du)}
        t += du
    total = r3(t + a.tail)
    by_beat = {}
    for l in lines:
        by_beat.setdefault(l["beat"], []).append(l["n"])
    lb = {b["beat"]: b for b in lay["beats"]}
    if sorted(lb) != sorted(by_beat):
        sys.exit("layout beats %s != pack beats of the lines file %s" % (sorted(lb), sorted(by_beat)))
    order = sorted(by_beat)
    beats = []
    for k, bn in enumerate(order):
        ns = by_beat[bn]
        s = clips[ns[0]]["start"]
        e = total if k + 1 == len(order) else clips[by_beat[order[k + 1]][0]]["start"]
        lay_b = lb[bn]
        rows = []
        R = len(lay_b["rows"])
        for i, r in enumerate(lay_b["rows"]):
            r = dict(r)
            if "line" in r:
                at = {"n": r.pop("line"), "f": r.pop("f", 0.1)}
                if at["n"] not in ns:
                    sys.exit("beat %d: row %d names line %s, which is not a line of this beat %s" % (bn, i, at["n"], ns))
            else:
                li = min(int(math.floor(i * len(ns) / R)), len(ns) - 1)
                share = [j for j in range(R) if min(int(math.floor(j * len(ns) / R)), len(ns) - 1) == li]
                at = {"n": ns[li], "f": r3(0.08 + 0.4 * share.index(i) / max(len(share), 1))}
                r.pop("f", None)
            r["at"] = at
            rows.append(r)
        b = {"id": "b%d" % bn, "scene": "cards", "mode": "panel", "start": r3(s), "end": r3(e), "packBeat": bn, "step": k + 1, "of": len(order),
             "lines": [{"n": n, "start": clips[n]["start"], "end": clips[n]["end"]} for n in ns], "rows": rows}
        if lay_b.get("band"):
            bd = dict(lay_b["band"])
            if "line" in bd:                       # band appears when this spoken line reaches fraction f (default: 0.1 s into the beat)
                at = {"n": bd.pop("line"), "f": bd.pop("f", 0.0)}
                if at["n"] not in ns:
                    sys.exit("beat %d: band names line %s, which is not a line of this beat %s" % (bn, at["n"], ns))
                bd["at"] = at
            b["band"] = bd
        if k == 0:
            b["instant"] = True
        beats.append(b)
    foot = beats[1]["start"] if len(beats) > 1 else 0.0
    cred = r3(max(total - 4.0, beats[-1]["start"] + 0.15))
    tl = {"project": "gen", "pack": lay.get("pack"), "fps": FPS, "width": 1080, "height": 1920, "duration": total, "tail": a.tail, "footerFrom": foot, "credentialFrom": cred,
          "gen": lay.get("gen", {}), "clips": [clips[l["n"]] for l in lines],
          "lines": [{"n": l["n"], "packBeat": l["beat"], "ar": l["ar"], "en": l["en"], "start": clips[l["n"]]["start"], "end": clips[l["n"]]["end"]} for l in lines],
          "beats": beats}
    json.dump(tl, open(a.out, "w"), indent=1, ensure_ascii=False)
    print("wrote %s: %d beats, %.3f s (%d frames)" % (a.out, len(beats), total, round(total * FPS)))
    for b in beats:
        print("  %-4s %7.3f -> %7.3f  lines %s  rows %d" % (b["id"], b["start"], b["end"], ",".join(str(l["n"]) for l in b["lines"]), len(b["rows"])))

main()
