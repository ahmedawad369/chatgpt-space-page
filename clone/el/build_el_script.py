#!/usr/bin/env python3
"""build_el_script.py PACK -> clone/el/PACK_el.txt (+ PACK_el_report.json)
Takes the Arabic lines of a pack (clone/PACK/asr_report.json "ar"), keeps raw Arabic
(the user confirmed raw text gives the right qaf [glottal stop] and «ما تسوقش»),
and replaces every word containing jeem by its Egyptian [g] IPA (user confirmed this form).
"""
import json, re, sys, os
base = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(base)
pack = sys.argv[1]
dic = json.load(open(f'{root}/pron/geem_ipa_draft.json'))['dictionary']
# forms the user heard and confirmed (file 5) override the untested draft
tested = {
    'جلطة': '/ˈɡalˤtˤa/',
    'جمعية': '/ɡamʕeˈjja/',
    'حاجة': '/ˈħaːɡa/',
    'جرام': '/ɡraːm/',
}
dic.update(tested)
dic['عاجلة'] = '/ˈʕaːɡela/'
dic.pop('وجمعية', None)   # use the tested pattern: Arabic و + IPA
TASH = re.compile(r'[\u064B-\u065F\u0670\u0640]')
run = re.compile(r'[\u0621-\u064A\u064B-\u065F\u0670]+')
lines = json.load(open(f'/home/user/shorts/recording/{pack}/lines_{pack}.json', encoding='utf-8'))
out, rep = [], []
for l in lines:
    n, ar = l['n'], l['ar']
    def sub(m):
        w = m.group(0); s = TASH.sub('', w)
        if 'ج' not in s:
            return w
        if s in dic:
            rep.append((n, s, dic[s])); return dic[s]
        if s.startswith('و') and s[1:] in dic:
            rep.append((n, s, 'و' + dic[s[1:]])); return 'و' + dic[s[1:]]
        rep.append((n, s, 'MISSING')); return w
    out.append(run.sub(sub, ar))
text = '\n'.join(out)
open(f'{base}/{pack}_el.txt', 'w').write(text + '\n')
json.dump({'pack': pack, 'chars': len(text), 'subs': rep}, open(f'{base}/{pack}_el_report.json', 'w'), ensure_ascii=False, indent=1)
print(text); print(len(text), 'chars'); print(rep)
