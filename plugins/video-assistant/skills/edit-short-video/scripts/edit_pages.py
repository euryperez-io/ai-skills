"""What the review page and the b-roll page share: their texts, their template and the player they copy beside them."""
import hashlib
import html
import json
import os
import re
import shutil
import sys

from edit_workspace import workspace

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "../assets")
STYLES = os.path.join(HERE, "../../analyze-video/assets/preview-base.css")
PLAYER = os.path.join(ASSETS, "player")

# The texts of assets/player/player.js, in every page that uses it
PLAYER_LABELS = {
    "quality": "Quality",
    "automatic": "Automatic",
    "maximum": "Maximum",
    "ready": "Ready to play",
    "loading": "Loading…",
    "now_high": "You are watching the maximum quality, the same as the render to the eye",
    "now_medium": "You are watching the medium quality, a little more compressed",
    "now_light": "You are watching the light quality, too compressed to judge the detail",
    "now_auto": "Automatic quality. This browser does not say which one: set the maximum to judge the detail",
    "now_max": "You are watching the maximum quality, set by you",
    "now_file": "You are watching the render itself, without levels",
    "replaced": "There is a newer version: reload the page",
    "unsupported": "This browser cannot play the video",
}


def check_styles():
    if not os.path.isfile(STYLES):
        sys.exit("The page's styles are analyze-video's assets/preview-base.css: install the analyze-video skill of the "
                 "video-assistant plugin next to this one")


def load_labels(base_dir, defaults):
    """The page's texts, with the ones <base_dir>/labels.json replaces."""
    labels = dict(defaults)
    path = os.path.join(base_dir, workspace.name("labels.json"))
    if os.path.isfile(path):
        try:
            custom = json.load(open(path, encoding="utf-8"))
        except ValueError as e:
            sys.exit(f"{path} is not valid JSON: {e}")
        unknown = sorted(set(custom) - set(defaults)) if isinstance(custom, dict) else ["(not an object)"]
        if unknown:
            sys.exit(f"labels.json: unknown keys {', '.join(unknown)}. Valid keys: {', '.join(defaults)}")
        labels.update({k: str(v) for k, v in custom.items()})
    return labels


def copy_player(base_dir):
    """Leaves the player in <base_dir>/.player/, the only folder the server serves. Returns its <script> tags: the
    address of each file changes with its content, so the browser can keep it."""
    folder = os.path.join(base_dir, ".player")
    os.makedirs(folder, exist_ok=True)
    tags = []
    for name in sorted(os.listdir(PLAYER)):
        source = os.path.join(PLAYER, name)
        shutil.copyfile(source, os.path.join(folder, name))
        if name.endswith(".js"):
            version = hashlib.sha256(open(source, "rb").read()).hexdigest()[:12]
            tags.append(f'<script src=".player/{name}?v={version}" defer></script>')
    return "\n".join(tags)


def script_json(data):
    # "</" escaped so a title or note can never close the page's <script>
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def write_page(template, out, values, labels):
    """Fills assets/<template> and writes it whole: a page already open never reads half a file."""
    page = open(os.path.join(ASSETS, template), encoding="utf-8").read()
    values = {**workspace.page_values(), **values, "LABELS_JSON": script_json(labels)}
    values.update({"L." + k: html.escape(v) for k, v in labels.items()})
    placeholder = re.compile(r"\{\{([A-Za-z_.]+)\}\}")
    missing = sorted(set(placeholder.findall(page)) - set(values))
    if missing:
        sys.exit(f"assets/{template} has placeholders with no value: {', '.join(missing)}")
    page = placeholder.sub(lambda m: values[m.group(1)], page)      # one pass: text inside a value is never replaced
    with open(out + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(page)
    os.replace(out + ".tmp", out)
