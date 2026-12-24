# Music bed

The music is built with ffmpeg into a single file, with its levels, joins and final fade already applied, and enters the composition at a fixed volume: that way it is measured directly and does not depend on how the engine interprets automation.

1. Measure where the track ends musically: many have a fade to silence of several seconds at the end. If the video is longer than that part, the loop comes back from the start of a phrase after the intro, on whole bars, with a 0.5 s crossfade; the whole file is never repeated (it leaves a silent gap and the intro playing in the middle of the video). When the `find-video-audio` skill is installed, it delivers that loop already built (`scripts/music-loop.py`), and step 2 only applies the levels and the final fade, which that bed does not have, with it as the single input.
2. Chain the sections and apply the levels by time (in seconds from when the music enters). In the command below, `<a>` is where the music starts in the track, `<e>` where it ends musically and `<l>` where the loop comes back; the example levels are 28 % until `<t1>`, 18 % until `<t2>` and 5 % under the voice from then on. `<length>` goes from the entry to the last frame of the video, never beyond it, or the end is cut dead; `<w>` is where the last word ends, and from there the bed goes down little by little to silence on the last frame. That stretch lasts 2 s or more (3 s in a piece that loops): when less is left after the last word, the fade starts under it.

```bash
ffmpeg -ss <a> -to <e> -i track.mp3 -ss <l> -to <e> -i track.mp3 -ss <l> -to <e> -i track.mp3 -filter_complex \
 "[0:a][1:a]acrossfade=d=0.5[x1];[x1][2:a]acrossfade=d=0.5[x2];[x2]atrim=0:<length>,asetpts=PTS-STARTPTS,\
  volume='if(lt(t,<t1>),0.28,if(lt(t,<t2>),0.18,0.05))':eval=frame,afade=t=out:st=<w>:d=<length minus w>,aresample=48000[o]" -map "[o]" -ac 2 assets/music/bed.wav
```

3. Place it, entering where the hook ends (`references/visual-system/sound.md`), with `<audio id="music" src="assets/music/bed.wav" data-start="<entry>" data-duration="<length>" data-track-index="12" data-volume="1">`.
4. Check the end of the bed with `uv run -q --python 3.11 --with numpy python <skill-dir>/scripts/verify-music-end.py assets/music/bed.wav`, and in the render that it plays throughout the video (lows against the clip without music, in `references/quality-control.md`), that it sits about 17 dB below the voice and that it reaches the last frame (the same script on the exported file).

`data-automation` works for simple ramps, with one condition: its times (`t`) are composition times, not from the start of the `<audio>`. Written as relative on a track that starts late, all the points fall in the past and the last value keeps playing.

## See also

- `references/visual-system/sound.md`: the music level and when there is none
- `references/visual-video/without-voice.md`: the bed of a visual video without voice
- `references/quality-control.md`: the music check in the render
