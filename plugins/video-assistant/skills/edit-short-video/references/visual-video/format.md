# Visual video

A visual video is a short vertical piece with no camera take: full-frame scenes of motion graphics, plus screenshots, b-roll or generated images when the piece has them. Nobody is on camera in any frame, whether someone is heard or not. It suits news, an announcement, a figure, a comparison, a set of steps or a product scene, and it usually runs 15 to 45 s: without a face, each extra second has to be earned by a new screen.

It comes in two variants, the kinds **voice-over** and **visual only** of the process, chosen in step 1:

- **With voice-over.** A voice tells the piece and sets the timing; the screen shows what the voice names and carries the subtitles.
- **Without voice (visual only).** The images tell the piece and what appears written on screen is the whole script; each screen lasts what it takes to read, and music and effects carry the sound. Its images are chosen before the building, unless the user skips it, with the ideation of `references/visual-video/ideation.md`, which also holds the rules of the kind and the check before each render.

The files of `references/visual-video/` hold what is specific to the format. Everything they do not mention is the same as in a talking-head piece and lives in the other references: brand tokens, canvas and zones, type scale, motion and sound numbers in `references/visual-system/` (`brand-tokens.md`, `zones.md`, `typography.md`, `motion.md`, `sound.md`); the project, the recipes, the render and the final encode in `references/hyperframes/`; the review and the export preset in `references/quality-control.md`.

## What changes from a talking-head piece

| Step | Talking head | Visual video with voice-over | Visual video without voice |
|---|---|---|---|
| Source | Camera recording in `source/recording/` | Voice recording in `source/recording/` and `script.md` | `script.md`, with the direction chosen in the ideation, if any |
| Analysis | A word-level transcript of every recorded clip (`words.json`) | A word-level transcript of the voice recording (`words.json`) | None |
| Cut master | `clip.mp4` and `cut.json` | `voice.wav` and `cut.json` (`build-cut.py single --voice-only`) | None |
| Timing comes from | The words of `cut.json` | The words of `cut.json` | The reading time of each screen |
| Screen layout | Around the creator, or split view | Full-frame scenes | Full-frame scenes |
| Subtitles | Below the face | In the standard position, no face to avoid | None |
| Space map | Before the proposal is presented, on frames of the recording | At the visual test, on frames of the composition | At the visual test, on frames of the composition |
| Sound | Voice, cut hits, featured sounds, optional music | Voice, a whoosh per scene change, featured sounds, optional music | Music (required), a whoosh per scene change, featured sounds |
| Speed | The speed rule of `SKILL.md` | The speed rule of `SKILL.md` | Built at its final pace, never sped up |

"What applies to each format" in `references/quality-control.md` lists every check and criterion per variant.

## Proposal, visual test and review

- **Proposal.** The cut section is the voice-over cut list, or the screen table when there is no voice; the layer map has one row per scene, with how it arrives (`references/proposal-template.md`). There is no framing to measure, so the space map is not part of the proposal.
- **Visual test.** After `check`, take one `snapshot` per scene at the instant it is complete (its start plus about a second, later if its lead visual acts later), and run the space map on those frames: each beat of `edit/space.json` gives `"image"` (the frame), `"face": false`, the subtitle box if the piece has subtitles, and one graphic per block of the scene with its box as seen in the frame and its smallest text. It fails on anything outside the safe zone, in the button column, under 36 px or touching the subtitle. Review the frames at full size, check that the brand fonts loaded, and look at one frame inside each transition.
- **Review render and final render.** As in any piece, with the checks "What applies to each format" lists for the variant. A visual video renders fast: about 12 s for 30 s of video.

## See also

- `references/visual-video/ideation.md`: the directions, their frames and the check before each render
- `references/visual-video/scenes.md`: the scenes
- `references/visual-video/template.md`: the base template
- `references/visual-video/without-voice.md`: the pipeline without voice
- `references/visual-video/with-voice-over.md`: the pipeline with voice-over
