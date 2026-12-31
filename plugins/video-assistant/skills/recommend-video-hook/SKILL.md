---
name: recommend-video-hook
description: 'Recommend the hook of a short vertical video (Reel, TikTok, Short or LinkedIn video), on camera or visual only, and the cover title of a carousel or the first line of a post. Reads first what the user approved and rejected before, then writes hooks that say plainly what the person who watches gets, and shows the best in a table with the type of each one and one recommended. Hooks built on a problem, a mistake, a contrast, a question or curiosity, and narrative ones, only when asked for. Use whenever hooks, openings, first lines or cover titles are going to be shown to the user, also from another skill, and whenever the user asks for a hook or "how do I start this video", wants to improve a weak opening, choose between hooks or check whether a hook is honest or worn out, and also when the user approves, changes or rejects one. Does not write the full script (that is write-short-video-script).'
---

# Recommend Video Hook

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is the hook of step 3 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

A hook tells the person scrolling what they get if they stay, and the video gives it to them. By default it is [the plain promise](../../PROCESS.md#the-plain-promise): read that definition before writing, because every step below applies it and none repeats it. This skill chooses which result to promise, among the ones the piece really gives, and says it the way the creator would on camera.

Every hook the user is shown comes from here, whatever skill the piece is in: the opening of a video or of a script, the cover title of a carousel, the first line of a post. The other skills invoke this one and add nothing of their own about how hooks are written, compared or shown.

Write everything the user reads (chat, questions, files), including every hook, in the user's language or in the one the workspace instructions set. Hooks are written in the language the video will be recorded in.

The lengths, counts and thresholds in this skill are recommendations to start from, not measured laws, and its style rules are defaults: the brand guide and the workspace instructions win when they say otherwise. The lengths counted in words assume a language written with spaces between words.

In a piece that sells or is made for a client, the hook promises what the buyer gets, with no blame, no "POV:" and no reproach ("stop wasting money").

## Prerequisites

Check these when the skill is invoked, before doing anything else. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The idea, brief or script of the piece (`social/<piece>/script.md` when it exists) | Yes | Finding what the piece gives, which the hook promises | Share it in the chat; if the `write-short-video-script` skill is installed, the script can be written with it first |
| `editorial/hook-references.md` | No | What the user approved and rejected, read before writing ("The user's taste"), and hooks from creators they like: one more source of candidates, next to this skill's catalog | Copy this skill's `assets/hook-references-template.md` to `editorial/hook-references.md` in the workspace; the skill adds rows with every choice and every reference |
| `brand-guide/voice-and-humor.md` | No | Lines the creator would say on camera without playing a character | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/voice-and-humor.md` is a filled-in example |
| `brand-guide/audiences.md` | No | Who the video is for (step 6 of "Understand the piece" says what to do without it) | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/audiences.md` is a filled-in example |
| `editorial/<channel>.md` | No | The channel's register and rules | Write it following `CONVENTIONS.md`; `examples/crumb-theory/editorial/` has a filled-in channel guide (`instagram.md`) |
| Research on hooks of the workspace, in `reports/` (`paths.reports`) or where its instructions say | No | One more source of candidates and evidence, about this niche or account | `research-content-topic` saves it there |
| `social/<piece>/piece.md` | No | The piece record, whose header receives the `- Hook:` line of the chosen hook | Created in step 1 of the process; fields in `CONVENTIONS.md` |
| `editorial/series/<series>/series.md` | No | Whether the piece belongs to a series with an intro, which the hook has to leave room for | Written when the series is designed, following `CONVENTIONS.md` |
| `operations/research-policy.md` | No | What has to be verified before a data hook states it; without it, every figure in a hook needs a source the user accepts | Write it following `CONVENTIONS.md`; `examples/crumb-theory/operations/research-policy.md` is a filled-in example |
| The agent's structured question tool | No | Asking the user to choose the hook (`AskUserQuestion` in Claude Code); without one, ask in the chat with every candidate in view | Part of the agent |
| A web reading tool | No | Opening an article, a guide or an account the user shares as a hook reference; without it, ask the user to paste the text | Part of the agent |
| `python3` and a separate conversation on a small model, or `commands.localReader` | No | The simulated readers of step 11 of "Choose the hook", with `scripts/read-hooks.py`; without them, that step says what to do | Part of the agent; `commands.localReader` in `video-assistant.json` names a command that runs a small model on this machine |
| `analyze-video` skill | No | Transcribing a reference video the user shares, and reading `commands.localReader`; without it, ask the user for the first line and describe frame 0 from what they say | Install the `analyze-video` skill of the video-assistant plugin |

## The user's taste

What the user approved and rejected is read **before the catalog and before writing a single line**. It is the "Approved and rejected" table of `editorial/hook-references.md` (`paths.hooks`), and it wins over the catalog, the rubric, the evidence and the readers.

1. **Read it as it is now on the remote,** because the copy of a clone or a worktree can be old: run `commands.sources` of `video-assistant.json` with the piece's folder, when it is set, and read every page it prints; without it, or if it fails, `git fetch origin` and `git show origin/<default branch>:<path>`. Add the rows that only the working copy has. Without a remote, read the working copy and say so.
2. **Take the mold of what was approved** and look for this piece's own content. What repeats the mold of something rejected is not written, even with other words. When two rows disagree, the most recent one wins.
3. **Say it in the delivery,** in the chat and in `hooks.md`: `Hook references read: <path> at <version>`, with the version `commands.sources` prints or the commit of the remote branch (`git rev-parse --short origin/<default branch>`), and which row the hooks follow. Without the file, say that there is no list yet.
4. **Write down every decision in the same turn it arrives,** also when it brings no correction: each hook, title or cover headline the user chooses, approves, changes or rejects is a new row on top, with the date, the exact line, their exact words and the piece. If the file or the table does not exist, create it from `assets/hook-references-template.md`. What a reader or the agent thought is never a row.

References and rows are never saved inside this skill's folder, which is replaced when the skill is reinstalled.

## Load context

Read the workspace files of the table that exist.

The unit this skill chooses and records is the **template**: one of the 24 hook types of the catalog, in six families, each with a code and a name (for example `B2` Direct promise).

Read the catalog in parts:

1. Always `references/hook-templates.md` (the index: every type and whether it is plain, which ones fit each format, the spoken formulas and the ranking), `references/hook-library.md` (where a result comes from, visual and sound devices, the gates and the scoring rubric) and `references/hooks/b-result-and-promise.md`, the family of the plain promise.
2. The other files of `references/hooks/` only for a type that was asked for or that carries the promise in this piece (C2, D1, D3, D4, F1, F3). Each card says why the type works, its structure with gaps, when to use it and when not, a spoken and an on-screen example, the first frame, its length, its mistakes, where it works best, its evidence and how it scores.
3. `references/evidence.md`, to justify a decision or settle a doubt about honesty, platform, metrics or worn-out lines.

Then the rest of `editorial/hook-references.md` and the workspace's research on hooks, when they exist. A creator the user likes gives a structure, not an approval: it enters as "Plain, with a promise, on request or narrative" in `references/hook-templates.md` says.

If the user shares a video, an account, an article or a guide as a hook reference, add it to `editorial/hook-references.md` before proposing, as that file's instructions say.

## Understand the piece

Before proposing anything, pin down in one or two lines:

1. **Central idea and payoff.** What the video actually gives: a result, a method, a data point, a stance. If the material does not make it clear, ask the user or deduce it from the script and state it. A hook without an identified payoff is potential clickbait; in that case the hook changes, the video does not get inflated.
2. **Kind and format:** camera only, to camera, voice-over or visual only; educational, news, tool or product demo, opinion, build in public or humor sketch. Each format has natural templates (table in `references/hook-templates.md`). With camera only, frame 0 has only the person, what they hold and text. When a visual video has no narration, nothing is spoken: its hook is the first frame and the words on it, and it has to stop the scroll without sound. So the "spoken line" of each candidate is the headline that is read and the "second line" is the text that follows it. When it is narrated, the spoken line is the sentence that opens the narration, and frame 0 is the first scene. For news, recommend a direct lead naming what changed and what it does. Use line two for what the video explains. Reserve “just” and “now” for recent events. In a carousel the hook is the cover title with its support line, the first frame is the cover image, and what it has to win is the swipe; in a post, it is the first line, before "more", and there is no frame.
3. **Platform and length.** Instagram asks that the first 3 seconds hook and only recommends videos of 3 minutes or less to non-followers; TikTok asks for the proposition in 3 seconds and the hook within 6; YouTube measures whether people "stayed to watch" past the first seconds; LinkedIn asks for 3 seconds and a professional audience. The same hook usually works for all four; change the on-screen text or the register when it does not.
4. **What is true.** Which figure is verified, which experience exists, what proof there is ("Proof" in the plugin's `PROCESS.md`). The hook can only rest on that. Do not invent results, anecdotes, credentials or emotions.
5. **Approach.** Direct or story, from `script.md`, the plan or `script.approach` (`direct` by default), and whether the workspace instructions or the user asked for a type that is on request.
6. **Audience.** Take it from the brand's audience file. If there is none, ask who the video is for before writing.

Ask only if the answer materially changes the hook (for example, if it is unknown whether there is a visual result to show). In all other cases, state the assumption and move on.

## Choose the hook

1. **Start from what the person gets.** Write in one line what they will have or be able to do at the end, starting with the verb. That line, said the shortest way, is already the first candidate. A concrete example (one case, task or object) enters the hook only when it is stronger than the idea: it stops more people and does not make the idea look smaller. Otherwise it is proof for the body.
2. **List the results the piece gives,** from 4 to 6: the whole outcome, the part of it this audience wants most, what gets done by itself, for which tool or place, how soon, with how little. Each one is the central point of the piece, in the words the audience uses. A side fact from the research, however surprising (who invented something, a trademark, a curiosity), circles the point instead of naming it: it goes to the body as a re-hook. The candidates, and later the options of the table, differ **in the result they promise, not in the mold**.
3. **Visual first.** For each result, decide what is seen in frame 0 and what on-screen text sums it up, with devices from the library (object or result on screen, split screen, marked text). As a recommendation, the on-screen text of a hook has 3 to 5 words and stays under 8, so it is read in the first second; this is the length every other mention of the hook's on-screen text refers to. An affirmative headline that reads as a question in capitals is rewritten ("YOU KNOW HOW MANY…" becomes "NOW YOU KNOW HOW MANY…"). The headline of a visual video without voice is the hook line itself, in as few words as the promise allows; when it and its support go past the 12 words a screen holds, the support has the next screen. The spoken line names the same thing that is seen and read. Never a neutral face with no text or context, never a logo (nor, when there is no camera, a title card or an empty background).
4. **Write at least 12 candidates,** two or more for each result, all of them plain promises: other verbs, the thing named another way, another support line. Each candidate has its template (code and name), a spoken line, a second line, frame 0 and on-screen text. When the `edit-short-video` skill is installed, read its `references/visual-system/opening-and-closing.md` before writing them: frame 0 and the on-screen text follow its spectacular hook. Read also its `references/visual-system/showpiece-effects.md`: a candidate that an effect fits, as "Effects of the catalog" there says, offers it in its first frame, and the user can choose the hook without it. Copy structures, never the content of the examples: the content comes from the payoff and the verified facts of the piece. A type on request is written only when it was asked for, and apart; when the workspace sets it as the rule of that place, all the candidates are of that type.
5. **Pass the gates, then rank.** The gates of `references/hook-library.md` are answered in writing before anyone reads the candidates, and they win over the readers: result, this piece and two seconds decide whether the line is direct, and promise whether it is true. A candidate goes on only with a yes in the four, or in the last three when its type was asked for or is the rule of that place, each with its answer written next to it; one no, and it is rewritten or it is out. The ones left are scored with the rubric of the same file and ordered with "Ranking" in `references/hook-templates.md`, where a plain promise always goes before a type on request that is not the rule of that place, whatever each one scores. A line the user wrote goes in the table as it is, whatever its type: no gate or score takes it out, and when the piece does not give all it promises, say which beats would change.
6. **Filter with brand judgment.** Discard generic execution (a line that could open any video on the topic), the promise the video does not keep, unverified figures, anecdotes the creator did not live, a test of its own as proof, hype with nothing to show ("this changes everything") and asking for interaction as an opener ("comment X if...").
7. **The best one wins,** even when recent pieces used the same template: the type is never changed only to vary. What does not repeat is the line, its subject and its second line.
8. **Silent test.** The first three seconds without audio: if it is not clear what it is about, on-screen text or an image is missing.
9. **Payoff test and early proof.** Point out where the hook is paid off and which part of that proof appears before second 10 (a figure with its source, a real case, the real thing at work). If the piece belongs to a series with an intro, that proof has to fit in the hook itself, before the intro. In a sketch, decide between dramatic irony (premise visible from the start) and reveal (something hidden until the punchline); in 30 seconds dramatic irony almost always wins.
10. **Write to be spoken.** The first line, with the length the definition gives, has no greeting, no "in this video", no opening filler and no jargon. The second line says how or with what (after a "Stop…", what they take away), in one concrete thing, and never asks, warns or teases. Read both out loud: if the first one needs the second to mean something, rewrite it.
11. **Have them read.** All the candidates that passed the gates go, shuffled, to three simulated people of the audience, one of them new to the topic, in a single call to a small model: `python3 scripts/read-hooks.py ask <candidates.json> --reader "<who>"` (three times `--reader`), which writes the prompt with only what is seen of each hook and, with `commands.localReader`, makes three short calls instead, one per person. Without that command, the prompt goes to a separate conversation, as [Blind readings](../../PROCESS.md#blind-readings) says, and `read-hooks.py answers` turns its answer into a table. Each person says whether they stay or scroll, what they think it is about, what they want to know next and in which word they get lost.
   - **What it decides:** the word where someone gets lost, or the line whose topic they get wrong, is rewritten, and the promise stays. That is what a small model sees well.
   - **What it does not decide:** a reader never takes out a hook that passed the gates, never brings back one that did not, and never puts a type on request before a plain promise. Whether they stay only breaks a tie of the ranking, because simulated people stay too easily, and a reading without faults is not proof that a hook is good: the table never presents it as one. What they want to know next says which beat goes first.
   - **At most one more call,** with the rewritten ones and the two best of the ranking. The script refuses a third.
   - A hook the user wrote or approved is not changed: if something in it is not understood, tell them.
   - With no way to do either, read the lines alone yourself and say what each one gives.

## Deliver

**Hooks are always shown in a table, with the type of each one and one recommended,** also when there are two or when another skill shows them. Five, or the number the user asked for, in the order of the ranking and the recommended one first with ★:

```markdown
## Alternatives

| # | Hook | Type | First frame | What they get |
|---|---|---|---|---|
| 1 ★ | **"<spoken line>"** / <second line, when it has one> | <code and name> | <a few words, with the on-screen text in quotes when it is not the line> | <the result it promises, in a few words: a different one in each row> |
```

- **In the chat**, the table; below it, in one or two sentences, why the first one is recommended; the line `Hook references read:` of "The user's taste"; and the question of which one to use. What a hook still needs (a screenshot, a figure to verify, an effect of the catalog with its `id`), and who asked for a type that is on request, goes in one line under the table with its number. Never ask which one to choose without having shown them all in the chat first.
- **In `social/<piece>/hooks.md`**, the same table with two more columns at the end, `On-screen text` and `Score` (`14/16`), preceded by `## Reading of the piece` (`Hook references read:`, payoff, format, platform and length, what is true, results found, assumptions) and followed by `## Risks and verification`. The recommended one, and the chosen one if it is another, have their own section, `## <number>. <spoken line>`, with `- Delivery:`, `- Paid off:` (where, with the proof before second 10) and `- Why this one:`.

Translate the headings, columns and labels into the user's language, mapped under `fields` in `video-assistant.json`. The review page of `write-short-video-script` (`review-script.html`) reads this file and finds each column by its name, so keep them, with the number and the ★ in the first one and the line in bold. Each new round the user asks for goes above the earlier ones as `## Alternatives, round N: <request>`, numbered on from the previous round so every hook keeps its own number. Without a piece folder, the hooks stay in the chat.

**Record the choice.** When the user chooses, add its row to "Approved and rejected" ("The user's taste") and write the hook in one line with this exact format, which other skills and the next run of this one read:

```
- Hook: <code> <template name>: "<spoken line>"
```

For example, `- Hook: B2 Direct promise: "Get your dough to rise in a cold kitchen"`. This skill writes the line at the top of `hooks.md`, followed by `- Status: chosen <number>` with the hook's number in the table, and, when the piece record exists, in the header of `social/<piece>/piece.md`. When the choice is made inside the plan of `write-short-video-script`, that skill writes the line in the "Hook" section of `script.md` and in `hooks.md`. The code goes in the `Hook` column of `social/index.md` when the piece gets its row.

If the user asks to evaluate an existing hook, answer just as briefly in the chat, with a one-line verdict (works, works with adjustments, change it) and the reason, and show it in the table next to the corrected version, which is the recommended one. One the user wrote or approved is never sent back for its type.

If the user asks to test variants, propose two hooks of the table, for the same script, that promise different results, and suggest Trial Reels (Instagram shows the Reel first to non-followers) as the test, comparing trial against trial and changing a single variable. Read the result with the metrics listed in "Metrics to evaluate a hook" of `references/evidence.md`. If the retention curve drops in the first 3 to 5 seconds the problem is the hook; if it drops later, the problem is in the script.

## Rules

- The hook is written as the creator would say it out loud. A proven template is fine; if the execution sounds like a generic creator, rewrite it with the idea only this piece has.
- Punctuation and style follow the brand's voice guide (`brand-guide/voice-and-humor.md`) when it sets rules for public text.
- Write the line in the creator's own voice, as the voice guide describes it; do not flatten it or force expressions that are not theirs.
- Keep each term in the form the audience says and searches for. A trade term stays out of the first line if part of the audience does not recognize it.
- Separate fact, inference and opinion: a data hook requires a source; a contrarian hook requires the script to support the stance with evidence.
- Do not promise in the hook something the script does not demonstrate or, in a piece that sells, something the buyer cannot check before paying, in a demo or a sample. When in doubt, choose a smaller result the piece gives whole; do not raise the script, and do not hedge the line.
- Humor in the hook only if it does not sacrifice clarity at second 3. In sketches, the hook is the premise in action, not a joke beforehand.
- This skill does not publish, schedule or approve anything. The final hook is approved by the user or, when they asked to go on without them, by whoever decides in their place ("Without the user" in `PROCESS.md`).
