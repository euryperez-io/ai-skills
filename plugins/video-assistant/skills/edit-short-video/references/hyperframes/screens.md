# Screen and document recipes

## Floating screenshot and window

```css
.win{position:absolute;left:100px;top:980px;width:880px;background:var(--code-bg,var(--ink));border:3px solid rgba(255,255,255,.14);border-radius:22px;box-shadow:0 30px 60px rgba(0,0,0,.35);overflow:hidden;opacity:0}
.bar{height:46px;background:var(--ink);display:flex;align-items:center;gap:10px;padding-left:20px}.bar i{width:16px;height:16px;border-radius:50%;background:var(--light);opacity:.5;display:block}
.code{padding:18px 26px;font:500 38px/1.5 var(--font-mono,monospace);color:var(--light)}.code div{white-space:pre}
.code .hl{background:rgba(var(--accent-rgb),.18);box-shadow:inset 8px 0 0 var(--accent);margin:0 -26px;padding:0 26px 0 18px}.code .faded{opacity:.45}
```
Entry `fromTo {opacity:0,y:30,scale:.96} {opacity:1,y:0,scale:1,duration:.4,ease:'power3.out'}` with whoosh; exit 200 ms. For a real screenshot, `<img>` inside `.win` without `.bar`, cropped to the relevant region and exported at 2x. The `.code` rules are for pieces that show code, a command or data in lines (one `<div>` per line, `.hl` on the line being discussed, `.faded` on the rest); they use the optional tokens `--code-bg` and `--font-mono`.

## Dynamic zoom into the screen

Wrap camera and window in `#scene` with `transform-origin` at the center of the window (x = left + width/2, y = top + height/2).

```js
var k = (1080 - 24) / 880;   // the window fills the width; never cuts text
tl.to('#scene',{scale:k,duration:0.7,ease:'power3.inOut'},1.2);      // whoosh at 1.15
// tick on the highlighted line: the accent at 18 % and 45 % (GSAP interpolates literal colors, so write the brand accent's RGB)
tl.fromTo('#hl',{backgroundColor:'rgba(194,59,90,0.18)'},{backgroundColor:'rgba(194,59,90,0.45)',duration:0.15,yoyo:true,repeat:1},1.95);
tl.to('#scene',{scale:1,duration:0.6,ease:'power3.inOut'},3.0);      // lower whoosh at 2.95
```

## Magnifier on a sentence of a document

To highlight a sentence of a letter, a screen or a page that is seen in a shot, only that sentence grows in place: a window the size of its line or band, with its tilt and a soft shadow, shows the same video enlarged up to the native resolution of the camera (never more), and the rest of the shot darkens slightly. No drawn lens, ring or handle and no round area that also enlarges the surrounding text. When the document moves in the hand, the sentence is tracked frame by frame with template matching (OpenCV `matchTemplate` on two pieces of the sentence, its start and its end, taken from one reference frame), which gives its center, its angle and its scale; smoothed with a 7-frame average, they drive the window (position, rotation and scale) and the enlarged video inside it (inverse rotation and the magnification around the window center) in steps of 1/15 s. What must be hidden in the same document (a sponsor, personal data) is covered with the same video blurred, tracked with the same data, so it stays hidden from the first frame of the shot.

## Parallax (continuous, no jump)

```css
#persp{position:absolute;inset:0;perspective:1800px}
#card{position:absolute;left:110px;top:1010px;width:860px;transform-style:preserve-3d;opacity:0}
#layerb{position:absolute;left:-40px;top:-60px;width:860px;height:560px;border-radius:26px;background:var(--ink);opacity:.9;transform:translateZ(-140px)}
```
```js
tl.set('#layerb',{x:-70},0); tl.set('#label',{x:0},0);               // initial positions set at 0
tl.fromTo('#card',{opacity:0,y:40},{opacity:1,y:0,duration:0.5,ease:'power3.out'},0.4);
tl.fromTo('#card',{rotateY:-18,rotateX:7},{rotateY:-5,rotateX:3,duration:3.5,ease:'none'},0.4);  // a single linear drift
tl.to('#layerb',{x:-10,duration:3.5,ease:'none'},0.4); tl.to('#label',{x:22,duration:3.5,ease:'none'},0.4);
```
The initial positions of the layers are set at second 0 and the drift is a single curve: setting them at the moment the drift starts makes the layers jump.

## See also

- `references/visual-system/broll.md`: b-roll and screenshots
- `references/visual-system/showpiece-effects.md`: the quota of zooms and parallax
- `references/visual-system/generated-scenes.md`: screens and documents built instead of recorded
