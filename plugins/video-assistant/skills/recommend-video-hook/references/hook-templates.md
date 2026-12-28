# Hook templates

A template is a hook mechanism with a code (`A1` to `F3`) and a name. It is the unit the skill chooses and records in the piece (`- Hook: C4 X versus Y: "..."`). This index is always read. The full card of each template (why it works, structure with its spoken formulas, when to use it, example, first frame, mistakes, evidence and score) is in the file of its group: open only the ones the piece needs.

There is no canonical list of hook types: guides name the same mechanisms differently, and this list joins them by mechanism. The examples are invented for several niches (cooking, fitness, home, money, software) and only show the structure: they describe nobody's experience and are not copied into a recommendation. The final line comes from the central idea of the piece and its payoff.

## Combination rule

A hook has four layers: what is seen, what is read, what is said and what sounds. A complete hook stacks **a sensory layer** that stops the scroll (B1, F1, the split screen of C4 or a demonstration, V17; in a story, also A5 and E2) with **a semantic layer** that opens the question (A1, A2, B2, C1, D1…). The on-screen text usually carries the semantics and the video the sensory. Weak hooks have friction between layers. If the piece has a cover or a title, the hook first backs up what it promised and then opens a new question.

## Direct or narrative

Each type is **direct** (it gives the idea, the problem, the gain, the figure or the stance in the line itself) or **narrative** (it opens a scene, follows someone or makes the person wait for something). The column "Approach" of the catalog says which, and the card says when a type or a formula crosses over.

