---
name: recommend-video-hook
description: 'Recommend the hook of a short vertical video (Reel, TikTok, Short or LinkedIn video), on camera or visual only, and the cover title of a carousel or the first line of a post. Reads first the lines the user wrote, chose and rejected, then writes direct hooks, each of a different type, that name the thing or the problem and hit from the first line, and shows them in a table with the type of each one and one recommended. Use whenever hooks, openings, first lines or cover titles are going to be shown to the user, also from another skill, and whenever the user asks for a hook or "how do I start this video", wants to improve a weak opening, choose between hooks or check whether a hook is honest or worn out, and also when the user approves, changes or rejects one. Does not write the full script (that is write-short-video-script).'
---

# Recommend Video Hook

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

A hook stops the scroll with one line. Here it is always [the direct hook](../../PROCESS.md#the-direct-hook) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md#the-direct-hook) without the plugin): read that section whole before writing. The type changes from one option to the next; the bluntness does not.

Every hook the user is shown comes from here, whatever skill the piece is in: the opening of a video or of a script, the cover title of a carousel, the first line of a post. The other skills invoke this one and add nothing of their own about how hooks are written, compared or shown. It is the hook of step 3 of [the process of a piece](../../PROCESS.md), which says how a piece starts, is taken up or ends a step.

Write the hooks in the language of the video, and everything else the user reads in theirs. When the piece is a story because the user asked for one, or a sketch, the line opens that story, and the rest of this skill stays the same.

## Prerequisites

Check these before anything else. If the required one is missing, say so in the user's language, with how to set it up, and stop. If an optional one is missing, go on without it and never fill it with invented values.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The idea, brief, research or script of the piece | Yes | Knowing what the piece is about and what is true in it | Share it in the chat, or write it with `write-short-video-script` |
| `editorial/hook-references.md` (`paths.hooks`) | No | The lines the user wrote, chose and rejected: what the hooks have to look like | Copy `assets/hook-references-template.md` there; each choice adds to it |
| `brand-guide/voice-and-humor.md`, `brand-guide/audiences.md`, `editorial/<channel>.md` | No | The creator's words, who watches and the rules of the channel | Write them following `CONVENTIONS.md`; `examples/crumb-theory/` has them filled in |
| `python3` | No | `scripts/check-hooks.py`, which checks the table before it is shown; without it, go over its points by hand | Part of most systems |

## Write the hooks

1. **Read what the user writes.** The whole table of "What the user writes" in the hook references, as it is now on the remote, because the copy of a worktree can be old: `commands.sources` of `video-assistant.json` with the piece's folder, when it is set; otherwise `git fetch origin` and `git show origin/<default branch>:<path>`. Note which version you read, for the table. A list without the columns of `assets/hook-references-template.md` is first moved to that table, with every line and every word of theirs. Their own lines, next to the ones they turned down, are the target and win over everything else here. See what theirs do and the others do not: the subject, the verb, whose words they are (the trade's or a beginner's), how soon the name or the problem arrives, how much of the piece the first line covers. Pick the row closest to this piece, and never write again what is like something rejected.
2. **Say the piece in one plain sentence,** the way the user would answer a friend who asks what the video is about: who made what and what it does; or the problem, as it is. That sentence is the first candidate, every other one says the same central idea, and nothing later swaps it for something more original.
3. **Choose five types** from [hook-types.md](references/hook-types.md), all different and from at least three groups, that this piece carries with what is true. With fewer than five options, one group less than options.
   - One is the type the piece already is: news, B4; a list, B3; something they do wrong, C2 or D2; a how-to, B2.
   - In news, every option tells what "A piece of news" of the direct hook says, and the best thing they get is the same in all of them. The type is the way in: what it is (B4), the result it leaves (B1), what they can do with it (B2), the known thing it is an alternative to or beats (C4), who it is made for (D1), the thing at work on screen (A5). The types that start from a problem, a fear or a belief (A2, C1, C2, C3, D2) are for other pieces. On a cover, who did it can go in the second line.
   - In a piece that sells, C2 says what they lose, never that it is their fault.
   - Five benefits of the piece in the same type are one option, not five.
4. **Write three lines for each type** in its direct form, and keep the one that hits hardest. Then its second line, when it adds something. A type that only fits by twisting the sentence is changed for another.
5. **Check each one, alone, against every point of the direct hook,** and then next to the user's own lines: would they have written it, or would they have to rewrite it? One that fails is not patched and not shown: write another, of that type or of a new one. All of them pass, not only the recommended one.
6. **Recommend the one closest to what the user writes,** whatever its type and however many facts it carries:
   - First, take the star away from the ones that do not tell the piece on their own: what the thing is or does and the best they get, or the problem. One that puts in its place a use, a feature, a proof or a caveat is out. When none is left, go back to step 4.
   - Then put each one left next to the user's own lines for the same kind of piece, and compare what it tells first, whose words and tone it has and what it says they get. The closest in all three wins; in a tie, the one that sounds most like someone telling it.

A line the user wrote goes in the table word for word, and nothing here takes it out; if the piece does not give all it says, say which beat would change. When the user asks for one type, all the options are of that type and differ in what they say. A cover that has to shout the problem still has several: D2 says it, C2 stops it, C3 says the harm, A2 its cause, B3 counts what brings it and B4 puts a figure on it. `design-reel-cover` says how long it is.

**Where the line goes** depends on the piece: camera only, to camera or voice-over, it is the sentence that opens the voice, and the on-screen text says the same; visual only and without voice, it is the headline of the first screen and has to work in silence; in a carousel, the cover title, which has to win the swipe; in a post, the line before "more". For the first frame, the on-screen text and the sound, [hook-library.md](references/hook-library.md). [evidence.md](references/evidence.md) only to answer a doubt about platforms, metrics or why a type works.

## Deliver

**Hooks are always shown in a table, with the type of each one and one recommended,** also when there are two or when another skill shows them. Five, or the number the user asked for, the recommended one first with ★:

```markdown
Hook references read: <path> at <version>
Closest line of theirs: "<one line of theirs, word for word>"

## Alternatives

| # | Hook | Type | First frame | What they get |
|---|---|---|---|---|
| 1 ★ | **"<first line>"** / <second line> | <code and name> | <a few words, with the on-screen text in quotes when it is not the line> | <what the piece gives them, in a few words> |
```

1. `<version>` is what the command that read the references printed, or the hash of the commit they were read at; `uncommitted` while they are not committed. Without a references file, the first line says `Hook references read: none`. The second one is left out while there is no line of theirs.
2. Save it in `social/<piece>/hooks.md`, with `On-screen text` as a last column and, below, `## Risks and verification`: what the piece still needs to keep each line (a figure, a screenshot). Without a piece folder, use a temporary file.
3. Run `python3 scripts/check-hooks.py <file>` from the workspace. It fails when the references were not read in their current version, when the line quoted is not theirs, when an option brings back one they turned down, when two share a type or when there is not exactly one recommended. Fix what it says before showing anything. `--one-type` only when the user asked for a single type, or for a hook next to its corrected version.
4. Show the whole table in the chat with its two lines, one sentence on why the first is recommended, and the question of which one to use.

Translate the headings, columns and labels into the user's language, mapped under `fields` in `video-assistant.json`: the check and the review page of `write-short-video-script` find them by name. A new round goes above the earlier ones as `## Alternatives, round N: <request>`, numbered on from the previous one.

## Record what the user decides

**In the same turn it arrives,** also when it brings no correction, every line the user writes, chooses, changes or rejects goes in the row of its piece in "What the user writes", with their exact words, and that row goes to the top: the newest decision wins. Create the file from `assets/hook-references-template.md` when it does not exist. What an agent thought is never in it.

The chosen hook is written in one line, with this format, which other skills read:

```
- Hook: <code> <type name>: "<first line>"
```

For example, `- Hook: B2 Direct promise: "Get your dough to rise in a cold kitchen"`. It goes at the top of `hooks.md`, followed by `- Status: chosen <number>`, and in the header of `social/<piece>/piece.md` when it exists. When the choice is made inside the plan of `write-short-video-script`, that skill writes it in `script.md` and `hooks.md`. The code goes in the `Hook` column of `social/index.md`.

## Other requests

- **Evaluate a hook.** A one-line verdict (works, or change it) with the point of the direct hook it fails, and the table with it next to the corrected one. When they had already turned it down, the verdict says so and the table has only the corrected one. One the user wrote is never sent back for its type.
- **Test two.** Two hooks of the table for the same script, as Trial Reels on Instagram, changing nothing else; "Metrics to evaluate a hook" in `references/evidence.md` says what to read.
- **A reference** the user shares (a video, an account, a guide) goes in "Creators and guides" of the hook references: it lends a structure, and what the user writes wins over it.

This skill does not publish, schedule or approve anything.
