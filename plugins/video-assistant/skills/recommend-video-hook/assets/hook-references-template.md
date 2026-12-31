# Hook references

This file lives in the workspace as `editorial/hook-references.md`, and `recommend-video-hook` reads it before writing any hook, title or cover headline, in the version of the default branch on the remote.

## What the user writes

One row per piece: their line next to the ones they turned down, which is what teaches how they write. It wins over any other guide, and when two rows disagree the upper one does. Every line they write, choose, change or turn down goes in the row of its piece in that same turn, with their exact words, also when it brings no correction. A new piece goes on top, and so does the row that gets a decision. What an agent thought is never in it. It is one table, with no blank lines between rows; inside a cell, lines are separated with ` · `, and the first line from its second one with ` / `.

| Piece | What they wrote or chose | What they turned down | What they said |
|---|---|---|---|

## Creators and guides

Hooks from creators the user likes, for their structure, never their content. They are not approvals of the user: "What the user writes" wins over them, and each one is said as "The direct hook" of the plugin's `PROCESS.md` asks.

| Date | Creator or guide, and link | First line, or what it says | First frame | Type | What is taken |
|---|---|---|---|---|---|

To add one, `analyze-video` transcribes the first seconds of a video and extracts its frames from 0 to 3 s; without it, ask the user for the first line. "Type" is a code and name of the skill's `references/hook-types.md`.
