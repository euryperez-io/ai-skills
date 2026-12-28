# Cutout recipes

## Brand background behind the creator cut out

```bash
python3 <skill-dir>/scripts/build-cut.py video cut.json assets/sections --vf "scale=1296:2304:flags=lanczos" --clips 01,04
python3 <skill-dir>/scripts/cutout.py assets/sections/seg-01.mp4 assets/cutout-01.webm [--engine auto|portrait|fast|command]
```
The cutout is made per section (the segments `build-cut.py video` extracts from the master, frame-aligned with it), never on the whole clip. Output: WebM VP9 with alpha, with exactly the frames of the source, mask k on frame k: the script refuses masks with gaps or more or fewer than the frames, reads them numbered from `m_00000.png` or from `m_00001.png`, and checks the frame count of what it writes, because a cutout shifted by one frame trembles against the take. Each section's cutout enters the composition at its `cut` time. If no engine gives a clean cutout, the piece does not go on with a substitute: "When the cutout fails" in `references/visual-system/split-view.md`. It runs on this computer. Engines (`--help` has the detail):

- `fast`: `$HF remove-background --quality best`, about 22 s per 120 frames on Apple Silicon (on the CPU elsewhere); it downloads a 168 MB model the first time. A soft edge with a faint light rim; it keeps what touches the silhouette.
- `portrait`: the portrait model (BiRefNet-portrait) on the CPU, about 8 s per frame. It separates the person from whatever touches the silhouette (a chair next to the arms, a shelf behind the head); its binary mask is softened by about 1 px so the edge shows no stair steps. Never with onnxruntime's CoreML provider: compiling this model writes temporary files of several GB and can fill the disk.
- `command`: an optional override for the portrait masks, the command in `PORTRAIT_MATTE_CMD` (for example the same model on a GPU). When `PORTRAIT_MATTE_CMD` or the workspace's `commands.matte` is set, always pass `--engine command`: it stops when the command fails, and the agent decides the next step knowing it.
- `auto` (default): `fast` on macOS and `portrait` elsewhere, or `command` when a matte command is set, falling back to the local engine with only a line on stderr: a failed GPU job becomes a long `portrait` run on the CPU, or `fast` with the chair kept. Use it only without a matte command. When the take has a chair or furniture touching the creator, use `portrait` instead of accepting `fast`.

`portrait` and `command` cut the head apart, at full resolution, and steady the mask over three frames. **The edge is reviewed before anything is shown**, whatever the engine:

```bash
uv run -q --python 3.11 --with numpy python <skill-dir>/scripts/check-cutout.py assets/cutout-01.webm   # fails above a jump of 6 px
ffmpeg -v error -y -c:v libvpx-vp9 -i assets/cutout-01.webm -filter_complex "color=c=0x<brand background>:s=1080x1920:r=30[b];[b][0:v]overlay=shortest=1,crop=<w>:<h>:<x>:<y>,scale=390:-1,tile=6x5" ../tests/cutout/edge-%02d.png   # every frame of the edge
```
Look at every frame of the ears, the hair and the glasses, on the background the piece uses. A patch that comes and goes for several frames is usually something behind with the tone of the person. While the head moves little, a wider median takes it out of the finished cutout (`-i <source.mp4> -c:v libvpx-vp9 -i <cutout.webm> -filter_complex "[1:v]alphaextract,format=gray,tpad=start=5:start_mode=clone:stop=5:stop_mode=clone,tmedian=radius=5,setpts=N/FR/TB[m];[0:v][m]alphamerge" -an -c:v libvpx-vp9 -pix_fmt yuva420p -b:v 0 -crf 18 -auto-alt-ref 0`); then measure and look again, because on a fast turn it eats the edge.

```html
<div id="brand" class="clip" data-start="0" data-duration="45" data-track-index="0">
  <div id="texture" style="position:absolute;left:-200px;top:0;width:1480px;height:1920px;background:url(assets/textures/<texture>.png) center/cover;opacity:.5;filter:blur(3px)"></div>
  <img id="logobig" src="assets/logo.png" style="position:absolute;left:50%;top:46%;width:980px;transform:translate(-50%,-50%);opacity:.07">
</div>
<div id="cam"><video id="a-roll" class="clip" src="clip.mp4" playsinline data-start="0" data-duration="45" data-track-index="1" data-has-audio="true" data-volume="1"></video></div>
<video id="cutout-01" class="clip" src="assets/cutout-01.webm" playsinline data-start="0" data-duration="6.2" data-track-index="2" data-has-audio="false" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover"></video>
```
```js
tl.fromTo('#texture',{x:-80},{x:0,duration:4,ease:'none'},0);        // slow drift
tl.to('#cam',{opacity:0,duration:0.4,ease:'power2.inOut'},0.8);      // the real background goes away, the cut-out creator remains
tl.to('#cam',{opacity:1,duration:0.4,ease:'power2.inOut'},3.4);      // the real background returns
```
The cutout always goes above the camera and in sync with it: one `<video>` per section, each starting at its section's `cut` (the example shows the first). To put context b-roll behind, replace `#brand` with the b-roll `<video>` on track 0. `#logobig` is optional: the brand's logo, large and at 7 % opacity, the only logo a video carries by default; leave it out if the brand has none or its guide keeps the logo out of video. `#texture` is the brand texture copied from `brand-guide/assets/textures/` (the soft blur hides the pixels of a small raster; a sharp vector texture goes without it); if the brand has no texture, leave `#texture` out and the dark background stays alone.

