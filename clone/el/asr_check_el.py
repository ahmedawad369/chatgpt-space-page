#!/usr/bin/env python3
"""asr_check_el.py PACK [PACK...]  -- MACHINE check of the ElevenLabs audio, not a listening test.
Transcribes clone/el/audio_PACK/PACK_el_Hefnyz_v1.mp3 with the local Whisper large model (int8, CPU),
aligns the ASR words to the expected lines (clone/PACK/asr_report.json 'ar', the same text the script was built from),
and writes clone/el/audio_PACK/asr_el_report.json: per-line agreement, ASR text, word timings, and for every
jeem word that was replaced by IPA what the ASR heard at that place. Writes nothing outside clone/el/audio_PACK."""
import difflib, json, os, re, subprocess, sys
import numpy as np
root = '/home/user/shorts/clone'
DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")
def skel(s):
    s = DIAC.sub('', s)
    s = re.sub(r'[أإآٱ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    return re.sub(r'[^\u0621-\u064A0-9a-zA-Z]', '', s)
_model = None
def model():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel('/home/user/shorts/voice/model-large', device='cpu', compute_type='int8', cpu_threads=4)
    return _model
for pack in sys.argv[1:]:
    d = f'{root}/el/audio_{pack}'
    mp3 = f'{d}/{pack}_el_Hefnyz_v1.mp3'
    if not os.path.exists(mp3):
        print(pack, 'NO MP3'); continue
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mp3, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32); dur = len(audio) / 16000
    cache = f'{d}/asr_words.json'
    if os.path.exists(cache):
        words = json.load(open(cache, encoding='utf-8'))
    else:
        segs, _ = model().transcribe(audio, language='ar', word_timestamps=True, vad_filter=False, beam_size=5, condition_on_previous_text=False)
        words = [[round(w.start, 3), round(w.end, 3), w.word.strip(), round(w.probability, 3)] for s in segs for w in (s.words or [])]
        json.dump(words, open(cache, 'w', encoding='utf-8'), ensure_ascii=False)
    lines = [l['ar'] for l in json.load(open(f'{root}/{pack}/asr_report.json'))['lines']]
    exp, bounds = '', []
    for l in lines:
        exp += skel(l); bounds.append(len(exp))
    asr, widx = '', []
    for i, w in enumerate(words):
        k = skel(w[2]); asr += k; widx += [i] * len(k)
    sm = difflib.SequenceMatcher(None, exp, asr, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
    def mp(pos):
        best = None
        for b in blocks:
            if b.a <= pos <= b.a + b.size: return b.b + (pos - b.a)
            dd = min(abs(pos - b.a), abs(pos - b.a - b.size))
            if best is None or dd < best[0]: best = (dd, b)
        b = best[1]; return b.b + (0 if pos < b.a else b.size)
    rep, prev, last = [], 0, -1
    for k, e in enumerate(bounds):
        a_s = min(max(mp(prev), 0), len(asr) - 1); a_e = min(max(mp(e) - 1, 0), len(asr) - 1)
        fw, lw = widx[a_s], widx[a_e]
        if k > 0 and fw <= last: fw = min(last + 1, len(words) - 1)
        if lw < fw: lw = fw
        last = lw; prev = e
        at = ' '.join(words[i][2] for i in range(fw, lw + 1))
        ratio = difflib.SequenceMatcher(None, skel(lines[k]), ''.join(skel(words[i][2]) for i in range(fw, lw + 1)), autojunk=False).ratio()
        rep.append({'n': k + 1, 'agree': round(ratio, 3), 'exp_words': len(lines[k].split()), 'asr_words': lw - fw + 1,
                    'start': words[fw][0], 'end': words[lw][1], 'ar': lines[k], 'asr_text': at,
                    'min_word_prob': min(words[i][3] for i in range(fw, lw + 1))})
    subs = json.load(open(f'{root}/el/{pack}_el_report.json'))['subs']
    out = {'pack': pack, 'dur': round(dur, 2), 'overall_agree': round(sm.ratio(), 3), 'lines': rep, 'jeem_subs': subs}
    json.dump(out, open(f'{d}/asr_el_report.json', 'w'), ensure_ascii=False, indent=1)
    low = [r['n'] for r in rep if r['agree'] < 0.85]
    print(f"{pack}: {dur:.1f}s overall {out['overall_agree']:.3f} low(<0.85): {low}", flush=True)
