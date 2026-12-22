#!/usr/bin/env python3
"""slice_clips.py PACK AVATAR.mp4 OUTDIR [--lines-json FILE]
Cut the ONE continuous HeyGen avatar video of a pack into the per-line clips that the finish pipeline expects.
Cut points = the audio cut points of clone/PACK/lines/meta.json (the same windows the per-line WAVs were cut with), so audio and picture of each clip belong together.
Writes OUTDIR/clipNN.mp4 (NN = pack line number) and OUTDIR/clips.list (paths in lines-file order)."""
import json, os, subprocess, sys

def main():
    pack, avatar, out = sys.argv[1], sys.argv[2], sys.argv[3]
    lines_json = f"/home/user/shorts/recording/{pack}/lines_{pack}.json"
    if "--lines-json" in sys.argv:
        lines_json = sys.argv[sys.argv.index("--lines-json") + 1]
    meta = json.load(open(f"/home/user/shorts/clone/{pack}/lines/meta.json"))
    lines = json.load(open(lines_json, encoding="utf-8"))
    os.makedirs(out, exist_ok=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", avatar]).decode().strip())
    paths = []
    for l in lines:
        n = l["n"]; m = meta[str(n)]
        s, e = float(m["src_start"]), min(float(m["src_end"]), dur)
        o = os.path.join(out, "clip%02d.mp4" % n)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", avatar, "-ss", "%.3f" % s, "-t", "%.3f" % (e - s),
                        "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "25",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", o], check=True)
        paths.append(o)
        print("line %2d  %.3f -> %.3f  (%.3f s)  %s" % (n, s, e, e - s, o))
    open(os.path.join(out, "clips.list"), "w").write("\n".join(paths) + "\n")
    print("wrote", os.path.join(out, "clips.list"))

main()
