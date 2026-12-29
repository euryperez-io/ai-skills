"""Shared by review-script.py and record-script.py: reads script.md and hooks.md, holds the pages' texts and writes
the pages.

script.md and hooks.md have their headings, field names and column names in the user's language. Map headings and
labels in the workspace's video-assistant.json under fields. Match recording headers by label in any order. The alternatives of hooks.md are the
table of recommend-video-hook, # | Hook | Type | First frame | What they get | On-screen text | Score, whose
columns are found by their name. Older files also open: a numbered list, `1. ★ **"<spoken line>"** 15/16` with its
`- Label: value` lines below, or the table # | Template | What stops the scroll | Spoken line | Second line | Frame 0 |
On-screen text | Score.

A code block inside a beat of the unified script (a prompt, a command) is shown whole, line by line. Four more sections
of script.md are optional: the caption, the title for YouTube, the publication date and the table of what changes from
the approved text. The caption, the title and the date that script.md does not have are read from piece.md, where each
channel keeps its own.

The pages' own texts are LABELS, in English. To show them in the user's language, a JSON file with the keys to replace
(any subset of LABELS, plus "lang" for the page language) goes in `paths.scriptLabels` of video-assistant.json, for every
piece, or in labels.json in the pages' folder (social/<piece>/edit/script/), for that piece, which wins; both pages read
them. Placeholders in braces ({id}, {count}...) are filled in by the script or the page.
"""
import html
import json
import os
import re
import sys
import textwrap
from pathlib import Path

shared = Path(__file__).resolve().parents[2] / "analyze-video/scripts"
if (shared / "video_context.py").is_file():
    sys.path.insert(0, str(shared))
    import video_context as workspace
elif "-h" in sys.argv or "--help" in sys.argv:
    class HelpDefaults:
        @staticmethod
        def field(key):
            return key

    workspace = HelpDefaults()
else:
    sys.exit("Missing video_context.py: install the analyze-video skill next to this one")

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES = os.path.join(HERE, "../../analyze-video/assets/preview-base.css")

def labels_for(*keys):
    return {workspace.field(key).lower() for key in keys}


SECTIONS = {
    "plan": labels_for("Agreed plan"),
    "concept": labels_for("Concept"),
    "hook": labels_for("Hook"),
    "spoken": labels_for("Spoken script"),
    "recording": labels_for("For recording"),
    "unified": labels_for("Unified script"),
    "caption": labels_for("Caption", "Proposed caption"),
    "youtube_title": labels_for("YouTube title"),
    "date": labels_for("Date", "Publication date"),
    "changes": labels_for("Changes"),
    "review": labels_for("Effectiveness review"),
}

