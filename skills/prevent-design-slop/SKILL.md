---
name: prevent-design-slop
description: 'Advise before designing and review after, so images, videos and web pages do not look AI-made or templated ("make it less generic", "remove the AI slop", "does this look AI-made?"). Not for usability, design tokens or article copy.'
license: Apache-2.0
---

# Prevent Design Slop

A design looks machine-made when its decisions do not come from its subject. Models and templates fall back on the same middle ground: the label over every headline, the row of equal cards, the glow behind the title, the 1-2-3 on things that have no order. One of those proves nothing. Several with no reason do.

Banning clichés does not help, because the next cliché takes their place. What helps is bringing in something from outside the template: an object, a place, real material, real data, a brand. So this skill asks one question of every choice: **where does this come from in the subject?**

It works in any project, with or without a brand guide, and with nothing else installed. It only warns: it never edits a design or blocks a delivery, and the user decides what to change.

Write everything the user reads in the user's language.

## Prerequisites

Check these when the skill is invoked. If an optional item is missing, say once what will be skipped and continue. If everything is in place, continue without mentioning this check.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| An agent that can open images | For a review | Looking at the result | Without it, review only what the script and the code show, and say so |
| Python 3.9 or later with Playwright and Chromium | No | `scripts/check_design.py`, the measurable part of a page review | `uv run scripts/check_design.py` installs Playwright by itself; otherwise `pip install playwright`. For the browser, `playwright install chromium`, or pass your own with `--browser PATH` |
| `ffmpeg` | No | Taking frames from a video | Install it from ffmpeg.org or the system package manager |
| `design-exemptions.md` in the project | No | Knowing what the brand does on purpose | Optional. Format and example in `references/exemptions.md` |

## Choose the mode

- Nothing is designed yet, or the direction is still open: **advise**.
- There is something to look at, even a draft: **review**.

Leave to other tools, and only name, what you find about usability, token compliance, layout collisions or long-form writing. Interface labels do belong here when they sound like a slogan or repeat what is already visible.

## Read what the project already decided

1. `design-exemptions.md`, in the root, `docs/`, a brand folder or wherever the project's instructions say. What it allows is not a finding.
2. The brand guide, design system, tokens or style sheet.
3. The last few published pieces or the live site, to see what is a signature and what is a habit.

With no guide, deduce the brand from what exists (logo, colors, type, photos, tone) and state it as an assumption. With nothing at all, let the subject decide and say so.

## Advise

**Ask at most three questions**, and only those the files do not answer:

1. What object, place or material of the subject can hold the piece?
2. What real proof is there: a photo, a screenshot, a figure, a recording?
3. What should people remember after seeing it?

If the user cannot answer now, propose an answer to each, marked as an assumption, and go on.

**Then deliver one page:**

```markdown
## Direction
[One direction, in one or two sentences. Every adjective turned into a number or a fact: not "airy" but "the headline takes 40 % of the frame and there is one other element".]

## Decisions
[3 to 5. Each one: the choice, and what in the subject it comes from.]

## Avoid in this piece
[Only the signals this piece is likely to fall into, each with what goes in its place. Brand exemptions in use.]

## Real content still missing
[Photo, screenshot, figure, quote, and who has it. If it does not exist, remove its slot from the design instead of filling it.]

## Conventions kept (interfaces only)
[What two or three real products share when they solve this same screen. Convention is not slop: be original elsewhere.]
```

If the user has to choose between directions, show two or three **one at a time**: side by side in a grid, people drift to the most central one.

Wait for the user's agreement before designing.

## Review

1. **Look at the result before its explanation.** The best reviewer did not design it: use a new session or another person when you can. If you designed it, say so in the report.
2. **See it as its audience will.**
   - Image: at full size, and at the size of a phone screen.
   - Video: playing, and as frames taken from the middle of each scene (frames at a cut mislead): `ffmpeg -ss <seconds> -i video.mp4 -frames:v 1 frame.png`.
   - Page: on a phone and on a desktop, while it loads and with its fonts missing, not only finished.
3. **Measure what can be measured** (pages and any piece built in HTML):

   ```bash
   uv run scripts/check_design.py <url-or-file.html> --shots <folder> [--exemptions design-exemptions.md]
   ```

   *Defects* are measured and reliable. *Hints* are only counts: open the page and decide. `--help` lists the options, such as `--min-text` for social pieces, `--trust-local-files` for a local page that loads its own fonts and `--stall` to see the page while its data has not arrived.
4. **Go through `references/signals.md`** for that kind of piece. A signal becomes a finding only if it fails all three:
   - the project exempts it;
   - it does a job here: take it away in your mind, and the piece loses something;
   - it comes from the subject.
5. **Write each finding** with its evidence, or leave it out:

   | Field | Content |
   |---|---|
   | Evidence | Screenshot and place, frame and second, or file and line |
   | Kind | **Slop** (looks generic) or **defect** (false, broken, unreadable). Report them apart |
   | Level | **Never** (no excuse), **Reflex** (fine with a stated reason) or **Finish** (detail) |
   | Severity | 1 cosmetic, 2 minor, 3 major, 4 fix before publishing |
   | Fix | What to remove, or what real thing goes in its place |

6. **Give the verdict by accumulation.** Three or more slop findings without a reason: it reads as generic. One or two: note them and move on. Never a score, and never "made with AI": people get that wrong often, and it is not the question.

**What stays, whatever its look:** errors, warnings, prices, legal text, field labels and text for screen readers. Removing a feature, such as a filter, is a proposal the user decides.

**Report** in this order: verdict in one sentence; defects; slop findings by severity; what works and must not be touched; doubts for the user's eye. If nothing is wrong, say so and stop: a review with no findings is a valid result.

## Keep the signals honest

- When the user rejects a finding with a reason that will hold again, propose adding it to `design-exemptions.md`, and write it only after they agree.
- If more than half of a signal's warnings are rejected, that signal is wrong for this project: propose dropping it.
- Clichés expire. `references/signals.md` says how fast each one ages and when the list was last reviewed.

## References

| File | When to read it |
|---|---|
| `references/signals.md` | In a review, and to fill "Avoid in this piece" |
| `references/exemptions.md` | To write or read a project's `design-exemptions.md` |
