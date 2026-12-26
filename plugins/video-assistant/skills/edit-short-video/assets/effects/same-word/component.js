// same-word: real headlines pile up and the word they share stays still, marked. Placed by scripts/effects.py.
(window.effects = window.effects || {})["same-word"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, box, mark, cards} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  // Every card turns around the word: that is what keeps it still while the rest changes.
  const still = {x: mark.x + mark.w / 2, y: mark.y + mark.h / 2};
  root.style.perspectiveOrigin = `${box.x + still.x}px ${box.y + still.y}px`;
  const place = l => ({left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, transform: "translateZ(1px)"});
  const piles = cards.map((c, i) => {
    const el = add(root, "card", {left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px`, transformOrigin: `${still.x}px ${still.y}px`});
    const cast = add(el, "cast", {transform: "translate3d(8px,26px,-20px)"});
    for (let z = p.depth; z > 0; z -= 2) add(el, "thick", {transform: `translateZ(${-z}px)`});
    add(el, "front", {});
    const print = add(el, "", {inset: 0, transformStyle: "preserve-3d"});
    for (const l of c.head) add(print, "line small", place(l), l.text).dataset.read = `card-${i}`;
    add(print, "rule", {left: `${p.pad}px`, right: `${p.pad}px`, top: `${p.rule}px`, transform: "translateZ(1px)"});
    for (const l of c.before) add(print, "line", place(l), l.text).dataset.read = `card-${i}`;
    add(print, "mark", {left: `${mark.x}px`, top: `${mark.y}px`, width: `${mark.w}px`, height: `${mark.h}px`, transform: "translateZ(1px)"});
    add(print, "line word", {...place(c.word), transform: "translateZ(2px)"}, c.word.text).dataset.read = `card-${i}`;
    for (const l of c.after) add(print, "line", place(l), l.text).dataset.read = `card-${i}`;
    return {el, cast, print, ...c};
  });
  piles.forEach((c, i) => {
    const drop = p.drop, from = i ? c.at - drop : a, side = i % 2 ? 1 : -1;
    tl.fromTo(c.el, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.01}, from);
    tl.fromTo(c.el, {z: 380, rotationX: 24 * side, rotationZ: c.tilt}, {z: 0, rotationX: 0, rotationZ: c.tilt, duration: i ? drop : c.at - a, ease: "power2.in"}, from);
    tl.fromTo(c.cast, {opacity: 0.1}, {opacity: 0.5, duration: i ? drop : c.at - a, ease: "power2.in"}, from);
    // Under the next one only the paper is left. Opacity and not autoAlpha: inside a card still hidden, autoAlpha takes the print as hidden too.
    if (i < piles.length - 1) tl.fromTo(c.print, {opacity: 1}, {opacity: 0, duration: 0.01, immediateRender: false}, piles[i + 1].at);
  });
  const light = add(piles[piles.length - 1].print, "light", {left: `${mark.x}px`, top: `${mark.y}px`, width: `${mark.w}px`, height: `${mark.h}px`, transform: "translateZ(1.5px)"});
  tl.fromTo(add(light, "sheen", {}), {left: "-40%"}, {left: "130%", duration: 0.7, ease: "power1.inOut"}, piles[piles.length - 1].at + 0.05);
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 50 * p.away, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
