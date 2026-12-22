#!/usr/bin/env python3
"""Build the private publishing-pack page from the reviewed caption sets.
usage: build_pack_page.py OUT.html RESULTS.json [P3.json]
Reads data only; writes one HTML file. Nothing is uploaded or published."""
import json, sys

out, res = sys.argv[1], sys.argv[2]
p3 = sys.argv[3] if len(sys.argv) > 3 else None
R = json.load(open(res, encoding='utf-8'))
packs = {}
for g in (R[1], R[6]):                      # the two publishing-review groups
    for p in g['packs']:
        packs[p['pack']] = p
# one uniform AI line on every platform text (S12-S14 reviewers already did it)
LIKE = 'نسخة رقمية من د. أحمد عوض'
for k, p in packs.items():
    for plat in ('instagram', 'tiktok', 'facebook'):
        t = p[plat]
        if LIKE not in t:
            p[plat] = t.replace('بالذكاء الاصطناعي (AI).', 'بالذكاء الاصطناعي (AI): ' + LIKE + '.', 1)
    if LIKE not in p['pinned_comment']:
        p['pinned_comment'] = p['pinned_comment'].replace('بالذكاء الاصطناعي (AI).', 'بالذكاء الاصطناعي (AI) — ' + LIKE + '.', 1)
if p3:
    for p in json.load(open(p3, encoding='utf-8')):
        if p: packs[p['pack']] = p

STATUS = {
 'S02': ('أُرسل', 'الصوت سليم حسب القياس الآلي (٠٫٩٠). جاهز للنشر بعد موافقتك.'),
 'S03': ('لم يُصوَّر بعد', 'ينتظر قرارك في نطق «يعديك» ثم إعادة تصوير.'),
 'S05': ('أُرسل، وقد يُعاد', 'نسخة الصوت الجديدة أعلى في القياس (٠٫٥٦ ← ٠٫٧٨). ينتظر قرارك.'),
 'S06': ('لم يُصوَّر بعد', 'محجوز حتى تحكم بأذنك على نطق «جتلك / جلطة».'),
 'S07': ('أُرسل', 'الأفضل في القياس (٠٫٩٥). جاهز بعد موافقتك.'),
 'S08': ('أُرسل، وسيُعاد', 'أضعف نسخة في اللهجة (٠٫٢٣) والجديدة ٠٫٩٢. ينتظر قرارك.'),
 'S09': ('أُرسل', 'فحص آلي واحد لم يمر (حركة الفم في السطر ٥). القياس اللهجي ٠٫٨٩.'),
 'S10': ('أُرسل، وقد يُعاد', 'الجديدة ٠٫٨١ مقابل ٠٫٦٦. ينتظر قرارك.'),
 'S12': ('أُرسل', 'قياس اللهجة ٠٫٨٠. الجديدة ٠٫٨٣ (فرق صغير).'),
 'S13': ('لم يُصوَّر بعد', 'محجوز حتى تحكم بأذنك على «بيجيب».'),
 'S14': ('أُرسل، وقد يُعاد', 'الجديدة ٠٫٦٦ مقابل ٠٫٦٠ (فرق صغير).'),
}
EXTRA = {
 'S09': ['تم التحقق من عبارتَي «أبريل 2015» و«كتير من دراساتها صغيرة» من نص المراجعة المنشورة (Withdrawal of antihypertensive medication: a systematic review, J Hypertens 2017؛ PubMed 28486271): البحث الأدبي حتى 30 أبريل 2015، و15 من 29 دراسة عدد المشاركين فيها أقل من 80. https://doi.org/10.1097/HJH.0000000000001405'],
}
order = ['S02','S03','S05','S06','S07','S08','S09','S10','S12','S13','S14']
data = []
for k in order:
    p = packs.get(k)
    st = STATUS[k]
    if not p:
        data.append({'id': k, 'status': st[0], 'status_note': st[1], 'missing': True})
        continue
    d = dict(p); d['id'] = k; d['status'] = st[0]; d['status_note'] = st[1]
    d['extra'] = EXTRA.get(k, [])
    data.append(d)

blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
html = '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>حزم النشر: Doctor Awad Shorts</title>
<meta name="claude:search" content="Private checklist of upload-ready caption packs for eleven short health videos in Egyptian Arabic: YouTube title, description, tags, Instagram, TikTok and Facebook captions, pinned comment and review notes. Each field has a copy button. Looks like a simple mobile document with collapsible sections.">
<style>
:root{--bg:#f6f4ef;--card:#fff;--ink:#1d2a33;--mut:#5d6b75;--line:#ddd8cc;--acc:#0e5a6b;--warn:#8a5a00;--warnbg:#fff4d6}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;padding:14px 14px 60px}
h1{font-size:1.35rem;margin:6px 0 4px}
.sub{color:var(--mut);margin:0 0 12px;font-size:.95rem}
.banner{background:var(--warnbg);border:1px solid #e6c870;color:var(--warn);border-radius:10px;padding:10px 12px;margin:10px 0 16px;font-size:.95rem}
.banner b{display:block;margin-bottom:2px}
details{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:10px 0;overflow:hidden}
summary{cursor:pointer;padding:12px 14px;font-weight:700;list-style:none;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
summary::-webkit-details-marker{display:none}
.tag{font-size:.78rem;font-weight:600;background:#e8f1f3;color:var(--acc);border-radius:99px;padding:2px 9px}
.tag.hold{background:#f3e3e3;color:#8a2b2b}
.tag.ok{background:#e4f2e6;color:#25692e}
.body{padding:2px 14px 14px}
.stnote{color:var(--mut);font-size:.9rem;margin:0 0 8px}
.f{margin:12px 0}
.fh{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px}
.fh span{font-weight:700;font-size:.92rem;color:var(--acc)}
button.cp{font:inherit;font-size:.82rem;border:1px solid var(--acc);color:var(--acc);background:#fff;border-radius:8px;padding:3px 12px;cursor:pointer}
button.cp.done{background:var(--acc);color:#fff}
pre{white-space:pre-wrap;word-wrap:break-word;margin:0;background:#faf8f3;border:1px solid var(--line);border-radius:8px;padding:9px 11px;font:inherit;font-size:.93rem;direction:rtl;unicode-bidi:plaintext}
.chars{color:var(--mut);font-size:.78rem}
.notes{margin:8px 0 0;padding:0 18px;color:var(--mut);font-size:.88rem}
.notes li{margin:3px 0}
.sev-fix{color:#8a5a00;font-weight:700}
.sev-blocker{color:#8a2b2b;font-weight:700}
h2{font-size:1rem;margin:18px 0 4px}
.ck{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:8px 14px}
.ck li{margin:4px 0}
</style>
</head>
<body>
<h1>حزم النشر: Doctor Awad Shorts</h1>
<p class="sub">١١ فيديو. كل حقل عليه زر نسخ. هذه الصفحة خاصة بك فقط.</p>
<div class="banner"><b>لم يُنشر أي شيء ولم يُرفع أي شيء.</b>
هذه نصوص جاهزة فقط. النشر لا يحدث إلا بعد أن تشاهد كل فيديو وتوافق عليه بنفسك. النصوص التي تقتبس جملًا منطوقة قد تتغير بعد أي إعادة تصوير بصوت جديد. جملة الإفصاح عن الذكاء الاصطناعي موحّدة في كل المنصات: «المقدّم والصوت مولّدين بالذكاء الاصطناعي (AI): نسخة رقمية من د. أحمد عوض».</div>
<div id="list"></div>
<h2>عند الرفع (لكل فيديو)</h2>
<ul class="ck">
<li>فعّل تسمية «محتوى معدّل أو اصطناعي» في يوتيوب ستوديو (نعم)، وما يقابلها في إنستغرام وتيك توك وفيسبوك.</li>
<li>أبقِ جملة الإفصاح عن الذكاء الاصطناعي في الفيديو والوصف.</li>
<li>تصنيف يوتيوب: تعليم (27). ليس موجّهًا للأطفال.</li>
<li>خصوصية يوتيوب: قرارك (الافتراضي خاص حتى تقرر).</li>
<li>راجع صفحات المصادر (CSEP وAASM وCDC وغيرها) يوم النشر حسب ملاحظة كل حزمة.</li>
</ul>
<script id="d" type="application/json">__DATA__</script>
<script>
(function(){
  var data = JSON.parse(document.getElementById('d').textContent);
  var list = document.getElementById('list');
  function el(t, c, x){ var e = document.createElement(t); if(c) e.className = c; if(x != null) e.textContent = x; return e; }
  function copy(text, btn){
    function ok(){ btn.classList.add('done'); btn.textContent = 'تم النسخ'; setTimeout(function(){ btn.classList.remove('done'); btn.textContent = 'نسخ'; }, 1600); }
    try{ navigator.clipboard.writeText(text).then(ok, fallback); }catch(e){ fallback(); }
    function fallback(){
      var pre = btn.parentNode.parentNode.querySelector('pre'); if(!pre) return;
      var r = document.createRange(); r.selectNodeContents(pre);
      var s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      btn.textContent = 'حدّد النص وانسخه';
    }
  }
  function field(parent, label, text, limit){
    if(!text) return;
    var f = el('div','f'), h = el('div','fh');
    var l = el('span', null, label);
    var right = el('div');
    var n = el('span','chars', ' ' + text.length + (limit ? '/' + limit : '') + ' حرف');
    n.style.fontWeight = '400';
    l.appendChild(n);
    var b = el('button','cp','نسخ'); b.type = 'button';
    b.addEventListener('click', function(){ copy(text, b); });
    h.appendChild(l); h.appendChild(b);
    f.appendChild(h); f.appendChild(el('pre', null, text));
    parent.appendChild(f);
  }
  data.forEach(function(p){
    var d = el('details');
    var s = el('summary');
    s.appendChild(el('span', null, p.id + (p.yt_title ? ' · ' + p.yt_title : '')));
    var hold = /لم يُصوَّر/.test(p.status);
    s.appendChild(el('span', 'tag ' + (hold ? 'hold' : 'ok'), p.status));
    d.appendChild(s);
    var b = el('div','body');
    b.appendChild(el('p','stnote', p.status_note));
    if(p.missing){ b.appendChild(el('p','stnote','حزمة النشر لهذا الفيديو قيد المراجعة.')); }
    else{
      field(b, 'عنوان يوتيوب', p.yt_title, 100);
      field(b, 'وصف يوتيوب', p.yt_description, 5000);
      field(b, 'وسوم يوتيوب', (p.yt_tags || []).join(', '), 500);
      field(b, 'إنستغرام', p.instagram, 2200);
      field(b, 'تيك توك', p.tiktok, 2200);
      field(b, 'فيسبوك', p.facebook);
      field(b, 'التعليق المثبّت', p.pinned_comment);
      field(b, 'مطابقة الأرقام', p.number_check);
      var all = (p.issues || []).filter(function(i){ return i.severity !== 'nit'; });
      var nits = (p.issues || []).filter(function(i){ return i.severity === 'nit'; });
      if(all.length || nits.length || (p.extra||[]).length){
        b.appendChild(el('div','fh')).appendChild(el('span', null, 'ملاحظات المراجعة'));
        var ul = el('ul','notes');
        all.concat(nits).forEach(function(i){
          var li = el('li');
          var sv = el('span', i.severity === 'blocker' ? 'sev-blocker' : (i.severity === 'fix' ? 'sev-fix' : ''), i.severity === 'nit' ? '' : (i.severity === 'blocker' ? 'مانع: ' : 'تم تعديله: '));
          li.appendChild(sv);
          li.appendChild(document.createTextNode(i.field + ': ' + i.problem + ' ← ' + i.fix));
          ul.appendChild(li);
        });
        (p.extra||[]).forEach(function(x){ ul.appendChild(el('li', null, x)); });
        b.appendChild(ul);
      }
    }
    d.appendChild(b); list.appendChild(d);
  });
})();
</script>
</body>
</html>
'''.replace('__DATA__', blob)
open(out, 'w', encoding='utf-8').write(html)
print('wrote', out, len(html), 'bytes;', sum(1 for d in data if not d.get('missing')), 'of', len(data), 'packs filled')
