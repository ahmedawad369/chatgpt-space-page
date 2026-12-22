/* scenes3.js - STEP 4 (cuff size), STEP 5 (rest 5 min), STEP 6 (don't talk), STEP 7 (log sheet), END card.
 * Panel stage is 844 x 262 real pixels; the STEP pill sits on its top-left corner (x < 230, y < 52). */
'use strict';
(function () {
  const C = L.C, F = window.F, el = L.el, g = L.g, S = window.SCENES;
  const pop = (at, t0, d) => L.spring(L.seg(at, t0, d || 0.6));
  const fade = (at, t0, d) => L.eOut3(L.seg(at, t0, d || 0.3));
  const rad = (d) => d * Math.PI / 180;

  /* warning triangle glyph, centred */
  function warnTri(parent, size, col, txt) {
    const gg = g(parent);
    const h = size * 0.88;
    el('path', { d: 'M 0 ' + (-h * 0.6) + ' L ' + (size * 0.55) + ' ' + (h * 0.4) + ' L ' + (-size * 0.55) + ' ' + (h * 0.4) + ' Z', fill: col, stroke: '#fff', 'stroke-width': size * 0.09, 'stroke-linejoin': 'round' }, gg);
    L.text(gg, '!', { x: 0, y: h * 0.3, 'text-anchor': 'middle', 'font-size': size * 0.62, 'font-weight': 900, fill: txt || '#fff', 'data-deco': 1 });
    return gg;
  }

  /* =============================================================================================== STEP 4 */
  /* three side views of the same seated upper body (shirt sleeve rolled up, bare upper arm hanging, elbow bent, forearm forward) with a cuff on the upper arm:
   * S = short band that pinches the arm (skin squeezed out at both edges, red warning), M = snug band with a skin gap above the elbow (check),
   * L = loose band (dimmed). The cuff's middle is at half the upper arm so its lower edge stays clear of the elbow bend. No numbers. */
  S.step4 = {
    ref: 1.5,
    chrome: () => ({ pill: 'STEP 4 / 7', label: 'Use the *right cuff size*', size: 56 }),
    build(stage, b, env) {
      const root = g(stage);
      const SY = 88, UL = 112, FL = 66, TU = 40, TF = 34;
      const CY = SY + UL * 0.5;
      const cuffG = L.grad('s4cuff', [[0, '#1B343B'], [0.5, '#34585F'], [1, '#5A878F']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const shirtG = L.grad('s4shirt', [[0, '#0E5440'], [0.6, '#12634B'], [1, '#1C8264']], { x1: 0, y1: 0, x2: 1, y2: 0 });
      const hoseCol = '#1F3A34';
      const cols = [
        { x: 214, k: 'S', kind: 'small', A: 32, Hc: 24 },
        { x: 444, k: 'M', kind: 'fit', A: 62, Hc: 28 },
        { x: 674, k: 'L', kind: 'large', A: 92, Hc: 38 }
      ];
      cols.forEach((c, i) => {
        const cg = c.g = g(root);
        const armG = g(cg);
        // torso behind the arm (rounded shoulder, light shirt), so the arm reads as an arm
        el('path', { d: 'M -60 300 L -60 ' + (SY + 8) + ' C -60 ' + (SY - 26) + ' -36 ' + (SY - 38) + ' -4 ' + (SY - 36) + ' C 26 ' + (SY - 34) + ' 46 ' + (SY - 20) + ' 50 ' + (SY + 12) + ' L 50 300 Z', fill: shirtG }, armG);
        el('path', { d: 'M -60 300 L -60 ' + (SY + 8) + ' C -60 ' + (SY - 26) + ' -36 ' + (SY - 38) + ' -4 ' + (SY - 36), fill: 'none', stroke: '#0B3B2E', 'stroke-width': 3, opacity: 0.55 }, armG);
        el('path', { d: 'M 50 300 L 50 ' + (SY + 12) + ' C 46 ' + (SY - 20) + ' 26 ' + (SY - 34) + ' -4 ' + (SY - 36), fill: 'none', stroke: '#0B3B2E', 'stroke-width': 3, opacity: 0.55 }, armG);
        const arm = F.arm(armG, 's4a' + i, { S: { x: 0, y: SY }, len: UL, fore: FL, tu: TU, tf: TF, sleeve: '#12634B', sleeveShade: '#000', sleeveFrac: 0.2 });
        arm.set(90);
        const hw = c.A / 2, hh = c.Hc;
        // cuff, drawn along the arm axis (local x = down the arm, local y = across) and rotated onto the arm
        const cuffOuter = g(cg);
        L.tf(cuffOuter, 0, CY, 1, 1, 90);
        c.halo = el('rect', { x: -hw - 9, y: -hh - 9, width: c.A + 18, height: 2 * hh + 18, rx: 18, fill: 'none', stroke: c.kind === 'small' ? C.red : C.green, 'stroke-width': 5, opacity: 0 }, cuffOuter);
        const cuff = c.cuff = g(cuffOuter);
        if (c.kind === 'small') {
          // flesh squeezed out past both edges of a band that is too small for this arm
          [-1, 1].forEach((sx) => [-1, 1].forEach((sy) => {
            el('ellipse', { cx: sx * (hw + 2), cy: sy * (TU / 2 + 1), rx: 8, ry: 11, fill: '#D9A27C' }, cuff);
            el('path', { d: 'M ' + (sx * (hw + 7)) + ' ' + (sy * (TU / 2 - 6)) + ' q ' + (sx * 3) + ' ' + (sy * 6) + ' 0 ' + (sy * 12), fill: 'none', stroke: '#B27E5A', 'stroke-width': 2, 'stroke-linecap': 'round', opacity: 0.8 }, cuff);
          }));
        }
        if (c.kind === 'large') {
          // loose: baggy edges, wrinkles and a shadowed air gap between the band and the arm
          el('path', { d: 'M ' + (-hw) + ' ' + (-hh + 10) + ' Q ' + (-hw - 9) + ' 0 ' + (-hw + 3) + ' ' + hh + ' L ' + (hw - 3) + ' ' + (hh + 7) + ' Q ' + (hw + 10) + ' 4 ' + hw + ' ' + (-hh) + ' Z', fill: cuffG }, cuff);
          for (let k = 0; k < 3; k++) el('path', { d: 'M ' + (-hw + 18 + k * 12) + ' ' + (-hh + 12) + ' Q ' + (-hw + 32 + k * 12) + ' 0 ' + (-hw + 16 + k * 12) + ' ' + (hh - 10), fill: 'none', stroke: '#fff', 'stroke-width': 3, opacity: 0.14 }, cuff);
          el('path', { d: 'M ' + (hw - 14) + ' ' + (-hh + 10) + ' Q ' + (hw - 28) + ' 0 ' + (hw - 12) + ' ' + (hh - 8), fill: 'none', stroke: '#000', 'stroke-width': 4, opacity: 0.18 }, cuff);
        } else {
          el('rect', { x: -hw, y: -hh, width: c.A, height: 2 * hh, rx: 9, fill: cuffG }, cuff);
        }
        // edge binding, stitching and a light stripe: reads as a fabric cuff, not a display
        el('rect', { x: -hw, y: -hh + 2, width: 6, height: 2 * hh - 4, rx: 3, fill: '#0B1D22', opacity: 0.42 }, cuff);
        el('rect', { x: hw - 6, y: -hh + 2, width: 6, height: 2 * hh - 4, rx: 3, fill: '#0B1D22', opacity: 0.42 }, cuff);
        [-1, 1].forEach((sx) => el('line', { x1: sx * (hw - 12), y1: -hh + 5, x2: sx * (hw - 12), y2: hh - 5, stroke: '#fff', 'stroke-width': 2, 'stroke-dasharray': '4 4', opacity: 0.32 }, cuff));
        el('rect', { x: -hw + 8, y: hh * 0.5, width: c.A - 16, height: 6, rx: 3, fill: '#fff', opacity: 0.18 }, cuff);
        // air-tube stub leaving the cuff on the right side, with a small plug
        const hx0 = hh - 3, hy0 = CY - 2;
        const hoseD = 'M ' + hx0 + ' ' + hy0 + ' C ' + (hx0 + 20) + ' ' + hy0 + ' ' + (hx0 + 30) + ' ' + (hy0 + 4) + ' ' + (hx0 + 30) + ' ' + (hy0 + 24);
        c.hose = g(cg);
        el('rect', { x: hh - 7, y: hy0 - 8, width: 11, height: 16, rx: 4, fill: '#2B4B54' }, c.hose);
        el('path', { d: hoseD, fill: 'none', stroke: '#2B4B54', 'stroke-width': 5, 'stroke-linecap': 'round' }, c.hose);
        el('path', { d: hoseD, fill: 'none', stroke: '#7FA5A5', 'stroke-width': 2, 'stroke-linecap': 'round', opacity: 0.6, transform: 'translate(0 -2)' }, c.hose);
        el('rect', { x: hx0 + 24, y: hy0 + 22, width: 12, height: 14, rx: 4, fill: '#2B4B54' }, c.hose);
        // size badge under the forearm
        const bd = c.badge = g(cg, { transform: 'translate(78 240)' });
        el('circle', { r: 21, fill: '#0F4C3A', stroke: C.gold, 'stroke-width': 4 }, bd);
        L.text(bd, c.k, { x: 0, y: 12, 'text-anchor': 'middle', 'font-size': 32, 'font-weight': 900, fill: C.cream });
        c.ring = el('circle', { r: 28, fill: 'none', stroke: c.kind === 'small' ? C.red : C.green, 'stroke-width': 5, opacity: 0 }, bd);
      });
      // badges
      const warn = warnTri(root, 54, C.red);
      const chk = F.checkBadge(g(root), 28); const chkG = chk.g.parentNode;
      // chip along the top row (right of the STEP pill)
      const chip = g(root);
      const txt = 'Too small can read high';
      const tw = L.measure(txt, 34, 800);
      const cw = 20 + 40 + 12 + tw + 26;
      el('path', { d: 'M 6 54 L 28 66 L 50 54 Z', fill: C.redBg, stroke: C.red, 'stroke-width': 3, 'stroke-linejoin': 'round' }, chip);
      el('rect', { x: 0, y: 0, width: cw, height: 58, rx: 29, fill: C.redBg, stroke: C.red, 'stroke-width': 3.5 }, chip);
      el('rect', { x: 8, y: 50, width: 44, height: 8, fill: C.redBg }, chip);
      warnTri(g(chip, { transform: 'translate(36 29)' }), 36, C.red);
      L.text(chip, txt, { x: 66, y: 41, 'font-size': 34, 'font-weight': 800, fill: C.redD });
      return {
        update(e) {
          const at = e.at, t = e.t;
          cols.forEach((c, i) => {
            const p = pop(at, i * 0.05, 0.5);
            L.tf(c.g, c.x, (1 - p) * 26 + Math.sin(t * 1.6 + i * 1.7) * 1.2, p, p, 0, 0, 150);
            L.op(c.g, L.seg(at, i * 0.05, 0.12));
            // the cuff slides up the arm from the elbow side
            const sl = L.eOut3(L.seg(at, 0.1 + i * 0.07, 0.4));
            L.tf(c.cuff, (1 - sl) * 84, 0);
            L.op(c.cuff, L.seg(at, 0.1 + i * 0.07, 0.12));
            L.op(c.hose, L.seg(at, 0.3 + i * 0.07, 0.15));
          });
          const S0 = cols[0], M0 = cols[1], L0 = cols[2];
          // S: clearly too small -> red warning, message right away
          const wk = L.seg(at, 0.4, 0.35);
          L.op(S0.halo, wk > 0 ? (0.35 + 0.65 * L.pulse(t, 0.9)) * wk : 0);
          L.op(S0.ring, wk > 0 ? (0.5 + 0.5 * L.pulse(t, 0.9)) * wk : 0);
          const wp = pop(at, 0.4, 0.45);
          L.tf(warn, S0.x + S0.Hc + 36, CY - 34 + Math.sin(t * 4) * 1.5, wp, wp); L.op(warn, L.seg(at, 0.4, 0.12));
          const cp = pop(at, 0.42, 0.45);
          L.tf(chip, 236, 2 + (1 - cp) * -12, 1, 1); L.op(chip, L.seg(at, 0.42, 0.12));
          // M: fits -> check
          const mk = L.seg(at, 0.85, 0.5);
          chk.set(mk, Math.max(0, at - 0.85));
          L.tf(chkG, M0.x + M0.Hc + 40, CY - 30 + Math.sin(t * 2.2) * 1.5);
          L.op(M0.halo, mk > 0 ? 0.3 + 0.3 * L.pulse(t, 1.3) : 0);
          L.op(M0.ring, mk > 0 ? 0.55 + 0.45 * L.pulse(t, 1.3) : 0);
          const dim = L.eOut3(L.seg(at, 0.85, 0.4));
          L.op(L0.g, 1 - 0.42 * dim);
        }
      };
    }
  };

  /* =============================================================================================== STEP 5 */
  S.step5 = {
    ref: 1.4,
    chrome: () => ({ pill: 'STEP 5 / 7', label: '*Rest 5 min*', size: 64 }),
    build(stage, b, env) {
      const root = g(stage);
      const CXr = 422, CYr = 138, R = 90, TH = 26;
      const goldG = L.grad('s5gold', [[0, '#F6E3A1'], [0.5, '#E8C766'], [1, '#C79E24']], { x1: 0, y1: 0, x2: 1, y2: 1 });
      const ringG = g(root, { transform: 'translate(' + CXr + ' ' + CYr + ')' });
      const halo = el('circle', { r: R + 26, fill: 'none', stroke: C.gold, 'stroke-width': 3, opacity: 0.3 }, ringG);
      const halo2 = el('circle', { r: R + 26, fill: 'none', stroke: C.gold, 'stroke-width': 2, opacity: 0 }, ringG);
      const sh = g(ringG, { filter: window.SHADOW.soft });
      el('circle', { r: R + TH / 2 + 8, fill: '#fff' }, sh);
      el('circle', { r: R - TH / 2 - 4, fill: '#FFFDF4' }, ringG);
      el('circle', { r: R - TH / 2 - 4, fill: 'none', stroke: C.cream3, 'stroke-width': 2 }, ringG);
      const arcs = [];
      const pt = (deg, rr) => [Math.sin(rad(deg)) * rr, -Math.cos(rad(deg)) * rr];
      for (let i = 0; i < 5; i++) {
        const a0 = i * 72 + 5, a1 = (i + 1) * 72 - 5;
        const p0 = pt(a0, R), p1 = pt(a1, R);
        const d = 'M ' + L.r2(p0[0]) + ' ' + L.r2(p0[1]) + ' A ' + R + ' ' + R + ' 0 0 1 ' + L.r2(p1[0]) + ' ' + L.r2(p1[1]);
        el('path', { d, fill: 'none', stroke: C.cream3, 'stroke-width': TH, 'stroke-linecap': 'round', opacity: 0.8 }, ringG);
        const f = el('path', { d, fill: 'none', stroke: goldG, 'stroke-width': TH, 'stroke-linecap': 'round' }, ringG);
        arcs.push({ f, len: R * rad(a1 - a0) });
      }
      const digits = L.text(ringG, '0:00', { x: 0, y: 22, 'text-anchor': 'middle', 'font-size': 62, 'font-weight': 800, fill: C.ink, style: 'font-feature-settings:"tnum" 1; font-variant-numeric: tabular-nums' });
      L.text(ringG, 'MIN', { x: 0, y: 58, 'text-anchor': 'middle', 'font-size': 26, 'font-weight': 700, fill: C.ink3, 'letter-spacing': 4 });
      const chk = F.checkBadge(g(root), 32); const chkG = chk.g.parentNode;
      // sparkles on completion
      const sp = [];
      for (let i = 0; i < 8; i++) { const a = i * 45 + 22; sp.push({ a, e: el('circle', { r: 5, fill: C.goldL }, ringG) }); }
      return {
        update(e) {
          const at = e.at, t = e.t;
          const p = pop(at, 0.0, 0.5);
          L.tf(ringG, CXr, CYr + (1 - p) * 30, p, p);
          L.op(ringG, L.seg(at, 0, 0.1));
          const P = L.eIO2(L.seg(at, 0.2, 0.8));
          arcs.forEach((a, i) => { L.draw(a.f, L.clamp(P * 5 - i), a.len); });
          const sec = Math.round(P * 300);
          const txt = Math.floor(sec / 60) + ':' + String(sec % 60).padStart(2, '0');
          if (digits.textContent !== txt) digits.textContent = txt;
          L.attr(digits, 'fill', P >= 0.999 ? C.goldD : C.ink);
          // calm breathing halo
          const b = L.pulse(t, 3.2);
          L.attr(halo, 'r', L.r2(R + 24 + b * 8)); L.op(halo, 0.18 + 0.2 * b);
          const dn = L.seg(at, 1.02, 0.5);
          L.attr(halo2, 'r', L.r2(R + 18 + dn * 36)); L.op(halo2, dn > 0 && dn < 1 ? 0.6 * (1 - dn) : 0);
          chk.set(L.seg(at, 1.0, 0.5), Math.max(0, at - 1.0));
          L.tf(chkG, CXr + 150, CYr - 78 + Math.sin(t * 2.1) * 1.5);
          sp.forEach((s, i) => {
            const k = L.seg(at, 1.0 + i * 0.01, 0.6);
            const rr = R + 34 + k * 16, pp = pt(s.a, rr);
            L.attr(s.e, 'cx', L.r2(pp[0])); L.attr(s.e, 'cy', L.r2(pp[1]));
            L.op(s.e, k > 0 && k < 1 ? Math.sin(k * Math.PI) : 0);
          });
        }
      };
    }
  };

  /* =============================================================================================== STEP 6 */
  S.step6 = {
    ref: 1.1,
    chrome: () => ({ pill: 'STEP 6 / 7', label: "*Don't talk*", size: 64 }),
    build(stage, b, env) {
      const root = g(stage);
      const bx = 422, by = 138, BS = 0.74;
      const bubG = L.grad('s6bub', [[0, '#FFFFFF'], [1, '#E7EFE8']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const bub = g(root);
      const inB = g(bub, { transform: 'translate(0 -6) scale(' + BS + ')' });
      const bubShadow = g(inB, { filter: window.SHADOW.soft });
      const bp = 'M -150 -70 Q -150 -100 -118 -100 L 118 -100 Q 150 -100 150 -70 L 150 62 Q 150 92 118 92 L -60 92 L -104 140 L -92 92 L -118 92 Q -150 92 -150 62 Z';
      el('path', { d: bp, fill: bubG }, bubShadow);
      el('path', { d: bp, fill: 'none', stroke: C.mint3, 'stroke-width': 4 }, inB);
      const dots = [0, 1, 2].map((i) => el('circle', { cx: -62 + i * 62, cy: -4, r: 19, fill: C.ink2 }, inB));
      const waves = [0, 1, 2].map((i) => el('path', { d: 'M 0 -22 Q 18 0 0 22', fill: 'none', stroke: C.em2, 'stroke-width': 7, 'stroke-linecap': 'round' }, root));
      const ns = F.noSign(g(root, { transform: 'translate(' + bx + ' ' + by + ')' }), 110, 17);
      const nsG = ns.g.parentNode;
      return {
        update(e) {
          const at = e.at, t = e.t;
          const p = pop(at, 0.0, 0.45);
          const hit = L.seg(at, 0.55, 0.5);
          const shake = Math.sin(hit * 28) * (1 - hit) * 5 * (hit > 0 ? 1 : 0);
          const dim = L.eOut3(L.seg(at, 0.6, 0.35));
          L.tf(bub, bx + shake, by + (1 - p) * 30, p * (1 - 0.06 * dim), p * (1 - 0.06 * dim));
          L.op(bub, L.seg(at, 0, 0.1) * (1 - 0.3 * dim));
          dots.forEach((d, i) => {
            const k = Math.sin((t * 3.4 - i * 0.55) * 2);
            L.attr(d, 'cy', L.r2(-4 - Math.max(0, k) * 14 * (1 - dim)));
          });
          // sound waves radiate until the slash lands
          waves.forEach((w, i) => {
            const k = ((t * 1.3 + i * 0.33) % 1);
            const a = (1 - dim) * Math.sin(k * Math.PI) * 0.85 * L.seg(at, 0.1, 0.2);
            L.op(w, a);
            L.tf(w, bx + 124 + k * 46 + i * 4, by - 12, 0.7 + k * 0.7, 0.7 + k * 0.7);
          });
          ns.set(L.seg(at, 0.2, 0.55));
          const land = L.seg(at, 0.7, 0.4);
          const sc = 1 + Math.sin(land * Math.PI) * 0.045;
          L.tf(nsG, bx, by, sc, sc);
        }
      };
    }
  };

  /* =============================================================================================== STEP 7 */
  /* landscape log sheet: reading 1 -> (1:00 timer) -> reading 2, the pencil writes dashes in the blank slots (no numbers) */
  S.step7 = {
    ref: 3.0,
    chrome: () => ({ pill: 'STEP 7 / 7', label: '2 readings, 1 min apart.|*Write them down.*', size: 44 }),
    build(stage, b, env) {
      const root = g(stage);
      const boardG = L.grad('s7board', [[0, '#14705A'], [1, '#0B3B2E']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const paperG = L.grad('s7paper', [[0, '#FFFFFF'], [1, '#F3EEDD']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const BX = 14, BY = 60, BW = 816, BH = 196;
      const sheet = g(root);
      const sheetSh = g(sheet, { filter: window.SHADOW.card });
      el('rect', { x: BX, y: BY, width: BW, height: BH, rx: 28, fill: boardG }, sheetSh);
      el('rect', { x: BX, y: BY, width: BW, height: BH, rx: 28, fill: 'none', stroke: C.gold, 'stroke-width': 3, 'stroke-opacity': 0.8 }, sheet);
      el('rect', { x: BX + 20, y: BY + 22, width: BW - 40, height: BH - 42, rx: 14, fill: paperG }, sheet);
      // clip
      el('rect', { x: BX + BW / 2 - 50, y: BY - 14, width: 100, height: 42, rx: 12, fill: C.goldD }, sheet);
      el('rect', { x: BX + BW / 2 - 46, y: BY - 16, width: 92, height: 38, rx: 11, fill: C.gold }, sheet);
      el('rect', { x: BX + BW / 2 - 32, y: BY - 6, width: 64, height: 10, rx: 5, fill: '#7C6112', opacity: 0.55 }, sheet);
      const cy = BY + 22 + (BH - 42) / 2;                         // centre line of the rows
      const SLOTW = 86, SLOTH = 62;
      const cells = [{ x0: 38, n: '1' }, { x0: 540, n: '2' }];
      const dashes = [];
      cells.forEach((cell, ci) => {
        const rg = g(sheet);
        el('circle', { cx: cell.x0 + 28, cy, r: 28, fill: C.em1 }, rg);
        el('circle', { cx: cell.x0 + 28, cy, r: 28, fill: 'none', stroke: C.gold, 'stroke-width': 3 }, rg);
        L.text(rg, cell.n, { x: cell.x0 + 28, y: cy + 14, 'text-anchor': 'middle', 'font-size': 40, 'font-weight': 800, fill: C.goldL });
        // two blank entry slots
        cell.slots = [cell.x0 + 70, cell.x0 + 70 + SLOTW + 16];
        cell.slots.forEach((sx) => el('rect', { x: sx, y: cy - SLOTH / 2, width: SLOTW, height: SLOTH, rx: 13, fill: '#fff', stroke: C.cream3, 'stroke-width': 3 }, rg));
        el('line', { x1: cell.x0 + 70 + SLOTW + 12, y1: cy + 20, x2: cell.x0 + 70 + SLOTW + 20, y2: cy - 20, stroke: C.cream4, 'stroke-width': 5, 'stroke-linecap': 'round' }, rg);
        const row = [];
        cell.slots.forEach((sx) => {
          for (let k = 0; k < 3; k++) {
            const x1 = sx + 11 + k * 25, x2 = x1 + 16;
            const d = el('line', { x1, y1: cy, x2, y2: cy, stroke: C.ink2, 'stroke-width': 8, 'stroke-linecap': 'round' }, rg);
            row.push({ d, x1, x2 });
          }
        });
        dashes.push(row);
      });
      // timer between the two readings
      const TX = 419;
      const tm = g(sheet);
      el('path', { d: 'M 326 ' + cy + ' L 530 ' + cy, stroke: C.gold, 'stroke-width': 4, 'stroke-dasharray': '3 10', 'stroke-linecap': 'round', fill: 'none' }, sheet);
      const arrow = el('path', { d: 'M 514 ' + (cy - 14) + ' L 532 ' + cy + ' L 514 ' + (cy + 14), stroke: C.gold, 'stroke-width': 5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', fill: 'none' }, sheet);
      el('rect', { x: -86, y: -32, width: 172, height: 64, rx: 32, fill: '#FFF6D6', stroke: C.gold, 'stroke-width': 3 }, tm);
      const sw = F.stopwatch(g(tm, { transform: 'translate(-56 5)' }), 17);
      L.text(tm, '1:00', { x: 22, y: 15, 'text-anchor': 'middle', 'font-size': 42, 'font-weight': 800, fill: C.ink, style: 'font-feature-settings:"tnum" 1' });
      const pencilG = g(root);
      const penShadow = el('ellipse', { rx: 26, ry: 5, fill: '#000', opacity: 0.18 }, pencilG);
      const penScale = g(pencilG, { transform: 'scale(0.62)' });
      F.pencil(g(penScale));
      return {
        update(e) {
          const at = e.at, t = e.t;
          const sp = pop(at, 0.0, 0.5);
          L.tf(sheet, 0, (1 - sp) * 34, 1, 1);
          L.op(sheet, L.seg(at, 0, 0.1));
          // pencil path: rest -> row 1 -> row 2
          const w1 = L.seg(at, 0.45, 0.8);                      // writing reading 1: 0..1 across both slots
          const hop = L.eIO2(L.seg(at, 1.3, 0.55));             // moving to reading 2
          const w2 = L.seg(at, 1.85, 0.8);                      // writing reading 2
          const rest = { x: 800, y: 248 };
          const approach = L.eOut3(L.seg(at, 0.15, 0.3));
          const spanOf = (cell) => [cell.slots[0] + 8, cell.slots[1] + SLOTW - 16];
          const a1 = spanOf(cells[0]), a2 = spanOf(cells[1]);
          let px, py;
          if (at < 1.3) {
            if (approach < 1) { px = L.lerp(rest.x, a1[0], approach); py = L.lerp(rest.y, cy + 2, approach); }
            else { px = a1[0] + (a1[1] - a1[0]) * w1; py = cy + 2; }
          } else if (at < 1.85) {
            px = L.lerp(a1[1], a2[0], hop); py = cy + 2 - Math.sin(hop * Math.PI) * 30;
          } else { px = a2[0] + (a2[1] - a2[0]) * w2; py = cy + 2; }
          py += ((at < 1.3 && approach >= 1 && w1 > 0 && w1 < 1) || (at > 1.85 && w2 < 1)) ? Math.sin(t * 40) * 1.4 : 0;
          L.tf(pencilG, px, py);
          L.op(pencilG, L.seg(at, 0.15, 0.15));
          L.attr(penShadow, 'cx', 18); L.attr(penShadow, 'cy', 4);
          // dashes reveal as the tip passes
          const reveal = (row, span, wP) => row.forEach((d) => {
            const x = span[0] + (span[1] - span[0]) * wP;
            const p = L.clamp((x - d.x1 + 4) / (d.x2 - d.x1));
            L.attr(d.d, 'x2', L.r2(d.x1 + (d.x2 - d.x1) * p)); L.op(d.d, p > 0 ? 1 : 0);
          });
          reveal(dashes[0], a1, w1); reveal(dashes[1], a2, w2);
          // timer
          const tp = pop(at, 0.85, 0.45);
          L.tf(tm, TX, cy, tp, tp); L.op(tm, L.seg(at, 0.85, 0.12));
          sw.set(L.eIO2(L.seg(at, 1.0, 0.8)));
          L.tf(arrow, Math.sin(t * 5) * 3, 0);
        }
      };
    }
  };

  /* =============================================================================================== END CARD */
  /* everything sits above y 65 % (1259 px): the burned captions (66 %-76 %) and the platform buttons never touch the legal lines */
  S.end = {
    ref: 2.4,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage, { transform: 'translate(-78 -452)' });   // absolute 1080x1920 coordinates from here on
      const CX = 520;
      // bookmark
      const BMY = 470;
      const bmWrap = g(root, { transform: 'translate(' + CX + ' ' + BMY + ')' });
      const ringA = el('circle', { r: 170, fill: 'none', stroke: C.goldL, 'stroke-width': 4, opacity: 0 }, bmWrap);
      const ringB = el('circle', { r: 170, fill: 'none', stroke: C.goldL, 'stroke-width': 3, opacity: 0 }, bmWrap);
      const glow = el('circle', { r: 205, fill: C.gold, opacity: 0.12 }, bmWrap);
      const bm = F.bookmark(g(bmWrap), 240, 320);
      const plus = g(bmWrap);
      el('line', { x1: -38, y1: -40, x2: 38, y2: -40, stroke: '#7C6112', 'stroke-width': 15, 'stroke-linecap': 'round' }, plus);
      el('line', { x1: 0, y1: -78, x2: 0, y2: -2, stroke: '#7C6112', 'stroke-width': 15, 'stroke-linecap': 'round' }, plus);
      const spark = [];
      for (let i = 0; i < 10; i++) spark.push({ a: i * 36 + 10, e: el('circle', { r: 6, fill: i % 2 ? C.goldL : '#fff' }, bmWrap) });
      // headline
      const head = L.label(root, '*Save* this|for next time', { size: 98, lineH: 106, cx: CX, y: 745, fill: C.cream, hl: C.goldL, stroke: '#04150F', strokeW: 8 });
      const rule = el('rect', { x: CX - 80, y: 884, width: 160, height: 6, rx: 3, fill: C.gold }, root);
      const nameG = g(root);
      L.text(nameG, 'Dr. Ahmed Awad', { x: CX, y: 954, 'text-anchor': 'middle', 'font-size': 52, 'font-weight': 800, fill: C.cream });
      L.text(nameG, 'Family Physician', { x: CX, y: 998, 'text-anchor': 'middle', 'font-size': 35, 'font-weight': 600, fill: C.goldL, 'letter-spacing': 1.5 });
      L.el('desc', {}, nameG).textContent = 'Dr. Ahmed Awad - Family Physician';
      // small print (source, disclaimer, AI tag): fully visible about 0.8 s into the card, sizes >= 30 px (10.8 px on a phone)
      const fine = g(root);
      L.text(fine, 'Source: Hypertension Canada guideline 2025', { x: CX, y: 1082, 'text-anchor': 'middle', 'font-size': 32, 'font-weight': 500, fill: C.cream });
      L.text(fine, '(Goupil et al., Can Fam Physician)', { x: CX, y: 1121, 'text-anchor': 'middle', 'font-size': 32, 'font-weight': 500, fill: C.cream });
      L.text(fine, 'General information, not medical advice.', { x: CX, y: 1174, 'text-anchor': 'middle', 'font-size': 35, 'font-weight': 700, fill: C.goldL });
      const ai = g(fine);
      const AIT = 'AI-generated presenter and voice';
      const aiW = L.measure(AIT, 30, 600) + 84, AIY = 1196, AIH = 56;
      el('rect', { x: CX - aiW / 2, y: AIY, width: aiW, height: AIH, rx: AIH / 2, fill: '#06251D', 'fill-opacity': 0.85, stroke: C.gold, 'stroke-opacity': 0.75, 'stroke-width': 2.5 }, ai);
      el('circle', { cx: CX - aiW / 2 + 32, cy: AIY + AIH / 2, r: 17, fill: C.gold }, ai);
      L.text(ai, 'AI', { x: CX - aiW / 2 + 32, y: AIY + AIH / 2 + 6, 'text-anchor': 'middle', 'font-size': 17, 'font-weight': 800, fill: C.ink, 'data-deco': 1 });
      L.text(ai, AIT, { x: CX - aiW / 2 + 60, y: AIY + AIH / 2 + 10.5, 'font-size': 30, 'font-weight': 600, fill: C.cream });
      return {
        update(e) {
          const at = e.at, t = e.t, lt = e.lt;
          const p = pop(at, 0.1, 0.65);
          const fill = L.seg(at, 0.7, 0.35);
          const float = Math.sin(t * 1.8) * 6;
          L.tf(bmWrap, CX, BMY + float + (1 - p) * 120, p * (1 + 0.06 * Math.sin(fill * Math.PI)), p * (1 + 0.06 * Math.sin(fill * Math.PI)));
          L.op(bmWrap, L.seg(at, 0.1, 0.12));
          L.attr(bm.inset, 'stroke-opacity', L.r2(0.9 - 0.2 * fill));
          L.attr(bm.body, 'fill-opacity', 1);
          const gl = L.seg(at, 0.8, 0.8);
          L.attr(bm.glint, 'x', L.r2(-160 + gl * 320)); L.op(bm.glint, gl > 0 && gl < 1 ? 0.5 * Math.sin(gl * Math.PI) : 0);
          L.op(plus, 0.9); L.tf(plus, 0, 0, 1 + 0.0 * fill, 1);
          L.op(glow, 0.1 + 0.08 * L.pulse(t, 2.2));
          [ringA, ringB].forEach((r, i) => {
            const k = L.seg(at, 0.3 + i * 0.35, 0.9);
            L.attr(r, 'r', L.r2(130 + k * 110)); L.op(r, k > 0 && k < 1 ? 0.7 * (1 - k) : 0);
          });
          spark.forEach((s, i) => {
            const k = L.seg(at, 0.7 + (i % 3) * 0.04, 0.8);
            const rr = 130 + k * 80, aa = rad(s.a);
            L.attr(s.e, 'cx', L.r2(Math.sin(aa) * rr)); L.attr(s.e, 'cy', L.r2(-Math.cos(aa) * rr * 1.1));
            L.op(s.e, k > 0 && k < 1 ? Math.sin(k * Math.PI) : 0);
          });
          head.update(at, 0.3, 0.1);
          L.attr(rule, 'width', L.r2(160 * L.eOut3(L.seg(at, 0.75, 0.4)))); L.attr(rule, 'x', L.r2(CX - 80 * L.eOut3(L.seg(at, 0.75, 0.4))));
          const np = fade(lt, 0.45, 0.35);
          L.op(nameG, np); L.tf(nameG, 0, (1 - np) * 20);
          // legal lines on the real clock (not the compressed one): fully visible 0.8 s into the card
          const fp = L.eOut3(L.seg(lt, 0.4, 0.4));
          L.op(fine, fp); L.tf(fine, 0, (1 - fp) * 12);
        }
      };
    }
  };
})();
