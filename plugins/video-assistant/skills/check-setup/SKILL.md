---
name: check-setup
description: Check that this computer has what the video-assistant skills need (ffmpeg and its encoders, Python packages, uv, Chrome, Node.js, HyperFrames, the Codex CLI) and which accounts and keys are configured in environment variables, without printing their values, plus whether the workspace's Openverse application is anonymous, unverified or verified; report per skill what is ready and how to install what is missing. Use after installing the video-assistant plugin, when a video skill stops because a tool is missing, or when the user asks "what do I need to install", "check my setup" or "is everything ready to edit videos".
---

# Check Setup

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

Checks the tools and keys the video-assistant skills use and tells the user, per skill, whether it is ready. It only checks and reports: it never installs anything or changes a file.

## Prerequisites

Check these when the skill is invoked, before doing anything else. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If everything is in place, continue without mentioning this check.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| `bash` | Yes | Running `scripts/check-setup.sh` | Included in macOS and Linux; on Windows, run it in WSL |

## Flow

1. Run `scripts/check-setup.sh` (relative to this skill's folder). Add `--hyperframes` only when the user is going to edit videos and agrees to download the HyperFrames CLI: its first run fetches the package and its headless Chrome. Run it inside the workspace (or set `WORKSPACE_ROOT` outside it) so it finds `video-assistant.json`. The script reads environment variables only to say whether they are set; never print a key's value or ask the user to paste one in the chat. When the workspace names Openverse credentials, the script asks Openverse for a token and reads the application's state: `unverified` means the application still has the anonymous quota until the user opens the link in Openverse's email, which cannot be resent (another application has to be registered if it was lost), and a rejected line means a wrong `client_id` or `client_secret`.
2. Show the result in the user's language: first the skills that are ready, then each skill that is not with what it is missing and the install command the script printed for this system. An `UNCHECKED` skill misses nothing the script looked at, but requires something it did not check, which its line names: never present it as ready; for HyperFrames, offer to run the script again with `--hyperframes`. A skill line that says "works without" lists optional items: say what the skill does without each one only if the user asks.
3. Name the outside accounts the missing items need, so the user knows before signing up: only when `flow.schedule` is `true` in `video-assistant.json` or they ask to schedule, Buffer (`buffer-api`, `schedule-social-piece`) and, optionally, Cloudflare R2 or Vercel Blob to host the media instead of uploading it to Buffer; an OpenAI account signed in to the Codex CLI for `generate-ai-images`, and optionally Openverse for `find-video-audio`. Each one has its own terms and, in some cases, costs; this plugin does not create or pay for any of them.
4. Offer to run the install commands, one at a time, only after the user approves each one. Keys go in the shell profile or a secret manager, never in a file inside the workspace or a repository.
5. After anything is installed, run the script again and show the new result.

The script does not check the workspace (the brand guide, the pieces): each skill checks the files it needs in its own "Prerequisites" section, following `CONVENTIONS.md` at the root of the video-assistant plugin, two folders above this skill's folder (online at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant when this skill was installed without the plugin).
