# Design variants to decide

When a detail has to be chosen (the style of an edge, a background, the position of a subtitle, an effect), show two or three real variants instead of describing them. All on the same frame and without touching the approved project:

1. Save a copy of `index.html` outside the project (in the session's scratch folder) and note the frame time.
2. For each variant, write only the change into `index.html` (a CSS rule or a new layer inserted in its place), take `snapshot --at <t>` and copy the frame to `edit/tests/<topic>/<variant>.png`.
3. Restore the copy and check with `diff` that `index.html` is identical.
4. Review each variant at full size and crop the area that changes (for example, the edge and the head) for the close-up. Fix whatever fails in all of them before showing (an edge highlight crossing the forehead, a covered text).
5. Compose a single image with each full variant and its close-up below, with a label (letter and name), show it in the conversation, explain in one line what each one does, recommend one and ask with the structured question tool.
6. Write the chosen variant where the project is generated: into the piece's build script in `edit/` when `index.html` comes from one, so the next build does not undo the user's choice; otherwise into `index.html`. If it sets a criterion for future pieces, propose to the user that it be added to the brand guide.

To explain a rule with an example (why an edge goes in one place and not another), do the same: the same frame with each option side by side and a "right" and "wrong" label or one per height.

## See also

- `references/hyperframes/render.md`: `snapshot` and the review commands
