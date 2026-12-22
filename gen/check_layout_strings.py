#!/usr/bin/env python3
"""check_layout_strings.py PACK [--layout layouts/layout_PACK.json]
Every on-screen string of a layout (rows: text/label/badge, bars labels, band text) must come from the pack (shorts-batch-1.json): each text line
(split at \\n) must occur, after normalisation (spaces, punctuation, diacritics, tatweel, alef/ya/ta-marbuta variants, digits), inside some string value of the pack entry.
Exit 1 and list the strings that are NOT in the pack.  (The gen block - tag, footer, credential - is fixed text and is not checked here.)"""
import json, re, sys, unicodedata, argparse
ap = argparse.ArgumentParser(); ap.add_argument("pack"); ap.add_argument("--layout")
a = ap.parse_args()
lay = json.load(open(a.layout or "/home/user/shorts/gen/layouts/layout_%s.json" % a.pack, encoding="utf-8"))
packs = json.load(open("/home/user/shorts/shorts-batch-1.json", encoding="utf-8"))
P = next(p for p in packs if p["id"] == a.pack)
AD = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
def norm(s):
    s = unicodedata.normalize("NFKC", str(s)).translate(AD)
    s = re.sub("[\u064b-\u065f\u0670\u0640]", "", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    s = s.lower()
    return re.sub(r"[\W_]+", "", s)
corpus = []
def walk(x):
    if isinstance(x, dict):
        for v in x.values(): walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
    elif isinstance(x, str): corpus.append(norm(x))
walk(P)
big = "|".join(corpus)
bad = []
def chk(where, s):
    for ln in str(s).split("\n"):
        n = norm(ln)
        if n and n not in big: bad.append((where, ln))
def walk_row(where, r):
    for k in ("text", "label", "badge", "sub", "caption"):
        if k in r and isinstance(r[k], str): chk("%s.%s" % (where, k), r[k])
    if "bars" in r:
        for i, b in enumerate(r["bars"] if isinstance(r["bars"], list) else r["bars"].values()):
            if isinstance(b, dict):
                for k in ("label", "text", "value", "caption", "unit"):
                    if k in b and isinstance(b[k], (str, int, float)): chk("%s.bars[%d].%s" % (where, i, k), b[k])
for b in lay["beats"]:
    for i, r in enumerate(b.get("rows", [])): walk_row("beat%s.row%d" % (b["beat"], i), r)
    if b.get("band"): walk_row("beat%s.band" % b["beat"], b["band"])
if bad:
    print("NOT FOUND IN THE PACK (%d):" % len(bad))
    for w, s in bad: print("  %-22s %r" % (w, s))
    sys.exit(1)
print("check_layout_strings %s: every on-screen string is in the pack" % a.pack)
