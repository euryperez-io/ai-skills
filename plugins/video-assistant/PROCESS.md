# The process of a piece

From the idea to the publication, a piece goes through 16 steps. They are defined only here: every skill names the steps it covers and follows this file.

Each step ends with something delivered. When it needs the user, it waits for them; otherwise it goes on to the next one by itself. A skill asks for what the table says and for nothing else, except a fact only the user knows or a required tool that is missing.

| # | Step | What is done | What it delivers | What it needs from the user | Web page | Skill |
|---|---|---|---|---|---|---|
| 1 | Brief | The idea, the goal, the channels and length, the kind of video and who presents | The piece folder, with `piece.md` and its progress | **Choose** the kind of video and answer what the idea leaves open | No | write-short-video-script |
| 2 | Research | Claims, figures and news checked against their sources; the angle | `research.md` | Nothing; **choose** the angle when two are equally good | No | research-content-topic |
| 3 | Plan and hook | Payoff, beats and the table of hooks, with the type of each one and one recommended | The approved plan and `hooks.md` | **Approve** the plan and **choose** the hook | No | write-short-video-script, recommend-video-hook |
| 4 | Script | The script written, reviewed and, with a critic configured, criticized | `script.md`, with its effectiveness review | **Approve** it | **Review** the script and the hooks. The hook is changed on the page, the script is approved in the chat | write-short-video-script |
| 5 | Visual direction | The image the user already has in mind or, without one, 6 to 8 directions for how the piece looks, the first and the recommended one with the thing itself, the two or three best as images | The chosen direction in `script.md` | **Choose** one, or skip it. With camera only it does not apply | No | write-short-video-script, edit-short-video |
| 6 | Recording | The script clip by clip and its recording page | The files in `source/recording/` | **Record** | **Read** while recording, clip by clip. Nothing to answer | write-short-video-script |
| 7 | Takes | Every take transcribed, matched to its sentence, cut and audited | The chosen takes in `sentences.json` | **Choose** the best take of each sentence | **Choose** the takes, on the page | analyze-video |
| 8 | Edit proposal | The cut, the layers of each beat, the b-roll and the sound plan. Without a camera, also one frame of each screen | `proposal.md` and the space map, with the frames | **Approve** it, and **choose** the main color or background first when the brand guide admits several | No | edit-short-video |
| 9 | Sound | Candidates of effects and, with music, two beds that fit, with their license | The approved effects and the two beds | **Choose** the effects by listening | **Listen** and choose, on the page | find-video-audio |
| 10 | Visual test | The project built and its key frames | The approved frames | **Approve** them; without a camera, only the ones that changed since step 8 | **Review** the visuals, only when they are built before the recording. Answered in the chat | edit-short-video |
| 11 | Review render | The whole video, reviewed before it is shown and watched by someone who does not know the piece. With music, two whole versions that only differ in it ([how](skills/edit-short-video/references/hyperframes/music-bed.md)) | The review render, with its music | **Watch** it, **choose** the music and **approve** it, or ask for each change with its second | **Watch** the whole video, once. Answered in the chat | edit-short-video |
| 12 | Final render | The master, the light version and the audio as the platforms compress it | The files in `export/` | **Listen** to the compressed audio. The render itself was approved in step 11 | No | edit-short-video |
| 13 | Cover | Ten frames, then two or three designs on the chosen one, as images. In a video without a camera, the designs come straight from its own material | The covers of each channel | **Choose** the frame (with a camera), the design, and its background color or image when it uses one, and **approve** the cover | No | design-reel-cover |
| 14 | Caption | A caption per channel, and the alternative text of photos and carousels | The captions in `piece.md` | **Approve** them | No | write-caption |
| 15 | Publication | The plan of each channel, then the post in its queue or published | The links in `piece.md` | **Authorize** it | No | schedule-social-piece, or the workspace's own way |
| 16 | Results | Seven days after each channel's publication, its metrics and one decision for the next pieces | `- Metrics:` and `- Decision:` in `piece.md` | **Choose** the decision: repeat, change or drop | No | The workspace's metrics skill, or the figures the user reads in the app |

