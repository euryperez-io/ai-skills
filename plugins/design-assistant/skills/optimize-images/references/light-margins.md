# Light margins

What the script measures, from where it corrects, how far it goes and why. The values are those of `scripts/light.py`; `optimize_images.py margins` prints them.

## What counts as wrong

Lightness is L\*, from 0 (black) to 100 (white). Color is measured in a\*b\* units, where 2 or 3 are barely seen and 10 are plain to see.

| Margin | Value | Meaning |
|---|---|---|
| `white_point_min` | 0.72 | The brightest 1 % of the pixels must reach this share of white. Below it nothing in the photo is bright: it is underexposed. A dark room with a lamp or a screen passes |
| `median_max` | 80 | Median lightness from which a photo is overexposed, only if it also has burnt areas. A white page or snow with detail passes |
| `burnt_max` | 3 | Percentage of pure white. On its own it is only reported |
| `burnt_lost` | 25 | With this much pure white, darkening would only turn it gray, so it is reported and left alone |
| `crushed_max` | 5 | Percentage of pure black. Only reported |
| `contrast_min` | 52 | L\* between the darkest and the brightest 1 %. Below it the photo looks washed out, as with haze or a dirty lens |
| `saturation_min` | 14 | Chroma of the most colorful 1 %. It looks at the strongest color and not the average, so a gray room with one red chair passes |
| `monochrome` | 4 | Under this chroma the photo is black and white on purpose |
| `color_noise_max` | 1.2 | Color grain, measured in the flattest areas |
| `grain_max` | 1.8 | Lightness grain, measured in the same places |
| `blur_max` | 0.45 | From 0, sharp, to 1. A soft background does not count while something in the photo is sharp |

### Color cast

The color of the light is estimated in three ways: the brightest tones, the edges and the most neutral areas. A cast is corrected only when all of this holds; otherwise the color belongs to the scene and stays.

| Margin | Value | Meaning |
|---|---|---|
| `cast_max` | 8 | Distance from neutral gray |
| `cast_colored_light` | 26 | From here it is the light of a stage or a sunset, not an error |
| `cast_agreement` | 1 | The three estimates may differ by up to this many times the cast. If they differ more, they are not seeing one light |
| `neutral_max` | 3.5 | Percentage of truly gray pixels. With more, the light is already neutral and the color is that of the things |
| `reference_min` | 0.82 | The photo needs something at least this bright to read the color of the light from |
| `dark_scene` | 35 | Under this median lightness the color, strong or weak, belongs to the place |

### Subject

Only with `--subject`, the box of the face or main object. The lightness is that of its lit part (percentile 85), against the same value around it.

| Margin | Value | Meaning |
|---|---|---|
| `subject_light_min` | 40 | Without `--lit`, a subject darker than this may be in shadow |
| `subject_gap` | 30 | And it is only if its surroundings are at least this much brighter |
| `subject_below_lit` | 12 | With `--lit`, how much darker than in the well lit photo it may be |
| `subject_gap_lit` | 12 | With `--lit`, how much brighter its surroundings must be |

Without `--lit` the margins are wide on purpose: a dark skin in good light and a light skin in shadow can measure the same, and lightening the first is an error.

## How far it goes

A step brings the value back inside its margin, plus a little so it does not stay on the edge, and never beyond this limit.

| Limit | Value | Meaning |
|---|---|---|
| `denoise` | 1 | Strength, 0 to 1. It smooths color grain and leaves edges and detail |
| `exposure` | 1 | Stops up. The highlights are compressed so they do not burn |
| `darken` | 0.5 | For overexposed photos, how much the light tones go down. Shadows keep their depth |
| `white_balance` | 0.25 | Gain of each color channel, up or down. Part of the cast stays, so the photo still looks like its place |
| `subject` | 0.8 | Stops, in the subject's tones and near it. What is already bright does not move |
| `contrast` | 10 | L\* added at each end of the range |
| `saturation` | 0.18 | Share of the chroma |
| `sharpen` | 0.7 | Strength, 0 to 1, without halos |

Light changes multiply red, green and blue by the same amount, so the hue of the skin does not move.

## What a step may cost

After each step the photo is measured again. If one of these rises more than this, or the value did not improve, the step is tried at half strength and then dropped.

| Cost | Value | Meaning |
|---|---|---|
| `burnt (cost)` | 0.4 | Percentage points of pure white |
| `crushed (cost)` | 0.5 | Percentage points of pure black |
| `color_noise (cost)` | 0.5 | Only if it also ends outside its margin |
| `grain (cost)` | 0.7 | Only if it also ends outside its margin |

## By hand

`--set STEP=VALUE` replaces the measured value and is applied as given, without the limit, in the same order: `denoise`, `exposure`, `white_balance`, `subject`, `contrast`, `saturation`, `sharpen`. `0` turns the step off. In `exposure`, a negative value lowers the light tones, as `darken` does. `white_balance` is the share of the cast to remove, from 0 to 1.
