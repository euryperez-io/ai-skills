# Without voice

1. **Scenes from the script.** One scene per row of the script's screen table, with its exact text and its lead visual.
2. **Timing by reading.** A scene's own time (from its start to the next scene's start) is at least: 0.45 s of entry (not the first scene), plus its reading time, plus the seconds its lead visual needs (`data-visual-seconds`), plus 0.8 s of hold on the closing scene. The reading time follows `references/visual-system/subtitles.md`: 0.3 s per word of its read text, up to 12 words per scene. A scene does not last over 1.5 s more than that: a screen that stays after it has been read drags. Every start and duration falls on a whole frame at 30 fps.
3. **Check it.** `python3 <skill-dir>/scripts/verify-scenes.py social/<piece>/edit/project` (with `--cps N`, characters per second, in a language written without spaces between words) prints, per scene, its words, its characters, the time it needs and the time it has, and fails on a scene that is too short or drags, on one with more than 12 words to read, on a scene that does not stay on screen for the overlap of the next transition, on two consecutive scenes on the same track, on more than one `"object"` transition, on a missing `data-visual-seconds`, on subtitles, and when there is no music. Write the text first, run it, and set each `data-start` and `data-duration` from what it prints.
4. **Music is required.** It carries the piece, without lyrics, about 6 to 10 dB more present than it would sit under a voice. Build the bed into one file (`references/hyperframes/music-bed.md`), level it with `<skill-dir>/scripts/loudness.sh assets/music/bed.wav --fix --target -16` and place it at `data-volume="1"` for the whole piece; the final encode brings the mix to the delivery level. If the piece will play in a loop or be forwarded on its own, end the bed with a 3 s fade (`afade=t=out`) instead of the hard cut.
5. **Sounds.** The entrance whoosh on every scene change, at the scene's `data-start`, and a featured sound on the instant a lead visual lands its action: at `data-start` plus `data-act` for a mark or a check, plus 0.3 s more when a strike completes, plus 1.2 s when a count stops; on the hook, a hit on the accent word. The budget of `references/visual-system/punch-ins-and-sounds.md` holds: the scene whooshes play the part of the cut hits and stay outside the budget of featured sounds, which is unchanged.
6. **Speed.** The piece is built at its final pace: `final-encode.sh` runs without `--speed`.

## See also

- `references/visual-video/template.md`: the attributes `verify-scenes.py` reads
- `references/visual-system/subtitles.md`: the reading rule
- `references/hyperframes/music-bed.md`: building the bed
