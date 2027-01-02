---
name: design-reel-cover
description: Design Instagram Reel covers with the workspace's visual identity from a video or a photo. Use when the user asks for a cover or thumbnail for a Reel or vertical video, when they want to improve an existing one or compare alternatives, or when it is necessary to check how a cover will look in the profile grid.
---

# Design Reel Cover

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is step 13 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

A cover exists for a single thing: that someone looking at the profile taps that video. In the feed and in the Reels tab the video plays by itself and the first second does the work; where the cover decides is the profile grid, in a tile about 120 px wide on the phone. Design for that size.

Write everything the user reads (chat, questions, option names) in the user's language, or the one the workspace instructions set; on-canvas text goes in the language of the piece.

The design rules, the order of work and the sizes below are defaults; the brand guide and the workspace instructions win when they say otherwise. The user's choices are not defaults: the frame comes first, then the concept and every other image, each one chosen by the user. Instagram's own figures (canvas, crops, interface zones) are not defaults.

The creator is the person who appears in the videos; the user is who decides and approves. The workspace layout (`social/<YYYY-MM-DD-slug>/`, `piece.md`, `source/`, `cover-src/`, `brand-guide/`) is described in the plugin's `CONVENTIONS.md`.

## Prerequisites

Check these when the skill is invoked, before doing anything else. Check that environment variables are set without printing their values. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The piece's recorded material in `social/<YYYY-MM-DD-slug>/source/` (camera take, b-roll, photos), or the photo the cover starts from | Yes | The cover comes from those assets (see "When the cover is made") | Placed there when the piece is edited; layout in "A piece folder" of `CONVENTIONS.md` |
| `brand-guide/visual-identity.md` | Yes | Every brand value of the cover: background colors, accent, headline and label typefaces, headline case, what the subject of a cover is, logo, icon rules and the visual review checklist | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/visual-identity.md` is a filled-in example |
| `brand-guide/assets/fonts/fonts.css` and the fonts it points at | Yes | Loading the headline and label typefaces in the cover's render; without them the "FONT NOT LOADED" band appears and the cover is not presented. Fonts are not bundled with this skill. A `fonts.css` that loads from the web (an `@import` of Google Fonts, as the example's does) needs network at render time. `compare.sh` only warns without it and labels its sheet in Helvetica | `@font-face` rules for the brand fonts, as described in `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/assets/fonts/fonts.css` is an example |
| `brand-guide/assets/logo/` | No | The logo in a top corner of the cover | Put the brand's logo files there (a light version and, if the brand has one, an accent version) |
| `brand-guide/assets/icons/` | No | One or two stickers or glyphs; without it the cover carries none, since they are never hand-drawn | Put the brand's icons and stickers there (SVG or PNG), with a catalog image if there is one |
| `brand-guide/assets/textures/` | No | A textured background | Put the brand's textures there |
| `brand-guide/visual-ideation.md` | No | The visual ideation of 6 to 8 directions, when the user asks for it | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/visual-ideation.md` is a filled-in example |
| `editorial/hook-references.md` | No | The headlines the user wrote, chose and rejected and what they ask of a cover, read before writing one | Copy `assets/hook-references-template.md` of `recommend-video-hook` to `editorial/hook-references.md` in the workspace |
| `social/AGENTS.md` and `social/index.md` | No | Cover concepts already used and how the approved cover is archived | Write them following `CONVENTIONS.md`; `examples/crumb-theory/social/AGENTS.md` is a filled-in example |
| `brand-guide/voice-and-humor.md` | No | Deciding whether the cover can carry a humorous label; without it, no such label is proposed | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/voice-and-humor.md` is a filled-in example |
| `brand-guide/positioning.md` | No | The handle, when `visual-identity.md` puts one on covers; without it, ask the user | Write it following `CONVENTIONS.md` |
| Skill `analyze-video` | No | Learning the video's content, extracting candidate frames as a labeled contact sheet (`analyze-video/scripts/frames.sh`) and the gesture search; without it, frames and sheets come from `ffmpeg` (step 1 of "Flow") and the content from `script.md` or the user | Install the `analyze-video` skill of the video-assistant plugin next to this one; its transcription runs only on macOS with Apple Silicon, its frames on any system with Chrome and ffmpeg |
| Skill `generate-ai-images` | No | Editing a real frame to get an expression or gesture, and realistic effects; without it, a new photo replaces the edit and the concept goes without generated effects | Install the `generate-ai-images` skill of the video-assistant plugin next to this one |
| Google Chrome or Chromium | Yes | Rendering HTML to PNG (`scripts/render.sh`, also used by `compare.sh`) | Install Google Chrome or Chromium. `render.sh` uses `CHROME_BIN` when it is set, then Google Chrome at its macOS path, then `google-chrome`, `google-chrome-stable`, `chromium` or `chromium-browser` from the `PATH`; export `CHROME_BIN=<path to the binary>` for any other location |
| `ffmpeg` and `ffprobe` | Yes | `inspect.sh` and `preview.sh` (detail crops, zones, grid and the 120 px tile), and the candidate frames when `analyze-video` is not installed | `brew install ffmpeg`; on Linux, `sudo apt install ffmpeg` |
| `python3` | Yes | URL encoding in `render.sh` and `compare.sh` | Included in macOS; elsewhere, the system package manager |
| `uv` | Yes, when the concept has a cutout | Running `scripts/cutout.py` with `rembg[cpu]` for the subject cut out | `brew install uv` or `pip install uv` (other installers at https://docs.astral.sh/uv/) |
| Network access on the first cutout | Yes, once per model | `uv` downloads `rembg[cpu]` and rembg downloads the model it is asked for (`birefnet-portrait` by default, `isnet-general-use` for objects) to its model folder, `~/.u2net`; later runs work offline | Nothing to install: the first run caches them |
| `U2NET_HOME` | No | Another folder for rembg's models | `export U2NET_HOME=<folder>` |
| `cwebp` | No | Archiving the photos and cutouts of the approved cover as WebP; without it they are archived as PNG | `brew install webp`; on Linux, `sudo apt install webp` |
| `BRAND_DIR` | No | The brand folder whose `assets/fonts/fonts.css` `compare.sh` loads. Default `./brand-guide` from where the scripts run | `export BRAND_DIR=<path to brand-guide>` |
| `COMPARE_BG`, `COMPARE_INK`, `COMPARE_FONT`, `COMPARE_GRID_LABEL` | No | Background, text and outline color, label font and grid caption of the comparison sheet. Defaults: the `background` and `text` of `colors` in `video-assistant.json` or a neutral dark sheet, Helvetica and "In the grid" | Export them only to change one sheet; the caption, in the user's language |

## When the cover is made

When the brand guide sets a main color or background per piece, ask the user for it first, before the concepts, unless they already said it for this piece, with a recommended one and the reason: the one that sets the cover apart from its neighbors in the grid and lets the text be read, with the text color the brand sets for it. If the background will determine contrast or how the subject is cut out, settle the dominant color or background with the user before preparing variants. When adapting the example HTML, point its stylesheet link at the configured fonts and map the kit tokens before taking snapshots.

By default the cover is designed after the video exists: when the creator has already recorded the take and the material used in the edit (camera take, b-roll, photos) is in the piece's `source/`. The reason is that the cover then comes from those same assets, not from similar material or an earlier piece, so it promises what the video shows. If the user asks for a cover and the video is not recorded yet or the assets are not in the piece, say so and wait, without offering to make it in the meantime with other material; only when the user or the workspace instructions ask for another order (a cover from a photo taken for it, for example), follow it. A visual video (no camera take) has no photo of the creator: its cover comes from its own material, the hook's screen once it is built or a composition with its elements (in a news piece, the logos of the companies involved, the dates and the figures of the video), and the creator's presence, when it fits the concept, is the brand's illustrated character if `visual-identity.md` defines one.

If none of the take's frames works for the cover (expression, framing, gesture, prop), or the concept the user approves later calls for one the take lacks, first search for the gesture in all takes, with the gesture-search recipe of the `analyze-video` skill (`analyze-video/references/find-gesture.md`) when it is installed, or in frame sheets of every take (step 1 of "Flow"). If it is in none, propose to the user that the creator take a photo just for the cover, describing exactly which photo is needed (expression, pose, framing, clothing, light, background). The alternative, when the `generate-ai-images` skill is installed, is to edit a real frame of the piece with AI: changing the face, the expression or the gesture of a real person needs their permission each time, asked before generating anything. Then invoke the skill through the skill tool (mode 1: the creator looks the same, it is compared with the real photo and presented marked as generated). The concept's realistic effects (an explosion, smoke, sparks) are generated with `generate-ai-images` too (mode 2) and blended according to its `generate-ai-images/references/compose-effects.md`; without that skill, the concept does without them.

## Load context

- `brand-guide/visual-identity.md`: palette, typefaces, social graphics line, icons and visual review checklist. Every brand value in this skill (background colors, accent color, headline and label typefaces, headline case, logo, stickers, textures) comes from there, and so does the subject of a cover: what the brand's hero image is (the creator, the product, the result) and what the cover line for its channel says.
- `editorial/hook-references.md` (`paths.hooks`), when it exists: the headlines the user wrote, chose and rejected and what they ask of a cover, read whole before writing one. It wins over the text rules below, and every headline they write, choose, change or reject goes in the row of its piece in that same turn, as "Record what the user decides" of `recommend-video-hook` says.
- The Reel's caption or `script.md`, so as not to repeat it and to know what the video delivers.
- The handle, only if `visual-identity.md` puts one on covers. Take it from the brand guide (`brand-guide/positioning.md` or wherever the workspace keeps its profile links); if it is not written there, ask the user instead of guessing.
- `social/AGENTS.md` and `social/index.md`: cover concepts already used and the recent balance of piece types. Do not repeat a concept from the index.

## Instagram specifications

These are Instagram's figures. When the piece goes to another network, work out that network's size, crops and zones with the user before composing, and generate one `cover-<channel>.png` per network with the same concept.

- Canvas: 1080×1920 (9:16), PNG or JPG in sRGB.
- The profile grid shows the central 3:4: 1080×1440, from y=240 to y=1680. Everything important (face, headline, prop, logo) goes inside that band. Whatever is outside is only seen when the Reel is opened.
- Inside the 3:4, leave at least 60 px of space on the sides and keep the text away from the tile's edges.
- The Reels interface zones during playback (top bar down to y 210, bottom block from y 1400 at its tallest and button column at x 945 to 1080 between y 1095 and 1850) apply to the video, not to the cover in the grid. Respect them in the video's first frame; in the cover, the headline can occupy the lower half of the 3:4.
- These figures (the 3:4 crop, the interface zones and the 60 px margin) have one source: the block of variables at the top of the drawing commands in `scripts/preview.sh`, which paints them on `-zones.png`. The guides of `assets/cover-example.html` repeat them. If Instagram changes its layout, the figures change there first and then here and in the example. Percentages from ad guidelines are not used: they describe the ads interface, not an organic Reel.
- In the feed, if the Reel is shared there, the crop can be 1:1 or 4:5 centered: keep face and headline near the horizontal center.

## Design rules

**Text**
- Headline of 4 to 6 words in total, counting kicker and headline (a kicker takes 1 to 3 of them, and goes in only when it adds a fact the headline does not say: a day, a place, a figure). This is a recommendation, not a measured figure: in the 120 px tile, more words stop being readable, and a cover with no text leaves the tile without a promise.
- A single idea, in the case (uppercase or sentence case) that `visual-identity.md` sets for headlines.
- The text is [the direct hook](../../PROCESS.md#the-direct-hook) with the direct approach, the default, and `recommend-video-hook` writes it when it is installed. When the workspace asks for a headline that shouts the problem, all the concepts do, each with its own type of hook: the problem this audience has and the video ends, said as a fact, and the support says the way out or what is lost. In a news piece, it names the thing and says what it is and what sets it apart ("Crust 2, the nine-minute steam oven"), and the support says who made it. The text does not repeat the caption or the first line of the video.
- Promise only what the video delivers. A misleading cover punishes retention, and retention does push reach.

**By piece type**
- Educational or demo: the problem or the result ("Your bread is raw inside", "Do your budget in 10 minutes"). The image shows the result, the product, the screen or the creator explaining.
- Humor or meme: the moment of the setup or the reaction, never the punchline. Check every word and every prop: does it spoil it?
- Community or event: the place or recognizable people and the name of the event.

**Image**
- The subject of the cover is the one the brand guide names as its hero image: the creator for a personal brand built on a face, the product or the result for a brand built on what it makes (in Crumb Theory, the bake, with the creator's hands or face in support). If `visual-identity.md` does not say, ask the user and propose writing the answer there. Propose the concepts from that subject and vary the image and composition, not the subject. A cover without it only if the user asks for it or the piece is a visual video (see "When the cover is made").
- A single focal point: the subject plus the headline. Nothing competes with them.
- When the creator is on the cover, a real expression, ideally talking or looking at the camera. Do not fake shock faces.
- The face alone does not guarantee taps and neither does saturated color: what reads at small size is the headline. Do not sacrifice legibility for drama.
- Outlines, arrows or circles help little; use them only when they point at something.
- An optional device, only when the brand's voice has humor (`brand-guide/voice-and-humor.md`): a funny detail of the video (a prop, a gesture, something out of place) commented on with a short label in the creator's voice, such as an arrow toward a half-eaten sandwich on the desk with "Lunch, day 3".

**Brand** (values from `brand-guide/visual-identity.md`)
- Follow the cover line of `visual-identity.md` (its social graphics section) for backgrounds, headline case, pills, strokes, shadows and stickers. Where it is silent, these defaults apply; they are the style of the worked example, not a rule above the brand guide: a dark or light brand background, the headline in the headline typeface with the keyword in the accent color (accent rule of `visual-identity.md`), and kickers and labels in the label typeface, as clean typography or on an object of the scene.
- Real photos of the creator and of the product or result; an AI-edited photo only with `generate-ai-images` and with approval.
- Watch the weight of the accent: if several accent elements (kicker, headline word, prop) compete and none stands out, remove one, for example the kicker with an outline instead of a fill. This is decided case by case, it is not a fixed rule: when in doubt, show the user the piece with and without the change.
- Logo from `brand-guide/assets/logo/`, in the version and position the brand guide sets; by default light or in the accent color, in a top corner, inside the 3:4.
- One or two stickers or glyphs from the brand's icon set in `brand-guide/assets/icons/` (and its catalog image, if there is one). Insert them as `<img>` or, to tint a single-ink glyph in a palette color, as a CSS `mask` (see `.sticker` in the example). Never hand-draw a sticker that imitates the ones in the set or invent a new one without proposing it to the user. Do not mix with thin-line icons, 3D emojis or generic AI imagery.
- Textured background from `brand-guide/assets/textures/` if the brand has them. Low-resolution textures go blurred or very subtle, never sharp at full screen.

**Composition** (the same rules as the brand's static social graphics, when the brand guide describes them)
- Legibility floor: the one the workspace sets, in `edit.minTextSize` of `video-assistant.json` (one number for every text, or a sentence and everything else) or in its brand guide. Without one, no sentence below 56 px and no other text below 48 px on the 1080 canvas, the size from which a phone is read without effort. Supporting text does not look tiny and does not compete with the headline.
- Every word reads whole. The headline can pass in front of the subject (a shoulder, a hand, the edge of an object) when it looks good; it never goes behind it: no hand, shoulder, head or prop covers a letter. If one does, shorten the line or move the photo. The face is never covered.
- Headline and supporting text in balanced lines, without a single word on the last line; force the break if needed.
- No shape, prop or sticker touches the headline or the supporting text.
- No dead space inside the 3:4: if the text block leaves a third empty, center it, enlarge the subject or add an element or a supporting line.

**Series**
- The grid is recognized by the branding (typography, palette, finish), not by repeating the same composition. Check with `preview.sh` and the neighboring covers that the new one is not a copy of the previous one. Two neighbors with the same main color read as one block.
- Only an explicit series (several episodes on the same topic) shares a composition, and only if the user asks for it.
- If the grid looks saturated, alternate designed covers with clean frames in the same style.

## Concept and system

Each cover is designed from its video. What repeats between covers is the branding; the concept and the composition are new every time, because each video tells something different. The brand should be recognizable, not the covers alike.

**Fixed in all (branding)**
- Palette, the headline and label typefaces and the accent rule of `visual-identity.md`.
- The graphic finish the brand guide describes (outlines, shadows, stickers, textures), and the logo visible inside the 3:4. A brand guide that describes none gets the finish of the worked example, proposed to the user on the first cover and written into `visual-identity.md` once approved.

**New in each one (concept)**
- The image that says the idea at a glance. First the thing itself: the result, the product, the real screen, the figure at its size. A metaphor or a drawn prop (a calendar, a price tag, a timer) only when the thing itself cannot be seen or does not say it alone.
- The composition: where the subject goes, at what size, whether cut out or in the full frame, where the headline goes and what fills the rest of the space.
- The graphic tone: more energy for humor and announcements, more calm for dense explanations.

Once the user has chosen the frame, or from the start in a video without a camera, propose 2 or 3 different concepts on it, each shown as an image, or, if the user asks for the visual ideation of `brand-guide/visual-ideation.md`, explore 6 to 8 directions from different categories, the first one with the thing itself, list them all in the chat in one line each (image + composition + headline) and show the best 2 or 3 as images. Recommend the strongest for the piece type and wait for the user to approve which one or ones get finished. If the piece belongs to a series or the user chose a visual world for the video, the cover continues it. Discard any concept that only changes the text of a previous cover. When presenting, deliver options that differ in concept and in the reason they give to open the video, not just in colors or sizes.

## Composition resources

`assets/cover-example.html` is a worked example of the level of finish, not a mold to fill in. Its colors and font names are an example brand declared as CSS variables at the top: replace them with the values of `brand-guide/visual-identity.md`, and point the logo and icon variables to the real files in `brand-guide/assets/`. Its style (a sentence-case headline, strokes with flat shadows, a person as the subject) is one finish among many: the brand guide decides the real one. Reuse its techniques when they serve the concept and the brand:

- Background: frame of the place, blurred and tinted with the dark background color. Light on the subject comes from where it falls in the photo; a halo behind it only when it does not stand out by itself.
- Subject cut out, large, with a light and accent outline; bleeding off one side so the straight edge of the cutout is not shown, and fading out toward the bottom.
- A person inside a frame or disc with the head coming out over the top: the body ends at a clean edge without covering the background. The frame can be just an outline (accent with a dark edge) so the setting stays visible. For head and body to join, the two layers of the cutout must have the same position on the canvas, with the outline applied before the cut.
- Two real photos of the same place joined into one background (the stage of one and the full room of another): the seam runs along a natural edge, such as the front of the stage, and never across heads or bodies; whatever does not belong to the moment (another speaker, a second lectern) stays out of the crop. Check the join at full size before presenting.
- Prop of the topic with its real content (the log, the ticket, the screen), in front of the subject if the subject would cover it, tilted only when the real thing would be.
- Dark gradient behind the headline to cover clothing or background with text.
- Labels that must read in the grid: at least 60 px for the main line; the smaller ones only read when the Reel is opened.
- Two-line headline, the second larger, with a dark stroke and flat shadow, and a kicker over it only when it adds a fact.
- The guides (`?guides=1`: the 3:4 crop and the Reels interface zones) and the font-not-loaded warning: copy them into every new HTML.

For scenes that already tell the idea, the simple composition works better: real frame at full screen, headline over a dark bottom gradient inside the 3:4, logo and at most one sticker. It also helps to alternate in the grid.

## Flow

Commands below are run from the workspace root; `<skills>` is the folder where these skills are installed and `<work>` the piece's `cover-src/`.

1. **Frame.** A video without a camera skips this step: go to step 2 and build the concepts on its own material ("When the cover is made"). In the others the cover is chosen in two steps, and this is the first: the user chooses the frame before any design exists. If the video has not been analyzed yet in this conversation and the `analyze-video` skill is installed, invoke it through the skill tool to learn its content (transcript, shots and contact sheet); otherwise learn it from `script.md` or from the user. Then choose ten distinct frames by looking at the frame sheets of the whole video and, when it shows the creator, of **every take** of `source/recording/`, also the ones the edit did not use: different moments and expressions, never neighbors of the same second, each one sharp and with the face readable. Unless the concept calls for a gesture, the face has the mouth closed, is frontal and looks at the camera. For a single face, `uv run --python 3.11 --with 'mediapipe<0.10.22' python scripts/expressions.py <take> [<take> ...] <work>/faces` ranks all the takes together by that and by open eyes, smile and sharpness, and crops the best ten to the cover slot with the face at the same height and size; the ten are picked by looking, not by its ranking alone. Extract them with `frames.sh`, which writes each frame as `f_<t>.png` and a contact sheet with the number and the time of each one:
   ```bash
   <skills>/analyze-video/scripts/frames.sh "<video>" <work>/frames 1.75 4.2 8 11.5 17.9 22.3 26 31.4 35 40.8
   ```
   Without that skill, look at the whole video in sheets of one frame per second made with `ffmpeg` (30 per sheet, read left to right: cell N of sheet K is second (K-1)*30 + (N-1)), extract the ten frames, and build their numbered sheet as a small HTML grid rendered with `scripts/render.sh`:
   ```bash
   mkdir -p <work>/frames
   for t in 1.75 4.2 8 11.5 17.9 22.3 26 31.4 35 40.8; do ffmpeg -v error -y -ss "$t" -i "<video>" -frames:v 1 <work>/frames/f_$t.png; done
   ffmpeg -v error -y -i "<video>" -vf "fps=1,scale=270:-2,tile=6x5" <work>/frames/sheet-%02d.png
   ```
   Show the user the ten frames, numbered 1 to 10, both in the sheet and as separate files named by their number (`ln <work>/frames/f_<t>.png <work>/frames/<n>.png`). The images go in the conversation itself, never only their path, because the user may be on another device. Say per frame what it offers (expression, sharpness, whether the key object is visible, whether burned-in subtitles get in the way; moments between sentences usually come out without subtitles) and mark a recommendation, never a preselection. Ask with the structured question tool of the agent in use (for example `AskUserQuestion`) which number goes on the cover, and wait. No concept, layout or design alternative is drafted or shown before that choice. A video without ten distinct usable moments gives fewer, and the agent says so; when none works, offer the options of "When the cover is made" (a photo taken for the cover, an edit of a frame) and let the user choose.
2. **Define.** With the chosen frame, and only then: piece type and promise. When the `prevent-design-slop` skill is installed, invoke it before drafting the concepts and again in step 6; it only warns. Draft 2 or 3 concepts, all built on that same frame or, without a camera, on the video's own material (or, if the user asks for the visual ideation, explore the directions according to `brand-guide/visual-ideation.md` and keep the best 2 or 3), each with its image, composition and a 4 to 6 word headline.

   The user chooses every image that goes on the cover, the same as takes and sounds: the frame of the subject in step 1, and each background a concept uses (event, place or topic) here. The agent never picks one for them, not even when it is "obviously" the best, unless they asked to go on without them ("Without the user" in `../../PROCESS.md`). Build one candidates sheet per background role, each candidate with a visible number or letter (for still photos, a small HTML grid rendered with `scripts/render.sh`), show it the same way as the frames and say per candidate what it offers. Mark a recommendation, never a preselection.
   **Plan approval (mandatory).** Compose one sample per concept in `cover-src/alt-<letter>/`, with the recommended backgrounds. Present the samples side by side (`compare.sh`, step 7), with the recommendation, and the background sheets together, and ask with the structured question tool which concept or concepts get finished and, as separate questions in the same call, which candidate goes in each background role, so every image is chosen as explicitly as the concept. Beyond those samples, do not cut out, compose or render before that approval, unless the user expressly asks to skip this step. If during composition an image has to change (the frame, a background that does not read, a better photo found later), show the new candidates and ask again before using it.
3. **Cutout.** When the concept has the subject cut out:
   ```bash
   uv run --python 3.11 --with "rembg[cpu]" python <skills>/design-reel-cover/scripts/cutout.py <work>/frames/f_<t>.png <work>/cut.png
   ```
   The default model is made for a person. When the subject is an object, a product or food, add `--model isnet-general-use`. Review the cutout at full size: for a person, the fine edges (hair, accessories, hands) and the object they hold; for an object, thin parts, holes and its real outline.
4. **Compose.** Write the approved concept's HTML in the piece's `cover-src/` (alternative concepts in `cover-src/alt-<letter>/`, never in a temporary folder), starting from its sample, and from the example only where it helps (brand variables, fonts, guides, techniques). Every brand asset (`fonts.css`, logo, icons, textures) is reached by a path relative to the HTML's own folder, never by an absolute path of one machine, so the cover renders the same wherever the workspace is. Draw the props the idea calls for (a calendar, a label, motion lines); stickers and glyphs always come from `brand-guide/assets/icons/`. Adjust the position and size of each element until everything is inside the 3:4, with nothing covering the face or hindering reading. With a face on the cover, compose the approved concept also with the two next best faces of the ten, with the eyes at the same height and the face at the same size: an expression is judged mounted, not on a sheet. They go in the comparison of step 7, with the chosen one marked.
5. **Render.**
   ```bash
   <skills>/design-reel-cover/scripts/render.sh <work>/cover.html <work>/cover.png
   <skills>/design-reel-cover/scripts/render.sh <work>/cover.html <work>/guides.png 1080 1920 guides=1
   ```
   If the red "FONT NOT LOADED" band appears, the brand fonts failed: fix it before continuing. The usual causes, in order: the HTML's `<link>` to `fonts.css` has the wrong relative path (the example assumes three levels below the workspace root); `fonts.css` or a font file it points at is missing; `fonts.css` loads the fonts from the web and there is no network; or the family name in the HTML's `--font-headline` or `--font-label` is not the one `fonts.css` declares.
6. **Visual review (mandatory before showing anything).** The user must not find defects that a careful review would have caught. Review each option like a demanding designer and fix whatever fails before presenting it:
   ```bash
   <skills>/design-reel-cover/scripts/inspect.sh <work>/cover.png <work>/detail
   <skills>/design-reel-cover/scripts/preview.sh <work>/cover.png <work>/prev [left_neighbor.png] [right_neighbor.png]
   ```
   - **Detail at real size** (the 6 crops from `inspect.sh`, one by one; the whole cover is seen scaled down and hides defects):
     - Cutout edges: the fine edges of a person (hair, accessories, hands, ears) and the outline of an object, without halos, bites or leftovers of the original background.
     - Joins between the subject and the background: no murky blend, straight frame edge or outline that cuts off abruptly. If the body does not end cleanly, close it with a graphic device (frame, disc, band) instead of blurring it.
     - Loose fragments of the cutout or gaps (between arm and body, for example) with their own outline.
     - Text: spelling, accents and the punctuation of the piece's language (including opening question and exclamation marks in languages that use them), no letter covered by a sticker, a hand, a shoulder, the head or a prop, clean stroke and shadow, and the face free.
     - Figures: number, unit, what each one measures and what it is a share of, against the claims of the piece's research.
     - Composition: no text below the legibility floor, the accent does not saturate (case by case), balanced lines, no shape touches the text and no third of the 3:4 empty.
     - Elements that touch the canvas edge or overlap without intent.
   - **`-zones.png`:** nothing important outside the blue lines of the 3:4 crop.
   - **`-mini.png` (120 px):** the headline reads and what is happening is understood, with a single focal point.
   - **`-grid.png`:** works next to the profile's neighboring covers (pass the real ones if they exist) and is not a copy of them.
   - Visual review checklist of `brand-guide/visual-identity.md` and that "FONT NOT LOADED" did not appear.
   If anything is fixed, render again and repeat the full review. Only move to step 7 when all options pass it.
7. **Present.** Always show the options in a single image, side by side, with each one's letter and name, the full cover and its view in the grid:
   ```bash
   <skills>/design-reel-cover/scripts/compare.sh <work>/comparison.png "A · Split screen" <work>/a.png "B · Lunch, day 3" <work>/b.png
   ```
   Show that image in the conversation itself, never only its path, as in step 1; in a terminal that shows no images, open it on the user's screen (on macOS, `open`). Explain in one line what each option does and recommend one. With a single option (for example, when iterating), show the cover directly.
8. **Iterate** on the chosen option with the changes the user asks for, repeating render and review.
9. **Record** the approved cover in `social/YYYY-MM-DD-slug/`, following `social/AGENTS.md` when the workspace has one: if `piece.md` does not exist yet (a cover without the earlier steps), create it with the `- Hook:` line copied from `script.md` or `hooks.md` and put the code of the hook's type in the piece's index row; `cover-instagram.png` (`cover-<channel>.png` for another network) in the piece folder; `cover-src/` with the HTML and its images in relative paths (photos and cutouts in WebP, with the `optimize-images` skill when it is installed (`--profile web --formats webp --widths full --light off`) or with `cwebp -q 88 -alpha_q 100`, checking that the render still matches; PNG without either); the Cover section of `piece.md` (concept, composition, headline, file) and the cover concept in the piece's row of `social/index.md`. Discarded alternatives are not part of the record: offer the user to move their `cover-src/alt-<letter>/` folders to the system Trash. One the user asks to keep stays in its `cover-src/alt-<letter>/` folder and is named in the Cover section.

## Deliver

- The final cover shown to the user as in step 7, with its path in `social/`.
- How the cover reaches each channel, said in the chat with the delivery. Only when `flow.schedule` is `true`: `schedule-social-piece` sticks the cover on as the first frames of the video on Instagram, TikTok and YouTube, because Buffer does not take a separate cover, so nothing is uploaded by hand. Otherwise it follows the workspace's own way to publish (`flow.publishSkill` or its instructions); by hand in the Instagram app, it is uploaded as the Reel's cover ("Edit cover" on the share screen, adding the image from the camera roll) and, in that same cover editor, the crop the profile grid will show is adjusted ("Profile grid" in recent versions of the app). Either way, the profile grid shows the central 3:4 and is checked after publishing; changing the cover afterwards is not always available, so review it before.
- Do not publish, schedule or upload anything without explicit approval from the user.

## Improving the skill

When a job confirms a better technique, a recurring composition problem, a change in how Instagram shows covers or a stable preference of the user, tell the user and propose where it belongs: a stable preference of this brand goes in the workspace's `brand-guide/visual-identity.md`, and a change to the method follows "When something in the process fails" of the plugin's `PROCESS.md`: this skill is edited in the plugin's repository, only when `maintainer` is `true`, never in its installed copy, which is replaced when it is updated.
