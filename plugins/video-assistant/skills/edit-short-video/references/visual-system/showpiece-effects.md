# Showpiece effects

1. **Brand background behind the creator cut out.** When the background is context b-roll, always a video, never a photo. The dark background with the brand texture, if the brand has one (from `brand-guide/assets/textures/`; if it is a small raster, scale it with a soft 2 to 4 px blur so the pixelation does not show), moving about 20 px per second; behind, optionally, the brand's logo large at 7 % opacity (the only logo a video carries, and only if the brand guide allows it); beat headline at the top. Per-frame cutout with `scripts/cutout.py` ("Brand background behind the creator cut out" in `references/hyperframes/cutout.md`). Two or three sections per piece: hook, strong headline, context b-roll behind. Check the fine edges of the cutout in the first render (hair, accessories and hands); if they do not hold, propose to the user another engine or another treatment for that section (a floating screenshot, for example), never swap it in silence. Never with text to read behind.
2. **Giant typography.** A figure or word at full screen over the image darkened to 78 %, 1 to 2 s, entry with fade and scale from 96 to 100 % in 400 ms, exit in 200 ms. One per video.
3. **Dynamic zoom into the screen.** The virtual camera goes in from the creator to the window or screenshot and back. Target scale = (1080 minus 2 margins of 12 px) divided by the window width, so the window fills the width and the text is never cut. Zoom origin at the center of the window. In 700 ms and back 600 ms with a smooth ease-in-out curve; whoosh going in and coming back. Once or twice per piece, in demos.
4. **Parallax and depth.** Card with perspective (1800 px) and layers at different depths; rotation of about -18 to -5 degrees over 3 to 4 s with continuous linear motion, with no change of speed after the entry (a curve change midway looks like a jump). The layers start from their initial position set at second 0. Only over static screenshots longer than 4 s.

## Effects of the catalog

`assets/effects/` holds closed effects for a moment of a vertical video, and the workspace can have its own (`paths.effects`). Their records are the only list of them, so read it each time (`<skill-dir>` is the folder of `edit-short-video`): `uv run -q <skill-dir>/scripts/effects.py list` says what each one shows, what it is for (`use`) and what it is not for (`avoid`), and `show <id>`, what it needs, the layouts it suits, its values and its limits. Without `uv`, read the `effect.json` of each folder.

They are offered with the hooks, the script and the edit proposal:

1. **Which moments.** The one or two that matter in the piece (its proof, its turn, its hook), not every screen: an effect in each one leaves none of them standing out. And only the ones with no scene of their own. An effect never replaces a scene or a metaphor that is already approved, though it can go on one that stays whole, and it never takes off the screen a figure the voice says: the figure is in the effect or stays visible next to it.
2. **Which effect.** One whose `use` is what the script says at that moment, with nothing of its `avoid`, and that makes the moment easier to understand; `moments` is only a hint. One that has `offer` is offered only in the case it says: when that is "only when the user asks for it", never propose it, use it when they do. What the brand guide rules out is never offered, whatever the record says. The kind of video has to have what the effect `needs`: without a camera, only the ones that do not need it; with camera only, only the ones over the shot that show nothing but text. One that takes the whole frame (`covers`) is a stretch of graphic only, or a scene of a visual video. One per moment and three at most in the piece, hook included, and each one within its own limit (`perVideo`). When none fits, offer none and say so in one line. When the user brings one they saw, that is the `add-video-effect` skill, before this piece needs it.
3. **How.** One sentence each: the words it goes on, what will be seen and why there. Add what it still lacks, to get or record it in time: a source, an official logo, space above the head.
4. **The user chooses,** also none. Only the chosen ones enter the piece, with their `id` in the visual of their beat. Whether one fits the shot is measured when it is placed (`assets/effects/README.md`).

## See also

- `references/hyperframes/cutout.md`: the brand background recipe
- `references/hyperframes/text.md`: the giant typography recipe
- `references/hyperframes/screens.md`: the zoom and parallax recipes
- `references/visual-system/punch-ins-and-sounds.md`: transitions with an effect
