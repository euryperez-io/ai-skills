---
name: write-short-video-script
description: 'Write the full spoken script of a short vertical video (Reel, TikTok, Short or LinkedIn video, from 15 seconds to 3 minutes). Before writing, it always asks the user what decides the script, presents a plan (angle, payoff, 10 hook alternatives, beats) and waits for explicit approval. Then delivers `social/YYYY-MM-DD-slug/script.md`: the hook chosen in the plan, the idea or the problem first, what to do or what is gained, proof, payoff, CTA and final cut (a story only when the user asks for one), with beat map, on-screen text, delivery notes and a table and pages to record it. Covers talking head, demo, opinion, build in public, sketch and visual video (nobody on camera, with voice-over or without voice). Use whenever the user asks for a script, "what do I say in this Reel", to turn an idea, an article or a piece of research into a short video, to rewrite a boring script or to structure a sketch. Do not use for long YouTube videos, captions (write-caption) or carousels.'
---

# Write Short Video Script

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is steps 1 and 3 to 6 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

A short script that hooks is not a script with more cuts. It is a script that gets to the point, keeps the hook's promise and leaves the person who arrived scrolling with something they did not have. This skill writes that in the creator's voice, as the brand's voice guide describes it, with humor that shows up because the situation has it and a rhythm that comes from new information, not from the editing.

Write everything the user reads (chat, questions, `script.md`) in the user's language, or in the one the workspace instructions set. The spoken script is written in the language the video will be recorded in.

The structure, lengths and cadences in this skill are recommendations to start from, and its style rules are defaults: the brand guide and the workspace instructions win when they say otherwise, and the account's own retention data corrects any figure here. Budgets counted in words assume a language written with spaces between words (`references/pacing.md`).

## Prerequisites

Check these when the skill is invoked, before doing anything else. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| `recommend-video-hook` skill | No | Producing the 10 hook alternatives the plan shows, among which the user chooses; without it, they are written as "Hook" in "When to invoke other skills" says | Install the `recommend-video-hook` skill of the video-assistant plugin |
| `brand-guide/voice-and-humor.md`, `brand-guide/audiences.md` | No | The creator's voice, humor and spoken register; who the video is for | Write them following `CONVENTIONS.md`; `examples/crumb-theory/` has filled-in examples at the same paths |
| `editorial/pillars.md`, `editorial/<channel>.md` | No | The pillar the idea serves; the channel's length, register and rules | Write them following `CONVENTIONS.md`; `examples/crumb-theory/editorial/` has filled-in examples |
| `operations/research-policy.md`, `operations/review-and-approval.md` | No | What must be verified before stating it; what needs the user's approval | Write them following `CONVENTIONS.md`; `examples/crumb-theory/operations/` has filled-in examples |
| `brand-guide/visual-ideation.md` | No | The method of the visual ideation (step 5 of the process); without it, the ideation follows step 6 of "Write" | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/visual-ideation.md` is a filled-in example |
| `brand-guide/visual-identity.md` | No | Whether the brand has an illustrated character of the creator, their only presence in a visual video | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/visual-identity.md` is a filled-in example |
| `editorial/series/<series>/series.md` | No | The intro and the cover composition the episodes share, when the piece belongs to a series | Write it following `CONVENTIONS.md` |
| `social/index.md` | No | Not repeating recent ideas or structures | Grows as pieces are approved; format in `CONVENTIONS.md` |
| A timed transcript of an earlier video by the creator (`social/<piece>/edit/analysis/final-video/transcript.srt` or `source/recording/transcript.srt`) | No | Budgeting words with the creator's real pace (step 8 of "Design the backbone" says what to do without it) | Produced by a transcription of an earlier video, for example with `analyze-video` |
| `analyze-video` skill | No | Transcribing a recording the user shares before writing on top of it, and the review and recording pages, which take their styles from its `assets/preview-base.css` and are served by its `scripts/serve-choice-page.py`; without it, ask the user for the recording's transcript or a description, and the script is reviewed in the chat and recorded from the "For recording" table | Install the `analyze-video` skill of the video-assistant plugin |
| `python3` and a web browser | No | `scripts/review-script.py` and `scripts/record-script.py`, which build the review and recording pages, and the server that shows them; without it, the script is reviewed in the chat | Included in macOS; elsewhere, the system package manager |
| `research-content-topic` skill | No | Researching technical claims, figures, versions or news before the plan; without it, check them against current sources with the agent's web tools | Install the `research-content-topic` skill of the video-assistant plugin |
| `generate-ai-images` skill | No | AI raster images the beat map needs; without it, the beat map describes the image and marks it as to be obtained | Install the `generate-ai-images` skill of the video-assistant plugin |
| `edit-short-video` skill | No | The visual rules the beat map follows, in the files of its `references/visual-system/` and `references/visual-video/` that step 6 of "Write" names (its `references/map.md` says what each file holds), and building the script's visuals before the recording; without it, use the figures given in this skill and the visuals wait for the edit | Install the `edit-short-video` skill of the video-assistant plugin |
| `write-caption` skill | No | The caption, written from the final video; this skill never proposes one | Install the `write-caption` skill of the video-assistant plugin |
| The agent's structured question tool | No | The questions of the gate, the verifications and the next steps (`AskUserQuestion` in Claude Code); the plan and the script are approved in the chat, below them, never in its dialog. Without one, ask in the chat with the full text in view | Part of the agent |
| A web search or reading tool | No | Checking claims, figures, versions and news against current sources before the plan; without it, mark them as pending and ask the user for the source | Part of the agent |
| `scripts/check-text.py` of `write-caption` | No | The mechanical check of the text (invisible characters, exotic spaces); without it, look for them by hand | Install the `write-caption` skill of the video-assistant plugin |

