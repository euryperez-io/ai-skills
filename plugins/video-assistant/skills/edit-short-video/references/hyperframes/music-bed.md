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

## Choosing the music

The user chooses between two whole versions of the finished video that only differ in the music (step 11 of the process). Rendering the image is what takes long, so it is rendered once, without music, and each bed is mixed into it afterwards, in seconds. When the music is already decided (the user brings it, the series has its own), there is one version and the render carries it.

1. Prepare two beds from different tracks, each one whole as above, with the same entry and length: the favorite in `assets/music/bed.wav`, which is the one the composition carries, and the other in `assets/music/bed-b.wav`. When something on screen lands on the beat, the second one has to land on the same instants; if it does not, say when showing it that choosing it means moving the scenes.
2. In `edit/project/`:

   ```bash
   python3 <skill-dir>/scripts/music-versions.py strip .                                          # writes no-music.html
   $HF render -c no-music.html --quiet --fps 30 -q looks --output renders/review.mp4
   python3 <skill-dir>/scripts/music-versions.py mix . renders/review.mp4 ../tests/review/<slug>-review.mp4 \
     --bed assets/music/bed.wav --bed assets/music/bed-b.wav [--speed 1.1]
   ```

   It writes `<slug>-review-music-a.mp4` and `<slug>-review-music-b.mp4` at the speed and level of the deliverable, with the same image, copied. To try another bed, run only `mix` again.
3. Review the image on one of them and the sound on both.
4. Put both on the review page, the favorite first (`references/hyperframes/review-page.md`): it changes from one to the other at the same second. Say which one you recommend and why, and ask which one stays along with the changes. The chosen one stays as `assets/music/bed.wav`, the other leaves the project, and every later render is a normal one, with its music.

`data-automation` works for simple ramps, with one condition: its times (`t`) are composition times, not from the start of the `<audio>`. Written as relative on a track that starts late, all the points fall in the past and the last value keeps playing.

## See also

- `references/visual-system/sound.md`: the music level and when there is none
- `references/visual-video/without-voice.md`: the bed of a visual video without voice
- `references/hyperframes/review-page.md`: the page with both versions
- `references/quality-control.md`: the music check in the render
