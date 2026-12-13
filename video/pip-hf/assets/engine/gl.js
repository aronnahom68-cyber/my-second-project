/* GL pass: transitions (swirl, ASCII scan, CRT collapse) + finish (ripple, chroma, grain, vignette, bloom, scanlines). */
(function () {
  const P = window.PIP;
  const { W, H } = P;

  const VS = `attribute vec2 pos; varying vec2 uv;
  void main(){ uv = vec2(pos.x*0.5+0.5, 0.5-pos.y*0.5); gl_Position = vec4(pos,0.,1.); }`;

  const FS = `precision highp float;
  varying vec2 uv;
  uniform sampler2D A, B, G;
  uniform vec2 res, ctr, shake;
  uniform float mode, p, chroma, grain, vign, flash, bloom, scan, seed, punch, dotr;
  uniform vec3 ripple;
  uniform vec4 reel;
  float hash(vec2 q){ return fract(sin(dot(q, vec2(127.1,311.7))) * 43758.5453); }
  float noise(vec2 q){ vec2 i=floor(q), f=fract(q); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y); }
  mat2 rot(float a){ float c=cos(a), s=sin(a); return mat2(c,-s,s,c); }
  vec3 tA(vec2 q){ return texture2D(A, clamp(q, vec2(0.0005), vec2(0.9995))).rgb; }
  vec3 tB(vec2 q){ return texture2D(B, clamp(q, vec2(0.0005), vec2(0.9995))).rgb; }

  vec3 scene(vec2 q){
    vec2 px = q*res;
    if (mode < 0.5) return tA(q);
    if (mode > 3.5) {               // slot reels: true vertical motion blur per strip + drum shading
      float si = floor(clamp(q.x, 0., 0.9999)*4.);
      float L = si < 0.5 ? reel.x : (si < 1.5 ? reel.y : (si < 2.5 ? reel.z : reel.w));
      if (L < 1.5) return tA(q);
      vec3 acc = vec3(0.);
      for (int i = 0; i < 28; i++) acc += tA(q + vec2(0., (float(i)/27. - 0.5)*L/res.y));
      vec3 c = acc/28.;
      float k = clamp(L/420., 0., 1.);
      float yy = (q.y - 0.5)*2.;
      c *= 1. - k*0.62*yy*yy;                       // the drum turns away top and bottom
      c += vec3(1.,0.93,0.8)*k*0.10*exp(-pow((q.y-0.36)*7., 2.));  // a glint band across the drum
      return c;
    }
    if (mode < 1.5) {               // swirl vortex A -> B
      vec2 d = px - ctr; float r = length(d);
      float fall = smoothstep(1500., 0., r); float k = fall*fall;
      float aA = p*p*10.*k, aB = -(1.-p)*(1.-p)*10.*k;
      vec2 dA = rot(aA)*d*(1. - 0.35*p*k), dB = rot(aB)*d*(1. + 0.25*(1.-p)*k);
      vec3 ca = tA((ctr+dA)/res), cb = tB((ctr+dB)/res);
      float n = noise(px*0.006 + vec2(p*4.,0.));
      float m = smoothstep(0.38, 0.62, p + (n-0.5)*0.35 + (r/1800.-0.25)*0.25*(1.-p));
      return mix(ca, cb, m);
    }
    if (mode < 2.5) {               // ASCII scan: the painting is re-sampled as glyphs
      vec2 cell = vec2(20., 32.);
      vec2 cid = floor(px/cell), cuv = fract(px/cell);
      vec2 cc = (cid+0.5)*cell/res;
      vec3 src = tA(cc);
      float lum = dot(src, vec3(.299,.587,.114));
      float flick = hash(cid + floor(p*24.));
      float gi = floor(clamp(lum*1.25 + (flick-0.5)*0.15, 0., 0.999)*16.);
      float g = texture2D(G, vec2((gi + cuv.x)/16., cuv.y)).r;
      float y = q.y, line = p*1.45 - 0.22, d = line - y;
      vec3 green = vec3(0.235,1.,0.51);
      vec3 asciiCol = src*g*1.7 + vec3(0.9,1.,0.95)*g*smoothstep(0.02,0.,abs(d))*0.8;
      vec3 asciiGreen = green*g*(0.35+lum*1.1);
      if (d < -0.035) return tA(q);
      if (d < 0.) return mix(tA(q), asciiCol, smoothstep(-0.035, -0.01, d));
      if (d < 0.16) return mix(asciiCol, asciiGreen, smoothstep(0., 0.05, d));
      return mix(asciiGreen, tB(q), smoothstep(0.16, 0.34, d));
    }
    // CRT collapse to a line, to a dot (the gold heart)
    vec2 d = px - ctr;
    float sy = mix(1., 0.0016, smoothstep(0., 0.55, p));
    float sx = mix(1., 0.0016, smoothstep(0.52, 0.86, p));
    vec2 src = d/vec2(sx, sy) + ctr;
    vec3 c = vec3(0.);
    if (src.x >= 0. && src.x <= res.x && src.y >= 0. && src.y <= res.y) {
      c = tA(src/res) * (1. + 2.6*smoothstep(0.25, 0.8, p));
      c = mix(c, vec3(0.75,1.,0.85), smoothstep(0.45, 0.85, p));
    }
    float r = length(d);
    float lineGlow = exp(-abs(d.y)/(6.+30.*(1.-sy))) * smoothstep(0.4,0.6,p) * (1.-smoothstep(0.8,0.95,p)) * step(abs(d.x), res.x*sx*0.5+20.);
    c += vec3(0.6,1.,0.75)*lineGlow*0.6;
    float dr = 16.*dotr;
    float core = smoothstep(dr+1.5, dr-1.5, r) * smoothstep(0.8, 0.9, p);
    float halo = exp(-max(r-dr,0.)/22.) * 0.55 * smoothstep(0.8, 0.95, p);
    c = mix(c, vec3(1.,0.77,0.16), clamp(core + halo*0.6, 0., 1.));
    return c;
  }

  void main(){
    vec2 q = (uv - 0.5)/punch + 0.5 + shake/res;
    // shock ripple from the core
    if (ripple.x >= 0. && ripple.x < 0.9) {
      vec2 px = q*res, d = px - ripple.yz; float r = length(d);
      float front = ripple.x*2600.;
      float w = exp(-abs(r-front)/70.) * (1.-ripple.x/0.9);
      q -= normalize(d+0.0001) * sin((r-front)*0.045) * w * 22. / res;
    }
    vec2 dir = (q - 0.5); float dl = length(dir) + 0.0001;
    vec2 off = dir/dl * chroma / res * (0.4 + dl);
    vec3 col = vec3(scene(q+off).r, scene(q).g, scene(q-off).b);
    if (bloom > 0.) {
      vec3 acc = vec3(0.);
      for (int i = 0; i < 8; i++) {
        float a = float(i)*0.785398;
        vec2 o = vec2(cos(a), sin(a));
        acc += max(scene(q + o*10./res) - 0.45, 0.);
        acc += max(scene(q + o*26./res) - 0.45, 0.);
      }
      col += acc/16. * bloom * 1.6;
    }
    if (scan > 0.) col *= 1. - scan*0.32*(0.5+0.5*sin(q.y*res.y*2.094));
    vec2 v = (uv-0.5)*vec2(1., 0.62);
    col *= 1. - vign*pow(length(v)*1.55, 2.6);
    col += (hash(uv*res + seed) - 0.5) * grain;
    col = mix(col, vec3(1.), flash);
    gl_FragColor = vec4(col, 1.);
  }`;

  let gl, prog, tex = {}, loc = {}, glyphCanvas;

  function makeGlyphs() {
    const cw = 20, ch = 32, n = 16;
    glyphCanvas = P.canvas(cw * n, ch);
    const g = P.ctx2d(glyphCanvas);
    g.fillStyle = "#000";
    g.fillRect(0, 0, cw * n, ch);
    g.fillStyle = "#fff";
    g.font = "800 24px 'JetBrains Mono'";
    g.textAlign = "center";
    g.textBaseline = "middle";
    const ramp = " .,:;-=+*1{}<>#%@";
    for (let i = 0; i < n; i++) g.fillText(ramp[i + 1] || "@", i * cw + cw / 2, ch / 2 + 1);
  }

  function texture(unit) {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }

  function init(stage) {
    gl = stage.getContext("webgl", { preserveDrawingBuffer: true, antialias: false, premultipliedAlpha: false });
    if (!gl) throw new Error("WebGL unavailable");
    const sh = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    prog = gl.createProgram();
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const pl = gl.getAttribLocation(prog, "pos");
    gl.enableVertexAttribArray(pl);
    gl.vertexAttribPointer(pl, 2, gl.FLOAT, false, 0, 0);
    for (const n of ["A", "B", "G", "res", "ctr", "shake", "mode", "p", "chroma", "grain", "vign", "flash", "bloom", "scan", "seed", "punch", "dotr", "ripple", "reel"])
      loc[n] = gl.getUniformLocation(prog, n);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    tex.A = texture(0);
    tex.B = texture(1);
    tex.G = texture(2);
    makeGlyphs();
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, glyphCanvas);
    gl.uniform1i(loc.A, 0);
    gl.uniform1i(loc.B, 1);
    gl.uniform1i(loc.G, 2);
    gl.uniform2f(loc.res, W, H);
    gl.viewport(0, 0, W, H);
  }

  function draw(fr, t) {
    const po = fr.post;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, tex.A);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, fr.A);
    if (fr.B) {
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, tex.B);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, fr.B);
    }
    gl.uniform1f(loc.mode, po.mode);
    gl.uniform1f(loc.p, po.p);
    gl.uniform2f(loc.ctr, po.ctr[0], po.ctr[1]);
    gl.uniform2f(loc.shake, po.shake[0], po.shake[1]);
    gl.uniform1f(loc.chroma, po.chroma);
    gl.uniform1f(loc.grain, 0.045);
    gl.uniform1f(loc.vign, 0.2);
    gl.uniform1f(loc.flash, po.flash);
    gl.uniform1f(loc.bloom, po.bloom);
    gl.uniform1f(loc.scan, po.scan);
    gl.uniform1f(loc.seed, (Math.floor(t * 30) % 97) * 13.37);
    gl.uniform1f(loc.punch, po.punch);
    gl.uniform1f(loc.dotr, po.dot || 1);
    gl.uniform3f(loc.ripple, po.ripple[0], po.ripple[1], po.ripple[2]);
    const rl = po.reel || [0, 0, 0, 0];
    gl.uniform4f(loc.reel, rl[0], rl[1], rl[2], rl[3]);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  P.gl = { init, draw };
})();
