# The HyperFrames CLI and its contract

Resolve `commands.hyperframes` at the workspace root before changing directories. A configured launcher (including an installed plugin CLI) replaces the npx default unless `HYPERFRAMES_CLI` is set.

The HyperFrames CLI runs from the project folder as `$HF <command>`, with `HF="${HYPERFRAMES_CLI:-npx --yes hyperframes@<version>}"`: by default the version these recipes were verified with, recorded in `assets/hyperframes-verified.txt` (0.10.44). To run another CLI (a global install, a plugin that updates itself), set `HYPERFRAMES_CLI` and run `<skill-dir>/scripts/verify-hyperframes.sh` before the first composition of a session (`SKILL.md`, "Dependencies"). Verified on macOS with Apple Silicon and on Linux, with ffmpeg builds without libass, drawtext or zscale. Local render of a talking-head piece: about 4 s of processing per second of video at 30 fps. `<skill-dir>` in a command stands for the path of this skill's folder; replace it with the real path. Piece paths (`social/<piece>/...`) are relative to the workspace root (layout in the plugin's `CONVENTIONS.md`); the `$HF` commands and the paths that start with `assets/`, `renders/` or `clip.mp4` run from the project folder, `social/<piece>/edit/project/`.

If the HyperFrames skills are installed (its `hyperframes` skill), read its contract before the first composition of the session; its work loop and its desktop app steps do not apply, since the proposal, approval and render flow of this skill replaces them. Summary of the contract these recipes use: root `<div data-composition-id="main" data-start data-duration data-width data-height data-fps>`; every element visible over time carries `class="clip"`, `data-start`, `data-duration` and `data-track-index`, and a stable `id`; a `<video>` carries `data-has-audio`, and `<video>` and `<audio>` carry `data-volume`; a single paused GSAP timeline in `window.__timelines["main"]`; HyperFrames finds it and plays it deterministically.

## See also

- `references/hyperframes/project.md`: the project folder, tokens and fonts
- `references/hyperframes/composition.md`: the base `index.html` and the tracks
- `references/hyperframes/render.md`: `check`, `snapshot` and the renders
