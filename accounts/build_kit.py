#!/usr/bin/env python3
"""Build the private account-opening kit page. Data only; nothing is created, posted or sent."""
import json, sys
out = sys.argv[1]

AI_AR = 'المقدّم والصوت مولّدين بالذكاء الاصطناعي'
LIM = {'ig': 150, 'tt': 80, 'x': 160}

ids = [
 {'key':'A','title':'A · طبيب عربي (الأساسي)','status':'موجود على يوتيوب (@DrAwad_live). باقي المنصات تتفتح.',
  'name':'Doctor Awad | د. عوض',
  'yt_desc':'معلومة صحية بالمصري في أقل من دقيقة، من د. أحمد عوض، طبيب أسرة (MBBCh, MSc, LMCC, CCFP).\nالمقدّم والصوت في الفيديوهات مولّدين بالذكاء الاصطناعي (AI): نسخة رقمية من د. أحمد عوض.\nالمعلومات عامة للتوعية، ومش بديل عن الكشف أو الاستشارة الطبية.',
  'bio':{'ig':'طبيب أسرة (MBBCh, MSc, LMCC, CCFP) | معلومة صحية بالمصري في دقيقة | مقدّم وصوت AI | مش بديل لدكتورك',
         'tt':'معلومة طبية بالمصري في دقيقة | مقدّم وصوت AI | مش بديل لدكتورك',
         'x':'طبيب أسرة (MBBCh, MSc, LMCC, CCFP). معلومات صحية بالمصري، بمصادرها. المقدّم والصوت مولّدين بالـAI. مش بديل لدكتورك.'},
  'handles':{'yt':['DrAwad_live (موجود)'],'tt':['drawad_live','doctorawad.live','dr.awad.live'],'ig':['drawad_live','doctorawad.live','dr.awad.live'],'x':['DrAwad_live','DrAwadLive','DoctorAwad_ar']},
  'content':'نفس سلسلة الـShorts الحالية (S02 إلى S14). كل فيديو بمصادره.',
  'gate':''},
 {'key':'B','title':'B · استشارات علاقات اجتماعية','status':'جديد. الاسم مقترح، غيّره زي ما تحب. (اختيارك: علاقات اجتماعية)',
  'name':'علاقات صح | أحمد عوض',
  'yt_desc':'نصائح عامة عن العلاقات الاجتماعية: التواصل، الحدود، الخلافات في العيلة والشغل. بالمصري وبمصادر لما يكون في دراسات.\nالمحتوى للتوعية، مش علاج نفسي ولا استشارة فردية. الحالات اللي بتتحكي حالات مركّبة مش ناس حقيقية.\nالمقدّم والصوت في الفيديوهات مولّدين بالذكاء الاصطناعي (AI): نسخة رقمية من أحمد عوض.',
  'bio':{'ig':'علاقات وتواصل بالمصري في دقيقة | حالات مركّبة مش ناس حقيقية | مش علاج نفسي | مقدّم وصوت AI',
         'tt':'علاقات وتواصل بالمصري | حالات مركّبة | مش علاج | مقدّم AI',
         'x':'علاقات اجتماعية وتواصل بالمصري، بمصادر لما تتوفر. حالات مركّبة مش ناس حقيقية. توعية مش علاج نفسي. المقدّم والصوت مولّدين بالـAI.'},
  'handles':{'yt':['alakat.sah','alakatsah','relationshipswithawad'],'tt':['alakat.sah','alakatsah','relationshipswithawad'],'ig':['alakat.sah','alakatsah','relationshipswithawad'],'x':['alakat_sah','alakatsah','relationsawad']},
  'content':'٥ أفكار أولى: الاعتذار الصح، قول لأ من غير خناق، الخلاف مع الأهل، سماع من غير ما تدافع، حدود الشغل. من غير أسماء ناس حقيقية.',
  'gate':'توعية مش علاج. ما أقدمش نصيحة فردية ولا تشخيص. في أي كلام عن عنف أو أذى النفس: أرقام الطوارئ المحلية بس (مش هخترع أرقام خطوط مساعدة). ولو الاسم «استشارات» وبتبيع خدمة فده إعلان يخضع لقواعد CPSA: من غير شهادات عملاء أو عروض.'},
 {'key':'C','title':'C · تطوير الذات','status':'جديد. الاسم مقترح، غيّره زي ما تحب. (اختيارك: تطوير الذات)',
  'name':'تطوير الذات | أحمد عوض',
  'yt_desc':'عادات وتفكير وتنظيم وقت وتطوير ذات بالمصري، بخطوات صغيرة وبمصادر لما يكون في دراسات.\nالمحتوى للتوعية ومش وعود بنتائج. الحالات اللي بتتحكي مركّبة مش ناس حقيقية.\nالمقدّم والصوت في الفيديوهات مولّدين بالذكاء الاصطناعي (AI): نسخة رقمية من أحمد عوض.',
  'bio':{'ig':'عادات وتفكير وتنظيم وقت بالمصري في دقيقة | خطوات صغيرة | مفيش وعود بنتائج | مقدّم وصوت AI',
         'tt':'تطوير ذات بالمصري في دقيقة | مفيش وعود | مقدّم AI',
         'x':'تطوير الذات بالمصري: عادات وتفكير وتنظيم وقت بخطوات صغيرة. توعية ومفيش وعود بنتائج. المقدّم والصوت مولّدين بالـAI.'},
  'handles':{'yt':['selfgrowth.awad','growwithawad','awad.selfgrowth'],'tt':['selfgrowth.awad','growwithawad','awad.selfgrowth'],'ig':['selfgrowth.awad','growwithawad','awad.selfgrowth'],'x':['selfgrowth_awad','growwithawad','awadgrowth']},
  'content':'٥ أفكار أولى: عادة صغيرة بتغيّر يومك، قاعدة الدقيقتين، النوم والتركيز (بمصادر)، تأجيل المهام، مراجعة الأسبوع.',
  'gate':'مفيش وعود بنتائج ولا «اشترك في كورس». أي ادعاء علمي بمصدره. ما بتكلمش عن علاج حالات نفسية.'},
 {'key':'D','title':'D · طبيب بالإنجليزي','status':'جديد. نفس مواضيع الطبيب العربي مترجمة (الترجمة مسموحة حسب قواعد X).',
  'name':'Dr. Ahmed Awad | Family Doctor',
  'yt_desc':'Evidence-based health in under a minute, from Dr. Ahmed Awad, family physician (MBBCh, MSc, LMCC, CCFP).\nThe presenter and voice in these videos are AI-generated (a digital likeness of Dr. Ahmed Awad).\nGeneral information only, not a substitute for medical advice.',
  'bio':{'ig':'Family physician (MBBCh, MSc, LMCC, CCFP). Evidence-based health in 60 seconds. AI-generated presenter & voice. Not medical advice.',
         'tt':'Evidence-based health in 60s | AI-generated presenter | Not medical advice',
         'x':'Family physician (MBBCh, MSc, LMCC, CCFP). Evidence-based health, with sources. AI-generated presenter & voice. Not medical advice.'},
  'handles':{'yt':['dr.ahmedawad','drahmedawad_en','ahmedawadfamilydoc'],'tt':['dr.ahmedawad','drahmedawad_en','ahmedawadfamilydoc'],'ig':['dr.ahmedawad','drahmedawad_en','ahmedawadfamilydoc'],'x':['drahmedawad_en','dr_ahmedawad','ahmed_awad_dr']},
  'content':'فيديوهات الطبيب العربي بعد الترجمة، بنفس المصادر ونفس شروط المراجعة (جهة كندية + أمريكية + أوروبية لكل نقطة).',
  'gate':'محتاج صوت إنجليزي من صوتك أنت (استنساخ أو تسجيل). مش هستخدم صوت حد تاني.'},
 {'key':'E','title':'E · فهّم العالم جيل Z','status':'جديد. الاسم مقترح، غيّره زي ما تحب. بالإنجليزي للجمهور العالمي.',
  'name':'Gen Z Decoded | Ahmed Awad',
  'yt_desc':'Short, research-based videos that help the world understand Gen Z: how they work, learn, spend, date, and talk online.\nStatistics always name the survey or study behind them. No stereotypes, no mental-health advice.\nThe presenter and voice are AI-generated (a digital likeness of Ahmed Awad).',
  'bio':{'ig':'Helping the world understand Gen Z, with sources. Research-based, no stereotypes. AI-generated presenter & voice.',
         'tt':'Understanding Gen Z, with sources | AI-generated presenter',
         'x':'Helping the world understand Gen Z. Every number names its survey or study. No stereotypes. AI-generated presenter & voice.'},
  'handles':{'yt':['genz.decoded','genz.explained','awadongenz'],'tt':['genz.decoded','genz.explained','awadongenz'],'ig':['genz.decoded','genz.explained','awadongenz'],'x':['genz_decoded','genzexplained','awadongenz']},
  'content':'٥ أفكار أولى: كيف يتواصل جيل Z، الشغل والـburnout بالأرقام من مسح باسم الجهة، الفلوس والادخار، المواعدة والصداقة أونلاين، التعلّم من الفيديو. كل رقم بمصدره.',
  'gate':'كل إحصائية بجهتها (اسم المسح أو الدراسة واللي أصدرها). من غير تعميمات على «كل الجيل». بدون نصيحة نفسية. الأرقام تتراجع من مصدرها قبل الفيديو.'},
]

