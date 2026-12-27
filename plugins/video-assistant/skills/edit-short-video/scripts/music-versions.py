#!/usr/bin/env python3
"""Writes whole versions of a video that differ only in their music, from a single render of the image.

Usage: python3 music-versions.py strip <project>
       $HF render -c no-music.html ... --output renders/no-music.mp4        (in the project)
       python3 music-versions.py mix <project> <render> <output.mp4> --bed <bed.wav> --bed <bed.wav> [--speed 1.1]

strip  writes no-music.html next to index.html: the same composition without its <audio id="music">.
mix    puts each bed over that render where index.html has its music, with its volume, and passes each one through
       final-encode.sh: <output>-music-a.mp4, <output>-music-b.mp4, in the order of --bed. The image is encoded once and
       copied into the rest, so it is identical in all of them. no-music.html moves next to the render, because `check`
       fails with two compositions in the project: to try another bed, run only mix again. It fails when index.html
       changed after strip, or when a bed is shorter than its place.
Exit code: 0 written and in range, 1 failed or out of range, 2 wrong arguments.
"""
import argparse
from pathlib import Path
import re
import string
import subprocess
import sys
import tempfile

MUSIC = re.compile(r"[ \t]*<audio\b[^>]*\bid=[\"']music[\"'][^>]*>(?:\s*</audio>)?[ \t]*\n?")


def stop(why):
    print(f"music-versions: {why}", file=sys.stderr)
    sys.exit(1)


def split(project):
    """The composition without its music, and the <audio> of the music."""
    page = project / "index.html"
    if not page.is_file():
        stop(f"file not found: {page}")
    text = page.read_text()
    tags = MUSIC.findall(text)
    if len(tags) != 1:
        stop(f'{page} needs one <audio id="music"> and has {len(tags)}')
    return MUSIC.sub("", text), tags[0]


def number(tag, name, default=None):
    found = re.search(rf"\b{name}=[\"']([\d.]+)[\"']", tag)
    if not found and default is None:
        stop(f'the <audio id="music"> has no {name}')
    return float(found[1]) if found else default


def probe(path, *what):
    done = subprocess.run(["ffprobe", "-v", "error", *what, "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    if done.returncode:
        stop(done.stderr.strip()[-300:] or f"{path} could not be read")
    return done.stdout.split()


def mix(args):
    text, tag = split(args.project)
    if not args.render.is_file():
        stop(f"file not found: {args.render}")
    stripped, rendered = args.project / "no-music.html", args.render.with_suffix(".html")
    if stripped.is_file():
        if stripped.stat().st_mtime > args.render.stat().st_mtime:
            stop(f"{args.render} is older than no-music.html: render it again")
        stripped.replace(rendered)
    if not rendered.is_file() or rendered.read_text() != text:
        stop(f"index.html is not the one {args.render} was made from: run strip and render it again")
    start, length, volume = number(tag, "data-start"), number(tag, "data-duration"), number(tag, "data-volume", 1)
    for bed in args.bed:
        lasts = float(probe(bed, "-show_entries", "format=duration")[0])
        if lasts < length - 0.05:
            stop(f"{bed} lasts {lasts:.2f} s and its place {length:g} s")
    place = f"[1:a]atrim=0:{length},volume={volume},aresample=48000,adelay={round(start * 1000)}:all=1"
    if probe(args.render, "-select_streams", "a", "-show_entries", "stream=index"):
        place += "[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:                                            # nothing sounds in the piece but its music
        place += ",apad[a]"
    lasts = probe(args.render, "-show_entries", "format=duration")[0]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    first, failed = None, False
    for letter, bed in zip(string.ascii_lowercase, args.bed):
        out = args.output.with_name(f"{args.output.stem}-music-{letter}.mp4")
        with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
            mixed = Path(folder) / "mixed.mov"
            done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(args.render), "-i", str(bed), "-filter_complex", place,
                                   "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "pcm_s16le", "-t", lasts, str(mixed)])
            if done.returncode:
                stop(f"{bed} could not be mixed")
            print(f"== {letter}: {bed}", flush=True)
            encode = ["bash", str(Path(__file__).with_name("final-encode.sh")), str(mixed), str(out), "--speed", args.speed]
            failed |= subprocess.run(encode + (["--image", str(first)] if first else [])).returncode != 0
        if not out.is_file():
            stop(f"{out} was not written")
        first = first or out
    return int(failed)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(dest="step", required=True)
one = sub.add_parser("strip")
one.add_argument("project", type=Path)
two = sub.add_parser("mix")
two.add_argument("project", type=Path)
two.add_argument("render", type=Path)
two.add_argument("output", type=Path)
two.add_argument("--bed", type=Path, action="append", required=True)
two.add_argument("--speed", default="1")
args = ap.parse_args()
if args.step == "strip":
    (args.project / "no-music.html").write_text(split(args.project)[0])
    print(f"written: {args.project / 'no-music.html'}")
else:
    sys.exit(mix(args))
