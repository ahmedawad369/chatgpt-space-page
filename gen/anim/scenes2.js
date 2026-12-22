/* scenes2.js - STEP 2 (seated posture) and STEP 3 (hero: cuff at heart level). */
'use strict';
(function () {
  const C = L.C, F = window.F, el = L.el, g = L.g, S = window.SCENES;
  const pop = (at, t0, d) => L.spring(L.seg(at, t0, d || 0.6));
  const fade = (at, t0, d) => L.eOut3(L.seg(at, t0, d || 0.3));
  const hex = (c) => [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16)];
  const mix = (a, b, t) => { const x = hex(a), y = hex(b); return 'rgb(' + x.map((v, i) => Math.round(v + (y[i] - v) * t)).join(',') + ')'; };

  const PAL_LIGHT = { shirt: '#12634B', shirtL: '#23926E', shirtD: '#0B3B2E', pants: '#46667C', pantsL: '#5E86A1', pantsD: '#324C5E', shoe: '#22302D', shoeD: '#18221F', sole: '#F6F1E3', soleD: '#CFC6A9' };
  const PAL_DARK = { shirt: '#EFEAD8', shirtL: '#FFFFFF', shirtD: '#BDB596', pants: '#4C6C82', pantsL: '#6590AC', pantsD: '#364F61', shoe: '#F4EFE0', shoeD: '#CFC8B0', sole: '#D4AF37', soleD: '#A8851F' };
  const SH = { x: -2, y: -400 };                  // shoulder joint in figure coordinates
  const HIP = { x: 0, y: -218 };
  const TH_LOW = 62, TH_OK = 30.4;               // arm angle (deg below horizontal): resting on the lap vs. resting on the table

  /* =============================================================================================== STEP 2 */
  S.step2 = {
    ref: 2.6,
    chrome: () => ({ pill: 'STEP 2 / 7', label: '*Back supported*,|*feet flat* on the floor', size: 44 }),
    build(stage, b, env) {
      const root = g(stage);
      const W = env.w, FY = 250, s = 0.455, ox = 422;
      // soft room: floor plank + glow
      const floorG = L.grad('s2floor', [[0, '#DCEBDD'], [1, '#BBD6C5']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const spot = L.grad('s2spot', [[0, '#fff', 0.9], [1, '#fff', 0]], { type: 'radial', cx: 0.5, cy: 0.5, r: 0.5 });
      el('ellipse', { cx: ox + 40, cy: 130, rx: 300, ry: 150, fill: spot }, root);
      const floor = el('rect', { x: -60, y: FY, width: W + 160, height: 40, fill: floorG }, root);
      const floorLine = el('line', { x1: -60, y1: FY, x2: W + 100, y2: FY, stroke: C.mint3, 'stroke-width': 4, 'stroke-linecap': 'round' }, root);
      const fig = g(root, { transform: 'translate(' + ox + ' ' + FY + ') scale(' + s + ')' });
      F.groundShadow(fig, 60, 6, 270, 26, 0.28);
      const P = F.person(fig, 'p2', PAL_LIGHT);
      // guides in figure coords (green glow along the back, under the feet)
      const backGlow = el('rect', { x: -66, y: -430, width: 14, height: 240, rx: 7, fill: C.green, opacity: 0 }, P.root);
      P.root.insertBefore(backGlow, P.upper);
      const footGlow = el('ellipse', { cx: 215, cy: 2, rx: 118, ry: 12, fill: C.green, opacity: 0 }, fig);
      const dust = el('ellipse', { cx: 215, cy: 0, rx: 60, ry: 8, fill: 'none', stroke: C.green, 'stroke-width': 5, opacity: 0 }, fig);
      // arm resting on the lap (short sleeve)
      const arm = F.arm(P.armSlot, 'a2', { S: SH, len: 170, fore: 112, sleeve: PAL_LIGHT.shirt, sleeveShade: '#000', sleeveFrac: 0.42 });
      arm.set(TH_LOW);
      // callouts in stage coordinates
      const mk = (bx, by, tx, ty) => {
        const gg = g(root);
        const ln = el('line', { x1: bx, y1: by, x2: tx, y2: ty, stroke: C.green, 'stroke-width': 4, 'stroke-dasharray': '2 9', 'stroke-linecap': 'round' }, gg);
        const dot = el('circle', { cx: tx, cy: ty, r: 7, fill: C.green, stroke: '#fff', 'stroke-width': 3 }, gg);
        const bad = F.checkBadge(g(gg, { transform: 'translate(' + bx + ' ' + by + ')' }), 36);
        const badG = bad.g.parentNode;
        return { gg, ln, dot, bad, badG, bx, by, tx, ty, len: Math.hypot(tx - bx, ty - by) };
      };
      const c1 = mk(228, 112, ox + (-72) * s, FY + (-330) * s);
      const c2 = mk(660, 168, ox + 236 * s, FY - 12);
      return {
        update(e) {
          const at = e.at, t = e.t;
          // floor
          L.attr(floorLine, 'x2', L.r2(-60 + (W + 160) * L.eOut3(L.seg(at, 0, 0.4)))); L.op(floor, L.seg(at, 0, 0.1));
          // chair, then person
          const pc = fade(at, 0.02, 0.3), pb = fade(at, 0.2, 0.4);
          L.op(P.chairBack, pc); L.op(P.seat, pc); L.tf(P.chairBack, 0, (1 - pc) * 30); L.tf(P.seat, 0, (1 - pc) * 30);
          L.op(P.farLeg, pb); L.op(P.nearLeg, pb); L.op(P.upper, pb);
          // sit back against the backrest, feet touch down
          const lean = 1 - L.spring(L.seg(at, 0.85, 0.7));
          const breathe = Math.sin(t * 2.2) * 0.012;
          L.tf(P.upper, 0, (1 - pb) * -26, 1, 1 + breathe, lean * 9, HIP.x, HIP.y);
          const lift = 1 - L.spring(L.seg(at, 1.5, 0.55));
          const legTf = (grp) => L.tf(grp, 0, (1 - pb) * -26, 1, 1, -lift * 3.6, HIP.x, HIP.y);
          legTf(P.nearLeg); legTf(P.farLeg);
          L.tf(P.head, 0, 0, 1, 1, Math.sin(t * 1.3) * 0.7, 10, -430);
          // back contact glow + check 1
          const k1 = L.seg(at, 1.45, 0.6);
          L.op(backGlow, k1 > 0 ? 0.35 + 0.25 * L.pulse(t, 1.4) : 0);
          c1.bad.set(L.seg(at, 1.5, 0.55), Math.max(0, at - 1.5));
          L.tf(c1.badG, c1.bx, c1.by + Math.sin(t * 2) * 1.5);
          L.draw(c1.ln, L.seg(at, 1.45, 0.4), c1.len);
          L.show(c1.dot, at > 1.7); L.tf(c1.dot, 0, 0, pop(at, 1.7, 0.4), pop(at, 1.7, 0.4), 0, c1.tx, c1.ty);
          // feet press + check 2
          const k2 = L.seg(at, 1.95, 0.6);
          L.op(footGlow, k2 > 0 ? 0.25 + 0.2 * L.pulse(t, 1.4) : 0);
          const dp = L.seg(at, 1.9, 0.6);
          L.op(dust, dp > 0 && dp < 1 ? 0.7 * (1 - dp) : 0);
          L.attr(dust, 'rx', L.r2(60 + dp * 90)); L.attr(dust, 'ry', L.r2(8 + dp * 12));
          c2.bad.set(L.seg(at, 2.0, 0.55), Math.max(0, at - 2.0));
          L.tf(c2.badG, c2.bx, c2.by + Math.sin(t * 2 + 1) * 1.5);
          L.draw(c2.ln, L.seg(at, 1.95, 0.4), c2.len);
          L.show(c2.dot, at > 2.2); L.tf(c2.dot, 0, 0, pop(at, 2.2, 0.4), pop(at, 2.2, 0.4), 0, c2.tx, c2.ty);
        }
      };
    }
  };

  /* =============================================================================================== STEP 3 (hero) */
  S.step3 = {
    ref: 3.0,
    chrome: () => ({ pill: 'STEP 3 / 7', label: 'Bare arm, supported.|Cuff at *heart level*.', size: 62 }),
    build(stage, b, env) {
      const root = g(stage);
      const W = env.w, H = env.h;
      const FY = 702, s = 1.15, ox = 130;
      // floor
      const fl = L.grad('s3floor', [[0, '#0C3F31'], [1, '#07261D']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      const floorG = g(root);
      el('rect', { x: -140, y: FY, width: W + 300, height: H - FY + 60, fill: fl }, floorG);
      const floorLine = el('line', { x1: -140, y1: FY, x2: W + 160, y2: FY, stroke: C.goldL, 'stroke-width': 3, opacity: 0.55 }, floorG);
      el('rect', { x: -140, y: FY, width: W + 300, height: 12, fill: '#fff', opacity: 0.05 }, floorG);

      const fig = g(root, { transform: 'translate(' + ox + ' ' + FY + ') scale(' + s + ')' });
      F.groundShadow(fig, 90, 4, 330, 28, 0.5);
      F.groundShadow(fig, 500, 4, 130, 18, 0.45);
      // back table leg (behind the person)
      const tLegB = el('rect', { x: 118, y: -280, width: 20, height: 280, fill: C.woodD }, fig);
      const P = F.person(fig, 'p3', PAL_DARK);
      // table top + front leg + monitor
      const table = g(fig);
      const tw = L.grad('s3wood', [[0, '#EBCB86'], [1, '#C99A4B']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      el('rect', { x: 566, y: -280, width: 22, height: 280, rx: 3, fill: C.wood }, table);
      el('rect', { x: 566, y: -280, width: 8, height: 280, fill: '#fff', opacity: 0.14 }, table);
      el('rect', { x: 96, y: -294, width: 512, height: 15, rx: 6, fill: tw }, table);
      el('rect', { x: 100, y: -294, width: 504, height: 4, rx: 2, fill: '#fff', opacity: 0.4 }, table);
      el('rect', { x: 96, y: -283, width: 512, height: 4, rx: 2, fill: '#000', opacity: 0.18 }, table);
      // monitor (blank readout, no brand)
      const mon = g(table, { transform: 'translate(470 -294)' });
      const mg = L.grad('s3mon', [[0, '#FFFFFF'], [1, '#D9D2BC']], { x1: 0, y1: 0, x2: 0, y2: 1 });
      el('rect', { x: 0, y: -62, width: 118, height: 62, rx: 12, fill: mg }, mon);
      el('rect', { x: 10, y: -52, width: 98, height: 32, rx: 6, fill: '#12312A' }, mon);
      const dashes = L.text(mon, '- - -', { x: 59, y: -28, 'text-anchor': 'middle', 'font-size': 22, 'font-weight': 800, fill: C.greenL, 'letter-spacing': 3, 'data-deco': 1 });
      el('circle', { cx: 28, cy: -9, r: 5, fill: C.goldD }, mon);
      el('circle', { cx: 50, cy: -9, r: 5, fill: C.steelD }, mon);
      el('rect', { x: 66, y: -13, width: 38, height: 8, rx: 4, fill: C.steel }, mon);

      // real arm (cuff on the upper arm) + red ghost at the lap position
      const armG = g(fig);
      const arm = F.arm(armG, 'a3', { S: SH, len: 170, fore: 112, cuff: true, device: { x: 470, y: -326 }, sleeve: PAL_DARK.shirt, sleeveShade: '#000', sleeveFrac: 0.1 });
      const ghostG = g(fig);
      const ghost = F.arm(ghostG, 'a3g', { S: SH, len: 170, fore: 112, cuff: true, tint: { skin: '#E8837F', skinD: '#C8605C', skinL: '#F6B3B0' }, cuffStops: [[0, '#F29C98'], [1, '#C8605C']], sleeve: '#F4B1AE', sleeveFrac: 0.1 });
      ghost.set(TH_LOW);
      el('circle', { cx: 0, cy: 0, r: 0 }, ghostG);

      // heart + heart-level line
      const lineY = SH.y + 170 * 0.55 * Math.sin(TH_OK * Math.PI / 180);   // cuff middle when resting on the table
      const lvl = g(fig);
      const lineGlow = el('line', { x1: -6, y1: lineY, x2: 410, y2: lineY, stroke: C.goldL, 'stroke-width': 12, opacity: 0.18, 'stroke-linecap': 'round' }, lvl);
      const line = el('line', { x1: -6, y1: lineY, x2: 410, y2: lineY, stroke: C.goldL, 'stroke-width': 4.5, 'stroke-linecap': 'round', 'stroke-dasharray': '16 10' }, lvl);
      const heartG = g(fig, { transform: 'translate(-6 ' + lineY + ')' });
      const hGlow = el('circle', { r: 40, fill: '#F27B77', opacity: 0.25 }, heartG);
      const hRing = el('circle', { r: 30, fill: 'none', stroke: '#F27B77', 'stroke-width': 3, opacity: 0 }, heartG);
      const heart = F.heart(g(heartG), 'h3', 50);
      // level bubble glyph at the end of the line
      const lev = g(fig, { transform: 'translate(440 ' + lineY + ')' });
      el('rect', { x: -52, y: -17, width: 104, height: 34, rx: 17, fill: '#0A3328', stroke: C.goldL, 'stroke-width': 3 }, lev);
      el('rect', { x: -44, y: -9, width: 88, height: 18, rx: 9, fill: '#F6E3A1', opacity: 0.9 }, lev);
      el('line', { x1: -9, y1: -9, x2: -9, y2: 9, stroke: C.goldD, 'stroke-width': 2.5 }, lev);
      el('line', { x1: 9, y1: -9, x2: 9, y2: 9, stroke: C.goldD, 'stroke-width': 2.5 }, lev);
      const bubble = el('ellipse', { cx: 0, cy: 0, rx: 8, ry: 6, fill: C.green, stroke: '#fff', 'stroke-width': 1.5 }, lev);
      // gap marker (cuff middle vs heart level) + TOO LOW tag
      const gap = g(fig);
      const gapLine = el('line', { stroke: C.red, 'stroke-width': 4.5, 'stroke-linecap': 'round' }, gap);
      const gapA = el('path', { fill: C.red }, gap), gapB = el('path', { fill: C.red }, gap);
      const tag = g(fig, { transform: 'translate(60 -212)' });
      el('rect', { x: -86, y: -25, width: 172, height: 50, rx: 25, fill: C.red, stroke: '#fff', 'stroke-width': 3 }, tag);
      L.text(tag, 'TOO LOW', { x: 0, y: 10, 'text-anchor': 'middle', 'font-size': 28, 'font-weight': 800, fill: '#fff', 'letter-spacing': 1.5 });
      const chk = F.checkBadge(g(fig, { transform: 'translate(440 ' + (lineY - 62) + ')' }), 34);
      const chkG = chk.g.parentNode;

      return {
        update(e) {
          const at = e.at, t = e.t;
          // staging
          const stg = (t0) => fade(at, t0, 0.5);
          const pF = stg(0.1), pT = stg(0.2), pP = stg(0.3);
          L.op(floorG, pF); L.attr(floorLine, 'x2', L.r2(-140 + (W + 300) * L.eOut3(L.seg(at, 0.05, 0.6))));
          L.op(P.chairBack, pF); L.op(P.seat, pF); L.tf(P.chairBack, 0, (1 - pF) * 40); L.tf(P.seat, 0, (1 - pF) * 40);
          L.op(table, pT); L.op(tLegB, pT); L.tf(table, (1 - pT) * 60, 0); L.tf(tLegB, (1 - pT) * 60, 0);
          L.op(P.farLeg, pP); L.op(P.nearLeg, pP); L.op(P.upper, pP);
          L.tf(P.upper, 0, (1 - pP) * -30, 1, 1 + Math.sin(t * 2.2) * 0.008, 0, HIP.x, HIP.y);
          L.tf(P.nearLeg, 0, (1 - pP) * -30); L.tf(P.farLeg, 0, (1 - pP) * -30);
          L.tf(P.head, 0, 0, 1, 1, Math.sin(t * 1.3) * 0.7, 10, -430);
          // arm: starts low (lap), lifts onto the table
          const lift = L.eOutBack(L.eIO2(L.seg(at, 1.6, 0.85)), 0.8);
          const idle = at > 2.5 ? Math.sin(t * 1.9) * 0.45 : 0;
          const th = TH_LOW + (TH_OK - TH_LOW) * lift + idle;
          const pa = fade(at, 0.5, 0.4);
          L.op(armG, pa);
          arm.set(th);
          // ghost (red) = the "too low" position
          const gIn = fade(at, 0.95, 0.3);
          const gOut = 1 - fade(at, 2.4, 0.4);
          const lifting = L.seg(at, 1.6, 0.25);
          const gop = gIn * (0.6 - 0.28 * lifting) * gOut;
          L.op(ghostG, gop);
          // heart
          const hp = pop(at, 0.55, 0.6);
          const beat = Math.pow(Math.max(0, Math.sin(t * Math.PI * 2 / 1.0)), 8);
          L.tf(heartG, -6, lineY, hp * (1 + 0.14 * beat), hp * (1 + 0.14 * beat));
          L.op(heartG, L.seg(at, 0.55, 0.15));
          const ring = (t % 1.0);
          L.op(hRing, hp > 0.5 ? 0.6 * (1 - ring) : 0); L.attr(hRing, 'r', L.r2(26 + ring * 34));
          // heart-level line draws out from the heart
          const lp = L.eOut3(L.seg(at, 0.85, 0.7));
          L.attr(line, 'x2', L.r2(-6 + 416 * lp)); L.attr(lineGlow, 'x2', L.r2(-6 + 416 * lp));
          L.attr(line, 'stroke-dashoffset', L.r2(-t * 26));
          L.show(lvl, lp > 0.01);
          const ok = L.seg(at, 2.3, 0.5);
          const col = mix(C.goldL, C.green, ok);
          L.attr(line, 'stroke', col); L.attr(lineGlow, 'stroke', col);
          L.op(lineGlow, 0.18 + 0.16 * ok);
          const lv = pop(at, 1.45, 0.6);
          L.tf(lev, 440 + (1 - lv) * 20, lineY, lv * 0.85, lv * 0.85);
          L.op(lev, L.seg(at, 1.45, 0.2));
          L.attr(bubble, 'cx', L.r2(L.clamp((th - TH_OK) / (TH_LOW - TH_OK), -0.3, 1) * 34));
          // gap marker + tag: visible while the arm is low
          const gk = fade(at, 1.0, 0.35) * (1 - L.seg(at, 1.6 + 0.35, 0.3));
          const cm = arm.M;
          const gy1 = lineY, gy2 = cm.y, gx = cm.x + 56;
          L.attr(gapLine, 'x1', L.r2(gx)); L.attr(gapLine, 'x2', L.r2(gx)); L.attr(gapLine, 'y1', L.r2(gy1 + 6)); L.attr(gapLine, 'y2', L.r2(gy2 - 6));
          L.attr(gapA, 'd', 'M ' + L.r2(gx) + ' ' + L.r2(gy1) + ' l -7 10 l 14 0 z'); L.attr(gapB, 'd', 'M ' + L.r2(gx) + ' ' + L.r2(gy2) + ' l -7 -10 l 14 0 z');
          L.op(gap, gk * (gy2 - gy1 > 8 ? 1 : 0));
          const tp = pop(at, 1.05, 0.5);
          L.tf(tag, 60, -212, tp, tp); L.op(tag, L.seg(at, 1.05, 0.15) * (1 - L.seg(at, 1.95, 0.3)));
          // check when settled
          chk.set(L.seg(at, 2.45, 0.55), Math.max(0, at - 2.45));
          L.tf(chkG, 440, lineY - 62 + Math.sin(t * 2) * 1.5);
        }
      };
    }
  };
})();