ytcheck = {
 'DrAwad_live':'موجودة (قناتك)','dr.ahmedawad':'تبان متاحة','drahmedawad_en':'تبان متاحة','ahmedawadfamilydoc':'تبان متاحة',
 'leadershipreform':'تبان متاحة','awadleadership':'تبان متاحة','reformwithawad':'تبان متاحة',
 'alakat.sah':'تبان متاحة','genz.decoded':'تبان متاحة','genz.explained':'تبان متاحة','awadongenz':'تبان متاحة','alakatsah':'تبان متاحة','relationshipswithawad':'تبان متاحة','selfgrowth.awad':'تبان متاحة','growwithawad':'تبان متاحة','awad.selfgrowth':'تبان متاحة',
}
notes_taken = []

for i in ids:
    for p,t in i['bio'].items():
        assert len(t) <= LIM[p], (i['key'],p,len(t))
    assert 'AI' in i['bio']['ig'] or 'الذكاء' in i['bio']['ig'] or 'AI' in i['bio']['ig']
    for p,t in i['bio'].items():
        i['bio'][p] = {'text':t,'len':len(t),'limit':LIM[p]}
    i['yt_checked'] = [{'h':h,'s':ytcheck.get(h.split(' ')[0],'لم تُفحص')} for h in i['handles']['yt']]
    i['x_len'] = [{'h':h,'n':len(h),'ok':len(h)<=15} for h in i['handles']['x']]
    assert all(x['ok'] for x in i['x_len']), i['key']

