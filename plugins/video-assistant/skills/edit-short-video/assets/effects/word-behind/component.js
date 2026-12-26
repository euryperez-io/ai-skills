// word-behind: a word with thickness and light that rises from behind the speaker's head. Placed by scripts/effects.py.
(window.effects = window.effects || {})["word-behind"] = function (id, p, tl) {
  const root = document.getElementById(id);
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
  root.style.setProperty("--fx-weight", p.weight);
  const face = p.tone === "accent" ? "var(--accent)" : "var(--text)";
  const edge = p.tone === "accent" ? "color-mix(in srgb,var(--accent) 52%,#000)" : "color-mix(in srgb,var(--accent) 88%,#000)";
  const head = p.head;                     // the speaker's head, in canvas pixels: it casts its shadow on the letters
  const midY = (p.lines[0].top + p.lines.at(-1).top + p.size) / 2;

  const dim = add(root, "dim", {background: `radial-gradient(1300px 1050px at 50% ${midY}px,rgba(var(--bg-rgb),${p.dim}),rgba(var(--bg-rgb),${Math.min(0.86, p.dim + 0.2)}))`});
  const halo = add(root, "halo", {left: `${head.x - 760}px`, top: `${midY - 520}px`, width: "1520px", height: "1040px",
    background: "radial-gradient(closest-side,rgba(var(--accent-rgb),.62),rgba(var(--accent-rgb),.2) 48%,transparent)"});
  const rig = add(root, "rig", {transformOrigin: `540px ${midY + p.size}px`});
  const line = (cls, l, css, read) => {
    const el = add(rig, `line ${cls}`, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${p.size}px`, ...css}, l.text);
    if (read) el.dataset.read = "behind";
    return el;
  };
  const faces = [];
  for (const l of p.lines) {
    line("shade", l, {transform: `translate3d(${p.size * 0.07}px,${p.size * 0.16}px,-90px) scale(1.02)`});
    for (let i = p.depth; i > 0; i -= 2)
      line("edge", l, {color: `color-mix(in srgb,${edge} ${Math.round(100 - 55 * i / p.depth)}%,#000)`, transform: `translate3d(0,${i * 0.22}px,${-i}px)`});
  }
  // The light is painted on the box of the line: it grows upwards and downwards to reach accents, tildes and descenders.
  const pad = Math.round(p.size * 0.4), full = p.size + 2 * pad;
  for (const l of p.lines) {
    const el = line("face", l, {
      top: `${l.top - pad}px`, padding: `${pad}px 0`,
      backgroundImage: `radial-gradient(${head.r * 1.25}px ${head.r * 1.15}px at ${head.x - l.left}px ${head.y - l.top + pad}px,rgba(var(--bg-rgb),.6) 58%,transparent),`
        + "linear-gradient(104deg,transparent 40%,rgba(255,255,255,.9) 50%,transparent 60%),"
        + `linear-gradient(180deg,color-mix(in srgb,${face} 88%,#fff) ${pad + p.size * 0.18}px,${face} ${pad + p.size * 0.52}px,color-mix(in srgb,${face} 74%,var(--accent)) ${pad + p.size * 1.05}px)`,
      backgroundSize: `100% ${full}px,300% ${full}px,100% ${full}px`, backgroundRepeat: "no-repeat"}, true);
    faces.push(el);
  }

  const {start: a, end: b, settle, leave} = p;
  tl.fromTo(dim, {opacity: 0}, {opacity: 1, duration: 0.35, ease: "power2.out"}, a);
  tl.fromTo(rig, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.1}, a);
  tl.fromTo(rig, {y: p.travel, rotationX: -38, z: -260}, {y: 0, rotationX: 0, z: 0, duration: settle - a, ease: "back.out(1.2)"}, a);
  tl.fromTo(rig, {rotationY: -p.sway}, {rotationY: p.sway * 0.7, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(halo, {opacity: 0, scale: 0.6}, {opacity: 1, scale: 1, duration: 0.5, ease: "power2.out"}, a + 0.2);
  faces.forEach((el, i) => tl.fromTo(el, {backgroundPosition: "0 0,115% 0,0 0"}, {backgroundPosition: "0 0,-15% 0,0 0", duration: 1, ease: "power1.inOut"}, a + 0.45 + i * 0.12));
  tl.fromTo(rig, {y: 0, rotationX: 0}, {y: p.travel, rotationX: 30, duration: b - leave, ease: "power3.in", immediateRender: false}, leave);
  tl.fromTo([dim, halo], {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
