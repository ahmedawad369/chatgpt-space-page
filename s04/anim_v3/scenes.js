/* scenes.js - one scene per beat. Each scene builds its SVG once into `stage` (local coords, origin top-left of the
 * illustration area) and exposes update(env) = pure function of env.lt (time inside the beat).
 * env.at = authored time (lt compressed when a beat is shorter than the scene's `ref`), env.t = absolute time.
 * Panel stage is 844 x 262 px (real pixels, no scaling); the STEP pill sits on its top-left corner (x < 230, y < 52): keep that corner free.
 * Medical content is limited to SPEC.md. */
'use strict';
(function () {
  const C = L.C, F = window.F, el = L.el, g = L.g;
  const S = (window.SCENES = {});
  const pop = (at, t0, d) => L.spring(L.seg(at, t0, d || 0.6));
  const fade = (at, t0, d) => L.eOut3(L.seg(at, t0, d || 0.3));

  S.__blank = { ref: 2, chrome: (b) => ({ pill: b.step ? 'STEP ' + b.step + ' / 7' : null, label: b.label }), build() { return { update() {} }; } };

  /* =============================================================================================== HOOK */
  S.hook = {
    ref: 2.9,
    chrome: () => ({ pill: 'BLOOD PRESSURE', lower: ['Dr. Ahmed Awad', 'Family Physician'] }),
    build(stage, b, env) {
      const W = env.w, H = env.h;
      const root = g(stage);
      const panelG = L.grad('hkBg', [[0, '#16705A'], [0.6, '#0E4A39'], [1, '#08291F']], { type: 'radial', cx: 0.3, cy: 0.3, r: 1.0 });
      el('rect', { width: W, height: H, rx: 34, fill: panelG }, root);
      const clip = el('clipPath', { id: 'hkClip' }, L.defs); el('rect', { width: W, height: H, rx: 34 }, clip);
      const inner = g(root, { 'clip-path': 'url(#hkClip)' });
      // ECG paper grid
      for (let x = 0; x <= W; x += 24) el('line', { x1: x, y1: 0, x2: x, y2: H, stroke: C.goldL, 'stroke-width': x % 120 === 0 ? 1.6 : 0.8, opacity: x % 120 === 0 ? 0.16 : 0.07 }, inner);
      for (let y = 0; y <= H; y += 24) el('line', { x1: 0, y1: y, x2: W, y2: y, stroke: C.goldL, 'stroke-width': y % 120 === 0 ? 1.6 : 0.8, opacity: y % 120 === 0 ? 0.16 : 0.07 }, inner);
      el('ellipse', { cx: 120, cy: 150, rx: 190, ry: 160, fill: '#F2D98A', opacity: 0.1 }, inner);
      el('rect', { x: 1.5, y: 1.5, width: W - 3, height: H - 3, rx: 33, fill: 'none', stroke: C.gold, 'stroke-opacity': 0.4, 'stroke-width': 3 }, root);

      // heading
      const head = g(root);
      const HX = 246, HS = 50;
      const hw1 = L.measure('BP ', HS, 800);
      const t1 = L.text(head, 'BP', { x: HX, y: 90, 'font-size': HS, 'font-weight': 800, fill: C.cream });
      const t2 = L.text(head, 'WRONG?', { x: HX + hw1, y: 90, 'font-size': HS, 'font-weight': 800, fill: C.goldL });
      const t2w = L.measure('WRONG?', HS, 800);

      // big 7 with counter
      const gold7 = L.grad('gold7', [[0, '#FFF1B8'], [0.35, '#EBCB6A'], [0.75, '#D4AF37'], [1, '#9C7A16']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const sevenG = g(root);
      const glow = el('circle', { cx: 112, cy: 150, r: 120, fill: C.gold, opacity: 0.0 }, inner);
      const seven = L.text(sevenG, '0', { x: 112, y: 240, 'text-anchor': 'middle', 'font-size': 250, 'font-weight': 900, fill: gold7, stroke: '#4B3A0A', 'stroke-width': 3, 'paint-order': 'stroke', 'stroke-linejoin': 'round' });
      const sevenSh = L.text(sevenG, '0', { x: 118, y: 250, 'text-anchor': 'middle', 'font-size': 250, 'font-weight': 900, fill: '#000', opacity: 0.22 });
      sevenG.insertBefore(sevenSh, seven);
      const sevenGlint = el('rect', { x: -60, y: 60, width: 40, height: 200, fill: '#fff', opacity: 0.0, transform: 'skewX(-18)' }, sevenG);

      // STEPS
      const stepsG = g(root);
      const steps = L.text(stepsG, 'STEPS', { x: HX, y: 176, 'font-size': 88, 'font-weight': 800, fill: C.cream, 'letter-spacing': 3 });
      const sw = L.measure('STEPS', 88, 800, 3);
      const ul = el('rect', { x: HX, y: 190, width: sw, height: 8, rx: 4, fill: gold7 }, stepsG);

      // clock ring "30 s"
      const ringG = g(root, {});
      const R = 62, RC = { x: 722, y: 112 };
      const rg = g(ringG, { transform: 'translate(' + RC.x + ' ' + RC.y + ')' });
      el('circle', { r: R + 17, fill: '#000', opacity: 0.18 }, rg);
      el('circle', { r: R, fill: 'none', stroke: '#F6F1E3', 'stroke-opacity': 0.2, 'stroke-width': 14 }, rg);
      for (let i = 0; i < 60; i++) {
        const a = i * Math.PI / 30, big = i % 5 === 0;
        el('line', { x1: Math.sin(a) * (R - 14), y1: -Math.cos(a) * (R - 14), x2: Math.sin(a) * (R - (big ? 24 : 19)), y2: -Math.cos(a) * (R - (big ? 24 : 19)), stroke: C.cream, 'stroke-width': big ? 3 : 1.5, opacity: big ? 0.55 : 0.25, 'stroke-linecap': 'round' }, rg);
      }
      const arc = el('circle', { r: R, fill: 'none', stroke: gold7, 'stroke-width': 14, 'stroke-linecap': 'round', transform: 'rotate(-90)' }, rg);
      const arcLen = 2 * Math.PI * R;
      const dot = el('circle', { r: 10, fill: '#FFF6D0', stroke: C.gold, 'stroke-width': 4 }, rg);
      const dotGlow = el('circle', { r: 22, fill: C.goldL, opacity: 0.35 }, rg);
      L.text(rg, '30', { x: -10, y: 15, 'text-anchor': 'middle', 'font-size': 40, 'font-weight': 800, fill: C.cream });
      L.text(rg, 's', { x: 21, y: 15, 'text-anchor': 'middle', 'font-size': 26, 'font-weight': 700, fill: C.goldL });

      // ECG + heart
      const baseY = 242, x0 = HX, cyc = 150, ncyc = 3.7, ya = 0.55;
      let d = 'M ' + x0 + ' ' + baseY;
      const pts = [[18, 0], [30, -10], [42, 0], [54, 0], [60, 8], [70, -58], [80, 22], [90, 0], [110, 0], [126, -14], [142, 0], [150, 0]];
      let cx = x0;
      for (let c = 0; c < 4; c++) { pts.forEach((p) => { const px = cx + p[0]; if (px - x0 <= cyc * ncyc + 6) d += ' L ' + px + ' ' + L.r2(baseY + p[1] * ya); }); cx += cyc; }
      const ecgDim = el('path', { d, fill: 'none', stroke: C.goldL, 'stroke-width': 4, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', opacity: 0.22 }, root);
      const ecg = el('path', { d, fill: 'none', stroke: '#FFF1B8', 'stroke-width': 5.5, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, root);
      const ecgGlow = el('path', { d, fill: 'none', stroke: C.goldL, 'stroke-width': 13, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', opacity: 0.25 }, root);
      const ecgLen = ecg.getTotalLength();
      const heartG = g(root);
      const heart = F.heart(heartG, 'hkh', 46);
      const speed = 176, trail = 290, loop = (ecgLen + trail + 40);

      return {
        update(e) {
          const at = e.at, t = e.t;
          // heading
          const p1 = fade(at, 0.02, 0.3), p2 = fade(at, 0.1, 0.3);
          L.op(t1, p1); L.tf(t1, 0, (1 - p1) * 24);
          L.op(t2, p2); L.tf(t2, (1 - p2) * 24, 0);
          const wob = L.seg(at, 0.55, 0.5);
          L.tf(t2, 0, 0, 1, 1, Math.sin(wob * 18) * (1 - wob) * 3.2, HX + hw1 + t2w / 2, 70);
          // counter 0..7
          const cp = L.eOut2(L.seg(at, 0.12, 0.75));
          const n = Math.min(7, Math.floor(cp * 7.999));
          const shown = String(n);
          if (seven.textContent !== shown) { seven.textContent = shown; sevenSh.textContent = shown; }
          const land = pop(at, 0.9, 0.65);
          const base = 0.82 + 0.18 * L.eOut3(L.seg(at, 0.05, 0.3));
          const k7 = at < 0.9 ? base : 1.16 - 0.16 * land;
          L.tf(sevenG, 0, 0, k7, k7, 0, 112, 190);
          L.op(sevenG, fade(at, 0.02, 0.12));
          L.op(glow, 0.12 + 0.1 * L.pulse(t, 1.7) + 0.35 * (1 - L.seg(at, 0.9, 0.7)) * (at > 0.85 ? 1 : 0));
          const gl = L.seg(at, 1.25, 0.8);
          L.attr(sevenGlint, 'x', L.r2(-80 + gl * 300)); L.op(sevenGlint, gl > 0 && gl < 1 ? 0.28 * Math.sin(gl * Math.PI) : 0);
          // STEPS
          const sp = fade(at, 0.9, 0.4);
          L.op(steps, sp); L.tf(steps, (1 - sp) * 40, 0);
          L.attr(ul, 'width', L.r2(sw * L.eOut3(L.seg(at, 1.1, 0.5)))); L.op(ul, L.seg(at, 1.1, 0.1));
          // clock ring
          const rp = pop(at, 0.7, 0.65);
          L.tf(rg, RC.x, RC.y, rp, rp);
          L.op(rg, L.seg(at, 0.7, 0.15));
          const sweep = L.seg(at, 1.0, 1.7);
          L.draw(arc, sweep, arcLen);
          const a = sweep * Math.PI * 2;
          L.attr(dot, 'cx', L.r2(Math.sin(a) * R)); L.attr(dot, 'cy', L.r2(-Math.cos(a) * R));
          L.attr(dotGlow, 'cx', L.r2(Math.sin(a) * R)); L.attr(dotGlow, 'cy', L.r2(-Math.cos(a) * R));
          L.op(dotGlow, 0.25 + 0.2 * L.pulse(t, 0.8)); L.show(dot, sweep > 0.001); L.show(dotGlow, sweep > 0.001);
          // ECG scan
          const ep = fade(at, 0.3, 0.4);
          L.op(ecgDim, 0.34 * ep);
          const head = ((t * speed) % loop);
          const start = Math.max(0, head - trail), end = Math.min(ecgLen, head);
          const segLen = Math.max(0, end - start);
          [ecg, ecgGlow].forEach((pp) => {
            L.attr(pp, 'stroke-dasharray', L.r2(segLen) + ' ' + L.r2(ecgLen + 600));
            L.attr(pp, 'stroke-dashoffset', L.r2(-start));
            L.attr(pp, 'display', segLen > 0.5 && ep > 0.01 ? 'inline' : 'none');
          });
          // heart pulse on every R peak passing
          let pulse = 0;
          for (let c = 0; c < 4; c++) { const dd = head - (c * cyc + 70 + 0); if (dd >= 0 && dd < 160) pulse = Math.max(pulse, Math.exp(-dd / 16)); }
          const hp = pop(at, 0.4, 0.6);
          const hs = hp * (1 + 0.2 * pulse);
          L.tf(heartG, 806, 220, hs, hs);
          L.op(heartG, L.seg(at, 0.4, 0.15));
        }
      };
    }
  };

  /* =============================================================================================== STEP 1 */
  S.step1 = {
    ref: 2.9,
    chrome: (b) => ({ pill: 'STEP 1 / 7', label: '30 min before:|no *coffee*, *smoking*, *exercise*', size: 44 }),
    build(stage, b, env) {
      const root = g(stage);
      const items = [];
      const cy = 146, DR = 80;
      const defs = [
        { x: 118, make: F.coffee, t0: 0.0, slash: 0.8 },
        { x: 314, make: F.cigarette, t0: 0.07, slash: 1.25, sc: 0.9 },
        { x: 510, make: F.shoeIcon, t0: 0.14, slash: 1.7 }
      ];
      const discG = L.grad('s1disc', [[0, '#FFFFFF'], [1, '#E4EFE6']], { type: 'radial', cx: 0.4, cy: 0.3, r: 0.8 });
      defs.forEach((d, i) => {
        const gg = g(root, { transform: 'translate(' + d.x + ' ' + cy + ')' });
        const sh = g(gg, { filter: window.SHADOW.soft });
        el('circle', { r: DR, fill: discG }, sh);
        el('circle', { r: DR, fill: 'none', stroke: C.mint3, 'stroke-width': 3, opacity: 0.8 }, gg);
        const iconG = g(gg);
        const ic = d.make(g(iconG, { transform: 'scale(' + (d.sc || 0.76) + ')' }));
        const ns = F.noSign(gg, DR, 11);
        items.push({ gg, iconG, ic, ns, d });
      });
      // divider
      el('line', { x1: 624, y1: 60, x2: 624, y2: 252, stroke: C.gold, 'stroke-width': 3, 'stroke-dasharray': '2 10', 'stroke-linecap': 'round', opacity: 0.7 }, root);
      // clock
      const CK = { x: 738, y: 114 };
      const clockG = g(root, { transform: 'translate(' + CK.x + ' ' + CK.y + ')' });
      const clk = F.clock(g(clockG, { filter: window.SHADOW.soft }), 78);
      const badgeG = g(root);
      el('rect', { x: -88, y: -28, width: 176, height: 56, rx: 28, fill: C.em1, stroke: C.gold, 'stroke-width': 3 }, badgeG);
      L.text(badgeG, '30', { x: -32, y: 15, 'text-anchor': 'middle', 'font-size': 42, 'font-weight': 800, fill: C.goldL });
      L.text(badgeG, 'min', { x: 32, y: 13, 'text-anchor': 'middle', 'font-size': 32, 'font-weight': 700, fill: C.cream });
      return {
        update(e) {
          const at = e.at, t = e.t;
          items.forEach((it, i) => {
            const p = pop(at, it.d.t0, 0.5);
            L.tf(it.gg, it.d.x, cy + (1 - p) * 30, p, p);
            L.op(it.gg, L.seg(at, it.d.t0, 0.1));
            const sp = L.seg(at, it.d.slash, 0.5);
            it.ns.set(sp);
            const dim = L.eOut3(L.seg(at, it.d.slash + 0.25, 0.4));
            L.op(it.iconG, 1 - 0.32 * dim);
            it.ic.idle(t + i * 0.7);
            // slash lands with a little bump on the badge
            const bump = Math.sin(L.seg(at, it.d.slash + 0.35, 0.4) * Math.PI) * 0.045;
            L.tf(it.iconG, 0, 0, 1 - bump, 1 - bump);
          });
          const cp = pop(at, 0.1, 0.55);
          L.tf(clockG, CK.x, CK.y + (1 - cp) * 24, cp, cp);
          L.op(clockG, L.seg(at, 0.1, 0.12));
          clk.set(L.eIO3(L.seg(at, 0.5, 1.7)));
          const bp = pop(at, 1.7, 0.5);
          L.tf(badgeG, CK.x, 226, bp, bp);
          L.op(badgeG, L.seg(at, 1.7, 0.15));
        }
      };
    }
  };
})();
