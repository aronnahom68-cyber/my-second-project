/* World: CODE (green phosphor terminal). */
(function () {
  const P = window.PIP;
  const { W, H, PX, PY, U, rng, hash, clamp, lerp, seg, E, canvas, ctx2d, withRig, drawHeart, drawEyes } = P;
  const G1 = "#3CFF82", G2 = "#1FB85A", G3 = "#0C5A2A", BG = "#020A05";
  const GLY = "01{}[]<>=;:()#$&*+/\\|pipcore";
  const VP = { x: 540, y: 880 };
  const CODE = [
    { s: "> pip --wear code", c: "#9CFFC0", y: -160 },
    { s: 'const core = "#FFC428";', c: "#FFC428", hl: true, y: 128 },
    { s: "// never changes", c: "#7FD9A0", y: 178 },
  ];
  let scan;

  function build() {
    scan = canvas(4, 6);
    const s = ctx2d(scan);
    s.fillStyle = "rgba(0,0,0,0)";
    s.fillRect(0, 0, 4, 6);
    s.fillStyle = "rgba(0,0,0,0.35)";
    s.fillRect(0, 4, 4, 2);
  }

  function rain(ctx, g, depth) {
    const size = depth ? 30 : 20, colW = depth ? 34 : 24, spd = depth ? 520 : 300;
    ctx.font = `500 ${size}px 'JetBrains Mono'`;
    ctx.textAlign = "center";
    const cols = Math.ceil(W / colW) + 1;
    const tick = Math.floor(g * 14);
    for (let i = 0; i < cols; i++) {
      const x = i * colW + (depth ? 0 : 12);
      const len = 8 + Math.floor(hash(i * 3 + depth) * 14);
      const head = ((hash(i * 7 + depth * 99) * (H + 600) + g * spd * (0.6 + hash(i + 5 * depth) * 0.8)) % (H + 600)) - 300;
      for (let j = 0; j < len; j++) {
        const y = head - j * size * 1.1;
        if (y < -40 || y > H + 40) continue;
        const ch = GLY[Math.floor(hash(i * 131 + Math.floor(y / size) * 17 + tick * (j === 0 ? 1 : 0)) * GLY.length)];
        const a = (1 - j / len) * (depth ? 0.55 : 0.28);
        ctx.fillStyle = j === 0 ? `rgba(200,255,220,${depth ? 0.9 : 0.5})` : `rgba(60,255,130,${a})`;
        ctx.fillText(ch, x, y);
      }
    }
  }

  function tunnel(ctx, g) {
    ctx.lineWidth = 3;
    for (let k = 0; k < 14; k++) {
      const z = (k / 14 + g * 0.42) % 1;
      const s = 0.05 + 2.2 * Math.pow(z, 2.4);
      const w = W * s, h = H * s * 0.78;
      const a = Math.min(0.55, z * 0.9) * (1 - Math.pow(z, 6));
      ctx.strokeStyle = `rgba(60,255,130,${a})`;
      ctx.strokeRect(VP.x - w / 2, VP.y - h / 2, w, h);
    }
    ctx.strokeStyle = "rgba(60,255,130,0.18)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (const [cx, cy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      ctx.moveTo(VP.x, VP.y);
      ctx.lineTo(VP.x + cx * W * 1.4, VP.y + cy * H * 0.95);
    }
    ctx.stroke();
    // floor grid under the feet
    const fy = PY + 0.54 * U;
    ctx.fillStyle = "rgba(2,10,5,0.85)";
    ctx.fillRect(0, fy, W, H - fy);
    ctx.strokeStyle = "rgba(60,255,130,0.35)";
    ctx.beginPath();
    for (let i = 0; i < 12; i++) {
      const z = (i / 12 + g * 0.6) % 1;
      const y = fy + Math.pow(z, 2.2) * (H - fy);
      ctx.moveTo(0, y);
      ctx.lineTo(W, y);
    }
    for (let x = -12; x <= 12; x++) {
      ctx.moveTo(VP.x + x * 22, fy);
      ctx.lineTo(VP.x + x * 260, H);
    }
    ctx.stroke();
    ctx.fillStyle = G1;
    ctx.fillRect(0, fy, W, 3);
  }

  function pipCode(ctx, r, lt, g) {
    const typed = Math.max(0, (lt - 0.1) * 48);
    withRig(ctx, r, (c, lw) => {
      c.save();
      c.scale(lw, lw);
      c.shadowColor = "rgba(60,255,130,0.9)";
      c.shadowBlur = 26;
      // legs: trapezoid bars
      c.fillStyle = G1;
      [-201, -93, 93, 201].forEach((x, i) => {
        const sp = (i - 1.5) * 9, lift = (i % 2 ? 1 : -1) * r.legs * 10;
        c.beginPath();
        c.moveTo(x - 20, 204);
        c.lineTo(x + 20, 204);
        c.lineTo(x + 26 + sp, 324 + lift);
        c.lineTo(x - 26 + sp, 324 + lift);
        c.closePath();
        c.fill();
      });
      // braces arms
      c.font = "800 300px 'JetBrains Mono'";
      c.textAlign = "center";
      c.textBaseline = "middle";
      c.save();
      c.translate(-388, -6);
      c.rotate(-r.armL);
      c.fillText("{", 0, 0);
      c.restore();
      c.save();
      c.translate(388, -6);
      c.rotate(r.armR);
      c.fillText("}", 0, 0);
      c.restore();
      // antenna with blinking cursor
      c.save();
      c.translate(0, -204);
      c.rotate(r.ant);
      c.fillRect(-15, -86, 30, 90);
      c.fillStyle = "#04190C";
      c.fillRect(-42, -168, 84, 84);
      c.strokeStyle = G1;
      c.lineWidth = 6;
      c.strokeRect(-42, -168, 84, 84);
      if (Math.floor(g * 2.5) % 2 === 0) {
        c.fillStyle = G1;
        c.fillRect(-16, -146, 32, 42);
      }
      c.restore();
      // panel
      c.shadowBlur = 40;
      c.fillStyle = "#04190C";
      c.fillRect(-300, -204, 600, 408);
      c.shadowBlur = 0;
      c.save();
      c.beginPath();
      c.rect(-300, -204, 600, 408);
      c.clip();
      const pg = c.createRadialGradient(0, 0, 40, 0, 0, 420);
      pg.addColorStop(0, "#073A1A");
      pg.addColorStop(1, "#021008");
      c.fillStyle = pg;
      c.fillRect(-300, -204, 600, 408);
      c.font = "500 31px 'JetBrains Mono'";
      c.textAlign = "left";
      c.textBaseline = "alphabetic";
      let n = 0;
      CODE.forEach((ln, i) => {
        const y = ln.y;
        const vis = ln.s.slice(0, Math.max(0, Math.floor(typed - n)));
        n += ln.s.length + 4;
        if (ln.hl && vis.length) {
          c.fillStyle = "rgba(255,196,40,0.16)";
          c.fillRect(-290, y - 33, 580, 46);
        }
        c.fillStyle = ln.c;
        c.shadowColor = ln.hl ? "rgba(255,196,40,0.8)" : "rgba(60,255,130,0.8)";
        c.shadowBlur = 10;
        c.fillText(vis, -276, y);
        if (vis.length < ln.s.length && vis.length > 0 || (i === CODE.length - 1 && vis.length === ln.s.length)) {
          const cw = c.measureText(vis).width;
          if (Math.floor(g * 3) % 2 === 0) c.fillRect(-274 + cw, y - 28, 17, 34);
        }
      });
      c.shadowBlur = 0;
      c.fillStyle = c.createPattern(scan, "repeat");
      c.fillRect(-300, -204, 600, 408);
      c.restore();
      c.strokeStyle = G1;
      c.lineWidth = 7;
      c.shadowColor = "rgba(60,255,130,1)";
      c.shadowBlur = 30;
      c.strokeRect(-300, -204, 600, 408);
      c.shadowBlur = 0;
      c.restore();
      drawEyes(c, r, lw, { fill: "#F2FFF6", stroke: "#04190C", lw: 4 });
      c.save();
      c.translate(0, -0.06);
      drawHeart(c, r, lw, 0.35);
      c.restore();
    });
  }

  function draw(ctx, g, r, lt, cam) {
    ctx.save();
    P.camApply(ctx, cam);
    ctx.fillStyle = BG;
    ctx.fillRect(-200, -200, W + 400, H + 400);
    const vg = ctx.createRadialGradient(VP.x, VP.y, 20, VP.x, VP.y, 1100);
    vg.addColorStop(0, "#06301A");
    vg.addColorStop(1, "#010603");
    ctx.fillStyle = vg;
    ctx.fillRect(-200, -200, W + 400, H + 400);
    rain(ctx, g, 0);
    tunnel(ctx, g);
    rain(ctx, g, 1);
    ctx.fillStyle = "rgba(60,255,130,0.12)";
    ctx.beginPath();
    ctx.ellipse(r.x, PY + 0.555 * U, r.U * 0.5, 26, 0, 0, Math.PI * 2);
    ctx.fill();
    pipCode(ctx, r, lt, g);
    ctx.restore();
  }

  P.worlds.code = { init: build, draw };
})();
