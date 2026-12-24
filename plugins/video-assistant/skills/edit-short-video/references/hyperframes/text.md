# Text recipes

## Subtitles

```html
<div id="cap-3" class="cap clip" data-start="6.2" data-duration="1.9" data-track-index="4">the <span class="k">biggest hit</span> of the day</div>
```
```css
.cap{position:absolute;left:50%;transform:translateX(-50%);bottom:530px;max-width:880px;background:rgba(var(--bg-rgb),.80);color:var(--text);border-radius:24px;padding:18px 38px;font:700 64px/1.1 var(--font-text);text-align:center;white-space:nowrap;opacity:0}
.k{color:var(--accent)}
```
```js
document.querySelectorAll('.cap').forEach(function(el){var s=+el.dataset.start,d=+el.dataset.duration;
  tl.fromTo(el,{opacity:0,y:8},{opacity:1,y:0,duration:0.12,ease:'power2.out'},s);
  tl.to(el,{opacity:0,duration:0.1,ease:'power2.in'},s+d-0.1);});
```
`bottom:530px` puts the bottom edge of the box at y 1390, the default position of `references/visual-system/subtitles.md` (a one-line box at 64 px is about 106 px tall, so it runs from about y 1284 to 1390). Generate the blocks from the `words` of `cut.json`: group 2 to 4 words, breaking at pauses longer than 250 ms and at punctuation, without one-word blocks; each block starts at the first word (never before the `start` of its segment) and ends at the end of the last one; mark the key word with `<span class="k">`. A block that does not fit on one line is split into two blocks, never into two lines.

## Beat headline

```html
<div id="headline-1" class="headline clip" data-start="0" data-duration="4.5" data-track-index="5">Only <span>3</span><br>ingredients</div>
```
```css
.headline{position:absolute;left:108px;top:300px;font:700 118px/1.02 var(--font-display);color:var(--text);text-shadow:0 6px 0 rgba(var(--bg-rgb),.6);opacity:0}.headline span{color:var(--accent)}
```
```js
tl.fromTo('#headline-1',{opacity:0,y:30},{opacity:1,y:0,duration:0.4,ease:'power3.out'},0.1);
tl.to('#headline-1',{opacity:0,y:-16,duration:0.2,ease:'power2.in'},4.3);
```

## Label

```css
.label{position:absolute;color:var(--text);font:700 44px/1.1 var(--font-text);text-shadow:0 2px 3px rgba(var(--bg-rgb),.9),0 0 22px rgba(var(--bg-rgb),.75);opacity:0}
.label b{color:var(--accent)}
```
This is the plain version, typography with a shadow. The material and the entry come from the visual world of the piece ("Headlines, labels and text" in `references/visual-system/on-screen-text.md`): a price tag swings in, a stamp lands, a line is written. For the plain one, entry `fromTo {opacity:0,y:10} {opacity:1,y:0,duration:.3,ease:'power3.out'}` and exit of 180 ms `power2.in`.

## Giant typography

```css
#dim{position:absolute;inset:0;background:rgba(var(--bg-rgb),.78);opacity:0}
#giant{position:absolute;left:0;right:0;top:560px;text-align:center;font:700 440px/1 var(--font-display);color:var(--accent);letter-spacing:-12px;opacity:0}
#giant2{position:absolute;left:0;right:0;top:1010px;text-align:center;font:700 120px/1 var(--font-display);color:var(--text);opacity:0}
```
```js
tl.to('#dim',{opacity:1,duration:0.3,ease:'power2.out'},1.0);
tl.fromTo('#giant',{opacity:0,scale:0.96},{opacity:1,scale:1,duration:0.4,ease:'power3.out'},1.0);   // low hit at 1.0
tl.fromTo('#giant2',{opacity:0,y:20},{opacity:1,y:0,duration:0.35,ease:'power3.out'},1.1);
tl.to(['#giant','#giant2'],{opacity:0,scale:1.02,duration:0.2,ease:'power2.in'},2.9);
tl.to('#dim',{opacity:0,duration:0.25,ease:'power2.in'},2.95);
```

## See also

- `references/visual-system/subtitles.md`: the subtitle rules
- `references/visual-system/on-screen-text.md`: which texts go in
- `references/visual-system/typography.md`: the type scale
- `references/hyperframes/traps.md`: a subtitle before its take, key phrases over a line