page = {
 'ids': ids,
 'taken': notes_taken,
 'who': {
  'me': ['أكتب الأسماء والبيو ووصف القنوات وخطط الصور والبانر.','أجهز الفيديوهات والكابشن ومسودات النشر لكل حساب.','أقرا التعليقات وأكتب ردود عامة (من غير نصيحة فردية) وإنت توافق عليها.','أراجع الأداء وأقولك إيه يتكرر وإيه يتوقف.'],
  'you': ['تفتح الحسابات بإيدك: التحقق بالتليفون والإيميل والكابتشا وقبول الشروط بتتعمل بشخصك بس.','تضع كلمة سر قوية مختلفة لكل حساب في مدير كلمات السر، وتفعّل التحقق بخطوتين بتطبيق مصادقة.','تضغط ربط الحساب في vidIQ بنفسك (الرابط ليك أنت بس).','ماحدش يبعتلي كلمة سر أبدًا. لو حد طلبها باسم المنصة فده احتيال.']},
 'steps': {
  'yt':['من حساب جوجل بتاعك افتح YouTube Studio، واختار «إنشاء قناة جديدة» بحساب علامة تجارية (Brand Account). مفيش إيميل ولا رقم جديد.','حط الاسم، وبعدين الـhandle من خانة «تخصيص».','حط الصورة (٨٠٠×٨٠٠) والبانر (٢٥٦٠×١٤٤٠ والكلام جوه المنتصف ١٥٤٦×٤٢٣) ووصف القناة.','فعّل التحقق بالتليفون من إعدادات القناة (بيفتح الرفع الطويل والصور المصغرة المخصصة).','اختار «نعم» لخيار «محتوى معدّل أو اصطناعي» في إعدادات الرفع الافتراضية.'],
  'tt':['سجّل من التطبيق بالإيميل المخصص للهوية.','حط الاسم والـusername وصورة البروفايل والبيو.','حساب Business بيحدد الموسيقى بمكتبة التجاري فقط، فاختار نوع الحساب بتأنٍّ.','فعّل التحقق بخطوتين من الإعدادات.'],
  'ig':['سجّل بالإيميل المخصص للهوية.','حوّل الحساب لـProfessional (Creator للشخصية، Business للشركة).','حط البيو وصورة البروفايل. أوقف مشاركة الرقم الشخصي.','فعّل التحقق بخطوتين بتطبيق مصادقة.'],
  'x':['سجّل بالإيميل المخصص للهوية.','الـhandle أقصاه ١٥ حرف. حط البيو والصورة والهيدر (١٥٠٠×٥٠٠).','فعّل التحقق بخطوتين بتطبيق مصادقة.']},
 'order':['افتح حسابات يوتيوب الأول (٤ قنوات جديدة من غير تليفون جديد)، وبعدها ١–٢ حساب في اليوم على باقي المنصات بدل ما كلهم يتفتحوا في ساعة. ده ترتيب أنا مقترحه ومش قاعدة رسمية من المنصات.','افتح حسابات الهوية لما يبقى جاهز لها أول ٥ فيديوهات، مش قبل. أولوية الإنتاج المقترحة: A ثم D (ترجمة نفس الفيديوهات) ثم E ثم B ثم C.','بعد كل حساب: اربطه في vidIQ، وأنا أجهز أول مسودة.','أول ٧ أيام: ما نعملش متابعات ولا تفاعل جماعي. نبدأ بنشر فيديو بدون أي حيل.'],
 'rules':['كل حساب بمحتواه الخاص. ما بنكررش نفس الفيديو على حسابات الهويات المختلفة.','العربي والإنجليزي لنفس المعلومة مسموح (ترجمة).','كل فيديو بإفصاح الذكاء الاصطناعي في الوصف والفيديو، وبعلامة المنصة للمحتوى الاصطناعي.','حسابات الطبيب: من غير شهادات مرضى أو ادعاء نتائج أفضل أو عروض أو أسماء عيادة.','مفيش شراء متابعين ولا مجموعات تبادل تفاعل ولا رسائل جماعية.'],
}
blob = json.dumps(page, ensure_ascii=False).replace('</','<\\/')
html = '''<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>عدّة فتح حسابات التواصل</title>
<meta name="claude:search" content="Private checklist for opening a small set of social media accounts for four content identities across YouTube, TikTok, Instagram and X: proposed names, handles, bios with character counts, sign-up steps and who does what. Each text has a copy button. Simple mobile document with collapsible sections.">
<style>
:root{--bg:#f6f4ef;--card:#fff;--ink:#1d2a33;--mut:#5d6b75;--line:#ddd8cc;--acc:#0e5a6b;--warn:#8a5a00;--warnbg:#fff4d6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;padding:14px 14px 60px}
h1{font-size:1.3rem;margin:6px 0 4px}h2{font-size:1.05rem;margin:20px 0 6px}.sub{color:var(--mut);font-size:.93rem;margin:0 0 10px}
.banner{background:var(--warnbg);border:1px solid #e6c870;color:var(--warn);border-radius:10px;padding:10px 12px;margin:10px 0 14px;font-size:.93rem}
details{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:10px 0;overflow:hidden}
summary{cursor:pointer;padding:12px 14px;font-weight:700;list-style:none}summary::-webkit-details-marker{display:none}
.b{padding:2px 14px 14px}.st{color:var(--mut);font-size:.9rem;margin:0 0 6px}
.f{margin:10px 0}.fh{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:4px}.fh span{font-weight:700;font-size:.9rem;color:var(--acc)}
.fh em{font-style:normal;font-weight:400;color:var(--mut);font-size:.78rem}
button.cp{font:inherit;font-size:.8rem;border:1px solid var(--acc);color:var(--acc);background:#fff;border-radius:8px;padding:3px 12px;cursor:pointer}button.cp.d{background:var(--acc);color:#fff}
pre{white-space:pre-wrap;word-wrap:break-word;margin:0;background:#faf8f3;border:1px solid var(--line);border-radius:8px;padding:8px 10px;font:inherit;font-size:.92rem;unicode-bidi:plaintext}
ul{padding:0 20px;margin:6px 0}li{margin:4px 0}.tag{display:inline-block;font-size:.78rem;background:#e8f1f3;color:var(--acc);border-radius:99px;padding:1px 9px;margin:0 0 0 6px}
.gate{background:#fbeeee;border:1px solid #e3b9b9;color:#7a2b2b;border-radius:8px;padding:6px 10px;font-size:.9rem;margin:8px 0}
.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:6px 14px}
</style></head><body>
<h1>عدّة فتح حسابات التواصل</h1>
<p class="sub">٥ هويات × ٤ منصات = ٢٠ حساب. كل حاجة هنا اقتراح تعدّله.</p>
<div class="banner"><b>ما اتفتح أي حساب.</b> فتح الحساب نفسه بيتم بإيدك لأن المنصات بتطلب تحقق بالتليفون والكابتشا وقبول الشروط من صاحب الحساب. الصفحة دي خاصة بيك.</div>
<div id="r"></div>
<script id="d" type="application/json">__DATA__</script>
<script>
(function(){
var D=JSON.parse(document.getElementById('d').textContent),R=document.getElementById('r');
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function cp(text,b){function ok(){b.classList.add('d');b.textContent='تم';setTimeout(function(){b.classList.remove('d');b.textContent='نسخ'},1500)}
 function fb(){var p=b.parentNode.parentNode.querySelector('pre');if(!p)return;var r=document.createRange();r.selectNodeContents(p);var s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent='حدّد وانسخ'}
 try{navigator.clipboard.writeText(text).then(ok,fb)}catch(e){fb()}}
function field(par,label,text,meta){var f=el('div','f'),h=el('div','fh'),l=el('span',null,label);if(meta){l.appendChild(document.createTextNode(' '));l.appendChild(el('em',null,meta))}
 var b=el('button','cp','نسخ');b.type='button';b.addEventListener('click',function(){cp(text,b)});h.appendChild(l);h.appendChild(b);f.appendChild(h);f.appendChild(el('pre',null,text));par.appendChild(f)}
function list(par,arr){var u=el('ul');arr.forEach(function(x){u.appendChild(el('li',null,x))});par.appendChild(u)}
function sec(title){R.appendChild(el('h2',null,title))}
sec('مين بيعمل إيه');
var w=el('div','box');w.appendChild(el('b',null,'أنا:'));list(w,D.who.me);w.appendChild(el('b',null,'إنت:'));list(w,D.who.you);R.appendChild(w);
sec('الهويات');
var PL={yt:'يوتيوب',tt:'تيك توك',ig:'إنستجرام',x:'X'};
D.ids.forEach(function(i){
 var d=el('details'),s=el('summary',null,i.title);d.appendChild(s);var b=el('div','b');
 b.appendChild(el('p','st',i.status));
 if(i.gate)b.appendChild(el('div','gate',i.gate));
 field(b,'الاسم الظاهر',i.name);
 field(b,'وصف قناة يوتيوب',i.yt_desc,i.yt_desc.length+' حرف');
 ['ig','tt','x'].forEach(function(p){var o=i.bio[p];field(b,'بيو '+PL[p],o.text,o.len+'/'+o.limit+' حرف')});
 ['yt','tt','ig','x'].forEach(function(p){
  var hs=i.handles[p];var lines=hs.map(function(h,k){
    var chk='';if(p==='yt'){var c=i.yt_checked[k];if(c)chk='  ← '+c.s}
    if(p==='x'){var n=i.x_len[k];if(n)chk='  ('+n.n+' حرف)'}
    return (k+1)+'. @'+h+chk});
  field(b,'الـhandle على '+PL[p]+' (بالترتيب)',lines.join('\\n'));});
 b.appendChild(el('p','st','المحتوى: '+i.content));
 d.appendChild(b);R.appendChild(d)});
sec('خطوات الفتح لكل منصة');
['yt','tt','ig','x'].forEach(function(p){var d=el('details');d.appendChild(el('summary',null,PL[p]));var b=el('div','b');list(b,D.steps[p]);d.appendChild(b);R.appendChild(d)});
sec('الترتيب المقترح');var o=el('div','box');list(o,D.order);R.appendChild(o);
sec('قواعد ثابتة');var q=el('div','box');list(q,D.rules);R.appendChild(q);
sec('ملاحظة على الأسماء');
var n=el('div','box');list(n,['فحصت صفحات يوتيوب العامة فقط. كل الأسماء المقترحة ظهرت غير موجودة وقت الفحص، لكن ده مش ضمان إنها هتتسجل.','تيك توك وإنستجرام وX ما قدرتش أفحصهم من هنا بشكل موثوق، فهتعرف وقت التسجيل. جرّب الأسماء بالترتيب.','الـhandle على X أقصاه ١٥ حرف.']);R.appendChild(n);
})();
</script></body></html>'''.replace('__DATA__', blob)
open(out,'w',encoding='utf-8').write(html)
print('ok', len(html))
