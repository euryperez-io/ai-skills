# Composition skeleton

```html
<!doctype html><html lang="en" data-resolution="portrait"><head><meta charset="UTF-8">
<meta name="viewport" content="width=1080, height=1920">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<link rel="stylesheet" href="assets/fonts/fonts.css">
<link rel="stylesheet" href="assets/brand.css">
<style>
*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:var(--bg)}
body{font-family:var(--font-text),Helvetica,Arial,sans-serif}
#cam{position:absolute;inset:0;transform-origin:50% 40%}
#cam video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="45" data-width="1080" data-height="1920" data-fps="30">
  <div id="cam"><video id="a-roll" class="clip" src="clip.mp4" playsinline data-start="0" data-duration="45" data-track-index="1" data-has-audio="true" data-volume="1"></video></div>
  <!-- layers -->
</div>
<script>
var tl = gsap.timeline({paused:true});
/* animations */
window.__timelines = window.__timelines || {}; window.__timelines["main"] = tl;
</script></body></html>
```

Set `lang` to the language of the piece. Every visible layer is a `.clip` with its time window; GSAP animates within that window. Two clips on the same track never overlap in time. A visual video does not start from this skeleton but from the base template in `assets/visual-video/`, which has no `#cam` and no `#a-roll` (`references/visual-video/template.md`). Track convention, the same in every recipe:

| Track | Content |
|---|---|
| 0 | Background behind the creator (brand background or context b-roll) |
| 1 | Camera (`#a-roll`); in a visual video, the voice-over (`#voice`) |
| 2 | The creator's cutout; in a visual video, the second, fourth and every even scene |
| 3 | B-roll (full screen, picture in picture); in a visual video, the first, third and every odd scene |
| 4 | Subtitles |
| 5 to 9 | Headlines, labels, windows and other graphics |
| 10 and 11 | SFX (11 for a sound that overlaps another) |
| 12 | Music |

## See also

- `references/hyperframes/project.md`: what the project folder holds
- `references/hyperframes/text.md`: subtitles and headlines
- `references/hyperframes/camera.md`: punch-ins with sound
- `references/hyperframes/traps.md`: composition and GSAP traps
