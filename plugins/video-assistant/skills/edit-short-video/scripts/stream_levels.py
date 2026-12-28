#!/usr/bin/env python3
"""Makes the levels a page streams a render in, and deletes them once the review is closed.

Usage:
  python3 stream_levels.py make <video.mp4>...            # their levels, in .levels/ beside each one
  python3 stream_levels.py check <address of the page>    # every level of an open page answers; exits with 1 if not
  python3 stream_levels.py close <dir>                    # the user approved what the page of <dir> shows
  python3 stream_levels.py clean [<social>] [--hours 48]  # deletes the levels of the reviews closed for that long

review-page.py and preview-broll.py call `make` by themselves. A browser that opens an MP4 downloads it at the bitrate
it has, and on a far or slow connection it stops. Here the same video is cut into pieces of 2 seconds (HLS) in three
levels, all at the resolution of the render (1080 on the short side at most), which differ only in how compressed they
are: high looks the same as the render, medium is a little more compressed and light is for a poor connection. The
browser asks for the pieces around what is being watched and changes level by itself.

<dir>/.levels/<id>/ holds master.m3u8, poster.jpg, info.json and one folder per level. The id comes from the content of
the video, so a new render gets a new address and an unchanged one is not encoded again. A video with the same image
and another sound (two versions that differ in the music) reuses the image already encoded and takes a second.
Encoding takes about as long as the video lasts on a fast computer, and about 2 GB of memory at 1080x1920.

`close` leaves the date in .levels/closed; making the page again opens the review. `clean` deletes only .levels folders
with that file, inside the tests of each piece: the render stays, and the levels are made again from it. It also runs
by itself every time levels are made in a workspace with a social/ folder.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

from edit_workspace import workspace

FOLDER = ".levels"
HOURS = 48
SECONDS = 2                                          # length of a piece, with a keyframe at the start of each one
LEVELS = {"high": 21, "medium": 25, "light": 30}     # CRF of each level
SHORT_SIDE = 1080
ID = re.compile(r"[0-9a-f]{12}")


def run(*cmd):
    done = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"{cmd[0]} failed: {done.stderr.strip()[-600:]}")
    return done.stdout


def streams(path):
    found = json.loads(run("ffprobe", "-v", "error", "-show_entries",
                           "stream=codec_type,codec_name,profile,width,height,avg_frame_rate", "-of", "json", path))
    kinds = {}
    for s in found.get("streams", []):
        kinds.setdefault(s["codec_type"], s)
    return kinds.get("video"), kinds.get("audio")


def frame_rate(video):
    num, _, den = video.get("avg_frame_rate", "").partition("/")
    return float(num) / float(den) if den and float(den) and float(num) else 30.0


def file_id(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while block := fh.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()[:12]


def hls(folder, level):
    os.makedirs(os.path.join(folder, level))
    return ["-f", "hls", "-hls_time", SECONDS, "-hls_playlist_type", "vod", "-hls_segment_type", "fmp4",
            "-hls_flags", "independent_segments", "-hls_fmp4_init_filename", "init.mp4",
            "-hls_segment_filename", os.path.join(folder, level, "%03d.m4s"), os.path.join(folder, level, "index.m3u8")]


def encode(path, folder, fps, audio):
    """The three levels in one pass, so the video is read once."""
    width, height = (f"trunc({side}*min(1\\,{SHORT_SIDE}/min(iw\\,ih))/2)*2" for side in ("iw", "ih"))
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", path]
    for level, crf in LEVELS.items():
        cmd += ["-map", "0:v:0", *(["-map", "0:a:0"] if audio else []), "-vf", f"scale={width}:{height},format=yuv420p",
                "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", crf, "-aq-mode", 3, "-refs", 4,
                "-threads", min(8, os.cpu_count() or 4), "-g", round(fps * SECONDS),
                "-force_key_frames", f"expr:gte(t,n_forced*{SECONDS})", *audio, *hls(folder, level)]
    run(*cmd)


def with_other_sound(path, folder, source, audio):
    """The levels of a video whose image is already encoded in `source`: its pieces, copied, with this sound."""
    with tempfile.TemporaryDirectory(dir=os.path.dirname(folder)) as work:
        for level in LEVELS:
            whole = os.path.join(work, level + ".mp4")          # the start and the pieces, one after another, are an MP4
            parts = sorted(Path(source, level).glob("*.m4s"), key=lambda p: int(p.stem))
            with open(whole, "wb") as out:
                for part in [Path(source, level, "init.mp4"), *parts]:
                    out.write(part.read_bytes())
            # ffmpeg starts counting at the first packet of that MP4, the old sound's: the image goes back to 0
            begins = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=start_time:format=start_time", "-of", "json", whole))
            late = float(begins["streams"][0]["start_time"]) - float(begins["format"]["start_time"])
            run("ffmpeg", "-nostdin", "-v", "error", "-y", "-itsoffset", f"{-late:.6f}", "-i", whole, "-i", path, "-map", "0:v:0",
                *(["-map", "1:a:0"] if audio else []), "-c:v", "copy", *audio, *hls(folder, level))


def write_master(folder, fps):
    """The playlist of the three levels, with what each one really weighs."""
    lines, info = ["#EXTM3U", "#EXT-X-VERSION:7", "#EXT-X-INDEPENDENT-SEGMENTS"], {}
    for level in LEVELS:
        playlist = Path(folder, level, "index.m3u8")
        parts = [(Path(folder, level, name).stat().st_size, float(length))
                 for length, name in re.findall(r"#EXTINF:([\d.]+),[^\n]*\n(\S+)", playlist.read_text())]
        if not parts:
            sys.exit(f"ffmpeg left no pieces in {playlist}")
        total, length = sum(size for size, _ in parts), sum(seconds for _, seconds in parts)
        peak = max(size * 8 / seconds for size, seconds in parts if seconds > .5 or len(parts) == 1)
        video, audio = streams(playlist.parent / "init.mp4")
        start = (playlist.parent / "init.mp4").read_bytes()
        profile = start[start.index(b"avcC") + 5:][:3].hex()                   # profile, compatibility and level
        codecs = f"avc1.{profile}" + (",mp4a.40.2" if audio else "")
        lines += [f'#EXT-X-STREAM-INF:BANDWIDTH={peak:.0f},AVERAGE-BANDWIDTH={total * 8 / length:.0f},'
                  f'RESOLUTION={video["width"]}x{video["height"]},FRAME-RATE={fps:.3f},CODECS="{codecs}",NAME="{level}"',
                  f"{level}/index.m3u8"]
        info[level] = {"mb": round(total / 1e6, 1), "mbps": round(total * 8 / length / 1e6, 1), "seconds": round(length, 2),
                       "pieces": len(parts), "width": video["width"], "height": video["height"]}
    Path(folder, "master.m3u8").write_text("\n".join(lines) + "\n")
    return info


def make(path, folder=None):
    """The levels of a video, made now or already there, in .levels/ of the folder of its page (the video's own, without
    one). Returns the address of the levels in that page, and their info."""
    path = os.path.abspath(path)
    base = os.path.join(folder or os.path.dirname(path), FOLDER)
    name = file_id(path)
    final = os.path.join(base, name)
    ready = os.path.join(final, "info.json")
    if not os.path.isfile(ready):
        video, sound = streams(path)
        if not video:
            sys.exit(f"{path} has no image")
        started, fps = time.time(), frame_rate(video)
        audio = [] if not sound else ["-c:a", "copy"] if (sound["codec_name"], sound.get("profile")) == ("aac", "LC") \
            else ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
        image = run("ffmpeg", "-nostdin", "-v", "error", "-i", path, "-map", "0:v:0", "-c", "copy", "-f", "md5", "-").strip()
        os.makedirs(base, exist_ok=True)
        work = tempfile.mkdtemp(prefix=".making-", dir=base)
        try:
            same = next((p.parent for p in Path(base).glob("*/info.json")
                         if json.loads(p.read_text()).get("image") == image), None)
            with_other_sound(path, work, same, audio) if same else encode(path, work, fps, audio)
            run("ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", min(1, (seconds := length(path)) / 4), "-i", path,
                "-frames:v", 1, "-vf", "scale='min(720,iw)':-2", "-q:v", 4, os.path.join(work, "poster.jpg"))
            info = {"video": os.path.basename(path), "image": image, "fps": round(fps, 3), "levels": write_master(work, fps)}
            made = info["levels"]["high"]["seconds"]
            if abs(made - seconds) > .25:
                sys.exit(f"The levels of {path} last {made} s and the video {seconds:.2f} s")
            info["took"] = round(time.time() - started, 1)
            Path(work, "info.json").write_text(json.dumps(info, indent=1) + "\n")
            os.chmod(work, 0o755)
            shutil.rmtree(final, ignore_errors=True)
            os.rename(work, final)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return f"{FOLDER}/{name}", json.loads(Path(ready).read_text())


def length(path):
    """Seconds of the image: the sound of a file can end a little later."""
    found = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=duration:format=duration", "-of", "json", path))
    return float((found.get("streams") or [{}])[0].get("duration") or found["format"]["duration"])


def describe(info):
    sizes = ", ".join(f"{level} {data['mb']} MB ({data['mbps']} Mbps)" for level, data in info["levels"].items())
    return f"{info['video']}: {sizes}, made in {info['took']} s"


def keep_only(folder, used):
    """Deletes the levels of earlier renders of this page, and opens the review again."""
    base = Path(folder, FOLDER)
    (base / "closed").unlink(missing_ok=True)
    for old in base.iterdir() if base.is_dir() else []:
        if ID.fullmatch(old.name) and f"{FOLDER}/{old.name}" not in used:
            shutil.rmtree(old)


def close(folder):
    base = Path(folder, FOLDER)
    if not base.is_dir():
        sys.exit(f"{folder} has no levels to close")
    (base / "closed").write_text(time.strftime("%Y-%m-%dT%H:%M:%SZ\n", time.gmtime()))
    print(f"Review closed: {base} can be deleted after {HOURS} hours")


def clean(social=None, hours=HOURS):
    """Only the levels, and only of a closed review: everything else in the folder of a piece is left alone."""
    social = Path(social) if social else workspace.ROOT / "social"
    freed = 0
    for tests in social.glob(f"*/{workspace.name('edit')}/{workspace.name('tests')}"):
        for here, folders, _ in os.walk(tests):
            if FOLDER not in folders:
                continue
            folders.remove(FOLDER)
            base = Path(here, FOLDER)
            closed = base / "closed"
            if base.is_symlink() or not closed.is_file() or time.time() - closed.stat().st_mtime < hours * 3600:
                continue
            for made in base.iterdir():
                if ID.fullmatch(made.name) and made.is_dir() and not made.is_symlink():
                    freed += sum(f.stat().st_size for f in made.rglob("*") if f.is_file())
                    shutil.rmtree(made)
            closed.unlink()
            if not any(base.iterdir()):
                base.rmdir()
            print(f"Deleted the levels of {here}, closed for more than {hours:g} hours")
    return freed


def check(address):
    """Asks for the page and for the first and last piece of every level, as a browser would."""
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # the page is on this computer or network

    def get(url):
        try:
            with client.open(url, timeout=15) as answer:
                return answer.geturl(), answer.read()
        except OSError as e:
            sys.exit(f"{url} does not answer: {e}")

    page, body = get(address)
    found = sorted(set(re.findall(re.escape(FOLDER) + r"/[0-9a-f]{12}", body.decode("utf-8", "replace"))))
    if not found:
        sys.exit(f"{page} shows no video with levels")
    for name in found:
        master, text = get(urljoin(page, f"{name}/master.m3u8"))
        levels = [line for line in text.decode().splitlines() if line and not line.startswith("#")]
        if len(levels) != len(LEVELS):
            sys.exit(f"{master} has {len(levels)} levels instead of {len(LEVELS)}")
        for level in levels:
            playlist, text = get(urljoin(master, level))
            pieces = [line for line in text.decode().splitlines() if line and not line.startswith("#")]
            for piece in {"init.mp4", pieces[0], pieces[-1]}:
                if not get(urljoin(playlist, piece))[1]:
                    sys.exit(f"{urljoin(playlist, piece)} is empty")
    print(f"{page} answers, with every level of {len(found)} video{'s' if len(found) > 1 else ''}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    orders = parser.add_subparsers(dest="order", required=True)
    orders.add_parser("make").add_argument("videos", nargs="+")
    orders.add_parser("check").add_argument("address")
    orders.add_parser("close").add_argument("dir")
    cleaning = orders.add_parser("clean")
    cleaning.add_argument("social", nargs="?")
    cleaning.add_argument("--hours", type=float, default=HOURS)
    args = parser.parse_args()
    if args.order == "make":
        clean()
        for video in args.videos:
            print(describe(make(video)[1]), flush=True)
    elif args.order == "check":
        check(args.address)
    elif args.order == "close":
        close(args.dir)
    else:
        print(f"{clean(args.social, args.hours) / 1e6:.1f} MB freed")


if __name__ == "__main__":
    main()
