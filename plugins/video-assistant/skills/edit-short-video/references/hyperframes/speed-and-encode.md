# Speed and final encode

The whole composition is built at normal speed (the timings of `cut.json`, subtitles and sounds). Speed, loudness and the export preset are applied to the HyperFrames render in a single encode, so the recording is not encoded one more time, and the final time is the composition time divided by the speed:

```bash
<skill-dir>/scripts/final-encode.sh renders/final.mp4 ../../export/<slug>-<channel>.mp4 --speed 1.1   # pieces over the speed-up threshold
<skill-dir>/scripts/final-encode.sh renders/final.mp4 ../../export/<slug>-<channel>.mp4               # normal speed
<skill-dir>/scripts/check-render.sh ../../export/<slug>-<channel>.mp4 ../layouts.json ../tests/layouts --topic "<word>,<another one>" --cut cut.json --speed 1.1 --references ../tests/layouts/approved
```

The review render of step 6 goes through the same script, so the user watches the final speed and level, into the piece's tests and never into `export/`, which only the final render writes after the user's go on the review:

```bash
<skill-dir>/scripts/final-encode.sh renders/review.mp4 ../tests/review/<slug>-review.mp4 [--speed 1.1]
<skill-dir>/scripts/check-render.sh ../tests/review/<slug>-review.mp4 ../layouts.json ../tests/layouts --topic "<word>,<another one>" --cut cut.json [--speed 1.1] --references ../tests/layouts/approved
```

The user watches that file on the review page, which streams it in levels made by a second encode (`references/hyperframes/review-page.md`). Those levels are only for watching: `compare-renders.py` and every measurement use the file, and nothing is published from them.

`check-render.sh` takes its options as "The run" and "Render review" of `references/quality-control.md` give them: `--topic` with what the video is about, `--speed` only when the piece is sped up, `--bg` with a dark brand background and, in a visual video, `--edit ..` in place of the layouts and their folder.

`final-encode.sh` measures the loudness of the audio already at its final speed, normalizes it in a second pass to -14 LUFS with a true peak target of -1.5 dBTP, encodes with the export preset of `references/quality-control.md` and ends by measuring the file with `loudness.sh`; it exits with 1 if the result is out of range. The target is -1.5 and not the -1 dBTP limit because AAC raises the peaks a little after normalizing. Linear `loudnorm` alone does not hold the peak when the gain it needs pushes a transient (a cut hit, a sting) over the target, and the file can come out above 0 dBTP: a limiter at about -3 dBFS, run at 192 kHz so it catches inter-sample peaks, keeps it under -1 at the cost of a few tenths of a LUFS. `atempo` changes the speed without changing the pitch of the voice. A video at or under the speed-up threshold (default 30 s, see "Speed" in `SKILL.md`) is not sped up, and neither is a visual video without voice, which is built at its final pace. The review render goes through the same script, so what the user reviews has the final speed and level.

B-roll that carries its own voice, live music or an action that must look natural (a hug, someone speaking on stage) enters the composition at the inverse of the speed (`setpts=1.1*PTS` and `atempo=0.9090909` when preparing it for 110 %), so the sped-up render leaves it at the speed it was recorded; every time that depends on it (a freeze, a word on screen) is multiplied by the speed in the composition. In a cold hook built on such a clip, it starts before the key sentence (a second or so of the lead-up), so the sentence arrives whole.

When sections go at different speeds (the hook faster than the body, or the body slower than normal), it is done in the master, not in the render: each segment is cut again from the original with `setpts` and `atempo` by the exact factor of whole frames (source frames over output frames), so a slowdown takes real frames from a 50 or 60 fps original instead of repeating frames of the 30 fps master; every time of `cut.json` is remapped, the cutouts are made again from the new master, and the composition keeps its times in the timeline it was designed on and remaps them segment by segment (entries inside a scene scale with its speed), so subtitles, scenes and sounds follow the voice.

## See also

- `references/hyperframes/render.md`: the render commands
- `references/hyperframes/review-page.md`: the page the review render is watched on
- `references/hyperframes/preparing-clips.md`: preparing b-roll
- `references/hyperframes/cut-master.md`: the master and `cut.json`
- `references/quality-control.md`: the export preset
