# Quality control and export

The agent reviews everything before showing it: first the layout gate, then, on a render, the review below and the binary criteria. Both are written for a talking-head piece; "What applies to each format" says which checks and criteria a visual video runs, replaces or leaves out. Whatever does not pass is fixed all together and rendered again once. The list is reported (in the user's language) to the user along with the deliverable; it is not their job to find these failures. Brand values (fonts, palette) are those of the workspace's `brand-guide/visual-identity.md`, mapped to roles in `references/visual-system/brand-tokens.md`.

## Layout gate

No frame, preview, render or deliverable reaches the user before this gate passes on it: the frames of the visual test, the renders of the b-roll page, the review render and the deliverable. If something does not pass, it is not shown: it is fixed, or the agent stops and tells the user what failed and the options. A degraded substitute (the split view card without the head sticking out, the take in a box, one layout swapped for another, an effect replaced by a simpler one) is never shown in silence: it is proposed, and it goes in only with the user's yes.

- **The sections.** `edit/layouts.json` lists every section of the piece with its layout (`split`, `full-camera`, `graphic-only`, `around`, `cutout` or `scene`) and its times in the composition, written from the approved layer map; a split section also declares where its subtitle goes (its box at the seam, or `false` below the face); at the visual test each section names its `snapshot` frame in `image` instead. The format is in `scripts/check-layouts.py --help`.
- **The run.** On a render, `scripts/check-render.sh <render> edit/layouts.json edit/tests/layouts --topic "<word the viewer would search for>,<another one>" --cut edit/project/cut.json [--speed S] [--bg "<dark background>"] --references edit/tests/layouts/approved` checks the strips, the size of the text, the pace and the layouts together ("Render review" below), with a frame of every take of every section (at least one every 4 s); `--speed` is the speed `final-encode.sh` applied, for the deliverable, and `--cut none` is for a video without a cut (the stand-in of visuals built before the recording). At the visual test, `uv run -q --python 3.11 --with numpy --with pillow --with "rembg[cpu]" --with "mediapipe<0.10.22" python <skill-dir>/scripts/check-layouts.py edit/layouts.json edit/tests/layouts --bg "<dark background>"`. Exit code 0 passes; 1 is a failing frame; 2 means something could not be measured or compared (a layout without its approved frame in `--references`), which is not a pass either.
- **What it measures.** On the creator's real silhouette: present where a layout has them and absent in graphic only; the head never cut by a straight line (a box or a card edge), also on every frame of a change of mode into or out of split view, where the head leaves and enters whole with its card; in split view, the head sticking out at least 100 px above the edge (the floor of the check; the design's 150 to 250 px is checked by eye against the reference), the card reaching both sides of the frame and the hair 40 px or more from the subtitle at the seam. These checks catch the usual failures, not every one.
- **What the eye checks.** `edit/tests/layouts/layouts.png` sets each layout's frames next to its approved references: the piece's own, which are the frames of each layout the user approved at the visual test, saved as `edit/tests/layouts/approved/<layout>.jpg` (`split.jpg`, `full-camera.jpg`…) and passed with `--references edit/tests/layouts/approved` on every later run, and the plugin's in `assets/layout-references/` for split view, full camera and graphic only. Each frame has the structure of its reference (positions, spacing, what sticks out of the card and what hides, the subtitle centered in the seam, the label on the window's corner), the creator whole, and the safe zone, the button column and the subtitle floor clear (drawn on every frame). `layouts.md` holds the measurements and this checklist, ticked before showing.

## Render review

Composition, before rendering:

- `check` with no errors, except the known one of `references/hyperframes/render.md`. A lint error can switch off the layout and overlap audits, which then report 0 samples as if everything were fine.
- Overlap warnings are reviewed one by one. What is intentional is marked with `data-layout-allow-overlap` on the specific block, so that any new warning is a real problem.

Image, on the render:

