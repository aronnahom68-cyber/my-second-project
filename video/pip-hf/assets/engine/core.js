/* Pip v2 engine — core: math, easing, canvases, the Pip rig and shared drawing.
   Every frame is a pure function of time t (seconds). No clocks, no unseeded randomness. */
(function () {
  const W = 1080, H = 1920, FPS = 30;
  const PX = 540, PY = 1010, U = 600; // Pip's home position and size
  const GOLD = "#FFC428", SALMON = "#D97757";

  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const hash = (n) => rng((n * 2654435761) >>> 0)();
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const seg = (t, a, b) => clamp((t - a) / (b - a));
  const E = {
    lin: (x) => x,
    expoOut: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
    p4out: (x) => 1 - Math.pow(1 - x, 4),
    p3out: (x) => 1 - Math.pow(1 - x, 3),
    p2out: (x) => 1 - (1 - x) * (1 - x),
    p3in: (x) => x * x * x,
    p2in: (x) => x * x,
    p2io: (x) => (x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2),
    p3io: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    sine: (x) => 0.5 - 0.5 * Math.cos(Math.PI * x),
  };
  // closed-form damped spring from 0 to 1 (zeta = damping ratio, f = Hz). Pure function of time.
  function spring(t, zeta = 0.5, f = 3) {
    if (t <= 0) return 0;
    const w = 2 * Math.PI * f;
    if (zeta >= 1) return 1 - Math.exp(-w * t) * (1 + w * t);
    const wd = w * Math.sqrt(1 - zeta * zeta);
    return 1 - Math.exp(-zeta * w * t) * (Math.cos(wd * t) + ((zeta * w) / wd) * Math.sin(wd * t));
  }
  // a decaying oscillation that starts at 1 (for impacts / squash recovery)
  const ring = (t, zeta = 0.4, f = 4) => (t < 0 ? 0 : 1 - spring(t, zeta, f));

  function canvas(w, h) {
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    return c;
  }
  function ctx2d(c) {
    return c.getContext("2d", { willReadFrequently: false });
  }

  // smooth value noise for boiling lines and wobble
  function vnoise(x, seed = 0) {
    const i = Math.floor(x), f = x - i;
    const a = hash(i * 7 + seed * 131), b = hash((i + 1) * 7 + seed * 131);
    const s = f * f * (3 - 2 * f);
    return a + (b - a) * s;
  }

  /* ---------------- Pip rig ----------------
     Unit space: body is x[-0.5,0.5] y[-0.34,0.34]; feet line at y=0.54; antenna to y=-0.61. */
  const BODY = { x: -0.5, y: -0.34, w: 1, h: 0.68 };
  const HEART = { x: 0, y: 0.14 };
  const EYES = [
    { x: -0.235, w: 0.065 },
    { x: 0.165, w: 0.065 },
  ];
  const EYE_Y = -0.215, EYE_H = 0.2;

  function rig(over) {
    return Object.assign(
      { x: PX, y: PY, dy: 0, U: U, sx: 1, sy: 1, rot: 0, blink: 0, heart: 1, armL: 0, armR: 0, legs: 0, ant: 0, lean: 0 },
      over || {}
    );
  }

  // blink amount (0 open, 1 closed) from a list of blink start times
  function blinkAt(t, times) {
    let b = 0;
    for (const s of times) {
      const u = t - s;
      if (u >= 0 && u < 0.16) b = Math.max(b, u < 0.06 ? u / 0.06 : 1 - (u - 0.06) / 0.1);
    }
    return clamp(b);
  }

  function heartPath(ctx, cx, cy, r) {
    ctx.beginPath();
    ctx.moveTo(cx, cy + r * 1.05);
    ctx.bezierCurveTo(cx - r * 0.35, cy + r * 0.72, cx - r * 1.25, cy + r * 0.18, cx - r * 1.2, cy - r * 0.38);
    ctx.bezierCurveTo(cx - r * 1.15, cy - r * 1.02, cx - r * 0.3, cy - r * 1.12, cx, cy - r * 0.52);
    ctx.bezierCurveTo(cx + r * 0.3, cy - r * 1.12, cx + r * 1.15, cy - r * 1.02, cx + r * 1.2, cy - r * 0.38);
    ctx.bezierCurveTo(cx + r * 1.25, cy + r * 0.18, cx + r * 0.35, cy + r * 0.72, cx, cy + r * 1.05);
    ctx.closePath();
  }

  // draws the gold core in unit space (lw = one screen pixel in units)
  function drawHeart(ctx, r, lw, spill = 0.28) {
    const s = 0.058 * r.heart;
    const { x, y } = HEART;
    if (spill > 0) {
      const g = ctx.createRadialGradient(x, y, s * 0.4, x, y, s * 3.2);
      g.addColorStop(0, "rgba(255,196,40," + spill + ")");
      g.addColorStop(1, "rgba(255,196,40,0)");
      ctx.fillStyle = g;
      ctx.fillRect(x - s * 3.4, y - s * 3.4, s * 6.8, s * 6.8);
    }
    heartPath(ctx, x, y, s);
    ctx.fillStyle = GOLD;
    ctx.fill();
    ctx.lineWidth = 4 * lw;
    ctx.strokeStyle = "#7A4300";
    ctx.stroke();
    // inner bevel: lighter top-left lobe, deeper bottom
    ctx.save();
    heartPath(ctx, x, y, s);
    ctx.clip();
    const g2 = ctx.createLinearGradient(x - s, y - s, x + s, y + s);
    g2.addColorStop(0, "rgba(255,246,200,0.85)");
    g2.addColorStop(0.45, "rgba(255,210,80,0)");
    g2.addColorStop(1, "rgba(160,80,0,0.45)");
    ctx.fillStyle = g2;
    ctx.fillRect(x - s * 1.4, y - s * 1.4, s * 2.8, s * 2.8);
    ctx.restore();
  }

  function drawEyes(ctx, r, lw, style) {
    const shut = r.blink;
    for (const e of EYES) {
      const h = EYE_H * (1 - 0.9 * shut);
      const y = EYE_Y + (EYE_H - h) / 2;
      ctx.fillStyle = style.fill;
      ctx.fillRect(e.x, y, e.w, h);
      if (style.stroke) {
        ctx.lineWidth = style.lw * lw;
        ctx.strokeStyle = style.stroke;
        ctx.strokeRect(e.x, y, e.w, h);
      }
    }
  }

  // Applies the rig transform (squash about the feet line) and calls draw(ctx, lw) in unit space.
  function withRig(ctx, r, draw) {
    ctx.save();
    ctx.translate(r.x, r.y + r.dy);
    ctx.rotate(r.rot);
    const s = r.U;
    ctx.translate(0, 0.54 * s);
    ctx.scale(s * r.sx, s * r.sy);
    ctx.translate(0, -0.54);
    draw(ctx, 1 / s);
    ctx.restore();
  }

  // unit point -> screen point (ignores squash; good enough for emitters)
  function toScreen(r, ux, uy) {
    const s = r.U;
    const c = Math.cos(r.rot), sn = Math.sin(r.rot);
    const lx = ux * s * r.sx, ly = (uy - 0.54) * s * r.sy + 0.54 * s;
    return { x: r.x + lx * c - ly * sn, y: r.y + r.dy + lx * sn + ly * c };
  }

  function gearPath(ctx, cx, cy, R, teeth, depth, ang) {
    const n = teeth * 4;
    ctx.beginPath();
    for (let i = 0; i <= n; i++) {
      const a = ang + (i / n) * Math.PI * 2;
      const k = i % 4;
      const rr = k === 1 || k === 2 ? R : R - depth;
      const x = cx + rr * Math.cos(a), y = cy + rr * Math.sin(a);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.closePath();
  }

  // film grain / paper fibre texture (pre-rendered)
  function noiseCanvas(w, h, seed, alpha, scale = 1) {
    const c = canvas(w, h), g = ctx2d(c);
    const img = g.createImageData(w, h), d = img.data, R = rng(seed);
    for (let i = 0; i < d.length; i += 4) {
      const v = R() * 255;
      d[i] = d[i + 1] = d[i + 2] = v;
      d[i + 3] = alpha * 255;
    }
    g.putImageData(img, 0, 0);
    if (scale !== 1) {
      const c2 = canvas(w * scale, h * scale), g2 = ctx2d(c2);
      g2.imageSmoothingEnabled = true;
      g2.drawImage(c, 0, 0, w * scale, h * scale);
      return c2;
    }
    return c;
  }

  window.PIP = {
    W, H, FPS, PX, PY, U, GOLD, SALMON, BODY, HEART, EYES, EYE_Y, EYE_H,
    rng, hash, clamp, lerp, seg, E, spring, ring, canvas, ctx2d, vnoise,
    rig, blinkAt, heartPath, drawHeart, drawEyes, withRig, toScreen, gearPath, noiseCanvas,
    worlds: {},
  };
})();
