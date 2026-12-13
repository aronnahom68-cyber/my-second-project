/* Worlds: PLAIN (the source sprite) and MATH (ink on paper). */
(function () {
  const P = window.PIP;
  const { W, H, PX, PY, U, rng, hash, clamp, lerp, seg, E, canvas, ctx2d, withRig, drawHeart, drawEyes } = P;
  const INK = "#0D0D0D";

  function camApply(ctx, cam) {
    if (!cam) return;
    const fx = cam.fx ?? PX, fy = cam.fy ?? PY;
    ctx.translate(fx + (cam.ox || 0), fy + (cam.oy || 0));
    if (cam.rot) ctx.rotate(cam.rot);
    ctx.scale(cam.z || 1, cam.z || 1);
    ctx.translate(-fx, -fy);
  }
  P.camApply = camApply;

  function contactShadow(ctx, r, alpha, color = "0,0,0") {
    const lift = clamp(-r.dy / 300);
    const w = r.U * 0.62 * (1 - 0.35 * lift), y = r.y + 0.56 * r.U;
    const g = ctx.createRadialGradient(r.x, y, 0, r.x, y, w);
    g.addColorStop(0, `rgba(${color},${alpha * (1 - 0.6 * lift)})`);
    g.addColorStop(1, `rgba(${color},0)`);
    ctx.save();
    ctx.translate(r.x, y);
    ctx.scale(1, 0.16);
    ctx.translate(-r.x, -y);
    ctx.fillStyle = g;
    ctx.fillRect(r.x - w, y - w, w * 2, w * 2);
    ctx.restore();
  }
  P.contactShadow = contactShadow;

  /* ================= PLAIN ================= */
  let plainBg = null;
  function buildPlain() {
    plainBg = canvas(W, H);
    const g = ctx2d(plainBg);
    g.fillStyle = "#121010";
    g.fillRect(0, 0, W, H);
    const rg = g.createRadialGradient(540, 820, 60, 540, 900, 1250);
    rg.addColorStop(0, "#3A2C27");
    rg.addColorStop(0.55, "#1C1615");
    rg.addColorStop(1, "#0E0C0C");
    g.fillStyle = rg;
    g.fillRect(0, 0, W, H);
    g.strokeStyle = "rgba(255,235,225,0.05)";
    g.lineWidth = 2;
    for (let x = 0; x <= W; x += 24) {
      g.beginPath();
      g.moveTo(x + 0.5, 0);
      g.lineTo(x + 0.5, H);
      g.stroke();
    }
    for (let y = 0; y <= H; y += 24) {
      g.beginPath();
      g.moveTo(0, y + 0.5);
      g.lineTo(W, y + 0.5);
      g.stroke();
    }
    // floor plane under the feet line
    const fy = PY + 0.54 * U;
    const fg = g.createLinearGradient(0, fy, 0, H);
    fg.addColorStop(0, "rgba(217,119,87,0.10)");
    fg.addColorStop(1, "rgba(0,0,0,0.35)");
    g.fillStyle = fg;
    g.fillRect(0, fy, W, H - fy);
    g.fillStyle = "rgba(217,119,87,0.35)";
    g.fillRect(0, fy, W, 3);
  }

  function pipPlain(ctx, r) {
    withRig(ctx, r, (c, lw) => {
      c.fillStyle = P.SALMON;
      // legs
      const legX = [-0.37, -0.19, 0.12, 0.3];
      legX.forEach((x, i) => {
        const lift = (i % 2 ? 1 : -1) * r.legs * 0.03;
        c.fillRect(x, 0.33, 0.07, 0.21 + lift);
      });
      // arms (blocks)
      c.save();
      c.translate(-0.5, -0.01);
      c.rotate(-r.armL);
      c.fillRect(-0.14, -0.07, 0.15, 0.14);
      c.restore();
      c.save();
      c.translate(0.5, -0.01);
      c.rotate(r.armR);
      c.fillRect(-0.01, -0.07, 0.15, 0.14);
      c.restore();
      // antenna (lags body by r.ant)
      c.save();
      c.translate(0, -0.34);
      c.rotate(r.ant);
      c.fillRect(-0.025, -0.14, 0.05, 0.15);
      c.fillRect(-0.065, -0.27, 0.13, 0.13);
      c.restore();
      // body with pixel-art shading bands
      c.fillRect(-0.5, -0.34, 1, 0.68);
      c.fillStyle = "#E99579";
      c.fillRect(-0.5, -0.34, 1, 0.03);
      c.fillStyle = "#B4593D";
      c.fillRect(-0.5, 0.31, 1, 0.03);
      c.fillStyle = "rgba(0,0,0,0.08)";
      c.fillRect(0.46, -0.34, 0.04, 0.68);
      drawEyes(c, r, lw, { fill: "#171111" });
      drawHeart(c, r, lw, 0.3);
    });
  }

  P.worlds.plain = {
    init: buildPlain,
    draw(ctx, g, r, lt, cam) {
      ctx.save();
      camApply(ctx, cam);
      ctx.drawImage(plainBg, -60, -60, W + 120, H + 120);
      contactShadow(ctx, r, 0.55);
      pipPlain(ctx, r);
      ctx.restore();
    },
    pip: pipPlain,
  };

  /* ================= MATH ================= */
  let paper = null, solids = null, glyphs = [], formulas = [];
  const BT_W = 1200, BT_H = 816; // body texture, 2x
  let bodyTex = null, bodyCtx = null;
  const POOL = "∑∫∂∇√∞πλΔΩ∈±≈≠θμσ∮∏αβγφψ0123456789+−×÷=<>(){}[]xyzℝℕ∀∃⊂∪∩→⇒%#";
  const FONTS = ["700 {s}px MathSerif", "700 {s}px MathSans", "italic 500 {s}px 'EB Garamond'", "700 {s}px 'Space Mono'", "400 {s}px MathSerif"];

  function buildMath() {
    paper = canvas(W + 160, H + 160);
    const g = ctx2d(paper);
    g.fillStyle = "#F2EFE6";
    g.fillRect(0, 0, paper.width, paper.height);
    const R = rng(11);
    // paper fibres
    for (let i = 0; i < 9000; i++) {
      const x = R() * paper.width, y = R() * paper.height, a = R() * Math.PI, l = 3 + R() * 10;
      g.strokeStyle = `rgba(${R() < 0.5 ? "120,110,90" : "255,255,255"},${0.05 + R() * 0.07})`;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(x, y);
      g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l);
      g.stroke();
    }
    // grid
    for (let x = 0; x <= paper.width; x += 24) {
      g.fillStyle = x % 120 === 0 ? "rgba(150,140,118,0.42)" : "rgba(160,150,128,0.22)";
      g.fillRect(x, 0, x % 120 === 0 ? 2 : 1, paper.height);
    }
    for (let y = 0; y <= paper.height; y += 24) {
      g.fillStyle = y % 120 === 0 ? "rgba(150,140,118,0.42)" : "rgba(160,150,128,0.22)";
      g.fillRect(0, y, paper.width, y % 120 === 0 ? 2 : 1);
    }
    // soft paper vignette
    const vg = g.createRadialGradient(paper.width / 2, paper.height * 0.48, 300, paper.width / 2, paper.height / 2, 1300);
    vg.addColorStop(0, "rgba(255,255,255,0)");
    vg.addColorStop(1, "rgba(120,100,70,0.22)");
    g.fillStyle = vg;
    g.fillRect(0, 0, paper.width, paper.height);

    // grey low-poly solids and a histogram (static ink)
    solids = canvas(W, H);
    const s = ctx2d(solids);
    const tri = (pts, fill) => {
      s.beginPath();
      s.moveTo(pts[0][0], pts[0][1]);
      for (const p of pts.slice(1)) s.lineTo(p[0], p[1]);
      s.closePath();
      s.fillStyle = fill;
      s.fill();
      s.lineWidth = 3;
      s.strokeStyle = INK;
      s.lineJoin = "round";
      s.stroke();
    };
    // cube (isometric) bottom right
    const cx = 930, cy = 1690, a = 88;
    tri([[cx, cy - a], [cx + a * 0.87, cy - a / 2], [cx, cy], [cx - a * 0.87, cy - a / 2]], "#D9D6CE");
    tri([[cx - a * 0.87, cy - a / 2], [cx, cy], [cx, cy + a], [cx - a * 0.87, cy + a / 2]], "#8C8A86");
    tri([[cx + a * 0.87, cy - a / 2], [cx, cy], [cx, cy + a], [cx + a * 0.87, cy + a / 2]], "#4A4947");
    // tetra bottom left
    tri([[150, 1600], [250, 1780], [60, 1760]], "#BDBAB2");
    tri([[150, 1600], [250, 1780], [300, 1680]], "#6E6C69");
    // histogram + bell curve
    const hb = [30, 58, 104, 150, 176, 150, 104, 58, 30];
    hb.forEach((v, i) => {
      s.fillStyle = i === 4 ? "#3A3A3A" : "#A9A69F";
      s.fillRect(380 + i * 40, 1820 - v, 32, v);
      s.strokeStyle = INK;
      s.lineWidth = 2;
      s.strokeRect(380 + i * 40, 1820 - v, 32, v);
    });
    s.beginPath();
    for (let x = 0; x <= 360; x += 4) {
      const z = (x - 180) / 70;
      const y = 1820 - 200 * Math.exp(-z * z / 2);
      x ? s.lineTo(376 + x, y) : s.moveTo(376 + x, y);
    }
    s.strokeStyle = INK;
    s.lineWidth = 4;
    s.stroke();
    s.fillStyle = INK;
    s.fillRect(360, 1822, 400, 4);

    // glyph collage layout (body texture space)
    const G = rng(23);
    glyphs = [];
    const N = 175;
    for (let i = 0; i < N; i++) {
      const roll = G();
      const size = roll < 0.55 ? 44 + G() * 46 : roll < 0.88 ? 96 + G() * 64 : 180 + G() * 90;
      const ch = POOL[Math.floor(G() * POOL.length)];
      const isLetter = /[a-zxyz]/.test(ch);
      const font = (isLetter ? FONTS[2] : FONTS[Math.floor(G() * FONTS.length)]).replace("{s}", size.toFixed(0));
      glyphs.push({
        ch, font, size,
        x: -40 + G() * (BT_W + 80), y: -40 + G() * (BT_H + 80),
        rot: (G() - 0.5) * 0.5,
        tile: G() < 0.22, grey: G() < 0.1,
        t0: 0, spin: (G() - 0.5) * 1.6, dir: G() * Math.PI * 2,
      });
    }
    // arrival order: big ones first (they read as the slams), then small fill
    const order = glyphs.map((g2, i) => i).sort((a2, b2) => glyphs[b2].size - glyphs[a2].size + (hash(a2) - 0.5) * 80);
    order.forEach((gi, k) => (glyphs[gi].t0 = 0.1 + k * 0.0068 + Math.floor(k / 30) * 0.03));
    bodyTex = canvas(BT_W, BT_H);
    bodyCtx = ctx2d(bodyTex);

    formulas = [
      { s: "∑ 1/n² = π²/6", x: 70, y: 640, t: 0.9 },
      { s: "∇ · E = ρ / ε₀", x: 640, y: 610, t: 1.15 },
      { s: "φ = (1 + √5) / 2", x: 640, y: 1530, t: 1.4 },
      { s: "∫ e^−x² dx = √π", x: 60, y: 1530, t: 1.65 },
    ];
  }

  const DEAL = [4.0, 4.5, 4.75]; // film seconds (on the beat)
  const HEART_TY = ((0.08 + 0.34) / 0.68) * BT_H; // the heart, in body-texture space

  function drawBodyMath(lt, g) {
    const c = bodyCtx;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.fillStyle = P.SALMON;
    c.fillRect(0, 0, BT_W, BT_H);
    c.globalAlpha = E.p2out(seg(lt, 0.06, 0.55));
    c.fillStyle = INK;
    c.fillRect(0, 0, BT_W, BT_H);
    c.globalAlpha = 1;
    c.textAlign = "center";
    c.textBaseline = "middle";
    const flipSlot = Math.floor(g * 5);
    for (let i = 0; i < glyphs.length; i++) {
      const q = glyphs[i];
      const u = (lt - q.t0) / 0.24;
      if (u <= 0) continue;
      const e = E.expoOut(clamp(u));
      const sc = lerp(3.5, 1, e);
      const off = (1 - e) * 260;
      // living detail: a few glyphs flip like split-flap letters once landed
      let ch = q.ch, fy = 1;
      // on the beats before the compass, the whole collage re-deals itself in a wave out of the heart
      const dh = Math.hypot(q.x - BT_W / 2, q.y - HEART_TY);
      for (let j = 0; j < DEAL.length; j++) {
        const f = (g - DEAL[j] - dh / 2400) / 0.13;
        if (f >= 1) ch = POOL[Math.floor(hash(i * 13 + j * 101) * POOL.length)];
        else if (f > 0) {
          fy = Math.abs(Math.cos(Math.PI * f));
          if (f > 0.5) ch = POOL[Math.floor(hash(i * 13 + j * 101) * POOL.length)];
        }
      }
      if (u > 1.4 && fy === 1) {
        const h = hash(i * 977 + flipSlot * 31);
        if (h < 0.018) {
          const f = (g * 5) % 1;
          fy = Math.abs(Math.cos(Math.PI * f));
          if (f > 0.5) ch = POOL[Math.floor(hash(i + flipSlot) * POOL.length)];
        }
      }
      c.save();
      c.translate(q.x + Math.cos(q.dir) * off, q.y + Math.sin(q.dir) * off);
      c.rotate(q.rot + q.spin * (1 - e));
      c.scale(sc, sc * fy);
      c.font = q.font;
      if (q.tile) {
        const w = q.size * 0.82, h2 = q.size * 1.02;
        c.fillStyle = "#F4F2EC";
        c.fillRect(-w / 2, -h2 / 2, w, h2);
        c.lineWidth = 3;
        c.strokeStyle = INK;
        c.strokeRect(-w / 2, -h2 / 2, w, h2);
        c.fillStyle = INK;
      } else c.fillStyle = q.grey ? "#8D8D8D" : "#F4F2EC";
      c.fillText(ch, 0, q.size * 0.04);
      c.restore();
    }
    return bodyTex;
  }

  function icosa(ctx, cx, cy, r, ry, rx) {
    const p = (1 + Math.sqrt(5)) / 2;
    const V = [[-1, p, 0], [1, p, 0], [-1, -p, 0], [1, -p, 0], [0, -1, p], [0, 1, p], [0, -1, -p], [0, 1, -p], [p, 0, -1], [p, 0, 1], [-p, 0, -1], [-p, 0, 1]];
    const pr = V.map(([x, y, z]) => {
      let X = x * Math.cos(ry) + z * Math.sin(ry), Z = -x * Math.sin(ry) + z * Math.cos(ry);
      let Y = y * Math.cos(rx) - Z * Math.sin(rx);
      Z = y * Math.sin(rx) + Z * Math.cos(rx);
      const k = 3.2 / (3.2 + Z * 0.35);
      return [cx + (X * r * k) / 1.9, cy + (Y * r * k) / 1.9, Z];
    });
    ctx.lineWidth = 3;
    ctx.strokeStyle = INK;
    ctx.beginPath();
    for (let i = 0; i < 12; i++)
      for (let j = i + 1; j < 12; j++) {
        const d = Math.hypot(V[i][0] - V[j][0], V[i][1] - V[j][1], V[i][2] - V[j][2]);
        if (Math.abs(d - 2) < 0.01) {
          ctx.moveTo(pr[i][0], pr[i][1]);
          ctx.lineTo(pr[j][0], pr[j][1]);
        }
      }
    ctx.stroke();
    ctx.fillStyle = INK;
    for (const q of pr) {
      ctx.beginPath();
      ctx.arc(q[0], q[1], 5, 0, 7);
      ctx.fill();
    }
  }

  // shared with the composer: the compass circle that becomes a gear
  function gearState(lt) {
    const draw = E.p3io(seg(lt, 3.0, 3.5));
    const teeth = E.p3out(seg(lt, 3.5, 3.72));
    const open = E.p3in(seg(lt, 3.72, 4.02));
    return { draw, teeth, open, R: lerp(468, 1750, open), depth: 46 * teeth, ang: -Math.PI / 2 + lt * 0.9, cx: PX, cy: PY };
  }

  function pipMath(ctx, r, lt, g) {
    const tex = drawBodyMath(lt, g);
    const armIn = E.p4out(seg(lt, 0.52, 0.66));
    const legIn = lt > 0.3;
    withRig(ctx, r, (c, lw) => {
      c.save();
      c.scale(lw, lw); // pixel space at U=600
      c.textAlign = "center";
      c.textBaseline = "alphabetic";
      // legs: two π (stamped on landing), else plain blocks
      if (legIn) {
        const st = 1 + 0.5 * (1 - E.p4out(seg(lt, 0.3, 0.42)));
        c.fillStyle = INK;
        c.font = "700 300px MathSerif";
        for (const [x, ph] of [[-165, 0], [165, 1]]) {
          c.save();
          c.translate(x, 326 + (ph ? 1 : -1) * r.legs * 10);
          c.scale(st, st);
          c.fillText("π", 0, 0);
          c.restore();
        }
      } else {
        c.fillStyle = P.SALMON;
        for (const x of [-0.37, -0.19, 0.12, 0.3]) c.fillRect(x * 600, 198, 42, 126);
      }
      // arms: ∋ and ∈ stamp in
      if (armIn > 0) {
        c.fillStyle = INK;
        c.font = "700 250px MathSerif";
        const k = lerp(2.2, 1, armIn);
        c.save();
        c.translate(-300 - 78, -10);
        c.rotate(-r.armL + (1 - armIn) * -0.8);
        c.scale(k, k);
        c.fillText("∋", 0, 85);
        c.restore();
        c.save();
        c.translate(300 + 78, -10);
        c.rotate(r.armR + (1 - armIn) * 0.8);
        c.scale(k, k);
        c.fillText("∈", 0, 85);
        c.restore();
      }
      if (armIn < 1) {
        c.globalAlpha = 1 - armIn;
        c.fillStyle = P.SALMON;
        c.fillRect(-384, -48, 90, 84);
        c.fillRect(294, -48, 90, 84);
        c.globalAlpha = 1;
      }
      // antenna
      c.save();
      c.translate(0, -204);
      c.rotate(r.ant);
      c.fillStyle = lt > 0.5 ? INK : P.SALMON;
      c.fillRect(-15, -84, 30, 90);
      c.fillRect(-39, -162, 78, 78);
      if (lt > 0.5) {
        c.fillStyle = "#F4F2EC";
        c.font = "700 62px MathSans";
        c.fillText("∞", 0, -100);
      }
      c.restore();
      // body
      c.drawImage(tex, -300, -204, 600, 408);
      c.lineWidth = 6;
      c.strokeStyle = INK;
      c.strokeRect(-300, -204, 600, 408);
      // salmon formula label, stamped
      const lab = seg(lt, 1.35, 1.47);
      if (lab > 0) {
        const k = lerp(1.7, 1, E.p4out(lab));
        c.save();
        c.translate(0, 150);
        c.rotate(-0.035);
        c.scale(k, k);
        c.fillStyle = P.SALMON;
        c.fillRect(-170, -38, 340, 76);
        c.lineWidth = 5;
        c.strokeStyle = INK;
        c.strokeRect(-170, -38, 340, 76);
        c.fillStyle = "#FFFFFF";
        c.textAlign = "left";
        c.font = "italic 500 54px 'EB Garamond'";
        c.fillText("e", -128, 17);
        c.font = "italic 500 32px 'EB Garamond'";
        c.fillText("iπ", -100, -8);
        c.font = "500 50px 'EB Garamond'";
        c.fillText("+ 1 = 0", -56, 17);
        c.restore();
      }
      c.restore();
      drawEyes(c, r, lw, { fill: "#FFFFFF", stroke: INK, lw: 5 });
      // the heart sits above the label
      c.save();
      c.translate(0, -0.06);
      drawHeart(c, r, lw, 0.22);
      c.restore();
    });
  }

  function drawMath(ctx, g, r, lt, cam) {
    ctx.save();
    camApply(ctx, cam);
    ctx.drawImage(paper, -80, -80);
    // axes + number line Pip stands on
    ctx.fillStyle = INK;
    const fy = PY + 0.54 * U + 2;
    ctx.fillRect(-100, fy, W + 200, 5);
    ctx.font = "500 40px 'EB Garamond'";
    ctx.textAlign = "center";
    for (let k = -4; k <= 4; k++) {
      const x = 540 + k * 120;
      ctx.fillRect(x - 2, fy - 14, 4, 32);
      ctx.fillText(String(k).replace("-", "−"), x, fy + 62);
    }
    // sine wave drawing itself, then drifting
    const rev = E.expoOut(seg(lt, 0.25, 1.4));
    if (rev > 0) {
      const ph = g * 1.4;
      ctx.beginPath();
      const x1 = lerp(0, W + 40, rev);
      for (let x = -20; x <= x1; x += 6) {
        const y = 430 - 95 * Math.sin(x / 92 + ph);
        x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.lineWidth = 10;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.strokeStyle = INK;
      ctx.stroke();
      ctx.beginPath();
      for (let x = -20; x <= x1; x += 6) {
        const y = 430 - 60 * Math.cos(x / 61 - ph * 0.7);
        x === -20 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.setLineDash([14, 14]);
      ctx.lineWidth = 4;
      ctx.strokeStyle = "#7D786C";
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = INK;
      ctx.fillRect(-20, 428, W + 40, 3);
    }
    // wireframe icosahedron and a compass rose
    icosa(ctx, 880, 220, 150, g * 0.8, 0.45 + g * 0.2);
    ctx.lineWidth = 3;
    ctx.strokeStyle = INK;
    ctx.beginPath();
    ctx.arc(150, 200, 96, 0, Math.PI * 2);
    ctx.moveTo(30, 200);
    ctx.lineTo(270, 200);
    ctx.moveTo(150, 80);
    ctx.lineTo(150, 320);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(150, 200);
    ctx.lineTo(150 + 96 * Math.cos(g * 1.7), 200 + 96 * Math.sin(g * 1.7));
    ctx.lineWidth = 5;
    ctx.stroke();
    ctx.drawImage(solids, 0, 0);
    // formulas written in, left to right
    ctx.font = "italic 500 50px 'EB Garamond'";
    ctx.textAlign = "left";
    ctx.fillStyle = "#6F6A5E";
    for (const f of formulas) {
      const u = E.p2out(seg(lt, f.t, f.t + 0.55));
      if (u <= 0) continue;
      const w = ctx.measureText(f.s).width;
      ctx.save();
      ctx.beginPath();
      ctx.rect(f.x - 4, f.y - 60, (w + 8) * u, 90);
      ctx.clip();
      ctx.fillText(f.s, f.x, f.y);
      ctx.restore();
    }
    contactShadow(ctx, r, 0.25, "60,50,30");
    pipMath(ctx, r, lt, g);
    // compass draws a circle around Pip, then grows teeth (handed to the composer)
    const gs = gearState(lt);
    if (gs.draw > 0 && gs.open < 1) {
      const a0 = -Math.PI / 2, a1 = a0 + Math.PI * 2 * gs.draw;
      ctx.lineCap = "round";
      ctx.strokeStyle = INK;
      ctx.lineWidth = 9;
      if (gs.teeth > 0) {
        P.gearPath(ctx, gs.cx, gs.cy, gs.R + gs.depth * 0.5, 28, gs.depth, gs.ang);
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.arc(gs.cx, gs.cy, gs.R, a0, a1);
        ctx.stroke();
      }
      if (gs.draw < 1 || gs.teeth < 0.2) {
        // the compass itself
        const tip = { x: gs.cx + gs.R * Math.cos(a1), y: gs.cy + gs.R * Math.sin(a1) };
        const mid = { x: (tip.x + gs.cx) / 2, y: (tip.y + gs.cy) / 2 };
        const nx = -(tip.y - gs.cy) / gs.R, ny = (tip.x - gs.cx) / gs.R;
        const hinge = { x: mid.x - nx * 170 * 0, y: mid.y - 300 };
        const fade = 1 - seg(lt, 3.5, 3.62);
        ctx.globalAlpha = fade;
        ctx.lineWidth = 16;
        ctx.strokeStyle = "#3B3E44";
        ctx.beginPath();
        ctx.moveTo(gs.cx, gs.cy);
        ctx.lineTo(hinge.x, hinge.y);
        ctx.lineTo(tip.x, tip.y);
        ctx.stroke();
        ctx.lineWidth = 6;
        ctx.strokeStyle = "#AEB3BA";
        ctx.beginPath();
        ctx.moveTo(gs.cx, gs.cy);
        ctx.lineTo(hinge.x, hinge.y);
        ctx.lineTo(tip.x, tip.y);
        ctx.stroke();
        ctx.fillStyle = "#2A2C30";
        ctx.beginPath();
        ctx.arc(hinge.x, hinge.y, 22, 0, 7);
        ctx.fill();
        ctx.fillStyle = "#C9CDD3";
        ctx.fillRect(hinge.x - 8, hinge.y - 70, 16, 52);
        ctx.fillStyle = INK;
        ctx.beginPath();
        ctx.arc(tip.x, tip.y, 9, 0, 7);
        ctx.fill();
        ctx.globalAlpha = 1;
      }
    }
    ctx.restore();
  }

  P.worlds.math = { init: buildMath, draw: drawMath, gearState };
})();