# A closed code block: its fence, and its lines as they are written
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})[^\n`]*\n(.*?)^[ \t]*\1[ \t]*$", re.M | re.S)

FIELDS = {
    "status": labels_for("Status"),
    "date": labels_for("Date"),
    "template": labels_for("Template", "Type", "Hook type"),
    "line": labels_for("Spoken line", "Line"),
    "second": labels_for("Second line", "Second sentence"),
    "frame0": labels_for("First frame", "Frame 0"),
    "on_screen_text": labels_for("On-screen text", "On screen text"),
    "delivery": labels_for("Delivery"),
    "why": labels_for("Why this one", "Why not"),
    "lever": labels_for("Stops the scroll", "What stops the scroll"),
    "points": labels_for("Points"),
    "gets": labels_for("What they get"),
    "question": labels_for("The question it leaves", "Question it leaves"),
    "say": labels_for("Say", "Voice-over", "Voice over"),
    "on_screen": labels_for("On screen"),
    "sound": labels_for("Sound"),
    "words": labels_for("Words", "Total words"),
    "offer": labels_for("Offer"),
    "list": labels_for("List"),
    "reader": labels_for("New reader"),
}

# Columns of the table of hooks, besides the fields above
HOOK_COLUMNS = {"hook": labels_for("Hook"), "score": labels_for("Score"), "why": labels_for("Why", "Why this one"),
                **{k: FIELDS[k] for k in ("template", "frame0", "on_screen_text", "gets", "question")}}

NONE_WORDS = labels_for("none") | {"—", "–", "-"}
OPEN_WORDS = rf"\b{re.escape(workspace.field('open'))}\b"
QUOTED = re.compile(r'["“«]([^"“”«»]+)["”»]')
LIST_POINT = re.compile(r'(\d+)[.)]\s*["“«]([^"“”«»]+)["”»](?:\s*/\s*["“«]([^"“”«»]+)["”»])?')
CLOSED_CUES = labels_for("closes", "closed")
ROUND_WORDS = rf"\b{re.escape(workspace.field('Round'))}\s+(\d+)\s*(?::\s*(.+))?"
CHOSEN_WORDS = rf"\b{re.escape(workspace.field('chosen'))}\b\D*?(\d+)"

LABELS = {
    "lang": "en",
    # Review page
    "review_heading": "Script review",
    "record_mode": "Recording mode →",
    "connecting": "Connecting…",
    "error_banner": "The hook could not be saved on the server.",
    "retry_saving": "Retry saving",
    "retry": "Retry",
    "script_index": "Script index",
    "review": "Review",
    "chosen_hook": "Chosen hook",
    "hook_alternatives": "Hook alternatives",
    "script": "Script",
    "jump": "Jump to a section",
    "hook": "Hook",
    "chosen": "Chosen",
    "alternatives": "Alternatives",
    "full": "Full",
    "back_to_original": "Back to the original",
    "hooks_considered": "Hooks considered",
    "compare_title": "Compare and change the hook",
    "sort_hooks": "Sort hooks",
    "original_order": "Original order",
    "best_score": "Best score",
    "filter_round": "Filter by round",
    "full_script": "Full script",
    "full_script_title": "Read in context with the hook in view",
    "script_view": "Script view",
    "unified": "Unified",
    "voice_only": "Voice only",
    "for_recording": "For recording",
    "concept": "Concept",
    "summary": "Summary",
    "hide": "Hide",
    "copy_choice": "Copy choice",
    "copied": "Copied ✓",
    "summary_label": "Summary of the chosen hook",
    "hook_n": "Hook #{id}",
    "saving_hook": "Saving hook #{id}…",
    "saving": "Saving…",
    "saved_hook": "Saved · Hook #{id}",
    "saved_short": "Saved · #{id}",
    "save_failed": "Could not save hook #{id}: {reason}",
    "network_error": "Network error",
    "not_saved": "Not saved",
    "no_server": "no connection to the server",
    "recommended": "Recommended",
    "score": "Score",
    "lever": "Lever",
    "points": "Points",
    "gets": "What they get",
    "question": "The question it leaves",
    "template": "Type",
    "on_screen_text": "On-screen text",
    "frame0": "Frame 0",
    "why": "Why",
    "delivery": "Delivery",
    "round": "Round",
    "round_n": "Round {n}",
    "all": "All ({count})",
    "preview_with": "Preview with hook #{id} (the script has #{original}).",
    "preview_beat": "Only “{beat}” changes here: the rest is still written for #{original}.",
    "preview_no_beat": "No part of the script repeats the hook, so the script stays as written.",
    "alternatives_one": "· {count} alternative",
    "alternatives_many": "· {count} alternatives",
    "hooks_count": "{count} hooks",
    "context": "Context:",
    "recommendation": "Recommendation:",
    "no_alternatives": "hooks.md has no alternatives for this piece yet.",
    "clips_count": "{count} clips",
    "beat": "Beat",
    "preview_badge": "Preview #{id}",
    "on_screen": "On screen",
    "sound": "Sound",
    "text": "Text",
    "clip": "Clip",
    "part": "Part",
    "sentence": "Sentence",
    "speaker": "Presenter",
    "how_to_say": "How to say it",
    "no_recording_table": "This script has no \"For recording\" table yet.",
    "no_concept": "This script has no concept section.",
    "autosave_ready": "Autosave ready",
    "state_failed": "Could not read the server's state · use \"Copy choice\"",
    "offline": "Offline",
    "local_file": "Local file · use \"Copy choice\"",
    "summary_text": "Chosen hook: #{id} · \"{line}\"",
    "summary_none": "No hook chosen yet. Recommended: #{id} · \"{line}\"",
    "none_chosen": "No hook chosen yet",
    "publication": "Publication",
    "publication_title": "What goes with the video",
    "caption": "Caption",
    "youtube_title": "YouTube title",
    "date": "Date",
    "changes": "Changes",
    "changes_title": "What changes from the approved text",
    # Recording page
    "read_script": "← Script",
    "record_heading": "Record",
    "text_size": "Text size",
    "smaller_text": "Smaller text",
    "larger_text": "Larger text",
    "notes": "Notes",
    "notes_title": "Show or hide the delivery notes (N)",
    "mirror": "Mirror",
    "mirror_title": "Mirror for a teleprompter (M)",
    "fullscreen": "Full screen",
    "fullscreen_title": "Full screen (F)",
    "list": "List",
    "screen_on": "Screen on",
    "open_continues": "Open · continues",
    "recorded": "Recorded",
    "recorded_check": "✓ Recorded",
    "script_done": "Script done",
    "last_clip_done": "Last clip done!",
    "first_pending": "Go to the first pending",
    "back_to_first": "Back to the first clip",
    "next_aria": "Go to the next sentence",
    "next": "Next",
    "next_btn": "Next →",
    "next_key": "next",
    "prev_btn": "← Previous",
    "finish_btn": "Finish ✓",
    "start_over": "Start over",
    "or_clicker": "or clicker",
    "space": "Space",
    "mark_recorded": "mark recorded",
    "list_key": "list",
    "size_key": "size",
    "fullscreen_key": "full screen",
    "sentences_to_record": "Sentences to record ({count})",
    "sentence_list": "Sentence list",
    "close": "Close",
    "no_sentences": "This script has no sentences to record.",
    "recorded_count": "{done} / {total} recorded",
    "all_recorded": "All {total} clips are marked as recorded.",
    "some_recorded": "{done} of {total} clips marked as recorded ({left} pending).",
    "clip_n": "Clip {clip}",
    "last_clip": "Last clip",
    "last_clip_tip": "When you finish, hold still looking at the camera for a second.",
    "hook_changed": "#{chosen}, chosen in the review (the script still has #{favorite})",
    "pause_note": "Pause {seconds} s looking at the camera at the end.",
    "hold_note": "Hold {seconds} s looking at the camera.",
    "end_gesture_note": "End with the closing gesture.",
}


def load_labels(out_dir):
    """The pages' texts: LABELS, then the workspace's file, then the labels.json of the piece."""
    labels = dict(LABELS)
    paths = [os.path.join(out_dir, workspace.name("labels.json"))]
    shared_labels = workspace.CONFIG.get("paths", {}).get("scriptLabels")
    if shared_labels:
        paths.insert(0, str(workspace.ROOT / shared_labels))
        if not os.path.isfile(paths[0]):
            sys.exit(f"{paths[0]} is missing: it is paths.scriptLabels in video-assistant.json")
    for path in filter(os.path.isfile, paths):
        try:
            with open(path, encoding="utf-8") as fh:
                custom = json.load(fh)
        except ValueError as e:
            sys.exit(f"{path} is not valid JSON: {e}")
        if not isinstance(custom, dict):
            sys.exit(f"{path} is not a JSON object of texts")
        unknown = sorted(set(custom) - set(LABELS))
        if unknown:
            print(f"Warning: {os.path.basename(path)} has keys these pages do not use, and they are ignored: "
                  f"{', '.join(unknown)}", file=sys.stderr)
        labels.update({k: str(v) for k, v in custom.items() if k in LABELS})
    return labels


def fill(text, **values):
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write_atomic(path, text):
    """Replaces the file whole (temporary file and rename): the server may be reading or saving it."""
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def render_page(template_name, values, labels, out_path):
    """Fills {{NAME}} and {{L.key}} in one pass (text inside a value is never replaced) and writes the page."""
    if not os.path.isfile(STYLES):
        sys.exit(f"{STYLES} is missing: install the analyze-video skill next to this one (the pages take their styles "
                 "from it and are served by its serve-choice-page.py)")
    page = read(os.path.join(HERE, "../assets", template_name))
    page = page.replace('fetch("script-state.json",', 'fetch(' + script_json(workspace.name("script-state.json")) + ',')
    values = dict(values, **workspace.page_values(), LABELS_JSON=script_json(labels), HOOK_LABEL=script_json(workspace.field("Hook")))
    values.update({"L." + k: html.escape(v) for k, v in labels.items()})
    placeholder = re.compile(r"\{\{([A-Za-z_.]+)\}\}")
    missing = sorted(set(placeholder.findall(page)) - set(values))
    if missing:
        sys.exit(f"assets/{template_name} has placeholders with no value: {', '.join(missing)}")
    write_atomic(out_path, placeholder.sub(lambda m: values[m.group(1)], page))
    print(out_path)


def script_json(data):
    # "</" escaped so a title or a sentence can never close the page's <script>
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def plain(s):
    """Drops the inline Markdown the page would show raw (**bold**, *italic*, `code`)."""
    s = re.sub(r"(?<![\w*])\*(?![\s*])([^*\n`]*[^*\s`])\*(?![\w*])", r"\1", (s or "").replace("**", ""))
    return re.sub(r"`([^`]*)`", r"\1", s).strip()


def unquote(s):
    s = plain(s)
    if len(s) >= 2 and (s[0], s[-1]) in (('"', '"'), ("«", "»"), ("“", "”")):
        s = s[1:-1].strip()
    return s


def second_line(s):
    """A second line written as "none" or a dash means there is none."""
    s = unquote(s)
    return "" if not s or s.lower().split(" ")[0].rstrip(".,;:") in NONE_WORDS else s


def heading_key(heading):
    """Canonical name of a level-2 heading of script.md, or None."""
    h = re.sub(r"\s*\(.*\)\s*$", "", plain(heading)).strip().rstrip(":").lower()
    for key, names in SECTIONS.items():
        if h in names:
            return key
    return None


def field(line):
    """("key", "value") of a "- Label: value" line (also "**Label:** value"), with the canonical key, or None."""
    s = line.strip()
    if s.startswith(("- ", "* ")):
        s = s[2:]
    s = s.replace("**", "")
    if ":" not in s:
        return None
    k, v = s.split(":", 1)
    k = k.strip().lower()
    for key, names in FIELDS.items():
        if k in names:
            return key, v.strip()
    return None


def chunks(text):
    """[(is a block, text), ...] in order: each closed code block, line by line, and what is written between them."""
    out, at = [], 0
    for m in FENCE.finditer(text):
        out += [(False, text[at:m.start()]), (True, textwrap.dedent(m.group(2)).strip("\n"))]
        at = m.end()
    return [(block, body) for block, body in out + [(False, text[at:])] if body.strip()]


def parts(text):
    """[{"block", "text"}, ...]: the paragraphs of a section and its code blocks, which keep their lines."""
    out = []
    for block, body in chunks(text):
        for piece in [body] if block else re.split(r"\n\s*\n", body):
            if piece.strip():
                out.append({"block": block, "text": piece if block else plain(piece)})
    return out


def split_h2(text):
    """(header, [(heading, body), ...]) split on the level-2 headings, never on a line inside a code block."""
    head, sections, current, buf = [], [], None, []
    text = text.replace("\r\n", "\n")
    inside = {n for m in FENCE.finditer(text) for n in range(text.count("\n", 0, m.start()), text.count("\n", 0, m.end()) + 1)}
    for n, ln in enumerate(text.split("\n")):
        if ln.startswith("## ") and n not in inside:
            if current is None:
                head = buf
            else:
                sections.append((current, "\n".join(buf).strip()))
            current, buf = ln[3:].strip(), []
        else:
            buf.append(ln)
    if current is None:
        head = buf
    else:
        sections.append((current, "\n".join(buf).strip()))
    return "\n".join(head).strip(), sections


def table(text):
    """(headers, rows as lists of cells) of the first Markdown table in text."""
    headers, rows = None, []
    for ln in text.splitlines():
        s = ln.strip()
        if not (s.startswith("|") and s.endswith("|")):
            if headers and rows:
                break
            continue
        cells = [c.strip() for c in s[1:-1].split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells):
            continue
        if headers is None:
            headers = cells
        else:
            rows.append(cells + [""] * (len(headers) - len(cells)))
    return headers or [], rows


def listed_hooks(text):
    """The hooks of a numbered list: `1. ★ **"<line>"** 15/16` and, below it, its `- Label: value` lines."""
    out = []
    for ln in text.splitlines():
        m = re.match(r"^(\d+)[.)]\s+(.+)$", ln)
        if m:
            score = re.search(r"\b(\d+)\s*/\s*\d+", m.group(2).rsplit("**", 1)[-1])
            bold = re.search(r"\*\*(.+?)\*\*", m.group(2))
            out.append({"id": m.group(1), "recommended": "★" in m.group(2), "score": score.group(1) if score else "",
                        "line": unquote(bold.group(1) if bold else m.group(2).replace("★", ""))})
        elif out and ln.strip() and ln[0].isspace():
            f = field(ln)
            if f and f[0] in ("template", "lever", "second", "frame0", "on_screen_text", "delivery", "why", "points"):
                out[-1][f[0]] = second_line(f[1]) if f[0] == "second" else plain(f[1])
    return [h for h in out if any(k in h for k in ("template", "frame0", "on_screen_text"))]


def tabled_hooks(headers, rows):
    """The hooks of the table of recommend-video-hook: `**"<line>"** / <second line>` in the Hook column."""
    names = [plain(h).lower() for h in headers]
    at = {key: names.index(label) for key, labels in HOOK_COLUMNS.items() for label in labels if label in names}
    if "hook" not in at:
        return []
    out = []
    for r in rows:
        cell = r[at["hook"]]
        bold = re.match(r"\*\*(.+?)\*\*\s*/?\s*(.*)$", cell)
        line, _, second = (bold.group(1), "", bold.group(2)) if bold else cell.partition(" / ")
        score = re.search(r"\d+", r[at["score"]]) if "score" in at else None
        out.append({"id": re.sub(r"[^0-9A-Za-z_-]", "", r[0]) or str(len(out) + 1), "recommended": "★" in r[0],
                    "line": unquote(line), "second": second_line(second), "score": score.group(0) if score else "",
                    **{k: plain(r[at[k]]) for k in ("template", "frame0", "on_screen_text", "gets", "question", "why") if k in at}})
    return out


def is_none(value):
    """A field written as "none" or a dash."""
    return plain(value).lower().split(" ")[0].rstrip(".,;:") in NONE_WORDS | {""}


def is_open(how):
    return bool(re.search(OPEN_WORDS, how or "", re.I))


def without_closed_cue(how):
    """How to say it without a sentence that only says that the voice closes: every sentence does unless it is open."""
    kept = [s for s in re.split(r"(?<=[.!?;])\s+", how) if s.strip(" .;").lower() not in CLOSED_CUES]
    return " ".join(kept).strip(" ;")


def hook_line(value):
    """(template, spoken line) of the value of a "- Hook: <code> <template name>: "<spoken line>"" line."""
    m = re.match(r"^(.*?)\s*:?\s*[\"“«](.+)[\"”»]\s*\.?$", plain(value))
    if m:
        return m.group(1).strip().rstrip(":").strip(), m.group(2).strip()
    return "", unquote(value)


def norm(s):
    return re.sub(r"[\W_]+", " ", (s or "").lower()).strip()


def said_first(entry, text):
    """Where the words of entry open a sentence of text: how many words come before it, or None."""
    text = text or ""
    for start in [0] + [m.end() for m in re.finditer(r"[.!?:;…][\"”»)]*\s+", text)]:
        if f"{norm(text[start:])} ".startswith(f"{norm(entry)} "):
            return len(norm(text[:start]).split())
    return None


def check_promises(script):
    """(missing, failures) of what the "Concept" section declares: `- Offer:`, what the close offers, and `- List:`, the
    points of a list. missing has the fields the script does not declare or leaves empty; failures, what the script does not keep."""
    missing = [key for key in ("offer", "list") if not script[key]]
    failures, beats = [], script["beats"]
    declared = {key: script[key] for key in ("offer", "list") if script[key] and not is_none(script[key])}
    if missing and not declared:
        return missing, failures
    if declared and not beats:
        return missing, ["the unified script has no beats, so nothing says where each thing is presented"]
    voice = any(b["say"] and not is_none(b["say"]) for b in beats)
    heard = [b["say"] if voice else b["on_screen_text"] for b in beats]
    seen = [f"{b['on_screen']} {b['on_screen_text']} {' '.join(b['blocks'])}" for b in beats]
    cta = norm(workspace.field("CTA"))
    close = next((i for i, b in enumerate(beats) if cta in norm(b["name"]).split()), len(beats) - 1)
    answers = 0

    if "offer" in declared:
        answers += 1
        name = QUOTED.search(declared["offer"])
        if not name:
            failures.append('the offer has no name in quotes: write - Offer: "<name, as it is said>": <what it is for>')
        elif not any(norm(name.group(1)) in norm(text) for text in heard[:close]):
            failures.append(f'the close offers "{name.group(1)}" and no beat before "{beats[close]["name"]}" names it: '
                            "present it earlier, with its name and what it is for")

    points = [(int(n), said, shown or said) for n, said, shown in LIST_POINT.findall(declared.get("list", ""))]
    answers += len(points)
    if "list" in declared and [n for n, _, _ in points] != list(range(1, max(len(points), 2) + 1)):
        failures.append('the list is not written as 1. "<as it is said>" / "<as it is on screen>"; 2. …, in order and with '
                        "every point")
    at = 0
    for n, said, shown in points:
        name = norm(re.sub(rf"\b0*{n}\b", " ", shown, count=1))
        if name == norm(shown) or not name:
            failures.append(f'point {n}: its on-screen text "{shown}" needs the number and the name')
        if voice and norm(said) == name:
            failures.append(f'point {n}: "{said}" is said without its number')
        found = next(((i, said_first(said, heard[i])) for i in range(at, close) if said_first(said, heard[i]) is not None), None)
        if not found:
            failures.append(f'point {n}: no sentence opens with "{said}" after the point before it and before the close')
            continue
        at, before = found
        earlier = any(said_first(other, heard[at]) is not None for k, other, _ in points if k < n)
        if before and not earlier:
            failures.append(f'point {n}: "{beats[at]["name"]}" has {before} words before "{said}": the point is named first, '
                            "then its example")
        if norm(shown) not in norm(seen[at]):
            failures.append(f'point {n}: "{shown}" is not in the on-screen text of "{beats[at]["name"]}"')

    if len(QUOTED.findall(script["reader"])) < max(answers, 1):
        wanted = f"{answers} answers in quotes, one for each point and one for the offer" if answers else "the idea in quotes, in their words"
        failures.append(f"the effectiveness review has no `- New reader:` line with {wanted}: have someone new read it "
                        "(check-script.py --reader)")
    return missing, failures


def parse_script(path):
    """Everything the pages show from script.md."""
    head, sections = split_h2(read(path))
    out = {"title": os.path.basename(os.path.dirname(os.path.abspath(path))), "status": "", "date": "", "concept": [],
           "hook": {"id": "current", "line": "", "second": "", "template": "", "frame0": "", "on_screen_text": "",
                    "delivery": ""},
           "hook_id_hint": "", "spoken": [], "words": "", "notes": [], "clips": [], "unified_intro": "", "beats": [],
           "hook_beat": -1, "captions": [], "youtube_title": [], "publication_date": [], "changes": {},
           "offer": None, "list": None, "reader": ""}
    for ln in head.splitlines():
        if ln.startswith("# "):
            out["title"] = ln[2:].strip()
        f = field(ln)
        if f and f[0] in ("status", "date") and not out[f[0]]:
            out[f[0]] = plain(f[1]).split(". ")[0].rstrip(".")
    sec = {}
    for h, body in sections:
        key = heading_key(h)
        if key and key not in sec:
            sec[key] = body

    for ln in sec.get("concept", "").splitlines():
        if ln.strip().startswith(("- ", "* ")):
            out["concept"].append(plain(ln.strip()[2:]))
        elif out["concept"] and ln.strip() and ln[0].isspace():    # a line that goes on, such as the points of a list
            out["concept"][-1] += " " + plain(ln)
    for ln in out["concept"]:
        f = field(ln)
        if f and f[0] in ("offer", "list"):
            out[f[0]] = f[1]
    for ln in sec.get("review", "").splitlines():
        f = field(ln)
        if f and f[0] == "reader":
            out["reader"] += " " + f[1]

    hook = out["hook"]
    for ln in sec.get("hook", "").splitlines():
        s = ln.strip()
        if re.match(rf"^[-*]\s*(\*\*)?{re.escape(workspace.field('Hook'))}(\*\*)?\s*:", s, re.I) and not hook["line"]:
            hook["template"], hook["line"] = hook_line(s.split(":", 1)[1])
            continue
        f = field(s)
        if not f:
            continue
        key, v = f
        if key == "line" and not hook["line"]:
            hook["line"] = unquote(v)
        elif key == "second":
            hook["second"] = second_line(v)
        elif key == "template" and not hook["template"]:
            hook["template"] = plain(v).rstrip(".")
        elif key in ("frame0", "on_screen_text", "delivery"):
            hook[key] = plain(v)

    for block in re.split(r"\n\s*\n", sec.get("spoken", "")):
        b = block.strip()
        if not b:
            continue
        f = field(b)
        if f and f[0] == "words":
            out["words"] = plain(b.lstrip("-* ")).split(". ")[0].rstrip(".")
            continue
        m = re.match(r"^\[([^\]]+)\]\s*(.+)$", b, re.S)
        text = plain(re.sub(r"\s+", " ", m.group(2) if m else b))
        out["spoken"].append({"tag": m.group(1).strip() if m else "", "text": text})

    rec = sec.get("recording", "")
    headers, rows = table(rec)
    for ln in rec.splitlines():
        s = ln.strip()
        if s.startswith("|"):
            break
        if s:
            out["notes"].append(plain(s.lstrip("-* ")))
    columns = {plain(h).lower(): i for i, h in enumerate(headers)}

    def cell(row, *keys):
        for key in keys:
            i = columns.get(workspace.field(key).lower())
            if i is not None and i < len(row):
                return plain(row[i])
        return ""

    for row in rows:
        sentence = cell(row, "Sentence")
        if sentence:
            how = cell(row, "How to say it", "How")
            out["clips"].append({"clip": cell(row, "Clip") or f"{len(out['clips']) + 1:02d}",
                                 "part": cell(row, "Part"), "speaker": cell(row, "Presenter", "Speaker", "Who"),
                                 "sentence": sentence, "how": without_closed_cue(how), "open": is_open(how)})

    beat = None
    lines = []
    for block, body in chunks(sec.get("unified", "")):
        lines += [(True, body)] if block else [(False, ln) for ln in body.splitlines()]
    for block, ln in lines:
        s = ln.strip()
        if not s:
            continue
        if block and beat is not None:
            beat["blocks"].append(ln)
            continue
        m = re.match(r"^(?:\*\*([^*]+?)\*\*|#{3,4}\s+(.+?))$", s)
        if m:
            name = (m.group(1) or m.group(2)).strip()
            t = re.match(r"^(.*?)\s*\(([^)]+)\)$", name)
            beat = {"name": t.group(1).strip() if t else name, "time": t.group(2).strip() if t else "",
                    "say": "", "on_screen": "", "on_screen_text": "", "sound": "", "blocks": []}
            out["beats"].append(beat)
            continue
        if beat is None:
            out["unified_intro"] = (out["unified_intro"] + " " + plain(s.lstrip("-* "))).strip()
            continue
        f = field(s)
        if f and f[0] in ("say", "on_screen", "on_screen_text", "sound"):
            beat[f[0]] = unquote(f[1]) if f[0] == "say" else plain(f[1])

    # The beat that opens with the hook: the first one, by its name, or else the one that says or shows its line
    line, label = norm(hook["line"]), workspace.field("Hook").lower()
    if out["beats"] and re.sub(r"^\d+[.)]\s*", "", out["beats"][0]["name"]).lower().startswith(label):
        out["hook_beat"] = 0
    elif line:
        out["hook_beat"] = next((i for i, b in enumerate(out["beats"])
                                 if line in norm(b["say"]) or line in norm(b["on_screen_text"])), -1)

    if parts(sec.get("caption", "")):
        out["captions"] = [{"channels": "", "parts": parts(sec["caption"])}]
    out["youtube_title"] = parts(sec.get("youtube_title", ""))
    out["publication_date"] = parts(sec.get("date", ""))
    headers, rows = table(sec.get("changes", ""))
    notes = parts("\n".join(ln for ln in sec.get("changes", "").splitlines() if not ln.strip().startswith("|")))
    if rows or notes:
        out["changes"] = {"notes": notes, "headers": [plain(h) for h in headers], "rows": [[plain(c) for c in r] for r in rows]}

    m = re.search(rf"{re.escape(workspace.field('Chosen hook'))}[^:\n]*:[^\d\n]*(\d+)", sec.get("plan", ""), re.I)
    if m:
        out["hook_id_hint"] = m.group(1)
    return out


def parse_piece(path):
    """(captions, YouTube title, dates) of piece.md: each different caption and date once, with the channels that carry it."""
    captions, title, dates = {}, [], {}
    if not os.path.isfile(path):
        return [], title, []
    caption_label, title_label, date_label = (re.escape(workspace.field(k)) for k in ("Caption", "Title", "Schedule"))
    for heading, body in split_h2(read(path))[1]:
        m = re.search(rf"^{caption_label}\b[^\n:]*:[ \t]*\n\s*?(?=^[ \t]*[`~]{{3}})", body, re.M)
        block = FENCE.match(body, m.end()) if m else None
        if block and block.group(2).strip():
            captions.setdefault(textwrap.dedent(block.group(2)).strip("\n"), []).append(plain(heading))
        m = re.search(rf"^[-*][ \t]*{title_label}\b[^\n:]*:[ \t]*(\S.*)$", body, re.M)
        if m and plain(heading).lower().startswith("youtube"):
            title = parts(m.group(1))
        m = re.search(rf"^[-*][ \t]*{date_label}[ \t]*:[ \t]*(\S.*)$", body, re.M)
        if m:
            dates.setdefault(plain(m.group(1)), []).append(plain(heading))
    return ([{"channels": " · ".join(c), "parts": [{"block": True, "text": text}]} for text, c in captions.items()], title,
            [{"block": False, "text": f"{' · '.join(c)}: {text}" if len(dates) > 1 else text} for text, c in dates.items()])


def parse_hooks(path, labels):
    """(chosen id, rounds, hooks) from hooks.md; ("", [], []) without it."""
    if not os.path.isfile(path):
        return "", [], []
    head, sections = split_h2(read(path))
    chosen, chosen_line = "", ""
    for ln in head.splitlines():
        f = field(ln)
        if f and f[0] == "status":
            m = re.search(CHOSEN_WORDS, f[1], re.I)
            if m:
                chosen = m.group(1)
        elif re.match(rf"^[-*]\s*(\*\*)?{re.escape(workspace.field('Hook'))}(\*\*)?\s*:", ln.strip(), re.I):
            chosen_line = hook_line(ln.split(":", 1)[1])[1]

    cards = {}
    for h, body in sections:
        m = re.match(r"^(\d+)\b", plain(h))
        if not m:
            continue
        info = {}
        for ln in body.splitlines():
            f = field(ln)
            if f and f[0] in ("delivery", "why"):
                info[f[0]] = plain(f[1])
        cards[m.group(1)] = info

    rounds, hooks = [], []
    for h_title, body in sections:
        headers, rows = table(body)
        listed = tabled_hooks(headers, rows)
        in_table = not listed and len(headers) >= 6 and headers[0].strip() == "#"
        if not in_table and not listed:
            listed = listed_hooks(body)
        if not in_table and not listed:
            continue
        n = len(rounds) + 1
        m = re.search(ROUND_WORDS, h_title, re.I)
        rid = f"round-{m.group(1) if m else n}"
        if any(r["id"] == rid for r in rounds):
            rid = f"round-{n}-{len(rounds)}"
        label = fill(labels["round_n"], n=m.group(1)) if m else labels["alternatives"]
        note, rec, seen_table = [], [], False
        for ln in body.splitlines():
            s = ln.strip()
            if s.startswith("|") or (listed and re.match(r"^\d+[.)]\s", ln)):
                seen_table = True
            elif s and not seen_table:
                note.append(s)
            elif s.startswith("★"):
                rec.append(plain(s.lstrip("★ ")))
        rounds.append({"id": rid, "label": label, "title": plain(h_title), "note": plain(" ".join(note)),
                       "recommendation": " ".join(rec), "count": len(rows) if in_table else len(listed)})
        for h in listed:
            hooks.append({"round_id": rid, "round_title": plain(h_title), "template": "", "lever": "", "second": "", "frame0": "",
                          "on_screen_text": "", "delivery": "", "why": "", "points": "", "gets": "", "question": "", **h,
                          "score_num": int(h["score"] or 0),
                          **{k: v for k, v in cards.get(h["id"], {}).items() if v}})
        if listed:
            continue
        full = len(headers) >= 8          # # | Template | Lever | Spoken line | Second line | Frame 0 | On-screen text | Score
        for r in rows:
            raw = r[0]
            hid = re.sub(r"[^0-9A-Za-z_-]", "", raw) or str(len(hooks) + 1)
            line, second = unquote(r[3]), (second_line(r[4]) if full else "")
            if not full and " / " in line:
                line, second = (x.strip() for x in line.split(" / ", 1))
            score_raw = r[7] if full else r[-1]
            score = re.search(r"\d+", score_raw or "")
            card = cards.get(hid, {})
            hooks.append({"id": hid, "round_id": rid, "round_title": plain(h_title), "recommended": "★" in raw,
                          "template": plain(r[1]), "lever": plain(r[2]), "line": line, "second": second,
                          "frame0": plain(r[5] if full else r[4]), "on_screen_text": plain(r[6]) if full else "",
                          "score": score.group(0) if score else "", "score_num": int(score.group(0)) if score else 0,
                          "delivery": card.get("delivery", ""), "why": card.get("why", ""), "points": ""})
    if not chosen and chosen_line:
        chosen = next((x["id"] for x in hooks if norm(x["line"]) == norm(chosen_line)), "")
    return chosen, rounds, hooks
