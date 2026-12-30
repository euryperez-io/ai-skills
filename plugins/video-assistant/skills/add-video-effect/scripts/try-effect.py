#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "pillow", "scipy", "mediapipe<0.10.22", "uharfbuzz", "fonttools", "brotli", "skia-pathops"]
# ///
"""Tries an effect on takes that differ, with short, long and awkward values, and puts one frame of each case on a sheet.

Usage: uv run -q try-effect.py <cases.json> --out <folder> [--clip <name>]... [--jobs N] [--build]

<cases.json>, with the times in seconds from the start of its case:
{"effect": "word-behind", "seconds": 3, "cases": {
  "short":   {"values": {"text": "NO"}},
  "signs":   {"values": {"text": "¿MÁS RÁPIDO?"}},
  "too-long": {"values": {"text": "AUTOMATIZACIÓN"}, "refused": true}}}
"seconds" can also go in one case. "refused" says that the effect has to turn it down on every clip: placing it is the
failure. An "assets" folder next to the file (logos, covers, clips) is copied into the project.

The clips are the .mp4 files of the workspace's paths.effectClips (media/effect-clips/ by default), vertical, each with its
cutout, the same name in .webm, when it has one. One shorter than a case goes around again: the jump is the clip's, not the
effect's. An effect that takes the whole frame, or whose cases say "place": "full", needs none. The brand is the workspace's tokens and fonts; --tokens tries another one.

It builds one project per clip in <folder>, places the effect with effects.py, checks it with check-effect.py and writes
results.md and sheet.jpg. --build stops before opening a browser. Exit code 0 when every case went as expected.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "edit-short-video/scripts"
if not (SCRIPTS / "effects.py").is_file():
    sys.exit("try-effect: install the edit-short-video skill next to this one: its scripts place and check the effects")
sys.path.insert(0, str(SCRIPTS))
import effects                                      # noqa: E402
from edit_workspace import workspace                # noqa: E402
from effect_scene import Problem, records           # noqa: E402

FPS = 30
PAGE = """<!doctype html><html><head><meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<link rel="stylesheet" href="assets/fonts/fonts.css"><link rel="stylesheet" href="assets/brand.css">
<style>html,body{{margin:0}}#root{{position:relative;width:1080px;height:1920px;overflow:hidden;background:var(--bg)}}#root>video{{position:absolute;inset:0;width:1080px;height:1920px;object-fit:cover}}</style>
</head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{end:g}" data-width="1080" data-height="1920" data-fps="{fps}">
{videos}</div>
<script>var tl=gsap.timeline({{paused:true}});tl.set({{}},{{}},{end:g});window.__timelines=window.__timelines||{{}};window.__timelines["main"]=tl;</script>
</body></html>
"""


def moved(value, by):
    """The values with the "at" of each thing inside them counted from the start of the project."""
    if isinstance(value, dict):
        return {k: round(x + by, 4) if k == "at" and effects.number(x) else moved(x, by) for k, x in value.items()}
    return [moved(x, by) for x in value] if isinstance(value, list) else value


def slots(spec, record):
    """[(name, first second, last second, values, whether it has to be refused)], one case after another."""
    out, at = [], 0.0
    for name, case in spec["cases"].items():
        if not re.fullmatch(r"[a-z][a-z0-9-]*", name) or not isinstance(case.get("values"), dict):
            raise Problem(f'the case "{name}" needs a short name in lowercase and its "values"')
        long = round(float(case.get("seconds", spec.get("seconds", 3))) * FPS) / FPS
        times = {k for k, rule in record["values"].items() if rule["type"] == "seconds"}
        values = {k: round(v + at, 4) if k in times and effects.number(v) else moved(v, at) for k, v in case["values"].items()}
        out.append((name, round(at, 4), round(at + long, 4), values, bool(case.get("refused"))))
        at += long
    return out


def looped(source, target, seconds):
    """A copy of a clip that lasts at least some seconds, without encoding it again."""
    lasts = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)], capture_output=True, text=True).stdout.strip()
    try:
        times = math.ceil(seconds / float(lasts) - 0.001)
    except (ValueError, ZeroDivisionError):
        raise Problem(f"{source} is not a video that can be read") from None
    if times < 2:
        shutil.copyfile(source, target)
    else:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-stream_loop", str(times - 1), "-i", str(source), "-c", "copy", str(target)], check=True)


def build(folder, spec, record, clip, tokens, assets):
    """A project with one take of the clip per case and its effects.json."""
    kept = folder / "assets"
    kept.mkdir(parents=True, exist_ok=True)
    if assets.is_dir():
        shutil.copytree(assets, kept, dirs_exist_ok=True)
    fonts = Path(workspace.fonts())
    if not fonts.is_file() or not tokens.is_file():
        raise Problem(f"the brand's fonts and tokens are needed to measure: {fonts} and {tokens} (paths.fonts and paths.tokens)")
    shutil.copytree(fonts.parent, kept / "fonts", dirs_exist_ok=True)
    shutil.copyfile(fonts, kept / "fonts/fonts.css")
    (kept / "brand.css").write_text(re.sub(r"@import[^;]+;", "", tokens.read_text()) + workspace.aliases())
    cases, videos, entries = slots(spec, record), "", []
    layers = [("cam", clip, "clip.mp4")] + ([("cut", clip.with_suffix(".webm"), "cutout.webm")] if clip.with_suffix(".webm").is_file() else []) if clip else []
    for _, source, name in layers:
        looped(source, kept / name, max(b - a for _, a, b, _, _ in cases))
    for i, (name, a, b, values, _) in enumerate(cases):
        for n, (kind, _, file) in enumerate(layers):
            videos += f'<video id="{kind}-{i}" class="clip" src="assets/{file}" muted playsinline data-start="{a:g}" data-duration="{b - a:.4g}" data-media-start="0" data-track-index="{n + 1}"></video>\n'
        whole = "covers" in record or values.get("place") == "full"
        ends = {"start": a, "end": b, "cut": True} if whole else {"start": round(a + 0.1, 4), "end": round(b - 0.1, 4)}
        entries.append({"id": name, "effect": record["id"], **({k: v for k, v in ends.items() if k != "cut" or "covers" not in record}), "values": values})
    (folder / "effects.json").write_text(json.dumps({"effects": entries}, ensure_ascii=False, indent=1))
    (folder / "index.html").write_text(PAGE.format(end=cases[-1][2], fps=FPS, videos=videos))
    return cases


def run(folder, jobs):
    """Places and checks the cases of a project: {case: [state, reason]}, and one frame of each in <case>.jpg."""
    library = records()
    for record in library.values():
        record["limits"]["perVideo"] = 99           # here every case is a video of its own
    effects.records = lambda: library
    said, out = io.StringIO(), {}
    with contextlib.redirect_stdout(said):
        effects.place(folder, jobs)
    for state, name, reason in re.findall(r"(?m)^(ok  |FAIL) ([\w-]+) \([\w-]+\): (.*)$", said.getvalue()):
        out[name] = ["refused" if state == "FAIL" else "placed", reason]
    if any(state == "placed" for state, _ in out.values()):
        spec = importlib.util.spec_from_file_location("check_effect", SCRIPTS / "check-effect.py")
        check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check)
        draw = check.sheet

        def sheet(path, rows):
            draw(path, rows)
            for name, shots, problems in rows:
                check.Image.fromarray(shots[max(0, len(shots) - 3)]).save(folder / f"{name}.jpg", quality=88)
                out[name] = ["fails", "; ".join(problems)] if problems else out[name]
        check.sheet = sheet
        sys.argv = ["check-effect.py", str(folder), "--sheet", str(folder / "frames.jpg"), "--jobs", str(jobs)]
        with contextlib.redirect_stdout(said):
            check.main()
    (folder / "log.txt").write_text(said.getvalue())
    return out


def report(out, results, expected):
    """results.md, sheet.jpg and what did not go as expected."""
    from PIL import Image, ImageDraw
    names, wrong = list(expected), []
    for clip, cases in results.items():
        for name in names:
            state, reason = cases.get(name, ["fails", "it did not run"])
            if state == "fails" or expected[name] and state == "placed":
                wrong.append(f"{clip}, {name}: {reason if state == 'fails' else 'it had to be refused and it was placed'}")
    for name in names:
        if not expected[name] and all(c.get(name, [""])[0] == "refused" for c in results.values()):
            wrong.append(f"{name}: refused on every clip")
    w, h = 270, 480
    sheet = Image.new("RGB", (w * len(names), (h + 30) * len(results)), (20, 20, 20))
    colors = {"placed": (120, 230, 140), "refused": (240, 200, 110), "fails": (255, 120, 110)}
    for row, (clip, cases) in enumerate(results.items()):
        for column, name in enumerate(names):
            state, reason = cases.get(name, ["fails", ""])
            x, y, draw = w * column, (h + 30) * row, ImageDraw.Draw(sheet)
            draw.text((x + 6, y + 7), f"{clip} · {name}: {state}"[:34], fill=colors[state], font_size=14)
            shot = out / clip / f"{name}.jpg"
            if shot.is_file():
                sheet.paste(Image.open(shot).resize((w, h)), (x, y + 30))
            else:
                draw.multiline_text((x + 10, y + 60), "\n".join(re.findall(r".{1,34}(?:\s|$)", reason)), fill=colors[state], font_size=14)
    sheet.save(out / "sheet.jpg", quality=88)
    rows = [f"| {clip} | {name} | {cases.get(name, ['fails'])[0]} | {cases.get(name, ['', 'it did not run'])[1].replace('|', '/')} |" for clip, cases in results.items() for name in names]
    (out / "results.md").write_text("\n".join(["| Clip | Case | Result | Why |", "|---|---|---|---|", *rows, "", *(["Not as expected:", "", *(f"- {x}" for x in wrong)] if wrong else ["Every case went as expected."]), ""]))
    return wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--clip", action="append", default=[])
    ap.add_argument("--tokens", type=Path)
    ap.add_argument("--jobs", type=int, default=1, help="browsers at the same time")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.one:                                    # each clip in a process of its own: MediaPipe and the frames leave the memory
        (args.cases / "result.json").write_text(json.dumps(run(args.cases, args.jobs), ensure_ascii=False))
        return 0
    if not args.out:
        ap.error("--out is needed")
    try:
        spec, library = json.loads(args.cases.read_text()), records()
    except (OSError, ValueError) as e:
        raise Problem(f"{args.cases} cannot be read: {e}") from None
    record = library.get(spec.get("effect"))
    if not record or not spec.get("cases"):
        raise Problem(f'"effect" has to be one of {", ".join(library)}, with its "cases"')
    values = [c.get("values") or {} for c in spec["cases"].values()]
    alone = "covers" in record or all(v.get("place", record["values"].get("place", {}).get("default")) == "full" for v in values)
    source = Path(workspace.ROOT) / workspace.resource("effectClips", "media/effect-clips")
    clips = [None] if alone else [c for c in sorted(source.glob("*.mp4")) if not args.clip or c.stem in args.clip]
    if not clips:
        raise Problem(f"there are no clips in {source}: put there the takes to try it on (paths.effectClips)")
    tokens = args.tokens or Path(workspace.ROOT) / workspace.resource("tokens", SCRIPTS.parent / "assets/visual-video/assets/brand.css")
    out, results = args.out.resolve(), {}
    for clip in clips:
        name = clip.stem if clip else "frame"
        cases = build(out / name, spec, record, clip, tokens, args.cases.resolve().parent / "assets")
        if args.build:
            print(f"{out / name}: {len(cases)} cases")
            continue
        (out / name / "result.json").unlink(missing_ok=True)
        done = subprocess.run([sys.executable, __file__, str(out / name), "--one", "--jobs", str(args.jobs)], capture_output=True, text=True)
        try:
            results[name] = json.loads((out / name / "result.json").read_text())
        except OSError:
            results[name] = {c[0]: ["fails", (done.stderr.strip().splitlines() or ["it stopped"])[-1]] for c in cases}
        states = [s for s, _ in results[name].values()]
        print(f"{name}: " + ", ".join(f"{states.count(s)} {s}" for s in ("placed", "refused", "fails") if s in states), flush=True)
    if args.build:
        return 0
    wrong = report(out, results, {name: bool(case.get("refused")) for name, case in spec["cases"].items()})
    for text in wrong:
        print(f"  {text}")
    print(f"{out / 'sheet.jpg'}: look at it, a case that passes can still be ugly")
    return 1 if wrong else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as e:
        print(f"try-effect: {e}", file=sys.stderr)
        sys.exit(2)
