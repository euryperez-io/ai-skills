# Subtitles

The rules counted in words (subtitle blocks, headline lengths) assume a language written with spaces between words; for a language without them, set the limits in characters, starting from the 24 characters per subtitle line and the reading rule below.

- **One line, below the face.** The default while the creator is on camera: a subtitle is a block of 2 to 4 words on a single line of up to 24 characters at 64 px, appearing whole, below the face with at least 40 px of visible space under the chin. Never a one-word block: if one is left alone, it is balanced with the previous block. A block that does not fit on one line becomes two blocks.
- **Position.** The box (about 106 px tall) sits with its bottom edge between y 1290 and 1400; the default is y 1390, the lowest position, which leaves the most space under the chin (`bottom:530px` in the recipe). It is raised within that range only when something essential sits behind it. The only planned exception is split view variant 2a, where it sits at the seam above the head. If a framing leaves the chin so low that the subtitle does not fit below it (a very close shot), explain it to the user in the proposal or in the visual test and propose the way out (reframe, lower the punch-in or raise the subtitle only in that section); never put it over the face without the user's go-ahead.
- The block's key word in the accent, fixed from when it appears; never word-by-word animation or karaoke.
- Entry 100 to 150 ms with fade and 8 px rise; exit 100 ms. No bounce, no scale.
- Centered; semi-transparent dark background box. If the box covers something important, a 3 to 4 px outline instead of a box.
- Text read without the support of the voice (headlines, lists, the screens of a visual video): about 4 words per second, close to an adult's average silent reading speed, that is, at least 0.5 s plus 0.25 s per word read and never above 22 characters per second (a language read faster or slower, or written without spaces between words, sets its own figure; `verify-scenes.py` takes it with `--cps`). A kicker, a pill or a label is glanced at and adds no time. Longer than that, a short screen feels slow. Subtitles follow speech even if the creator speaks faster: then blocks of 3 to 4 words; each block lasts as long as its words, minimum 0.5 s.
- Always burned in, no emojis and no all-caps text; human review of names and figures. When publishing, also turn on the app's automatic captions.

## See also

- `references/visual-system/zones.md`: the y 1400 limit and the safe zone
- `references/visual-system/typography.md`: the subtitle size and box
- `references/visual-system/on-screen-text.md`: key phrases that hide the subtitle
- `references/hyperframes/text.md`: the subtitle recipe
