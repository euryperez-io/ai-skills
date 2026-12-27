# Generate the project from JSON

Run `python3 scripts/build-visual.py scenes.json <project>` from the workspace with the script's full path. It rewrites the composition and copies assets. Paths in the spec start at the workspace root. The generated cards are a first assembly to check texts and timing: the scenes of the approved direction replace them before the visual test ("The level" in `ideation.md`).

```json
{"music":"media/audio/music/bed.wav",
 "scenes":[{"text":"A cup of flour","image":"media/broll/cup.jpg","visual":0.6},
           {"text":"How much does it weigh?","transition":"side"}],
 "sounds":[{"scene":2,"file":"media/audio/sfx/hit.wav","duration":0.4}]}
```

The builder times reading at 30 fps. Override a scene with `seconds`. Use `emphasis` for a literal phrase in the headline. Image IDs follow `s1-lead`, `s2-lead`, etc. Sound cues use one-based scenes and optional `offset` and `volume`. Supply music long enough for the piece and without a final fade: the builder levels it and fades it. For narration, build the voice master first, set `"voice":true`, give each scene its zero-based `word` index, add `times` for the hook words and supply `captions` with `start`, `duration` and `text`. Review the kit (the fallback palette is fictional), framing and levels, then run `verify-scenes.py` and the usual HyperFrames checks.

Add optional `support`, `note` and `payoff` strings, and a `kicker` or a `pill` above the headline only when it adds a fact the headline does not say (a date, a place, a source). Mark caption emphasis with `*word*`. Choose a scene `kind` of `window` (image and label), `video` (silent video path in `video`), `icon` (mask path in `icon`), `lock`, `calendar` (month and day), `count` (from and to), `strike` (a `label` that gets struck out), `check` (`items`, each with its check, one after the other), `fill` (a bar that fills to `value`, 0 to 1, with optional `ends` labels) or `zoom` (`image` with the key sentence marked in `box`: x, y, width and height in percent). Set `act` in seconds from scene start. Supply footage long enough for the overlap.

The music has to last at least as long as the piece (`music-loop.py` of `find-video-audio` lengthens it); its fade of 2 s, 3 s with `loop: true`, dies on the last frame. It goes at -17 LUFS; under narration, at -31 LUFS from the first word after the hook (the word after the hook's `times`, or the second scene's word), so the hook has none; a one-scene narrated piece needs the hook's `times`. Override the level with `lufs`. Sound cues at scene boundaries default to cut hits (`s-cut-*`). Set `cut` explicitly for early hits or unrelated effects.

## See also

- `references/visual-video/template.md`: what the template reads from the markup
- `references/visual-video/without-voice.md`: timing by reading
- `references/visual-video/with-voice-over.md`: scenes on the words
