#!/usr/bin/env python3
"""Compressed-audio test of a piece's deliverable: its audio as the platforms serve it on a weak connection.

Usage:
  python3 compressed-audio-test.py social/<piece> [--export FILE]              # writes the listening files and the moments
  python3 compressed-audio-test.py social/<piece> [--export FILE] --listened   # records that the user listened and approves
  python3 compressed-audio-test.py social/<piece> [--export FILE] --check      # exits 0 only if that file is approved

Instagram, TikTok and YouTube can serve a low-bitrate HE-AAC stream (weak connection, mobile data, the first seconds after
publishing), and a voice with effects under it can come out garbled there even when the render sounds clean. No
measurement here catches it: the user listens. The script encodes the deliverable as HE-AAC at 48 and 32 kbps, with a
light 720p video to find each moment, in edit/tests/compressed-audio/, lists the moments where an effect plays (read from
the <audio> elements of edit/project/index.html, except the voice, the music in assets/music/ and the cut hits, whose id
starts with "s-cut-") and keeps one test per deliverable in edit/compressed-audio.json, tied to the exact file by its SHA-1:
  {"exports": {"export/<file>.mp4": {"sha1", "generated", "files", "moments": [{"s", "effect"}], "listened"}}}
"listened" is null until --listened records the date; --listened refuses when the deliverable changed after the test.
Testing a deliverable again replaces its own test and leaves the others as they are. A file with a single test at the top
level ({"export", "sha1", …}) is read the same way and takes this form the next time it is written.
Any skill or script that publishes a vertical video runs --check first and stops when it does not exit with 0.

--export is the deliverable to test; without it, the one .mp4 in <piece>/export/ that is not a light version (-light.mp4)
or a copy a scheduling flow leaves next to it (-buffer.mp4, -archive.mp4).
HE-AAC encoder, the first one found: ffmpeg's libfdk_aac, ffmpeg's aac_at (macOS), or the fdkaac command.
Exit code 0 when done, 1 on an error, 2 for wrong arguments.
"""
import argparse, datetime, glob, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile

from edit_workspace import workspace

VIDEO = ["-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p"]


def fail(msg):
    sys.exit(f"compressed-audio-test: {msg}")


def encoders():
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return {name for name in ("libfdk_aac", "aac_at") if re.search(rf"\s{name}\s", out)}


def encode_he_aac(video, out, kbps, available):
    if "libfdk_aac" in available:
        audio = ["-c:a", "libfdk_aac", "-profile:a", "aac_he", "-b:a", f"{kbps}k"]
    elif "aac_at" in available:
        audio = ["-c:a", "aac_at", "-profile:a", "4", "-b:a", f"{kbps}k"]          # profile 4 of AudioToolbox is HE-AAC
    else:
        tmp = tempfile.mkdtemp()
        try:
            wav, m4a = os.path.join(tmp, "audio.wav"), os.path.join(tmp, "audio.m4a")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", wav], check=True)
            subprocess.run(["fdkaac", "--silent", "-p", "5", "-b", str(kbps * 1000), "-o", m4a, wav], check=True)   # profile 5: HE-AAC
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", m4a, "-map", "0:v:0", "-map", "1:a:0"] + VIDEO +
                           ["-c:a", "copy", "-movflags", "+faststart", out], check=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video] + VIDEO + audio + ["-movflags", "+faststart", out], check=True)


def export_of(piece, given):
    if given:
        if not os.path.isfile(given):
            fail(f"file not found: {given}")
        return given
    excluded = tuple(workspace.name(s) for s in ("-light.mp4", "-buffer.mp4", "-archive.mp4"))
    found = [f for f in sorted(glob.glob(os.path.join(piece, workspace.name("export"), "*.mp4"))) if not f.endswith(excluded)]
    if not found:
        fail(f"no .mp4 in {os.path.join(piece, workspace.name('export'))}")
    if len(found) > 1:
        fail(f"several deliverables in {workspace.name('export')}/: name the one to test with --export (" + ", ".join(map(os.path.basename, found)) + ")")
    return found[0]


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_tests(path):
    """The tests of the piece by deliverable, with its path relative to the piece."""
    if not os.path.exists(path):
        return {}
    state = json.load(open(path, encoding="utf-8"))
    if "exports" in state:
        return state["exports"]
    return {os.path.normpath(state.pop("export", "")): state}