**Web page** says in which steps one opens, what for and where the user answers. In the others everything is shown and answered in the chat. Each page is a fixed template that a script fills with the piece's data: the agent passes the data and never writes or edits HTML. `analyze-video` serves the pages: without it, those steps go to the chat too.

## The kind of video

It is chosen in step 1, because the list depends on it. Do not ask when the idea already says it; "to camera" alone does not say whether there will be b-roll or graphics, so ask that.

| Kind | What it is | Steps that change |
|---|---|---|
| **Camera only** | Someone speaks on camera and nothing else is shown but text: no b-roll, graphics or screenshots | Step 5 does not apply. The rest, as in to camera |
| **To camera** | Someone speaks on camera, with b-roll, graphics or screenshots | All apply. A recording in one take has nothing to choose in step 7: its cut is approved in step 8 |
| **Voice-over** | A voice tells it and nobody is recorded on camera | Step 6 records only the voice, which is chosen first when there are several, from the same short fragment in each one ([how](skills/edit-short-video/references/visual-video/with-voice-over.md)). Step 7 does not apply: its cut is approved in step 8, with one frame of each screen |
| **Visual only** | Text, images and music; nobody speaks or appears | Steps 6 and 7 do not apply. What is approved in step 8 is one frame of each screen ([how](skills/edit-short-video/references/visual-video/format.md)). In step 5 the three best directions are shown as real composed frames ([how](skills/edit-short-video/references/visual-video/ideation.md)) |

Step 5 depends on the kind:

- **Camera only:** it is skipped without asking, because there are no visuals to direct. If b-roll or graphics are added later, the kind becomes to camera and the step is offered then.
- **To camera and voice-over:** it is offered in one line, and the user skips it when the piece does not need it.
- **Visual only:** the user can skip it too, but recommend not to and say why in one sentence: the images are the whole piece, and changing them once they are built means building it again.

Without a direction, the visuals show the thing itself (the screen, the file, the product, the figure, the result) in the brand's usual system and are approved in steps 8 and 10. A visual world or a metaphor goes in only when the user asks for it or chooses it next to a direct direction.

Ask who presents only when several people can: when the brand guide, the workspace instructions or the user name more than one. The script then has a **Presenter** line and the name in every line of dialogue.

Other steps that may not apply: step 2 with nothing to verify, step 13 or 14 when the user says the piece goes without cover or caption. Step 15 is `schedule-social-piece` only when `flow.schedule` is `true`; otherwise the skill `flow.publishSkill` names, what the workspace instructions say or, without either, the user publishes the files of `export/` with the cover and caption delivered.

However it is published, the same contract holds, also for the workspace's own skill:

- Only a channel with its cover and its caption approved goes out, unless the user said it goes without one: `[-]` in the progress when it is the whole piece, `- Cover: none` or `- Caption: none` in the section of a single channel. An approval of a part ("only the text") is not one. A Story needs neither.
- The file is the one of that channel, and a carousel has as many slides as its `- Slides:` says.
- Every vertical video needs its compressed audio approved: `edit/compressed-audio.json` holds the user's listening of that exact file or, when they asked to go on without listening, the measurements that accepted it, and `compressed-audio-test.py --check` of `edit-short-video` exits with 0. An acceptance by measurements is never recorded or told as a listening.
- The whole plan is shown (account, files, duration, cover, full caption, time) and waits for an explicit yes.
- It is published once, never what is already out. If it fails halfway, read what went out before trying again.
- A link of the brand's that a piece gives out, in a direct message or a QR code, is short and different in each channel, so the visits of each one can be told apart. `links` in `video-assistant.json` holds its address per channel, on the brand's own domain, and the workspace instructions say where its redirect is added and what it leads to. Before the piece is scheduled each one is opened online and has to reach its page with what identifies its channel; until then, that channel waits. With a QR code in the image, each channel has its own export.
- The date and the link of the post go in `piece.md` after opening it.
- A piece out on every network, or discarded, is cleaned: its tests, comparisons, screenshots and intermediate renders go at once, and its recordings, project and final video when `cleanup` in `video-assistant.json` or the user says. `schedule cleanup` does both, after checking that it is really out and that nothing else uses those files. Its texts, its cover and its approved images stay.
- No piece counts as pending, in a calendar or in an answer, before looking for it in the scheduler and in the account: `schedule review`, and "Before counting a piece as pending" in `schedule-social-piece`.

