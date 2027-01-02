# Ideation of a visual-only video

Step 5 of the process. When nobody speaks or appears the images are the whole piece, so the user chooses them before anything is built; they can skip it, but recommend not to, because changing them later means building the piece again. In voice-over or to camera the same method serves.

## The rules of the kind

- **Nobody on camera in any frame:** no video, cutout or photo of a person who presents, also at the close. The illustrated character the brand guide defines may appear; it is not a person on camera.
- **A version of a video that had someone on camera** takes its angle and its facts. Its shots and its screens do not come in as they were: the idea is told again with images of its own.
- **The approach of the piece holds here too.** With the direct one, the default, the first frame already shows the thing or the problem [the hook](../../../../PROCESS.md#the-direct-hook) names, and its text says it: the direction gives it an image, not a plot, and nobody plays a character in it.
- **The thing itself, by default.** The piece shows what it talks about: the screen, the file, the product, the figure, the result. A visual world (a setting or an object foreign to the topic that runs through the piece) or a metaphor goes in only when the user asks for it or chooses it next to a direct direction. It is never the only option nor the recommended one, and then it shows how the thing works while the text says what it is.
- **The b-roll is the lead.** Scenes, objects and places built, generated or filmed for this piece fill the frame. A raw screenshot of a product appears only where it proves something, for as long as the proof takes; its screen, when it is what the piece is about, is built as a scene (`references/visual-system/generated-scenes.md`).

## The level

The level is about how a thing is shown, and it asks for no setting nor metaphor. Every direction starts from **one central image that tells the idea by itself**, without sound or text, with room for the camera to move. For example, a price that drops: the receipt fills the frame, on a table with light from one side; the camera runs down its lines, stops at the total, the old figure is struck out and the new one is printed under it. The image has:

- **Planes of depth:** something in front, the subject and something behind, that cover each other as the camera moves.
- **Light with intention:** it comes from somewhere, and it falls on what matters.
- **A camera move that leads from one idea to the next:** it enters, goes through, turns or comes out, and each scene starts where the previous one left it.
- **The brand's colors** in the light, the materials and the background, not only in the text.
- **The product's interface inside the scene:** on a window or a screen, with its perspective and its light. The text has its place in the frame ("The text has its place").

Flat shapes, icons or cards over a plain color are a direction only when the brand guide or the user asks for them. The same level holds for the full-screen scenes built or generated for a piece with voice-over or to camera. Generated images follow what the workspace sets for them (tool, style, limits) and, without it, `generate-ai-images`.

## 1. Six to eight directions

When the `prevent-design-slop` skill is installed, invoke it before writing them, and again on the frames of section 2 before the user sees them. It only warns: the user decides.

**Before exploring, ask whether they already have an image in mind**, unless they already said so, and wait. If they do, it is the direction: take it to "The level", compose its four frames as in section 2 and show only that one. The rest of this section is for when they do not, or when they ask for alternatives.

Each one is a different idea of how to show the piece, not a different color for the same one. **The first one is direct:** it shows the thing itself, and the recommended one is direct too. The workspace's own guide (`paths.ideation`) wins over this method. First write what the eye must understand in each beat, in one sentence ("everything is measured in the same unit", not "beat 3"), and ask what it looks like when it happens. Vary the way of showing it. An alternative brings in something foreign to the topic, so it says why it would win in this piece, and it is left out when the user asked only for direct ones:

| Kind | Way | What it is |
|---|---|---|
| Direct | The thing itself | The product, the figure, the document or the result, working at full screen |
| Direct | Real scene | The place where the thing really happens, and what changes in it |
| Direct | Scale | The figure shown at its real size next to something known |
| Direct | Mechanism | How it works inside, in section or taken apart, in 3D |
| Direct | Contrast | The thing before and after, or with and without it, sharing the frame until one wins |
| Direct | Type | The words are the objects of the scene: they weigh, break, open and cast a shadow |
| Alternative | Object | An everyday object with a single change, which goes through the piece |
| Alternative | Metaphor | The idea turned into something physical that anyone has seen (a queue, a leak, a scale) |
| Alternative | Material | Everything made of the same thing: paper, clay, threads, light |

Two directions that share the way, the object and the light count as one. For each one write, in five lines: the idea in a sentence, what is seen in the hook, what turns it halfway, how it closes, and its central image with its planes, its light and its camera move. Filter only when all are written: the first idea is almost never the one that is remembered. Judge them with these criteria and say which ones fail:

- It is understood without voice and without reading: the image alone tells what the piece is about.
- It belongs to this idea: with another topic it would not work.
- It has something that evolves, so each scene starts from the previous one: the same screen, file or figure in a new state. Ten different graphics are not remembered, and no invented world is needed to tie them.
- It reaches "The level", and its last line shows how.
- Very visual does not mean physical effects: drops, impacts, shake or 3D with weight go in one or two moments.
- The whole audience knows the reference, not one country.
- It can be built well with the tools and the time there are. What cannot is said now.

In a news piece all of them are direct: the product, the figure, the source (`references/visual-video/scenes.md`).

## 2. The best three, as real frames

Compose four frames of each of the three best directions, at least one of them direct, at 1080x1920, with the real text, the brand fonts and colors and the images they would have: **hook**, **turn**, **strongest moment** and **close**. Build them with HyperFrames (`snapshot`), with the images generated or filmed for the test (`generate-ai-images` when it is installed). A description, a sketch, a moodboard or a stock image with text over it is not a frame.

- Every frame shown is a frame of the proposal. A capture of the source video, of a reference or of another piece is never shown as if it were the proposal; if it helps to explain, its label says what it is.
- **A visual critic looks at them before the user does:** a new session that gets only the frames and the brand's colors, or the agent itself when it cannot open one. For each frame it says what the image tells without reading it, its planes of depth, where the light comes from and what it falls on, where the camera goes next, whether the interface lives in the scene, and whether anything covers the text. A frame that fails one of them, or the check below, is made again; it is never shown with an excuse.
- 3D objects: these frames are also their approval. Animate only what was approved in still.

Show the three in the conversation itself, as an image with one row per direction, never only its path, with the idea of each in a sentence and the recommended one, which is direct, first with its reason. The user chooses one, or mixes; record it in `script.md` with the frames, saved in `edit/tests/ideation/`. They are the first frames of the edit proposal, which adds the ones of the other screens (`references/visual-video/format.md`).

## 3. The text has its place

- Clean typography in the free space of the image, or an object of the scene (written on a wall, a box, a screen or a ticket, with its perspective, its light and its shadow) when being an object says something more. A title is never made 3D by default.
- The scenery never covers what has to be read. An object may pass in front of a word as part of the entry or the exit, following "Letters in a scene" in `references/hyperframes/special-effects.md`.
- It arrives on the beat of the music. Once it lands, it stays whole and still for its reading time.
- As a caption at the bottom it goes only in the moments where it works better: a source, a nuance, a scene that needs the whole frame.
- Blocks of up to 12 words, a headline of 5 and a support of 7, at 0.3 s per word (`references/visual-video/without-voice.md`).

## 4. The first frame

It stops the scroll without sound: one image nobody expects, already moving, with the hook legible at a glance. The hook comes from `recommend-video-hook`, written for this kind: what counts is the frame and what is read in it. Never a title over a plain background, nor over the strongest part of the image.

## Check before each render

Take one frame per scene, one inside each transition and the first and the last one, look at them all at full size and go on only when the seven are true. In the review, tell the user the result in one line.

1. Nobody on camera in any frame, close included.
2. No text cut by the edge, by its box, by the scenery or by an object once it has landed.
3. No half of the frame empty: what is empty is air around something, not a hole.
4. It is understood without sound: someone who sees only the frames, in order, tells what it is about and what it concludes. Ask a new session that has not seen the script, when the agent can open one, and compare its answer with the payoff.
5. The images are of this piece: none comes from the source video as it was.
6. A screenshot of a product is there because it proves something.
7. Every frame keeps "The level" of the approved ones: depth, light, the camera that leads to the next idea, the interface inside the scene and the text in its place.
