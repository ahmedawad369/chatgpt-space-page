#!/usr/bin/env python3
"""build_combined.py -> /home/user/shorts/recording/combined/index.html
One Arabic-first page: a list of recording packs, each with its lines and a full-screen teleprompter.
Reads lines_SXX.json for the ids given (default: all that exist and pass verify_lines.py)."""
import json, re, subprocess, sys, html
base = '/home/user/shorts'
packs = {x['id']: x for x in json.load(open(f'{base}/shorts-batch-1.json'))}
ids = sys.argv[1:] or ['S02','S03','S05','S06','S07','S08','S09','S10','S12','S13','S14']
data = []
for pid in ids:
    r = subprocess.run(['python3', f'{base}/recording/verify_lines.py', pid], capture_output=True, text=True)
    if r.returncode != 0:
        print('SKIP (verifier failed):', pid, r.stdout[-300:]); continue
    L = json.load(open(f'{base}/recording/{pid}/lines_{pid}.json'))
    p = packs[pid]
    words = sum(l['words'] for l in L)
    data.append({'id': pid, 'titleAr': p['titleAr'], 'titleEn': p['titleEn'], 'status': p['status'],
                 'seconds': p['targetSeconds'], 'words': words, 'lines': L})
blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
CSS = open(f'{base}/recording/S04/index.html', encoding='utf-8').read().split('<style>')[1].split('</style>')[0]
CSS += """
.pk{display:block;width:100%;text-align:right;appearance:none;background:var(--panel);border:1px solid var(--line);color:var(--ink);border-radius:14px;padding:12px 16px;margin:0 0 10px;font:inherit;cursor:pointer;min-height:64px}
.pk:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.pk b{font:700 15px var(--en);color:var(--gold);letter-spacing:.04em;display:block}
.pk span.t{font-weight:800;font-size:20px;line-height:1.5;display:block}
.pk span.m{font:13px var(--en);color:var(--mute);display:block;margin-top:2px}
.back{appearance:none;background:transparent;border:1px solid var(--line);color:var(--ink);border-radius:10px;padding:8px 14px;font:700 16px var(--ar);min-height:44px;cursor:pointer;margin:12px 0 0}
[hidden]{display:none!important}
"""
HTML = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<meta name="robots" content="noindex">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#06241c">
<title>حزم التسجيل · الدفعة الأولى</title>
<meta name="claude:search" content="Read-aloud scripts for recording short health videos in Egyptian Arabic: a list of packs, each with numbered lines, English captions and delivery notes, plus a full-screen teleprompter with next and back buttons. Dark emerald background, large Arabic text.">
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
 <div id="home">
  <header class="top">
    <p class="eyebrow">حزم التسجيل · الدفعة الأولى</p>
    <h1>اختار الحزمة وسجّل صوتك</h1>
    <p class="sub" lang="en" dir="ltr">Pick a pack, record your own voice line by line</p>
  </header>
  <section class="how" aria-labelledby="how-h">
    <h2 id="how-h">قبل ما تسجّل</h2>
    <ul>
      <li>أوضة هادية، من غير مروحة ولا صدى ولا دوشة.</li>
      <li>الموبايل على بُعد شبر تقريبًا من بقّك وثابت، ونفس المسافة والطاقة بتاعة التسجيل الأخير.</li>
      <li>اقرا بصوتك الطبيعي الهادي، وبعد كل سطر اسكت حوالي ثانية. لو اتلخبطت، اسكت ثانية وأعد السطر من أوله.</li>
      <li>اقرا الكلام زي ما هو مكتوب بالظبط، من غير ما تزوّد كلمة ولا تشيل كلمة. الأرقام بالحروف زي ما هي، وأرقام الطوارئ رقم رقم.</li>
      <li>سجّل كل حزمة في ميمو صوتي واحد متواصل، وابعته لي في الشات ومعاه رقم الحزمة (مثلًا S02).</li>
    </ul>
  </section>
  <main id="list"></main>
 </div>
 <div id="pack" hidden>
  <header class="top">
    <button type="button" class="back" id="backBtn">← كل الحزم</button>
    <p class="eyebrow" id="pEye"></p>
    <h1 id="pTitle"></h1>
    <p class="sub" id="pSub" lang="en" dir="ltr"></p>
    <div class="stats" id="pStats"></div>
    <button type="button" class="btn big" id="tpOpen">ابدأ التيليبرومبتر (سطر سطر)</button>
  </header>
  <main id="lines"></main>
 </div>
</div>

<div class="tp" id="tp" role="dialog" aria-modal="true" aria-label="تيليبرومبتر" hidden>
  <div class="tpbar">
    <button type="button" id="tpClose">إغلاق ✕</button>
    <span id="tpCount" aria-live="polite"></span>
    <span class="sp"></span>
    <button type="button" id="tpMinus" aria-label="تصغير الخط">أ−</button>
    <button type="button" id="tpPlus" aria-label="تكبير الخط">أ+</button>
  </div>
  <div class="tpbody">
    <p class="tpar" id="tpAr" lang="ar" dir="rtl"></p>
    <p class="tpnote" id="tpNote"></p>
    <p class="tpen" id="tpEn" lang="en" dir="ltr"></p>
  </div>
  <div class="tpprog" aria-hidden="true"><i id="tpBar"></i></div>
  <div class="tpnav">
    <button type="button" id="tpPrev">السابق</button>
    <button type="button" id="tpNext" class="go">التالي</button>
  </div>
</div>