## Split view card and head

The card and the head are two layers of the same take, aligned pixel by pixel, each one an untimed wrapper with a `clip-path` around a timed `<video>`: the card shows the take from the edge down with its top corners rounded, the head shows the section's cutout only above the edge (3 px below it, so no seam shows). The shadow is a layer behind the card. With the edge at y 1115:

```html
<div id="shadow" style="position:absolute;left:0;right:0;top:1115px;height:300px;border-radius:80px 80px 0 0;box-shadow:0 -18px 56px rgba(0,0,0,.6);z-index:1"></div>
<div id="card" style="position:absolute;inset:0;clip-path:inset(1115px 0px 0px 0px round 80px 80px 0px 0px);z-index:2">
  <video id="a-roll" class="clip" src="clip.mp4" playsinline data-start="0" data-duration="45" data-track-index="1" data-has-audio="true" style="position:absolute;left:0;top:0;width:1080px;transform-origin:0 0"></video>
</div>
<div id="head" style="position:absolute;inset:0;clip-path:inset(0px 0px 802px 0px);z-index:3">
  <video id="cut-01" class="clip" src="assets/cutout-01.webm" playsinline data-start="0" data-duration="4.2" data-track-index="2" data-has-audio="false" style="position:absolute;left:0;top:0;width:1080px;transform-origin:0 0"></video>
</div>
```
```js
// every section: the take and its cutout move together and only vertically, the eyebrows on the edge
tl.set(['#a-roll','#cut-01'],{x:0,y:1115 - eyebrowsY * scale,scale:scale},sectionStart);   // scale 1: the take 1080 wide
// full camera: the card grows to the frame and the head layer goes once the card covers it; back, the head layer
// returns as the card starts to shrink, with the take back at its section scale
tl.fromTo('#card',{clipPath:'inset(1115px 0px 0px 0px round 80px 80px 0px 0px)'},
  {clipPath:'inset(0px 0px 0px 0px round 0px 0px 0px 0px)',duration:.3,ease:'power2.out',immediateRender:false},t);
tl.to('#shadow',{opacity:0,duration:.15},t);
tl.set('#head',{opacity:0},t + .3);
// graphic only: the card and the head drop together, far enough for the top of the head to leave; back the same way
tl.to(['#card','#head','#shadow'],{y:1920,duration:.35,ease:'power2.in'},t);
```
The `clip-path` animates only between the same form and always with `fromTo`, both ends written whole with `round` and four radii, as above (the way back is the same `fromTo` with its ends swapped); a `to` leaves a strip (`references/hyperframes/traps.md`). A section whose take is zoomed in also moves left by half of what the zoom adds to the width, so it stays centered and covers both sides. `eyebrowsY` is the height of the eyebrows in the take, which the space map checks against the edge.

## Split view with the b-roll filling the top

The b-roll (video or photo, prepared at 1080x1260) fills the whole top of the frame, from y 0 to behind the card edge, with no brand background around it; the card and the cut-out head go over it and the subtitle sits at the seam in its dark box. Each layer is one timed `<video>` or `<img>`: the camera card and the head are untimed wrappers with `overflow: hidden` (`.card-cam` from the card edge down, with radius 80; `.head` from y 0 to 3 px below the edge) around a timed `<video>` of the master and of the cutout, both with `top` set so the eyebrows land on the edge. A timed `<video>` inside a timed wrapper is a lint error (the renderer resolves the two windows differently). Paint order is set with `z-index` per class (b-roll 1, card shadow 2, card 3, head 5, texts 20, subtitles 25): without it, DOM order decides and a b-roll written later covers the card.

## Graphics behind the creator in their own room

For close, natural pieces where the room stays the background and a graphic has to pass behind the creator (posters crossing behind the head in a hook). The background is the camera frame itself, and the creator's cutout goes on top only during the sections where something passes behind: the cutout's edge then only shows against the graphic, and everywhere else the frame is the plain take. Both layers live in the same wrapper, so a push-in or a punch-in moves them together. Do not blur the room behind a cutout, not even by 4 or 5 px: the matte's edge changes slightly from frame to frame, and against a different background it trembles visibly (light stripes on clothes, chair arms the matte catches in some frames and not in others).

`remove-background` leaves objects held in front of the body half transparent (a passport, a phone). Rebuild the cutout with the colors of `clip.mp4` and a matte without holes: decode the alpha with `-c:v libvpx-vp9` (the default decoder drops it), close the mask, fill every hole the silhouette encloses (flood from the top and side borders), soften the edge by about 1 px and encode again as VP9 `yuva420p`.

`remove-background` also keeps what touches the silhouette: figures on a shelf right next to the head, the back of the chair. Either cut out with `--engine portrait`, or multiply its alpha by the person mask of MediaPipe's selfie segmentation (`mediapipe==0.10.14`, `selfie_segmentation`, mask over 0.5, dilated about 25 px and blurred about 6 px): the hair edge of the first cutout stays and everything that is not the person goes. Run it only on the region that will be seen (the head above a split view card is a crop of about 620 x 500 of the master, placed back at its spot in the composition); about 40 s for 2,000 frames.

## See also

- `references/visual-system/showpiece-effects.md`: when the brand background is used
- `references/visual-system/split-view.md`: the card and the head above its edge
- `references/hyperframes/traps.md`: two layers of the same take clipped at the same edge
- `references/hyperframes/special-effects.md`: other effects built on a cutout
