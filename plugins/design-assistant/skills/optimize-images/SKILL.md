---
name: optimize-images
description: 'Check and correct the light of photos and export any image light, sharp and without metadata: AVIF, WebP, JPEG or PNG ("optimize these photos", "compress this", "convert the HEIC", "remove the GPS"). Not for video or generating images.'
license: Apache-2.0
---

# Optimize Images

Two rules decide everything:

- **Look at the light of the image, and at any other value, and improve it when it needs it.** Only then: a photo inside the margins comes out with the same light and color.
- **Compress as much as possible with the least loss of quality, in the format that works best for that image.** Quality is not a fixed number: for each image and size, the script looks for the smallest file whose loss, measured against the corrected image, is not noticed.

The script never touches the original, and no photo is retouched: no generative AI, no change to faces, bodies or what happens in the photo, and skin keeps its natural tone.

Write everything the user reads in the user's language.

## Prerequisites

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| [`uv`](https://docs.astral.sh/uv/) | Yes | Runs the script and brings its libraries (HEIC, AVIF, WebP, mozjpeg, SSIMULACRA2) at fixed versions, with nothing installed on the system | Its official installer or the system package manager |
| An agent that can open images | For photos | Choosing the crop and checking the result | Without it, say that nobody looked at the photos |

If `uv` is missing, stop, say so and name what to install.

## Steps

In the commands, `optimize` is `uv run --script <this skill>/scripts/optimize_images.py`.

1. **Look at each image** and note what it is (photo, screenshot, graphic), where it goes and at what size it is shown. For a crop, note the point of interest and the box of the face or main object, as fractions of the upright image.
2. **Measure.** `optimize measure FILE...` writes nothing. For each photo it gives its numbers, and one sentence with what is wrong and what it would correct. Tell the user that sentence.
3. **Judge the proposal by looking.** Numbers do not know the intention: a silhouette, a stage in blue light or a night scene are right as they are. Turn a step off with `--set STEP=0`, give it a value with `--set STEP=VALUE`, or leave the light alone with `--light off`.
4. **Export** with `optimize optimize FILE... --out DIR`, a profile and, for photos, `--compare DIR`.
5. **Look at each photo beside its original**, in the pictures `--compare` leaves. If skin looks painted, a lamp or screen lost its detail, or the place no longer looks like itself, lower that step or turn it off, and export again.
6. **Deliver** the table of weights the script prints, what was corrected in each photo and what was left alone and why. Act on what it says of an image:
   - It credits its author: put that credit in the caption, because it leaves with the metadata.
   - Its color profile cannot be used: its colors were read as sRGB, so compare them with the original before delivering.
   - It failed: the others came out and the command ends with an error. Fix or replace that one and export it alone.

## Profiles

| Profile | For | Formats | Widths | Lowest score |
|---|---|---|---|---|
| `web` | Photos on a page | AVIF, WebP and JPEG (PNG with transparency) | 480, 960, 1600 | 80 |
| `screenshot` | Screenshots, diagrams, text, flat graphics | AVIF, WebP and PNG; lossless when it weighs less | Its own | 90, also in its most detailed areas |
| `social` | Instagram, LinkedIn and other networks | JPEG, 8 MB at most | 1080, or `--size` | 90 |

With no `--profile`, the script tells photos from graphics and says when it treats one as a graphic. A format that saves nothing is left out, and an original that was already lighter is kept at its own width, so read which files came out before writing the HTML. What the scores mean, when the original wins, the sizes of each network and the HTML are in [formats-and-quality.md](references/formats-and-quality.md).

## Light

It measures exposure, burnt highlights, closed shadows, contrast, color cast, saturation, grain and sharpness and, with `--subject`, how lit the subject is against its surroundings. What is out of its margin is brought back inside it, not to an ideal, with a small limit per step. After each step it measures again: if something got worse it tries half and then leaves the photo as it was. Burnt or black areas hold nothing to recover, so they are only reported, and colored light belongs to the place.

Screenshots and graphics are not corrected unless asked, with `--light fix` or `--set`.

**A face in shadow:** pass its box with `--subject X,Y,W,H`. The script cannot tell a dark skin in good light from a face in shadow, so when there is another photo where that person is well lit, measure it and pass its `Subject` value with `--lit`. Without it, only clearly backlit faces are lifted.

The margins, their limits and the reason for each are in [light-margins.md](references/light-margins.md). To change one, change it there and in `scripts/light.py`; the plugin's tests check that both agree.

## Options

| Option | Effect |
|---|---|
| `--widths 480,960,1600` | Sizes to export, or `full` for all the pixels there are. Never larger than the crop: that one becomes the largest |
| `--no-width` | With a single width, `photo.jpg` instead of `photo-1080.jpg` |
| `--aspect 16:10` with `--focus X,Y` | Largest crop of that shape around the point of interest |
| `--place X,Y`, `--center`, `--zoom N` | Where that point falls in the crop, force it to the middle of the width, or come closer |
| `--min-width 1280` | Fails when the crop has fewer real pixels |
| `--floor N`, `--formats avif,webp` | Another lowest score or other formats |
| `--jobs FILE` | Many images: a JSON list of `{"src", "name", …}` with any of these options by name (`"focus": "0.5,0.3"`, `"min_width": 1280`, `"set": {"sharpen": 0}`). A `name` may hold folders |
| `--json FILE` | The whole report, with every file's width, height, format, quality and score |
| `--force` | Replaces files of an earlier run; never an original |

`optimize verify FILE...` reads the finished files block by block and fails if one still carries EXIF, GPS, XMP, comments or a color profile. `optimize optimize` already does it with everything it writes.

## Limits

- Still images only: an animated GIF, WebP or AVIF is refused.
- 8-bit sRGB out. HDR and wide color are converted, because that is what every browser and network shows the same.
- It does not judge composition, focus or expression. Choosing the photo is the job of whoever looks at it.
