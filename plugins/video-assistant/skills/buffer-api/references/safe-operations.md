# Safe operations with Buffer

## Write protocol

1. Rehearsal without `--yes`: the CLI shows the plan and validates locally
   (text, media, time, queue, daily limit, channel).
2. If server certainty is needed, `--check`: a temporary draft that is
   deleted on the spot. Its uploaded media stays registered and the real run
   reuses it.
3. Present the full plan to the user: channel, time with
   its zone (and the secondary zone if configured), file, cover, full text
   and title.
4. Explicit authorization. A plan with a caption or other long text is
   asked about in the chat, below the plan, because a structured question
   dialog can hide the chat; a short one can go through the agent's
   structured question tool (for example `AskUserQuestion`).
   Two exceptions: a change of time the user asked for needs no second yes,
   and a deletion always needs its own.
5. One run with `--yes`. Do not retry in a loop: if it fails, read the state
   (`queue`, `posts list --status draft,error`) before repeating, so as not
   to duplicate posts.
6. Verify with `post get <id>`, which also returns the channel metadata
   (AI flag, Instagram type and feed, YouTube title, category and privacy),
   or `queue`.

## What is irreversible

- A scheduled post goes out on its own at its time even if the computer is
  off. To cancel it, `post delete <id> --yes` before that time, with the
  user's yes to deleting it.
- `--mode now` publishes instantly.
- Deleting in Buffer a post already sent does not remove it from Instagram,
  TikTok or YouTube: that is done in each network's app.
- Ideas cannot be deleted through the API.

## Pitfalls

- The `--dry-run` of Buffer's official CLI (`@bufferapp/cli`) only builds
  the request locally. To validate against the server, `--check`.
- Buffer silently switches to notification publishing when the post carries
  something the network does not let third parties publish (Stories with
  text or a link, music on photo posts, aspect ratio out of range). The CLI
  warns if the response carries another `schedulingType`. In notification
  mode, `sent` only means the notification was sent, and without a phone
  with the Buffer app nothing arrives.
- The media must stay alive until publication. Never delete by hand a file
  listed in the media registry (`BUFFER_STATE_DIR/media.json`) with a
  pending post; `media del` and `media cleanup` already respect them.
  Losing the registry means `media cleanup` can no longer find those files,
  so keep it in a stable, git-ignored folder of the workspace. The registry
  is per machine: when posts are scheduled from more than one machine,
  point `BUFFER_STATE_DIR` at a folder they share, or each machine cleans
  up only its own uploads.
- `createPost` with a video of tens of MB takes several minutes per channel
  (the upload plus Buffer processing the file before it answers). A
  `no connection to … fetch failed` after that wait does not mean the
  network is down: check `posts list --status draft` and `media cleanup`
  for leftovers, then repeat only that channel.
- `R2 … failed (HTTP 403)` with a token that works elsewhere: the machine
  has in `CLOUDFLARE_API_TOKEN` one for other Cloudflare products, such as
  Pages. Give these commands the one with R2 edit permission on the bucket.
- The URL of a file deleted from R2 or Vercel Blob may keep responding 200 for a while because of
  caching: on Vercel Blob a few seconds; on an R2 bucket behind a custom
  domain, the Cloudflare edge serves its cached copy (`cf-cache-status:
  HIT`, even with another query string) until it expires. The object is
  already gone from the bucket and its space freed; check it with
  `wrangler r2 object get <bucket>/<key> --remote --pipe`, which answers
  "The specified key does not exist".
- `posts list` also includes posts already published on the networks,
  imported by Buffer, with status `sent`. For what is scheduled, filter
  `--status scheduled`.
- In `posts`, the `startDate` filter returns an empty list even when there
  are posts in the range; filter by date with `dueAt: {start, end}`, which
  on sent posts matches `sentAt`.
- YouTube can reject a scheduled Short at publishing time with "The daily
  posting limit for this channel has been reached!" even within the figure
  `dailyPostingLimits` reports for the channel: two Shorts scheduled for the
  same day can both end in `error` (checked 2026-11-20). Schedule one Short
  a day per YouTube channel, and after each YouTube time check for an
  `error` (`posts list --status error`, or the sync of
  `schedule-social-piece` when it is installed): the post stays in Buffer
  with that status and is rescheduled with `post edit <id> --at`.
- The channels' time zone in Buffer only affects `--mode queue` and the day
  that counts toward the daily limit; `--at` always sends the exact time in
  UTC.
- `editPost` keeps the text, the media, the time and the publishing type that
  are left out, and replaces whole what is sent: a list of media sent without
  the alternative texts loses them, and an empty one deletes the media
  ([EditPostInput](https://developers.buffer.com/types/EditPostInput.html), read
  2026-12-28; it does not say what happens to `metadata` when it is left out).
  `post edit` does not depend on that: it reads the post and sends again its
  text, media (same URL and `thumbnailOffset`, and the alternative text and
  tagged people of each image), publishing type and channel metadata (Instagram
  type and feed, YouTube title, category and privacy, AI flags), changing only
  what was asked. The rehearsal lists what it keeps, and after the edit it reads
  the post back and fails if an alternative text was lost. An edit written by
  hand with `raw` has to send those texts itself.
- On a plan that caps scheduled posts per channel, that cap runs out long
  before the request quota. Declare it in `schedule.queueLimit` so the plan
  stops, and `doctor` warns, at a full queue.
