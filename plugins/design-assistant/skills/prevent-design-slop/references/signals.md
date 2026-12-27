# Signals

Last reviewed: 2026-12-27. Review it every three months and delete the signals that no longer tell anything apart.

Each signal is a place to look, not a verdict. "It is fine when" comes first: check it before writing a finding.

- **Level.** *Never*: no excuse. *Reflex*: fine with a stated reason. *Finish*: a detail.
- **Evidence.** *Study*: measured with people or a sample. *Agreement*: three or more independent guides name it (guides copy each other, so this is weaker than it sounds). *Opinion*: one or two.
- **Ages.** How fast it stops being a signal: *fast*, *medium* or *no*.
- **Id.** The name used in `design-exemptions.md` and in the script's output.

## Images

Photos, illustrations, covers, posters, carousels and social posts.

| Id | Signal | Usual cause | It is fine when | Instead | Level | Evidence | Ages |
|---|---|---|---|---|---|---|---|
| `impossible-object` | Objects nobody could use: handles, buttons, cables or tools that lead nowhere | The model copies the shape, not the function | The impossibility is the idea | Describe what the object is for and how it is held; check it at full size | Never | Study [1] | slowly |
| `anatomy` | Hands, teeth or bodies that do not work | The same, on people | Never | Reframe, regenerate or use a real photo | Never | Study [1] | fast |
| `plastic-finish` | Airbrushed skin, HDR, render gloss, stock-photo pose | Polish is what training images share | The brand's style is a render | Ask for a candid photo: skin texture, worn materials, natural light and color | Reflex | Study [1] | medium |
| `any-topic-scene` | A scene that would suit any subject: orbs, particles, waves, glowing networks | The prompt names a mood, not a thing | It is the brand's background and the subject is in front of it | An object, place or material of the subject | Reflex | Agreement | no |
| `eyebrow` | A small label over every headline that adds nothing | Inherited from web templates | It adds a fact: format, series, date | Delete it | Reflex | Agreement | medium |
| `false-sequence` | 1, 2, 3 on things that have no order | It fills a gap and looks like structure | Changing the order would break the meaning | The thing's own mark: its logo, icon or name | Reflex | Agreement | medium |
| `no-hierarchy` | Everything full, no empty space, tiny text | Nobody chose what to leave out | Reference material meant to be studied | One idea per image; split or cut | Reflex | Opinion | no |
| `ornament` | Brush strokes, dashes, sparkles and stickers with no job | Decoration fills space | It points, separates or means something | Delete it | Finish | Opinion | fast |
| `mixed-styles` | Type that does not match, mixed illustration styles, broken letters up close | Parts generated apart | A deliberate collage | One family of each; set text as real type, never generated | Finish | Opinion | fast |
| `color-cast` | A yellow or warm tint over the whole image | A defect of particular models | The scene's light explains it | Compare with the original or correct the white balance | Finish | Opinion | almost gone |

## Video

There are almost no studies on motion graphics: this is mostly practice.

| Id | Signal | Usual cause | It is fine when | Instead | Level | Evidence | Ages |
|---|---|---|---|---|---|---|---|
| `same-entrance` | Everything fades in and rises with the same curve and length | One recipe copied in every example | One element per scene uses it | The lead element gets an entrance that says something; the rest is already there or enters plainly | Reflex | Agreement | no |
| `narrated-slides` | Each scene is a layout: text rises, holds, fades | Animated slide by slide, with no thread | A lesson that is really a deck | One object that crosses the scenes, or a change of camera with a cause | Reflex | Opinion | no |
| `dark-void` | A black or navy void with small things floating | The safe background when nobody decides | The scene is dark for a reason in the story | A real place, a screen, a table: somewhere | Reflex | Agreement | medium |
| `glow` | Glows, orbs, particles and grids that fill the void | They hide that the scene is empty | It marks an event: an impact, something turning on | Remove it and see whether the scene still stands | Reflex | Agreement | medium |
| `idle-motion` | Things that breathe or float, a slow zoom on every image | Cheap movement so nothing looks still | It leads the eye to the detail being mentioned | Let it land and stay still | Reflex | Opinion | no |
| `generic-card` | Rounded box, side bar, pill, three in a row | It comes from web design | A real interface is being shown | A label made of the scene's own material | Reflex | Agreement | medium |
| `moving-text` | Text that moves while it is read | Movement decided apart from content | A single word used as an image | Still while it is read | Never | Opinion | no |
| `drift` | Generated footage whose faults grow by the second | No coherence over time | Never | Shorter takes, or real footage | Never | Study [2] | fast |
| `fake-hud` | Corner marks, brackets, readouts that say nothing | Looks technical | The readout is true and useful | Delete it | Finish | Opinion | medium |
| `dead-time` | More than three seconds with nothing new | The scene outlives its idea | A pause to read or to let a joke land | Cut it | Finish | Opinion | no |

## Web pages and interfaces