## Load context

Read the workspace’s reference concepts (`paths.concepts`) before drafting when available.

Read the workspace files of the table that exist, for what each one is used for.

Each step names the files it needs, and each file is read whole; a file already read in this session is not read again while it is still in view.

Read this skill's references according to the piece:

- `references/structures.md`: anatomy of the short script and variants by format (educational, demo, opinion, build in public, sketch, visual video, a piece that sells), the story approach, re-hooks and CTAs.
- `references/pacing.md`: word budget by length, speaking pace, the on-screen text budget of a visual video without voice, visual cadence, what is over-editing and what is dynamism.
- `references/platforms.md`: limits, signals and rules of Instagram, TikTok, YouTube Shorts and LinkedIn, with their verification date. Verify before stating a platform fact in public.

## When to invoke other skills

- **Hook:** the hook is chosen once, inside the plan, among 10 alternatives. When the user has answered the questions of the gate and the payoff is clear, and the `recommend-video-hook` skill is installed, invoke it through the skill tool and follow its flow; reading only its `SKILL.md` does not count as invocation. Without it, write the 10 alternatives yourself: each one is the open version of the payoff and says the central idea head-on (an example takes its place only when it stops more people and does not make the idea look smaller), with a spoken line of 3 to 10 words and its second line, what is seen in frame 0, an on-screen text of 3 to 5 words, the lever that stops the scroll (curiosity, disagreement, laughter, a recognized pain, a challenge, surprise), an unknown the video closes and proof of the payoff before second 10; use at least six different mechanisms (result first, a question the audience already has, the common mistake, before and after or X versus Y, a verified data point with a second line that amplifies it, a demonstration already working) and at least four different reasons to keep watching (avoiding a mistake, saving time, curiosity, something to use today), said in each one, no greeting and nothing the video does not deliver. Score them on clarity in silence, whether only this piece could open that way, open unknown, truth and the creator's voice, and mark the strongest as the recommendation. The hook the user chooses when approving the plan is the first line of the script; it is not chosen again after the approval. If the payoff changes while writing the body, the approved plan no longer holds: go back to the gate with the new payoff.
- **Existing video or audio:** if the user shares a recording (an already shot sketch, a live, a demo), invoke the `analyze-video` skill, when it is installed, to transcribe and understand the shots before writing on top of it; otherwise ask the user for its transcript or a description of what it shows.
- **AI raster image:** if the `generate-ai-images` skill is installed, invoke it; otherwise describe the image in the beat map and mark it as to be obtained. A product, its screen or a result is always shown with its real capture or footage, never with a generated image. For GIFs, memes or reaction shots, write the line it goes with and the reaction it needs, and choose it as `references/visual-system/broll.md` of `edit-short-video` says.
- **Visuals ahead of the recording:** when the user asks for them while the recording waits ("Next steps once approved" in "Deliver") and the `edit-short-video` skill is installed, invoke it through the skill tool; its flow builds the script's visuals before the take exists.
- **Sales argument:** a piece that sells something or is made for a client starts from its argument: whose problem it is, what it costs them, what changes with the offer, the proof and the main objection. When `flow.salesSkill` names a skill, invoke it for that before the plan; without it, write those five lines from what the user says and the research, and show them with the plan. When the user brings comments or messages, tell apart a doubt (the script clears it up), an objection (it is answered with proof) and an intention to buy (what they ask before buying decides the CTA).
- **Caption:** written from the final video (with the `write-caption` skill, when it is installed); the script does not propose it.
- **High-impact review:** before considering a sensitive piece, a strong-opinion piece or one with technical claims ready, review it with `flow.reviewSkill` when it is set. Without it, in this order: truth and risk (unsupported or outdated claims, privacy, safety, attribution), promise, rigor (limits, a demo against the real thing), voice, audience and channel, polish. Say the verdict (ready, needs changes, or blocked until a claim is proved) and the changes by priority.

## Define the piece

