/* World: MECH (machined steel). */
(function () {
  const P = window.PIP;
  const { W, H, PX, PY, U, rng, hash, clamp, lerp, seg, E, canvas, ctx2d, withRig, drawHeart, drawEyes, gearPath, toScreen } = P;
  const SS = 2; // sprite supersampling

  function gearSprite(R, teeth, pal, seed) {
    const pad = 24, size = Math.ceil((R + pad) * 2 * SS);
    const c = canvas(size, size), g = ctx2d(c);
    const cx = size / 2, cy = size / 2;
    g.scale(SS, SS);
    const o = size / 2 / SS;
    const depth = Math.max(8, R * 0.13);
    // teeth + rim silhouette
    gearPath(g, o, o, R, teeth, depth, 0);
    g.fillStyle = pal.base;
    g.fill();
    g.lineWidth = 2;
    g.strokeStyle = pal.edge;
    g.stroke();
    // lathe rings (rotationally symmetric, so rotation never fights the light)
    const R0 = R - depth;
    for (let r = R0; r > R0 * 0.62; r -= 2.2) {
      const v = hash(Math.floor(r * 10) + seed);
      g.strokeStyle = v < 0.5 ? `rgba(255,255,255,${0.04 + v * 0.1})` : `rgba(0,0,0,${0.05 + (v - 0.5) * 0.14})`;
      g.lineWidth = 1.2;
      g.beginPath();
      g.arc(o, o, r, 0, Math.PI * 2);
      g.stroke();
    }
    // recessed web
    g.beginPath();
    g.arc(o, o, R0 * 0.62, 0, Math.PI * 2);
    g.fillStyle = pal.web;
    g.fill();
    g.lineWidth = 3;
    g.strokeStyle = pal.edge;
    g.stroke();
    // lightening holes
    g.save();
    g.globalCompositeOperation = "destination-out";
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * Math.PI * 2;
      g.beginPath();
      g.arc(o + Math.cos(a) * R0 * 0.44, o + Math.sin(a) * R0 * 0.44, R0 * 0.12, 0, Math.PI * 2);
      g.fill();
    }
    g.restore();
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * Math.PI * 2;
      g.beginPath();
      g.arc(o + Math.cos(a) * R0 * 0.44, o + Math.sin(a) * R0 * 0.44, R0 * 0.12, 0, Math.PI * 2);
      g.lineWidth = 2.5;
      g.strokeStyle = pal.edge;
      g.stroke();
    }
    // hub
    const hg = g.createRadialGradient(o - R0 * 0.08, o - R0 * 0.08, 1, o, o, R0 * 0.26);
    hg.addColorStop(0, pal.hubHi);
    hg.addColorStop(1, pal.hub);
    g.beginPath();
    g.arc(o, o, R0 * 0.26, 0, Math.PI * 2);
    g.fillStyle = hg;
    g.fill();
    g.lineWidth = 2.5;
    g.strokeStyle = pal.edge;
    g.stroke();
    g.beginPath();
    g.arc(o, o, R0 * 0.09, 0, Math.PI * 2);
    g.fillStyle = "#0B0C0E";
    g.fill();
    g.fillRect(o - R0 * 0.025, o - R0 * 0.13, R0 * 0.05, R0 * 0.06);
    return { c, R, R0, depth, half: size / 2 / SS };
  }

  function shadowOf(sp) {
    const c = canvas(sp.c.width, sp.c.height), g = ctx2d(c);
    g.filter = "blur(12px)";
    g.drawImage(sp.c, 0, 0);
    g.filter = "none";
    g.globalCompositeOperation = "source-in";
    g.fillStyle = "rgba(0,0,0,0.75)";
    g.fillRect(0, 0, c.width, c.height);
    return c;
  }

  function blurred(sp, px, dim) {
    const c = canvas(sp.c.width, sp.c.height), g = ctx2d(c);
    g.filter = `blur(${px}px) brightness(${dim})`;
    g.drawImage(sp.c, 0, 0);
    return c;
  }

  // draw a gear sprite rotated, with light fixed in screen space (sheen on the symmetric rim + hub)
  function drawGear(ctx, sp, x, y, ang, opts = {}) {
    const h = sp.half;
    if (opts.shadow) {
      ctx.save();
      ctx.translate(x + 10, y + 14);
      ctx.rotate(ang);
      ctx.drawImage(opts.shadow, -h, -h, h * 2, h * 2);
      ctx.restore();
    }
    ctx.save();
    ctx.translate(x, y);
    ctx.save();
    ctx.rotate(ang);
    ctx.drawImage(opts.img || sp.c, -h, -h, h * 2, h * 2);
    ctx.restore();
    if (opts.sheen !== false) {
      const R0 = sp.R0;
      const cg = ctx.createConicGradient(-Math.PI / 4, 0, 0);
      cg.addColorStop(0, "rgba(255,255,255,0.34)");
      cg.addColorStop(0.12, "rgba(255,255,255,0)");
      cg.addColorStop(0.38, "rgba(0,0,0,0.22)");
      cg.addColorStop(0.5, "rgba(255,255,255,0.26)");
      cg.addColorStop(0.62, "rgba(255,255,255,0)");
      cg.addColorStop(0.88, "rgba(0,0,0,0.22)");
      cg.addColorStop(1, "rgba(255,255,255,0.34)");
      ctx.fillStyle = cg;
      ctx.beginPath();
      ctx.arc(0, 0, R0 - 1, 0, Math.PI * 2);
      ctx.arc(0, 0, R0 * 0.62, 0, Math.PI * 2, true);
      ctx.fill();
      ctx.beginPath();
      ctx.arc(0, 0, R0 * 0.26, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  const STEEL = { base: "#A6ABB2", web: "#7F848B", edge: "#24272C", hub: "#8E939A", hubHi: "#E6E9ED" };
  const DARK = { base: "#4E535A", web: "#3C4046", edge: "#15171A", hub: "#4A4E55", hubHi: "#8A8F96" };
  const ORANGE = { base: "#E2662F", web: "#B84A1D", edge: "#3A1406", hub: "#C9561F", hubHi: "#FFB27A" };

  let wall, floor, bgGears = [], inner = {}, brushed;

  function build() {
    // riveted wall
    wall = canvas(W + 200, H + 200);
    const g = ctx2d(wall);
    const bg = g.createRadialGradient(260, 380, 80, 540, 900, 1700);
    bg.addColorStop(0, "#4A4F57");
    bg.addColorStop(0.5, "#2B2E34");
    bg.addColorStop(1, "#141518");
    g.fillStyle = bg;
    g.fillRect(0, 0, wall.width, wall.height);
    const R = rng(41);
    for (let i = 0; i < 2600; i++) {
      const x = R() * wall.width, y = R() * wall.height, l = 6 + R() * 40, a = (R() - 0.5) * 0.3;
      g.strokeStyle = `rgba(255,255,255,${0.015 + R() * 0.035})`;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(x, y);
      g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l);
      g.stroke();
    }
    for (let py = 0; py < wall.height; py += 360)
      for (let px = (py / 360) % 2 ? -180 : 0; px < wall.width; px += 360) {
        g.strokeStyle = "rgba(0,0,0,0.55)";
        g.lineWidth = 4;
        g.strokeRect(px + 2, py + 2, 356, 356);
        g.strokeStyle = "rgba(255,255,255,0.07)";
        g.lineWidth = 2;
        g.strokeRect(px + 6, py + 6, 348, 348);
        for (const [rx, ry] of [[22, 22], [338, 22], [22, 338], [338, 338], [180, 22], [180, 338]]) {
          const rg = g.createRadialGradient(px + rx - 3, py + ry - 3, 1, px + rx, py + ry, 9);
          rg.addColorStop(0, "#C9CDD3");
          rg.addColorStop(1, "#30343A");
          g.fillStyle = rg;
          g.beginPath();
          g.arc(px + rx, py + ry, 8, 0, 7);
          g.fill();
        }
      }
    for (let i = 0; i < 14; i++) {
      const x = R() * wall.width, y = R() * wall.height, r = 80 + R() * 260;
      const gg = g.createRadialGradient(x, y, 0, x, y, r);
      gg.addColorStop(0, "rgba(0,0,0,0.25)");
      gg.addColorStop(1, "rgba(0,0,0,0)");
      g.fillStyle = gg;
      g.fillRect(x - r, y - r, r * 2, r * 2);
    }

    // floor: diamond tread plate
    floor = canvas(W + 200, 700);
    const f = ctx2d(floor);
    const fg = f.createLinearGradient(0, 0, 0, 700);
    fg.addColorStop(0, "#5A5F67");
    fg.addColorStop(0.08, "#33363C");
    fg.addColorStop(1, "#0E0F11");
    f.fillStyle = fg;
    f.fillRect(0, 0, floor.width, 700);
    for (let y = 30; y < 700; y += 34)
      for (let x = ((y / 34) % 2) * 26; x < floor.width; x += 52) {
        f.save();
        f.translate(x, y);
        f.rotate(((y / 34) % 2 ? 1 : -1) * 0.6);
        f.fillStyle = "rgba(255,255,255,0.10)";
        f.fillRect(-14, -3, 28, 6);
        f.fillStyle = "rgba(0,0,0,0.35)";
        f.fillRect(-14, 2, 28, 3);
        f.restore();
      }
    f.fillStyle = "#A9AEB5";
    f.fillRect(0, 0, floor.width, 4);

    // background gears at depth
    const big = gearSprite(260, 26, DARK, 3), mid = gearSprite(170, 18, DARK, 5), small = gearSprite(110, 12, DARK, 7);
    bgGears = [
      { sp: big, img: blurred(big, 6, 0.75), x: 40, y: 240, sp_: 0.25 },
      { sp: mid, img: blurred(mid, 5, 0.8), x: 330, y: 70, sp_: -0.38 },
      { sp: big, img: blurred(big, 6, 0.7), x: 1050, y: 470, sp_: -0.2 },
      { sp: small, img: blurred(small, 4, 0.85), x: 770, y: 170, sp_: 0.6 },
      { sp: mid, img: blurred(mid, 5, 0.75), x: -10, y: 1180, sp_: 0.33 },
      { sp: small, img: blurred(small, 4, 0.8), x: 1010, y: 1120, sp_: -0.55 },
    ];

    // inner gears for Pip's body (pixel space of a 600 x 408 body, origin at centre)
    const dr = gearSprite(108, 15, ORANGE, 9);
    const s70 = gearSprite(72, 10, STEEL, 11), s48 = gearSprite(48, 7, STEEL, 13), s40 = gearSprite(40, 6, STEEL, 15);
    inner = {
      drive: { sp: dr, sh: shadowOf(dr), x: 0, y: 48 },
      gears: [
        { sp: s70, sh: shadowOf(s70), x: 158, y: 100, ratio: -108 / 72, ph: 0.2 },
        { sp: s70, sh: shadowOf(s70), x: -158, y: 100, ratio: -108 / 72, ph: 0.25 },
        { sp: s48, sh: shadowOf(s48), x: 0, y: -116, ratio: -108 / 48, ph: 0.1 },
        { sp: s40, sh: shadowOf(s40), x: -238, y: -148, ratio: 108 / 40, ph: 0.3 },
        { sp: s40, sh: shadowOf(s40), x: 238, y: -148, ratio: 108 / 40, ph: 0.4 },
      ],
      ant: s40,
    };
    // brushed steel strip for the body frame
    brushed = canvas(600, 408);
    const b = ctx2d(brushed);
    const lg = b.createLinearGradient(0, 0, 0, 408);
    lg.addColorStop(0, "#E1E4E8");
    lg.addColorStop(0.5, "#B3B8BF");
    lg.addColorStop(1, "#7D828A");
    b.fillStyle = lg;
    b.fillRect(0, 0, 600, 408);
    const RB = rng(77);
    for (let i = 0; i < 900; i++) {
      const y = RB() * 408, x = RB() * 600, l = 30 + RB() * 160;
      b.strokeStyle = `rgba(${RB() < 0.5 ? "255,255,255" : "0,0,0"},${0.03 + RB() * 0.06})`;
      b.lineWidth = 1;
      b.beginPath();
      b.moveTo(x, y);
      b.lineTo(x + l, y);
      b.stroke();
    }
  }

  const gearAngle = (lt) => 0.8 * lt + 0.16 * Math.pow(Math.max(0, lt), 3);

  function wrench(c, dir) {
    // handle
    const lg = c.createLinearGradient(0, -20, 0, 20);
    lg.addColorStop(0, "#EEF0F3");
    lg.addColorStop(0.5, "#A9AEB5");
    lg.addColorStop(1, "#5B6067");
    c.fillStyle = lg;
    c.beginPath();
    c.roundRect(dir > 0 ? 0 : -150, -17, 150, 34, 12);
    c.fill();
    c.lineWidth = 4;
    c.strokeStyle = "#1F2226";
    c.stroke();
    // open-end head
    const hx = dir * 175;
    c.beginPath();
    c.arc(hx, 0, 50, 0, Math.PI * 2);
    c.fillStyle = lg;
    c.fill();
    c.stroke();
    c.save();
    c.globalCompositeOperation = "destination-out";
    c.restore();
    c.fillStyle = "#26292E";
    c.beginPath();
    c.moveTo(hx + dir * 8, -20);
    c.lineTo(hx + dir * 60, -30);
    c.lineTo(hx + dir * 60, 30);
    c.lineTo(hx + dir * 8, 20);
    c.closePath();
    c.fill();
    c.fillStyle = "#1F2226";
    c.beginPath();
    c.arc(hx - dir * 12, 0, 7, 0, 7);
    c.fill();
  }

  function spring(c, x, y0, y1, turns) {
    const h = y1 - y0, step = h / (turns * 2);
    const back = [], front = [];
    for (let i = 0; i <= turns * 2; i++) {
      const y = y0 + i * step, xx = x + (i % 2 ? 24 : -24);
      (i % 2 ? front : back).push([xx, y]);
    }
    c.lineCap = "round";
    // back strands (right -> left, darker)
    c.strokeStyle = "#3E4248";
    c.lineWidth = 11;
    c.beginPath();
    for (let i = 0; i < turns * 2; i += 2) {
      c.moveTo(x - 24, y0 + i * step);
      c.lineTo(x + 24, y0 + (i + 1) * step);
    }
    c.stroke();
    // front strands
    c.strokeStyle = "#1B1D21";
    c.lineWidth = 14;
    c.beginPath();
    for (let i = 1; i < turns * 2; i += 2) {
      c.moveTo(x + 24, y0 + i * step);
      c.lineTo(x - 24, y0 + (i + 1) * step);
    }
    c.stroke();
    c.strokeStyle = "#C6CBD1";
    c.lineWidth = 9;
    c.stroke();
    c.strokeStyle = "rgba(255,255,255,0.75)";
    c.lineWidth = 3;
    c.stroke();
  }

  function pipMech(ctx, r, lt, g) {
    const ang = gearAngle(lt);
    withRig(ctx, r, (c, lw) => {
      c.save();
      c.scale(lw, lw);
      // spring legs (inside unit-space squash, so they compress with the body)
      for (const x of [-201, -93, 93, 201]) {
        spring(c, x, 196, 312, 4);
        c.fillStyle = "#7A7F87";
        c.fillRect(x - 40, 310, 80, 16);
        c.lineWidth = 3;
        c.strokeStyle = "#1B1D21";
        c.strokeRect(x - 40, 310, 80, 16);
      }
      // wrench arms
      c.save();
      c.translate(-292, -10);
      c.rotate(-r.armL);
      wrench(c, -1);
      c.restore();
      c.save();
      c.translate(292, -10);
      c.rotate(r.armR);
      wrench(c, 1);
      c.restore();
      // antenna: steel stem + head with a turning gear
      c.save();
      c.translate(0, -204);
      c.rotate(r.ant);
      c.fillStyle = "#8D929A";
      c.fillRect(-15, -86, 30, 90);
      c.strokeStyle = "#1B1D21";
      c.lineWidth = 3;
      c.strokeRect(-15, -86, 30, 90);
      c.drawImage(brushed, 0, 0, 120, 120, -42, -168, 84, 84);
      c.strokeRect(-42, -168, 84, 84);
      c.beginPath();
      c.rect(-34, -160, 68, 68);
      c.clip();
      c.fillStyle = "#0B0C0E";
      c.fillRect(-34, -160, 68, 68);
      drawGear(c, inner.ant, 0, -126, ang * 2.4, { sheen: false });
      c.restore();
      // body: brushed frame, black recess, meshing gears
      c.drawImage(brushed, -300, -204);
      c.fillStyle = "#0A0B0D";
      c.fillRect(-276, -180, 552, 360);
      c.save();
      c.beginPath();
      c.rect(-276, -180, 552, 360);
      c.clip();
      const rg = c.createRadialGradient(0, 0, 80, 0, 0, 380);
      rg.addColorStop(0, "#1A1C20");
      rg.addColorStop(1, "#050506");
      c.fillStyle = rg;
      c.fillRect(-276, -180, 552, 360);
      for (const q of inner.gears) drawGear(c, q.sp, q.x, q.y, ang * q.ratio + q.ph, { shadow: q.sh });
      drawGear(c, inner.drive.sp, inner.drive.x, inner.drive.y, ang, { shadow: inner.drive.sh });
      // inner shadow of the recess
      const ig = c.createLinearGradient(0, -180, 0, -120);
      ig.addColorStop(0, "rgba(0,0,0,0.75)");
      ig.addColorStop(1, "rgba(0,0,0,0)");
      c.fillStyle = ig;
      c.fillRect(-276, -180, 552, 60);
      c.restore();
      // ruler plate + rivets
      c.fillStyle = "#C9CDD3";
      c.fillRect(-262, -198, 150, 16);
      c.fillStyle = "#24272C";
      for (let k = 0; k < 15; k++) c.fillRect(-258 + k * 10, -198, 2, k % 5 ? 8 : 13);
      for (const [x, y] of [[-286, -190], [286, -190], [-286, 190], [286, 190]]) {
        const rv = c.createRadialGradient(x - 3, y - 3, 1, x, y, 9);
        rv.addColorStop(0, "#FFFFFF");
        rv.addColorStop(1, "#4D5259");
        c.fillStyle = rv;
        c.beginPath();
        c.arc(x, y, 8, 0, 7);
        c.fill();
      }
      c.lineWidth = 6;
      c.strokeStyle = "#1B1D21";
      c.strokeRect(-300, -204, 600, 408);
      c.strokeStyle = "rgba(255,255,255,0.55)";
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(-296, 200);
      c.lineTo(-296, -200);
      c.lineTo(296, -200);
      c.stroke();
      // porthole eyes
      for (const e of P.EYES) {
        const ex = (e.x + e.w / 2) * 600, ey = (P.EYE_Y + P.EYE_H / 2) * 600;
        const pg = c.createLinearGradient(ex - 80, ey - 80, ex + 80, ey + 80);
        pg.addColorStop(0, "#F1F3F5");
        pg.addColorStop(1, "#5F646B");
        c.beginPath();
        c.arc(ex, ey, 82, 0, Math.PI * 2);
        c.arc(ex, ey, 62, 0, Math.PI * 2, true);
        c.fillStyle = pg;
        c.fill();
        c.lineWidth = 3;
        c.strokeStyle = "#1B1D21";
        c.stroke();
        c.beginPath();
        c.arc(ex, ey, 62, 0, Math.PI * 2);
        c.fillStyle = "#0C1418";
        c.fill();
        for (let k = 0; k < 8; k++) {
          const a = (k / 8) * Math.PI * 2;
          c.fillStyle = "#2B2F35";
          c.beginPath();
          c.arc(ex + Math.cos(a) * 72, ey + Math.sin(a) * 72, 4.5, 0, 7);
          c.fill();
        }
        // glass glint
        c.strokeStyle = "rgba(255,255,255,0.35)";
        c.lineWidth = 5;
        c.beginPath();
        c.arc(ex, ey, 50, Math.PI * 1.1, Math.PI * 1.45);
        c.stroke();
      }
      c.restore();
      drawEyes(c, r, lw, { fill: "#FFFFFF", stroke: "#0B0C0E", lw: 5 });
      c.save();
      c.translate(0, -0.06);
      drawHeart(c, r, lw, 0.3);
      c.restore();
    });
  }

  function sparks(ctx, r, lt) {
    if (lt < 1.4) return;
    const N = (x) => (x <= 0 ? 0 : 40 * x * x + 24 * x);
    const k0 = Math.floor(N(lt - 1.4 - 0.55)), k1 = Math.floor(N(lt - 1.4));
    const em = toScreen(r, 0.17, 0.2);
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.lineCap = "round";
    for (let k = Math.max(0, k0); k <= k1; k++) {
      // birth time: invert N
      const tb = 1.4 + (-24 + Math.sqrt(576 + 160 * k)) / 80;
      const age = lt - tb;
      if (age < 0 || age > 0.55) continue;
      const R = rng(k * 7919 + 5);
      const a = -Math.PI * (0.15 + R() * 0.55);
      const v = 900 + R() * 1400;
      const vx = Math.cos(a) * v, vy = Math.sin(a) * v;
      const x = em.x + vx * age, y = em.y + vy * age + 0.5 * 2600 * age * age;
      const tvx = vx, tvy = vy + 2600 * age;
      const life = age / 0.55;
      const col = life < 0.25 ? "255,250,230" : life < 0.6 ? "255,190,90" : "240,90,30";
      ctx.strokeStyle = `rgba(${col},${1 - life})`;
      ctx.lineWidth = 4.5 * (1 - life * 0.6);
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x - tvx * 0.022, y - tvy * 0.022);
      ctx.stroke();
    }
    ctx.restore();
  }

  function draw(ctx, g, r, lt, cam) {
    ctx.save();
    P.camApply(ctx, cam);
    ctx.drawImage(wall, -100, -100);
    // the wall's clockwork ticks on the beat: each beat is one ratchet step with a little overshoot
    const beat = Math.floor(g * 2), tick = beat + P.spring(g - beat / 2, 0.32, 7);
    for (const q of bgGears) drawGear(ctx, q.sp, q.x, q.y, tick * 0.8 * q.sp_, { img: q.img, sheen: false });
    // atmospheric falloff toward the floor
    const ag = ctx.createLinearGradient(0, 900, 0, 1400);
    ag.addColorStop(0, "rgba(10,11,13,0)");
    ag.addColorStop(1, "rgba(10,11,13,0.55)");
    ctx.fillStyle = ag;
    ctx.fillRect(-100, 900, W + 200, 500);
    ctx.drawImage(floor, -100, PY + 0.54 * U);
    P.contactShadow(ctx, r, 0.75);
    pipMech(ctx, r, lt, g);
    sparks(ctx, r, lt);
    ctx.restore();
  }

  P.worlds.mech = { init: build, draw, gearAngle };
})();
