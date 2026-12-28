# Review and render

```bash
$HF check                                                  # lint, runtime, layout, motion, contrast, craft, audio
$HF snapshot --at 0.5,6,18,44 --no-end -o ../tests/<folder>   # exact frames and contact sheet
$HF render --quiet --fps 30 -q looks --output renders/review.mp4     # review
$HF render --quiet --fps 30 -q delivery --output renders/final.mp4   # final
<skill-dir>/scripts/review-frames.sh renders/final.mp4 ../tests/<folder> 0.5 3 8 15 25 40      # full-size frames and a sheet, to review like a designer
<skill-dir>/scripts/check-render.sh renders/final.mp4 --topic "<word>,<another one>" --edit ..   # white strip, size of the text, pace and opening
```

With music still to choose, the review is rendered without it and comes out in two versions ("Choosing the music" in `references/hyperframes/music-bed.md`).

The deliverable is written from the render with `final-encode.sh` (`references/hyperframes/speed-and-encode.md`). The user watches the review render on its page (`references/hyperframes/review-page.md`).

Known render problems:

- Huge images (several thousand pixels per side, for example a full-resolution logo used large and faint behind the brand background) sometimes are not painted in the render and leave a stretched vertical white strip in their column; `snapshot` does not show it. Always use a copy reduced to about 3 times its on-screen size inside a container with fixed width and height, render with `--workers 1` and run `<skill-dir>/scripts/check-render.sh` on the render (`--only-strips` for this alone): it looks for the strip in every column of every frame and prints the time and x of each hit, to be looked at (a plain light vertical bar that belongs to the design reads the same).
- With several workers the render stores every frame on disk (about 1.5 GB for 80 s at `delivery`) and stops if it does not fit. With little free disk, render with `--workers 1`, which streams the frames to the encoder: slower, same result.
- A render that stops with "Low disk space" needs a few GB free in the temporary folder: HyperFrames keeps one frame-extraction cache per source in `$TMPDIR/hyperframes-extract-cache-<uid>/hfcache-*` (or in `HYPERFRAMES_EXTRACT_CACHE_DIR`) and does not delete the old ones; all but the newest can go, they are rebuilt on the next render. Where the temporary folder lives in memory, point `TMPDIR` and `HYPERFRAMES_EXTRACT_CACHE_DIR` at a folder on disk, or a long piece's frames can exhaust the memory.
- Every video that enters the composition (cut recording and b-roll) is encoded with dense keyframes (`-g 15`); the compiler warns about "sparse keyframes" when not, and that causes jumps and freezes.
- When trimming a section of an already edited recap, leave a margin of a couple of frames before the recap's next cut: the last frame may belong to the next shot.

Known non-blocking `check` warnings: `studio_missing_editable_id` (give everything an `id`) and `duplicate_audio_track` when two SFX share a track and overlap (move one to track 11). One known error is not corrected either: contrast on text in the brand's on-accent color over its accent, because the brand's value wins (`references/visual-system/brand-tokens.md`). `check` has no exemption per element, and `--no-contrast` would hide the rest: list those texts, make them larger or heavier if they read badly, and correct every other error.

## See also

- `references/hyperframes/traps.md`: composition and GSAP traps
- `references/hyperframes/speed-and-encode.md`: the final encode
- `references/quality-control.md`: the render review
