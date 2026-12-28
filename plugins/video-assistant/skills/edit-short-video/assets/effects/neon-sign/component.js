// neon-sign: a sign of glass tubes that lights up on a metal shutter, in the rain. Placed by scripts/effects.py.
(window.effects = window.effects || {})["neon-sign"] = function (id, p, tl) {
  const root = document.getElementById(id), canvas = document.createElement("canvas"), {sheet} = window.effectsGL;
  canvas.dataset.drawn = "";
  root.append(canvas);
  const G = window.effectsGL(root, canvas), {W, H} = G;

  // Each tube has its channel: red the first line, green the last one, blue the frame.
  const tubes = [["d", p.first], ["d", p.last], ["box", p.frame]].map(([kind, what]) => {
    const c = sheet(W, H), x = c.getContext("2d");
    Object.assign(x, {lineJoin: "round", lineCap: "round", strokeStyle: "#fff", lineWidth: kind === "d" ? p.tube : p.tube - 1});
    if (kind === "d" && what) x.stroke(new Path2D(what));
    if (kind === "box") {
      x.beginPath();
      x.roundRect(what.x, what.y, what.w, what.h, 70);
      x.stroke();
    }
    return c;
  });
  // The same drawing, sharp and with the three sizes of its glow.
  const [t0, t1, t2, t3] = [0, 14, 44, 130].map(blur => {
    const k = blur ? 4 : 1, c = sheet(W / k, H / k), x = c.getContext("2d", {willReadFrequently: true}), out = x.createImageData(c.width, c.height);
    tubes.forEach((tube, i) => {
      x.clearRect(0, 0, c.width, c.height);
      x.filter = blur ? `blur(${blur / k}px)` : "none";
      x.drawImage(tube, 0, 0, c.width, c.height);
      const {data} = x.getImageData(0, 0, c.width, c.height);
      for (let j = 0; j < data.length; j += 4) out.data[j + i] = data[j + 3];
    });
    for (let j = 3; j < out.data.length; j += 4) out.data[j] = 255;
    x.filter = "none";
    x.putImageData(out, 0, 0);
    return G.texture(c);
  });
  const night = G.program(`in vec2 uv;out vec4 o;uniform sampler2D u0,u1,u2,u3;uniform float uT,uAlone;uniform vec3 uOn;
    const float GROUND=${p.ground.toFixed(1)};
    vec3 CA,CB,CC;
    vec4 at(sampler2D s,vec2 p){return texture(s,vec2(p.x/1080.,1.-p.y/1920.));}
    vec3 tint(vec3 g){g*=uOn;return CA*g.r+CB*g.g+CC*g.b;}
    vec3 light(vec2 p){return tint(at(u2,p).rgb)*1.05+tint(at(u3,p).rgb)*2.1;}
    vec3 wall(vec2 p){float f=fract(p.y/46.),prof=.35+.65*smoothstep(0.,.55,f)*smoothstep(1.,.80,f),gap=smoothstep(.0,.06,f)*smoothstep(1.,.95,f);
      vec3 L=light(p+vec2(0.,(f-.5)*60.));float dirt=.75+.5*fbm(vec2(p.x*.006,p.y*.03));vec3 c=BG*(.30+.55*prof)*gap+L*prof*gap*.34*dirt+L*pow(prof,8.)*.16;
      return c*(1.-smoothstep(.62,.9,vn(vec2(p.x*.05,p.y*.004-uT*.25)))*.125);}
    vec3 tube(vec2 p,out float body){vec3 g=at(u0,p).rgb;body=max(g.r,max(g.g,g.b));vec3 on=g*uOn;
      return tint(at(u1,p).rgb)*.9+mix(CA,vec3(1.),.75)*on.r+mix(CB,vec3(1.),.66)*on.g+mix(CC,vec3(1.),.5)*on.b;}
    vec3 scene(vec2 p){vec3 c=wall(p),sh=at(u1,p-vec2(10.,16.)).rgb;c*=1.-.45*clamp(max(sh.r,max(sh.g,sh.b))*1.6,0.,1.);float b;vec3 t=tube(p,b);
      return mix(c,mix(BG,MID,.4)+.08,b*(1.-clamp(dot(at(u0,p).rgb,uOn),0.,1.))*.75)+t;}
    float rain(vec2 p,float sc,float sp,float seed,float len){p.x+=p.y*.07;float id=floor(p.x/sc),r=h21(vec2(id,seed)),y=p.y/1920.*1.3+r*7.-uT*sp*(.8+.4*r),r2=h21(vec2(id,floor(y)+seed*3.)),fy=fract(y);
      return smoothstep(1.7/sc,0.,abs(fract(p.x/sc)-.15-.7*r2))*smoothstep(1.-len,1.,fy)*step(fy,.995)*step(.35,r2);}
    void main(){vec2 p=vec2(uv.x*1080.,(1.-uv.y)*1920.);
      if(uAlone>.5){vec3 g=at(u0,p).rgb;o=vec4(vec3(max(g.r*step(.9,uOn.r),g.g*step(.9,uOn.g))),1.);return;}
      CA=mix(MID,vec3(1.),.62);CB=ACCENT*1.12;CC=mix(MID,vec3(1.),.12)*.85;vec3 c;
      if(p.y<GROUND)c=scene(p);
      else{float k=p.y-GROUND,hl=0.;vec2 rip=vec2(0);
        for(int i=0;i<3;i++){vec2 q=vec2(p.x,k*2.6)/(170.+60.*float(i))+float(i)*7.3,id=floor(q),f=fract(q)-.5;float r=h21(id+float(i)*31.),ph=fract(uT*(1.1+.5*r)+r*9.);
          vec2 d=f-(vec2(h21(id+3.1),h21(id+8.7))-.5)*.4;float w=smoothstep(.035,0.,abs(length(d)-ph*.42))*(1.-ph)*step(.25,r);rip+=normalize(d+1e-4)*w;hl+=w;}
        float n=fbm(vec2(p.x*.011,k*.05))-.5;vec3 back=vec3(0);
        for(int j=0;j<9;j++){float v=float(j)/8.;vec2 s=vec2(p.x+n*34.+rip.x*26.+(vn(vec2(k*.12+v*3.,uT*1.4))-.5)*(10.+k*.05),GROUND-k*1.95-(v-.5)*(50.+k*.28)+rip.y*40.);float b;vec3 t=tube(s,b);back+=t*.8+light(s)*.30;}
        c=BG*(.32+.25*n)+back/9.*mix(.34,.95,smoothstep(.36,.60,fbm(vec2(p.x*.0042+4.,k*.013))))+hl*(light(vec2(p.x,GROUND-k*1.4))*.5+.03);c*=smoothstep(-6.,14.,k)*.85+.15;}
      vec3 wet=light(vec2(p.x,min(p.y,GROUND)))*1.15+mix(BG,MID,.55)*.7+.06;
      c+=wet*(rain(p,22.,2.6,1.,.12)*.6+rain(p,38.,3.4,2.,.16)+rain(p,74.,4.6,3.,.24)*1.5);
      o=vec4(mix(BG,c/(1.+.22*max(c.r,max(c.g,c.b))),smoothstep(0.,.35,uT)),1.);}`);

  // What each tube gives at a second: it catches once or twice, then stays on with a hum.
  const {start: a, end: b} = p;
  const level = (t, steps, more) => {
    let v = 0, on = 0;
    for (const [at, to] of steps) if (t >= at) [on, v] = [at, to];
    return (on === steps[steps.length - 1][0] ? v * (1 + more * Math.exp(-(t - on) * 8)) : v) * (1 + 0.025 * Math.sin(t * 37) * Math.sin(t * 11.3));
  };
  G.clock(tl, a, b, t => {
    G.use(night, {u0: t0, u1: t1, u2: t2, u3: t3}, {uT: t - a, uOn: [level(t, p.lit.first, 0.25), level(t, p.lit.last, 0.45), level(t, p.lit.frame, 0)]});
    G.frame();
  });
};
