#!/usr/bin/env python3
"""cut_pack.py SXX  -> cuts /home/user/shorts/clone/SXX/SXX_full.wav (ONE HeyGen cloned-voice read of the whole script, lines separated by [pause])
into per-line WAVs, the same way the S04 pipeline cut Dr. Awad's own memo:
  1. local Whisper (large, int8, CPU) with word timestamps -> ASR text
  2. the ASR text is aligned (difflib, on a letter skeleton) to the expected lines of recording/SXX/lines_SXX.json -> where every line starts / ends
  3. the cut point between two lines = the quietest 10 ms window between the last word of one line and the first word of the next
  4. each line keeps at most 0.25 s of lead and 0.35 s of tail silence (S04 convention), then linear gain to -23 LUFS + gentle limiter, 48 kHz mono PCM16
Writes SXX/lines/lineNN.wav, SXX/lines/meta.json, SXX/asr_report.json (per-line ASR agreement, a MACHINE hint about mispronounced / dropped words, not a listening test).
Local and free. Nothing is uploaded."""
import difflib, json, re, subprocess, sys, os
import numpy as np

pack = sys.argv[1]
base = f"/home/user/shorts/clone/{pack}"
wav = f"{base}/{pack}_full.wav"
lines = json.load(open(f"/home/user/shorts/recording/{pack}/lines_{pack}.json", encoding="utf-8"))
os.makedirs(f"{base}/lines", exist_ok=True)

SR = 16000
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
audio = np.frombuffer(raw, dtype=np.float32)
dur = len(audio) / SR

asr_cache = f"{base}/asr_words.json"
if os.path.exists(asr_cache):
    words = json.load(open(asr_cache, encoding="utf-8"))
else:
    from faster_whisper import WhisperModel
    m = WhisperModel("/home/user/shorts/voice/model-large", device="cpu", compute_type="int8", cpu_threads=4)
    segs, info = m.transcribe(audio, language="ar", word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
    words = []
    for s in segs:
        for w in (s.words or []):
            words.append([round(w.start, 3), round(w.end, 3), w.word.strip(), round(w.probability, 3)])
    json.dump(words, open(asr_cache, "w", encoding="utf-8"), ensure_ascii=False)

DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def skel(s):
    s = DIAC.sub("", s)
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"[^\u0621-\u064A0-9a-zA-Z]", "", s)
    return s


# expected string with line boundaries; ASR string with a word index per character
exp, bounds = "", []
for l in lines:
    exp += skel(l["ar"])
    bounds.append(len(exp))
asr, widx = "", []
for i, (a, b, t, p) in enumerate(words):
    k = skel(t)
    asr += k
    widx += [i] * len(k)

sm = difflib.SequenceMatcher(None, exp, asr, autojunk=False)
blocks = [bl for bl in sm.get_matching_blocks() if bl.size > 0]
overall = sm.ratio()


def map_pos(pos):
    """exp char position -> asr char position (nearest matched block)"""
    best = None
    for bl in blocks:
        if bl.a <= pos <= bl.a + bl.size:
            return bl.b + (pos - bl.a)
        d = min(abs(pos - bl.a), abs(pos - (bl.a + bl.size)))
        if best is None or d < best[0]:
            best = (d, bl)
    bl = best[1]
    return bl.b + (0 if pos < bl.a else bl.size)


# first / last ASR word of every line
first_w, last_w = [], []
prev_end_pos = 0
for k, e in enumerate(bounds):
    s_pos = prev_end_pos
    e_pos = e
    a_s = min(max(map_pos(s_pos), 0), len(asr) - 1)
    a_e = min(max(map_pos(e_pos) - 1, 0), len(asr) - 1)
    fw, lw = widx[a_s], widx[a_e]
    if k > 0 and fw <= last_w[-1]:
        fw = min(last_w[-1] + 1, len(words) - 1)
    if lw < fw:
        lw = fw
    first_w.append(fw)
    last_w.append(lw)
    prev_end_pos = e

