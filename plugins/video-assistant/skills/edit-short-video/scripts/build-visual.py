"""Build a visual video from JSON. See references/visual-video/json-builder.md."""
import argparse
from html import escape
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

from edit_workspace import workspace

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/visual-video"
OVERLAP = {"behind": 15, "side": 21, "object": 21}
TICK = ('<span class="tick"><svg width="36" height="36" viewBox="0 0 36 36"><path d="M7 19 L15 27 L29 10" '
        'stroke="var(--on-accent)" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></span>')


def seconds(frames):
    return f"{frames / 30:.6f}"


def highlight(text):
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escape(text))


def timing(scenes, cut):
    if cut:
        words = [w for segment in cut["segments"] for w in segment["words"]]
        indexes = [s["word"] for s in scenes]
        if indexes[0] != 0 or indexes != sorted(set(indexes)):
            raise ValueError("Scene word indexes must increase from zero")
        if indexes[-1] >= len(words):
            raise ValueError("Scene word index exceeds the cut's word range")
        return [0] + [max(0, round((words[i]["t0"] - .3) * 30)) for i in indexes[1:]] + [round(cut["duration"] * 30)]
    frames = [0]
    for i, scene in enumerate(scenes):
        text = " ".join(str(scene[k]) for k in ("kicker", "pill", "text", "support", "note", "payoff") if scene.get(k))
        text = " ".join([text, *(map(str, scene["items"]) if scene.get("kind") == "check" else ())])
        words = re.findall(r"\w+(?:['’-]\w+)*", text)
        read = .3 * len(words)
        length = read + (.45 if i else 0) + (.8 if i == len(scenes)-1 else 0) + scene.get("visual", 0)
        frames.append(frames[-1] + math.ceil(30 * scene.get("seconds", length)))
    return frames


def music_entry(scenes, cut):
    """Under narration the bed enters on the first word after the hook: the word after the last of the hook's `times`,
    or, without them, the second scene's word."""
    words = [w for segment in cut["segments"] for w in segment["words"]]
    times = [float(t) for t in scenes[0].get("times", [])]
    if times:
        last = min(range(len(words)), key=lambda k: abs(words[k]["t0"] - max(times)))
        if last + 1 >= len(words):
            raise ValueError("The hook takes the whole narration: there is no line after it for the music")
        return words[last + 1]["t0"]
    if len(scenes) > 1:
        return words[scenes[1]["word"]]["t0"]
    raise ValueError("A narrated piece of one scene needs the hook's `times`, so the music enters after the hook")


