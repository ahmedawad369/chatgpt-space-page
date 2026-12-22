#!/usr/bin/env python3
"""verify_lines.py SXX  -> checks /home/user/shorts/recording/SXX/lines_SXX.json against the pack text.
Rules: lines per beat, joined with one space, must equal the beat's spokenAr (whitespace collapsed, runs of 2+ dots -> '…'), word for word.
No word may be added, removed or reordered. Exit 0 = OK."""
import json, re, sys
pid = sys.argv[1]
pack = {x['id']: x for x in json.load(open('/home/user/shorts/shorts-batch-1.json'))}[pid]
lines = json.load(open(f'/home/user/shorts/recording/{pid}/lines_{pid}.json'))
def norm(s):
    s = re.sub(r'\.{2,}|…+', '…', s)
    return re.sub(r'\s+', ' ', s).strip()
errs = []
req = ['n', 'beat', 'ar', 'en', 'approxSeconds', 'note', 'noteEn', 'digits', 'words']
for i, l in enumerate(lines, 1):
    for k in req:
        if k not in l: errs.append(f'line {i}: missing {k}')
    if l.get('n') != i: errs.append(f'line {i}: n={l.get("n")} (must be sequential from 1)')
    if not (isinstance(l.get('approxSeconds'), (int, float)) and 0.8 <= l['approxSeconds'] <= 8): errs.append(f'line {i}: approxSeconds out of 0.8-8')
    if not str(l.get('note', '')).strip() or not str(l.get('noteEn', '')).strip(): errs.append(f'line {i}: empty note')
    if not str(l.get('en', '')).strip(): errs.append(f'line {i}: empty en')
    if l.get('words') != len(norm(l.get('ar', '')).split()): errs.append(f'line {i}: words field != word count')
    if not isinstance(l.get('digits'), bool): errs.append(f'line {i}: digits must be bool')
last = 0
for bi, b in enumerate(pack['beats'], 1):
    got = [l for l in lines if l.get('beat') == bi]
    if not got: errs.append(f'beat {bi}: no lines'); continue
    if got[0]['n'] <= last: errs.append(f'beat {bi}: out of order')
    last = got[-1]['n']
    a, e = norm(' '.join(l['ar'] for l in got)), norm(b['spokenAr'])
    if a != e: errs.append(f'beat {bi}: TEXT DIFFERS\n   lines: {a}\n   pack : {e}')
if any(l.get('beat') not in range(1, len(pack['beats']) + 1) for l in lines): errs.append('line with unknown beat number')
tot = sum(l['approxSeconds'] for l in lines)
print(f'{pid}: {len(lines)} lines, {sum(l["words"] for l in lines)} words, approx {tot:.1f}s (pack target {pack["targetSeconds"]}s, pack words {pack.get("words")})')
if errs:
    print('FAIL'); [print(' -', e) for e in errs]; sys.exit(1)
print('OK')
