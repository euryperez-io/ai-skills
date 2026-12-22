# Project

```
social/<piece>/edit/project/
  hyperframes.json      {"$schema":"https://hyperframes.heygen.com/schema/hyperframes.json","paths":{"blocks":"compositions","components":"compositions/components","assets":"assets"},"media":{"autoProxy":true}}
  index.html            the main composition
  clip.mp4, cut.json    the cut master and its times (see 2); voice.wav instead of clip.mp4 in a visual video with
                        voice-over, and neither in one without voice
  assets/brand.css      the brand tokens (see below)
  assets/fonts/         fonts.css, the stylesheet that loads the brand's display and text fonts, and the font files it
                        points at when it loads them from local files
  assets/logo.png       only if the piece uses the brand background with the faint logo behind: the logo from
                        brand-guide/assets/logo/ reduced to about 3 times its on-screen size with `sips -Z` (or its SVG)
  assets/icons/         only the SVGs from brand-guide/assets/icons/ the piece uses
  assets/textures/      the brand texture from brand-guide/assets/textures/, if the brand has one and the piece uses a brand background
  assets/broll/         prepared b-roll
  assets/sfx/, assets/music/   the approved sounds and music bed
  renders/
```

`assets/brand.css` holds the tokens of `references/visual-system/brand-tokens.md` with the values of the workspace's `brand-guide/visual-identity.md`; every recipe reads them through `var(...)`. The values shown belong to Crumb Theory, the fictional example brand of the video-assistant plugin (its palette: Rye, Crust, Flour, Berry, Sage):

```css
:root{
  --bg:#2A211B;          /* dark background (Rye) */
  --bg-rgb:42,33,27;
  --ink:#2A211B;         /* deep ink: window bars, depth layers (Rye) */
  --on-accent:#F7F1E6;   /* text on the accent (Flour) */
  --mid:#7A8F5C;         /* mid tone (Sage) */
  --accent:#C23B5A;      /* accent (Berry) */
  --accent-rgb:194,59,90;
  --light:#F7F1E6;       /* light neutral (Flour) */
  --text:#F7F1E6;        /* subtitles and headlines on dark (Flour) */
  --font-display:"Fraunces";
  --font-text:"Work Sans";
  /* optional, only for pieces that show windows with code or data */
  --code-bg:#6B4A33;     /* window background (Crust) */
  --font-mono:ui-monospace,"SF Mono",Menlo,monospace;   /* the brand's monospace; Crumb Theory uses the system stack */
}
```

`fonts.css` is a copy of `brand-guide/assets/fonts/fonts.css`, which loads the families named in `--font-display` and `--font-text`. It works in either of two ways:

- **Web fonts.** The file loads the families with `@import` from a font service, as the Crumb Theory example does with Google Fonts. Copy it as it is; every render then needs network access.
- **Local files.** The file has one `@font-face` per font and the font files sit next to it. Copy the file and the fonts it points at (renamed without spaces) and keep only the faces the piece uses. Example with a static display font and a variable text font:

```css
@font-face{font-family:"Fraunces";font-weight:700;src:url("Fraunces-Bold.woff2") format("woff2")}
@font-face{font-family:"Work Sans";font-weight:100 900;src:url("WorkSansVariable.woff2") format("woff2-variations"),url("WorkSansVariable.woff2") format("woff2")}
```

Either way, check in the first `snapshot` that the brand fonts loaded: a missing font is replaced by a wider one and the text overflows its box. A monospace given as a system stack renders with whatever monospace the render machine has; check it in the same snapshot.

Fonts and logos are not bundled with this skill; they come from the workspace.

## Several formats of a piece

Several formats of a piece (vertical and horizontal): one template with the scene, the data and the timeline shared, classes per format (`.fmt-v`, `.fmt-h`) for positions, sizes and scale, and a build script that writes one project per format. The generated projects are not edited by hand and the timings live in a single place (constants or a JSON). Each format is composed separately (vertical: text on top and object below; horizontal: text on one side and object on the other), never cropped from the other. What does not go into the workspace (crops, processed audio, generated projects) is rebuilt with a script, and the result is checked to be identical before deleting anything.

## An approved piece keeps its tools

An approved piece must keep reproducing its export: copy into `edit/project/` the script or the template it was built with and build from the copy, so a later version of the plugin does not change it.

## See also

- `references/hyperframes/cli.md`: how `$HF` runs and the composition contract
- `references/hyperframes/composition.md`: the base `index.html` and the tracks
- `references/visual-system/brand-tokens.md`: the role of each token