# energy envelope (10 ms)
hop = int(SR * 0.01)
win = int(SR * 0.02)
n = (len(audio) - win) // hop + 1
idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
rms_db = 20 * np.log10(np.sqrt((audio[idx] ** 2).mean(1) + 1e-12) + 1e-9)
t_axis = np.arange(n) * 0.01 + 0.01
floor = np.percentile(rms_db, 8)
speech_thr = floor + 12.0

cuts = [0.0]
for k in range(len(lines) - 1):
    a = words[last_w[k]][1]
    b = words[first_w[k + 1]][0]
    if b < a:
        a, b = b, a
    lo, hi = max(a - 0.05, 0.0), min(b + 0.05, dur)
    sel = (t_axis >= lo) & (t_axis <= hi)
    if sel.sum() == 0:
        cuts.append(0.5 * (a + b))
        continue
    # smoothed energy, quietest window
    seg = rms_db[sel]
    sm_seg = np.convolve(seg, np.ones(5) / 5, mode="same")
    cuts.append(float(t_axis[sel][int(np.argmin(sm_seg))]))
cuts.append(dur)

meta, report = {}, []
for k, l in enumerate(lines):
    n_ = l["n"]
    c0, c1 = cuts[k], cuts[k + 1]
    sel = (t_axis >= c0) & (t_axis <= c1) & (rms_db > speech_thr)
    if sel.sum() == 0:
        s0, s1 = c0, c1
    else:
        s0, s1 = float(t_axis[sel][0]) - 0.02, float(t_axis[sel][-1]) + 0.02
    a = max(c0, s0 - 0.25)
    b = min(c1, s1 + 0.35)
    out = f"{base}/lines/line{n_:02d}.wav"
    raw_out = f"{base}/lines/_raw{n_:02d}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", wav, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", raw_out], check=True)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", raw_out, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    mm = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", r, re.M)
    I = float(mm[-1]) if mm else -23.0
    G = round(-23.0 - I, 2)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw_out, "-af", f"volume={G}dB,alimiter=limit=0.794:attack=2:release=40:level=disabled", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", out], check=True)
    os.remove(raw_out)
    meta[str(n_)] = {"file": f"lines/line{n_:02d}.wav", "src_start": round(a, 3), "src_end": round(b, 3), "duration": round(b - a, 3), "speech": [round(s0 - a, 3), round(s1 - a, 3)], "gain_db": G}
    # per-line ASR agreement: the ASR words assigned to this line vs the expected line
    asr_txt = "".join(skel(words[i][2]) for i in range(first_w[k], last_w[k] + 1))
    exp_txt = skel(l["ar"])
    ratio = difflib.SequenceMatcher(None, exp_txt, asr_txt, autojunk=False).ratio()
    exp_words = len(l["ar"].split())
    got_words = last_w[k] - first_w[k] + 1
    report.append({"n": n_, "agree": round(ratio, 3), "exp_words": exp_words, "asr_words": got_words,
                   "asr_text": " ".join(words[i][2] for i in range(first_w[k], last_w[k] + 1)), "ar": l["ar"],
                   "dur": round(b - a, 2), "approx": l["approxSeconds"], "min_word_prob": min(words[i][3] for i in range(first_w[k], last_w[k] + 1))})

json.dump(meta, open(f"{base}/lines/meta.json", "w"), indent=1)
json.dump({"pack": pack, "overall_agree": round(overall, 3), "total_dur": round(dur, 2), "lines": report}, open(f"{base}/asr_report.json", "w"), ensure_ascii=False, indent=1)
low = [r for r in report if r["agree"] < 0.80 or abs(r["exp_words"] - r["asr_words"]) > 2]
print(f"{pack}: overall ASR agreement {overall:.3f}, {len(lines)} lines, {dur:.1f}s; low-agreement lines: {[r['n'] for r in low]}")
for r in report:
    print(f"  L{r['n']:02d} agree {r['agree']:.2f} words {r['exp_words']}/{r['asr_words']} dur {r['dur']:.2f}s (approx {r['approx']}) minp {r['min_word_prob']:.2f}")