1. **One idea and one transformation.** What the person will understand, question or be able to do when they finish. If there are two ideas, there are two videos. The idea answers something this audience asks or lives through, in the words they use: a comment, a message or a need in the brand's audience file. When none of them has it, it is one more question of the gate; it is never made up.
2. **Kind and format.** The kind is **camera only**, **to camera**, **voice-over** or **visual only**, as [the process](../../PROCESS.md#the-kind-of-video) defines them, and it decides whether step 5 applies; the last two are visual videos: nobody is on camera and motion graphics scenes tell it, with a narration or with text and music alone. The format is educational, demo, opinion, build in public or sketch, and it decides the structure (see `references/structures.md`). When several people can present, also who does.
   - **A visual-only version of a video that had someone on camera** takes its angle and its facts, never its shots nor its screens as they were.
3. **Approach.** `script.approach`, `direct` by default, as [the process](../../PROCESS.md#the-approach-of-the-script) defines it: the idea or the concrete problem, then what to do or what is gained, then the action, said to the person who watches. A story is the thread only when the user asks for it or picks it as an alternative.
4. **Platform and target length.** The platform is the one the user names or the workspace's channel guides set; when neither says, write for Instagram and note what changes for the others (`references/platforms.md`). Length by intent, as a starting recommendation: 30 to 60 seconds for an educational idea, 45 to 90 for a demo with screen, 15 to 45 for a sketch or a visual video, 15 seconds to 2 minutes on LinkedIn. Instagram does not recommend videos longer than 3 minutes to non-followers. Every extra 15 seconds must be justified with new information.
5. **What is true.** What the creator tested, which figure is verified, which anecdote exists. Do not invent experiences, results, emotions or tool usage. If the argument needs an experience that is not documented, ask for it or write without it.
6. **Research first** if the video has technical claims, figures, versions, comparisons or news, before proposing the plan. The agent's knowledge is a starting point; whatever might be wrong or might have changed is checked against current sources according to the workspace research policy (or with the `research-content-topic` skill, when it is installed).
7. **The account's data.** If there are retention curves from earlier pieces (Instagram Insights, YouTube Studio), ask for them or consult them: they say at which second this audience leaves, which is worth more than any general rule. Quick reading: drop in the first 3 to 5 seconds, hook problem; drop later, script problem or broken promise.

This stage does not end with stated assumptions: it ends with the user's agreement, at the next gate.

## Agree with the user before writing

Mandatory gate. Do not write the script until the user has approved the plan; the only lines written before that are the payoff and the hook alternatives the plan shows, because the hooks are part of the plan, not of the script. When the user asked to go on without them, whoever decides in their place approves it ("Without the user" in the plugin's `PROCESS.md`). A short brief or a loose idea ("I want to talk about the event") is never enough to skip it.

1. **Ask.** Use the agent's structured question tool (`AskUserQuestion` in Claude Code), several questions in a single call when they are independent, with concrete options and room for a free answer. Ask at least what decides the script:
   - What they want the person to take away at the end (the transformation) and what the creator wants to say in their own words.
   - The kind of video: camera only, to camera with b-roll or graphics, voice-over or visual only, with a recommended one.
   - Who presents, only when the brand guide, the workspace instructions or the user name more than one person who can.
   - What format and register they want (educational, demo, opinion, build in public, sketch; serious, light, mixed).
   - What is true and what material exists: facts, figures, real cases, b-roll, screen.
   - Length and platforms.
   - If the user proposed a hook or a line, whether they want to keep it literally, use it as a starting point or open it to alternatives.
   If the brief already answers any of these, do not repeat it; ask what is missing. If the user rejected an earlier script for the same piece, first ask what did not work (angle, tone, length, structure, facts) before proposing something else.
2. **Propose the plan.** With the answers, present in the chat a short plan, not a script:
   - Central idea and transformation in one line.
   - Format, approach, platform(s), length and word budget.
   - Payoff (the line that closes the content, right before the closing CTA) written word for word.
   - The 10 hook alternatives in the numbered list `recommend-video-hook` delivers, ranked and with the recommended one first; without that skill, the same list with the mechanism in place of the template. If the user asked to keep a hook of their own literally, it takes the place of the weakest, with its score.
   - List of beats, what each one gives the viewer and the example or material it carries.
   - Proposed CTA and planned humor moments.
   - Facts that will be stated and which ones are still to be verified.
   If there are two reasonable angles, present both in that same format and recommend one. With the direct approach the recommended plan is direct; a story goes only as the second one, saying why it would win in this piece.
3. **Ask for explicit approval** in the chat, right below the plan and the 10 hooks, not with the structured question tool, whose dialog would hide what is being approved: whether the user approves the plan, approves it with changes (and which ones) or wants it redone, and which hook, by its number in the list. Iterate the plan as many times as needed. Only with the plan approved do you move on to the backbone and to writing.
4. **Record the agreement** in the "Agreed plan" section of `script.md` (angle, payoff, chosen hook, beats and the user's decisions), so a later review knows what was agreed. The chosen hook is recorded as `recommend-video-hook` defines in "Record the choice": the line `- Hook: <code> <template name>: "<spoken line>"` in the "Hook" section of `script.md` and at the top of `hooks.md`; without that skill, the line carries the mechanism in words in place of the code and template name.

## Design the backbone

Only with the plan approved. Before writing a single spoken line:

1. **Payoff.** The line that closes the content, right before the CTA, and delivers what the hook promised: what the person takes away, word for word as approved in the plan. The script is built backwards from there.
2. **Hook.** The one the user chose in the plan, with its card (the one `recommend-video-hook` produced, or its entry in the list). The hook is the open promise of the payoff.
3. **Promise or preview (about seconds 3 to 8).** One sentence that says what they will get: what to do or what is gained. When the hook's second line already says it, that line is the promise. No "in this video" and no suspense. Early on, as a recommendation before second 10, there has to be proof that the promise is real: a data point, a before and after, a piece of the result, a mini demo. Promising without showing anything until the end reads as clickbait.
4. **Beats.** List the body's beats, each one with what it gives: the cause, what to do, the proof, the limit. The most useful one goes first, after the cause when what to do is not understood without it; a beat that can be removed without losing any of that is removed. A 60-second Reel allows hook, promise, two or three beats with an example, payoff and CTA; no more. One sentence, inside the beat where it comes up, settles the doubt that would make this viewer leave ("this isn't for me", "I don't have that oven"); it replaces a weaker sentence instead of adding length. In a piece that sells, that sentence is the answer to the main objection, not one more. In a story, order them with "The story approach" of `references/structures.md`.
5. **Re-hooks.** Mark one about every 15 to 20 seconds, as a starting recommendation that the account's retention curves correct (`references/structures.md`): a concrete example, a figure, the next step, the limit, a demonstration, a question the viewer has at that point. It is new information, never an announcement that something is coming. Halfway through a video of 45 seconds or more, restate the idea in one line because many people have just arrived.
6. **CTA.** By default one, and it closes the video: right after the payoff, as the last line, in a single short sentence; a brand guide that closes its videos another way (no CTA, a fixed sign-off) wins. Specific, honest and the one action this piece is after (save, send, comment, follow or ask for something): "send it to someone who is about to try this", "save it for when you try it", a question the creator really wants to answer. Do not ask to "comment a word" or "wait for the end": Instagram treats it as engagement bait. The one exception, on Instagram only, is a piece with an approved direct message campaign in `piece.md`: its CTA asks for the keyword and says what the message delivers, which must already exist.
7. **Ending.** By default the payoff, the CTA and a hard cut, with no "and that's it", no goodbye, no outro and no logo, unless the brand guide defines a closing.
8. **Word budget.** Take it from `references/pacing.md`. If there is a timed transcript of an earlier video by the creator (`social/<piece>/edit/analysis/final-video/transcript.srt`, or `source/recording/` in pieces not yet edited), calculate their real pace in words per minute and budget with that figure. If not, aim for the center of the range and deliver an ordered list of cuts in case they speak more slowly; the payoff is never cut.
9. **Several platforms.** A single backbone. If the second platform only changes the hook, the CTA, a few lines or the specs, deliver an "Adjustments for <platform>" block with those differences. If more than a third of the script changes, deliver a full script and map per platform.

## Write

1. **Write to be spoken.** One idea per sentence, verbs, speaking to the person who watches, sentences understood the first time and said in one breath. Written-prose devices sound robotic out loud: no colons or semicolons chaining clauses ("proofing is different: the dough sets the time"); use short sentences, the connectors people talk with (so, and, but, that's why, then) and, when it helps, a question the creator asks themselves. No on-the-fly self-corrections ("well, not always…"): say the exact version from the start. No slogan lines either: the payoff and the key lines are said the way the creator would tell a friend, never as quotable taglines with symmetrical structures ("it doesn't measure time, it measures the dough"); if the last beat already lands the idea, the payoff can be that beat's last sentence. Read aloud: if a sentence needs an odd breath or sounds like a read article, simplify it. Cut presenter lines: the ones that only announce what comes next and the ones that introduce something in a roundabout way ("there's a site, X, where…"); start with the content, with the name inside the sentence. The voice guide wins over these devices, including whether a sentence may open with a question.
2. **No preamble.** No greeting, introduction or context before the hook. The essential context comes in after the promise, in one sentence. A standalone piece has no intro. If the piece belongs to a series or show and the series plan (`editorial/series/<series>/series.md`) defines an intro, all its episodes carry it right after the hook, with the exact text of the plan; if the plan does not define one, there is no intro. That decision is made when designing the series, not in each script.
3. **Concrete before abstract.** Each idea with an example that can be seen: the object, the mistake, the screen, the result, a real case in one sentence. Name the thing before comparing it with anything; an analogy never opens the piece, and it stays only when it explains faster than the thing itself. It comes from what the whole audience lives every day (a kitchen, a phone, a store label, a school exam), never from a hobby that needs prior knowledge (car engines, sports tactics). Showing while you explain retains more than explaining and then showing.
4. **Stance.** The script takes a position and backs it with evidence. Separate fact, inference and opinion when there could be confusion. Add the nuance or limit that avoids a misleading conclusion.
5. **Humor with a purpose.** Apply the voice guide: no minimum or maximum quota; several light beats if they get to the value fast; variety of devices (observation, controlled exaggeration, pause, expression, on-screen text, reaction, callback); one playful moment at a time, not several in a row; a meme or a GIF adds a second layer instead of repeating the line, and the piece is understood without it; a running joke changes each time it comes back; reduced in warnings and precision explanations. If, after removing the jokes, any creator in the niche could sign the script, the voice is not there.
6. **Visuals.** To camera, the visuals happen around the creator, with visual-only moments when they add something: the beat map says where each one appears relative to them. With camera only there are none: the "Visual" column holds the framing and its changes. Do not mark looks or gestures unless asked. In a visual video nobody is on camera and the visuals are the piece: each beat is a scene with one lead visual that acts, a single idea on each screen, and it carries the whole message when nobody speaks, or only what is not spoken when there is a narration. If `brand-guide/visual-identity.md` defines an illustrated character of the creator, that character is their only presence in it, usually at the close with the CTA.
   - **Visual ideation** (step 5 of the process). With camera only it is skipped without asking. In the other kinds, offer it in one line when the script is approved, saying what it would add to this piece; if the user skips it, fill the "Visual" column with the brand's usual system. In visual only, recommend not skipping it, with the reason the process gives; it follows `references/visual-video/ideation.md` of `edit-short-video`, which ends with the user choosing among three directions composed as real frames.
   - **How it is done:** with `brand-guide/visual-ideation.md` when the workspace has it, also inside a series. Explore 6 to 8 directions from different categories, each one from a central image that is understood without sound or text, with depth, light and a camera that leads from one idea to the next ("The level" in that `ideation.md`), look for a visual world that unifies the video and makes use of what is already in the script (in a news piece, recommend telling the news directly instead), show them all in the chat, with the images themselves when they have them and not only their path, and record the chosen one in the beat map. A series shares its intro, its cover composition and the brand identity, never a visual kit: what was built for an earlier episode comes back only when this video's ideation picks it. Each visual concept or metaphor appears once, where it explains best, unless it evolves with the piece.
   - **Main color:** when the brand guide admits several, it is chosen for each piece: ask with a recommended one and the reason, unless the user already said it.
   - When `edit-short-video` is installed, read before filling the beat map, from its `references/visual-system/`: `principle.md`, `layouts.md`, `zones.md`, `broll.md`, `on-screen-text.md`, `subtitles.md`, `showpiece-effects.md`, `punch-ins-and-sounds.md`, `sound.md`, `opening-and-closing.md` and `formats.md`; `split-view.md` when the piece uses split view and `generated-scenes.md` when a beat shows a screen, chat, document or data built instead of recorded. In a visual video, also its `references/visual-video/format.md` and `scenes.md`, with `with-voice-over.md` or `without-voice.md`, whichever the variant is.
7. **Dynamic but not too much.** The rhythm comes from the density of new information. As a recommendation (`references/pacing.md`), mark a visual change with a purpose every 5 to 10 seconds (example on screen, term pinned in text, change of framing when the beat changes, demo), and hold the shot when the explanation demands precision. No cutting for the sake of cutting, constant zooms, sound effects or flashes. Rhythm in waves: fast hook, development that breathes, fast peak and a close that ends on a hard cut.
8. **The creator's spoken register.** Write in the creator's own voice, as the voice guide describes it. Keep each term in the form the audience says and searches for, and explain it in half a sentence if it could exclude part of the audience. Paraphrase the source naturally, avoiding literal translations. Name the exact version instead of saying “the latest” or “the new model”.
9. **Leave room.** Hook and payoff written word for word because they are the seconds that decide; the body in sentences the creator can say their own way. Do not choreograph every second unless asked.

## Review before delivering

- **Promise:** the hook promises exactly what the payoff delivers. Point out the beat where it is kept and the proof that appears before second 10.
- **Silence:** the first three seconds are understood without audio thanks to the first frame and the on-screen text.
- **Approach:** with `direct`, these are failures and are rewritten: an invented or imagined scene, a character, an opening metaphor, suspense about what the video says, a real case that takes more than a sentence, a closing line that sounds good and says nothing. The first sentences name the idea or the problem, and the viewer knows what to do before the end. With `story`, "but" or "therefore" fits between every two beats, and every person and event in it is real or presented as fiction.
- **Every beat gives something:** remove each one in turn; if nothing is lost, it stays out.
- **Budget:** words within the range of the target length; when the piece is a visual video with no voice, on-screen text within the reading budget of `references/pacing.md` and, when `edit-short-video` is installed, the timing by reading of its `references/visual-video/without-voice.md` and the reading speed of its `references/visual-system/subtitles.md`, both read for this check.
- **Ending:** the payoff comes first and the close the piece uses follows it (by default one CTA in one sentence); there is no goodbye.
- **Truth:** no invented anecdote, figure, emotion or tool usage; claims with a source or marked as pending.
- **Verification with the user:** every pending item only the user can resolve (confirming a figure or a fact, choosing between two wordings, providing a concrete case, authorizing a mention) is asked with the structured question tool as soon as the script is written, with concrete options and the option of a free answer. Do not deliver a list of pending items expecting the user to read and answer it on their own. The answers are applied to `script.md` before considering it delivered.
- **Voice:** newspaper test (without jokes it still sounds like the creator), humor distributed, no guru, no hype, no "this changes everything".
- **Mechanics:** the punctuation and style rules of the brand's voice guide, and no invisible characters or exotic spaces (with `write-caption` installed, `python3 <skills>/write-caption/scripts/check-text.py script.md`); emojis only in on-screen text or caption and only if they reinforce a line that already works.
- **Platform:** length within what is recommended; on-screen text inside the safe zone given in `references/platforms.md`; the creator's own material, or added value if reacting to someone else's.
- **Four looks, in writing:** always, before anyone sees the script. Note first which techniques it uses and where, by the names they have in "Sales argument", "Design the backbone", "Write", `references/structures.md` and, for the hook, "Choose the hook" of `recommend-video-hook`. Then read it once as each of these people: someone in a hurry, someone who doubts it, someone new to the topic, and someone who only catches the beginning and the end. In a piece that sells: a skeptical buyer, whoever decides and has no time, whoever will use it every day, and one look at the offer and its CTA alone. Each look answers two things, what would make that person leave and what they would change, with no characters, grades or scores. Apply only what makes the text better without making it longer. The techniques and what was corrected go, briefly, in "Effectiveness review" of `script.md`, which is kept up to date when the script changes; without it, the script is not delivered. In a piece that does not sell, the review checks that it hooks and convinces, and never forces a sale. When it sells, ask also whether what the buyer uses today (a spreadsheet, a notebook) already solves this: if it does, the real argument is missing, so tell the user and go back to the sales argument before showing the script.
- **Critic:** when the workspace configures a script critic (`flow.scriptCritic` in `video-assistant.json`, which says who it is and how to reach it), the script goes to it after this review and before the user sees it. Always in a new session, which has not seen this conversation, with the script, the agreed plan, the sources, the voice guide and the approach, whose failures (the "Approach" check above) the critic marks too, and with the four looks above, which it takes as well. Apply each point or discard it, and write both in "Critique" of `script.md`: the point, applied or discarded, and why. Without a critic, this step does not exist.

## Deliver

The deliverable is always a Markdown file, never just text in the chat. The piece folder is created in step 1 of the process, inside `social/`:

```
social/YYYY-MM-DD-slug/
  piece.md       the record, with the progress of the process
  script.md
  hooks.md
  source/
    recording/   the creator's on-camera takes, or their voice-over recording (and the transcript when it exists)
    broll/       everything else: support clips and photos
```

- The date is the day the script is started; the slug is short, describes the piece and not the channel (see `CONVENTIONS.md`). If the user already has a folder for the piece, use it.
- When creating the piece folder, also create `source/` with its two empty subfolders, `recording/` and `broll/`, at the same moment, so the user can drop the take in one and the support clips and photos in the other as soon as they record. The other subfolders (`edit/`, `export/`, `cover-src/`) are created when they are used.
- One script per folder. A new version of the same script overwrites `script.md`; a different idea is another folder.
- One script at a time. When several are asked for (a series, a batch), each one is planned, written, reviewed, critiqued when the workspace has a critic, and delivered before the next one starts; never several in parallel.
- `hooks.md` holds the 10 hook alternatives the plan showed, in the format of the "Deliver" section of `recommend-video-hook` (without that skill, the same one with the mechanism in place of the template), headed by the `- Hook:` line of the chosen one.
- `script.md` contains the full deliverable with the template below, headed by a working title and a status line (`draft`, `reviewed` or `approved for recording`).
- In the chat, answer with the file path, the chosen hook and the word count, and show the script in the unified format: for each beat, with its time, **Say** (exact text), **On screen** (visual around the creator) and **Sound**. In a visual video each beat is a scene and carries **Voice-over** (word for word, when the piece is narrated), **On-screen text** (exact text), **On screen** (the lead visual and what it does) and **Sound**. While the visuals or sound of a beat are not defined, that line says "to be defined". It is also the format of the "Unified script" section of `script.md`. Right below the script, show its "Effectiveness review" and ask in the chat whether the user approves it as is, has comments, or wants to review it beat by beat. After each change, reread the beats on both sides and repair broken transitions or references. With comments, apply them and show the full updated script again (not only the changed lines) with its word count and length. Beat by beat, go in order and show only the beat being refined, complete in that format, until the user approves it and moves on to the next; the full script goes when they ask for it or when the last beat is approved. Verifications that depend on the user are done with the structured question tool in that same turn, never as a list for them to read later.
- **Script for recording.** Recording clip by clip is one method the user may choose: the creator records the script idea by idea and repeats each one several times so the best take can be picked later (`analyze-video`, when installed, supports it as sentence-by-sentence recording). A clip is a row of the table, not a file: the camera's files keep whatever names and numbering it gives them, one file can hold several clips and one clip can be spread over several files, because the takes are matched to the table by what is said. Someone who records the whole script in one take, or in sections, does not need this table. It is what step 6 delivers, in the chat and in the "For recording" section of `script.md`:
  - With several people, the "Concept" section carries a **Presenter** line with who speaks, the "Spoken script" and the "Unified script" put the name before every line, and the table adds a **Presenter** column with one person per clip. Both pages show the name.
  - A table with **Clip** (two digits, in order), **Part** (Hook, Intro, B1, B2…, Payoff, CTA), **Sentence** (exact text of the script, without changing words) and **How to say it** (intonation and delivery in a few words), with the intonation marked as **open** (the sentence continues in the next clip and the voice does not close) or **closes** (full stop).
  - Each clip groups the sentences of one idea: one to three short sentences, about 12 to 25 words, that can be said in one go. Cut where the idea changes, never at every comma. The series intro, when there is one, goes in a single clip, because an intro animated to the voice takes its timings from one continuous take. If a clip is still long, suggest below the table how to split it.
  - The pauses the edit asks for (the silence for a sound effect), any closing gesture and the reactions after a sentence, with their length ("a second and a half looking at the camera"), go in "How to say it" of their clip, so the edit keeps them.
  - Above the table, remind the creator of one second of silence looking at the camera before and after each repetition: that way the takes are separated by their silences and the cut does not show the face changing. Also remind them to look into the lens itself (or the center of a flip screen right next to it), never at a corner of the screen such as the recording counter: a few centimeters off is enough for the pupils to read as looking away. And the same framing, posture and volume in every clip, because they will be cut one next to the other: if one goes wrong, they repeat only that clip, from the same position. Never ask them to name, number or sort the files: they record as the camera does.
- **Review and recording pages.** When `analyze-video` is installed next to this skill, two pages help with the review and the take. The process says how to announce them: the review page in step 4, the recording page in step 6. In visual only there is no recording page: build the review one alone, without `--record-link`. Build them when the script is delivered, and again after every change to `script.md` or `hooks.md`: `python3 scripts/review-script.py social/<piece> --record-link record-script.html` and `python3 scripts/record-script.py social/<piece>` write `review-script.html`, `record-script.html` and `script-state.json` in `social/<piece>/edit/script/`. One server shows both: `python3 <skills>/analyze-video/scripts/serve-choice-page.py social/<piece>/edit/script 8769 script-state.json review-script.html` (another port if 8769 is taken), opened at `http://localhost:8769/`. When the user opens them from another device, the server has to listen where that device reaches it (`CHOICE_PAGE_HOST`, on a private network the user trusts) and stay alive while they use it: if the agent's environment ends background processes with each command, run it with whatever that environment provides for long-running services.
  - `review-script.html` shows the chosen hook as it is in `script.md`, every alternative of `hooks.md` by round (as written or by score), and the whole script (unified, voice only, for recording, concept) with the hook the user is looking at. Each pick is saved as `chosen` in the `hook` row of `script-state.json` (`favorite` is the hook of the script), and the page says "Saved" only once it is on disk; opened as a file, "Copy choice" copies it for the chat.
  - When `chosen` differs from `favorite`, write that hook into `script.md` (Hook, Spoken script, For recording and Unified script, rereading the beat after it so it still follows) and into the `- Status:` and `- Hook:` lines of `hooks.md`, and build the pages again. Until then `record-script.html` already shows the new hook in its clip and says it is not in the script yet.
  - `record-script.html` shows one clip of "For recording" at a time near the top of the screen (the paragraphs of "Spoken script" while there is no table; it also takes `edit/takes/sentences.json` of `analyze-video`), with its intonation, how to say it and the next sentence. It moves with the buttons, a swipe, the arrows, space or a presentation clicker (PageDown, PageUp), marks the clips already recorded (G) in that browser, and has the list (L), the text size (A−, A+), a mirror (M), the notes (N) and full screen (F). It keeps the screen on only over HTTPS or on localhost.
  - The pages are in English; for another language, write the texts in `labels.json` next to them (its keys and their English texts are in `LABELS` of `scripts/script_pages.py`; a key left out keeps its English text) and build them again. Map the template headings, field labels and cue words under `fields` in `video-assistant.json`.
- **A visual video.** With no narration, nobody records anything: the "Screens" section of `script.md` takes its place, one row per scene with its exact text and its lead visual, and it is what the edit builds from. With voice-over (read "Recording" in `edit-short-video/references/visual-video/with-voice-over.md` when that skill is installed), the "Spoken script" section is the text to read, recorded audio only, close to the microphone in a quiet room, and saved in `source/recording/`: in one go, leaving one second of silence before and after each sentence repeated when it goes wrong. There are no takes to choose: the edit cuts the best reading of each sentence and the user approves it in the proposal.
- **Next steps once approved.** Follow the process: with the script approved, step 5 as the kind sets it (camera only skips it) and then step 6, which in visual only does not apply. Deliver the script for recording and its page without asking whether they want them, and, unless the piece is camera only, say in the same message that, while the recording waits, `edit-short-video` can already build the illustrations, diagrams and animations, so the edit only has to fit them to the real take.
- The "Pending verification" section of the file records what was verified, with which source, and what the user answered to each question. Only what neither of you can resolve yet remains pending (for example, a figure that does not exist yet), with who will resolve it and when.
- `piece.md` links `script.md` on its `Source` line and carries the `- Hook:` line in its header. The row of `social/index.md` is added when the script is approved.

The `script.md` template (translate the headings into the user's language):

```markdown
# <Working title>

- Status: draft | reviewed | approved for recording
- Date: YYYY-MM-DD

## Agreed plan
<angle, payoff, chosen hook, beats and decisions the user approved before writing, with the approval date>

## Concept
- Format, platform(s) and target length (budget: N words)
- Approach: direct | story
- Audience, what they ask or live through (and where it comes from) and transformation
- Kind: camera only | to camera | voice-over | visual only
- Presenter: <only when several people can present>
- Payoff (closes the content, right before the closing CTA)

## Hook
<the line `- Hook: <code> <template name>: "<spoken line>"`, then the chosen hook complete with its card, one `- Label: value` line each: second line, first frame, on-screen text, delivery, where it is paid off and its risks in one line; the 10 alternatives stay in `hooks.md`>

## Effectiveness review
- Aim: sells | hooks and convinces
- <technique> · <sentence or screen>: <what it does there, in a few words; one line per technique>
- Corrected: <what changed and which look asked for it, one line each, or "nothing">

## Critique
<only with `flow.scriptCritic`: each point, applied or discarded, and why>

## Spoken script
<full text for camera, with discreet beat marks in brackets, for example [B2], and no editing instructions inside the text; in a visual video, the voice-over text, and without voice this section is left out>

## For recording
<only when the user records clip by clip: table Clip | Part | Sentence | How to say it, one idea per clip, with open or closes intonation; see "Script for recording" above. Left out in a visual video without narration>

## Screens
<only in a visual video: table Scene | Beat | On-screen text (exact) | Lead visual and what it does | How it arrives (from behind or from the side) | Sound. Without voice, also the words of each text and the seconds the screen needs, from `references/pacing.md` and, when `edit-short-video` is installed, the timing by reading of its `references/visual-video/without-voice.md` and the screen text limits of its `references/visual-video/scenes.md`, both read before writing this table>

## Unified script
<headed by the chosen visual world and the recording notes, then the full script by beat: a `**<Beat> (<time>)**` line and below it `- Say:` (exact text, with the name first when several people speak), `- On screen:` (visual around the creator) and `- Sound:`; in a visual video, `- Voice-over:` (if any), `- On-screen text:`, `- On screen:` and `- Sound:`; "to be defined" while undecided>

## Beat map
| Approx. time | Beat and function | What is said | Visual | On-screen text |
|---|---|---|---|---|
| 0-3 s | Hook (template) | summary of the line | ... | ... |
| 3-8 s | Promise | ... | ... | ... |
| ... | B1 / Re-hook / Payoff / CTA | ... | ... | ... |

The "On-screen text" column only carries what the voice does not say (a figure to pin in the hook, a credential, a date, a data point, a visual joke); burned-in subtitles already cover what is spoken, so most beats leave it empty. Exception: the key phrases highlighted with animated typography, one every 20 to 25 seconds (two or three in a one-minute Reel: the hook, the central idea and, if it deserves it, the payoff), marked in that column as "Key phrase". When `edit-short-video` is installed, read its `references/visual-system/on-screen-text.md` and `references/visual-system/subtitles.md` before filling this column: the texts follow the first, and their limits and reading speed (in characters, for a language written without spaces) the second. When a visual video has no narration, every word of the piece goes in that column.

## Adjustments for <other platform> (only if applicable)

## Delivery and editing
- Pauses, expressions, framing changes with a purpose, humor moments that depend on delivery
- Assets approved or to find (GIF, meme, screenshot, diagram)

## Pending verification
- Verified: claim, source and date
- Confirmed by the user: question asked, answer and date
- Truly pending: what is missing, who resolves it and when
```

Total words of the spoken script at the end of the script block; for a visual video with no narration, the total of its on-screen text instead. Do not mark the script as ready to record until the technical and editorial review and the user's review are complete. This skill does not publish or schedule anything.
