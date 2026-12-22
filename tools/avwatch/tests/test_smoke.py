"""Smoke tests.  Run:  venv/bin/python -m unittest discover -s tests -v
Fast tests (no models) always run; model tests (Whisper + wav2vec2, ~1 min the first time, cached afterwards) are skipped when
AVWATCH_FAST=1."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
CLIPS = os.path.join(ROOT, "calibration", "clips")
T2 = "جلطة في المخ، وجمعية، وحاجة، وجرام."
FAST = os.environ.get("AVWATCH_FAST") == "1"


def cli(*args):
    py = os.path.join(ROOT, "venv", "bin", "python")
    return subprocess.run([py if os.path.exists(py) else sys.executable, os.path.join(ROOT, "avwatch.py"), *args], capture_output=True, text=True)


class FastTests(unittest.TestCase):
    def test_rules_file_and_matching(self):
        from avlib import rules
        rl = rules.load_rules()
        ids = {r["id"] for r in rl["rules"]}
        self.assertTrue({"jeem_g", "qaf_glottal", "tisuqsh_dont_drive"} <= ids)
        m = lambda w: {r["id"] for r in rules.rules_for_word(rl, w)}
        self.assertEqual(m("جلطة"), {"jeem_g"})
        self.assertEqual(m("تسوقش"), {"tisuqsh_dont_drive"})        # homograph supersedes the plain qaf rule
        self.assertEqual(m("دقيقة"), {"qaf_glottal"})
        self.assertEqual(m("القرآن"), set())                      # MSA word exempt from the colloquial-ق rule
        self.assertEqual(m("كتاب"), set())

    def test_expected_parsing_and_alignment(self):
        from avlib import expected as E
        exp = E.load_expected(text="كل دقيقة بتفرق.\nما تسوقش بنفسك.")
        words = E.expected_words(exp)
        self.assertEqual(len(words), 6)
        asr = [[0, 1, "كل", 1], [1, 2, "دقيقة", 1], [2, 3, "بتفرق", 1], [3, 4, "ما", 1], [4, 5, "تسوش", 1], [5, 6, "بنفسك", 1]]
        mp = E.align(words, asr)
        self.assertEqual(mp, {i: i for i in range(6)})
        ag = E.agreement(words, asr, mp)
        self.assertAlmostEqual(ag["exact"], 5 / 6, places=2)

    def test_user_errors_are_one_line_no_traceback(self):
        for args in (["listen", "/nonexistent/x.mp3"], ["watch", "/nonexistent/x.mp4"], ["listen", ROOT], ["listen", __file__]):
            r = cli(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertNotIn("Traceback", r.stderr)
            last = r.stderr.strip().splitlines()[-1]
            self.assertTrue(last.startswith("avwatch: error:"), r.stderr)

    def test_refuses_to_write_into_source_folders(self):
        r = cli("listen", os.path.join(CLIPS, "5_line2_IPA_Hefnyz.mp3"), "--out", "/home/user/shorts/clone/zz")
        self.assertEqual(r.returncode, 2)
        self.assertIn("refusing to write", r.stderr)

    def test_out_guard_resolves_symlinks_and_does_not_create_dirs(self):
        # uses a throw-away stand-in for the protected folders: never touches the real ones
        from avlib import common
        with tempfile.TemporaryDirectory() as d:
            prot = os.path.join(d, "prot")
            os.makedirs(prot)
            os.symlink(prot, os.path.join(d, "lnk"))
            old = common.PROTECTED
            common.PROTECTED = [prot]
            try:
                for bad in (prot, os.path.join(prot, "a"), os.path.join(d, "lnk"), os.path.join(d, "lnk", "new"),
                            os.path.join(d, "lnk", "..", "lnk", "x")):
                    with self.assertRaises(common.UserError, msg=bad):
                        common.check_out_dir(bad)
                self.assertEqual(os.listdir(prot), [])                       # nothing was created by the refused calls
                o = os.path.join(d, "o")
                os.makedirs(o)
                os.symlink(prot, os.path.join(o, "png"))                       # pre-made sub-folder that points into it
                with self.assertRaises(common.UserError):
                    common.check_out_subdir(o, "png")
                ok = common.check_out_dir(os.path.join(d, "fine", "x"))
                self.assertTrue(os.path.isdir(ok))
            finally:
                common.PROTECTED = old

    def test_ipa_script_is_mapped_and_unmapped_segments_are_reported(self):
        from avlib import expected as E
        e = E.load_expected(text="جلطة في المخ، و/ɡamʕeˈjja/، و/ˈħaːɡa/، و/ɡraːm/، و/qwxyz/.")
        words = [w["word"] for w in E.expected_words(e)]
        for w in ("وجمعية،", "وحاجة،", "وجرام،"):
            self.assertIn(w, words)
        self.assertEqual([u["segment"] for u in e["ipa_unresolved"]], ["/qwxyz/"])      # reported, not silently dropped
        self.assertEqual(len(e["ipa_resolved"]), 3)
        # same result when the script is a copy without its sibling *_el_report.json
        with tempfile.TemporaryDirectory() as d:
            src = "/home/user/shorts/clone/el/S09_el.txt"
            if os.path.exists(src):
                dst = os.path.join(d, "S09_el.txt")
                shutil.copy(src, dst)
                a = E.load_expected(src)
                b = E.load_expected(dst)
                self.assertEqual(len(E.expected_words(a)), len(E.expected_words(b)))
                self.assertEqual(b["ipa_unresolved"], [])
                self.assertTrue(b["notes"])                                           # tells the reader the report was missing

    def test_gap_location_trim_gate_and_triage(self):
        from avlib import expected as E, listen as L
        exp = E.load_expected(text="بيجيب السكر بالسكري")
        words = E.expected_words(exp)
        asr = [[0.0, 0.5, "بإيه", 0.9], [0.9, 1.4, "السكر", 0.9], [1.5, 2.0, "بالسكري", 0.9]]
        mp = E.align(words, asr)
        self.assertNotIn(0, mp)                                                           # strict alignment cannot match it
        g = E.locate_gaps(words, asr, mp, 2.5)
        self.assertEqual(g[0]["asr_idx"], 0)                                              # located by position between neighbours
        asr2 = [[1.0, 1.5, "السكر", 0.9], [1.6, 2.0, "بالسكري", 0.9]]
        g2 = E.locate_gaps(words, asr2, E.align(words, asr2), 2.5)
        self.assertIsNone(g2[0]["asr_idx"])                                               # no ASR word at all: audio gap window
        self.assertTrue(0.0 <= g2[0]["t0"] < g2[0]["t1"] <= 1.0)
        a, b, note = L.trim_to_speech(7.78, 8.6, [[7.95, 8.31]])                          # S09 «الرقم»: previous word's tail
        self.assertAlmostEqual(a, 8.31)
        self.assertEqual(b, 8.6)
        self.assertIsNotNone(note)
        a, b, note = L.trim_to_speech(1.0, 2.0, [[1.45, 1.6]])                             # a silence far from the edges is left alone
        self.assertEqual((a, b, note), (1.0, 2.0, None))
        keep, warns, drop = L.gate_transcript([[0, 1, "اشتركوا", 0.9], [1, 2, "في", 0.9], [2, 3, "القناة", 0.9]], [], 3.0, None)
        self.assertEqual(keep, [])
        self.assertEqual(warns[0]["kind"], "no_speech")
        keep, warns, drop = L.gate_transcript([[0.0, 1.0, "كلمة", 0.9], [3.0, 4.0, "شكرا", 0.9]], [(0.0, 1.2)], 4.0, None)
        self.assertEqual(len(keep), 1)
        self.assertEqual(drop, [1])
        mk = lambda v, c: dict(verdict=v, check=c, evidence={})
        self.assertLess(L.triage_rank(mk("unknown", "jeem")), L.triage_rank(mk("unknown", "qaf")))
        self.assertEqual(L.triage_rank(mk("suspect", "qaf")), 0)
        self.assertEqual(L.triage_rank(mk("ok", "jeem")), 3)

    def test_report_renders_with_no_expected_words(self):
        # an expected script with no words used to crash the summary (agreement exact=None)
        from avlib import expected as E
        ag = E.agreement([], [], {})
        self.assertIsNone(ag["exact"])

    def test_signal_tracks_on_synthetic_audio(self):
        import numpy as np
        from avlib import signal as sg
        y = np.zeros(sg.SR, np.float32)
        rng = np.random.default_rng(0)
        y[8000:9000] = 0.3 * rng.standard_normal(1000)          # a noise burst
        T = sg.tracks(y)
        self.assertIn("hf_ratio", T)
        runs = sg.noise_runs(T, 0.3, 0.5)
        self.assertTrue(len(runs) >= 1)

    def test_silent_audio_and_missing_expect(self):
        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "s i l e n t.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "2", wav], check=True)
            r = cli("listen", wav, "--out", os.path.join(d, "o"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("silent", open(os.path.join(d, "o", "report.md"), encoding="utf-8").read())
            r = cli("listen", wav, "--out", os.path.join(d, "o2"), "--expect", os.path.join(d, "missing.txt"))
            self.assertEqual(r.returncode, 2)
            self.assertIn("not found", r.stderr)

    def test_watch_synthetic_video_without_audio(self):
        with tempfile.TemporaryDirectory() as d:
            mp4 = os.path.join(d, "فيديو تجربة.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25", "-t", "2", "-pix_fmt", "yuv420p", mp4], check=True)
            r = cli("watch", mp4, "--out", os.path.join(d, "o"), "--no-ocr")
            self.assertEqual(r.returncode, 0, r.stderr)
            for f in ("report.md", "report.json", "contact_sheet.jpg"):
                self.assertTrue(os.path.exists(os.path.join(d, "o", f)), f)
            j = json.load(open(os.path.join(d, "o", "report.json"), encoding="utf-8"))
            self.assertEqual(j["sync"]["verdict"], "no audio")


@unittest.skipIf(FAST, "AVWATCH_FAST=1")
class ModelTests(unittest.TestCase):
    def listen(self, clip, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        r = cli("listen", os.path.join(CLIPS, clip), "--text", text, "--out", d)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertTrue(os.path.exists(os.path.join(d, "report.md")))
        return json.load(open(os.path.join(d, "report.json"), encoding="utf-8")), d

    def test_clip5_ipa_g_passes(self):
        j, d = self.listen("5_line2_IPA_Hefnyz.mp3", T2)
        self.assertEqual(j["counts"]["suspect"], 0)
        self.assertEqual(j["counts"]["ok"], 4)
        pngs = [i["png"] for i in j["items"] if i.get("png")]
        self.assertEqual(len(pngs), 4)                              # one spectrogram per ج word
        self.assertTrue(all(os.path.exists(os.path.join(d, p)) for p in pngs))
        self.assertTrue(open(os.path.join(d, "report.md"), encoding="utf-8").read().startswith("# avwatch listen"))

    def test_clip4_plain_dzh_is_flagged(self):
        j, _ = self.listen("4_line2_raw_Hefnyz.mp3", T2)
        self.assertEqual(j["counts"]["suspect"], 3)

    def test_tone_and_noise_are_not_reported_as_speech(self):
        with tempfile.TemporaryDirectory() as d:
            wav = os.path.join(d, "tone.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:r=44100", "-t", "3", wav], check=True)
            r = cli("listen", wav, "--out", os.path.join(d, "o"), "--no-cache")
            self.assertEqual(r.returncode, 0, r.stderr[-500:])
            j = json.load(open(os.path.join(d, "o", "report.json"), encoding="utf-8"))
            self.assertEqual(j["items"], [])                                              # no pronunciation item built on hallucinated text
            self.assertIn("no_speech", [w["kind"] for w in j["warnings"]])
            self.assertIn("NO SPEECH", open(os.path.join(d, "o", "report.md"), encoding="utf-8").read())

    def test_clip5_ipa_typed_script_checks_all_four_jeem_words(self):
        j, _ = self.listen("5_line2_IPA_Hefnyz.mp3", "جلطة في المخ، و/ɡamʕeˈjja/، و/ˈħaːɡa/، و/ɡraːm/.")
        self.assertEqual(sum(1 for i in j["items"] if i["rule"] == "jeem_g"), 4)
        self.assertEqual(j["counts"]["warnings"], 0)

    def test_selftest_reproduces_four_of_five(self):
        r = cli("selftest")
        self.assertIn("RESULT: reproduces the human verdict on 4/5 clips", r.stdout)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
