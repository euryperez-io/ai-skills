# Brand tokens

The rules of the editing system name colors and fonts by role. Map each role to the values of `brand-guide/visual-identity.md` once per piece, in the project's `assets/brand.css` (`references/hyperframes/project.md`), whose tokens every recipe reads.

| Role | What it is for | Token in the project CSS |
|---|---|---|
| Dark background | Brand background, subtitle box, pills of the hook, card shadows, darkening | `--bg` (and `--bg-rgb`) |
| Deep ink | Window bars, depth layers, window background when `--code-bg` is not set | `--ink` |
| On accent | Text on the accent color | `--on-accent` |
| Mid tone | Neutral glow, texture strokes | `--mid` |
| Accent | Key words, giant typography, pills, highlights, the glow of the twist | `--accent` (and `--accent-rgb`); a logo-only variant of the accent, if the brand has one, stays inside the logo |
| Light neutral | Window dots, text inside windows | `--light` |
| White | Subtitles, headlines: the brand's text color on dark backgrounds, pure white unless the brand sets another | `--text` |
| Display font | Headlines and figures | `--font-display` |
| Text font | Subtitles, pills and labels | `--font-text` |
| Monospace (optional) | Code, commands or data in lines, in pieces that show them | `--font-mono`: the brand's monospace, or a system monospace stack if the brand sets none |
| Window background (optional) | Windows with code or data and card windows | `--code-bg` |
| Logo, texture, icons | Brand background, arrows and pointers | files in `brand-guide/assets/logo/`, `textures/` and `icons/`, when the brand has them |

No color outside the palette of `visual-identity.md`.

For a light variant, map the surface and its text together. Recheck captions over footage, outlines, shadows and the contrast of accent words on both backgrounds. Use the same motion and spacing unless the brand guide specifies otherwise.

## See also

- `references/hyperframes/project.md`: the tokens in `assets/brand.css`
- `references/visual-system/principle.md`: how the brand guide overrides these files
