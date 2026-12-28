# Hook references

This file lives in the workspace as `editorial/hook-references.md`, and `recommend-video-hook` reads it before writing any hook, in the version of the default branch on the remote.

## Approved and rejected

What the user chose, approved, changed or rejected: hooks, titles and cover headlines. It wins over everything else, here and in the skill's catalog, and the most recent row wins over an older one. Each decision is a new row on top, added in the turn it arrives, also when it brings no correction, with the exact line and their exact words ("none" when they said nothing else). What an agent or a simulated reader thought is never a row.

| Date | Verdict | Line | Their words | Piece |
|---|---|---|---|---|

## Creators and guides

Hooks from creators the user likes, analyzed to copy their structure, never their content: transcribe the first line of a video that performed well, keep the structure and fill it with the facts of the new piece. They are references of structure, not approvals of the user, so they enter with the same rules as the skill's own catalog.

### Videos and accounts

When the user shares a video or an account as a reference, invoke the `analyze-video` skill through the skill tool to transcribe the first seconds and extract the frames from 0 to 3 s, and add a row. Without that skill, ask the user for the first line and describe frame 0 from what they say. The "Template" column carries the code and name of the closest template in the skill's `references/hook-templates.md`.

| Date | Creator and link | First line | Frame 0 | On-screen text | Template | What is taken |
|---|---|---|---|---|---|---|

### Articles and guides

When the user shares an article or a guide about hooks, read it and add a row with what it contributes: a spoken formula, a visual device or a piece of evidence, with the template it belongs to.

| Date | Source and link | What it says | Template | How it is used |
|---|---|---|---|---|
