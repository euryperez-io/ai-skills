# Effects

Closed effects for a moment of a vertical HyperFrames composition. The piece gives only the values (a word, two ideas, the figures and their source); the effect brings its own light, depth, timing and limits, and takes colors and fonts from the project's brand tokens. `references/visual-system/showpiece-effects.md` says when one is offered and what it never replaces.

Over the shot, most of them with the speaker on camera:

| Effect | For | Layer |
|---|---|---|
| `word-behind` | the word a sentence hangs on: it rises with thickness and light from behind the speaker's head | between the camera and the speaker's cutout |
| `strike-replace` | an idea the video denies and the one that replaces it: solid plates, a bar that strikes the first out | in front, clear of the face |
| `real-chart` | figures the voice gives that are understood better side by side: two to five of them with their source, as lit columns on a floor, to scale from zero | in front, the whole frame or the space above the head |
| `live-checklist` | steps or conditions said one by one: solid rows with an empty socket, and a mark that drops into each one when it is said | in front, clear of the face |
| `stamp` | a verdict on an idea or on something already on screen: a stamp comes down, hits it and leaves its ink | in front, on what it judges |
| `lights-out` | a question or a sentence that changes the tone: the room goes dark, a light stays on the speaker and the words light up | on both sides of the speaker |
| `color-punch` | the strongest sentence of the video, once: the accent color floods the room, the speaker stays in black and white, a giant word stands behind | on both sides of the speaker |
| `logo-link` | two to five brands named in one sentence: their official logos on solid cards, joined by a lit cable | on both sides of the speaker |
| `marker` | one thing the voice names among several on screen: a pen circles it, underlines it or points at it, and leaves its ink | in front, on what it marks |
| `before-after` | two states of the same thing with a real clip of each: a lit curtain sweeps from the first to the second and stops halfway | in front, clear of the face |
| `tier-list` | things the script sorts into levels by the speaker's own opinion, and only then: each flies to its level of a lit board that says it is an opinion | in front, the whole frame by default |
| `same-word` | something that was in the news: real headlines pile up, each with its outlet and date, and the word they share stays still. Never proposed: only when the user asks for it | in front, clear of the face |
| `progress-line` | real steps in order or real dates, said one by one: a light runs along a groove and lights each stop when it is said | in front, clear of the face, or the whole frame |
| `receipt` | what something costs or saves when it comes from adding up two to five real amounts: a paper unrolls line by line and the total, which the script adds up, drops on it | in front, clear of the face, or the whole frame |
| `profile-grid` | the close of a series or a call to follow: the covers already published on a wall, the last one dropping into its place | in front, the whole frame by default |
| `tag` | a term, a name or a price to keep in mind: it arrives on a strip of tape, a taped note or a price tag | in front, next to the head or on what it names |

On the whole frame, with nobody on camera. Each one goes once in a video at most, on the moment that matters:

| Effect | For | Not for |
|---|---|---|
| `word-window` | one short word that names what a real clip shows: the camera comes out of the clip, which turns out to be playing inside the letters, and goes back in | a clip whose detail has to be seen, or a texture |
| `text-ribbon` | two to four names of one family, seen as one thing: a ribbon winds around and carries one on each turn | steps in order, or phrases to compare |
| `ink-burst` | what everybody says turns out to be something else: the word bursts into ink and the reply is read in the stain | two ideas to see side by side; a sensitive subject |
| `neon-sign` | a name presented as a place that opens: a sign lights up at night, in the rain | a brand whose guide rules out neon or glow; a figure or a sentence |
| `eclipse` | a hidden risk or cost that gets in front of something known: a sun is covered and the text is read in the shadow | a risk the piece does not prove; good news |
| `full-figure` | the one percentage that proves the piece: a disc covers that same share of the screen | two figures to compare; a percentage that grows or falls |
| `share-out` | one amount divided among two to four: a coin splits into parts to scale, each with its amount | parts that do not add up to the total |
| `cursor-walk` | what to press on a real page, one click after another, with what changes after each one | invented screens; a tour with no action |

The `use`, `avoid` and `perVideo` of each record say it in full, and `place` refuses the one that goes over its times. **The brand guide wins over this catalog:** an effect it rules out (neon, glow, a dark scene, a kind of motion) is not offered nor placed, even if its record allows it.

A workspace can have effects of its own, in `paths.effects` of `video-assistant.json` (`effects/` in its brand guide by default). `list`, `show`, `place` and `check-effect.py` read both catalogs, and with the same `id` the workspace's wins. The `add-video-effect` skill makes them, from an effect the user saw.

## Using one

