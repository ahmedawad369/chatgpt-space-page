#!/usr/bin/env python3
"""Build the ElevenLabs text for the S08 v2 proposal (tag + Egyptian [g] IPA for words with jeem). Reads the proposal, writes two files in this folder; touches nothing in production."""
import json, re
root='/home/user/shorts/clone'
dic=json.load(open(f'{root}/pron/geem_ipa_draft.json'))['dictionary']
dic.update({'جلطة':'/ˈɡalˤtˤa/','جمعية':'/ɡamʕeˈjja/','حاجة':'/ˈħaːɡa/','جرام':'/ɡraːm/'})
dic['عاجلة']='/ˈʕaːɡela/'; dic.pop('وجمعية',None)
dic.update({'الجمعية':'/elɡamʕeˈjja/','جامعة':'/ˈɡaːmʕa/','الجين':'/elˈɡiːn/','تجربة':'/taɡˈriba/','فسيولوجيا':'/fesjoˈloːɡja/','لفسيولوجيا':'/lefesjoˈloːʒja/','محتاجة':'/meħˈtaːɡa/','محتاجين':'/meħtaˈɡiːn/'})
L=json.load(open('/home/user/chatgpt-space-page/recording/S08/lines_S08_v2_proposal.json',encoding='utf-8'))['lines']
TASH=re.compile(r'[\u064B-\u065F\u0670\u0640]'); run=re.compile(r'[\u0621-\u064A\u064B-\u065F\u0670]+')
miss=[]
def conv(ar):
    def sub(m):
        w=m.group(0); s=TASH.sub('',w)
        if 'ج' not in s: return w
        if s in dic: return dic[s]
        if s.startswith('و') and s[1:] in dic: return 'و'+dic[s[1:]]
        miss.append(s); return w
    return run.sub(sub,ar)
raw='\n'.join(l['ar'] for l in L)
el='\n'.join(conv(l['ar']) for l in L)
open('S08_v2_R.txt','w',encoding='utf-8').write(raw+'\n')
open('S08_v2_TR.txt','w',encoding='utf-8').write('[strong Egyptian accent] '+el+'\n')
print('[strong Egyptian accent] '+el); print(len(el),'chars; missing:',miss)
