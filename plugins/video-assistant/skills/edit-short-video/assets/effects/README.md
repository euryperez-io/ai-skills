# Effects

Closed effects for a moment of a vertical HyperFrames composition. The piece gives only the values (a word, two ideas, the figures and their source); the effect brings its own light, depth, timing and limits, and takes colors and fonts from the project's brand tokens. `references/visual-system/showpiece-effects.md` says when one is offered and what it never replaces.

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
| `tag` | a term, a name or a price to keep in mind: it arrives on a strip of tape, a taped note or a price tag | in front, next to the head or on what it names |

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

1. `place` measures the shot (face, silhouette, light of the room, what the piece already paints over the speaker), works out size, position and times, and writes the effect. When it does not fit it writes nothing for that entry, says why and lists the alternatives of its record. Choose one with the user; never put another effect in its place without saying so.
2. `check-effect.py` looks at the frames the video will have and fails with a reason: letters covered or cut, face or hair covered, low contrast, a bad cutout, text where the app puts its own, columns out of scale, an effect edited by hand.
3. Look at the frames of `--sheet`. The script measures; it does not know whether the word is the right one or the shot looks good. It does not read what the camera recorded either: a plate over a projected slide or a sign can leave half a word at its side.

An effect leaves in its last third of a second, unless its `end` is the end of the piece: then it stays to the last frame, as a call to action has to. When the shot is cut right at its `end`, add `"cut": true` to the entry and it stays whole until the cut. A chart, and a `tier-list` on the whole frame, always go with a cut.

In a project that orders its layers with `z-index`, `"z"` gives the effect its own. An effect on both sides of the speaker takes two, `[behind, in front]`: the first between the camera and the cutout, the second over the cutout and under the subtitles.

What the voice says at a given second goes with its second: `at` in each step of `live-checklist`, each thing of `tier-list` and each logo and line, and in `stamp`, `lights-out` and `marker`. Take them from the words of the cut, not by eye.

After any change to the cut, the camera or `effects.json`, place and check again: the sizes are frozen for the shot that was measured. `effects.py clear .` leaves `index.html` as it was before the first effect.

When an effect writes what a subtitle or a label also says at that moment, take that subtitle or label off: the same words twice compete with each other.

Every figure of a chart comes from the piece's sources, and its source is on screen: `real-chart` has no way to be placed without one. The script checks the scale, not the truth of the figures.

A logo is the brand's own file, in the project's `assets/`: nothing tints it, redraws it or shines over it. `logo-link` puts it on a light or a dark card (`"base"`), whichever its brand allows, and the check fails when it cannot be seen on it. That two logos appear joined says that the brands go together: it has to be true and in the piece's sources.

What an effect shows as real has to be real:

- The headlines of `same-word` are written as they were published, each read on its own page, with its outlet and its date. The script checks that all of them have the word and that no outlet is repeated, not that they exist.
- The clips of `before-after` are files of the project, of the same thing, and `source` says whose they are and whether they were sped up. They illustrate the change and do not prove it: a figure goes apart, with its source.
- `tier-list` always carries its label of opinion. What was measured goes in a chart.
- The box of `marker` is measured on a frame of the video, around the whole word or button: the pen goes where it is told, also when that is the wrong word.

What the project needs: the brand tokens of `references/visual-system/brand-tokens.md` as `#rrggbb` values, the brand's font files declared with `@font-face`, the camera as a `<video>` and, for `word-behind` and the effects on both sides of the speaker, the speaker's cutout over it (`references/hyperframes/cutout.md`) with an id that starts with `cut`, or named in the entry with `"cutout"`. The cutout has to be visible and whole while the effect lasts: a project that hides or crops it in some shots has to show it in that one.

## How an effect is made

A folder with three files, and a function that places it:

- `effect.json`, its record: `what` it does, `moments` and `use`, `offer` when it is not offered like the others (only when the user asks for it, or only in one case), what to `avoid`, the `layer` (`behind` the speaker, in `front`, or `around`, with one layer on each side), what it `needs` (`camera`, `cutout`), the `layouts` it suits, its `values` with type and range, its `limits` (seconds, sizes, times per video), the `sound` it asks for and the `alternatives` to propose when it does not fit.
- `component.js`: `effects["<id>"](id, parameters, timeline)` builds the elements and adds its tweens to the composition's timeline, in seconds of the video. It decides nothing: every size, position and time comes in the parameters. With `layer: around`, the element `<id>` is behind the speaker and `<id>-front` in front. A file it needs comes already in the page, a logo as an `<img>` in `<id>-front` and a clip as a `<video>` in the effect's layer, because HyperFrames only serves the files it finds in the page.
- `component.css`: rules under `.fx-<id>`.
- In `scripts/effects.py`, a function in `PLAN` that receives the measured shot and returns the parameters, or raises `Problem` with what is wrong and what to do.

Rules for a new one:

- It tells something: without it the moment is understood worse. An effect that only decorates does not go in.
- It has depth and light: thickness, shadow on what is behind it and a light that moves. Nothing flat over the shot.
- It is generic: colors, fonts and weights only through the brand tokens. The files hold no hexadecimal color, no font name and no text of a piece.
- It gives the same pixels at the same second, also when the timeline jumps or goes back: no random numbers, clocks, `requestAnimationFrame` or CSS animations, and `fromTo` tweens with both ends written. What only leaves, with no entry of its own, fades with `opacity` and not with `autoAlpha`: the render runs the timeline to its end and back before the first frame, and `autoAlpha` then keeps it hidden. The brand's font is measured by the script, never by the component, and without ligatures: the effect's root sets `font-variant-ligatures:none`, because a joined "fi" has no "i" of its own.
- Every text to read is an element with `data-read="<group>"` and one `span.l` per letter, and `parameters.read` says from when until when the group has to be legible and how much of a letter can be hidden. Columns drawn to scale carry `data-bar`. The parameters list those texts in `texts`, in the order they are in the page, with group, size and baseline. With that, `check-effect.py` checks it with no code of its own; an effect whose subject is not a text (a stroke, a clip, a logo) brings its own check.
- Its limits come from trying it on takes that differ (close and wide shots, head off center, light and dark rooms, hands in front) with a short text, a long one and one with accents and capitals such as `Ñ`. A record's limit is the last value that looked good, not the last one that rendered.
- Code taken from elsewhere keeps its license and its notice in the file, and the record names it.
