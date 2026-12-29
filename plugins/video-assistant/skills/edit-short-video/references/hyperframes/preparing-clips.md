# Preparing the clips

`<skill-dir>/scripts/probe-media.sh <file>` prints codec, size, fps, color space and whether it is HDR. Every video that enters the composition is prepared the same way: 30 fps, Rec. 709, clean H.264 at CRF 10 with a keyframe every 15 frames. The recording goes through `build-cut.py` (`references/hyperframes/cut-master.md`), which applies those settings and the framing given in `--vf`; a clip that enters whole, without cuts, is prepared with the same settings:

```bash
# optional crop (crop=width:height:x:y) before the scale, to reframe
ffmpeg -y -ss <start> -t <dur> -i source/recording/<file>.mov \
  -vf "scale=1296:2304:flags=lanczos,fps=30" \
  -c:v libx264 -crf 10 -g 15 -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -c:a aac -b:a 192k <output>.mp4
```

HyperFrames accepts the original 60 fps HEVC without converting, but preparing the clip at 30 fps and H.264 speeds up the render and fixes the color; a 25 fps source is converted the same way (ffmpeg duplicates frames). If `probe-media.sh` flags HDR, render with `--sdr`. A clip that is cut, cropped or scaled with ffmpeg before it enters the composition (phone b-roll in HLG) is converted to SDR first: a plain re-encode keeps the HLG picture under a Rec. 709 tag and it looks washed out. With an ffmpeg that has `zscale`, tone-map in the same command (`zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p`); on macOS without it, `avconvert --preset Preset1920x1080 --source <clip>.MOV --output <clip>-h264.mov --replace` tone-maps it to Rec. 709 H.264 at 1080x1920 and 30 fps, about 10 Mbps (its HEVC presets keep the HLG; verified on 2026-11-22), and the clip is prepared from that file.

B-roll from recaps or long clips, at CRF 10 and at the size it is shown at its largest (1080x1920 at full screen; canvas size times its largest scale if it is zoomed, never above the source):

```bash
# n: final duration in frames = round(output * 30); d: source seconds; f = output/d
ffmpeg -y -ss <start> -t <d - 0.1> -i recap.mp4 \
  -vf "scale=1080:1920:flags=lanczos:force_original_aspect_ratio=increase,crop=1080:1920,setpts=<f>*PTS,fps=30,tpad=stop_mode=clone:stop_duration=0.4,setpts=N/30/TB" \
  -an -r 30 -frames:v <n> -c:v libx264 -crf 10 -g 15 -pix_fmt yuv420p assets/broll/<name>.mp4
```

Photos and images (b-roll photos, straightened or cleaned objects, screenshots) enter the composition as lossless WebP (`cwebp -lossless -z 9 -metadata none`, checking that the pixels match the original) or PNG, at the resolution of the original; the size on screen is set in the composition. A HEIC photo, or one with poor light, goes first through the `optimize-images` skill when it is installed (`--profile web --formats png --widths full`), which straightens it and corrects its light only if it needs it. A photo that is shown larger than its pixels allow is replaced by a better source (a dedicated photo or a sharper frame), never upscaled.

- `-ss` and `-t` go before `-i`: with `-t` after it, ffmpeg cuts the output to the source duration and the slowed-down clip stays frozen for the rest of its time on screen.
- The final duration is set with `-frames:v`, not with `-t` (which loses frames); `setpts=N/30/TB` regularizes the timestamps and `tpad` ensures there are enough frames.
- Subtract 0.1 s from the source range of an already edited recap: its last frame usually belongs to the next shot.
- If the clip is stretched more than 130 %, replace `fps=30` with `minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1` (interpolated slow motion) and check frame by frame that there are no artifacts.
- Check all prepared clips with `<skill-dir>/scripts/check-clips.sh assets/broll`: it lists those that have a shot cut inside, and fails if the folder has no clips or one cannot be read.

Punch-ins: do not crop the clip; they are done in the composition with `scale` on `#cam` (origin 50 % 40 %) so sizes can alternate. For that scale not to enlarge pixels, the master has the canvas size times the largest scale used on `#cam`, taken from the original and never above it, and the `<video>` shows it at 1080x1920 with `object-fit: cover`:

| Original | `--vf` of the master | Largest scale on `#cam` |
|---|---|---|
| 4K vertical (2160x3840) | `scale=1296:2304:flags=lanczos` | 1.2 (a larger master allows more, up to 2.0 with `scale=2160:3840`) |
| 1080x1920 | `scale=1080:1920:flags=lanczos` | 1.15: there are no spare pixels, so this is the one enlargement accepted |

Check it once per piece: the crop of the face in a punch-in frame from `snapshot` looks as sharp as the same crop at 100 %.

## See also

- `references/hyperframes/cut-master.md`: the cut recording and its times
- `references/hyperframes/clearer-voice.md`: a voice in a b-roll that must be heard
- `references/hyperframes/speed-and-encode.md`: b-roll that enters at the inverse of the speed
- `references/visual-system/color.md`: Rec. 709 and HDR clips