- Sheets with one frame per second of the whole video, 60 frames per sheet (`ffmpeg -i <render>.mp4 -vf "fps=1,scale=216:-2,tile=10x6" ../tests/<folder>/sheet-%02d.png` writes as many sheets as the duration needs), all looked at in full, and a full-size crop of every graphic with text, at its moments of change (entries, exits, transitions) and not only mid-scene (`scripts/review-frames.sh` extracts full-size frames at given times).
- Look for: text covered by another element or touching it (12 px of space minimum), lines without subtitles or loose subtitles, dead space in brand backgrounds, elements that linger into the next idea and objects that cross a text.
- No double image: `uv run -q --python 3.11 --with numpy python scripts/check-screen-changes.py <render> [--speed S]` exits with 0. It looks at every change of screen and fails when two screens are seen at once, which a fade does where a clean cut belongs. Only what the piece asks for (a dissolve the user approved, the intro of a series) goes in `edit/overlaps.json`, with its seconds and its reason, and is passed with `--overlaps`. It does not see an element that fades over another while the rest of the screen stays: the frames of every change are still looked at.
- One run measures the rest: `scripts/check-render.sh`, as "Layout gate" writes it for a piece with the creator on camera, and `scripts/check-render.sh <render> --topic "<word the viewer would search for>,<another one>" --edit social/<piece>/edit [--cut edit/project/cut.json] [--speed S]` for a visual video, with the cut when it has a voice. It runs as soon as the piece is assembled, without anyone asking for it, and again on every render that is going to be shown. **What it finds is work for the agent, never a list for the user**: each thing is looked at in its frame, what is weak is fixed, and the piece is rendered again before anyone sees it.
  - Size of the text (`scripts/check-text-size.py`): every text at the least size of the workspace or more, as seen on the frame: without one, 56 px a sentence and 48 px the rest. Its first line says which sizes hold. The small text goes larger, with fewer words or on a screen of its own. Only what is not there to be read (the menus around the line that matters on a real screen, the small logo of the brand) is declared in `edit/small-text.json`, with its seconds, its box and its reason.
  - Pace (`scripts/check-pace.py`): `STILL`, 2 seconds or more in the middle of the video without anything new on screen, also when there is text to read, or 5 with a person on camera, who already moves and talks; and `LONG`, a closing that stays still for longer than it takes to read it and react, 3 to 4 seconds. A still stretch gets the next thing sooner, its text part by part as it is said, or fewer seconds; a movement added only to pass is not a fix. The one that has to be still (a silence, a gesture, an object to look at) is declared in `edit/holds.json`, with its seconds and its reason.
  - The first 2 seconds say what the video is about, read or heard.
