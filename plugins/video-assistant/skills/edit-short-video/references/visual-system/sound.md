# Sound

- Voice: moderate cleanup only when needed, and normalization to -14 LUFS integrated (acceptable range -16 to -14) with a true peak target of -1.5 dBTP, so the encoded file stays at or below -1 dBTP. Phone recordings often arrive with clipped peaks: normalization is mandatory ("Voice level" in `references/hyperframes/cut-master.md`; `scripts/loudness.sh` measures it). The finished mix gets the same target in the final encode.
- SFX: cut hits on every shot change plus three to six featured sounds per piece, synced to the frame of the movement, with a low, soft character, except in the hook, where they hit hard (`references/visual-system/opening-and-closing.md`). In any word it overlaps, an effect stays at least 6 dB below the voice and a cut hit at least 10 dB (`scripts/verify-sfx.py`).
- Music and effects: free with a known license that asks for no credit, or generated locally; paid ones, only with `paidSources` in `true`.
- Music: silent during the hook: it enters right after it, under the voice of the next line. 17 dB below the voice with ducking (drops 6 to 12 dB when the voice enters, recovers slowly), rises in voice gaps, no lyrics, no high BPM. Absent in dense explanations, sensitive topics or when the ambience adds something.
- **The music reaches the end.** It is never cut dead and never stops before the close: it goes down little by little from the last word, stays under the brand's sound when the piece ends with one, and dies softly on the last frame. A track shorter than the video is lengthened with a join nobody hears (`references/hyperframes/music-bed.md`). `scripts/verify-music-end.py` measures it on the exported file.
- Human rhythm: a repeated action (typing, clicks, notifications) varies intervals and samples; at equal intervals it sounds mechanical.
- One sound per movement. If a movement is visual and semantic at once (a card that enters and is a confirmed payment), the semantic sound wins.
- Room tone in the gaps; digital silence never.

## See also

- `references/visual-system/punch-ins-and-sounds.md`: the system sounds and the budget
- `references/hyperframes/music-bed.md`: building the music bed
- `references/hyperframes/cut-master.md`: leveling the voice