The ranking follows the approach of the piece, `script.approach` in `video-assistant.json`, `direct` when nothing says otherwise ("The approach of the script" in the plugin's `PROCESS.md`):

- **Direct.** The candidates come from the direct types. A narrative one enters only when the user asks for it or when there is a reason for this piece, which its entry says ("Narrative: ..."); it is never the recommended one unless the user asked for a story.
- **Story.** Both kinds compete with the same ranking.

The unknown a direct hook leaves open is the how or the why of something it already named. It never hides what the video is about, nor announces that something is coming.

**General length rule.** A spoken line of 3 to 10 words, said in under 3 seconds; at a normal 150 to 170 words per minute, 3 seconds hold about 8 (arithmetic, not a measurement). The length of the on-screen text is in step 3 of "Choose the hook" in `SKILL.md`. The first frame and the first words are designed for the first second; the whole proposition, for second 3.

## Templates by format

Each row goes from the first template to try to the last, with the narrative ones apart, for the story approach. The order is that of the research consulted: practitioner consensus and mechanism, not measured performance; in build in public, the direct part is an inference.

| Format | Natural templates, in order | Avoid |
|---|---|---|
| Educational talking head | B1 result first, B2 direct promise, C2 common mistake, B3 list, D1 tribe (niche pieces), A1 real question, A6 challenge or quiz, A2 (only a non-obvious insight, paid off before half of the video), C1 contrarian when the idea corrects a belief, C3 warning when the risk is real | A3 secret, F3 trend |
| Tool or product demo | B1 result first (the product in frame 0), B2 narrow promise, C4 a comparison with its source, B4 real data point, D2 the problem it solves | Opening with a logo, title card or the face without context |
| Opinion | C1 contrarian with conviction, C3 warning with real risk, A1 specific question. Narrative: E1 real story | Rhetorical question, empty provocation |
| News | B4 with a direct lead (V2), F3 with a known name (V11), C3 when there is a real risk | Old news, a headline bigger than the fact |
| Build in public | B4 a real figure from the creator's project, B1 the result, D4 what was achieved and how, V9 with what was found. Narrative: E3 Day N, E1 lesson, A5 the work already on screen | Unverifiable figures, drama without a lesson |
| Humor sketch (narrative by nature: only when the user asks for one) | A5 in medias res with a premise headline ("When...", "POV:"), E2 visible reaction, D2 recognition, F2 absurd frame, F1 interruption | Explaining the premise before showing it |
| Visual video (motion graphics, no creator on camera, with voice-over or without voice) | B4 with the number already moving on the first frame, B1 with the finished thing in view from the start, C4 with both options next to each other, A2 when the headline alone opens the question (inference: the research covers no visual videos) | Opening on a logo or a title screen; with no narration, a headline that depends on a sentence nobody says |
| LinkedIn | D1 professional role, D2 pain validation, B3 list. Narrative: E1 professional story | Recycled clips without adaptation, poor audio or image |

## Catalog

| Code | Name | Approach | What stops the scroll | Best with | Card |
|---|---|---|---|---|---|
| A1 | Question the audience already has | Direct | Curiosity about something they live with | Educational, opinion | [A](hooks/a-information-gap.md) |
| A2 | Curiosity gap | Direct | An answer announced and not named | One non-obvious insight | [A](hooks/a-information-gap.md) |
| A3 | Secret or "they don't want you to know" | Direct | What others know and I don't | Real hidden option of a product | [A](hooks/a-information-gap.md) |
| A4 | Ending teaser | Narrative | One concrete moment further on | Real twist or punchline | [A](hooks/a-information-gap.md) |
| A5 | In medias res | Narrative | A scene already moving | Demo, build in public, sketch | [A](hooks/a-information-gap.md) |
| A6 | Challenge or quiz | Direct | The challenge of seeing it | Educational with a visible flaw | [A](hooks/a-information-gap.md) |
| B1 | Result first | Direct | The finished thing, already there | Tutorial, demo, technical | [B](hooks/b-result-and-promise.md) |
| B2 | Direct promise | Direct | A gain with its size and time | Educational, how-to, technical | [B](hooks/b-result-and-promise.md) |
| B3 | List or number | Direct | A gain with an expected length | Tips, technical, LinkedIn | [B](hooks/b-result-and-promise.md) |
| B4 | Surprising data point | Direct | A figure that contradicts a belief | News, measurements, visual video | [B](hooks/b-result-and-promise.md) |
| C1 | Contrarian or unpopular opinion | Direct | Disagreement | Opinion, a belief to correct | [C](hooks/c-contrast-and-tension.md) |
| C2 | Common mistake | Direct | "Am I doing that?" | How-to, reviews, technical | [C](hooks/c-contrast-and-tension.md) |
| C3 | Warning | Direct | A risk of mine | Security, data, money | [C](hooks/c-contrast-and-tension.md) |
| C4 | X versus Y, before and after | Direct | Who wins | Tests, comparisons, demos, technical | [C](hooks/c-contrast-and-tension.md) |
| D1 | Tribe call "If you are X" | Direct | "That's me" | Defined niche, LinkedIn | [D](hooks/d-relevance-and-identity.md) |
| D2 | Pain validation | Direct | Recognized pain or laughter | Known problem, sketch, LinkedIn | [D](hooks/d-relevance-and-identity.md) |
| D3 | Authority or credential | Direct | Trust in the work done | Advice with something at stake | [D](hooks/d-relevance-and-identity.md) |
| D4 | Social proof or achieved result | Direct | A real figure, and how | Build in public, case study | [D](hooks/d-relevance-and-identity.md) |
| E1 | Personal story | Narrative | Identification, and how it ended | Lessons, opinion, LinkedIn | [E](hooks/e-story-and-emotion.md) |
| E2 | Visible reaction | Narrative | A face with a strong emotion | Live clips, real surprise, humor | [E](hooks/e-story-and-emotion.md) |
| E3 | Experiment or Day N | Narrative | The outcome of someone else's test | Build in public, product tests | [E](hooks/e-story-and-emotion.md) |
| F1 | Visual or sound interruption | Direct | Surprise of the senses | Entertainment, physical demo | [F](hooks/f-interruption-and-native-format.md) |
| F2 | Discovery humor or absurd frame | Narrative | Laughter at the obvious | Humor, culture of the niche | [F](hooks/f-interruption-and-native-format.md) |
| F3 | Trend, sound or stitch | Direct | Something already familiar | Replies, news with a known name | [F](hooks/f-interruption-and-native-format.md) |

## Spoken formulas and their template

A formula (`V1` to `V23`) is a sentence structure that executes a template. Its slots, example and failure are in the card of that template. A candidate is recorded with the template's code; the formula's code is added next to it in the list of candidates.

| Formula | Template | Formula | Template |
|---|---|---|---|
| V1 Object or result first | B1 | V13 What nobody tells you | A3 |
| V2 News with a concrete subject | B4 | V14 Regret | E1 |
| V3 Context, "but" and twist | A2 | V15 Story with a twist | E1 |
| V4 Yes-question about the viewer | A1 | V16 Data point with amplifier | B4 |
| V5 Identity filter | D1 | V17 Look at this / demonstration | A5 |
| V6 I explain X in N | B3 | V18 Quick value | B2 |
| V7 Stop doing X / the mistake | C2 | V19 Future | A2 |
| V8 X versus Y | C4 | V20 What if…? | C1 |
| V9 I tested it / experiment | E3 | V21 Two things that should not go together | C1 |
| V10 Let's do the math | B4 | V22 A long span, compressed | C4 |
| V11 Cultural reference | F3 | V23 The scene after the fix | D2 |
| V12 Contrarian / the truth about | C1 | | |

A4, A6, C3, D3, D4, E2, F1 and F2 have no spoken formula: their card gives the structure. Two more openings have no `V` code: the visual "wait" is device P5 and executes A4, and the astonished line ("this is the craziest thing I've seen today") is in E2, with its cautions.

## Ranking

**What the evidence allows.** No platform and no independent study compares hook types in short video. What is known is the mechanism, tested mostly with headlines, plus what practitioners agree on. So a piece's candidates pass the gates and the rubric of `hook-library.md`, the evidence breaks the ties and new readers have the last word.

| Evidence | Templates it supports | Strength and limit |
|---|---|---|
| Negative words raise clicks | C3, C2, C1 | Randomized trials (22,743). News headlines, not video; it costs trust if the risk or the mistake is not real |
| Questions and words about the reader raise clicks | A1, D1 | Experiments. Headlines; questions are also perceived slightly worse |
| Curiosity peaks when people almost know the answer, and a first dose of information feeds it | B1, B4, A2, A6 | Experiment. Trivia questions, small samples |
| Comparison, surprise and personal importance raise attention | C4, B4, D2 | Theory |
| Consensus for how-to, technical content and demos | B1, B2, then B3 and C2 | Convergent practitioner opinion; no performance data |
| Everyday, recognizable premises in comedy | A5, D2 (above F2) | Observational study of 914 TikTok videos from one country |
| Guides and single cases | A3, A4, D3, D4, E1, E2, E3, F1, F3 | Practitioner opinion, cases |

**How to rank:**

1. Leave out what the approach leaves out ("Direct or narrative") and what fails a gate of `hook-library.md`. Score the rest with the rubric and sort them by "Specificity" plus "Contrast or tension", then by the total.
2. On a tie, a hook with the idea goes before one with an example; then the template that comes first in the row of the piece's format.
3. If the tie remains, the one with stronger evidence in the table above; then the one whose payoff can be seen in frame 0.
4. Adjust to the goal. To reach people who do not follow the account, prefer what people send to others: identifiable opinions and surprising results (C1, B4), and with the story approach real moments (E1). To be saved: steps and checklists (B2, B3). Both come from a vendor's review of 200 Reels (CreatorsJet, no link recorded), and matching them to templates is an inference. To speak to a niche: D1, knowing that it reduces reach outside it.
5. For a technical audience, B1, C2, C4 with its trade-off and D2 with recognition humor go before anything that depends on urgency, a superlative or a secret ("Technical audiences" in `evidence.md`).
6. The ranking says which ones the readers compare (step 12 of "Choose the hook" in `SKILL.md`); their order is the one that is shown.

The best hook for the piece wins, whatever type recent pieces used. A type can repeat; a worn-out line cannot.

Evidence labels in the cards, from stronger to weaker: **randomized trials**, **experiment**, **meta-analysis** (as strong as the studies it joins), **survey** and **observational study**, **theory**, **platform statement** (what a platform says about itself), **case** (one video or creator: it shows the structure in use, not that the hook caused the views), **practitioner opinion**, **inference** (deduced from the mechanism or the rubric). "Not in the research" means that none of the sources consulted says it. Lines quoted from videos are translated, so they are not literal quotes.

## Hook mistakes with full consensus

1. Greeting or introducing yourself ("hi guys", "I'm [name] and today...").
2. Announcing instead of showing ("in this video I'm going to...").
3. Context before the hook ("as I was saying", "so last week...").
4. Logo, intro or title card.
5. Opening filler ("so", "okay, so").
6. Long sentence or jargon in the first line.
7. Face without context: no text, no movement, no expression.
8. Generic question ("do you want to save money?").
9. Hook that does not match the content.
10. Promising and not delivering.
11. Cutting a reaction or an action late.
12. Too much information in the hook.
13. Trusting the hook to save weak content.
14. Hook that only works with sound.
15. Asking for interaction as an opener ("comment X if...").

Two more are easy to miss because the line is clear and true: the one that **describes the topic** instead of putting something at stake, and the one that **carries its own answer**. The gates of `hook-library.md` are there for them.

## Worn-out or well-executed formulas

A well-known formula ("nobody tells you this", "stop doing", "POV:") is not forbidden: audiences recognize it and it keeps working when the line says this piece's idea and is true. What sounds worn out is generic execution:

- "Stop scrolling" without a concrete problem behind it.
- "Nobody's talking about this", "why is no one talking about this?"
- "I was today years old when I learned this".
- "99 % don't know this" without data.
- "This changed my life" without showing what; forced enthusiasm; the testimonial with a ring light.
- "Wait for the end" without an ending worth it.
- The vague before and after; the astonished superlative ("the craziest thing"); urgency without a reason ("you need to hear this today").
