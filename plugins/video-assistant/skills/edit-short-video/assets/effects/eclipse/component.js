// eclipse: something dark covers a sun, its light escapes around the edge and a text is read inside the shadow. Placed by scripts/effects.py.
(window.effects = window.effects || {})["eclipse"] = function (id, p, tl) {
  const root = document.getElementById(id), canvas = document.createElement("canvas"), {ease} = window.effectsGL;
  root.append(canvas);
  root.style.setProperty("--fx-weight", p.weight);
  const G = window.effectsGL(root, canvas), {x: CX, y: CY, r: R} = p.sun, f = v => v.toFixed(1);
  const sky = G.program(`in vec2 uv;out vec4 o;uniform float uT,uGlow,uRing,uEnd;uniform vec2 uMoon;
    const vec2 C=vec2(${f(CX)},${f(CY)});const float RS=${f(R * 0.96)},RM=${f(R)};
    void main(){vec2 p=vec2(uv.x*1080.,(1.-uv.y)*1920.),d=p-C;float r=length(d);vec2 n=d/max(r,1.);vec3 pale=mix(ACCENT,vec3(1.),.8);
      vec3 c=mix(BG*.4,BG,smoothstep(-400.,1900.,p.y));vec2 g=floor(p/64.),sp=(g+.15+.7*vec2(h21(g),h21(g+5.)))*64.;float sr=h21(g+11.);
      c+=mix(LIGHT,vec3(1.),.4)*smoothstep(2.6,.4,length(p-sp))*step(.80,sr)*(.35+.65*sr)*smoothstep(380.,620.,r);
      float x=max(r-RS,0.)/RS,s1=fbm(vec2(n.x*3.2+uT*.05,n.y*3.2)+r*.0011),s2=fbm(n*8.5+vec2(r*.0016-uT*.10,uT*.06)),s3=fbm(n*24.+vec2(-r*.0009,uT*.05));
      float len=mix(.20,.85,smoothstep(.30,.70,s1)),cor=(exp(-x/len*2.6)*(.35+1.1*s2)*(.72+.56*s3)+exp(-x*15.)*1.25)*uGlow*step(RS*.9,r);
      c+=mix(ACCENT,pale,smoothstep(.35,1.3,cor))*cor*(.95-.35*smoothstep(0.,1.2,x));
      float prom=0.;for(int i=0;i<5;i++){float a=float(i)*1.31+.7;prom+=smoothstep(17.+5.*sin(a*7.),4.,length(p-C-vec2(cos(a),sin(a))*(RM+4.+4.*sin(uT*.8+a*3.))));}c+=ACCENT*prom*uGlow*.9;
      float dm=length(p-uMoon),sep=length(uMoon-C),vis=smoothstep(RM-1.2,RM+1.2,dm);c=mix(c,pale*1.12,smoothstep(RS+1.2,RS-1.2,r)*smoothstep(0.,60.,sep));
      vec2 bead=C+(C-uMoon)/max(sep,.001)*RS;float bd=length(p-bead),gl=(exp(-bd/46.)*1.5+exp(-bd/190.)*.42)*smoothstep(4.,16.,sep)*(1.-.35*smoothstep(60.,300.,sep));
      c=mix(c,BG*.36+.012*fbm(p*.012),1.-vis);c+=mix(ACCENT,vec3(1.),.62)*gl*mix(.35,1.,vis);
      c=c/(1.+.16*max(c.r,max(c.g,c.b)));c=mix(c,BG,uEnd);
      if(uRing>.2)c=mix(c,ACCENT,smoothstep(1.5,-1.5,abs(r-RM)-uRing));o=vec4(c,1.);}`);

  const {start: a, end: b, at, turn} = p;
  G.clock(tl, a, b, t => {
    // It comes from above and stops exactly over the sun.
    const k = t >= at ? 1 : ease.out(a - 0.59 * (at - a), at, t);
    G.use(sky, {}, {uT: t - a, uMoon: [CX + 560 * (1 - k), CY - 420 * (1 - k)], uGlow: ease.smooth(at - 0.55, at + 0.35, t) * (turn ? 1 - ease.both(turn - 0.1, b - 0.1, t) : 1),
      uRing: turn ? p.ring * ease.both(turn, b - 0.07, t) : 0, uEnd: turn ? ease.both(turn + 0.06, b - 0.04, t) : 0});
    G.frame();
  });
  p.lines.forEach(l => {
    const el = document.createElement("div");
    el.className = "line";
    Object.assign(el.style, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`});
    for (const c of l.text) el.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    el.dataset.read = l.group;
    root.append(el);
    tl.fromTo(el, {opacity: 0, filter: "blur(16px)"}, {opacity: 1, filter: "blur(0px)", duration: 0.34, ease: "power3.out"}, l.at);
    if (turn) tl.fromTo(el, {opacity: 1}, {opacity: 0, duration: 0.18, ease: "power2.in", immediateRender: false}, turn - 0.16);
  });
};
