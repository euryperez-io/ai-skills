# Typography and legibility

## Typography and scale

| Role | Font | Size | Color |
|---|---|---|---|
| Giant typography | Display font, bold | 380 to 440 px, letter spacing -12 px | Accent; white second line at 120 px |
| Beat headline | Display font, bold | 96 to 118 px, line height 1.02 | White with one word in the accent; flat dark background shadow 6 px |
| Subtitle | Text font 700 | 64 px, line height 1.1 (at 80 px they look big) | White; key word in the accent; dark background box at 80 % with radius 24 and padding 18 x 38 |
| Label | Text font 700 (kicker and label) or 600 (button) | 36 px minimum (56 px if it is the only piece of text) | White or the accent, with a shadow; the on-accent color when it sits on the accent |
| Lines of code or data (optional, in a window) | Monospace | 36 to 40 px, line height 1.5 | Light neutral on the window background; active line with accent background at 18 % and accent left bar; the rest at 45 % |

A piece uses at most four text sizes, one value per role it uses: more sizes read as noise.

## Legibility and composition

The same rules as static social graphics. In video the text is read in motion and for a few seconds, so the scale already starts larger.

- **36 px minimum** for any text that has to be read on the 1080 canvas: labels, job titles, code and what a screenshot is there to show. If a screenshot does not reach 36 px with zoom, crop it more or show the fact on its own. The rest of a phone's screen keeps the size it has in the real app (`references/visual-system/generated-scenes.md`).
- **Supporting text does not look tiny or compete with its headline.** Next to giant typography, the second line goes at 120 px; next to a beat headline, the punchline goes at 56 to 64 px; a label alone on screen, at 56 px.
- **Watch the weight of the accent on screen.** If several accent elements coincide (beat headline word, subtitle key word, label) and none stands out, remove one (the subtitle word or the label in white). It is decided case by case, it is not a fixed rule: when in doubt, show the user the piece with and without the change.
- **Balanced lines:** no single word alone on the last line of a beat headline or a punchline. Force the break if needed.
- **No shape or graphic element touches a text:** stickers, arrows, labels and edges of floating screenshots leave visible space around the headline and the subtitle.
- **Text can cross the creator's body or an object** (shoulder, hand, what they hold) if it looks good and reads completely. If the crossing gets in the way of reading or looks forced, move the headline or reframe. The face is never covered.
- **No dead space in cards and brand backgrounds:** if a block leaves a third of the canvas empty, center it vertically, enlarge the image or add a supporting line. Does not apply to sections of the creator to camera without graphics, which are left open on purpose.

## See also

- `references/visual-system/zones.md`: where text may go
- `references/visual-system/on-screen-text.md`: which texts go in
- `references/visual-system/subtitles.md`: subtitle blocks and reading time
