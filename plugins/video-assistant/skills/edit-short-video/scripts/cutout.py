#!/usr/bin/env python3
"""Cut the creator out of a video: WebM VP9 with alpha, with exactly the frames of the source.

Usage: python3 cutout.py <video.mp4> <cutout.webm> [--engine auto|portrait|fast|command]

Run it on a section of the master (the segments `build-cut.py video` extracts), never on the whole clip. The source must
have a constant frame rate. Engines:
- portrait: a portrait model (BiRefNet-portrait through rembg) on this computer's CPU, about 4 s per frame on a recent
  laptop; the first run downloads the model. It separates the person from whatever touches the silhouette (a chair next
  to the arms, a shelf behind the head). Never with onnxruntime's CoreML provider on macOS: compiling this model writes
  temporary files of several GB and can fill the disk.
- command: an optional override, the matte command set in the environment variable PORTRAIT_MATTE_CMD (for example the
  same portrait model run on a GPU, which is several times faster). The script runs it as
  `$PORTRAIT_MATTE_CMD <video> <masks_dir>` and expects one 8-bit grayscale PNG mask per frame, numbered without gaps
  from m_00000.png or from m_00001.png (white is the person), and exit code 0.
- fast: `hyperframes remove-background --quality best` (the CLI of HYPERFRAMES_CLI, by default
  `npx --yes hyperframes@<version in assets/hyperframes-verified.txt>`): under a minute per clip on Apple Silicon, on the
  CPU elsewhere; the first run downloads a 168 MB model. A soft edge with a faint light rim; it keeps what touches the
  silhouette, so it suits a person standing free of furniture.
- auto (default): fast on macOS and portrait elsewhere, both on this computer; command instead when PORTRAIT_MATTE_CMD is
  set, falling back to the local engine if it fails and saying so only on stderr. With PORTRAIT_MATTE_CMD or the workspace's
  commands.matte set, pass --engine command instead, so a failure stops here. With furniture touching the creator, choose portrait instead of
  accepting fast.
A portrait mask is binary, and its edge shows stair steps on hair and cheeks: a blur of about 1 px softens it without
opening a halo.
"""
import argparse, json, os, platform, shlex, shutil, subprocess, sys, tempfile

from edit_workspace import workspace
from portrait_masks import first_mask_number, mask_files

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAC = platform.system() == "Darwin"


def hyperframes_cli():
    """The HyperFrames CLI as a list: HYPERFRAMES_CLI, or npx with the version the recipes were verified with."""
    cli = os.getenv("HYPERFRAMES_CLI") or workspace.command("hyperframes")
    if cli:
        return shlex.split(cli)
    version = open(os.path.join(SKILL, "assets", "hyperframes-verified.txt")).read().split()[0]
    return ["npx", "--yes", f"hyperframes@{version}"]


def frames(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_frames,r_frame_rate", "-of", "json", video],
                       capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    return int(s["nb_read_frames"]), s["r_frame_rate"]


def mux(video, masks_dir, out, fps, n):
    """The source's pixels with its n masks as alpha, mask k on frame k, the mask edge softened by about 1 px. A cutout
    with more or fewer frames than the source, or masks that are not one per frame, is an error: shifted by one frame,
    the head trembles against the card."""
    mask_files(masks_dir, n)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-framerate", fps,
                    "-start_number", str(first_mask_number(masks_dir)), "-i", os.path.join(masks_dir, "m_%05d.png"),
                    "-filter_complex", "[1:v]format=gray,gblur=sigma=0.9[m];[0:v][m]alphamerge", "-an",
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "18", "-row-mt", "1",
                    "-auto-alt-ref", "0", out], check=True)
    got = frames(out)[0]
    if got != n:
        raise RuntimeError(f"the cutout has {got} frames and the source {n}")


def by_command(video, out):
    n, fps = frames(video)
    d = tempfile.mkdtemp()
    try:
        subprocess.run(workspace.matte_args(video, d), check=True)
        mux(video, d, out, fps, n)
        print(f"portrait cutout with PORTRAIT_MATTE_CMD: {n} frames")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def portrait(video, out):
    n, fps = frames(video)
    d = tempfile.mkdtemp()
    code = '''
import subprocess, sys, numpy as np
from PIL import Image
from rembg import new_session, remove
video, d = sys.argv[1:3]
w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip().split(",")[:2])
p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
s = new_session("birefnet-portrait"); k = 1
while True:
    a = p.stdout.read(w * h * 3)
    if len(a) < w * h * 3: break
    remove(Image.fromarray(np.frombuffer(a, np.uint8).reshape(h, w, 3)), session=s, post_process_mask=True,
           only_mask=True).save(f"{d}/m_{k:05d}.png"); k += 1
'''
    try:
        subprocess.run(["uv", "run", "-q", "--python", "3.11", "--with", "numpy", "--with", "rembg[cpu]", "--with", "pillow",
                        "python", "-I", "-c", code, video, d], check=True)
        mux(video, d, out, fps, n)
        print(f"portrait cutout on this computer's CPU: {n} frames")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def fast(video, out):
    subprocess.run(hyperframes_cli() + ["remove-background", video, "-o", out, "--quality", "best"], check=True)
    print("fast cutout with HyperFrames remove-background")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("video")
ap.add_argument("out")
ap.add_argument("--engine", default="auto", choices=["auto", "portrait", "fast", "command"])
a = ap.parse_args()
if not os.path.exists(a.video):
    sys.exit(f"cutout: file not found: {a.video}")
engines = {"command": by_command, "portrait": portrait, "fast": fast}
if a.engine == "command" and not (os.getenv("PORTRAIT_MATTE_CMD") or workspace.command("matte")):
    sys.exit("cutout: --engine command needs PORTRAIT_MATTE_CMD (see --help)")
if a.engine != "auto":
    try:
        engines[a.engine](a.video, a.out)
    except (subprocess.CalledProcessError, RuntimeError, OSError) as e:
        sys.exit(f"cutout: the {a.engine} engine failed: {e}")
    sys.exit(0)
local = "fast" if MAC else "portrait"
if (os.getenv("PORTRAIT_MATTE_CMD") or workspace.command("matte")):
    try:
        by_command(a.video, a.out)
        sys.exit(0)
    except (subprocess.CalledProcessError, RuntimeError, OSError) as e:
        print(f"cutout: PORTRAIT_MATTE_CMD failed ({e}); using the {local} engine on this computer.", file=sys.stderr)
elif local == "fast":
    print("cutout: using the fast engine, which can keep what touches the silhouette (a chair). "
          "For the portrait model: --engine portrait (about 4 s per frame).", file=sys.stderr)
try:
    engines[local](a.video, a.out)
except (subprocess.CalledProcessError, RuntimeError, OSError) as e:
    sys.exit(f"cutout: the {local} engine failed: {e}")
