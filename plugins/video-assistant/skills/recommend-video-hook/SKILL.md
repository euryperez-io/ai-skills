---
name: recommend-video-hook
description: 'Recommend the hook of a short vertical video (Reel, TikTok, Short or LinkedIn video), on camera or visual only, and the cover title of a carousel or the first line of a post. Starts from an idea, a brief or a script, writes many candidates with a catalog of 24 hook types, drops the ones that put nothing at stake or answer themselves, compares the rest blind with new readers and shows the ones that win in a table with the type of each one and one recommended. Direct by default; narrative hooks only when asked for. Use whenever hooks, openings, first lines or cover titles are going to be shown to the user, also from another skill, and whenever the user asks for a hook or "how do I start this video", wants to improve a weak opening, choose between hooks or check whether a hook is honest or worn out. Does not write the full script (that is write-short-video-script).'
---

# Recommend Video Hook

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is the hook of step 3 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

A hook is a three-second promise that the video pays off later. This skill chooses what to promise and how, so that the person scrolling stays and, at the end, feels the video gave them what the opening announced. It does not look for the most aggressive hook; it looks for the one the creator can deliver on and would say on camera without playing a character. By default it is direct: it names the idea or the problem, not a scene.

Every hook the user is shown comes from here, whatever skill the piece is in: the opening of a video or of a script, the cover title of a carousel, the first line of a post. The other skills invoke this one and add nothing of their own about how hooks are written, compared or shown.

Write everything the user reads (chat, questions, files), including every hook, in the user's language or in the one the workspace instructions set. Hooks are written in the language the video will be recorded in.

The lengths, counts and thresholds in this skill are recommendations to start from, not measured laws, and its style rules are defaults: the brand guide and the workspace instructions win when they say otherwise. The lengths counted in words assume a language written with spaces between words.

When the audience needs help solving a problem, name the obstacle without assuming who caused it. In a piece that sells or is made for a client, the hook states the problem as the person lives it, with no blame, no "POV:" and no reproach ("stop wasting money").

## Prerequisites

Check these when the skill is invoked, before doing anything else. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The idea, brief or script of the piece (`social/<piece>/script.md` when it exists) | Yes | Finding the payoff the hook promises | Share it in the chat; if the `write-short-video-script` skill is installed, the script can be written with it first |
| `brand-guide/voice-and-humor.md` | No | Lines the creator would say on camera without playing a character | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/voice-and-humor.md` is a filled-in example |
| `brand-guide/audiences.md` | No | Who the video is for (step 6 of "Understand the piece" says what to do without it) | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/audiences.md` is a filled-in example |
| `editorial/<channel>.md` | No | The channel's register and rules | Write it following `CONVENTIONS.md`; `examples/crumb-theory/editorial/` has a filled-in channel guide (`instagram.md`) |
| `editorial/hook-references.md` | No | Hooks from creators the user likes: one more source of candidates, next to this skill's catalog | Copy this skill's `assets/hook-references-template.md` to `editorial/hook-references.md` in the workspace; the skill adds rows as the user shares references |
| Research on hooks of the workspace, in `reports/` (`paths.reports`) or where its instructions say | No | One more source of candidates and evidence, about this niche or account | `research-content-topic` saves it there |
| `social/<piece>/piece.md` | No | The piece record, whose header receives the `- Hook:` line of the chosen hook | Created in step 1 of the process; fields in `CONVENTIONS.md` |
| `editorial/series/<series>/series.md` | No | Whether the piece belongs to a series with an intro, which the hook has to leave room for | Written when the series is designed, following `CONVENTIONS.md` |
| `operations/research-policy.md` | No | What has to be verified before a data hook states it; without it, every figure in a hook needs a source the user accepts | Write it following `CONVENTIONS.md`; `examples/crumb-theory/operations/research-policy.md` is a filled-in example |
| The agent's structured question tool | No | Asking the user to choose the hook (`AskUserQuestion` in Claude Code); without one, ask in the chat with every candidate in view | Part of the agent |
| A web reading tool | No | Opening an article, a guide or an account the user shares as a hook reference; without it, ask the user to paste the text | Part of the agent |
| Agents without this conversation (subagents) | No | Reading the hooks blind before the user sees them; without them, step 12 of "Choose the hook" says what to do | Part of the agent |
| `analyze-video` skill | No | Transcribing a reference video the user shares; without it, ask the user for the first line and describe frame 0 from what they say | Install the `analyze-video` skill of the video-assistant plugin |

## Load context

Read the workspace files of the table that exist.