Step 16 stays pending from the publication, and `schedule review` says when it is due. `- Metrics:` goes in each channel's section, with the date they were taken and the figure the piece was after (`2026-03-09: 41 saves in 1,200 views`); `- Decision:`, once in the record, says what is repeated, changed or dropped and in what. One piece does not change a goal.

## The approach of the script

`script.approach` in `video-assistant.json` says how a piece is told, in its hook, script, on-screen text, cover and caption:

- **Direct** (`"direct"`, the default). It opens with [the direct hook](#the-direct-hook); then come the idea or the concrete problem, what to do and the action. A news piece narrates the news, with no lesson, stance or loose example the user did not ask for. It speaks to the person who watches, in sentences understood the first time. No characters, imagined scenes, opening metaphors, suspense, or closing lines that sound good and say nothing. A real case fits as proof, in one sentence, without becoming the structure. Direct removes the detour, never the warmth, the humor or the concrete examples. Names and titles say what the thing is, also those of a guide or a resource.
- **Story** (`"story"`). A story is the thread of the piece: someone in a situation, what goes wrong, what changes.

With `direct`, a piece is a story only when the user asks for it (a sketch is one), or when it is offered as an alternative that says why it wins in this piece; it is never the recommended option. The approach agreed for the piece goes in "Concept" of `script.md`, and every review checks the piece against it.

### The direct hook
<a id="the-plain-promise"></a>

With the direct approach, the hook, the title, the cover headline and the first line of the caption go for the throat. The first line says, in one flat statement, **what the thing is or what it does, or what the problem is, as it is**: "Ovenly launched Crust 2, a steam oven that bakes a loaf in nine minutes". "Your bread is raw inside". "Stop baking loaves that come out flat".

- **The blow comes first.** Whoever did it, or the problem, in the first words. No context before it; a condition only when it says who they are or what they fear ("If your baker leaves, the recipes stay with you").
- **With a name in it.** Who did it, what it is called, or "your bread", "your oven", "your customers". Never "this trick", "something you do" or a thing with nobody behind it ("there is an oven that…"): that is a detour.
- **What it is or what it does, in the words of whoever will use it.** The term they would search for, with what sets it apart or what they can do with it: "a steam oven that bakes a loaf in nine minutes". It is not explained as if for someone who has never heard of it. When the word says little ("a tool"), what it does comes right behind. A side effect, something it lacks or what any other of its kind does is neither.
- **The whole piece, never a slice.** What the piece is about, not one of its features, examples, cases or steps. Whoever reads only that line knows what the video is about.
- **It hits.** It says what is lost, broken, wasted or won, with the word people use when they are fed up ("junk", "raw", "broken") and a verb that does something. Out goes what softens it: might, helps to, a way to, check whether, decide if, and "can" where the thing simply does it ("an oven that can bake a loaf in nine minutes"). "You can" stays when it says what they get to do with it. Accurate and lukewarm is a fail.
- **Nothing to work out.** No metaphor, wordplay, imagined scene, quoted dialogue or character, and nothing held back: when the line hides the answer, say the answer. They stay because it is about them and they want the how or the proof.
- **The second line, when there is one, adds** what it costs, the fact that makes it bigger, which thing they know it stands in for ("The home alternative to a bakery's deck oven"), or what they take away ("I'll show you how to shape them so they rise"). It never repeats, explains or lowers the first.
- **True.** Strong is not inflated: the piece gives all the line says, every figure has its source, and a claim nobody has measured is said as theirs ("according to Ovenly"), after what the thing is.
- **As few words as the whole idea takes.** A problem takes about six; a piece of news, about fifteen, or about twenty when it has no second line; a cover headline, what `design-reel-cover` says.

**A piece of news** tells, in this order, who made it, with a verb in the past that the source holds; what it is or what it does; and the best thing they get from it: what the new thing does at its biggest, never a minor feature nor what that is good for afterwards. It is said the way people tell it to a friend, with one round figure at most ("nine minutes"); how it was measured, in how many cases and with which tests goes on screen. All of it is about the new thing: what is wrong with what they use today is another piece, and something they know comes in only as what the new one stands in for. The rest changes from one piece to another: the name goes before what it is, after it, or nowhere when it says nothing to them; it is one sentence or several short ones; and a word of enthusiasm fits when the fact next to it holds it, or when it is said as what its makers claim.

Every type of hook is written this way. The type says where the blow lands, and is never an excuse for a detour:

| Fails | Why | Direct |
|---|---|---|
| "You open the oven and the loaf is flat again." | A scene | "Your bread comes out flat." |
| "It isn't the flour." | Holds back the answer | "Your bread is gummy because you cut it hot." |
| "Your oven is lying to you." | A metaphor | "Your oven is 20 degrees colder than it says." |
| "There is an oven that bakes bread faster." | Nobody behind it | "Ovenly launched Crust 2, a steam oven that bakes a loaf in nine minutes." |
| "Ovenly launched Crust 2, an oven that doesn't heat up your kitchen." | A side effect | The same line: what it is |
| "Ovenly launched Crust 2, an oven you don't have to preheat." | What it lacks | The same line |
| "Ovenly launched Crust 2 so you have your own bread oven." | True of any oven | The same line |
| "Crust 2 also has a tray for baguettes." | A slice | The same line, with the whole thing |
| "Decide if a new oven is worth it." | Lukewarm | "Don't buy an oven that can't hold its heat." |

This is the only definition: the skills and the guides of a workspace link here. What the user wrote, chose and rejected ([hook references](CONVENTIONS.md#layout)) wins over it.

## Proof

What a piece presents as proof, in the voice, on screen, in the hook, the cover or the caption, is data from the official source or real work by others, with the source on screen. Nothing made for the piece is ever proof: a before and after of its own, "a test we ran", a screen built or generated for it. It may illustrate, and it is said as what it is. The creator's experience is told as an experience, not as what proves a claim. Without proof, the claim is lowered or comes out; no proof is produced for it.

A figure is one this audience uses. A price, a plan or a unit that is not theirs (what each call costs by the API, for people who pay a subscription) confuses them, also when it is true, and stays out of the voice, the screen, the cover and the caption. When the cost matters and the source supports it, it is said in what they do spend: how much of their plan it uses, how long it takes.

Every figure is checked again on the finished image or video, as it will be published, against its source: the number, its unit, what it measures and what it is a share of. "94% of the cost" is not "94% of the use". One that does not match, or that is not in the claims of the research, is corrected before the piece is shown for approval.

## Show it and keep it

- **At the start of a piece**, show the whole list, numbered and in the user's language: what each step delivers, **You:** and the action in the ones that wait for the user, **Page:** with what it is for and where to answer in the ones that open one, and the ones that do not apply with their reason.
- **When a step with a page starts** and the page already answers, announce it: what it is for, its address, one that opens on the device the user is on, and where to answer. `Step 7 of 16: Takes. Choose yours at <address>: each choice is saved on the page. Tell me here when you finish.`
- **What is decided in the chat is seen and heard in the chat.** In steps 5, 8 (its frames), 10 and 11 (when they open no page), 12 and 13 the images, the video or the audio are shown in the conversation itself, or sent through the channel the user follows it from. The path of the file goes with them and never replaces them, because the user may be on another device. A video too large to send goes in a lighter encode of its same size, 1080x1920, never at 720p. The compressed audio of step 12 goes as it is, so nothing encodes it again. When the conversation cannot show or send files, open them on the user's screen if they are at that computer; otherwise say so and ask where to leave them.
- **A video is reviewed once, on its page.** The page of step 11 plays it at 1080x1920 without downloading it whole, says which quality is on screen and can be fixed at the highest, so what the user approves there is approved: the final render follows without another question or a second viewing, and the user hears about it only if something changed. It is prepared before saying that the video is ready.
- **A piece is approved whole when the review guide of the workspace (`paths.review`) asks for it:** its images or its video, its caption, its date and whether it carries the AI label go in one message, once. Its caption (step 14) is then written while the piece is designed, so it is ready when the slides or the review render are shown.
- **A choice between versions** says first what is being decided, in one sentence, and then only how the versions differ. Nothing else of the piece goes in that message.
- **Changes to a video are asked for with their second.** When showing it, ask for them that way: `Step 11 of 16: Review render. Watch it whole at <address> and approve it here, which starts the final render, or tell me each change with its second: "0:12, the title covers the hand".` Frames carry their second too. A change without one is located first and said back with its second before touching anything.
- **At the end of each step**, say it in a few lines: `Step 4 of 16 done: Script`, what came out and where it is, what is needed from the user (exactly what, or "nothing"), and which step is next. The numbers are always the ones of the table, also when some steps do not apply.
- **The progress lives in `piece.md`**, updated before that message, so any conversation takes the piece up at the same point:

  ```markdown
  ## Progress

  - Kind: camera only
  - [x] 1 Brief
  - [x] 4 Script (page: review; the hook on it, the approval in the chat): `script.md`, approved on 2026-03-02
  - [-] 5 Visual direction: camera only, no visuals to direct
  - [ ] 6 Recording (page: read while recording): waiting for the files
  - [ ] 7 Takes (page: choose on it)
  ```

  All 16 steps have their line: `[x]` done, `[ ]` pending, `[-]` does not apply or skipped, with the reason. The ones that open a page say what for and where to answer.
- **Taking up a piece**: read its progress, show the list as it stands and go on from the first pending step. A piece without progress, or one that arrives midway (a recording already made, a finished video that needs a cover), gets the same list: a step whose result exists is done, one that nobody needs any more is skipped, and work starts at the first one left. Never redo or ask about an earlier step only to complete the list.
- **Going back** to an earlier step reopens it and the ones that depend on it.
- **An approval covers the version it was given for.** An adaptation to another channel, length or format is approved on its own.
- A single task that belongs to no piece (transcribing a file, a question about Buffer) shows no list.

## Blind readings

Someone who reads blind (the points of a script) or reviews from outside (a critic) knows nothing of the piece except what is shown to them. A subagent launched inside the conversation does not do: it receives the brief too, with what the user asked for and what is being looked for.

- The reading goes in **a separate conversation, opened in an empty folder outside the workspace**, with only the text of the reading: never the brief, the types, the scores, which option is preferred or what is expected.
- One conversation per reading, on a small model when it only reads. The script of each skill writes the prompt and leaves it in that folder.
- With `commands.localReader` in `video-assistant.json`, a model that runs on the user's machine answers instead of that conversation, and the script calls it by itself.
- An outside review, which does need the plan and the sources, gets them as files copied to its folder.
- **A reading finds faults; it is not proof.** That simulated readers understand everything does not show that a script is good: they miss faults a person sees at once. Never tell the user that it was tested, or that it works, because of them.
- Without a way to open another conversation, say that the reading was not blind and count it as one more look of your own.

## Without the user

The process waits for the user unless they ask to go on without them. Then `flow.decider` in `video-assistant.json` says who decides in their place: `"agent"` (the agent itself) or whoever it names and how to reach them, with one value for every step or one per step:

```json
{"flow": {"decider": {"default": "agent", "script": "a second reviewer, as operations/video.md says", "cover": "user"}}}
```

The keys are `brief`, `research`, `hook`, `script`, `direction`, `takes`, `proposal`, `sound`, `test`, `review`, `final`, `cover`, `caption` and `results`; `"user"` waits for them. Without the property, the agent decides in all of them.

These always wait for the user: recording, publishing or scheduling, deleting a post, spending money, and changing with AI the face, the expression or the gesture of a real person.

Each decision taken for the user is a row in `piece.md`, and the first thing they see when they come back is the ones left to review:

```markdown
## Decisions without the user

| Step | Decision | Reason | To review |
|---|---|---|---|
| 7 Takes | Take 3 in clip 05 | Take 5 is livelier but changes the figure | Yes: listen to both |
```

## When something in the process fails

Fix the piece first. Then fix the cause where it lives, in few words and replacing the rule that failed: anyone can correct their workspace's own instructions. A cause in the plugin, useful to everyone, is corrected in the plugin's repository only when `maintainer` is `true` in `video-assistant.json`; otherwise work around it, tell the user and, if it helps the workspace, write the local rule.