The commands run with [uv](https://docs.astral.sh/uv/), which brings their Python packages, from the folder of the HyperFrames project (`<skill-dir>` is the folder of `edit-short-video`):

```
uv run -q <skill-dir>/scripts/effects.py list [--moment hook]      # what each one is for, and what it is not for
uv run -q <skill-dir>/scripts/effects.py show word-behind          # its values and limits
uv run -q <skill-dir>/scripts/effects.py place .                   # writes the effects of effects.json in index.html
uv run -q <skill-dir>/scripts/check-effect.py . --sheet effects.jpg
```

`effects.json`, next to `index.html`, is the only thing written by hand:

```json
{"effects": [
  {"id": "hook-word", "effect": "word-behind", "start": 0.4, "end": 3.2, "values": {"text": "STARTER"}},
  {"id": "proof", "effect": "real-chart", "start": 14.0, "end": 19.5, "values": {
    "title": "Loaves sold per day", "source": "Source: Crumb Theory's sales, 2026",
    "bars": [{"label": "June", "value": 41}, {"label": "July", "value": 58}]}}]}
```

1. `place` measures the shot (face, silhouette, light of the room, what the piece already paints over the speaker), or only the values and the files when the effect takes the whole frame, works out size, position and times, and writes the effect. When it does not fit it writes nothing for that entry, says why and lists the alternatives of its record. Choose one with the user; never put another effect in its place without saying so.
2. `check-effect.py` looks at the frames the video will have and fails with a reason: letters covered or cut, face or hair covered, low contrast, a bad cutout, text where the app puts its own, a chart, a disc or a part out of scale, a screenshot that is not the one of its click, an effect edited by hand.
3. Look at the frames of `--sheet`. The script measures; it does not know whether the word is the right one or the shot looks good. It does not read what the camera recorded either: a plate over a projected slide or a sign can leave half a word at its side.

An effect leaves in its last third of a second, unless its `end` is the end of the piece: then it stays to the last frame, as a call to action has to. When the shot is cut right at its `end`, add `"cut": true` to the entry and it stays whole until the cut. A chart, and a `tier-list`, a `progress-line`, a `receipt` or a `profile-grid` on the whole frame, always go with a cut.

The effects on the whole frame fill it from their first frame to their last: they come and go with a cut, need no `"cut"`, and hide whatever is under them. The subtitles come off while one lasts, because its text takes their place, and what has to stay on top, such as the small logo a brand guide asks for, needs a higher `z-index`. The clip of a `word-window` goes on in the next shot when that shot starts at the second of the clip where the effect ends.

Two of them hand their object to the one that starts exactly at their `end`, with nothing to write: the ring of an `eclipse` becomes the disc of a `full-figure`, and the disc of a `full-figure` becomes the coin of a `share-out` when the total is that same number with its unit after it (62 % of the bread, and what sold it: 40 % the shop, 22 % the market). It is the rule of "The piece evolves" in `references/visual-video/scenes.md`: only when both talk about the same thing. When they do not, another shot goes between them.

In a project that orders its layers with `z-index`, `"z"` gives the effect its own. An effect on both sides of the speaker takes two, `[behind, in front]`: the first between the camera and the cutout, the second over the cutout and under the subtitles.

What the voice says at a given second goes with its second: `at` in each step of `live-checklist`, each stop of `progress-line`, each line of `receipt` (which also has `totalAt`), each thing of `tier-list`, the call of `profile-grid`, each logo and line and each click of `cursor-walk`, in `stamp`, `lights-out` and `marker`, and in the turn of `ink-burst`, `neon-sign`, `eclipse` (which also has `then`) and `share-out`. Take them from the words of the cut, not by eye.

After any change to the cut, the camera or `effects.json`, place and check again: the sizes are frozen for the shot that was measured. `effects.py clear .` leaves `index.html` as it was before the first effect.

When an effect writes what a subtitle or a label also says at that moment, take that subtitle or label off: the same words twice compete with each other.

Every figure comes from the piece's sources, and its source is on screen: `real-chart` and `full-figure` have no way to be placed without one. The script checks the scale, not the truth of the figures. The total of `share-out` and of `receipt` is the sum of its parts, never written apart, and the source of a `receipt` stays on its paper; when its amounts are worked out for an example, the source says so.

A logo is the brand's own file, in the project's `assets/`: nothing tints it, redraws it or shines over it. `logo-link` puts it on a light or a dark card (`"base"`), whichever its brand allows, and the check fails when it cannot be seen on it. That two logos appear joined says that the brands go together: it has to be true and in the piece's sources.

What an effect shows as real has to be real:

- The headlines of `same-word` are written as they were published, each read on its own page, with its outlet and its date. The script checks that all of them have the word and that no outlet is repeated, not that they exist.
- The clips of `before-after` are files of the project, of the same thing, and `source` says whose they are and whether they were sped up. They illustrate the change and do not prove it: a figure goes apart, with its source.
- The screenshots of `cursor-walk` are the real page before each click and after the last one: all of them in the same window, as narrow as a phone's and at two or three pixels per point, with fictional data on the page and never retouched.
- The clip of `word-window` is of what the word names, and `eclipse` never makes a risk larger than the piece proves.
- The covers of `profile-grid` are the ones published on that profile, from the last one back, each once, copied into the project; it never shows followers, likes or how many pieces there are. The script checks that they are different pictures and that each one is seen in its place, not that they are published.
- `receipt` is a drawing: no shop, date, number or bar code that makes it look like a real one.
- `tier-list` always carries its label of opinion. What was measured goes in a chart.
- The box of `marker` is measured on a frame of the video, around the whole word or button: the pen goes where it is told, also when that is the wrong word.

What the project needs: the brand tokens of `references/visual-system/brand-tokens.md` as `#rrggbb` values and the brand's font files declared with `@font-face`. For the effects over the shot, also the camera as a `<video>` and, for `word-behind` and the effects on both sides of the speaker, the speaker's cutout over it (`references/hyperframes/cutout.md`) with an id that starts with `cut`, or named in the entry with `"cutout"`. The cutout has to be visible and whole while the effect lasts: a project that hides or crops it in some shots has to show it in that one.

## How an effect is made

The `add-video-effect` skill takes one from what the user saw to their yes: what to screen, what to try it on and in which catalog it goes. What it makes is a folder with three files, and a function that places it:

- `effect.json`, its record: `what` it does, `moments` and `use`, `offer` when it is not offered like the others (only when the user asks for it, or only in one case), what to `avoid`, the `layer` (`behind` the speaker, in `front`, or `around`, with one layer on each side), what it `needs` (`camera`, `cutout`, `webgl`), `covers` with `frame` when it takes the whole frame, the `layouts` it suits, its `values` with type and range, its `limits` (seconds, sizes, times per video), the `sound` it asks for and the `alternatives` to propose when it does not fit.
- `component.js`: `effects["<id>"](id, parameters, timeline)` builds the elements and adds its tweens to the composition's timeline, in seconds of the video. It decides nothing: every size, position and time comes in the parameters. With `layer: around`, the element `<id>` is behind the speaker and `<id>-front` in front. A file it needs comes already in the page, a logo as an `<img>` in `<id>-front` and a clip as a `<video>` in the effect's layer, because HyperFrames only serves the files it finds in the page.
- `component.css`: rules under `.fx-<id>`.
- In `scripts/effects.py`, a function in `PLAN` that receives the measured shot and returns the parameters, or raises `Problem` with what is wrong and what to do. When it `covers` the frame there is no shot: the function goes in `FRAMES` of `scripts/effect_frames.py` and receives, instead, what it hands to the effect that starts at its `end` (`join`), or nothing. An effect of the workspace brings that function in its folder, as `place` in `place.py`.

An effect drawn with WebGL `needs` `webgl` and starts from `window.effectsGL(layer, canvas)` of `gl.js`, which `place` copies next to it: it gives the brand's colors to the shaders, a series of numbers that is always the same and a clock that draws each second of the timeline. Text to read stays in elements over the canvas whenever it can. When the letters are part of the drawing, `Font.outline` gives them as a path, the canvas carries `data-drawn`, the parameters say in `drawn` from when until when they are read, their size and what they cover, and with `data-alone` on its layer the effect draws only those letters, in white on black.

Rules for a new one:

- It tells something: without it the moment is understood worse. An effect that only decorates does not go in.
- It has depth and light: thickness, shadow on what is behind it and a light that moves. Nothing flat over the shot.
- It is generic: colors, fonts and weights only through the brand tokens. The files hold no hexadecimal color, no font name and no text of a piece.
- It gives the same pixels at the same second, also when the timeline jumps or goes back: no random numbers, clocks, `requestAnimationFrame` or CSS animations, and `fromTo` tweens with both ends written. What only leaves, with no entry of its own, fades with `opacity` and not with `autoAlpha`: the render runs the timeline to its end and back before the first frame, and `autoAlpha` then keeps it hidden. The brand's font is measured by the script, never by the component, without ligatures and at one optical size: the effect's root sets `font-variant-ligatures:none`, because a joined "fi" has no "i" of its own, and `font-variation-settings:"opsz" 72`, whose thin strokes still show on a phone.
- What comes later starts hidden in its first frame, not from its first tween. What moves never crosses a figure or a text: it goes under it. An object that passes from one effect to another has the same center, size and thickness in both, from one constant of the script.
- Every text to read is an element with `data-read="<group>"` and one `span.l` per letter, and `parameters.read` says from when until when the group has to be legible and how much of a letter can be hidden. Columns drawn to scale carry `data-bar`. The parameters list those texts in `texts`, in the order they are in the page, with group, size and baseline. With that, `check-effect.py` checks it with no code of its own; an effect whose subject is not a text (a stroke, a clip, a logo) brings its own check.
- Its limits come from trying it on takes that differ (close and wide shots, head off center, light and dark rooms, hands in front) with a short text, a long one and one with accents and capitals such as `Ñ`. On the whole frame, what changes is the brand and the values: a light and a dark brand, a clip of each tone, the fewest and the most parts. A record's limit is the last value that looked good, not the last one that rendered.
- Code taken from elsewhere keeps its license and its notice in the file, and the record names it.
