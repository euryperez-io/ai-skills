"""Texts of the choice page: the page's own and the ones the scripts write in it.

They are the LABELS below, in English. To show the page in the user's language, write <takes_dir>/labels.json with the
keys to replace (any subset of LABELS, plus "lang" for the page language) before running score-takes.py: it and cuts.py
save "reason" and "warning" into sentences.json with these texts. Words between braces are filled in by the scripts.
"""
import html, json, os, sys
import video_context as workspace

LABELS = {
    "lang": "en",
    "heading": "Choose takes",
    "favorite": "My favorite",
    "note": "Note",
    "take": "Take",
    "play": "Play {take}",
    "enlarge": "Enlarge {take}",
    "swipe": "{count} takes · swipe →",
    "discarded_one": "{count} discarded take (see why)",
    "discarded_many": "{count} discarded takes (see why)",
    "sentences_one": "{count} sentence",
    "sentences_many": "{count} sentences",
    "takes_one": "{count} take",
    "takes_many": "{count} takes",
    # reasons and warnings score-takes.py and cuts.py write into sentences.json
    "reason_exact": "says the exact sentence",
    "reason_faithful": "the most faithful to the sentence",
    "reason_no_stumbles": "no stumbles",
    "reason_expressive": "more expressive",
    "reason_energy": "more energy",
    "reason_closes": "closes the voice well",
    "reason_keeps_up": "keeps the voice up",
    "reason_balanced": "the most balanced",
    "reason_changes_word": "although it changes some word",
    "reason_best_exact": "the best exact one is {take}",
    "reason_holds_pause": "it is the one that holds the pause still",
    "reason_still_eyes": "keeps the eyes still at the end",
    "reason_by_voice": "{reason} (by voice it was {take})",
    "warning_no_pause": "no take holds the pause still: it is cut when the voice ends",
    "warning_eyes_all": "the eyes move before the last word ends in every take: the whole word is kept",
    "warning_eyes_favorite": "{take} moves the eyes at the end; the ones that do not sound worse",
    # the page
    "speed": "Playback speed",
    "connecting": "Connecting…",
    "banner": "A selection could not be saved on the server.",
    "retry_saving": "Retry saving",
    "sentences": "Sentences",
    "jump": "Jump to a sentence",
    "intro_title": "How to choose the takes",
    "intro": "Each sentence comes with my favorite marked, chosen for fluency, pauses, energy, pitch expressiveness and "
             "how the voice closes. Listen to two or three and change any you are not convinced by. From the local link "
             "each selection saves itself, and the page says \"Saved\" only once the server confirms it is on disk; if "
             "you opened the page as a file, press \"Copy choice\" when you finish and paste it to me in the chat.",
    "summary_toggle": "Summary",
    "hide": "Hide",
    "copy": "Copy choice",
    "copied": "Copied ✓",
    "your_choice": "Your choice",
    "enlarged": "Enlarged view",
    "close": "Close",
    "saving": "Saving…",
    "saving_clip": "Saving {clip} · {take}…",
    "saved": "Saved · {take}",
    "saved_clip": "Saved · {clip}: {take}",
    "error_clip": "Could not save {clip}: {reason}",
    "error_pending": "Could not save {clip} ({reason})",
    "not_saved": "Not saved",
    "network_error": "Network error",
    "no_server": "no connection with the server",
    "retry": "Retry",
    "autosave": "Autosave on",
    "restored": "Autosave on ({count} restored)",
    "not_saved_copy": "Could not read the saved choices · use \"Copy choice\"",
    "offline": "Local file · use \"Copy choice\"",
}
labels = dict(LABELS)


def load(takes_dir):
    """Take the texts of <takes_dir>/labels.json, when it exists."""
    path = os.path.join(takes_dir, workspace.name("labels.json"))
    if not os.path.exists(path):
        return
    custom = json.load(open(path, encoding="utf-8"))
    unknown = sorted(set(custom) - set(LABELS)) if isinstance(custom, dict) else ["(not an object)"]
    if unknown:
        sys.exit(f"{path}: unknown keys {', '.join(unknown)}. Valid keys: {', '.join(LABELS)}")
    labels.update({k: str(v) for k, v in custom.items()})


def label(name, **values):
    """Text <name>, with its placeholders filled in."""
    text = labels[name]
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def take_name(key):
    """Name shown for a take: the key "Take 4+5" of sentences.json with the page's word for "Take"."""
    return label("take") + key[len("Take"):]


def page_values():
    """The {{L.key}} placeholders of the page, and all its texts for its script."""
    values = {f"L.{k}": html.escape(v) for k, v in labels.items()}
    values["LABELS_JSON"] = json.dumps(labels, ensure_ascii=False).replace("</", "<\\/")
    return values
