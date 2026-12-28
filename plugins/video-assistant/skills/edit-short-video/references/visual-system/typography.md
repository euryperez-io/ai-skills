# Typography and legibility

## Typography and scale

| Role | Font | Size | Color |
|---|---|---|---|
| Giant typography | Display font, bold | 380 to 440 px, letter spacing -12 px | Accent; white second line at 120 px |
| Beat headline | Display font, bold | 96 to 118 px, line height 1.02 | White with one word in the accent; flat dark background shadow 6 px |
| Subtitle | Text font 700 | 64 px, line height 1.1 (at 80 px they look big) | White; key word in the accent; dark background box at 80 % with radius 24 and padding 18 x 38 |
| Supporting sentence, punchline | Text font 600 or 700 | 64 px, never under the least size of a sentence | White, with a word in the accent if it needs it |
| Label, name, source | Text font 700 (kicker and label) or 600 (button and source) | The least size (64 px if it is the only piece of text) | White or the accent, with a shadow; the on-accent color when it sits on the accent |
| Lines of code or data (optional, in a window) | Monospace | The least size, line height 1.4, up to 30 characters in the full width | Light neutral on the window background; active line with accent background at 18 %; the rest at 45 % |

A piece uses at most four text sizes, one value per role it uses: more sizes read as noise.

## Legibility and composition

The same rules as static social graphics. In video the text is read in motion and for a few seconds, so the scale already starts larger.

- **56 px at the least for a sentence** (four words or more) **and 48 px for everything else** on the 1080 canvas, as seen once it has been scaled: labels, names, sources, code and what a screenshot is there to show. A phone is held some 36 cm away and shows the canvas about 65 mm wide. There, the lowercase of 36 px takes up 0.17 degrees of what the eye sees, under the 0.2 from which people read at full speed (Legge and Bigelow, 2011); that of 48 px takes up 0.23, and that of 56 px, 0.27. What does not fit at its size has too many words, or goes on a screen of its own: it is never made smaller.
- **The least size of the workspace wins**, larger or smaller: `edit.minTextSize` in `video-assistant.json`, one number for every text (`60`) or two, a sentence and everything else (`[60, 48]`). Without it, what `brand-guide/visual-identity.md` says about the least size of its text, in px and in one sentence ("Minimum text size: 60 px"), which can only raise the two sizes above. The scripts that place or measure a text (`effects.py`, `space-map.py`, `check-text-size.py`) read it from there, and the last one says on its first line which sizes hold and who sets them. What the agent writes by hand follows it too: wherever these references or the template of the visual video give a text a smaller size, it goes up to the least one.
- **It is measured on the finished frame.** `scripts/check-text-size.py`, which `scripts/check-render.sh` runs on every render, measures the letters that are seen, not the size the composition declares, and the delivery fails with a text under its least. If a screenshot does not reach it with zoom, crop it more or show the fact on its own.
- **What is not there to be read** keeps its own size: the menus and the other rows around the line that matters on a real screen, as in the real app (`references/visual-system/generated-scenes.md`), and the small logo when the brand guide asks for one. It is declared in `edit/small-text.json`, with its seconds, its box and its reason. A label, a source or a line the piece wrote never goes there.
- **Supporting text does not look tiny or compete with its headline.** Next to giant typography, the second line goes at 120 px; next to a beat headline, the punchline goes at 64 px; a label alone on screen, at 64 px too.
- **Watch the weight of the accent on screen.** If several accent elements coincide (beat headline word, subtitle key word, label) and none stands out, remove one (the subtitle word or the label in white). It is decided case by case, it is not a fixed rule: when in doubt, show the user the piece with and without the change.
- **Balanced lines:** no single word alone on the last line of a beat headline or a punchline. Force the break if needed.
- **No shape or graphic element touches a text:** stickers, arrows, labels and edges of floating screenshots leave visible space around the headline and the subtitle.
- **Text can cross the creator's body or an object** (shoulder, hand, what they hold) if it looks good and reads completely. If the crossing gets in the way of reading or looks forced, move the headline or reframe. The face is never covered.
- **No dead space in cards and brand backgrounds:** if a block leaves a third of the canvas empty, center it vertically, enlarge the image or add a supporting line. Does not apply to sections of the creator to camera without graphics, which are left open on purpose.

## See also

- `references/visual-system/zones.md`: where text may go
- `references/visual-system/on-screen-text.md`: which texts go in
- `references/visual-system/subtitles.md`: subtitle blocks and reading time
