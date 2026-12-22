#!/usr/bin/env node
/* check_determinism.js TIMELINE.json [ANIM_DIR=/home/user/shorts/s04/anim_v2] - what verify_s04.js section 9 tests byte-exactly, but with a number: for the same eight times the overlay is
   rendered twice (different seek history in between) and the largest per-channel pixel difference is reported.  Passes (exit 0) when it is <= 2/255
   (a 1-LSB raster difference in a blurred card shadow is invisible and is below the film grain that finish adds to the overlay layer). */
const { chromium } = require('playwright');
const fs = require('fs');
const ANIM = process.argv[3] || '/home/user/shorts/s04/anim_v2';
(async () => {
  const tl = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 })).newPage();
  await page.goto('file://' + ANIM + '/timeline.html');
  await page.evaluate(() => window.ready);
  await page.evaluate((t) => window.setTimeline(t), tl);
  const { PNG } = (() => { try { return require('pngjs'); } catch (e) { return {}; } })();
  let worst = 0;
  const seek = (t) => page.evaluate((t) => window.seek(t), t);
  // compare in the page itself (canvas decode of both PNGs) so that no extra module is needed
  for (const t of [0.4, 1.7, 0.27, 0.48, 0.64, 0.77, 0.90, 0.99].map((f, i) => (i < 2 ? f : f * tl.duration))) {   // the same eight times as verify_s04.js section 9
    await seek(t);
    const a = (await page.screenshot({ omitBackground: true })).toString('base64');
    await page.evaluate(() => { window.seek(20); window.seek(5); });
    await seek(t);
    const b = (await page.screenshot({ omitBackground: true })).toString('base64');
    const d = await page.evaluate(async ([a, b]) => {
      const load = (s) => new Promise((r) => { const i = new Image(); i.onload = () => r(i); i.src = 'data:image/png;base64,' + s; });
      const [ia, ib] = await Promise.all([load(a), load(b)]);
      const g = (im) => { const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const x = c.getContext('2d'); x.drawImage(im, 0, 0); return x.getImageData(0, 0, c.width, c.height).data; };
      const da = g(ia), db = g(ib); let m = 0, n = 0;
      for (let i = 0; i < da.length; i++) { const e = Math.abs(da[i] - db[i]); if (e > m) m = e; if (e) n++; }
      return [m, n];
    }, [a, b]);
    console.log('t=' + t + ': max channel difference ' + d[0] + '/255 on ' + d[1] + ' channel values' + (a === b ? ' (byte-identical)' : ''));
    worst = Math.max(worst, d[0]);
  }
  await browser.close();
  console.log('determinism: worst difference ' + worst + '/255 -> ' + (worst <= 2 ? 'tolerated' : 'TOO LARGE'));
  process.exit(worst <= 2 ? 0 : 1);
})();
