/* World: ART (oil paint, swirling night sky). Everything is a brush stroke. */
(function () {
  const P = window.PIP;
  const { W, H, PX, PY, U, rng, hash, clamp, lerp, seg, E, canvas, ctx2d, withRig, drawHeart, drawEyes, vnoise } = P;

  const VORT = [
    { x: 610, y: 520, r: 300, s: 2.8 },
    { x: 260, y: 780, r: 210, s: -2.2 },
    { x: 900, y: 860, r: 170, s: 1.8 },
    { x: 330, y: 330, r: 150, s: -1.4 },
  ];
  const STARS = [
    { x: 140, y: 230, R: 30 },
    { x: 430, y: 150, R: 22 },
    { x: 790, y: 380, R: 26 },
    { x: 990, y: 640, R: 20 },
    { x: 90, y: 560, R: 18 },
    { x: 470, y: 760, R: 16 },
  ];
  const MOON = { x: 920, y: 190, R: 74 };
  const SKY = ["#132A6B", "#1C3E91", "#2A56B0", "#3F70C4", "#6894D4", "#9DBDE6", "#D6E4F0", "#F2E49A"];
  const HILL = ["#0F2346", "#183363", "#24467A", "#2E5A3A", "#1D3A2A", "#3B6E8C"];
  const hillY = (x) => 1340 + Math.pow((x - 540) / 540, 2) * 140 - 22 * Math.sin(x / 70 + 1.3) * clamp(Math.abs(x - 540) / 300);

  function field(x, y) {
    let vx = Math.cos(0.1 + 0.35 * Math.sin(y / 150 + x / 320)), vy = Math.sin(0.1 + 0.35 * Math.sin(y / 150 + x / 320)) * 0.6;
    for (const v of VORT) {
      const dx = x - v.x, dy = y - v.y, d2 = dx * dx + dy * dy, d = Math.sqrt(d2) + 1;
      const k = v.s * Math.exp(-d2 / (2 * v.r * v.r));
      vx += (-dy / d) * k;
      vy += (dx / d) * k;
    }
    for (const s of STARS) {
      const dx = x - s.x, dy = y - s.y, d2 = dx * dx + dy * dy, d = Math.sqrt(d2) + 1;
      const k = 1.6 * Math.exp(-d2 / (2 * (s.R * 3) ** 2));
      vx += (-dy / d) * k;
      vy += (dx / d) * k;
    }
    return Math.atan2(vy, vx);
  }

  function skyColor(x, y, R) {
    let best = 9;
    for (const v of VORT) best = Math.min(best, Math.abs(Math.hypot(x - v.x, y - v.y) / v.r - 0.8));
    if (best < 0.12 && R() < 0.55) return R() < 0.5 ? 6 : 5;
    if (y < 300 && R() < 0.15) return 4;
    return Math.floor(R() * 5);
  }

  let under, strokes, cypress, village, bodySwirl;

  function stroke(g, x, y, len, w, col, fld, step = 5) {
    g.strokeStyle = col;
    g.lineWidth = w;
    g.beginPath();
    g.moveTo(x, y);
    for (let i = 0; i < len / step; i++) {
      const a = fld(x, y);
      x += Math.cos(a) * step;
      y += Math.sin(a) * step;
      g.lineTo(x, y);
    }
    g.stroke();
  }

  function build() {
    const R = rng(101);
    // underpainting: dense static strokes
    under = canvas(W + 160, H + 160);
    const g = ctx2d(under);
    g.translate(80, 80);
    g.fillStyle = "#1A3680";
    g.fillRect(-80, -80, W + 160, H + 160);
    g.lineCap = "round";
    for (let i = 0; i < 26000; i++) {
      const x = -60 + R() * (W + 120), y = -60 + R() * (H + 120);
      if (y < hillY(x)) stroke(g, x, y, 14 + R() * 18, 4 + R() * 5, SKY[skyColor(x, y, R)], field);
      else stroke(g, x, y, 12 + R() * 16, 4 + R() * 5, HILL[Math.floor(R() * HILL.length)], (xx, yy) => 0.15 * Math.sin(xx / 60) + (yy > 1600 ? 0.4 : -0.05));
    }
    // hill ridge line in dark paint
    g.lineWidth = 10;
    g.strokeStyle = "#0B1730";
    g.beginPath();
    for (let x = -60; x <= W + 60; x += 8) x === -60 ? g.moveTo(x, hillY(x)) : g.lineTo(x, hillY(x));
    g.stroke();

    // moving strokes: streamlines precomputed, batched by colour and width bucket
    strokes = [];
    const NS = 9000, NP = 18;
    for (let i = 0; i < NS; i++) {
      let x = -40 + R() * (W + 80), y = -40 + R() * 1320;
      if (y > hillY(x) - 10) continue;
      const pts = new Float32Array(NP * 2);
      for (let k = 0; k < NP; k++) {
        pts[k * 2] = x;
        pts[k * 2 + 1] = y;
        const a = field(x, y);
        x += Math.cos(a) * 7;
        y += Math.sin(a) * 7;
      }
      strokes.push({ pts, ph: R(), c: skyColor(pts[0], pts[1], R), w: R() < 0.5 ? 0 : 1, sp: 0.8 + R() * 0.6 });
    }

    // cypress: dark flame of vertical strokes
    cypress = canvas(320, 1600);
    const cg = ctx2d(cypress);
    cg.lineCap = "round";
    const half = (y) => 18 + 115 * Math.pow(clamp(y / 1400), 0.75) * (1 - 0.15 * Math.sin(y / 90));
    for (let i = 0; i < 2600; i++) {
      const y = R() * 1600, hw = half(y), x = 160 + (R() * 2 - 1) * hw;
      cg.strokeStyle = ["#0F1F12", "#1E3A22", "#2D5530", "#173018", "#3A6B3A"][Math.floor(R() * 5)];
      cg.lineWidth = 5 + R() * 6;
      cg.beginPath();
      cg.moveTo(x, y);
      cg.bezierCurveTo(x + (R() - 0.5) * 30, y - 20, x + (R() - 0.5) * 40, y - 40, x + (R() - 0.5) * 20, y - 30 - R() * 40);
      cg.stroke();
    }

    // village in the valley
    village = canvas(W, 600);
    const vg = ctx2d(village);
    vg.lineCap = "round";
    for (let i = 0; i < 22; i++) {
      const hx = 20 + i * 50 + (R() - 0.5) * 20, hy = 180 + R() * 220 + (Math.abs(hx - 540) < 260 ? 90 : 0);
      const hw = 40 + R() * 30, hh = 34 + R() * 26;
      for (let k = 0; k < 40; k++) {
        vg.strokeStyle = ["#3D5D9C", "#5577B5", "#2D4A86", "#6B85B8"][Math.floor(R() * 4)];
        vg.lineWidth = 5;
        const y = hy + R() * hh;
        vg.beginPath();
        vg.moveTo(hx, y);
        vg.lineTo(hx + hw, y + (R() - 0.5) * 4);
        vg.stroke();
      }
      vg.fillStyle = "#14224A";
      vg.beginPath();
      vg.moveTo(hx - 6, hy);
      vg.lineTo(hx + hw / 2, hy - 22 - R() * 12);
      vg.lineTo(hx + hw + 6, hy);
      vg.closePath();
      vg.fill();
      if (R() < 0.7) {
        vg.fillStyle = "#F6D35C";
        vg.fillRect(hx + 8 + R() * (hw - 20), hy + 10, 10, 12);
      }
      vg.strokeStyle = "#0E1838";
      vg.lineWidth = 3;
      vg.strokeRect(hx, hy, hw, hh);
    }
    // spire
    vg.fillStyle = "#16244E";
    vg.beginPath();
    vg.moveTo(760, 330);
    vg.lineTo(778, 120);
    vg.lineTo(796, 330);
    vg.fill();

    // Pip's painted body: a swirl around the core, rotated per frame
    bodySwirl = canvas(1600, 1600);
    const bg = ctx2d(bodySwirl);
    bg.fillStyle = "#12296A";
    bg.fillRect(0, 0, 1600, 1600);
    bg.lineCap = "round";
    const bf = (x, y) => {
      const dx = x - 800, dy = y - 800, d = Math.hypot(dx, dy) + 1;
      return Math.atan2(dx / d, -dy / d) + 0.35 + 0.25 * Math.sin(d / 60);
    };
    for (let i = 0; i < 16000; i++) {
      const x = R() * 1600, y = R() * 1600, d = Math.hypot(x - 800, y - 800);
      let col;
      if (d < 210) col = ["#E8742A", "#F2A23A", "#F6C945", "#C9551E", "#FBE7A1"][Math.floor(R() * 5)];
      else if (d < 250 && R() < 0.6) col = "#F6C945";
      else col = R() < 0.82 ? ["#0F2260", "#173584", "#1F4396", "#2A56B0"][Math.floor(R() * 4)] : SKY[4 + Math.floor(R() * 3)];
      stroke(bg, x, y, 20 + R() * 26, 7 + R() * 7, col, bf, 6);
    }
  }

  function drawStrokes(ctx, g) {
    const buckets = new Map();
    for (const s of strokes) {
      const key = s.c * 2 + s.w;
      let b = buckets.get(key);
      if (!b) buckets.set(key, (b = []));
      b.push(s);
    }
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (const [key, list] of buckets) {
      ctx.strokeStyle = SKY[key >> 1];
      ctx.lineWidth = key & 1 ? 8 : 5;
      ctx.beginPath();
      for (const s of list) {
        const pos = ((s.ph + g * 0.09 * s.sp) % 1) * 13;
        const i0 = Math.floor(pos), f = pos - i0, p = s.pts;
        for (let j = 0; j < 4; j++) {
          const a = (i0 + j) * 2, b2 = (i0 + j + 1) * 2;
          const x = p[a] + (p[b2] - p[a]) * f, y = p[a + 1] + (p[b2 + 1] - p[a + 1]) * f;
          j ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
        }
      }
      ctx.stroke();
    }
  }

  function halo(ctx, x, y, R, g, warm) {
    ctx.lineCap = "round";
    for (let i = 0; i < 9; i++) {
      const rr = R * 1.25 + i * 8.5;
      const n = Math.max(10, Math.floor(rr / 9));
      const rot = g * (0.5 + i * 0.07) * (i % 2 ? 1 : -1);
      ctx.strokeStyle = i < 3 ? (warm ? "#F9DD63" : "#F6E58A") : i < 6 ? "#FBF1C2" : "rgba(190,214,236,0.85)";
      ctx.lineWidth = 6;
      ctx.beginPath();
      for (let k = 0; k < n; k++) {
        const a = rot + (k / n) * Math.PI * 2;
        ctx.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
        ctx.arc(x, y, rr, a, a + ((Math.PI * 2) / n) * 0.55);
      }
      ctx.stroke();
    }
  }

  function boilRect(c, x, y, w, h, seed, amp) {
    const pts = [];
    const per = 2 * (w + h), n = Math.ceil(per / 30);
    for (let i = 0; i < n; i++) {
      const d = (i / n) * per;
      let px, py;
      if (d < w) (px = x + d), (py = y);
      else if (d < w + h) (px = x + w), (py = y + d - w);
      else if (d < 2 * w + h) (px = x + w - (d - w - h)), (py = y + h);
      else (px = x), (py = y + h - (d - 2 * w - h));
      pts.push([px + (hash(i * 13 + seed) - 0.5) * amp, py + (hash(i * 29 + seed) - 0.5) * amp]);
    }
    c.beginPath();
    pts.forEach((p, i) => (i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])));
    c.closePath();
  }

  function pipArt(ctx, r, lt, g) {
    const boil = Math.floor(g * 12);
    withRig(ctx, r, (c, lw) => {
      c.save();
      c.scale(lw, lw);
      c.lineCap = "round";
      // paintbrush legs, dabbing
      const tips = ["#E8742A", "#F6C945", "#F4F2EC", "#3F70C4"];
      [-201, -93, 93, 201].forEach((x, i) => {
        c.save();
        c.translate(x, 196);
        c.rotate(Math.sin(g * 5 + i * 1.7) * 0.07);
        const wg = c.createLinearGradient(-14, 0, 14, 0);
        wg.addColorStop(0, "#7A3F18");
        wg.addColorStop(0.5, "#D88A48");
        wg.addColorStop(1, "#6A3412");
        c.fillStyle = wg;
        c.fillRect(-13, 0, 26, 86);
        c.fillStyle = "#C9CED6";
        c.fillRect(-15, 84, 30, 22);
        c.fillStyle = "#6F757D";
        c.fillRect(-15, 92, 30, 3);
        c.fillStyle = tips[i];
        c.beginPath();
        c.moveTo(-15, 104);
        c.quadraticCurveTo(-16, 122, 0, 132);
        c.quadraticCurveTo(16, 122, 15, 104);
        c.fill();
        c.strokeStyle = "#0E1A3A";
        c.lineWidth = 3;
        c.strokeRect(-13, 0, 26, 84);
        c.restore();
      });
      // crescent-moon arms
      for (const side of [-1, 1]) {
        c.save();
        c.translate(side * 380, -8);
        c.rotate(side * (0.25 + 0.1 * Math.sin(g * 2 + side)) + (side < 0 ? -r.armL : r.armR));
        halo(c, 0, 0, 52, g * 1.3, true);
        c.beginPath();
        c.arc(0, 0, 64, 0, Math.PI * 2);
        c.arc(side * -30, -10, 56, 0, Math.PI * 2, true);
        c.fillStyle = "#F6C945";
        c.fill("evenodd");
        c.lineWidth = 4;
        c.strokeStyle = "#B57A12";
        c.stroke();
        c.restore();
      }
      // antenna
      c.save();
      c.translate(0, -204);
      c.rotate(r.ant);
      c.fillStyle = "#1C3E91";
      c.fillRect(-15, -86, 30, 90);
      c.fillStyle = "#2A56B0";
      c.fillRect(-42, -168, 84, 84);
      halo(c, 0, -126, 14, g, false);
      c.fillStyle = "#F6D95C";
      c.beginPath();
      c.arc(0, -126, 16, 0, 7);
      c.fill();
      c.strokeStyle = "#0E1A3A";
      c.lineWidth = 5;
      boilRect(c, -42, -168, 84, 84, boil * 3 + 1, 5);
      c.stroke();
      c.restore();
      // body: rotating painted swirl, clipped
      c.save();
      c.beginPath();
      c.rect(-300, -204, 600, 408);
      c.clip();
      c.translate(0, 48);
      c.rotate(-g * 0.45);
      c.drawImage(bodySwirl, -400, -400, 800, 800);
      c.restore();
      c.strokeStyle = "#0E1A3A";
      c.lineWidth = 8;
      boilRect(c, -300, -204, 600, 408, boil * 7, 6);
      c.stroke();
      c.strokeStyle = "rgba(157,189,230,0.6)";
      c.lineWidth = 2.5;
      boilRect(c, -292, -196, 584, 392, boil * 11, 5);
      c.stroke();
      c.restore();
      drawEyes(c, r, lw, { fill: "#F4F2EC", stroke: "#0E1A3A", lw: 6 });
      c.save();
      c.translate(0, -0.06);
      drawHeart(c, r, lw, 0.25);
      c.restore();
    });
  }

  // the sky breathes with the kick: a fast-attack pulse on every beat (0.5 s grid), chased star to star
  function kickAt(g) {
    const u = g - Math.floor(g * 2) / 2;
    return (1 - Math.exp(-u * 45)) * Math.exp(-u * 6);
  }

  function draw(ctx, g, r, lt, cam) {
    ctx.save();
    P.camApply(ctx, cam);
    ctx.drawImage(under, -80, -80);
    drawStrokes(ctx, g);
    // moon + stars ring and turn
    halo(ctx, MOON.x, MOON.y, MOON.R, g * 0.6, true);
    ctx.beginPath();
    ctx.arc(MOON.x, MOON.y, MOON.R, 0, Math.PI * 2);
    ctx.arc(MOON.x + 34, MOON.y - 18, MOON.R * 0.86, 0, Math.PI * 2, true);
    ctx.fillStyle = "#F2B33D";
    ctx.fill("evenodd");
    STARS.forEach((s, i) => {
      const k = g > 10.9 ? kickAt(g - i * 0.045) : 0; // only once the kick is in the music
      const R = s.R * (1 + 0.55 * k);
      halo(ctx, s.x, s.y, R, g + s.x * 0.01 + 0.35 * k, false);
      ctx.fillStyle = "#F6D95C";
      ctx.beginPath();
      ctx.arc(s.x, s.y, R, 0, 7);
      ctx.fill();
      ctx.fillStyle = "#FFF7D1";
      ctx.beginPath();
      ctx.arc(s.x - R * 0.2, s.y - R * 0.2, R * (0.45 + 0.25 * k), 0, 7);
      ctx.fill();
    });
    // village + windows flicker
    ctx.drawImage(village, 0, 1330);
    // cypress sways
    ctx.save();
    ctx.translate(120, 1920);
    ctx.transform(1, 0, Math.sin(g * 1.1) * 0.035, 1, 0, 0);
    ctx.drawImage(cypress, -160, -1600);
    ctx.restore();
    // shadow of Pip on the hill (painted, not airbrushed)
    ctx.fillStyle = "rgba(8,16,40,0.45)";
    ctx.beginPath();
    ctx.ellipse(r.x, PY + 0.555 * U, r.U * 0.48, 22, 0, 0, Math.PI * 2);
    ctx.fill();
    pipArt(ctx, r, lt, g);
    ctx.restore();
  }

  P.worlds.art = { init: build, draw };
})();
