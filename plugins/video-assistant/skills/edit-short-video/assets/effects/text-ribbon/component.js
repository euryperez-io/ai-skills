// text-ribbon: a ribbon that winds around an invisible column with one phrase on each turn. Placed by scripts/effects.py.
(window.effects = window.effects || {})["text-ribbon"] = function (id, p, tl) {
  const root = document.getElementById(id), canvas = document.createElement("canvas"), {ease, sheet} = window.effectsGL;
  canvas.dataset.drawn = "";
  root.append(canvas);
  const G = window.effectsGL(root, canvas), {gl} = G, n = p.rows.length, R = p.radius, NU = 220 * (n + 3), NV = 6, TURN = 2 * Math.PI;

  // The phrases, one on each row of the drawing, with a dot between each time and the next.
  const wide = 2048, tall = p.band, art = sheet(wide, tall * n), x = art.getContext("2d");
  x.fillStyle = "#fff";
  p.rows.forEach((row, i) => {
    x.save();
    x.translate(p.gap / 2, i * tall);
    x.fill(new Path2D(row.d));
    x.restore();
    for (const at of [0, row.w + p.gap]) {
      x.beginPath();
      x.arc(at, (i + 0.5) * tall, p.dot, 0, TURN);
      x.fill();
    }
  });
  const words = G.texture(art, true);
  const back = G.program(`in vec2 uv;out vec4 o;uniform float uAlone;void main(){vec2 p=vec2(uv.x*1080.,(1.-uv.y)*1920.);
    float l=smoothstep(1150.,0.,length((p-vec2(430.,560.))*vec2(1.,.72)));o=vec4(uAlone>.5?vec3(0.):mix(BG,mix(BG,MID,.62),l*l),1.);}`);
  const band = G.program(`in vec2 q;in float ang;out vec4 o;uniform sampler2D uArt;uniform float uHead,uTail,uCam,uAlone,uScroll[4],uLen[4];
    void main(){
      if(ang>uHead-.16*(1.-abs(q.y-.5)*2.)||ang<uTail)discard;
      bool front=uCam*cos(ang)>${R.toFixed(1)};vec3 col;
      if(front){
        float turn=floor((ang+3.14159265)/6.2831853);int row=int(clamp(turn,0.,${n - 1}.));
        float L=uLen[row],along=q.x-float(row)*6.2831853*${R.toFixed(1)}+uScroll[row]+L*.5,x=along-L*floor(along/L);
        vec2 dx=vec2(dFdx(q.x)/${wide}.,-dFdx(q.y)/${n}.),dy=vec2(dFdy(q.x)/${wide}.,-dFdy(q.y)/${n}.);
        float a=textureGrad(uArt,vec2(x/${wide}.,1.-(float(row)+q.y)/${n}.),dx,dy).a*step(-.5,turn)*step(turn,${n - 1}.5);
        if(uAlone>.5){o=vec4(vec3(a*step(0.,along-${(p.gap * 0.4).toFixed(1)})*step(along,L-${(p.gap * 0.4).toFixed(1)})),1.);return;}
        float lit=.72+.28*max(0.,cos(ang+.25)),sheen=pow(max(0.,cos(ang+1.25)),40.)*.13;
        float hem=smoothstep(.012,.0,abs(q.y-.065))+smoothstep(.012,.0,abs(q.y-.935));
        col=mix(ACCENT*lit+sheen+hem*.12*lit,ON*(.84+.16*max(0.,cos(ang))),a);
      }else{
        if(uAlone>.5){o=vec4(0.,0.,0.,1.);return;}
        col=mix(ACCENT,LIGHT,.78)*(.5+.38*abs(cos(ang))*(.8+.2*sin(ang)));
      }
      o=vec4(col,1.);}`,
    `uniform float uT,uHead,uTail,uCam;out vec2 q;out float ang;
    void main(){int cell=gl_VertexID/6,k=gl_VertexID%6;vec2 c=k==0?vec2(0,0):k==1?vec2(1,0):k==2?vec2(0,1):k==3?vec2(1,0):k==4?vec2(1,1):vec2(0,1);
      float u=(float(cell/${NV})+c.x)/${NU}.,v=(float(cell%${NV})+c.y)/${NV}.,a=mix(uTail,uHead,u);
      float r=${R.toFixed(1)}*(1.+.04*sin(a*.7+uT*1.3)),y=${p.first.toFixed(1)}+${p.pitch.toFixed(1)}*(a/6.2831853)+(v-.5)*${tall.toFixed(1)}+12.*sin(a*1.35-uT*1.9);
      vec3 s=vec3(r*sin(a),y-960.,r*cos(a));float w=uCam-s.z,f=uCam;q=vec2(a*${R.toFixed(1)},v);ang=a;
      gl_Position=vec4(s.x*f/540.,-s.y*f/960.,w*1.00669-40.134,w);}`);

  const lengths = p.rows.map(r => r.w + p.gap), {start: a, end: b} = p;
  G.clock(tl, a, b, t => {
    G.use(back);
    G.frame();
    gl.enable(gl.DEPTH_TEST);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    G.use(band, {uArt: words}, {uT: t - a, uHead: p.tail + (p.head - p.tail) * ease.out(a, a + p.wind, t), uTail: p.tail, uCam: p.travel});
    gl.uniform1fv(band.u["uLen[0]"], [...lengths, 1, 1, 1].slice(0, 4));
    gl.uniform1fv(band.u["uScroll[0]"], Array.from({length: 4}, (_, i) => p.speed * (t - p.middle) + (p.rows[i] ? p.rows[i].shift : 0)));
    G.bare();
    gl.drawArrays(gl.TRIANGLES, 0, NU * NV * 6);
  });
};
