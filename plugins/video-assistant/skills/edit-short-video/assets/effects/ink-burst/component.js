// ink-burst: a printed word soaks, swells and bursts into ink, and another text is read in the stain. Placed by scripts/effects.py.
(window.effects = window.effects || {})["ink-burst"] = function (id, p, tl) {
  const root = document.getElementById(id), canvas = document.createElement("canvas"), {ease, sheet, series} = window.effectsGL;
  canvas.dataset.drawn = "";
  root.append(canvas);
  root.style.setProperty("--fx-weight", p.weight);
  const write = (cls, l, group) => {
    const el = document.createElement("div");
    el.className = `line ${cls}`;
    Object.assign(el.style, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`});
    for (const c of l.text) el.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    el.dataset.read = group;
    root.append(el);
    return el;
  };
  const G = window.effectsGL(root, canvas), {gl, W, H} = G, CX = 540, CY = p.center, TALL = 480;

  // The word as it is printed, and twice blurred: soaked, it takes its thickness from them.
  const art = sheet(W, TALL), x = art.getContext("2d", {willReadFrequently: true}), shape = new Path2D(p.word);
  const [flat, soft, wide] = [0, 9, 24].map(blur => {
    x.clearRect(0, 0, W, TALL);
    x.filter = blur ? `blur(${blur}px)` : "none";
    x.fillStyle = "#fff";
    x.fill(shape);
    return x.getImageData(0, 0, W, TALL);
  });
  const mixed = x.createImageData(W, TALL);
  for (let i = 0; i < mixed.data.length; i += 4) mixed.data.set([flat.data[i + 3], soft.data[i + 3], wide.data[i + 3], 255], i);
  x.filter = "none";
  x.putImageData(mixed, 0, 0);
  const word = G.texture(art);

  // Each drop leaves from a point of the word: some fill the stain, others follow its jets and a few fly alone.
  const r = series(2612), drops = [], jets = Array.from({length: 34}, (_, i) => ({a: (i + r() * 0.9) / 34 * 6.2832, l: 330 + 520 * r() ** 1.6, w: 0.5 + r()}));
  const add = (from, tx, ty, r0, r1, k, late) => drops.push(from[0], from[1], tx, ty, r0, r1, k, late);
  for (let y = 0; y < TALL; y += 7) for (let xx = 0; xx < W; xx += 7) {
    if (flat.data[(y * W + xx) * 4 + 3] <= 120) continue;
    const from = [xx, y - TALL / 2 + CY], q = r(), an = Math.atan2(from[1] - CY + (r() - 0.5) * 160, from[0] - CX + (r() - 0.5) * 200);
    if (q < 0.5) {
      const rr = Math.sqrt(r()), aa = r() * 6.2832;
      add(from, CX + p.stain[0] * rr * Math.cos(aa), CY + p.stain[1] * rr * Math.sin(aa), 15, 64 + 30 * r(), 7 + 3 * r(), 0);
    } else if (q < 0.9) {
      const away = j => Math.abs(Math.atan2(Math.sin(j.a - an), Math.cos(j.a - an))) / j.w, g = jets.reduce((m, j) => away(j) < away(m) ? j : m);
      const f = r() ** 0.8, ex = 380 * f + g.l * f, side = (1 - f) * 26 * (r() - 0.5);
      add(from, CX + Math.cos(g.a) * ex - Math.sin(g.a) * side, CY + Math.sin(g.a) * ex * 0.92 + Math.cos(g.a) * side, 14, (34 * (1 - f) + 9 + (f > 0.93 ? 15 : 0)) * (0.7 + 0.5 * g.w), 8 + 3 * r(), 0);
    } else {
      const l = 420 + 620 * r();
      add(from, CX + Math.cos(an) * l, CY + Math.sin(an) * l * 1.15, 13, 7 + 15 * r() * r(), 9 + 4 * r(), 0);
    }
  }
  for (const [dx, dy, run] of [[-300, 150, 210], [-120, 225, 330], [90, 230, 250], [265, 175, 380], [360, 110, 160]]) for (let i = 0; i < 26; i++) {
    const f = i / 25;
    add([CX + dx * 0.8, CY + 40], CX + dx + 3 * Math.sin(f * 9), CY + dy + run * f, 1, 15 - 4 * Math.sin(f * 3) + (i > 23 ? 9 : 0), 1.5, 0.28 + 0.1 * f);      // the ones that run down
  }
  const points = gl.createVertexArray();
  gl.bindVertexArray(points);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(drops), gl.STATIC_DRAW);
  for (const i of [0, 1]) {
    gl.enableVertexAttribArray(i);
    gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 32, 16 * i);
  }
  // Where the drops add up: the ink is what goes over a height, so two that touch become one.
  for (const name of ["EXT_color_buffer_float", "EXT_color_buffer_half_float", "EXT_float_blend"]) gl.getExtension(name);
  const field = gl.createTexture(), target = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, field);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, W, H, 0, gl.RGBA, gl.HALF_FLOAT, null);
  for (const [k, v] of [["MIN_FILTER", "LINEAR"], ["MAG_FILTER", "LINEAR"], ["WRAP_S", "CLAMP_TO_EDGE"], ["WRAP_T", "CLAMP_TO_EDGE"]]) gl.texParameteri(gl.TEXTURE_2D, gl[`TEXTURE_${k}`], gl[v]);
  gl.bindFramebuffer(gl.FRAMEBUFFER, target);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, field, 0);
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error("this browser cannot add up the drops");
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const drop = G.program("out vec4 o;void main(){vec2 d=gl_PointCoord*2.-1.;float r=dot(d,d);if(r>1.)discard;float k=1.-r;o=vec4(k*k,0,0,1);}",
    `layout(location=0) in vec4 a;layout(location=1) in vec4 b;uniform float uT;void main(){float t=max(0.,uT-b.w),e=1.-exp(-b.z*t);vec2 p=mix(a.xy,a.zw,e);
    float r=mix(b.x,b.y,1.-exp(-b.z*.8*t));if(b.w>0.&&t<=0.)r=0.;gl_Position=vec4(p.x/540.-1.,1.-p.y/960.,0,1);gl_PointSize=r*2.*1.55;}`);
  const paper = G.program(`in vec2 uv;out vec4 o;uniform sampler2D uField,uWord;uniform float uT,uSwell,uIn,uAlone;
    void main(){vec2 px=vec2(uv.x*1080.,(1.-uv.y)*1920.);float fib=fbm(px*.045)-.5,fine=fbm(px*.16+9.)-.5,a=0.,F=0.;
      if(uT<0.){vec2 w=vec2(px.x/1080.,1.-(px.y-${(CY - TALL / 2).toFixed(1)})/${TALL}.);
        if(w.y>0.&&w.y<1.){vec3 g=texture(uWord,w+vec2(fib,fine)*.006*uSwell).rgb;float th=mix(.5,.13,uSwell);
          a=uSwell<.001?g.r:smoothstep(th-.05,th+.05,mix(g.g,g.b,uSwell*.45));if(uAlone<.5)a*=smoothstep(0.,.16,uIn*1.25-fbm(px*.03+40.)-.08);}}
      else if(uAlone<.5){F=texture(uField,uv+vec2(fib,fine)*vec2(9.,5.)/vec2(1080.,1920.)).r;float e=max(fwidth(F),.02);a=smoothstep(.34-e*.7,.34+e*.7,F);}
      if(uAlone>.5){o=vec4(vec3(a),1.);return;}
      float light=1.-.10*smoothstep(300.,1500.,length(px-vec2(380.,520.)));
      vec3 sheet=LIGHT*light+(h21(px)-.5)*.012+(fbm(px*vec2(.012,.05))-.5)*.02;
      float rim=uT<0.?0.:smoothstep(1.6,.34,F)*.5,wash=(fbm(px*.008+3.)-.35)*.22;
      o=vec4(mix(sheet,BG+(uT<0.?vec3(0.):mix(BG,MID,.5)*wash*(1.-rim)),a),1.);}`);

  const {start: a, end: b, burst} = p;
  G.clock(tl, a, b, t => {
    const s = t - burst;
    if (s >= 0) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, target);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.disable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE);
      G.use(drop, {}, {uT: s + 0.012});
      gl.bindVertexArray(points);
      gl.drawArrays(gl.POINTS, 0, drops.length / 8);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    G.use(paper, {uField: field, uWord: word}, {uT: s, uIn: ease.part(a, a + 0.36, t), uSwell: ease.in(p.swell, burst, t)});
    G.frame();
  });
  const show = (el, at, time, blur) => tl.fromTo(el, {opacity: 0, filter: `blur(${blur}px)`}, {opacity: 1, filter: "blur(0px)", duration: time, ease: "power3.out"}, at);
  for (const l of p.setup) {
    const el = write("setup", l, "setup");
    show(el, a + 0.02, 0.28, 12);
    tl.fromTo(el, {opacity: 1}, {opacity: 0, duration: 0.1, ease: "none", immediateRender: false}, burst - 0.02);
  }
  p.reply.forEach((l, i) => show(write("reply", l, "reply"), p.shown + 0.08 * i, 0.3, 22));
};