def save_tests(path, tests):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"exports": tests}, f, ensure_ascii=False, indent=1)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def effect_moments(piece, export_s):
    """Seconds of the deliverable where an effect starts. The composition runs at normal speed and the final encode may
    change it, so its times are scaled by the deliverable's duration over the composition's."""
    path = os.path.join(piece, workspace.name("edit"), workspace.name("project"), "index.html")
    if not os.path.exists(path):
        print(f"warning: {path} not found; no effect moments listed, listen to the whole piece", file=sys.stderr)
        return []
    page = open(path, encoding="utf-8").read()
    attrs = lambda tag: {k: html.unescape(v) for k, v in re.findall(r'([\w-]+)="([^"]*)"', tag)}
    root = next((attrs(t) for t in re.findall(r"<[^>]*data-composition-id[^>]*>", page)), {})
    comp_s = float(root.get("data-duration", export_s)) or export_s
    scale = export_s / comp_s
    moments = set()
    for tag in re.findall(r"<audio[^>]*>", page):
        a = attrs(tag)
        if a.get("id") in ("voice",) or a.get("id", "").startswith("s-cut-") or a.get("src", "").startswith("assets/music/"):
            continue
        if "data-start" in a and a.get("src"):
            moments.add((round(float(a["data-start"]) * scale, 1), os.path.splitext(os.path.basename(a["src"]))[0]))
    return sorted(moments)


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("piece")
ap.add_argument("--export")
mode = ap.add_mutually_exclusive_group()
mode.add_argument("--listened", action="store_true")
mode.add_argument("--check", action="store_true")
args = ap.parse_args()
piece = args.piece.rstrip("/")
if not os.path.isdir(piece):
    fail(f"piece folder not found: {piece}")
state_path = os.path.join(piece, workspace.name("edit"), workspace.name("compressed-audio.json"))
video = export_of(piece, args.export)

export = os.path.relpath(video, piece)

if args.listened or args.check:
    tests = load_tests(state_path)
    test = tests.get(export)
    if not test:
        fail(f"{export} has no test: run the test first (without --listened) and have the user listen to it")
    if test.get("sha1") != sha1(video):
        fail("the deliverable changed after the test: run it again and listen again")
    if args.check:
        if not test.get("listened"):
            fail("the user has not listened to it and approved it yet: --listened")
        print(f"approved by ear on {test['listened']}: {video}")
        sys.exit(0)
    test["listened"] = datetime.date.today().isoformat()
    save_tests(state_path, tests)
    print(f"listening recorded for {video}")
    sys.exit(0)

available = encoders()
if not available and not shutil.which("fdkaac"):
    fail("no HE-AAC encoder: install an ffmpeg with libfdk_aac, use macOS (aac_at), or install the fdkaac command")
out_dir = os.path.join(piece, workspace.name("edit"), workspace.name("tests"), workspace.name("compressed-audio"))
os.makedirs(out_dir, exist_ok=True)
slug = os.path.splitext(os.path.basename(video))[0]
files = []
for kbps in (48, 32):
    out = os.path.join(out_dir, f"{slug}-he-aac-{kbps}k.mp4")
    try:
        encode_he_aac(video, out, kbps, available)
    except (subprocess.CalledProcessError, OSError) as e:
        fail(f"the HE-AAC encode at {kbps} kbps failed: {e}")
    files.append(out)
moments = effect_moments(piece, duration(video))
tests = load_tests(state_path)
tests[export] = {"sha1": sha1(video), "generated": datetime.date.today().isoformat(),
                 "files": [os.path.relpath(f, piece) for f in files],
                 "moments": [{"s": s, "effect": e} for s, e in moments], "listened": None}
save_tests(state_path, tests)
print("Listen to (the whole opening and every effect under the voice):")
for f in files:
    print("  " + f)
print("  0 to 3 s: the opening")
for s, e in moments:
    print(f"  {s:5.1f} s: {e}")
print("With the user's approval by ear: --listened")
