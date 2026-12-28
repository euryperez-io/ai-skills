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
| Proposal | The cut and the layer map, in text | One frame of each screen, approved before building | One frame of each screen, approved before building |
| Space map | Before the proposal is presented, on frames of the recording | Before the proposal is presented, on its frames, and at the visual test | Before the proposal is presented, on its frames, and at the visual test |
| Sound | Voice, cut hits, featured sounds, optional music | Voice, a whoosh per scene change, featured sounds, optional music | Music (required), a whoosh per scene change, featured sounds |
| Speed | The speed rule of `SKILL.md` | The speed rule of `SKILL.md` | Built at its final pace, never sped up |

"What applies to each format" in `references/quality-control.md` lists every check and criterion per variant.

## Proposal, visual test and review

- **Proposal.** The cut section is the voice-over cut list, or the screen table when there is no voice; the layer map has one row per scene, with how it arrives (`references/proposal-template.md`). What the user approves is one frame of each screen, before anything is built:
  - Each one at 1080x1920 at the instant its screen is complete, with its exact text, the brand's fonts and colors and its real images; an image that does not exist yet is made now. The frames approved in the ideation are used as they are, and the rest reach the same level ("The best three, as real frames" in `references/visual-video/ideation.md`). Compose them as still scenes of the template and take them with `snapshot`, so building the piece only adds the movement and the sound.
  - Run the space map on them: each beat of `edit/space.json` gives `"image"` (the frame), `"face": false`, the subtitle box if the piece has subtitles, and one graphic per block of the scene with its box as seen in the frame and its smallest text. It fails on anything outside the safe zone, in the button column, under the least size of text or touching the subtitle. What fails is fixed before showing them.
  - Show them in the conversation, in order and in a single image, each with its second and one line on what moves and what sounds. A change is made on its frame and shown again. The approved ones stay in `edit/tests/proposal/`.
- **Visual test.** After `check`, take one `snapshot` per scene at the instant it is complete (its start plus about a second, later if its lead visual acts later), run the space map again on those frames and compare each one with its approved frame. Review them at full size, check that the brand fonts loaded, and look at one frame inside each transition. The step ends without asking when every scene looks like its approved frame; the user approves only the ones that changed, each next to the frame it had.
- **Review render and final render.** As in any piece, with the checks "What applies to each format" lists for the variant. A visual video renders fast: about 12 s for 30 s of video.

## See also

- `references/visual-video/ideation.md`: the directions, their frames and the check before each render
- `references/visual-video/scenes.md`: the scenes
- `references/visual-video/template.md`: the base template
- `references/visual-video/without-voice.md`: the pipeline without voice
- `references/visual-video/with-voice-over.md`: the pipeline with voice-over
