# Formats and quality

## The measure

[SSIMULACRA2](https://github.com/cloudinary/ssimulacra2) compares the compressed image with the corrected one and scores how visible the loss is to a person. Its scale, for an average viewer at a normal distance:

| Score | What is seen |
|---|---|
| 70 | High quality: barely noticed with both images side by side |
| 80 | Very high: not noticed side by side at full size |
| 85 | Excellent: not noticed switching one for the other in the same place |
| 90 | Not noticed even flickering between both |

- **Photos on the web, 80.** Nobody sees both versions of a photo on a page.
- **Screenshots and graphics, 90**, in the whole image and in each of its six most detailed areas, because one blurred line of text does not lower the average.
- **Networks, 90**, because they compress the file again and what is lost before adds up.

For each format and width the script tries qualities until it finds the lowest one that passes. It halves the color resolution when that weighs less, and keeps it whole when it does not, as with red text or fine colored detail. If not even the highest quality passes, the table says so.

Compare weights only at the same score: the same quality number means something different in each format.

## Formats

| Format | Use |
|---|---|
| AVIF | Usually the lightest for photos |
| WebP | Lossless, usually the lightest for screenshots. It always halves the color resolution when lossy |
| JPEG | Opens everywhere, networks included. It has no transparency: with `social`, transparent areas come out white |
| PNG | Replaces JPEG for graphics and transparency |

An image that is already light can come out heavier than it went in, because encoding it again also spends bytes on the marks its first compression left. The script avoids it in three ways:

- **It keeps the original** when it needs neither crop, turn nor correction and weighs the same or less than the new file: same pixels, without its metadata, at its own width. The table gives its quality as `original`.
- **It leaves out a format** when one that opens in more places weighs the same or less, or when it weighs more than the original and the other does not. The most widely opened format always comes out, and the script says when that one weighs more than the original.
- **It crops a JPEG over the same 16-pixel blocks** it was compressed with, moving the crop 8 pixels at most, when the crop is exported at its real size.

## On a page

The browser takes the first format it knows. `width` and `height` reserve the space, so the page does not jump while it loads.

```html
<picture>
  <source type="image/avif" srcset="talk-480.avif 480w, talk-960.avif 960w, talk-1600.avif 1600w" sizes="(min-width: 700px) 640px, 100vw">
  <source type="image/webp" srcset="talk-480.webp 480w, talk-960.webp 960w, talk-1600.webp 1600w" sizes="(min-width: 700px) 640px, 100vw">
  <img src="talk-960.jpg" width="1600" height="1000" alt="…" loading="lazy" decoding="async">
</picture>
```

- `sizes` is the width at which the image is shown. If it is wrong, the browser downloads the wrong file.
- The main image at the top of the page goes without `loading="lazy"` and with `fetchpriority="high"`.
- List only the files that came out: a format may be missing, and the largest width is that of the crop.

## Networks

| `--size` | Pixels | For |
|---|---|---|
| `feed` | 1080×1350 | Instagram and LinkedIn, vertical |
| `square` | 1080×1080 | Any network |
| `story` | 1080×1920 | Stories, and Reel covers |
| `link` | 1200×627 | Link previews, LinkedIn horizontal |

Instagram's API takes only JPEG in sRGB, 8 MB at most, with a shape between 4:5 and 1.91:1 and up to 1440 px wide; Stories and Reel covers are 9:16 ([Meta, checked in December 2026](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media)).
