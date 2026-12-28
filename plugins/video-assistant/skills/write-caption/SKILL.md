---
name: write-caption
description: 'Write the caption of a social piece (Instagram Reel, carousel or post) and its version for TikTok, YouTube Shorts (title and description) and LinkedIn video, with rules based on what the platforms and the data say works: a first line that hooks and carries the words someone would search for, no summarizing the video, a single real CTA and at most 5 hashtags (0 to 3 on LinkedIn). Use whenever the user asks for a caption, a description, copy or the text to publish a piece from `social/`, to improve one, shorten it or adapt it to another network, even if they do not say "caption". Does not write the text of carousel slides or LinkedIn posts without video.'
---

# Write Caption

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is step 14 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

The caption does not make a video go viral: on every platform the feed moves on what the viewer does (watch time, sends, likes). The caption has three jobs: that the first line gives a reason to stay, save or send; that the platforms know what the piece is about, because their search engines (and Google, on Instagram) read the text; and to not get in the way. Before "more" only one or two lines are visible, so that line is the caption. The rest is optional and almost always unnecessary.

Write the captions in the language of the piece, and everything the user reads (chat, questions) in the user's language or in the one the workspace instructions set.

The writing rules below are defaults; the brand guide and the workspace instructions win when they say otherwise. The platform limits (hashtags, characters) are not defaults: they come from `references/platforms.md`.

## Prerequisites

Check these when the skill is invoked, before doing anything else. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The piece's content in `social/<piece>/`: the transcript of the final video (`edit/analysis/final-video/`) or its export (`export/`), otherwise `script.md`; for a carousel or post, the piece's slides, wherever the workspace keeps them | Yes | Writing from what the piece really says | Produced by the earlier stages (the script, the edit and a transcription of the export) with the folder layout of `CONVENTIONS.md`; or share the video or its text in the chat |
| `social/<piece>/piece.md` | No | The cover headline, the spoken hook (its `- Hook:` line) and the music license to respect, and the place where the approved captions are saved | If it does not exist, create it at approval (step 9) with the header and fields `CONVENTIONS.md` describes |
| `brand-guide/voice-and-humor.md`, `brand-guide/writing-style-playbook.md` | No | Writing the caption in the creator's voice and with their writing rules | Write them following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/voice-and-humor.md` is a filled-in example |
| `brand-guide/audiences.md` | No | What the audience asks or lives through (step 1 of "Flow"); without it, the script or the slides say it | Write it following `CONVENTIONS.md`; `examples/crumb-theory/brand-guide/audiences.md` is a filled-in example |
| Web search and page reading in the agent | No | Checking a platform limit again when the verification date of `references/platforms.md` is more than `platformLimitsDays` days old (90 by default); without them, state the limits with that date | Enable the agent's web search and fetch tools |
| `analyze-video` skill | No | Transcribing the export when the final video has no transcript; without it, the caption is written from the script and the user is told it may differ from the video | Install the `analyze-video` skill of the video-assistant plugin |

## Load context

- `references/platforms.md`: what each network shows, reads and penalizes, with sources and verification date.
- The creator's voice and writing guides and the audience file, when the workspace has them.
- The piece: the transcript of the final video (if it does not exist and the `analyze-video` skill is installed, invoke it on the export; otherwise write from the script and tell the user it may differ from the video), the script and the record. Write from what the video really says, not from the script, because it changes during recording. In a visual video without voice, what the video says is its on-screen text: read it from the edit's source files in `edit/` or from frames of the export.
- The cover headline and the spoken hook, so as not to repeat them word for word.

Before presenting the final copy, invoke the skill `flow.reviewSkill` names, on every caption; without it, apply the review guide to sensitive claims.

## Flow

