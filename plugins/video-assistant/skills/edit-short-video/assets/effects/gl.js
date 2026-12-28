// What the effects drawn with WebGL share: programs with the brand's colors in them, textures, noise and the clock that redraws them. Copied by scripts/effects.py.
window.effectsGL = function (layer, canvas) {
  const W = canvas.width = 1080, H = canvas.height = 1920;
  const gl = canvas.getContext("webgl2", {alpha: false, antialias: true, preserveDrawingBuffer: true});
  if (!gl) throw new Error("this effect needs a browser with WebGL2");
  const color = token => {
    layer.style.color = `var(${token})`;
    const c = getComputedStyle(layer).color.match(/[\d.]+/g).slice(0, 3).map(v => (v / 255).toFixed(4));
    layer.style.color = "";
    return `vec3(${c.join(",")})`;
  };
  const COLORS = Object.entries({BG: "--bg", MID: "--mid", ACCENT: "--accent", ON: "--on-accent", LIGHT: "--light", TEXT: "--text"}).map(([k, t]) => `const vec3 ${k}=${color(t)};`).join("");
  const HEAD = "#version 300 es\nprecision highp float;precision highp int;";
  const NOISE = `float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
    float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
    float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*vn(p);p=p*2.03+17.1;a*=.5;}return s;}`;
  const FRAME = "out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0,1);}";
  const empty = gl.createVertexArray();
  const program = (fragment, vertex = FRAME) => {
    const p = gl.createProgram(), u = {};
    for (const [type, body] of [[gl.VERTEX_SHADER, HEAD + vertex], [gl.FRAGMENT_SHADER, HEAD + COLORS + NOISE + fragment]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, body);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) {
      const {name} = gl.getActiveUniform(p, i);
      u[name] = gl.getUniformLocation(p, name);
    }
    return {p, u};
  };
  return {
    gl, W, H, program,
    // A drawing (a canvas) as a texture whose first row is the lowest one.
    texture(source, small) {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
      for (const [k, v] of [["WRAP_S", "CLAMP_TO_EDGE"], ["WRAP_T", "CLAMP_TO_EDGE"], ["MAG_FILTER", "LINEAR"], ["MIN_FILTER", small ? "LINEAR_MIPMAP_LINEAR" : "LINEAR"]]) gl.texParameteri(gl.TEXTURE_2D, gl[`TEXTURE_${k}`], gl[v]);
      if (small) {
        gl.generateMipmap(gl.TEXTURE_2D);
        const sharp = gl.getExtension("EXT_texture_filter_anisotropic");
        if (sharp) gl.texParameterf(gl.TEXTURE_2D, sharp.TEXTURE_MAX_ANISOTROPY_EXT, 8);
      }
      return t;
    },
    use({p, u}, textures = {}, values = {}) {
      gl.useProgram(p);
      Object.entries(textures).forEach(([k, t], i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[k], i); });
      for (const [k, v] of Object.entries({uAlone: "alone" in layer.dataset ? 1 : 0, ...values})) if (u[k]) Array.isArray(v) ? gl[`uniform${v.length}f`](u[k], ...v) : gl.uniform1f(u[k], v);
    },
    // The whole frame, painted by the program in use.
    frame() {
      gl.bindVertexArray(empty);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    bare: () => gl.bindVertexArray(empty),
    // draw(t) for every second of the timeline the effect is on screen: a frame depends only on its second.
    clock(tl, a, b, draw) {
      const now = {t: a};
      draw(a);
      tl.fromTo(now, {t: a}, {t: b, duration: b - a, ease: "none", onUpdate: () => draw(now.t)}, a);
    }
  };
};
window.effectsGL.sheet = (w, h) => Object.assign(document.createElement("canvas"), {width: w, height: h});
window.effectsGL.ease = (() => {
  const part = (a, b, x) => Math.min(1, Math.max(0, (x - a) / (b - a)));
  return {
    part,
    smooth: (a, b, x) => { x = part(a, b, x); return x * x * (3 - 2 * x); },
    both: (a, b, x) => { x = part(a, b, x); return x < 0.5 ? 2 * x * x : 1 - (2 - 2 * x) ** 2 / 2; },
    out: (a, b, x) => 1 - (1 - part(a, b, x)) ** 3,
    in: (a, b, x) => part(a, b, x) ** 2
  };
})();
// The same series of numbers every time.
window.effectsGL.series = seed => () => {
  seed = seed + 0x6D2B79F5 | 0;
  let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
  return ((t ^ t >>> 14) >>> 0) / 4294967296;
};