def build(spec, out):
    scenes = spec["scenes"]
    if not scenes:
        raise ValueError("Provide at least one scene")
    for i, scene in enumerate(scenes):
        mode = scene.get("transition", "behind")
        if mode not in OVERLAP:
            raise ValueError(f"Unknown transition {mode}")
        if mode == "object" and (not i or not scene.get("image") or not scenes[i-1].get("image")):
            raise ValueError("An object transition needs an image on both sides")
    cut = json.loads((out / workspace.name("cut.json")).read_text()) if spec.get("voice") else None
    if cut and not spec.get("captions"):
        raise ValueError("Narration needs captions with start, duration and text")
    starts = timing(scenes, cut)
    total = seconds(starts[-1])
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    def media(source, folder, key):
        src = workspace.ROOT / source
        dest = assets / folder / (key + src.suffix)
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, dest)
        return escape(dest.relative_to(out).as_posix())

    parts = []
    for i, scene in enumerate(scenes):
        start, end = starts[i:i+2]
        if end <= start or not scene["text"].strip():
            raise ValueError(f"Invalid length or text in scene {i+1}")
        mode = scene.get("transition", "behind")
        overlap = OVERLAP[scenes[i+1].get("transition", "behind")] if i+1 < len(scenes) else 0
        word = f' data-word="{int(scene["word"])}"' if cut else ""
        parts.append(f'<div id="s{i+1}" class="scene clip" data-start="{seconds(start)}" '
                     f'data-duration="{seconds(end-start+overlap)}" data-track-index="{3-i%2}" '
                     f'data-visual-seconds="{float(scene.get("visual", 0))}" data-transition="{mode}"{word} data-hold>'
                     '<div class="stage">')
        times = " ".join(str(float(t)) for t in scene.get("times", []))
        for label in ("kicker", "pill"):
            if scene.get(label):
                parts.append(f'<div class="{label} read">{escape(scene[label])}</div>')
        title = escape(scene["text"])
        if scene.get("emphasis"):
            phrase = escape(scene["emphasis"])
            title = title.replace(phrase, f"<em>{phrase}</em>", 1)
        parts.append(f'<h1 class="headline read words" data-times="{times}">{title}</h1>')
        for label in ("support", "note", "payoff"):
            if scene.get(label):
                parts.append(f'<div class="{label} read">{highlight(scene[label])}</div>')
        kind = scene.get("kind", "image" if scene.get("image") else None)
        lead = f'id="s{i+1}-lead" data-act="{float(scene.get("act", .6))}"'
        if kind in ("image", "window", "video"):
            if kind == "video":
                src = media(scene["video"], "video", f"s{i+1}")
                content = (f'<video id="broll-{i}" src="{src}" muted playsinline data-has-audio="false" '
                           f'data-volume="0" data-track-index="{6+i%2}" data-start="{seconds(start)}" '
                           f'data-duration="{seconds(end-start+overlap)}"></video>')
            else:
                src = media(scene["image"], "images", f"s{i+1}")
                content = f'<img src="{src}">'
            bar = ('<div class="bar"><i></i><i></i><i></i><span>' + escape(scene.get("label", "")) +
                   '</span></div>') if kind == "window" else ""
            style = "win" if bar else "media"
            parts.append(f'<div {lead} class="shot lead {style}">{bar}<div class="shot-in">{content}</div></div>')
        elif kind == "zoom":
            box = [float(n) for n in scene["box"]]
            if len(box) != 4 or min(box) < 0 or not box[2] or not box[3] or box[0] + box[2] > 100 or box[1] + box[3] > 100:
                raise ValueError(f"Scene {i+1}: box is [x, y, width, height] in percent of the image")
            src = media(scene["image"], "images", f"s{i+1}")
            parts.append(f'<div {lead} class="win shot lead" data-kind="zoom" data-box="{" ".join(f"{n:g}" for n in box)}">'
                         f'<div class="shot-in"><img src="{src}"></div></div>')
        elif kind == "strike":
            parts.append(f'<div {lead} class="lead strike" data-kind="strike">{escape(scene["label"])}<i></i></div>')
        elif kind == "check":
            steps = "".join(f'<div class="step">{TICK}{escape(str(item))}</div>' for item in scene["items"])
            parts.append(f'<div {lead} class="lead steps read" data-kind="check">{steps}</div>')
        elif kind == "fill":
            value = float(scene["value"])
            if not 0 <= value <= 1:
                raise ValueError(f"Scene {i+1}: value goes from 0 to 1")
            ends = "".join(f"<span>{escape(str(end))}</span>" for end in scene.get("ends", []))
            parts.append(f'<div {lead} class="lead meter" data-kind="fill" data-value="{value:g}"><div class="track"><i></i></div>'
                         f'<div class="ends">{ends}</div></div>')
        elif kind == "lock":
            parts.append(f'<div {lead} class="lead lock" data-kind="lock"><i></i><b></b></div>')
        elif kind in ("calendar", "count"):
            value = int(scene["day" if kind == "calendar" else "to"])
            style = "calendar" if kind == "calendar" else "figure"
            parts.append(f'<div {lead} class="lead {style}" data-kind="{kind}" data-from="{int(scene.get("from", 1))}" '
                         f'data-to="{value}"><span>{escape(scene.get("month", ""))}</span><div class="num">{value}</div></div>')
        elif kind == "icon":
            src = media(scene["icon"], "images", f"s{i+1}")
            parts.append(f'<div {lead} class="lead icon" data-kind="icon" style="mask-image:url(&quot;{src}&quot;)"></div>')
        elif kind:
            raise ValueError(f"Unknown scene kind {kind}")
        parts.append('</div></div>')
    if cut:
        if not (out / "voice.wav").is_file():
            raise ValueError("Build voice.wav first")
        parts.append(f'<audio id="voice" src="voice.wav" data-start="0" data-duration="{total}" data-track-index="1" data-volume="1"></audio>')
        for i, cap in enumerate(spec["captions"]):
            parts.append(f'<div id="cap-{i}" class="cap clip" data-start="{float(cap["start"])}" '
                         f'data-duration="{float(cap["duration"])}" data-track-index="4">{highlight(cap["text"])}</div>')
    elif not spec.get("music"):
        raise ValueError("A video without narration needs a music bed")
    if spec.get("music"):
        src = "assets/music/bed.wav"
        (assets / "music").mkdir(exist_ok=True)
        # under narration the bed enters after the hook, 17 dB under the voice at -14 LUFS (visual-system/sound.md)
        entry = round(music_entry(scenes, cut), 3) if cut else 0
        length = f"{float(total) - entry:.3f}"
        fade = min(float(length) / 2, 3 if spec.get("loop") else 2)
        track = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                      str(workspace.ROOT / spec["music"])], capture_output=True, text=True, check=True).stdout)
        if track < float(length):
            raise ValueError(f"The music lasts {track:.1f} s and the piece needs {length} s: lengthen it first "
                             "with music-loop.py of find-video-audio, or choose a longer track")
        target = float(spec.get("lufs", -31 if cut else -17))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", length,
                        "-i", str(workspace.ROOT / spec["music"]), "-af",
                        f"loudnorm=I={target}:TP=-3:LRA=11,afade=in:d=0.3,afade=out:st={float(length)-fade}:d={fade}",
                        "-ar", "48000", "-ac", "2", str(out / src)], check=True)
        parts.append(f'<audio id="music" src="{src}" data-start="{entry:g}" data-duration="{length}" data-track-index="10" data-volume="{float(spec.get("volume", 1))}"></audio>')
    for i, cue in enumerate(spec.get("sounds", [])):
        if not 1 <= cue["scene"] <= len(scenes):
            raise ValueError("Sound scene numbers start at 1 and must exist")
        src = media(cue["file"], "sfx", f"cue-{i}")
        start = max(0, starts[cue["scene"]-1] / 30 + cue.get("offset", 0))
        prefix = "s-cut" if cue.get("cut", cue.get("offset", 0) == 0) else "sfx"
        parts.append(f'<audio id="{prefix}-{i}" src="{src}" data-start="{start}" data-duration="{float(cue["duration"])}" '
                     f'data-track-index="{11+i}" data-volume="{float(cue.get("volume", 1))}"></audio>')

    page = (TEMPLATE / "index.html").read_text()
    head, _, tail = page.split("<!-- scenes -->")
    for element in ("root", "backdrop"):
        pattern = rf'(<div\b(?=[^>]*\bid="{element}")[^>]*\bdata-duration=")[^"]*"'
        head, count = re.subn(pattern, lambda m: m[1] + total + '"', head)
        if count != 1:
            raise ValueError(f"Expected one duration on #{element} in the template")
    if cut:
        head = head.replace('id="root"', 'id="root" class="voiced"')
    tokens = workspace.resource("tokens", TEMPLATE / "assets/brand.css")
    fonts = workspace.fonts()
    # The template links the copied font sheet directly. Drop its old relative import.
    def font_import(match):
        if (tokens.parent / match[1]).resolve() == fonts.resolve():
            return ""
        return match[0]

    css = re.sub(r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)["']?\s*\)?\s*;""",
                 font_import, tokens.read_text(), flags=re.I)
    (assets / "brand.css").write_text(css + workspace.aliases())
    if fonts.is_file():
        target = assets / "fonts"
        target.mkdir(exist_ok=True)
        for font in fonts.parent.rglob("*"):
            if font.suffix.lower() in {".woff", ".woff2", ".ttf", ".otf"} and font.is_file() and not font.is_symlink():
                dest = target / font.relative_to(fonts.parent)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(font, dest)
        shutil.copyfile(fonts, target / "fonts.css")
    else:
        head = head.replace('<link rel="stylesheet" href="assets/fonts/fonts.css">', '')
    shutil.copyfile(TEMPLATE / "hyperframes.json", out / "hyperframes.json")
    (out / "index.html").write_text(head + "\n".join(parts) + tail)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    try:
        build(json.loads(args.spec.read_text()), args.project)
    except ValueError as exc:
        parser.error(str(exc))