| Id | Signal | Usual cause | It is fine when | Instead | Level | Evidence | Ages |
|---|---|---|---|---|---|---|---|
| `eyebrow` | A small uppercase label over each heading | The most copied pattern of product pages | It adds a date, a category or a state | Delete the ones that repeat the heading | Reflex | Agreement | medium |
| `cards` | Everything in bordered cards of the same radius and rhythm | The unit of component kits | The items are compared or are each a link | Lists, plain text, one large item | Reflex | Agreement | no |
| `icon-tile` | An icon in a small square, the same on every card | It fills the icon slot | The icons tell items apart | Delete it | Finish | Agreement | medium |
| `side-stripe` | A colored bar on the edge of a card | A cheap accent | It carries a fixed meaning: an alert, the active row | Delete it, or use size and position | Reflex | Agreement | medium |
| `default-font` | The font the framework or the model picks | The most frequent, and the one advice articles recommend | The brand chose it | Type with a reason; keep it if the brand has none and say so | Finish | Agreement | fast |
| `default-palette` | The palette of the moment: purple gradients, then cream with a serif and terracotta, then near-black with one accent | Each year's default | The brand owns those colors | Colors taken from the subject's material | Reflex | Agreement | fast |
| `false-sequence` | 01, 02, 03 on sections or features | As in images | They are steps | Delete the numbers | Reflex | Agreement | medium |
| `landing-recipe` | Pill over the main headline, row of figures, marquee of logos | The product landing recipe | Each one carries a real, checkable fact | Show the product doing its job | Reflex | Agreement on the pill, opinion on the rest | medium |
| `punctuation` | Status dots with no status, middle dots and arrows as decoration | Template punctuation | The dot is a state, the arrow a direction | Delete them | Finish | Opinion | medium |
| `empty-proof` | Placeholder photos, invented figures, testimonials or logos | The template asks for them and nothing exists | Never | The real thing, or remove the slot | Never | Agreement | no |
| `badge-everywhere` | A status badge on every row, normal ones too | The component exists | People compare the states | Mark only the exception | Reflex | Opinion | no |
| `echo-help` | Help text that repeats its label | Explaining everything looks thorough | It adds a format, a limit or a consequence | Delete it | Finish | Opinion | no |
| `slogan-label` | A slogan where the name of the function goes: "Sleep easy" for "Backups" | Landing tone inside a tool | On a sales page, except on buttons | Say what it does | Reflex | Opinion | no |

A measured reference: of 1,590 pages submitted to Show HN, 22 % had many of these signals, 32 % some and 46 % few. Its author puts false positives at 5 to 10 % and warns that one pattern alone proves nothing [3].

**Writing, in any piece.** `not-x-but-y`: the "It's not X. It's Y" mold and its translations. *Reflex*; say the Y with a fact.

## Defects often found on the way

They are not slop. Report them apart, as defects:

- "Nothing here" or "All good" shown before the data has arrived, or after it failed.
- Content that jumps when something late arrives.
- A dialog on top of a dialog.
- A date, price or figure that is no longer true.
- Text below the size its screen needs, or with low contrast.

## What not to trust

Measured on finished pieces, these gave mostly false alarms. Use your eyes instead: scene-cut detection to judge rhythm, "frozen frame" detection (pauses to read), average tint, and "is there purple". Tools and people that say whether an image "is AI" also fail often.

## Sources

The wording here is original. Ideas and figures come from:

1. Kamali et al., on what gives away generated photographs ([arXiv 2502.11989](https://arxiv.org/html/2502.11989v1)). In its harder sample of 218 annotated images, made with 2024 models: impossible objects in 58.7 %, anatomy in 51.4 %, stylistic polish in 39 %.
2. A CVPR 2026 workshop paper on generated video ([PDF](https://hfarid.org/downloads/publications/cvprw26a.pdf)): people's detection rises from 57.7 % to 74.6 % with 8 seconds of footage.
3. Adrian Krebs, [Design slop](https://www.adriankrebs.ch/blog/design-slop/), and [design-slop-cop](https://github.com/AdrianKrebs/design-slop-cop) (MIT): verdict by accumulation.
4. [Design Creativity Bench](https://arxiv.org/abs/2610.11539): designs by different models resemble each other more than people's do.
5. [An experiment on how people choose among design variations](https://arxiv.org/abs/2607.09018): the reason to show options one at a time.
6. [Design Theater](https://arxiv.org/abs/2607.22928): over a quarter of the reasons design tools state are not in the result, so the review looks at the result.
7. Guides whose ideas agree with these lists: [Impeccable](https://github.com/pbakaus/impeccable) (Apache-2.0), [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0; adjectives as numbers, brand exemptions), [Hallmark](https://github.com/Nutlope/hallmark) (MIT; levels, exemptions with evidence), [Huashu Design](https://github.com/alchaincyf/huashu-design) (MIT; "where does it come from?"), [design-slop](https://github.com/wpgaurav/design-slop) (MIT; evidence and fix per finding) and Anthropic's [frontend design skill](https://github.com/anthropics/skills) (Apache-2.0).
8. [@gkurttech](https://x.com/gkurttech/status/2136014514784989589), "How to unslop your UI": badge on every row, repeated help text and slogans as labels.
9. [Cumulative Layout Shift](https://web.dev/articles/cls), for the 0.1 limit, and [WCAG 2.2](https://www.w3.org/TR/WCAG22/), for contrast.