- Nothing of another brand: `uv run -q --python 3.11 --with numpy python scripts/check-brand.py social/<piece> [<cover>]` exits with 0. It compares every sound, logo and color of the composition with the ones other brands declare in `"identity"` of their `video-assistant.json`, and fails when one is theirs or can be taken for theirs: a sound with the same notes in another timbre is one. It is replaced, never adjusted until it passes. A piece about another brand names it in `piece.md` (`- Brands:`). Without other brands declared it says so, and the check is by ear and eye.
- Seen for the first time, by someone who does not know the piece ("Seen for the first time" below).
- Every figure on screen, read on the frame, matches its claim in the research: number, unit, what it measures and what it is a share of ("Proof" in the plugin's `PROCESS.md`).
- What depends on measurements (text on one line, distance between text and object, size after scaling) is measured, not estimated by eye.
- The render is watched in motion at phone size, by the agent, before the user is told that it is ready: they watch it once and it is not their job to find these failures (`references/hyperframes/review-page.md`).

Audio, measured on the render:

- First syllable of each line: the level of the first 0.3 s of each take matches that of the voice clip without effects or music. If a cut hit raises or masks it, shorten its tail so it ends before the first syllable.
- `scripts/verify-sfx.py` clean: every effect at least 6 dB under the voice in a word it overlaps, at least 10 dB for cut hits. A run that reports no effects checked is a failure, not a pass.
- A synthetic or cloned voice says every name of a company or a product in one go: `check-names.py` of the `analyze-video` skill, with the voice and the times of its words, exits with 0. It fails on a pause inside a name, which a transcription does not show because it writes the name whole.
- Survives the platforms' compression. Instagram, TikTok and YouTube can serve a low-bitrate HE-AAC stream (weak connection, mobile data, the first seconds after publishing), and a voice with dense effects under it (a marker stroke, a scratch, several hits in a row) comes out garbled there even when the render sounds clean. On the deliverable, `python3 scripts/compressed-audio-test.py social/<piece>` encodes it as HE-AAC at 48 and 32 kbps (with a light video to find each moment) and lists the moments with effects; both files go to the user in the conversation, as they are, with those seconds; the user listens to the opening and every one of those moments, because the ear judges what no measurement does: a voice that is understood but sounds bad. A damaged moment gets its effects lowered under that speech (6 dB is usually enough), the deliverable is encoded again and the listening repeats. The user's approval is recorded with `--listened` in `edit/compressed-audio.json`, tied to that exact file by its SHA-1. When the user asks to go on without listening, `--measured` compares the compressed files with the deliverable (its words, loudness, peak, level of every second and length) and, if every figure is within its limit, records them as an acceptance by measurements: `piece.md` and the message to the user say that nobody listened, and `--listened` is never used for it. Without one of the two the piece is not scheduled or published, and a deliverable that changes afterwards needs the test again. With several deliverables, each one has its own test and approval (`--export <file>`).
- The music reaches the end: `uv run -q --python 3.11 --with numpy python scripts/verify-music-end.py <deliverable> --from <second where the last word ends>` exits with 0.
- Music present throughout the video: the lows below 80 Hz of the render (`-af "lowpass=f=80,lowpass=f=80,volumedetect"`) stay above those of the voice master without music (`clip.mp4`, or `voice.wav`) in every window of about 5 s from when the music enters. A window equal to the master is a window without music. A piece without voice has no master to compare with: there, `ffmpeg -i <deliverable> -af silencedetect=noise=-50dB:d=0.5 -f null -` reports no silence.

## Seen for the first time

Whoever made the piece knows where to look, so they never miss anything in it. Before each review render is shown, someone who does not know it watches it: a new session or an independent agent that receives the video and nothing else (no script, no proposal, no conversation).

1. It watches the video once, at normal speed, with its sound and without stopping or going back. When it cannot open a video, it receives its frames in order, on sheets of 2 seconds with 4 frames a second (`ffmpeg -i <render>.mp4 -vf "fps=4,scale=480:-2,tile=4x2" ../tests/first-watch/%02d.jpg`), with the words that are heard in each one, and goes through them once, without going back to a sheet.
2. It answers, for each stretch: what it read, what it saw happen, what it did not have time to read or see, and what the video is about.
3. The agent compares the answers with what the piece had to say. What was missed, or read halfway, is fixed before the user sees the render: the usual cause is a text to read and an action to follow at the same time in two places ("One thing to look at at a time" in `references/visual-system/principle.md`), and the way out is one after the other, or both in the same place. Then someone else who has not seen it watches the new render.

Subtitles that transcribe the voice are not a second thing to look at when they are short and close to what is being looked at.

## Binary criteria

System
1. No font outside the brand's display and text fonts (plus the monospace, in pieces with windows of code or data). The fonts loaded in the render (check a frame with text at full size).
2. Text sizes only from the scale in `references/visual-system/typography.md`, one value per role and at most four in the piece. Animated key phrases: at most one every 20 to 25 seconds (two or three in a one-minute Reel), never with their subtitle at the same time and never a headline per beat, other than the number and the name of each point in a list.
3. No color outside the brand palette.
4. Same margins and alignments throughout the piece.

Zones
5. No essential element outside x 60 to 1020 and y 210 to 1680, nor in the button column (x 945 to 1080 between y 1095 and 1850).
6. No subtitle box ends below y 1400.

Motion
7. No linear animation except continuous drifts.
8. Entries of 300 to 500 ms (up to 800 full screen); exits of 150 to 250 ms and shorter than their entry. Subtitles (100 to 150 ms in, 100 ms out) and the emphasis zoom (120 ms) have their own numbers in `references/visual-system/subtitles.md` and `references/visual-system/punch-ins-and-sounds.md`.
9. Bounce on only one element per scene and never on subtitles.
10. No zoom or shot change without a change of idea, and none without sound.
11. Continuous motion in parallax and drifts: no speed jumps.

Density
12. Never more than two simultaneous graphics besides the creator.
13. Every b-roll with a function named in the proposal and synced with the line.
14. Text that is not a subtitle: 6 words at most, names the idea.
15. Subtitles on one line of 2 to 4 words, in the position the piece set (by default below the face while the creator is on camera), no emojis and no all-caps text, names and figures checked.
16. No frozen frame of the creator anywhere in the piece.
17. Dynamic zoom: the window fills the width and does not cut text.

Legibility and composition
18. No text that has to be read below the least size ("Legibility and composition" in `references/visual-system/typography.md`), labels, names, sources, code and screenshots included, as `scripts/check-text-size.py` measures them on the frame, and nothing the piece wrote is declared in `edit/small-text.json`; supporting text does not look tiny or compete with its headline.
19. The accent color does not saturate the screen (judged case by case); balanced lines, no single word alone on the last line of a headline or a punchline.
20. No shape or graphic element touches a text; every text sits at least 20 px inside its own box (card, tile, screen) and never runs out of it; no text covers the creator's face or gets in the way of reading by crossing their body; no hand, shoulder, head, object or scenery covers a text while it has to be read, and an object that passes in front of a word does it whole, with a clean edge; no dead space in cards and brand backgrounds.

Sound
21. Voice and final mix between -16 and -14 LUFS integrated, with the true peak at -1 dBTP or lower: `scripts/loudness.sh` exits with 0 on `clip.mp4` and on the deliverable.
22. Every punch-in, shot cut, zoom and card entry carries a sound; no sound on a cut without a change; never two identical sounds in a row; no SFX masks a syllable (`verify-sfx.py` clean; cut hits attack on the cut frame).
23. Music silent during the hook and entering right after it, about 17 dB below the voice, without lyrics, present with no gaps or restarts from when it enters to the last frame, where it dies softly (`scripts/verify-music-end.py`), never cut dead; license recorded in `piece.md`.

Color
24. All clips in Rec. 709; no HDR clip without `--sdr`.
25. The creator's skin consistent across shots.

Cuts and framing
26. No frame shows anything beyond the framing limit of the approved proposal (what the brand guide or the user wants out of the frame), including the sections with the creator cut out and the intro.
27. No take shows the face changing on the way in or out (from rest to speaking, eyebrows, relaxing, the lips closing, pressing or smiling after the last word, looking away, starting a movement): each take uses its exact cut (from `sentences.json` when the takes flow of `analyze-video` made it, whose `check-cuts.py` sheets with `chosen` confirm it). In the render, check the frame of every join.
28. Between takes, only the gap of the exact cut and the pauses of the script with real image: `scripts/verify-cut.py` clean on the master (no frozen frame, no click at a join, no speech inside a pause, frames and audio equal to `cut.json`).

Message
42. The piece keeps its approach ("Concept" of `script.md`; direct when it says nothing). With the direct one, these are failures in the voice, the headlines and the graphics: an invented scene, a character, an opening metaphor that hides what the video is about, suspense, a closing line that says nothing. A visual world or a metaphor is there only because the user asked for it or chose it next to a direct direction, and `script.md` says so.
43. Proof on screen is data of the official source or real work by others, with the source visible; nothing made for the piece is presented as proof.

Delivery
29. The hook is spectacular: slow push-in, one or two zoom hits (never one per word), its shot changes as effect transitions on the camera shots too, all with impactful sounds that stay under the voice, what the piece is about or darkened b-roll moving from frame 0, the hook word at double size in the accent and the rest legible over the image without a box and without covering the gesture, the strongest shot of the material opening the piece with no title over it, and an exit that leads to the next shot (or a still hook declared as the sketch's joke). Unless the brand guide or `closing.scene` defines them: no logo or card before the hook, no graphic that delays or covers the first word of the voice, no logo as a signature and no closing card. If the piece belongs to a series with a defined intro, the intro goes right after the hook and matches the one in the series plan. The piece ends on the payoff and the call to action the script closes with, and the cut of the image is hard.
30. Duration within what is recommended for the platform.
31. Correct export preset (below) and file in `social/<piece>/export/`.
38. The zone of each platform the piece goes to: `scripts/space-map.py` with `"platforms"` in `space.json`. Every warning is fixed or justified in the proposal.
39. With `closing` configured, `scripts/verify-closing.py` exits with 0 on the render: the brand's mark whole and in its box, its sound in the mix.
47. No double image in any change of screen: `scripts/check-screen-changes.py` exits with 0, and whatever `edit/overlaps.json` allows was asked for by the piece.
48. Every sound, logo and color is this brand's, or of a brand the piece is about: `scripts/check-brand.py` exits with 0.
49. A synthetic or cloned voice says the names of companies and products without a pause inside: `check-names.py` of `analyze-video` exits with 0.
50. The small logo the brand guide asks for is on screen from the first frame to the last, in the same place and size, and covers nothing that has to be read (`references/visual-system/zones.md`).
51. Nothing stays still without a reason, the closing lasts what it takes to read it and react, and the first 2 seconds say what the video is about: `scripts/check-pace.py` exits with 0, and what `edit/holds.json` declares is still because the piece needs it.
52. One thing to look at at a time: never a text to read and an action to follow at the same time in two places. Someone who had not seen the piece watched this render in motion and missed nothing that matters.
40. The final render is the approved review: `scripts/compare-renders.py`, which compares the length, the picture, its colors and the sound, says "Equal". If it does not, look at each stretch, fix what was not asked for and tell the user the rest.

Visual video
41. Visual only: the seven checks of "Check before each render" in `references/visual-video/ideation.md`.
32. The hook builds from frame 0: its first block and first word are on screen on frame 0, the headline and the lead visual are complete within about 2 s, and nothing stays half entered after that.
33. `scripts/verify-scenes.py` exits with 0 on the project: every scene starts on its word (with voice-over) or holds its reading time without dragging (without voice: 0.3 s per word read, up to 12 words per scene), and stays on screen through the next scene's transition.
34. Every scene has one lead visual that acts once and then stays still, before its accent lights up; a single protagonist focuses in and the rest does not repeat its entry; only the closing scene may be text only. Scene changes are camera or depth moves (from behind, to the side, or one object becoming the next, at most once), each with its sound, never a fade.
35. A fact that rests on a source shows the source in the brand window, with its key sentence marked and its origin and date legible on the phone.
36. The piece closes on the payoff and the call to action, held for its reading time, then the hard cut of the image; nothing after it. When the brand guide defines a closing screen or `closing.scene` is set, it is that screen, and its character or mascot, if it has one, appears only there, without distortion and still after its entry.

Built scenes and labels
44. Every phone looks like one in use, and every click has its reaction and leaves its new state (`references/visual-system/generated-scenes.md`).
45. No label is the generic card (rounded box, side bar, pill) unless the brand guide or the user asked for it.

Cutout
46. `scripts/check-cutout.py` exits with 0 on every cutout, and its edge was looked at frame by frame.

Layouts
37. The layout gate passes on the deliverable: every section in its approved layout and like its reference, the creator's head whole and, in split view, sticking out of a full-width card; no section on a substitute the user did not approve.

## What applies to each format

A check that does not apply to a format is not run on it: every script below exits with a non-zero code when the file it measures is missing, so none of them can pass by seeing nothing.

| Check | Talking head | Visual video with voice-over | Visual video without voice |
|---|---|---|---|
| `scripts/probe-media.sh` | Every source file | The voice recording and any b-roll | Any b-roll |
| `scripts/build-cut.py` | `master` or `single` with `--vf`: `clip.mp4` | `single --voice-only`: `voice.wav` | Not run: there is no cut |
| `scripts/verify-cut.py` | Frozen image, clicks, pauses, length | Clicks, pauses, length; no image to check | Not run: no `cut.json` |
| `scripts/loudness.sh` on the master | `clip.mp4` | `voice.wav` | Not run; the music bed is leveled with `--target -16` |
| `scripts/space-map.py` | Before the proposal is presented, on frames of the recording | On the `"image"` frames of the proposal, before it is presented, and on those of the composition at the visual test | The same as with voice-over |
| `scripts/verify-scenes.py` | Not run: the composition has no scenes | Scenes on their words, subtitles present | Reading time of each scene, music present, no subtitles |
| `scripts/verify-sfx.py` | Effects against the voice of `clip.mp4` | Effects against the voice of `voice.wav` | Not run: there is no voice to mask |
| `scripts/check-cutout.py` | Every cutout of the creator | Not run: no camera take | Not run |
| `scripts/check-clips.sh` | Prepared b-roll | Prepared b-roll, if any | Prepared b-roll, if any |
| `check`, `snapshot`, frame sheets | Yes | Yes | Yes |
| `scripts/check-render.sh` (strips, size of the text, pace and first 2 seconds), as soon as the piece is assembled and on every render shown | Yes, with `edit/layouts.json`, which sets the pace at 5 seconds | Yes, with `--edit` | Yes, with `--edit` |
| Seen for the first time, before each review render is shown | Yes | Yes | Yes |
| Layout gate (`scripts/check-layouts.py`) | Every frame and render shown, and the deliverable | Not run: its scenes have no camera layout; each one is checked at the visual test | Not run, the same way |
| `scripts/final-encode.sh` and its `loudness.sh` measurement | Yes, at the speed of the piece | Yes, at the speed of the piece | Yes, without `--speed` |
| First syllable of each line | Yes | Yes, against `voice.wav` | Not applicable |
| `scripts/compressed-audio-test.py`, listened by the user, or accepted by measurements if they ask to go on without listening | Yes | Yes | Yes: music and effects can garble too |
| Music present | Lows against `clip.mp4` | Lows against `voice.wav` | `silencedetect` reports no silence |
| `scripts/verify-music-end.py`, on the bed and on the deliverable | Yes, if it has music | Yes, if it has music | Yes |
| `scripts/check-screen-changes.py`, on every render shown and on the deliverable | Yes | Yes | Yes |
| `scripts/check-brand.py`, on the composition and the cover | Yes | Yes | Yes |
| `check-names.py` of `analyze-video` | Not run: the voice is recorded | With a synthetic or cloned voice, on `voice.wav` and its `cut.json` | Not run: there is no voice |
| `scripts/compare-renders.py`, on the final render | Yes | Yes | Yes |
| `scripts/verify-closing.py`, with `closing` configured | Yes | Yes | Yes |
| Transcript of the export | Yes | Yes | Not run: `piece.md` records the scenes and their durations |

| Criteria | Talking head | Visual video with voice-over | Visual video without voice |
|---|---|---|---|
| 1 to 9, 11 to 13, 17 to 19, 21, 23, 24, 30, 31 | Apply | Apply | Apply (21 on the deliverable only; 23 with the music as the lead, not under a voice) |
| 10, 22 | Apply | Apply, reading "scene change" for "shot change" and "cut" | Apply the same way; nothing can mask a syllable |
| 14 | Apply | Applies | Replaced by the screen text limits of `references/visual-video/scenes.md` |
| 15 | Apply | Applies, in the default subtitle position | Not applicable: no subtitles |
| 16, 25, 26, 27 | Apply | Not applicable: no camera take | Not applicable |
| 20 | Applies | Applies, without the face clause | Applies, without the face clause |
| 28 | Applies | Applies to `voice.wav`, without the image clauses | Not applicable |
| 29 | Applies | Replaced by 32 | Replaced by 32 |
| 32 to 36 | Not applicable | Apply | Apply |
| 38 to 40, 47, 48, 50, 51, 52 | Apply | Apply | Apply |
| 49 | Not applicable | Applies, with a synthetic or cloned voice | Not applicable |
| 41 | Not applicable | Not applicable | Applies |
| 42 to 45 | Apply | Apply | Apply |
| 37, 46 | Apply, 46 when there is a cutout | Not applicable | Not applicable |

## Export preset (one file for the four platforms)

- MP4, H.264 High, 1080x1920, 30 fps, 8-bit 4:2:0, BT.709 tagged, VBR at about 11 Mbps (peak 20), a keyframe every second, moov at the front.
- AAC-LC 48 kHz stereo 256 kbps.
- Duration of 3 minutes or less (Instagram does not recommend longer Reels to non-followers; Shorts up to 3 minutes).
- Render: `$HF render -q delivery --fps 30` (`$HF` is the HyperFrames CLI, as `references/hyperframes/cli.md` defines it); then `scripts/final-encode.sh` applies speed, loudness (-14 LUFS, true peak target -1.5 dBTP) and this preset in a single encode and measures the result ("Speed and final encode" in the recipes).

### For a client or by messaging

When the piece is delivered to someone else, or goes by email or a messaging app, `export/` holds for each format it was made in:

- **Master:** the preset above.
- **Light version:** `<slug>-light.mp4`, at 720x1280 capped at 1.9 Mbps, about 11 MB per minute even with a lot of animation, and sharp on the phone: `ffmpeg -i final.mp4 -vf "scale=720:1280:flags=lanczos" -c:v libx264 -preset slow -crf 23 -maxrate 1900k -bufsize 3800k -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 128k -movflags +faststart final-light.mp4`. Without `-bufsize`, x264 ignores the `-maxrate` cap. Check that it lasts the same as the master: an interrupted encode leaves a short file that looks valid.
- **Thumbnail:** `<slug>-thumbnail.jpg`, the approved cover or, without one, the hook complete. Without it, the chat shows whatever frame 0 is.
- **Final fade:** this version is watched on its own and forwarded, so the image does not cut hard either: it ends with 2.5 to 3 s of fade of image, music and room tone, after the last word and with the call to action still legible when it starts.
- **3:4 crop:** many apps show the preview at 3:4. Only for this route, inspect a centered 1080x1440 crop of the master (`crop=1080:1440:0:240`; as a copy, `crop=1080:1440:0:240,scale=720:960:flags=lanczos` in the light preset): the first and last frame with the title and the object whole, the face, the captions, the logos and every layout change. What falls outside is recomposed. The vertical master stays.

## Platform limits (verified on 2026-10-27)

They are trusted for `platformLimitsDays` days from that date (90 by default). After that, check the figures the piece depends on in each platform's official help before the final render, use what it says and tell the user what changed.

| | Instagram Reels | TikTok | YouTube Shorts | LinkedIn |
|---|---|---|---|---|
| Resolution and fps | 1080x1920, 30 to 60 fps (minimum 30 in app) | 1080x1920, 23 to 60 fps | 1080x1920, upload at the recording rate | 1080x1920, 10 to 60 fps |
| Size and bitrate | 300 MB via API, 25 Mbps maximum | 4 GB | 8 Mbps at 30 fps, 12 Mbps at 60 fps (recommended) | 5 GB, 192 kbps to 30 Mbps |
| Duration | up to 3 min recommended to non-followers | up to 10 min | up to 3 min since October 2024 | up to 15 min, 15 s to 2 min recommended |
| Safe zone | 14 % top, 35 % bottom, 6 % sides (official for ads); organic, measured: full width, y 210 to 1680 (`references/visual-system/zones.md`) | official template, depends on the caption | Google template: x 48 to 887, y 288 to 1247 | not documented |
| Subtitles | burned-in and automatic | burned-in and automatic | burned-in and automatic | burned-in; SRT only from desktop |
| Audio | no official LUFS | no official LUFS | normalizes down toward -14 LUFS (observed) | no official LUFS |
| HDR | preserves Dolby Vision only on iOS; HDR uploads have come out overexposed | not documented | converts to SDR automatically and imperfectly | not documented |
| Originality | penalizes watermarks from other apps, borders, mostly-text video, reposts | reused content without added value is ineligible for the feed; tiny text with keywords is spam | no monetization for reused or mass-produced content | not documented |

No commercial music burned in: TikTok requires its commercial library for branded content and YouTube blocks Shorts longer than one minute with a claim.
