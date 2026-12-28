#!/usr/bin/env python3
"""Page to compare and change the hook next to the whole script, on a phone or a computer.

Usage: python3 review-script.py <piece_dir> [output_dir] [--record-link record-script.html]

Reads <piece_dir>/script.md and, when they exist, <piece_dir>/hooks.md (every round of alternatives) and
<piece_dir>/piece.md (the caption and the date of each channel and the YouTube title, when script.md does not have
them). Writes in
<output_dir> (by default <piece_dir>/edit/script/):
- script-state.json, the state file of serve-choice-page.py: [{"clip": "hook", "favorite": <hook in the script>,
  "chosen": <hook picked on the page>, "hooks": {<id>: {"line", "second", "template", "on_screen_text",
  "delivery"}}}]. "chosen" is there only when someone chose: on the page, or in hooks.md or the agreed plan, which make
  "decided" true. Without a choice, the page shows the recommended hook and waits for one. A choice saved earlier is
  kept when that hook still exists.
- review-script.html, which inlines analyze-video's assets/preview-base.css (the analyze-video skill must be installed
  next to this one). --record-link adds a button to the recording page in the same folder.

The page shows the chosen hook as it is in script.md, every alternative of hooks.md by round (sorted as written or by
score), the whole script (unified, voice only, for recording, concept) with the hook being looked at and, when the
piece has them, its caption, YouTube title and date and the table of what changes from the approved text. Serve it with
  python3 <skills>/analyze-video/scripts/serve-choice-page.py <output_dir> 8769 script-state.json review-script.html
and each pick is saved as "chosen" in script-state.json; opened as a file, "Copy choice" copies it for the chat. The
same server shows record-script.html. A script that does not keep what its concept declares (the offer, the points of the
list) gets no page: check-script.py says what is missing. Texts and languages: see script_pages.py.
"""
import argparse
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_pages import (workspace, check_promises, fill, load_labels, parse_hooks, parse_piece, parse_script, render_page,  # noqa: E402
                          script_json, write_atomic)


def main():
    parser = argparse.ArgumentParser(description="Builds the page to review the script and choose its hook.")
    parser.add_argument("piece", help="Folder of the piece, with script.md and optionally hooks.md")
    parser.add_argument("output", nargs="?", default="", help="Output folder (by default <piece>/edit/script)")
    parser.add_argument("--record-link", default="", help="Link to the recording page shown in the top bar")
    args = parser.parse_args()

    piece = os.path.abspath(args.piece)
    script_path = os.path.join(piece, workspace.name("script.md"))
    if not os.path.isfile(script_path):
        sys.exit(f"{piece} has no {workspace.name('script.md')}")
    out_dir = os.path.abspath(args.output) if args.output else os.path.join(piece, workspace.name("edit"), workspace.name("script"))
    os.makedirs(out_dir, exist_ok=True)
    labels = load_labels(out_dir)

    script = parse_script(script_path)
    missing, failures = check_promises(script)
    if failures:
        sys.exit("The script is not ready to be shown (check-script.py):\n- " + "\n- ".join(failures))
    if missing:
        print(f"Warning: the concept of the script does not say its {' or its '.join(missing)}; check-script.py explains "
              "the fields", file=sys.stderr)
    captions, youtube_title, publication_date = parse_piece(os.path.join(piece, workspace.name("piece.md")))
    chosen_in_hooks, rounds, hooks = parse_hooks(os.path.join(piece, workspace.name("hooks.md")), labels)

    # The hook of the script: hooks.md's status line, the agreed plan, or else the recommended one
    original = chosen_in_hooks or script["hook_id_hint"]
    decided = bool(original)
    if not original and hooks:
        original = next((h["id"] for h in hooks if h["recommended"]), hooks[0]["id"])
    current = script["hook"]
    if not hooks and current["line"]:
        current["id"] = original or "1"
        hooks = [dict(current, round_id="", round_title="", recommended=False, lever="", score="", score_num=0, why="", points="")]
        original, decided = current["id"], True
    elif current["line"]:
        # The script may have polished the chosen hook after hooks.md: the page shows it as it is in script.md
        for h in hooks:
            if h["id"] == original:
                h.update(line=current["line"], second=current["second"])
                h.update({k: current[k] for k in ("template", "frame0", "on_screen_text", "delivery") if current[k]})

    state_path = os.path.join(out_dir, workspace.name("script-state.json"))
    previous = ""
    if os.path.isfile(state_path):
        try:
            with open(state_path, encoding="utf-8") as fh:
                rows = json.load(fh)
                workspace.check_choices(rows, "hooks")
                for row in rows:
                    # A file without "decided" has its favorite as chosen even when nobody picked it
                    if row.get("clip") == "hook" and row.get("chosen") and (
                            "decided" in row or str(row["chosen"]) != str(row.get("favorite"))):
                        previous = str(row["chosen"])
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            sys.exit(f"Cannot safely update {state_path}: {exc}")
    chosen = previous if any(h["id"] == previous for h in hooks) else original if decided else ""

    state = [{"clip": "hook", "favorite": original, "decided": decided, **({"chosen": chosen} if chosen else {}),
              "hooks": {h["id"]: {k: h.get(k, "") for k in ("line", "second", "template", "on_screen_text", "delivery")}
                        for h in hooks}}]
    write_atomic(state_path, json.dumps(state, ensure_ascii=False, indent=1) + "\n")

    data = {"title": script["title"], "status": script["status"], "date": script["date"], "original_id": original,
            "chosen_id": chosen, "current_hook": current, "rounds": rounds, "hooks": hooks,
            "concept": script["concept"], "spoken": script["spoken"], "words": script["words"],
            "clips": script["clips"], "unified_intro": script["unified_intro"], "beats": script["beats"],
            "hook_beat": script["hook_beat"], "captions": script["captions"] or captions,
            "youtube_title": script["youtube_title"] or youtube_title,
            "publication_date": script["publication_date"] or publication_date,
            "changes": script["changes"]}
    summary = " · ".join([x for x in (script["status"], script["words"]) if x]
                         + [fill(labels["hooks_count"], count=len(hooks))])
    link = (f'<a class="pv-btn pv-btn--sm" href="{html.escape(args.record_link)}">{html.escape(labels["record_mode"])}</a>'
            if args.record_link else "")
    render_page("review-script.html",
                {"TITLE": html.escape(script["title"]), "SUMMARY": html.escape(summary), "RECORD_LINK": link,
                 "DATA_JSON": script_json(data)},
                labels, os.path.join(out_dir, workspace.name("review-script.html")))


if __name__ == "__main__":
    main()
