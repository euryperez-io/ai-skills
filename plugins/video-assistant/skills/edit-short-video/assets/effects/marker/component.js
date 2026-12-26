// marker: a marker pen circles, underlines or points at something on screen and leaves its ink. Placed by scripts/effects.py.
// It writes no text: check-effect.py looks for its stroke, and at what it marks.
(window.effects = window.effects || {})["marker"] = function (id, p, tl) {
  const root = document.getElementById(id);
  const {start: a, end: b, leave, strokes, side} = p;
  root.style.setProperty("--fx-ink", p.tone === "accent" ? "var(--accent)" : "var(--light)");
  root.style.perspectiveOrigin = `540px ${p.eye}px`;
  const NS = "http://www.w3.org/2000/svg";
  const make = (parent, tag, attrs) => {
    const el = document.createElementNS(NS, tag);
    for (const k in attrs) el.setAttribute(k, attrs[k]);
    parent.append(el);
    return el;
  };
  const add = (parent, cls, css) => {
    const el = document.createElement("div");
    el.className = cls;
    Object.assign(el.style, css);
    parent.append(el);
    return el;
  };
  const svg = make(root, "svg", {viewBox: "0 0 1080 1920"}), defs = make(svg, "defs", {}), ink = make(svg, "g", {});
  const line = pts => pts.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join("");
  // The edge of a stroke whose width changes: up one side of its line and back down the other.
  const edge = pts => {
    const up = [], down = [];
    pts.forEach(([x, y, w], i) => {
      const [x0, y0] = pts[Math.max(0, i - 1)], [x1, y1] = pts[Math.min(pts.length - 1, i + 1)];
      const d = Math.hypot(x1 - x0, y1 - y0) || 1, nx = -(y1 - y0) / d * w / 2, ny = (x1 - x0) / d * w / 2;
      up.push([(x + nx).toFixed(1), (y + ny).toFixed(1)]);
      down.unshift([(x - nx).toFixed(1), (y - ny).toFixed(1)]);
    });
    return `${line([...up, ...down])}Z`;
  };
  strokes.forEach((s, i) => {
    const mask = make(defs, "mask", {id: `${id}-m${i}`, maskUnits: "userSpaceOnUse", x: 0, y: 0, width: 1080, height: 1920});
    const cut = make(mask, "path", {class: "cut", d: line(s.points), pathLength: 100, "stroke-dasharray": "100 200", "stroke-width": p.width * 1.9});
    const g = make(ink, "g", {mask: `url(#${id}-m${i})`});
    make(g, "path", {class: "fall", d: edge(s.points), transform: "translate(5 10)"});
    make(g, "path", {class: "ink", d: edge(s.points)});
    // The ink gathers at one edge and shines along the other.
    make(g, "path", {class: "deep", d: line(s.points), "stroke-width": p.width * 0.16, transform: `translate(${p.width * 0.2} ${p.width * 0.26})`});
    make(g, "path", {class: "wet", d: line(s.points), "stroke-width": p.width * 0.13, transform: `translate(${-p.width * 0.16} ${-p.width * 0.24})`});
    tl.fromTo(cut, {strokeDashoffset: 103}, {strokeDashoffset: 0, duration: s.duration, ease: "none"}, s.at);
    tl.fromTo(g, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.01}, s.at);
  });

  // The pen: its tip is the point 0,0 of the element and its body goes away from the speaker's face.
  const lean = side > 0 ? 146 : 34;
  const shade = add(root, "shade", {}), pen = add(root, "pen", {});
  add(shade, "", {left: "-20px", top: "-430px", width: "40px", height: "400px", borderRadius: "20px", transformOrigin: "20px 430px", transform: `rotate(${lean + (side > 0 ? -9 : 9)}deg)`});
  const body = add(pen, "", {left: "0", top: "0", transform: `rotate(${lean}deg)`});
  add(body, "nib", {left: "-9px", top: "-34px", width: "18px", height: "36px", clipPath: "polygon(0 0,100% 0,82% 100%,30% 86%)"});
  add(body, "collar", {left: "-21px", top: "-84px", width: "42px", height: "52px", clipPath: "polygon(0 0,100% 0,74% 100%,26% 100%)"});
  add(body, "barrel", {left: "-26px", top: "-330px", width: "52px", height: "248px", borderRadius: "8px"});
  add(body, "band", {left: "-26px", top: "-150px", width: "52px", height: "42px"});
  add(body, "band", {left: "-27px", top: "-392px", width: "54px", height: "76px", borderRadius: "22px 22px 6px 6px"});
  const first = strokes[0], last = strokes[strokes.length - 1], both = [pen, shade];
  const from = first.points[0], to = last.points[last.points.length - 1], out = {x: 260, y: 620 * side};
  tl.fromTo(both, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.02}, first.at - 0.18);
  tl.fromTo(pen, {x: from[0] + out.x, y: from[1] + out.y, z: 260}, {x: from[0], y: from[1], z: 0, duration: 0.18, ease: "power2.out"}, first.at - 0.18);
  tl.fromTo(shade, {x: from[0] + out.x + 90, y: from[1] + out.y + 60}, {x: from[0] + 6, y: from[1] + 10, duration: 0.18, ease: "power2.out"}, first.at - 0.18);
  strokes.forEach((s, i) => {
    const before = i && strokes[i - 1];
    if (before) {
      const end = before.points[before.points.length - 1], t = before.at + before.duration;
      tl.fromTo(pen, {x: end[0], y: end[1]}, {x: s.points[0][0], y: s.points[0][1], duration: s.at - t, ease: "none", immediateRender: false}, t);
      tl.fromTo(shade, {x: end[0] + 6, y: end[1] + 10}, {x: s.points[0][0] + 6, y: s.points[0][1] + 10, duration: s.at - t, ease: "none", immediateRender: false}, t);
    }
    for (let n = 1; n < s.points.length; n++) {
      const [x0, y0] = s.points[n - 1], [x1, y1] = s.points[n], step = s.duration * (s.along[n] - s.along[n - 1]), t = s.at + s.duration * s.along[n - 1];
      tl.fromTo(pen, {x: x0, y: y0}, {x: x1, y: y1, duration: step, ease: "none", immediateRender: false}, t);
      tl.fromTo(shade, {x: x0 + 6, y: y0 + 10}, {x: x1 + 6, y: y1 + 10, duration: step, ease: "none", immediateRender: false}, t);
    }
  });
  const done = last.at + last.duration;
  tl.fromTo(pen, {x: to[0], y: to[1], z: 0}, {x: to[0] + out.x, y: to[1] + out.y, z: 260, duration: 0.24, ease: "power2.in", immediateRender: false}, done + 0.04);
  tl.fromTo(shade, {x: to[0] + 6, y: to[1] + 10}, {x: to[0] + out.x + 90, y: to[1] + out.y + 60, duration: 0.24, ease: "power2.in", immediateRender: false}, done + 0.04);
  tl.fromTo(both, {autoAlpha: 1}, {autoAlpha: 0, duration: 0.02, immediateRender: false}, done + 0.28);
  if (b > leave) tl.fromTo(root, {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
