# Showpiece effects

1. **Brand background behind the creator cut out.** When the background is context b-roll, always a video, never a photo. The dark background with the brand texture, if the brand has one (from `brand-guide/assets/textures/`; if it is a small raster, scale it with a soft 2 to 4 px blur so the pixelation does not show), moving about 20 px per second; behind, optionally, the brand's logo large at 7 % opacity (the only logo a video carries, and only if the brand guide allows it); beat headline at the top. Per-frame cutout with `scripts/cutout.py` ("Brand background behind the creator cut out" in `references/hyperframes/cutout.md`). Two or three sections per piece: hook, strong headline, context b-roll behind. Check the fine edges of the cutout in the first render (hair, accessories and hands); if they do not hold, propose to the user another engine or another treatment for that section (a floating screenshot, for example), never swap it in silence. Never with text to read behind.
2. **Giant typography.** A figure or word at full screen over the image darkened to 78 %, 1 to 2 s, entry with fade and scale from 96 to 100 % in 400 ms, exit in 200 ms. One per video.
3. **Dynamic zoom into the screen.** The virtual camera goes in from the creator to the window or screenshot and back. Target scale = (1080 minus 2 margins of 12 px) divided by the window width, so the window fills the width and the text is never cut. Zoom origin at the center of the window. In 700 ms and back 600 ms with a smooth ease-in-out curve; whoosh going in and coming back. Once or twice per piece, in demos.
4. **Parallax and depth.** Card with perspective (1800 px) and layers at different depths; rotation of about -18 to -5 degrees over 3 to 4 s with continuous linear motion, with no change of speed after the entry (a curve change midway looks like a jump). The layers start from their initial position set at second 0. Only over static screenshots longer than 4 s.

## See also

- `references/hyperframes/cutout.md`: the brand background recipe
- `references/hyperframes/text.md`: the giant typography recipe
- `references/hyperframes/screens.md`: the zoom and parallax recipes
- `references/visual-system/punch-ins-and-sounds.md`: transitions with an effect