<script type="application/json" id="packs-data">{blob}</script>
<script>
(function(){{
  var P = JSON.parse(document.getElementById('packs-data').textContent);
  var $ = function(id){{ return document.getElementById(id); }};
  var home=$('home'), pack=$('pack'), list=$('list'), linesEl=$('lines');
  var tp=$('tp'), arEl=$('tpAr'), noteEl=$('tpNote'), enEl=$('tpEn'), cnt=$('tpCount'), bar=$('tpBar'), prev=$('tpPrev'), next=$('tpNext');
  var cur=null, i=0, size=44, wake=null, opener=null;
  function el(tag, cls, txt){{ var e=document.createElement(tag); if(cls) e.className=cls; if(txt!=null) e.textContent=txt; return e; }}
  function stat(n, label){{ var d=el('div','stat'); d.appendChild(el('b',null,String(n))); d.appendChild(el('span',null,label)); return d; }}

  P.forEach(function(p, k){{
    var b=el('button','pk'); b.type='button';
    b.appendChild(el('b',null,p.id));
    b.appendChild(el('span','t',p.titleAr));
    b.appendChild(el('span','m',p.lines.length+' سطر · ≈'+p.seconds+' ث · '+p.words+' كلمة'));
    b.addEventListener('click', function(){{ openPack(k); }});
    list.appendChild(b);
  }});

  function openPack(k){{
    cur=P[k]; home.hidden=true; pack.hidden=false; window.scrollTo(0,0);
    $('pEye').textContent='حزمة التسجيل · '+cur.id;
    $('pTitle').textContent=cur.titleAr;
    $('pSub').textContent=cur.titleEn;
    var st=$('pStats'); st.textContent='';
    st.appendChild(stat(cur.lines.length,'سطر')); st.appendChild(stat('≈'+cur.seconds,'ثانية')); st.appendChild(stat(cur.words,'كلمة'));
    linesEl.textContent='';
    cur.lines.forEach(function(l, idx){{
      var a=el('article','line'+(l.digits?' digits':'')); a.id='line-'+l.n;
      var h=el('header','lh');
      h.appendChild(el('span','num',String(l.n)));
      h.appendChild(el('span','bt','مشهد '+l.beat+' · ≈'+l.approxSeconds+' ث'));
      if(l.digits) h.appendChild(el('span','tag','أرقام: زي ما هي مكتوبة'));
      var f=el('button','from','اقرأ من هنا'); f.type='button'; f.addEventListener('click', function(e){{ openTp(idx, e.currentTarget); }});
      h.appendChild(f); a.appendChild(h);
      var ar=el('p','ar',l.ar); ar.lang='ar'; ar.dir='rtl'; a.appendChild(ar);
      var en=el('p','en',l.en); en.lang='en'; en.dir='ltr'; a.appendChild(en);
      a.appendChild(el('p','nt',l.note));
      linesEl.appendChild(a);
    }});
  }}
  $('backBtn').addEventListener('click', function(){{ pack.hidden=true; home.hidden=false; window.scrollTo(0,0); }});

  function show(){{
    var x=cur.lines[i];
    arEl.textContent=x.ar; noteEl.textContent=x.note; noteEl.className='tpnote'+(x.digits?' digits':''); enEl.textContent=x.en;
    cnt.textContent=cur.id+' · '+(i+1)+' / '+cur.lines.length;
    bar.style.width=(((i+1)/cur.lines.length)*100)+'%';
    prev.disabled=(i===0);
    next.textContent=(i===cur.lines.length-1)?'خلصنا ✓':'التالي';
    arEl.style.setProperty('--tpsize', size+'px');
    tp.querySelector('.tpbody').scrollTop=0;
  }}
  function getWake(){{ try{{ if('wakeLock' in navigator) navigator.wakeLock.request('screen').then(function(l){{ wake=l; }}).catch(function(){{}}); }}catch(e){{}} }}
  function dropWake(){{ try{{ if(wake){{ wake.release(); wake=null; }} }}catch(e){{}} }}
  function openTp(idx, from){{ opener=from||null; i=idx||0; tp.hidden=false; document.body.style.overflow='hidden'; show(); getWake(); next.focus(); }}
  function closeTp(){{ tp.hidden=true; document.body.style.overflow=''; dropWake(); if(opener){{ try{{ opener.focus(); }}catch(e){{}} }} }}
  function go(d){{ var n=i+d; if(n>=cur.lines.length){{ closeTp(); return; }} if(n<0) return; i=n; show(); }}
  function setSize(d){{ size=Math.max(28,Math.min(80,size+d)); arEl.style.setProperty('--tpsize', size+'px'); }}
  $('tpOpen').addEventListener('click', function(e){{ openTp(0, e.currentTarget); }});
  $('tpClose').addEventListener('click', closeTp);
  prev.addEventListener('click', function(){{ go(-1); }});
  next.addEventListener('click', function(){{ go(1); }});
  $('tpMinus').addEventListener('click', function(){{ setSize(-4); }});
  $('tpPlus').addEventListener('click', function(){{ setSize(4); }});
  document.addEventListener('visibilitychange', function(){{ if(!tp.hidden && document.visibilityState==='visible') getWake(); }});
  document.addEventListener('keydown', function(e){{
    if(tp.hidden) return; var k=e.key;
    if(k==='Escape') closeTp();
    else if(k==='ArrowLeft'||k==='ArrowDown'||k==='PageDown'||k===' '){{ e.preventDefault(); go(1); }}
    else if(k==='ArrowRight'||k==='ArrowUp'||k==='PageUp'){{ e.preventDefault(); go(-1); }}
  }});
}})();
</script>
</body>
</html>
"""
open(f'{base}/recording/combined/index.html', 'w', encoding='utf-8').write(HTML)
print('wrote combined/index.html with', [d['id'] for d in data], len(HTML), 'bytes')
