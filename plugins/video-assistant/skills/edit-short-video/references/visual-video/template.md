# The base template

`assets/visual-video/` is a complete HyperFrames project that follows the contract of the recipes (`references/hyperframes/cli.md`): the same root, `class="clip"` with `data-start`, `data-duration` and `data-track-index` on everything timed, one paused GSAP timeline, colors and fonts only through the tokens of `assets/brand.css`, and fonts loaded by the project's `assets/fonts/fonts.css`.

```
assets/visual-video/
  index.html            five example scenes: hook, source (arriving as an object), figure, steps (arriving from the side) and close
  hyperframes.json
  assets/brand.css      the brand tokens, filled with the values of the fictional example brand Crumb Theory
```

To start a piece, copy the folder to `social/<piece>/edit/project/`, replace the values of `assets/brand.css` with those of the workspace's `brand-guide/visual-identity.md`, copy `brand-guide/assets/fonts/fonts.css` (and the font files it points at) to `assets/fonts/`, and replace the example scenes with the scenes of the piece. The example text, figures and file names are invented; none of them stays in a real piece. Its backdrop and cards are scaffolding that shows the timing and the transitions, not the look: the scenes of the approved direction replace them ("The level" in `ideation.md`). The template carries no audio files: as copied, `verify-scenes.py` fails on it for lack of music, and passes once the bed of the piece is in place.

What the template's script reads from the markup, so the timing lives in one place:

| Attribute or class | On | Meaning |
|---|---|---|
| `class="scene clip"`, `data-start` | Each scene | When the scene starts. The first starts at 0; its own time runs to the start of the next one |
| `data-duration` | Each scene | Its own time plus the overlap of the next scene's transition (0.5 s from behind, 0.7 s to the side or as an object), during which the two change places; the last scene ends with the composition |
| `data-track-index` | Each scene | 3 and 2, alternating, so two scenes that overlap never share a track |
| `data-visual-seconds` | Each scene | Seconds its lead visual needs to act (0 when the scene has none). Required: `verify-scenes.py` adds it to the scene's reading time |
| `data-transition` | A scene after the first | How it arrives: absent (from behind), `"side"` or `"object"`. The scene that leaves is never faded: from behind it cuts after `CUT` seconds, as an object it cuts at once |
| `data-hold` | A scene that stays still for more than 3 s while it is read | Tells `check` that the stillness is deliberate (its `dead_stretch` warning) |
| `class="lead"` | The lead visual of a scene | The box an `"object"` transition lands on; without it, the element with `data-kind`. The previous scene's lead visual is where the morph starts, with its box and color |
| `data-word` | Each scene, with voice-over | Index, from 0 and counted across all segments of `cut.json`, of the first word of the scene's beat |
| `class="stage"` | The one child of a scene | The area a scene may fill: x 108 to 930 and y 210 to 1680, inside the safe zone and left of the button column. Its children are the scene's blocks and enter in order |
| `class="voiced"` | The root, with voice-over | Ends the stage at y 1240, above the subtitle |
| `class="read"` | A block | Text the viewer has to read; it counts toward the reading time. Blocks without it are glanced at |
| `class="words"` | A text block | Reveals word by word, and its `<em>` is the accent that lights up at the end of the chain. With `data-times="t t t"`, one composition time per word, each word appears at its time |
| `data-enter` | A block | How it enters: `plain` (the default), `wipe` (uncovered from left to right) or `focus`, for the one protagonist of the scene. Without a `focus` mark, the protagonist is the first `words` block |
| `data-at` | A block, with voice-over | Composition time at which the block enters, when it waits for a word |
| `data-act`, `data-kind` | The lead visual | Seconds after the scene starts at which it acts, and what it does: `count` (with `data-from` and `data-to`; it counts for 1.2 s and lands with a small scale hit), `strike`, `mark`, `check`, `fill` (a `.meter` with `data-value` from 0 to 1; it fills in 1.4 s) or `zoom` (a `.shot`, below) |
| `class="push"` | An image | A slow linear push to 105 % for the whole scene, for a photo in a `.card-img`. What is there to be read, such as a screenshot, stays still |

A real source, such as a news headline or a page, goes in a `.win` as a `.shot`: `<div class="win shot" data-kind="zoom" data-act="0.8" data-box="10 40 50 12"><div class="shot-in"><img src="assets/source.png"></div></div>`. The image is the page already cropped to the part that matters; `data-box` is the key sentence as x, y, width and height in percent of that image. At `data-act` a frame in the accent color marks the sentence and the rest of the page darkens; 0.3 s later the window zooms in until the sentence fills 90 % of its width (4 times at most) and reads at full size. Capture the page with headless Chrome at device scale 2 (`--headless=new --window-size=1200,1500 --force-device-scale-factor=2 --virtual-time-budget=8000 --screenshot=<png> <url>`), save it in the piece's `source/broll/`, and give the date of the source in a line of its own under the window.

The chain inside a scene: blocks enter one after the other, 0.28 s apart, only the protagonist from blurred to sharp, and a `words` block reveals a word every 0.11 s; the hook goes faster (0.15 s and 0.04 s). A scene that arrives from behind starts its chain 0.2 s in, one that arrives as an object 0.1 s in, and one that arrives from the side has its content already set. These are the template's defaults; `brand-guide/motion.md` can set others. A lead visual the template does not have (another object, a chart, a calendar whose days run and brake on a date, a lock that closes) is drawn in the same flat style (brand palette, rounded shapes, soft shadow), given a `data-kind` of its own and its action added to the `act` function (and, when its entry comes from what it is, a name of its own in `ENTER`), with class names the template does not already use: the template styles and animates its own classes (`.w`, `.lead`, `.mark`, `.frame`, `.shot`, `.meter`, `.push` and the rest), so a reused name picks up their look and their motion.

An effect of the catalog that takes the whole frame (`assets/effects/README.md`) is a scene of its own: an empty one, with only its `stage`, that starts and ends with the effect. Its `data-visual-seconds` is what it lasts minus 0.45 s, the entry of a scene. The effect comes in with a cut over the change of scene, and the next scene arrives as usual.

Tracks, the same convention as the recipes (`references/hyperframes/composition.md`) with three differences: there is no camera, so track 1 holds the voice-over (`#voice`), and the scenes alternate between tracks 3 and 2.

| Track | Content |
|---|---|
| 0 | Backdrop (`#backdrop`), the whole piece |
| 1 | Voice-over (`#voice`), when there is one |
| 2 and 3 | Scenes, alternating |
| 4 | Subtitles, with voice-over |
| 5 to 9 | Graphics that live outside a scene |
| 10 and 11 | SFX |
| 12 | Music |

`check` reports warnings that come with building the piece as one file: `nested_structure_needs_subcomposition` (a scene is a timed element with children), `timeline_track_too_dense` and, with voice-over, `line_unread` on subtitles, which follow speech and not reading time. Its layout samples can fall inside a transition, where two scenes overlap and one is halfway off the canvas: an overlap, occlusion or overflow note at such an instant is the transition, and is checked on a `snapshot` of that instant. Its `outside_safe_zone` warnings that name only TikTok or YouTube Shorts come from their narrower side margins: the stage follows the Instagram zone of `references/visual-system/zones.md`, and a piece made for those platforms narrows it. Anything else is reviewed.

## See also

- `references/visual-video/json-builder.md`: generating the project from JSON
- `references/visual-video/scenes.md`: what each scene shows
- `references/hyperframes/cli.md`: the composition contract
- `references/hyperframes/project.md`: tokens and fonts