The unit this skill chooses and records is the **template**: one of the 24 hook types of the catalog, in six families, each with a code and a name (for example `C4` X versus Y).

Read the catalog in parts:

1. Always `references/hook-templates.md` (the index: every type, which ones fit each format, the spoken formulas and the ranking) and `references/hook-library.md` (where an angle comes from, visual and sound devices, the gates and the scoring rubric).
2. The files of `references/hooks/` with the families the index points to for this format and these angles. Each card says why the type works, its structure with gaps, when to use it and when not, a spoken and an on-screen example, the first frame, its length, its mistakes, where it works best, its evidence and how it scores.
3. `references/evidence.md`, to justify a decision or settle a doubt about honesty, platform, metrics or worn-out lines.

Then the workspace's own: `editorial/hook-references.md` and its research on hooks, when they exist. All the sources feed the same candidates and none is exclusive: the comparison decides.

If the user shares a video, an account, an article or a guide as a hook reference, add it to `editorial/hook-references.md` before proposing, as that file's instructions say. If the file does not exist, create it from `assets/hook-references-template.md`. References are never saved inside this skill's folder, which is replaced when the skill is reinstalled.

## Understand the piece

Before proposing anything, pin down in one or two lines:

1. **Central idea and payoff.** What the video actually delivers: a result, a data point, a method, a stance. If the material does not make the payoff clear, ask the user or deduce it from the script and state it. A hook without an identified payoff is potential clickbait; in that case the hook changes, the video does not get inflated.
2. **Kind and format:** camera only, to camera, voice-over or visual only; educational, news, tool or product demo, opinion, build in public or humor sketch. Each format has natural templates (table in `references/hook-templates.md`). With camera only, frame 0 has only the person, what they hold and text. When a visual video has no narration, nothing is spoken: its hook is the first frame and the words on it, it has to stop the scroll without sound, and the ranking weighs it as such: a candidate whose image does not tell the idea by itself is out. So the "spoken line" of each candidate is the headline that is read and the "second line" is the text that follows it on that screen. When it is narrated, the spoken line is the sentence that opens the narration, and frame 0 is the first scene. For news, recommend a direct lead naming what changed and what it does. Use line two for what the video explains. Reserve “just” and “now” for recent events. In a carousel the hook is the cover title with its support line, the first frame is the cover image, and what it has to win is the swipe; in a post, it is the first line, before "more", and there is no frame.
3. **Platform and length.** Instagram asks that the first 3 seconds hook and only recommends videos of 3 minutes or less to non-followers; TikTok asks for the proposition in 3 seconds and the hook within 6; YouTube measures whether people "stayed to watch" past the first seconds; LinkedIn asks for 3 seconds and a professional audience. The same hook usually works for all four; change the on-screen text or the register when it does not.
4. **What is true.** Which figure is verified, which experience exists, what proof there is ("Proof" in the plugin's `PROCESS.md`). The hook can only rest on that. Do not invent results, anecdotes, credentials or emotions.
5. **Approach.** Direct or story, from `script.md`, the plan or `script.approach` (`direct` by default); "Direct or narrative" in `references/hook-templates.md` says what each one leaves in the ranking.
6. **Audience.** Take it from the brand's audience file. If there is none, ask who the video is for before writing.

Ask only if the answer materially changes the hook (for example, if it is unknown whether there is a visual result to show). In all other cases, state the assumption and move on.

## Choose the hook

1. **Start from the central idea and its payoff.** Write in one line what the person will have at the end. The hook is the open version of that line, so the idea leads it. A concrete example (one case, task or object) enters the hook only when it is stronger than the idea: it stops more people and does not make the idea look smaller. Otherwise it is proof for the body.
2. **List the piece's angles.** The same topic hooks from different places: the pain the person lives, what they spend or lose, what they can save or gain, what they believe and is not so, a news item or well-known figure, a surprising data point, a comparison, a real case. Every angle attacks the central point head-on: in the hook the person hears the very thing the video explains or answers (in an explainer, the concept and the question about it, such as what it means or how it works). A side fact from the research, however surprising (who invented something, a trademark, a curiosity), circles the point instead of naming it: it goes to the body as a re-hook, unless it is itself the answer the video gives. And every angle has to break the scroll: the person stops out of curiosity, disagreement, laughter, a pain they recognize, a challenge or surprise. A correct, calm description of the topic is not a hook. Note 4 to 6 angles before writing lines, each with the lever that stops the scroll.
3. **Visual first.** For each angle, decide what is seen in frame 0 and what on-screen text sums it up, with devices from the library (object or result on screen, split screen, marked text). As a recommendation, the on-screen text of a hook has 3 to 5 words and stays under 8, so it is read in the first second; this is the length every other mention of the hook's on-screen text refers to. An affirmative headline that reads as a question in capitals is rewritten ("YOU KNOW HOW MANY…" becomes "NOW YOU KNOW HOW MANY…"). The headline of a visual video without voice is the hook line itself: up to 5 words, with a support of up to 7. The spoken line is written afterwards and names the same thing that is seen and read. Never a neutral face with no text or context, never a logo (nor, when there is no camera, a title card or an empty background).
4. **Write at least 20 candidates** with at least 6 different templates, from the cards that fit the piece and its approach and from the workspace's references. Each candidate has its template (code and name), a spoken line, a second line, frame 0 and on-screen text. When the `edit-short-video` skill is installed, read its `references/visual-system/opening-and-closing.md` before writing them: frame 0 and the on-screen text follow its spectacular hook. Read also its `references/visual-system/showpiece-effects.md`: a candidate that an effect fits, as "Effects of the catalog" there says, offers it in its first frame, and the user can choose the hook without it. Copy structures, never the content of the examples: the content comes from the payoff and the verified facts of the piece. Write the idea before any example of it, as step 1 says. Among them there are at least four different reasons to keep watching (for example avoiding a mistake or a loss, saving time, curiosity, learning something to use today, feeling in control or, in a sketch, laughing at something they recognize): the same reason in another template is a rewording, not another option. The first ones that come to mind are the ones any piece on the topic would open with, so the set goes on past them.
5. **Pass the gates, then rank.** A candidate goes on only with a yes in the four gates of `references/hook-library.md` (stake, question, two seconds, promise), each with its answer written next to it; one no, and it is rewritten or it is out. The ones left are scored with the rubric of the same file and ordered with "Ranking" in `references/hook-templates.md`. The gates say whether a hook is good and the score only orders: a correct, clear and true sentence scores high and stops nobody.
6. **Filter with brand judgment.** Well-known formulas are allowed ("Nobody tells you…", "Stop doing…"), except where the brand guide or the kind of piece rules them out. Discard generic execution (a line that could open any video on the topic, or with no contrast), the promise the video does not keep, unverified figures, anecdotes the creator did not live, a test of its own as proof, hype with nothing to show ("this changes everything") and asking for interaction as an opener ("comment X if...").
7. **The best one wins,** even when recent pieces used the same template: the type is never changed only to vary. What does not repeat is the line, its subject and its second line.
8. **Silent test.** The first three seconds without audio: if it is not clear what it is about, on-screen text or an image is missing.
9. **Payoff test and early proof.** Point out where the hook is paid off and which part of that proof appears before second 10 (a figure with its source, a real case, the real thing at work). If the piece belongs to a series with an intro, that proof has to fit in the hook itself, before the intro. In a sketch, decide between dramatic irony (premise visible from the start) and reveal (something hidden until the punchline); in 30 seconds dramatic irony almost always wins.
10. **Leave something open.** The hook leaves a how or a why open, and the video closes it; a statement that already carries its whole answer does not hook. With the direct approach that is all it leaves open: what the video is about and what it gives are already in the line, with no suspense. The second line makes it bigger or personal ("and you probably do it every morning"), never resolves it. If the piece belongs to a series with an intro, the unknown has to stay open during the intro.
11. **Write to be spoken.** As a recommendation, a first line of 3 to 10 words, affirmative rather than a roundabout question, no greeting, no "in this video", no opening filler, no jargon in the first line. Also write the second line, the one that amplifies or turns the hook into a concrete promise. A question only works if the person answers it alone or the answer arrives right away, within a couple of seconds.
12. **Compare them blind, before the user sees any.** The eight best of the ranking, from at least four angles, and any hook the user brought or that is already in use, go to three new readers: agents without this conversation, each one as a different person of the audience, one of them new to the topic when the audience is mixed. Two are enough to drop the weak ones, not to order the good ones.
   - They get only what is seen of each hook (the line, the second line and the first frame in words), under letters and in a different order for each reader. Never the types, the scores, the payoff, which one you prefer or which one came before.
   - Each reader answers, hook by hook, what they think the piece is about, what they want to know after reading it ("nothing" is an answer) and whether they would stay or go on; then they order the ones they would stay for. Ask them not to be polite.
   - Out goes the hook a reader takes for another topic, the one that leaves two readers wanting to know nothing and the one nobody stays for. What a reader understood wins over what you scored: a line or a frame that one of them had to read twice is corrected before the user sees it.
   - The rest are ordered by how many readers would stay, then by how many put them among their first three; on a tie, the ranking decides. The first is the recommended one, and when the second is just as good, say so. If fewer than the ones to show are left, write new ones from what the readers missed and compare them, with new readers, against the ones that won. After the third round, show the ones that passed, even if they are fewer, and say so.

   Without subagents, do it yourself with the list out of sight: the lines alone, in another order, with the same questions, and say that the comparison was not blind. The readers tell weak from strong; they do not measure retention.

## Deliver

**Hooks are always shown in a table, with the type of each one and one recommended,** also when there are two or when another skill shows them. Five, or the number the user asked for, all of them winners of the comparison, in its order and the recommended one first with ★:

```markdown
## Alternatives

| # | Hook | Type | First frame | The question it leaves |
|---|---|---|---|---|
| 1 ★ | **"<spoken line>"** / <second line, when it has one> | <code and name> | <a few words, with the on-screen text in quotes when it is not the line> | <what the person wants to know, in their words> |
```

- **In the chat**, the table; below it, in one or two sentences, why the first one is recommended and what the readers said of it; and the question of which one to use. What a hook still needs (a screenshot, a figure to verify, an effect of the catalog with its `id`), and why a narrative one is there when the approach is direct, goes in one line under the table with its number. Never ask which one to choose without having shown them all in the chat first.
- **In `social/<piece>/hooks.md`**, the same table with two more columns at the end, `On-screen text` and `Score` (`14/16`), preceded by `## Reading of the piece` (payoff, format, platform and length, what is true, angles found, assumptions) and followed by `## Risks and verification`. The recommended one, and the chosen one if it is another, have their own section, `## <number>. <spoken line>`, with `- Delivery:`, `- Paid off:` (where, with the proof before second 10) and `- Why this one:` (what the readers said).

Translate the headings, columns and labels into the user's language, mapped under `fields` in `video-assistant.json`. The review page of `write-short-video-script` (`review-script.html`) reads this file and finds each column by its name, so keep them, with the number and the ★ in the first one and the line in bold. Each new round the user asks for goes above the earlier ones as `## Alternatives, round N: <request>`, numbered on from the previous round so every hook keeps its own number. Without a piece folder, the hooks stay in the chat.

**Record the choice.** When the user chooses, write the hook in one line with this exact format, which other skills and the next run of this one read:

```
- Hook: <code> <template name>: "<spoken line>"
```

For example, `- Hook: C4 X versus Y: "Same batter, same pan. So why is this one flat?"`. This skill writes the line at the top of `hooks.md`, followed by `- Status: chosen <number>` with the hook's number in the table, and, when the piece record exists, in the header of `social/<piece>/piece.md`. When the choice is made inside the plan of `write-short-video-script`, that skill writes the line in the "Hook" section of `script.md` and in `hooks.md`. The code goes in the `Hook` column of `social/index.md` when the piece gets its row.

If the user asks to evaluate an existing hook, answer just as briefly in the chat, with a one-line verdict (works, works with adjustments, change it) and the reason, and show it in the table next to the corrected version, which is the recommended one.

If the user asks to test variants, propose two of the hooks that won, for the same script, with different reasons to keep watching, not only different templates, and suggest Trial Reels (Instagram shows the Reel first to non-followers) as the test, comparing trial against trial and changing a single variable. Read the result with the metrics listed in "Metrics to evaluate a hook" of `references/evidence.md`. If the retention curve drops in the first 3 to 5 seconds the problem is the hook; if it drops later, the problem is in the script.

## Rules

- The hook is written as the creator would say it out loud. A proven template is fine; if the execution sounds like a generic creator, rewrite it with the idea only this piece has.
- Punctuation and style follow the brand's voice guide (`brand-guide/voice-and-humor.md`) when it sets rules for public text.
- Write the line in the creator's own voice, as the voice guide describes it; do not flatten it or force expressions that are not theirs.
- Keep each term in the form the audience says and searches for. A trade term stays out of the first line if part of the audience does not recognize it.
- Separate fact, inference and opinion: a data hook requires a source; a contrarian hook requires the script to support the stance with evidence.
- Do not promise in the hook something the script does not demonstrate or, in a piece that sells, something the buyer cannot check before paying, in a demo or a sample. When in doubt, lower the promise, do not raise the script.
- Humor in the hook only if it does not sacrifice clarity at second 3. In sketches, the hook is the premise in action, not a joke beforehand.
- This skill does not publish, schedule or approve anything. The final hook is approved by the user or, when they asked to go on without them, by whoever decides in their place ("Without the user" in `PROCESS.md`).
