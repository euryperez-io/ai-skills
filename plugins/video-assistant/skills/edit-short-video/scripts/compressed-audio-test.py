#!/usr/bin/env python3
"""Compressed-audio test of a piece's deliverable: its audio as the platforms serve it on a weak connection.

Usage:
  python3 compressed-audio-test.py social/<piece> [--export FILE]              # writes the listening files and the moments
  python3 compressed-audio-test.py social/<piece> [--export FILE] --listened   # records that the user listened and approves
  python3 compressed-audio-test.py social/<piece> [--export FILE] --measured   # accepts it by measurements, unheard
  python3 compressed-audio-test.py social/<piece> [--export FILE] --check      # exits 0 only if that file is approved

Instagram, TikTok and YouTube can serve a low-bitrate HE-AAC stream (weak connection, mobile data, the first seconds after
publishing), and a voice with effects under it can come out garbled there even when the render sounds clean. The ear
decides: the user listens. The script encodes the deliverable as HE-AAC at 48 and 32 kbps, with a
light 720p video to find each moment, in edit/tests/compressed-audio/, lists the moments where an effect plays (read from
the <audio> elements of edit/project/index.html, except the voice, the music in assets/music/ and the cut hits, whose id
starts with "s-cut-") and keeps one test per deliverable in edit/compressed-audio.json, tied to the exact file by its SHA-1:
  {"exports": {"export/<file>.mp4": {"sha1", "generated", "files", "moments": [{"s", "effect"}], "listened", "measured"}}}
"listened" is null until --listened records the date; it only means that the user heard those files.
--measured is for a user who asks to go on without listening. It compares each compressed file with the deliverable (the
words a transcription hears in both, with the analyze-video skill, the loudness, the true peak, the level of every second
and the length), writes "measured": {"date", "measures": {the figures}}, leaves "listened" as it was and, if one is out
of its limit, accepts nothing. Measures find a lost word, a drop or a clipped peak, not a voice that is understood but sounds bad.
Both refuse when the deliverable changed after the test, and --check says which of the two approved it: an acceptance
without a figure does not count.
Testing a deliverable again replaces its own test and leaves the others as they are. A file with a single test at the top
level ({"export", "sha1", …}) is read the same way and takes this form the next time it is written.
Any skill or script that publishes a vertical video runs --check first and stops when it does not exit with 0.

--export is the deliverable to test; without it, the one .mp4 in <piece>/export/ that is not a light version (-light.mp4)
or a copy a scheduling flow leaves next to it (-buffer.mp4, -archive.mp4).
HE-AAC encoder, the first one found: ffmpeg's libfdk_aac, ffmpeg's aac_at (macOS), or the fdkaac command.
Exit code 0 when done, 1 on an error, 2 for wrong arguments.
"""
import argparse, array, datetime, difflib, glob, hashlib, html, json, math, os, re, shutil, subprocess, sys, tempfile

from edit_workspace import workspace

VIDEO = ["-vf", "scale=720:1280:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p"]
TRANSCRIBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../analyze-video/scripts/transcribe.sh")
# Limits of --measured against the deliverable: share of its words, loudness in LU, true peak in dBTP, level of a second
# in dB, length in seconds
WORDS, LOUDNESS, PEAK, LEVEL, LENGTH = 0.95, 1.0, 0.0, 3.0, 0.15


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


def words_of(path):
    if not os.path.isfile(TRANSCRIBE):
        fail("--measured needs the transcription of the analyze-video skill, installed beside this one: without it, the user listens")
    with tempfile.TemporaryDirectory() as out:
        done = subprocess.run(["bash", TRANSCRIBE, path, out], capture_output=True, text=True)
        words = os.path.join(out, workspace.name("words.json"))
        if done.returncode or not os.path.exists(words):
            fail(f"could not transcribe {path}: {(done.stderr or done.stdout).strip()[-300:]}")
        heard = " ".join(w["word"] for w in json.load(open(words, encoding="utf-8")))
    return re.findall(r"\w+", heard.lower())


