# Map of the references

Read at the start of every piece. Each step of `SKILL.md` names the files it needs, and each file is read whole; this map says what every file holds and when it is read, so whatever a step did not name can be found. Paths are relative to the skill's folder.

## Editing system: `references/visual-system/`

The source of truth for the finish and for every number; the other files point to it.

| File | Holds | Read |
|---|---|---|
| `principle.md` | How these files apply against the brand guide, the principle (the creator on camera, the visuals around them) and the base rules | At the start of every piece |
| `brand-tokens.md` | Colors and fonts by role, their tokens in `brand.css`, a light variant | Proposal, build and renders |
| `layouts.md` | The three screen layouts and when each one fits | Proposal and space map, and build when the visuals go ahead of the recording |
| `split-view.md` | Split view in detail: construction, when the cutout fails, variants 2a and 2b, the card inside a to-camera video, the three modes, its reference frames | Proposal, space map and build, when a section uses split view |
| `zones.md` | Canvas, safe zone and how it was measured, button column, subtitle limit, when a logo goes in | Proposal, space map, build and renders |
| `typography.md` | Type scale per role, and legibility and composition (least sizes and how they are measured, balance, space around text) | Proposal, space map, build and renders |
| `subtitles.md` | Subtitle blocks, position, key word, motion, reading time of text read without voice; word limits in languages without spaces | Proposal, space map, build and renders |
| `on-screen-text.md` | Text that does not repeat the voice, key phrases, credential, headlines, labels, lists, figures, quotes, humor label | Proposal, and build when there is text |
| `broll.md` | B-roll timing, functions and modes, screenshots, photos in motion, b-roll behind a cutout | Proposal and build, when there is b-roll or a screenshot |
| `generated-scenes.md` | Screens, chats, documents and data built instead of recorded, and their reference screenshots | Proposal and build, when a scene is built |
| `showpiece-effects.md` | Brand background with the creator cut out, giant typography, dynamic zoom, parallax, and when an effect of the catalog is offered | Proposal, and build when the piece has one |
| `punch-ins-and-sounds.md` | Shot sizes, emphasis zoom, the system sounds and the sound budget, transitions | Proposal, build and renders |
| `motion.md` | Default curves and durations, icons and stickers | Proposal and build |
| `sound.md` | Voice level, effects, music, rhythm, room tone | Proposal and build |
| `color.md` | Rec. 709, HDR clips, skin and matching | Ingest |
| `opening-and-closing.md` | The spectacular hook without music, what the first 2 seconds have to say, no opening card, the series intro, the end | Proposal and build |
| `formats.md` | Per-format adjustments | Proposal |

## Visual video: `references/visual-video/`

| File | Holds | Read |
|---|---|---|
| `format.md` | What a visual video is, its two variants, what changes from a talking-head piece, and its proposal, visual test and review | Every step of a visual video |
| `ideation.md` | The rules of a visual-only video, its 6 to 8 directions, the three shown as frames, the place of the text, the check before each render | Before the script's screens or the proposal of a visual-only video, and before each of its renders |
| `scenes.md` | One lead per scene, the visual that acts, sources, transitions, hook, close, text on a scene | Proposal, build and renders of a visual video |
| `template.md` | The base template in `assets/visual-video/`, the attributes its script reads, a source that zooms, the chain inside a scene, tracks, `check` warnings | Build of a visual video |
| `json-builder.md` | `build-visual.py` and its scene spec | Build of a visual video |
| `without-voice.md` | Scenes from the script, timing by reading, `verify-scenes.py`, music, sounds, speed | A visual video without voice |
| `with-voice-over.md` | Choosing the voice, recording, analysis, cut, scenes on the words, hook, subtitles, music and sounds, checks | A visual video with voice-over |

## HyperFrames recipes: `references/hyperframes/`

| File | Holds | Read |
|---|---|---|
| `cli.md` | How `$HF` runs, the paths, the composition contract | Build and renders |
| `project.md` | The project folder, `brand.css`, fonts, several formats of a piece | Build |
| `preparing-clips.md` | `probe-media.sh`, the encode every video gets, HDR to SDR, b-roll and photos, the master size for punch-ins | Ingest and build |
| `clearer-voice.md` | Treating a voice recorded in a b-roll | Proposal and build, when a b-roll voice must be heard |
| `cut-master.md` | `clip.mp4` and `cut.json` with `build-cut.py`, the cut list, `verify-cut.py`, and the voice level | Proposal, build and renders |
| `composition.md` | The base `index.html` and the track convention | Build (a visual video follows its track convention) |
| `text.md` | Subtitles, beat headline, label, giant typography | Build |
| `camera.md` | Punch-ins and emphasis zoom with sound, cut hits, `verify-sfx.py`, picture in picture | Build and renders |
| `screens.md` | Floating screenshot and window, dynamic zoom, magnifier on a document, parallax | Build, when the piece uses one |
| `cutout.md` | Brand background with the creator cut out and the cutout engines, the split view card and head, split view with b-roll on top, graphics behind the creator, fixing a cutout, `check-cutout.py` | Build, when the piece has a cutout |
| `special-effects.md` | Freeze with depth, closing gesture over the lens, a real object in 3D, letters in a scene, props that follow a face | Build, when the piece uses one |
| `visuals-before-recording.md` | Building the visuals on a stand-in and the b-roll page | When the visuals go ahead of the recording |
| `music-bed.md` | Building and placing the music bed, `verify-music-end.py`, the two versions the user chooses the music from | Build and renders, when there is music |
| `review-page.md` | The page the user watches the review render on: building, serving and checking it, its levels and when they are deleted | Review render and final render |
| `speed-and-encode.md` | `final-encode.sh`, b-roll at the inverse of the speed, sections at different speeds | Build, review render and final render |
| `design-variants.md` | Showing two or three real variants of a detail | When a detail has to be decided |
| `render.md` | `check`, `snapshot`, render and review commands, render problems, known `check` warnings | Build, review render and final render |
| `traps.md` | Composition traps and GSAP traps | Build |

## The other files

| File | Holds | Read |
|---|---|---|
| `references/proposal-template.md` | Template for the edit proposal, the layer map and the space map | Proposal |
| `references/quality-control.md` | The layout gate, the render review, binary criteria, what applies to each format, export preset, platform limits | Visual test (the layout gate), review render and final render; the proposal of a piece for one platform other than Instagram |
| `assets/effects/README.md` | The catalog of effects, over the shot and on the whole frame: what each one is for, placing it, checking it and making a new one | Build, when the piece has one |
| `assets/layout-references/` | The approved reference frame of each layout: split view, split view with the subtitle at the seam, full camera, graphic only | The layout gate |
| `assets/visual-video/` | The base template of a visual video: a HyperFrames project with five example scenes | Build of a visual video |
