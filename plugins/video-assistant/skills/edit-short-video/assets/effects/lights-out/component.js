// lights-out: the room goes dark, a light from above stays on the speaker and the words light up. Placed by scripts/effects.py.
(window.effects = window.effects || {})["lights-out"] = function (id, p, tl) {
  const back = document.getElementById(id), front = document.getElementById(`${id}-front`);
  const add = (parent, cls, css, text) => {
    const el = document.createElement("div");
    el.className = cls;
    Object.assign(el.style, css);
    if (text !== undefined) for (const c of text) {
      const l = document.createElement("span");
      l.className = "l";
      l.textContent = c;
      el.append(l);
    }
    parent.append(el);
    return el;
  };
  const {start: a, end: b, leave, head: h} = p, night = v => `color-mix(in srgb,color-mix(in srgb,var(--bg) 58%,#000) ${Math.round(v * 100)}%,transparent)`;
  for (const root of [back, front]) root.style.setProperty("--fx-weight", p.weight);

  // Behind the speaker: the dark room, the beam in its air and the light it leaves on the wall.
  const dark = add(back, "dark", {background: `radial-gradient(${h.w * 1.5}px ${h.h * 1.7}px at ${h.x}px ${h.y}px,${night(p.dim - 0.1)},${night(p.dim)})`});
  const lamp = h.x + p.lamp * 420, air = add(back, "air", {});
  const beam = add(air, "beam", {
    clipPath: `polygon(${lamp + 30}px -120px,${lamp + 150}px -120px,${h.x + h.w * 0.95 + 60}px ${h.chin + h.h * 1.6}px,${h.x - h.w * 0.95 + 60}px ${h.chin + h.h * 1.6}px)`,
    background: `linear-gradient(180deg,color-mix(in srgb,var(--light) 46%,transparent),color-mix(in srgb,var(--light) 17%,transparent) ${h.y + 60}px,transparent ${h.chin + h.h * 1.4}px)`});
  const pool = add(back, "pool", {left: `${h.x - h.w * 1.35}px`, top: `${h.y - h.h * 1.15}px`, width: `${h.w * 2.7}px`, height: `${h.h * 2.3}px`,
    background: "radial-gradient(closest-side,color-mix(in srgb,var(--light) 20%,transparent),color-mix(in srgb,var(--accent) 9%,transparent) 55%,transparent)"});

  // In front: the light does not reach the body, and the side of the face away from the lamp loses a little.
  const reach = Math.min(230, h.h * 0.55);
  const shade = add(front, "shade", {background:
    `linear-gradient(180deg,transparent ${h.chin - h.h * 0.04}px,${night(0.46)} ${h.chin + reach * 0.35}px,${night(0.84)} ${h.chin + reach}px,${night(0.93)} 100%),`
    + `radial-gradient(${h.w * 0.75}px ${h.h * 0.7}px at ${h.x - p.lamp * h.w * 0.62}px ${h.y + h.h * 0.12}px,${night(0.34)},${night(0.2)} 45%,transparent)`});

  const drawn = [], glows = [];
  if (p.where) {
    const root = p.where === "behind" ? back : front;
    const top = p.lines[0].top, foot = p.lines.at(-1).top + p.size;
    // In front, the glow stops under the chin: the only light on the face is the lamp's.
    const air = add(root, "glow", p.where === "below" ? {maskImage: `linear-gradient(180deg,transparent ${h.chin + 4}px,#000 ${h.chin + 90}px)`} : {});
    glows.push(add(air, "halo", {left: "-60px", top: `${top - p.size * 1.5}px`, width: "1200px", height: `${foot - top + p.size * 3}px`,
      background: "radial-gradient(closest-side,rgba(var(--accent-rgb),.34),rgba(var(--accent-rgb),.1) 55%,transparent)"}));
    // What the letters light: the chest under the ones in front, the shoulders under the ones behind.
    if (p.where === "below") glows.push(add(air, "halo", {left: `${h.x - 330}px`, top: `${h.chin - h.h * 0.2}px`, width: "660px", height: `${h.h * 0.55}px`,
      background: "radial-gradient(closest-side,rgba(var(--accent-rgb),.2),transparent)"}));
    for (const l of p.lines) {
      const put = (cls, x, y) => add(root, `line ${cls}`, {left: `${l.left + x}px`, top: `${l.top + y}px`, fontSize: `${p.size}px`}, l.text);
      const deep = Math.max(5, Math.round(p.size * 0.07)), parts = [];
      for (let i = deep; i > 0; i--) parts.push(put("edge", -p.lamp * i * 0.35, i));
      const lit = put("lit", 0, 0);
      lit.dataset.read = "lit";
      drawn.push([...parts, lit]);
    }
  }

  tl.fromTo([dark, shade], {opacity: 0}, {opacity: 1, duration: 0.2, ease: "power3.out"}, a);
  tl.fromTo([air, pool], {opacity: 0}, {opacity: 1, duration: 0.3, ease: "power2.out"}, a + 0.1);
  tl.fromTo(beam, {rotation: p.lamp * 2.4, transformOrigin: `${lamp + 90}px -120px`}, {rotation: -p.lamp * 1.6, transformOrigin: `${lamp + 90}px -120px`, duration: b - a, ease: "sine.inOut"}, a);
  // The letters go on once, as a lamp does: they never blink.
  drawn.forEach((parts, i) => tl.fromTo(parts, {opacity: 0}, {opacity: 1, duration: 0.14, ease: "power2.out"}, p.on - 0.16 + i * 0.02));
  if (glows.length) {
    tl.fromTo(glows, {opacity: 0}, {opacity: 1, duration: 0.3, ease: "power2.out"}, p.on - 0.12);
    tl.fromTo(glows, {scale: 0.86}, {scale: 1.06, duration: Math.max(0.3, b - p.on + 0.12), ease: "sine.out"}, p.on - 0.12);
  }
  if (b > leave) tl.fromTo([back, front], {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.inOut", immediateRender: false}, leave);
};
