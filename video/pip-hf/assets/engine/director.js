/* Director: what is on screen at time t. Returns the 2D frames and the post/transition parameters for the GL pass. */
(function () {
  const P = window.PIP;
  const { W, H, PX, PY, U, rng, hash, clamp, lerp, seg, E, spring, ring, canvas, ctx2d, rig, blinkAt, toScreen } = P;

  // ---- timeline (seconds) ----
  const T = {
    lock: [1.05, 1.2, 1.35, 1.5], rollStart: 0.35, crouch: 1.5, jump: 1.85, land: 2.35, paper: [1.92, 2.22],
    math: 2.0, mech: 6.0, art: 10.0, code: 14.0,
    iris: [5.72, 6.02], push: [9.0, 9.62], swirl: [9.5, 10.35], artZoom: [9.95, 10.95],
    ascii: [13.2, 14.15], crt: [16.55, 17.1], montage: 17.5, end: 19.5, reroll: [20.35, 21.2], total: 21.5,
  };
  const CUTS = (() => {
    const lens = [6, 6, 6, 6, 4, 4, 4, 4, 4, 4, 3, 3, 3, 3];
    const order = ["math", "mech", "art", "code"];
    let f = Math.round(T.montage * 30);
    return lens.map((n, i) => {
      const c = { w: order[i % 4], f0: f, f1: f + n };
      f += n;
      return c;
    });
  })();
  const HERO = { plain: 1, math: 2.9, mech: 2.6, art: 2.2, code: 2.8 };
  // a fully formed world that keeps living: lt creeps forward with t, never into a transition
  const heroLt = (w, t) => (w === "math" ? 2.2 + 0.03 * t : w === "mech" ? 1.6 + 0.12 * t : HERO[w]);
  const REEL = ["plain", "math", "mech", "art", "code"];
  const HEART_SCREEN = { x: PX, y: PY + 0.08 * U };

  // music grid: a gentle squash on each beat (120 BPM)
  function beatBob(t, a, from, to) {
    if (t < from || t > to) return 0;
    const b = Math.floor(t * 2) / 2;
    return a * ring(t - b, 0.45, 5.5);
  }

  // a fast-attack, quick-decay pulse on each beat (0.5 s grid) between from and to
  function beatKick(t, from, to) {
    if (t < from || t > to) return 0;
    const u = t - Math.floor(t * 2) / 2;
    return (1 - Math.exp(-u * 45)) * Math.exp(-u * 7);
  }

  /* ---------------- rigs per section ---------------- */
  function rigHook(t) {
    const r = rig();
    r.blink = blinkAt(t, [0.9]);
    // crouch (anticipation) after the lock, then the jump
    const cr = E.p2out(seg(t, T.crouch + 0.05, T.jump));
    r.sy = 1 - 0.13 * cr;
    r.sx = 1 + 0.09 * cr;
    r.armL = r.armR = -0.15 * cr;
    r.ant = 0.12 * cr;
    // impact settle at the final lock
    r.sy *= 1 - 0.05 * ring(t - T.lock[3], 0.4, 6);
    return r;
  }

  function rigJumpLand(r, t) {
    // jump from T.jump, land at T.land (shared by hook tail and math head)
    if (t >= T.jump && t < T.land) {
      const u = (t - T.jump) / (T.land - T.jump);
      r.dy = -4 * 330 * u * (1 - u);
      const st = 1 - E.p2out(seg(t, T.jump, T.jump + 0.22));
      r.sy = 1 + 0.14 * st;
      r.sx = 1 - 0.09 * st;
      r.armL = r.armR = 0.55 * Math.sin(Math.PI * u);
      r.ant = -0.3 * Math.sin(Math.PI * u) * 0.6;
    }
    if (t >= T.land) {
      const k = ring(t - T.land, 0.42, 3.4);
      r.sy = 1 - 0.17 * k;
      r.sx = 1 + 0.12 * k;
      r.ant = 0.25 * ring(t - T.land - 0.06, 0.32, 2.4);
      r.armL = 0.3 * ring(t - T.land - 0.08, 0.35, 2.8);
      r.armR = 0.3 * ring(t - T.land - 0.12, 0.35, 2.6);
    }
    return r;
  }

  function rigMath(t) {
    const r = rig();
    rigJumpLand(r, t);
    r.blink = blinkAt(t, [3.35, 5.05]);
    const b = beatBob(t, 0.035, 2.9, 5.6);
    r.sy *= 1 - b;
    r.sx *= 1 + b * 0.7;
    r.legs = Math.sin(t * Math.PI * 2) * 0.4 * seg(t, 2.8, 3.2);
    // the set-membership arms flick up on every beat while the collage re-deals
    const k = beatKick(t, 3.0, 5.0);
    r.armL += -0.42 * k;
    r.armR += -0.42 * k;
    return r;
  }

  function rigMech(t) {
    const r = rig();
    const lt = t - T.mech;
    // boing on the springs: the world's one big spring
    const k = ring(lt - 0.02, 0.22, 2.4);
    r.sy = 1 - 0.2 * k;
    r.sx = 1 + 0.1 * k;
    r.ant = lt > 0 ? 0.3 * Math.sin(lt * 13.8) * Math.exp(-lt * 3) : 0;
    r.armL = 0.28 * Math.sin(lt * 7) * seg(lt, 0.8, 1.2) * (1 - seg(lt, 2.8, 3.1));
    r.armR = 0.28 * Math.sin(lt * 7 + 1.2) * seg(lt, 0.8, 1.2) * (1 - seg(lt, 2.8, 3.1));
    r.blink = blinkAt(t, [7.6, 8.9]);
    const b = beatBob(t, 0.05, 6.9, 9.0);
    r.sy *= 1 - b;
    r.sx *= 1 + b * 0.6;
    return r;
  }

  function rigArt(t) {
    const r = rig();
    r.blink = blinkAt(t, [11.7, 13.05]);
    r.armL = 0.12 * Math.sin(t * 2.1);
    r.armR = 0.12 * Math.sin(t * 2.1 + 1.1);
    // a slow sway that leans into each beat
    r.rot = 0.05 * Math.cos(2 * Math.PI * t) * seg(t, 10.6, 11.0);
    r.ant = 0.06 * Math.sin(t * 2.7 - 0.6);
    const b = beatBob(t, 0.03, 10.9, 13.1);
    r.sy *= 1 - b;
    r.sx *= 1 + b * 0.6;
    return r;
  }

  function rigCode(t) {
    const r = rig();
    // dance on the beat: hop, land, alternate arm tilt
    if (t > 14.45 && t < 16.55) {
      const b = Math.floor(t * 2) / 2, u = t - b;
      r.dy = -34 * Math.sin(Math.PI * clamp(u / 0.3));
      const k = ring(u - 0.3, 0.4, 6);
      r.sy = 1 - 0.08 * k + (u < 0.3 ? 0.04 * Math.sin(Math.PI * u / 0.3) : 0);
      r.sx = 1 + 0.06 * k;
      const side = Math.round(b * 2) % 2 ? 1 : -1;
      r.armL = 0.22 * side;
      r.armR = -0.22 * side;
      r.rot = 0.025 * side * Math.sin(Math.PI * clamp(u / 0.5));
      r.ant = -0.15 * side;
    }
    r.blink = blinkAt(t, [15.2]);
    return r;
  }

  function rigPlainEnd(t) {
    const r = rig();
    // heart beats twice, the body answers
    const h1 = ring(t - T.end - 0.02, 0.35, 3.5), h2 = ring(t - T.end - 0.4, 0.35, 3.5);
    r.heart = 1 + 0.8 * Math.max(h1, 0) + 0.6 * Math.max(h2, 0);
    r.sy = 1 - 0.06 * Math.max(0, h1) - 0.04 * Math.max(0, h2);
    r.sx = 1 + 0.05 * Math.max(0, h1);
    r.blink = blinkAt(t, [20.25]);
    return r;
  }

  function heroRig(w, t) {
    const r = rig();
    r.blink = blinkAt(t, [18.3, 19.1]);
    return r;
  }

  /* ---------------- canvases ---------------- */
  const cv = {};
  function getC(name) {
    if (!cv[name]) cv[name] = canvas(W, H);
    return cv[name];
  }
  function drawWorld(target, w, g, r, lt, cam) {
    const c = ctx2d(target);
    c.setTransform(1, 0, 0, 1, 0, 0);
    P.worlds[w].draw(c, g, r, lt, cam);
    return target;
  }

  // slot-machine strips: R[i] is the reel position (in panels) of strip i
  function drawStrips(t, R, out) {
    const c = ctx2d(out);
    c.setTransform(1, 0, 0, 1, 0, 0);
    const need = new Set();
    const vis = R.map((x) => {
      const k = Math.floor(x), f = x - k;
      return { a: REEL[((k % 5) + 5) % 5], b: REEL[(((k + 1) % 5) + 5) % 5], f };
    });
    vis.forEach((v) => {
      need.add(v.a);
      if (v.f > 0.001) need.add(v.b);
    });
    const panels = {};
    for (const w of need) {
      const r = w === "plain" ? (t > 19 ? rigPlainEnd(t) : rigHook(t)) : heroRig(w, t);
      panels[w] = drawWorld(getC("reel_" + w), w, t, r, heroLt(w, t), null);
    }
    const sw = W / 4;
    R.forEach((x, i) => {
      const v = vis[i];
      // the blur itself happens in the GL pass (mode 4), sampled along the reel
      c.save();
      c.beginPath();
      c.rect(i * sw, 0, sw, H);
      c.clip();
      {
        const y = -v.f * H;
        c.drawImage(panels[v.a], i * sw, 0, sw, H, i * sw, y, sw, H);
        c.drawImage(panels[v.f > 0.001 ? v.b : v.a], i * sw, 0, sw, H, i * sw, y + H, sw, H);
      }
      c.globalAlpha = 1;
      c.restore();
      // separators: fade out once the last reel locks, fade in as the re-roll starts
      const sepA = t < T.reroll[0] ? 1 - seg(t, T.lock[3], T.lock[3] + 0.25) : seg(t, T.reroll[0], T.reroll[0] + 0.12);
      if (i > 0 && sepA > 0) {
        c.globalAlpha = sepA;
        c.fillStyle = "#0D0D0D";
        c.fillRect(i * sw - 3, 0, 6, H);
        c.globalAlpha = 1;
      }
    });
    return out;
  }

  function stripR(t, i) {
    const top = 11 + i;
    if (t < T.reroll[0] - 1) {
      // hook: hold, then roll down to plain with a bounce
      if (t <= T.rollStart) return top;
      const L = T.lock[i];
      if (t < L) return top * (1 - E.p3io(seg(t, T.rollStart, L)));
      // bounce on the lock, tapered to exactly 0 by L + 0.3 so the hand-off to the full frame cannot pop
      return -0.08 * ring(t - L, 0.3, 5.5) * clamp(1 - (t - L) / 0.3);
    }
    // end: roll back up into the hook's first frame
    const s0 = T.reroll[0] + i * 0.09;
    return top * E.p3io(seg(t, s0, T.reroll[1]));
  }

  /* ---------------- the frame ---------------- */
  const post0 = () => ({ mode: 0, p: 0, ctr: [HEART_SCREEN.x, HEART_SCREEN.y], chroma: 0, shake: [0, 0], punch: 1, flash: 0, bloom: 0, scan: 0, ripple: [-1, PX, PY], dot: 0 });

  function shakeAt(t, t0, amp, seed) {
    const u = t - t0;
    if (u < 0 || u > 0.4) return [0, 0];
    const k = amp * Math.exp(-u * 11);
    return [(hash(Math.floor(t * 30) + seed) - 0.5) * 2 * k, (hash(Math.floor(t * 30) * 3 + seed) - 0.5) * 2 * k];
  }
  const addShake = (a, b) => [a[0] + b[0], a[1] + b[1]];

  function frame(t) {
    const out = { A: null, B: null, post: post0() };
    const po = out.post;
    const A = getC("A"), B = getC("B");

    if (t < T.paper[0] || t >= T.reroll[0]) {
      if (t >= T.end && t < T.reroll[0]) return endFrame(t, out);
      // HOOK strips (and the loop back into them)
      let R;
      if (t >= T.reroll[0]) R = [0, 1, 2, 3].map((i) => stripR(t, i));
      else R = [0, 1, 2, 3].map((i) => stripR(t, i));
      const allLocked = t < T.reroll[0] && t > T.lock[3] + 0.3;
      if (allLocked) drawWorld(A, "plain", t, rigHook(t), 1, null);
      else drawStrips(t, R, A);
      out.A = A;
      if (!allLocked) {
        // 180-degree shutter: blur = half the distance the reel travels in one frame
        po.mode = 4;
        po.reel = [0, 1, 2, 3].map((i) => Math.min(1100, 0.5 * Math.abs(stripR(t + 1 / 60, i) - stripR(t - 1 / 60, i)) * H));
      }
      // lock clacks + final impact
      T.lock.forEach((L, i) => {
        po.shake = addShake(po.shake, shakeAt(t, L, i === 3 ? 22 : 7, i * 17));
      });
      if (t >= T.lock[3]) {
        const u = t - T.lock[3];
        po.ripple = [u, HEART_SCREEN.x, HEART_SCREEN.y];
        po.chroma = 12 * Math.exp(-u * 9);
      }
      if (t < T.rollStart + 0.6 && t > T.rollStart) po.chroma = 4 * Math.sin(Math.PI * seg(t, T.rollStart, T.rollStart + 0.6));
      if (t >= T.reroll[0]) po.chroma = 5 * Math.sin(Math.PI * seg(t, T.reroll[0], T.reroll[1]));
      return out;
    }

    // PAPER: the math sheet slides up under the jump
    if (t < T.paper[1]) {
      const r = rigHook(t);
      rigJumpLand(r, t);
      drawWorld(A, "plain", t, r, 1, null);
      const rm = rigMath(t);
      drawWorld(B, "math", t, rm, t - T.math, null);
      const edge = lerp(H + 40, -60, E.p3out(seg(t, T.paper[0], T.paper[1])));
      const c = ctx2d(A);
      c.save();
      c.beginPath();
      c.rect(0, edge, W, H);
      c.clip();
      c.drawImage(B, 0, 0);
      c.restore();
      // the sheet's lifted edge throws a soft shadow and catches light
      const sg = c.createLinearGradient(0, edge - 40, 0, edge);
      sg.addColorStop(0, "rgba(0,0,0,0)");
      sg.addColorStop(1, "rgba(0,0,0,0.45)");
      c.fillStyle = sg;
      c.fillRect(0, edge - 40, W, 40);
      c.fillStyle = "#FFFFFF";
      c.fillRect(0, edge, W, 3);
      out.A = A;
      po.shake = shakeAt(t, T.jump, 6, 3);
      return out;
    }

    // MATH (+ gear iris into MECH)
    if (t < T.mech) {
      const lt = t - T.math;
      const cam = { z: 1 + 0.08 * E.sine(seg(t, 2.6, 5.6)), rot: 0.012 * Math.sin(t * 0.9), fx: PX, fy: PY };
      drawWorld(A, "math", t, rigMath(t), lt, cam);
      po.shake = shakeAt(t, T.land, 16, 5);
      po.punch = 1 + 0.024 * beatKick(t, 3.0, 5.0); // the camera takes the kick
      po.chroma = 3.5 * beatKick(t, 3.9, 4.9);
      const gs = P.worlds.math.gearState(lt);
      if (gs.open > 0) {
        drawWorld(B, "mech", t, rigMech(t), t - T.mech, null);
        const c = ctx2d(A);
        c.save();
        P.gearPath(c, gs.cx, gs.cy, gs.R + gs.depth * 0.5, 28, gs.depth, gs.ang);
        c.save();
        c.clip();
        c.drawImage(B, 0, 0);
        c.restore();
        // the ink line hardens into a steel rim
        c.lineJoin = "round";
        c.lineWidth = 30;
        c.strokeStyle = "#2A2D32";
        c.stroke();
        c.lineWidth = 18;
        c.strokeStyle = "#B9BEC5";
        c.stroke();
        c.lineWidth = 4;
        c.strokeStyle = "rgba(255,255,255,0.7)";
        c.stroke();
        c.restore();
        po.chroma = 6 * gs.open;
      }
      out.A = A;
      return out;
    }

    // MECH (+ push into the drive gear, swirl into ART)
    if (t < T.art + 0.0 || t < T.swirl[1]) {
      if (t < T.swirl[0]) {
        const lt = t - T.mech;
        // a slow creep toward the core, then the hard push
        const zPre = 1 + 0.2 * E.sine(seg(t, 6.3, 9.0));
        const z = lerp(zPre, 2.9, E.p3in(seg(t, T.push[0], T.push[1])));
        const cam = { z, fx: HEART_SCREEN.x, fy: HEART_SCREEN.y, ox: 14 * Math.sin(t * 0.8) * (1 - seg(t, 8.8, 9.0)) };
        drawWorld(A, "mech", t, rigMech(t), lt, cam);
        po.shake = addShake(shakeAt(t, T.mech + 0.02, 14, 9), [0, 0]);
        po.punch = 1 + 0.02 * beatKick(t, 6.5, 9.0);
        if (t > T.push[0]) po.chroma = 7 * seg(t, T.push[0], T.push[1]);
        out.A = A;
        return out;
      }
      // swirl handoff
      const p = seg(t, T.swirl[0], T.swirl[1]);
      const zA = 2.9 + 1.2 * E.p2in(p);
      drawWorld(A, "mech", t, rigMech(t), t - T.mech, { z: zA, fx: HEART_SCREEN.x, fy: HEART_SCREEN.y });
      const zB = lerp(3.2, 1, E.p3out(seg(t, T.artZoom[0], T.artZoom[1])));
      drawWorld(B, "art", t, rigArt(t), t - T.art, { z: zB, fx: HEART_SCREEN.x, fy: HEART_SCREEN.y });
      out.A = A;
      out.B = B;
      po.mode = 1;
      po.p = p;
      po.chroma = 9 * Math.sin(Math.PI * p);
      return out;
    }

    // ART (+ ASCII scan into CODE)
    if (t < T.code + 0.0 || t < T.ascii[1]) {
      const zB = lerp(3.2, 1, E.p3out(seg(t, T.artZoom[0], T.artZoom[1]))) * (1 + 0.1 * E.sine(seg(t, 10.95, 13.6)));
      const cam = { z: zB, fx: HEART_SCREEN.x, fy: HEART_SCREEN.y, oy: -34 * E.sine(seg(t, 11.0, 13.4)) };
      drawWorld(A, "art", t, rigArt(t), t - T.art, cam);
      out.A = A;
      po.punch = 1 + 0.018 * beatKick(t, 11.0, 13.2);
      if (t >= T.ascii[0]) {
        drawWorld(B, "code", t, rigCode(t), t - T.code, null);
        out.B = B;
        po.mode = 2;
        po.p = seg(t, T.ascii[0], T.ascii[1]);
        po.bloom = 0.6 * po.p;
        po.scan = 0.5 * po.p;
      }
      return out;
    }

    // CODE (+ CRT collapse to the gold dot, the breath)
    if (t < T.montage) {
      const cam = { z: 1 + 0.07 * E.sine(seg(t, 14.2, 16.5)), fx: PX, fy: PY };
      drawWorld(A, "code", t, rigCode(t), t - T.code, cam);
      out.A = A;
      po.bloom = 0.6;
      po.scan = 0.5;
      if (t >= T.crt[0]) {
        po.mode = 3;
        po.p = seg(t, T.crt[0], T.crt[1]);
        // the dot is the heart: it swells into the slam and beats twice on the way (ba-dum)
        const hb = (t0) => (t < t0 ? 0 : Math.exp(-(t - t0) * 14) * (1 - Math.exp(-(t - t0) * 60)));
        po.dot = 1 + 0.35 * E.p2in(seg(t, T.crt[1], T.montage)) + 0.55 * hb(17.12) + 0.4 * hb(17.3);
      }
      return out;
    }

    // MONTAGE
    if (t < T.end) {
      const f = Math.floor(t * 30 + 1e-6);
      const cut = CUTS.find((c) => f >= c.f0 && f < c.f1) || CUTS[CUTS.length - 1];
      const u = (f - cut.f0) / 30;
      const idx = CUTS.indexOf(cut);
      const z = 1.09 - 0.09 * E.expoOut(clamp(u / 0.12));
      const cam = { z, fx: PX, fy: PY, rot: (idx % 2 ? 1 : -1) * 0.018 };
      const r = heroRig(cut.w, t);
      r.sy = 1 - 0.05 * ring(u, 0.4, 7);
      r.sx = 1 + 0.04 * ring(u, 0.4, 7);
      drawWorld(A, cut.w, t, r, heroLt(cut.w, t), cam);
      out.A = A;
      po.chroma = 10 * Math.exp(-u * 18) + (idx === 0 ? 8 * Math.exp(-u * 6) : 0);
      po.flash = idx === 0 ? 0.75 * Math.exp(-u * 14) : 0;
      po.shake = shakeAt(t, cut.f0 / 30, idx === 0 ? 24 : 8, idx);
      if (cut.w === "code") {
        po.bloom = 0.5;
        po.scan = 0.4;
      }
      return out;
    }
    return endFrame(t, out);
  }

  function endFrame(t, out) {
    const po = out.post;
    const A = getC("A");
    const z = 1 + 0.22 * (1 - E.expoOut(seg(t, T.end, T.end + 0.45)));
    drawWorld(A, "plain", t, rigPlainEnd(t), 1, { z, fx: PX, fy: PY });
    out.A = A;
    po.shake = shakeAt(t, T.end, 26, 77);
    po.chroma = 12 * Math.exp(-(t - T.end) * 8);
    po.ripple = [t - T.end - 0.02, HEART_SCREEN.x, HEART_SCREEN.y];
    return out;
  }

  P.director = { T, CUTS, frame, HEART_SCREEN };
})();
