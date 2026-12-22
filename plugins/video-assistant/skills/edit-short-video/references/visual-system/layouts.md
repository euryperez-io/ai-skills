# Screen layouts

Three ways of dividing the frame: two for pieces with the creator on camera and a third for pieces without a camera take. Plan each beat separately. Use split for commentary on evidence, graphics alone for detail and full camera for personal reactions.

1. **Visuals around the creator (default).** The creator to camera and the visuals float around them or pass behind them, as `references/visual-system/principle.md` describes.

2. **Split view (pieces with a lot of b-roll).** B-roll on top, subtitle at the seam and the creator below in a camera card from which their head sticks out. For videos where every line has its screen (demos, news with sources, step-by-step explanations with screenshots, a graphic every 3 to 5 s) and the face accompanies more than it leads. Not for opinion or sketch. Its construction, variants and modes are in `references/visual-system/split-view.md`.

3. **Full-frame scenes (visual video).** The piece has no camera footage: one scene at a time fills the canvas over a backdrop that lasts the whole piece, each scene with one lead visual that acts once and the text that goes with it. `references/visual-video/scenes.md` describes the scenes and their transitions, and `references/visual-video/template.md` the base template.

## The three modes

In a talking-head piece, three modes alternate by what each beat needs; a camera-only piece stays in full camera:

| Mode | `edit.screenMode` | What is seen | For |
|---|---|---|---|
| Split | `split` | The graphic on top and the creator below, in the card | Commenting on evidence: a screenshot, a source, a step |
| Graphic only | `graphic` | The graphic or the b-roll fills the frame and the voice goes on | A detail that needs the whole width, a strong figure, a place |
| Full camera | `camera` | The creator fills the frame | The key point, an opinion, the advice, the close |

- `edit.screenMode` in `video-assistant.json` is the mode most beats start from; the others come in when the function asks for them. Without it, choose the starting one for the piece and say it in the proposal: `split` when almost every line has something to show, `camera` when the face leads.
- Change mode when the idea changes, stretch by stretch, and mark the mode of each beat in the proposal. A mode that changes with nothing new to show is decoration.
- The hook and the close go in the mode where the creator speaks directly, unless what stops the scroll is an object.
- How each change moves is in "Three alternating modes" in `references/visual-system/split-view.md`.

## See also

- `references/visual-system/principle.md`: the visuals around the creator and the base rules
- `references/visual-system/split-view.md`: layout 2 in detail
- `references/visual-system/zones.md`: the safe zone
- `references/visual-video/scenes.md`: layout 3, the scenes of a visual video