def sound_of(path):
    """Loudness, true peak, level of every second and length of the audio of a file."""
    done = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-vn", "-af", "ebur128=peak=true", "-ac", "1", "-ar", "8000",
                           "-f", "s16le", "-"], capture_output=True)
    summary = done.stderr.decode(errors="replace").rpartition("Summary:")[2]
    loud, peak = re.search(r"I:\s*(-?[\d.]+|-inf) LUFS", summary), re.search(r"Peak:\s*(-?[\d.]+|-inf) dBFS", summary)
    if done.returncode or not loud or not peak:
        fail(f"could not measure the audio of {path}")
    if not math.isfinite(float(loud[1])) or not math.isfinite(float(peak[1])):
        fail(f"{path} has no sound: there is nothing to accept")
    samples = array.array("h", done.stdout[:len(done.stdout) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    seconds = [samples[i:i + 8000] for i in range(0, len(samples), 8000)]
    levels = [20 * math.log10(math.sqrt(sum(x * x for x in s) / len(s)) / 32768 + 1e-6) for s in seconds if len(s) == 8000]
    return {"lufs": float(loud[1]), "peak": float(peak[1]), "levels": levels, "length": len(samples) / 8000}


def measure(video, files):
    """The figures of each compressed file against the deliverable, and what is out of its limit."""
    own, spoken, rows, bad = sound_of(video), words_of(video), [], []
    for path in files:
        if not os.path.exists(path):
            fail(f"{path} is missing: run the test again")
        now = sound_of(path)
        kept = 1.0
        if spoken:
            pairs = difflib.SequenceMatcher(None, spoken, words_of(path), autojunk=False).get_matching_blocks()
            kept = sum(m.size for m in pairs) / len(spoken)
        far = max(((abs(a - b), i) for i, (a, b) in enumerate(zip(own["levels"], now["levels"])) if max(a, b) > -45), default=(0, 0))
        row = {"file": os.path.relpath(path, piece), "words": round(kept, 3) if spoken else None, "lufs": now["lufs"], "peak": now["peak"],
               "level": round(far[0], 1), "length": round(now["length"] - own["length"], 2)}
        rows.append(row)
        print(f"{os.path.basename(path)}: " + (f"{kept:.0%} of the words, " if spoken else "no voice, ") +
              f"{now['lufs']} LUFS (the deliverable, {own['lufs']}), true peak {now['peak']} dBTP, "
              f"level at most {row['level']} dB away (second {far[1]}), {row['length']:+} s long")
        bad += [f"{os.path.basename(path)}: {what}" for what, out in (
            ("words are lost", kept < WORDS), ("the loudness changes", abs(now["lufs"] - own["lufs"]) > LOUDNESS), ("the peak clips", now["peak"] > PEAK),
            (f"the level changes at second {far[1]}", far[0] > LEVEL), ("the length changes", abs(row["length"]) > LENGTH)) if out]
    return {"words": len(spoken), "lufs": own["lufs"], "peak": own["peak"], "files": rows}, bad


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("piece")
ap.add_argument("--export")
mode = ap.add_mutually_exclusive_group()
mode.add_argument("--listened", action="store_true")
mode.add_argument("--measured", action="store_true")
mode.add_argument("--check", action="store_true")
args = ap.parse_args()
piece = args.piece.rstrip("/")
if not os.path.isdir(piece):
    fail(f"piece folder not found: {piece}")
state_path = os.path.join(piece, workspace.name("edit"), workspace.name("compressed-audio.json"))
video = export_of(piece, args.export)

export = os.path.relpath(video, piece)

if args.listened or args.measured or args.check:
    tests = load_tests(state_path)
    test = tests.get(export)
    if not test:
        fail(f"{export} has no test: run the test first (without --listened) and have the user listen to it")
    if test.get("sha1") != sha1(video):
        fail("the deliverable changed after the test: run it again and listen again")
    if args.check:
        record = test.get("measured") if isinstance(test.get("measured"), dict) else {}
        measures = record.get("measures") if isinstance(record.get("measures"), dict) else {}
        has_measure = any(isinstance(m, (int, float)) and not isinstance(m, bool) and math.isfinite(m) for m in measures.values())
        if test.get("listened"):
            print(f"approved by ear on {test['listened']}: {video}")
        elif record.get("date") and has_measure:
            print(f"accepted by measurements on {record['date']}, nobody has listened to it: {video}")
        elif record.get("date"):
            fail("it was accepted by measurements without a single measure and the user has not listened to it: --measured again, or --listened")
        else:
            fail("the user has not listened to it and approved it yet: --listened (or --measured, if they asked to go on without listening)")
        sys.exit(0)
    if args.measured:
        figures, bad = measure(video, [os.path.join(piece, f) for f in test.get("files", [])] or fail("the test has no files: run it again"))
        if bad:
            fail("not accepted: " + "; ".join(bad) + ". The user has to listen to it, or the mix changes")
        test["measured"] = {"date": datetime.date.today().isoformat(), "measures": figures}
        save_tests(state_path, tests)
        print(f"accepted by measurements, not by ear: {video}")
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
                 "moments": [{"s": s, "effect": e} for s, e in moments], "listened": None, "measured": None}
save_tests(state_path, tests)
print("Listen to (the whole opening and every effect under the voice):")
for f in files:
    print("  " + f)
print("  0 to 3 s: the opening")
for s, e in moments:
    print(f"  {s:5.1f} s: {e}")
print("With the user's approval by ear: --listened. If the user asks to go on without listening: --measured")
