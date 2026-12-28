#!/usr/bin/env python3
"""Page where the user watches the review render, once, on a phone or a computer.

Usage: python3 review-page.py <render.mp4> [<other version.mp4>...] [--title "<title>"] [--label "<name>"]...

Streams the video in three levels at the resolution of the render (stream_levels.py), so it starts at once and does not
stop on a far or slow connection. The page says which level is on screen and has a button that stays in the highest one,
the same as the render to the eye: what is approved there is approved. Several versions of the video (two that differ in
the music) go on the same page, which changes from one to the other at the same second; each one takes a --label, or
"Music A", "Music B".

Writes review.html beside the render, which is the folder to serve, and with it .player/, .levels/ and
viewing-times.jsonl, where the server notes how long each visit took to start and how much it stopped. Making the page
again, for the next render, replaces it at the same address. Serve it with
  python3 <skills>/analyze-video/scripts/serve-choice-page.py <dir> 8770 - review.html
and, before giving its address to the user, check it with
  python3 stream_levels.py check http://localhost:8770/

The page's own texts are the LABELS below, in English. To show it in the user's language, write <dir>/labels.json with
the keys to replace (any subset of LABELS, plus "lang" for the page language).
"""
import argparse
import html
import os
import sys
from urllib.parse import quote

import stream_levels
from edit_pages import PLAYER_LABELS, check_styles, copy_player, load_labels, script_json, write_page
from edit_workspace import workspace

LABELS = {
    "lang": "en",
    "heading": "Review",
    "version": "Version",
    "music": "Music {letter}",
    "note": "Always at full resolution. If something looks wrong in automatic, set the maximum and watch it again.",
    "changes": "Watch it whole and approve it in the chat, or ask there for each change with its second: “0:12, the title covers the hand”.",
    **PLAYER_LABELS,
}


def main():
    parser = argparse.ArgumentParser(description="Builds the page where the review render is watched.")
    parser.add_argument("videos", nargs="+", help="The review render, or its versions, in the same folder")
    parser.add_argument("--title", default="", help="Title of the page (default: the file's name)")
    parser.add_argument("--label", action="append", default=[], help="Name of each version, in the same order")
    args = parser.parse_args()

    videos = [os.path.abspath(v) for v in args.videos]
    for video in videos:
        if not os.path.isfile(video):
            sys.exit(f"No such file: {video}")
    base_dir = os.path.dirname(videos[0])
    if any(os.path.dirname(v) != base_dir for v in videos):
        sys.exit("The versions go in the same folder: it is the only one the server serves")
    if args.label and len(args.label) != len(videos):
        sys.exit(f"{len(videos)} versions need {len(videos)} --label")
    check_styles()
    labels = load_labels(base_dir, LABELS)

    stream_levels.clean()
    versions, ratio = [], "9 / 16"
    for i, video in enumerate(videos):
        levels, info = stream_levels.make(video)
        print(stream_levels.describe(info), flush=True)
        ratio = "{width} / {height}".format(**info["levels"]["high"]) if i == 0 else ratio
        versions.append({"file": quote(os.path.basename(video)), "levels": levels,
                         "label": args.label[i] if args.label else labels["music"].replace("{letter}", chr(65 + i))})

    title = args.title or os.path.splitext(os.path.basename(videos[0]))[0]
    out = os.path.join(base_dir, workspace.name("review.html"))
    write_page("review-page.html", out, {"TITLE": html.escape(title), "RATIO": ratio, "PLAYER": copy_player(base_dir),
                                         "DATA_JSON": script_json({"versions": versions})}, labels)
    stream_levels.keep_only(base_dir, {v["levels"] for v in versions})
    open(os.path.join(base_dir, "viewing-times.jsonl"), "a").close()      # the server writes only where this file is
    print(out)


if __name__ == "__main__":
    main()
