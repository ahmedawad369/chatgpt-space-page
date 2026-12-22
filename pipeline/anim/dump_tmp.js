const { chromium } = require('playwright');
const fs=require('fs'),path=require('path');
(async()=>{
 const tl=JSON.parse(fs.readFileSync(path.join(__dirname,'timeline.json'),'utf8'));
 const br=await chromium.launch(); const page=await (await br.newContext({viewport:{width:1080,height:1920}})).newPage();
 await page.goto('file://'+path.join(__dirname,'timeline.html')); await page.evaluate(()=>window.ready); await page.evaluate(t=>window.setTimeline(t),tl);
 for (const t of process.argv.slice(2).map(Number)) {
  await page.evaluate(t=>window.seek(t),t);
  const r=await page.evaluate(()=>{const out=[];document.querySelectorAll('svg text').forEach(e=>{let op=1,n=e;while(n&&n.nodeType===1&&n.tagName.toLowerCase()!=='svg'){if(n.getAttribute('display')==='none'){op=0;break;}const o=n.getAttribute('opacity');if(o!==null)op*=parseFloat(o);n=n.parentNode;}const r=e.getBoundingClientRect();if(op>0&&r.width>1)out.push([e.textContent.slice(0,30),op.toFixed(2),Math.round(r.left),Math.round(r.top)]);});return {st:window.debugState(),out};});
  console.log(t, JSON.stringify(r));
 }
 await br.close();
})();
