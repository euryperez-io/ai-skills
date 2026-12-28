# Composition and GSAP traps

Composition traps:

- What is placed as a sub-composition (`data-composition-src`) is painted above the elements of the root composition, even if they have a higher `z-index`. To make something from a sub-composition pass behind a text in the root (objects falling next to the hook headline), mask the host with a gradient (`mask-image: linear-gradient(...)`) that makes it appear below the text; do not rely on `z-index`.
- Two layers of the same take clipped at the same edge (the camera card and the cut-out head that sticks out of it) leave a light 1 px line across the face when the frame is scaled (a push-in or a zoom hit): clip the head layer 2 or 3 px below the edge so the two overlap; their pixels are the same, so the overlap does not show.
- Text typed letter by letter into a field: letters hidden with `opacity` already take their width, so the text cursor shows in the middle of the empty field. Hide them with `display: none` and show each one with `tl.set(el, { display: "inline" }, t)`; the cursor then starts at the beginning and moves with the text.
- The host of a sub-composition never carries an `id` that also exists inside it (a host `id="chart"` for a composition with its own `#chart`): `getElementById` returns the host, and every position measured against it comes out shifted. Prefix the hosts (`h-<composition>`).
- Sub-compositions inherit the global styles of `index.html` (for example `* { box-sizing: border-box }`): a card with padding ends up narrower than when it was built on its own. Review every element inside the final composition, never alone.
- A graphic's texts use the brand fonts loaded by `assets/fonts/fonts.css`. A system font (`-apple-system`, SF Pro) does not exist in the render engine: it is replaced by a wider one and the text overflows its box.
- A graphic placed with `scale()` shrinks its text: the size that counts is the on-screen one, after scaling, and it is the one `scripts/check-text-size.py` measures.
- A glow placed inside an element that has `filter: drop-shadow(...)` may not be painted: put the glow as a sibling behind it.
- An exit that animates `filter: blur()` on an element with a CSS `drop-shadow` replaces the shadow, which vanishes at once: write both in the exit value (`blur(8px) drop-shadow(...)`) or put shadow and blur on different elements.
- Text stacked on purpose (an extruded letter built from extrusion, face and shine copies) carries `data-layout-allow-overlap` and `data-layout-allow-occlusion`, or `check` reports it as covered text.
- An SVG stroke drawn with `strokeDashoffset` and `stroke-linecap: round` shows a dot at its end before it starts: keep it at opacity 0 until its tween begins. A radial mask driven by a custom property (`--r`) that starts at 0 already paints its soft edge: start it at minus the edge width.
- A subtitle never starts before its take: Whisper often places the first word before the cut. While a key phrase covers a line, that whole line goes without subtitle, so no loose word is left.

GSAP traps in HyperFrames:

- A clip's `data-duration` covers its exit animation; otherwise the exit is cut and the element disappears abruptly.
- A `fromTo` that starts late on an element that already has another tween carries `immediateRender: false`, so it does not overwrite the previous state.
- Shakes with absolute values that return to 0 (`x` from 0 to 8, -6, 3 and 0), never relative ones like `'+=8'`: a relative value accumulates when the render jumps along the timeline.
- Counters with `font-variant-numeric: tabular-nums` and `white-space: nowrap`.
- A full-screen overlay that starts visible triggers a lint error: its initial state goes inside the `fromTo`, not in the CSS.
- Positions are computed once when the composition loads, never with `getBoundingClientRect()` during a tween, and before creating any tween: a `fromTo` paints its start state at once (scale, `y`), so measuring after it gives shifted positions. When they depend on text, build inside `document.fonts.ready` and register the timeline at the end.
- A function-based value that reads the element's current style (`opacity: (i, el) => el.style.opacity`) gets the start state the `fromTo` already applied: keep the target in a `data-` attribute.
- `clipPath` is always animated with `fromTo`, with both strings written whole in the same form (`inset(1115px 0px 0px 0px round 80px 80px 0px 0px)` to `inset(0px 0px 0px 0px round 0px 0px 0px 0px)`). A `to` starts from the value GSAP reads back from the browser, not from the string in the style, and the two do not interpolate as written: a split view card that grows to full camera stops about 10 px short and leaves a strip of the background.
- An element that GSAP moves or scales with `to` or `set` has no `transform` in its CSS (a `translate(-50%,-50%)` that centers it, a `scale` at rest): GSAP replaces the whole CSS transform, and `check` fails with `gsap_css_transform_conflict`. Write that start state in a `fromTo` (`xPercent:-50,yPercent:-50`, `scale`) and leave `transform` out of the element's CSS; `transform-origin` stays.

## See also

- `references/hyperframes/render.md`: `check` and the render problems
- `references/hyperframes/composition.md`: the base composition
