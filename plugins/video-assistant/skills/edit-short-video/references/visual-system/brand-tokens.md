# Brand tokens

The rules of the editing system name colors and fonts by role. Map each role to the values of `brand-guide/visual-identity.md` once per piece, in the project's `assets/brand.css` (`references/hyperframes/project.md`), whose tokens every recipe reads.

| Role | What it is for | Token in the project CSS |
|---|---|---|
| Dark background | Brand background, subtitle box, card shadows, darkening | `--bg` (and `--bg-rgb`) |
| Deep ink | Window bars, depth layers, window background when `--code-bg` is not set | `--ink` |
| On accent | Text on the accent color, the one the brand sets, above any contrast check: if it reads badly, the text gets larger or heavier, and the accent is never darkened | `--on-accent` |
| Mid tone | Texture strokes, secondary shapes | `--mid` |
| Accent | Key words, giant typography, labels, highlights, the glow of the key point | `--accent` (and `--accent-rgb`); a logo-only variant of the accent, if the brand has one, stays inside the logo |
| Light neutral | Window dots, text inside windows | `--light` |
| White | Subtitles, headlines: the brand's text color on dark backgrounds, pure white unless the brand sets another | `--text` |
| Display font | Headlines and figures | `--font-display` |
| Text font | Subtitles and labels | `--font-text` |
| Monospace (optional) | Code, commands or data in lines, in pieces that show them | `--font-mono`: the brand's monospace, or a system monospace stack if the brand sets none |
| Window background (optional) | Windows with code or data and card windows | `--code-bg` |
| Logo, texture, icons | Brand background, arrows and pointers | files in `brand-guide/assets/logo/`, `textures/` and `icons/`, when the brand has them |

No color outside the palette of `visual-identity.md`.

When the brand guide defines a light variant besides the dark one, each piece is one or the other: the user chooses and the proposal states it. The light variant keeps layouts, sizes, spacing and motion and changes only color: map the surface and its text together (background and texture, text and secondary text, the headline with its accent word, windows and cards, the subtitle box), with the values the brand guide gives. Where the guide gives no value, start from these: texture at full opacity, headlines in the dark tone with a flat white shadow, white windows and cards with faint borders and softer shadows, white subtitles on a solid dark box, and white third-party marks in their black version. What sits on the full-camera take keeps its dark-variant colors, because it reads over the image. Recheck captions over footage, outlines, shadows and the contrast of accent words on both backgrounds.

## See also

- `references/hyperframes/project.md`: the tokens in `assets/brand.css`
- `references/visual-system/principle.md`: how the brand guide overrides these files
