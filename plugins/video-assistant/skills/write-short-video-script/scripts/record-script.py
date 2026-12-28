#!/usr/bin/env python3
"""Page to record the script clip by clip on a phone or a laptop: one sentence per screen, near the top.

Usage: python3 record-script.py <piece_dir|script.md|sentences.json> [output_dir]

Reads the "For recording" table of script.md (Clip | Part | Sentence | How to say it), or the paragraphs of "Spoken
script" while there is no table, or a sentences.json of analyze-video (clip, part, sentence, intonation, pause, hold,
end_gesture). Writes <output_dir>/record-script.html (by default <piece_dir>/edit/script/, also from
edit/takes/sentences.json), which inlines analyze-video's assets/preview-base.css (the analyze-video skill must be
installed next to this one).

Each screen shows the clip's sentence, whether it is open (it continues in the next one), how to say it and the next
sentence. When review-script.html is in the output folder, a link in the top bar goes back to it. It moves with the
buttons, a swipe, the arrows, space or a presentation clicker (PageDown, PageUp), marks the clips already recorded (G) in
that browser, and has the list (L), the text size (A-, A+), a mirror (M), the notes (N) and full screen (F). It keeps the screen on only over HTTPS or on localhost. Served from the same folder as
review-script.html, it reads script-state.json and shows the hook chosen in the review while script.md does not have it
yet. Serve it with the review page (see review-script.py) or read only:
  python3 <skills>/analyze-video/scripts/serve-choice-page.py <output_dir> 8770 - record-script.html
Texts and languages: see script_pages.py.
"""
import argparse
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_pages import workspace, fill, load_labels, parse_script, plain, read, render_page, script_json  # noqa: E402


def from_script(path):
    script = parse_script(path)
    clips = script["clips"]
    if not clips:                                  # no "For recording" table yet: one clip per paragraph
        clips = [{"clip": f"{i:02d}", "part": p["tag"], "sentence": p["text"], "how": "", "open": False}
                 for i, p in enumerate(script["spoken"], 1)]
    return script["title"], script["notes"], clips


def from_sentences(path, labels):
    rows = json.loads(read(path))
    workspace.check_choices(rows, "recording")
    title = os.path.basename(os.path.abspath(os.path.join(os.path.dirname(path), "../..")))
    clips = []
    for i, r in enumerate(rows, 1):
        notes = []
        if r.get("pause"):
            notes.append(fill(labels["pause_note"], seconds=r["pause"]))
        if r.get("hold"):
            notes.append(fill(labels["hold_note"], seconds=r["hold"]))
        if r.get("end_gesture") is True:
            notes.append(labels["end_gesture_note"])
        clips.append({"speaker": str(r.get("speaker") or ""), "clip": str(r.get("clip") or f"{i:02d}"), "part": str(r.get("part") or ""),
                      "sentence": plain(str(r.get("sentence") or "")), "how": " ".join(notes),
                      "open": str(r.get("intonation") or "").lower() == "open"})
    return title, [], [c for c in clips if c["sentence"]]


def main():
    parser = argparse.ArgumentParser(description="Builds the page to record the script clip by clip.")
    parser.add_argument("source", help="Folder of the piece, its script.md or a sentences.json")
    parser.add_argument("output", nargs="?", default="", help="Output folder (by default <piece>/edit/script)")
    args = parser.parse_args()

    source = os.path.abspath(args.source)
    if os.path.isdir(source):
        script_path, default_out = os.path.join(source, workspace.name("script.md")), os.path.join(source, workspace.name("edit"), workspace.name("script"))
        if not os.path.isfile(script_path):
            sys.exit(f"{source} has no {workspace.name('script.md')}")
    elif source.endswith(".json"):
        script_path, default_out = None, os.path.join(os.path.dirname(os.path.dirname(source)), workspace.name("script"))
    else:
        script_path, default_out = source, os.path.join(os.path.dirname(source), workspace.name("edit"), workspace.name("script"))
    out_dir = os.path.abspath(args.output) if args.output else default_out
    os.makedirs(out_dir, exist_ok=True)
    labels = load_labels(out_dir)

    title, notes, clips = from_script(script_path) if script_path else from_sentences(source, labels)
    review = workspace.name("review-script.html")
    link = (f'<a class="pv-btn pv-btn--sm" href="{html.escape(review)}">{html.escape(labels["read_script"])}</a>'
            if os.path.isfile(os.path.join(out_dir, review)) else "")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "script"
    render_page("record-script.html",
                {"TITLE": html.escape(title), "TOTAL_CLIPS": str(len(clips)).zfill(2), "REVIEW_LINK": link,
                 "DATA_JSON": script_json({"title": title, "slug": slug, "notes": notes, "clips": clips})},
                labels, os.path.join(out_dir, workspace.name("record-script.html")))


if __name__ == "__main__":
    main()
