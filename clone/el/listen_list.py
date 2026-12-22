#!/usr/bin/env python3
"""listen_list.py PACK... -> prints, per pack, WHERE to listen (mm:ss) for the user's ear:
  - every jeem word that was replaced by IPA g (what the ASR heard there),
  - every meaning-changing 'high' homograph from the pronunciation audit,
  - lines the machine ASR agreed with < 0.85 (usually numbers read as digits)."""
import difflib, json, re, sys
root = '/home/user/shorts/clone'
DIAC = re.compile(r"[\u064B-\u065F\u0670\u0640]")
def skel(s):
    s = DIAC.sub('', s); s = re.sub(r'[أإآٱ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    return re.sub(r'[^\u0621-\u064A0-9a-zA-Z]', '', s)
def mmss(t): return f'{int(t//60)}:{t%60:04.1f}'
for pack in sys.argv[1:]:
    rep = json.load(open(f'{root}/el/audio_{pack}/asr_el_report.json'))
    words = json.load(open(f'{root}/el/audio_{pack}/asr_words.json'))
    aud = json.load(open(f'{root}/pron/audit_{pack}.json'))['items']
    L = {l['n']: l for l in rep['lines']}
    def find(n, w):
        l = L[n]; cand = [x for x in words if x[0] >= l['start'] - 0.05 and x[1] <= l['end'] + 0.05]
        best = max(cand, key=lambda x: difflib.SequenceMatcher(None, skel(w), skel(x[2])).ratio(), default=None)
        if not best: return None
        return best, difflib.SequenceMatcher(None, skel(w), skel(best[2])).ratio()
    print(f"\n=== {pack}  {rep['dur']}s  ASR agreement {rep['overall_agree']}")
    for n, w, ipa in rep['jeem_subs']:
        r = find(n, w.lstrip('و') if w.startswith('وج') else w)
        print(f"  جيم  line {n} @ {mmss(r[0][0]) if r else '?'}  «{w}»  ASR heard: {r[0][2] if r else '?'} ({r[1]:.2f})" if r else f"  جيم line {n} «{w}»")
    for i in aud:
        if i['kind'] == 'homograph' and i.get('confidence') == 'high' and i['word'] != 'خد':
            r = find(i['line'], i['word'])
            print(f"  معنى line {i['line']} @ {mmss(r[0][0]) if r else '?'}  «{i['word']}» ({i.get('meaning_intended','')[:50]})  ASR heard: {r[0][2] if r else '?'}")
    low = [x for x in rep['lines'] if x['agree'] < 0.85]
    for x in low: print(f"  ASR-low line {x['n']} agree {x['agree']}  expected: {x['ar']}  heard: {x['asr_text']}")
