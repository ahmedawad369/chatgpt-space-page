"""Word timings + transcript: faster-whisper large (int8, CPU), with caching.

Cache order: (1) <out>/asr_words.json (same audio), (2) avwatch/cache/asr_<key>.json, (3) a sibling asr_words.json when the
audio lives in a pack folder like .../audio_S02/ and that file is newer than the audio and plausible for it,
(4) run whisper (about 0.4x-2x real time on the shared 4-core CPU, plus ~20 s model load).
"""
import json
import os
import re

import numpy as np

from .common import CACHE_DIR, WHISPER_DIR, UserError, file_key, full_hash, jdump, load_json, log, norm_ar

WHISPER_SETTINGS = dict(language="ar", word_timestamps=True, beam_size=5, condition_on_previous_text=False)


def _safe_load(path):
    """a cache file that is missing, half-written or corrupt is a cache miss, never an error"""
    if not os.path.exists(path):
        return None
    try:
        return load_json(path)
    except UserError:
        log(f"[avwatch] cache file {path} is not valid JSON: ignored")
        return None


def _plausible(words, dur):
    if not isinstance(words, list):
        return False
    if not words:
        return True
    try:
        last = float(words[-1][1])
    except Exception:
        return False
    return last <= dur + 1.0 and last >= 0.5 * dur - 1.0


# Whisper invents text (usually a subtitle credit or a sign-off) when it is given non-speech or a fragment. These strings are
# well-known outputs of that failure; a transcript containing one is a hint, never proof either way.
HALLUCINATION_PHRASES = ["ترجمة نانسي قنقر", "اشتركوا في القناة", "اشترك في القناة", "شكرا على المشاهدة", "شكرا للمشاهدة", "ترجمة", "اشتركوا",
                         "لا تنسوا الاشتراك", "الاشتراك في القناة", "مرحبا بكم", "نشوفكم في الفيديو القادم", "موسيقى"]


def speech_regions(wav16):
    """Silero voice-activity regions [(t0, t1)] from the model that ships inside faster-whisper (offline, CPU, ~10 ms per second of
    audio). None when it cannot run (then no speech gating is applied and the report says so)."""
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps
        ts = get_speech_timestamps(wav16, VadOptions(threshold=0.4, min_speech_duration_ms=100, min_silence_duration_ms=150, speech_pad_ms=150))
        return [(d["start"] / 16000.0, d["end"] / 16000.0) for d in ts]
    except Exception as e:                                           # never let the gate kill the report
        log(f"[avwatch] speech detector unavailable ({type(e).__name__}: {e}); transcript is not gated")
        return None


def speech_overlap(a, b, regions):
    """fraction of the span [a, b] covered by speech regions"""
    if b <= a:
        return 0.0
    cov = sum(max(0.0, min(b, r1) - max(a, r0)) for r0, r1 in regions)
    return cov / (b - a)


def run_whisper(wav16, threads=4):
    if not os.path.isdir(WHISPER_DIR):
        raise UserError(f"whisper model not found at {WHISPER_DIR} (set AVWATCH_WHISPER_DIR to a faster-whisper model directory)")
    from faster_whisper import WhisperModel
    m = WhisperModel(WHISPER_DIR, device="cpu", compute_type="int8", cpu_threads=int(threads))
    segs, _ = m.transcribe(wav16, **WHISPER_SETTINGS)       # numpy array: faster-whisper's own decoder breaks with PyAV 19
    words = []
    for s in segs:
        for w in (s.words or []):
            words.append([round(w.start, 3), round(w.end, 3), w.word.strip(), round(w.probability, 3)])
    return words


def get_words(audio_path, wav16, out_dir, threads=4, use_cache=True):
    """-> (words [[start,end,word,prob],...], source description)"""
    dur = len(wav16) / 16000.0
    key = file_key(audio_path)
    sha = full_hash(audio_path)
    own = os.path.join(out_dir, "asr_words.json")
    glob = os.path.join(CACHE_DIR, f"asr_{key}.json")
    if use_cache:
        for p, label in ((own, "cached next to the output"), (glob, "avwatch cache")):
            d = _safe_load(p)
            if isinstance(d, dict) and d.get("key") == key and d.get("sha1", sha) == sha and _plausible(d.get("words"), dur):
                return d["words"], f"{label} ({os.path.basename(p)})"
        sib = os.path.join(os.path.dirname(os.path.abspath(audio_path)), "asr_words.json")
        if re.search(r"audio_S\d+$", os.path.dirname(os.path.abspath(audio_path))) and os.path.exists(sib):
            if os.path.getmtime(sib) >= os.path.getmtime(audio_path) - 1:
                d = _safe_load(sib)
                if _plausible(d, dur):
                    return d, "reused sibling asr_words.json of the pack folder"
                log(f"[avwatch] sibling asr_words.json ignored: does not fit this audio ({dur:.1f} s)")
            else:
                log("[avwatch] sibling asr_words.json is older than the audio: not reused")
    if np.abs(wav16).max(initial=0.0) < 1e-4:
        return [], "skipped (audio is silent)"
    log(f"[avwatch] running whisper-large (int8, CPU) on {dur:.1f} s of audio ...")
    words = run_whisper(wav16, threads)
    rec = {"key": key, "sha1": sha, "audio": os.path.basename(audio_path), "model": "faster-whisper large int8", "settings": WHISPER_SETTINGS, "words": words}
    os.makedirs(CACHE_DIR, exist_ok=True)
    for dest in (own, glob):                                          # write to a temp name, then rename: never a half-written cache
        tmp = f"{dest}.{os.getpid()}.tmp"
        jdump(rec, tmp)
        os.replace(tmp, dest)
    return words, "whisper-large int8 (fresh run)"
