#!/usr/bin/env python
"""avwatch: turn audio/video into evidence a text-only reader can use.  See README.md.

  avwatch listen FILE [--expect EXPECTED] [--out DIR]
  avwatch watch  VIDEO [--out DIR]
  avwatch all    VIDEO [--expect EXPECTED] [--out DIR]
  avwatch selftest
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from avlib.common import UserError  # noqa: E402


def build_parser():
    ap = argparse.ArgumentParser(prog="avwatch", description="Evidence reports for audio and video (measures, does not hear).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, expect=False):
        p.add_argument("--out", help="output directory (default: <avwatch>/out/<file name>/)")
        p.add_argument("--no-cache", action="store_true", help="ignore cached Whisper words and phone posteriors")
        if expect:
            p.add_argument("--expect", metavar="FILE", help="expected text: .txt one script line per line, recording/SXX/lines_SXX.json, or clone/el/SXX_el.txt")
            p.add_argument("--text", help="expected text given inline (lines separated by \\n)")
            p.add_argument("--deep", action="store_true", help="also run the heavy glottal-stop model (2.2 GB download, ~4 GB RAM, slow); audio up to 60 s")
            p.add_argument("--png-all", action="store_true", help="draw a spectrogram for every checked word, not only flagged/ج/homograph words")

    p = sub.add_parser("listen", help="audio evidence report (loudness, silence, ASR vs script, phones, pronunciation rules)")
    p.add_argument("file", help="mp3 / wav / mp4 ...")
    common(p, True)
    p = sub.add_parser("watch", help="video evidence (contact sheet, face/mouth strip, lip-sync proxy, freezes, cuts, OCR)")
    p.add_argument("file", help="video file")
    common(p)
    p.add_argument("--no-ocr", action="store_true", help="skip on-screen text reading (RapidOCR, aid only)")
    p.add_argument("--syncnet", action="store_true", help="also run SyncNet on a 10 s excerpt (slow, needs models/syncnet_v2)")
    p.add_argument("--card-region", metavar="A,B", help="vertical fraction band (e.g. 0.655,0.89) where an on-screen card sits; enables card-state tracking")
    p = sub.add_parser("all", help="listen + watch + one combined report")
    p.add_argument("file", help="video file")
    common(p, True)
    p.add_argument("--no-ocr", action="store_true")
    p.add_argument("--syncnet", action="store_true")
    p.add_argument("--card-region", metavar="A,B")
    p = sub.add_parser("selftest", help="run the 5 calibration clips and print whether the tool reproduces the human verdicts")
    p.add_argument("--write-calibration", action="store_true", help="refit thresholds on the clips and rewrite calibration.json")
    p.add_argument("--fresh", action="store_true", help="recompute everything (ignore caches)")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "listen":
            from avlib import listen as L
            r = L.listen(args.file, expect=args.expect, text=args.text, out=args.out, deep=args.deep, png_all=args.png_all, no_cache=args.no_cache)
            _print_listen(r)
        elif args.cmd == "watch":
            from avlib import watch as W
            r = W.watch(args.file, out=args.out, ocr=not args.no_ocr, syncnet=args.syncnet, card_region=args.card_region, no_cache=args.no_cache)
            _print_watch(r)
        elif args.cmd == "all":
            from avlib import combined as C
            r = C.run_all(args.file, expect=args.expect, text=args.text, out=args.out, deep=args.deep, png_all=args.png_all,
                          ocr=not args.no_ocr, syncnet=args.syncnet, card_region=args.card_region, no_cache=args.no_cache)
            print(f"report: {os.path.join(r['out_dir'], 'report.md')}")
        elif args.cmd == "selftest":
            from avlib import calibrate as K
            return K.selftest(write=args.write_calibration, fresh=args.fresh)
    except UserError as e:
        print(f"avwatch: error: {e}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("avwatch: interrupted", file=sys.stderr)
        return 130
    return 0


def _print_listen(r):
    c = r["counts"]
    print(f"listen: {os.path.basename(r['file'])}  {r['duration_s']:.1f} s  flags {r['flags']} "
          f"(suspect {c['suspect']}, unknown {c['unknown']}, ok {c['ok']}, audio warnings {c['audio']}, input warnings {c.get('warnings', 0)})")
    if c.get("priority"):
        print(f"read first: {c['priority']} item(s) (suspect, or a ج/«تسوقش» that is not clearly ok)")
    for w in r.get("warnings", []):
        print(f"WARNING [{w['kind']}]: {w['text']}")
    print(f"report: {os.path.join(r['out_dir'], 'report.md')}")


def _print_watch(r):
    print(f"watch: {os.path.basename(r['file'])}  flags {r['n_flags']} warning(s), {len(r['flags']) - r['n_flags']} note(s)")
    print(f"report: {os.path.join(r['out_dir'], 'report.md')}")


if __name__ == "__main__":
    sys.exit(main())
