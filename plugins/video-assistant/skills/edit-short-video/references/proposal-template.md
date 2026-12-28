# Edit proposal

File: `social/<piece>/edit/proposal.md`. It is what the user reads before any render exists. Write it in the user's language (or the one the workspace instructions set), so it is understood without opening the project: timings, what is seen, what is heard and why. Translate the headings and labels of the template below into that language. The template is written for a talking-head piece; the notes after it say what a visual video writes in each section.

```markdown
# Edit proposal: <working title>

- Status: draft | approved (YYYY-MM-DD)
- Source: `source/recording/<file>.mov` (<duration>, <resolution>, <fps>, SDR or HDR); b-roll: <list>
- Platforms and target duration: <IG, TikTok, Shorts, LinkedIn>; <N> s; warnings of the space map in each one, fixed or justified: <list or "none">
- Format: educational | demo | opinion | progress update | sketch | community or event | visual video (with voice-over | without voice) | other (describe)
- Screen layout: full camera (camera only) | visuals around the creator | split view 2a (subtitle at the seam) | split view 2b (subtitle below the face) | full-frame scenes (visual video); split view sections inside the to-camera video (which); why
- Color: <the piece's main color or background and why, when the brand guide admits several; dark or light variant, when it defines both>
- Script: `script.md` (yes or no); Approach: direct | story; Hook: <type and line>
- Speed: <normal | 110 % with its close alternative (108 or 112 %) for the user to choose | the speed the brand guide sets>

## Proposed cut

| Segment | Time in source | Sentence | Shot | Note |
|---|---|---|---|---|
| 1 | 00:00.4 to 00:03.1 | "..." | A (100 %) | opening |
| 2 | 00:03.6 to 00:07.9 | "..." | B (112 %) | filler word removed at 3.2 |

Resulting duration: <N> s. Removed: <silences, filler words, false starts, repetitions, with times>. Kept: <breaths or pauses with a function>. In a recording by sentences: the chosen take of each sentence and the pauses; the discarded ones are explained only where there was a doubt or the take the user chose had to change. Framing limit: <what stays out of the frame and the crop that leaves it out>.

## Layer map

| Time | Beat | On screen | On-screen text | B-roll and function | Transition and sound |
|---|---|---|---|---|---|
| 0.0 to 2.8 | Hook | Creator shot A cut out, slow push-in; behind, what the piece is about in drifting layers | Hook word at double size in the accent with a scale hit; the rest below it, with a shadow; no subtitles | none | zoom hit with the main emphasis hit on the hook word; the objects exit toward the next shot in a whip transition with its whoosh; no music |
| 2.8 to 6.0 | Promise | Creator shot B | "Fact" label | none | shot cut with a cut hit; the music enters under the voice |
| ... | ... | ... | ... | ... | ... |

## Space map

`tests/space-map/space-map.png` and its report: one real frame per beat with the face, the subtitle and each graphic at real size. One map per screen mode when the piece has several. Everything fits; what did not fit is already solved in the layer map (another place, another size, card or removed).

## Subtitles

One line of 2 to 4 words below the face, key word in the accent. Sections where the subtitle moves or is hidden, and why: <list or "none">. Planned key words per block: <list>. Names and figures to check in the transcript: <list>.

## Showpiece effects

- Brand background behind the creator: <sections and reason>
- Giant typography: <figure and section> (one per video)
- Dynamic zoom: <section, target window>
- Parallax: <screenshot and section, or "not applicable">
- Effects of the catalog: <for each one, its `id`, its time and words, what will be seen and why there; or "none fits">

## Sound

- Music: <yes or no>; character: <mood, energy, BPM, instrumentation>; the two beds of the review, with source and license, and the favorite: <list>, or the one already decided
- SFX: <list per moment: time, type, catalog file>
- Voice: normalization to -14 LUFS, cleanup <yes or no and why>

## Open items and questions for the user

- <missing material, open decisions, claims to verify>
- Conflicts: <two elements that want the same place or second: what each gives, the frame that shows it and the one proposed>
- Left out: <ideas of the script or of the user that did not go in, with the reason>
```

In a visual video:

- **Frames.** One of each screen, in `tests/proposal/`: they are what the user approves (`references/visual-video/format.md`), and this file holds the rest.
- **Source.** The voice recording (`source/recording/<file>`, with its duration) or "no voice", and `script.md`.
- **Proposed cut.** With voice-over, the same table without the "Shot" column: the best reading of each sentence and what was removed. A piece where nobody speaks has no cut; the section is the screen table, and the resulting duration is the sum of its last column:

  | Scene | Exact text | Words read | Lead visual and seconds it needs | Arrives | Duration |
  |---|---|---|---|---|---|
  | 1 Hook | "..." | 8 | label struck out, 0.6 | (frame 0) | 3.1 |
  | 2 | "..." | 12 | the label becomes the source window, line marked, 0.6 | as an object | 4.7 |

  The duration of a scene follows `references/visual-video/without-voice.md`, and `scripts/verify-scenes.py` checks it once the project is built.
- **Layer map.** One row per scene: its central image, with its planes, its light and the camera move that leads to the next one; its lead visual and what it does, its text, how it arrives (from behind, from the side or as an object) and its sounds.
- **Space map.** On those frames.
- **Subtitles.** With voice-over, the same section without the face: default position, sections where a key phrase replaces the subtitle. Without voice: "none".
- **Showpiece effects.** Only giant typography, the dynamic zoom into a window and the effects of the catalog that need no camera apply; the others need the creator on camera.
- **Sound.** Without voice, music is required and the "Voice" line is left out; the bed is leveled to -16 LUFS and the final encode brings the mix to -14.
- **Speed.** Without voice: "built at its final pace".

Rules:

- Every b-roll carries a function from the closed list (illustrate, show the demo, compare, establish the location, cover a cut). If it has none, it does not go in.
- Every sound is tied to a specific movement in the layer map.
- Mark as an assumption everything the user has not said (for example, the order of two takes). Ask only what changes the edit.
- When approved, change the status to "approved" with the date and do not rewrite the proposal afterwards: if the edit changes during review, add a "Changes after review" section with what was agreed.
