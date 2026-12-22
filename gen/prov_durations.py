#!/usr/bin/env python3
"""prov_durations.py PACK OUT.json - PROVISIONAL per-line durations (seconds, x1.1 retime, whole 30 fps frames) from clone/PACK/lines/meta.json,
for planning/verifying a layout before the avatar video exists.  The real durations come from build_gen.sh step 2 (finish_s04.py --analyze-only)."""
import json, sys
pack, out = sys.argv[1], sys.argv[2]
m = json.load(open("/home/user/shorts/clone/%s/lines/meta.json" % pack, encoding="utf-8"))
ks = sorted(m, key=lambda k: int(k))
fr = []
for k in ks:
    d = m[k]
    dur = float(d.get("duration") or (d["src_end"] - d["src_start"]))
    fr.append(max(1, round(dur / 1.1 * 30)))
json.dump({"fps": 30, "frames": fr, "durations": [round(f / 30, 4) for f in fr], "total": round(sum(fr) / 30, 4), "provisional": True}, open(out, "w"), indent=1)
print("wrote %s: %d lines, %.2f s" % (out, len(fr), sum(fr) / 30))
