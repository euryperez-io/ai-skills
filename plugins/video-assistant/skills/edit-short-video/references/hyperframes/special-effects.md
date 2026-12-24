# Special effects

## Freeze with depth (hook)

A moment of the b-roll (a hug, a handshake, an applause) stops when the action is complete and gains depth: the clip runs with a slow push-in until that instant; there a still of the same frame enters blurred and darkened as the background, the people in it, cut out from that frame (`cutout.py`, at the same position and scale as the clip so they do not jump), pop forward with a short `back.out` scale, and the giant word enters between them and the background, never over their faces. The exit goes into the word: the word comes to the front and scales until its color fills the frame while the people and the background fly past, and a circle opening in that color reveals the next shot. The frozen frame is the one where the action is complete (the hug closed, not the arms still open), chosen at full size frame by frame.

## Closing gesture that covers the lens

When the brand guide defines a close where the creator covers the lens with a hand or an object, the frame fades to black with the gesture: a black layer over everything that goes from 0 to 1 in about 0.14 s, starting when the object already covers most of the frame (find the instant frame by frame at 30 fps), and black until the end, about 0.3 s. A cutout cannot follow an object pressed against the lens, so in those frames the plain take is what shows. In a split view section the card grows to full screen in about 0.3 s while the hand approaches, so the hand covers the whole frame before the cut to black.

## A real object in 3D

The user approves one or two still frames of the object in the composition, at its final size and light, before anything is animated. Use Three.js when a turn exposes another side, the camera moves around an object or reflections must change with the view. Start from a licensed GLB or build the parts to scale. Check the pivot and silhouette from the front and side. Give the object thickness, bevels, materials, soft directional light and a contact shadow. Match the camera perspective to the take. Load meshes and textures before capture. Drive the camera, transforms and shader time from the composition timeline, with a render on seek. Avoid an independent animation loop. Compare snapshots of the same frame reached from both directions, including at the widest turn.

## Letters in a scene

- **3D letters seen from above:** the camera comes down, animated, until the word reads clean, and stays there for its reading time.
- **An object in front of a word** is whole, with a clean edge, or the letters show complete. A partial mask reads as a glitch. Look at it frame by frame, also while it moves.

## Props that follow a face

For dark props photographed on white, use an inverted luminance matte to preserve fine edges. Use Python 3.11 with `mediapipe<0.10.22` for Face Mesh. Process the matching segments of `clip.mp4` and the head cutout together in one script, applying the same crop and punch-in so landmarks and props share output coordinates. Smooth landmarks over five frames, then scale and rotate with the line between outer eye corners (33 and 263). Choose anchor points near the attachment, such as nose base 2, upper lip 0 or mouth corners 61 and 291. Match focus with a slight blur and soft shadow. Reuse the transform and timing across overlapping layers. Inspect turns and changes of expression at full size. If tracking drops, correct those frames before rendering. Starting sizes: glasses, about 1.5 times the distance between the outer eye corners, centered a little below the eye line and, over real ones, about 15 % taller to hide their frames; a mustache, right under the nose and a little wider than the mouth. Blur of about 0.6 px. Review one frame per second at full size: the prop must not slide when the head turns or the mouth opens.

## See also

- `references/hyperframes/cutout.md`: the cutout engines
- `references/visual-system/opening-and-closing.md`: the hook and the close
- `references/visual-system/showpiece-effects.md`: the quota of showpiece effects