1. **Understand the piece.** In one sentence: what it is about, what its audience asks or lives through that it answers (from the script or slides, the audience file or real comments; ask only when the piece itself does not show it, and never make it up), what the hook promises, what the viewer gets and what the video does not say (a source, a link, a nuance).
2. **Search words.** One to three terms someone would type to find this topic ("sourdough starter", "why is my bread dense", "no-knead bread"). Keep each term in the form the audience searches for: the everyday word or the trade term, in the language and spelling they type it. A term that is itself the answer the hook or the cover keeps hidden (the names of the steps when the cover blurs them) goes neither in the caption nor in the hashtags: use the broader term the piece is found by instead.
3. **First line.** The hook: a sentence that names the problem, the idea, the gain or the data point, and that contains at least one search word said naturally. It fits in the one or two lines shown before "more": as a working target, one sentence of at most about 125 characters (a figure reported by blogs, not published by any platform; see `references/platforms.md`), checked in a screenshot on the phone when precision matters. With the direct approach, the default ("The approach of the script" in the plugin's `PROCESS.md`), it says what the video is about and what it gives, and leaves for the video the how or the why: no scene, no suspense, no line that only sounds good. It never promises something the video does not deliver or, when it sells, something the buyer cannot check before paying, nor gives away the ending of a joke. When the user asks for alternatives, bring many first lines with different levers (a symptom they have lived, a figure, a mistake, a stance, a challenge) in the chat, each with its CTA.
4. **Body, only if it adds something.** At most one or two lines with what the video does not say (context, source, the link to what is mentioned). Never a summary or a transcript of the video: if removing the body takes nothing away from someone who already watched the video, it is removed.
5. **One real CTA**, the same action the piece closes with or, when it closes with none, the one that fits it best: a question the creator wants to read and answer, save or send when the piece is really useful, follow when more of the same is coming, or the request of a piece that sells. Never "comment X to get it", nor asking for likes. The exception, on Instagram only, is a piece whose `piece.md` has an approved direct message campaign: the CTA asks for its keyword and says what the message delivers, which must already exist.
6. **Hashtags.** From 3 to 5 in total, at the end of the caption, each one specific to the topic, never generic or unrelated and never one that gives away what the video hides. If the piece belongs to a series, the series tag is one of the 5. LinkedIn has its own limit: 0 to 3.
7. **Versions per channel**, with the rules in `references/platforms.md`:
   - **Instagram** (Reel, carousel or post): the base caption. In a carousel, the slide text already tells the idea; the caption still stays short.
   - **TikTok:** the same caption, checking that the search words are in the first line.
   - **YouTube Shorts:** a **title** of up to 100 characters with the search word (it is what is seen and what weighs in search) and the caption as the description.
   - **LinkedIn (video):** a text that describes what the video shows, whose only CTA is a genuine question at the end, and no "comment X".
8. **Review.** Spelling and punctuation of the caption's language, with the punctuation rules of the brand's voice guide; no invisible character or exotic space (`python3 scripts/check-text.py <file>`, with `--dashes` when the voice guide rules dashes out); every data point verified in the piece's research; nothing invented (experiences, figures, quotes); the first line is understood on its own; hashtags within the limit of step 6.
9. **Approve and save.** With a review guide that asks for the piece whole ("Show it and keep it" in the process), the caption is shown with the images or the video, the date and the AI label, never on its own afterwards. Paste in the chat the full, exact text of each version before asking for approval with the agent's structured question tool (`AskUserQuestion` in Claude Code); if they are long texts or many versions, write them in the chat and ask there. With the approval, save it in each channel's section of the piece record `piece.md` (`Caption:` in a code block; on YouTube, also `- Title:`) with its status. If this skill creates the record, it copies the `- Hook:` line into its header from the piece's `hooks.md` or the "Hook" section of `script.md`, and adds the piece's row to `social/index.md` with the hook's template code in the `Hook` column. If a sound or the music is CC BY, the credit goes at the end, after the hashtags, in the single line the `## Audio` section of `piece.md` records (`find-video-audio` writes it when it is installed), never one line per file. Without that line, write one with what the license asks for (the author, the license and its version, and whether the file was modified; CC BY 3.0 also asks for the title), in the caption's language. A version with no caption changes the track for one that needs no credit.
10. **Alternative text.** For a photo or a carousel, write it without asking, one line per image: what is seen and the text it carries, in the language of the caption, without "image of". It goes in `piece.md`, in a list under `- Alt text:` in the channel's section, in the order of the images: `schedule-social-piece` sends each line with its image, and whoever publishes another way pastes it.

One main version per channel. Propose alternatives only when they really change the hook, and show them in full.

## Rules

- The caption is written in the creator's own voice, as the voice guide describes it, with humor when it comes out naturally.
- No long caption unrelated to the content.
- Emojis reinforce a line that already works without them; they do not replace words.
- Mentions (@) only of accounts that appear in or collaborate on the piece.
- This skill does not publish or schedule anything: that is step 15 of the process, always with explicit approval.
