"""The creator's masks: those a matte command writes (cutout.py) and the creator's silhouette in single frames for the
checks (check-layouts.py), from the workspace's matte command when it has one, otherwise the portrait model on this
computer.

A matte command (PORTRAIT_MATTE_CMD, or the workspace's "matte" command; see cutout.py) writes one 8-bit grayscale PNG
mask per frame, white for the person, in frame order, numbered from m_00000.png or from m_00001.png. mask_files() reads
either numbering and refuses a set with gaps or with a mask more or less than the frames. Only the silhouette
functions need numpy and pillow, so cutout.py can read the masks with a plain python3.
"""
import os, re, subprocess, sys, tempfile

from edit_workspace import workspace


def matte_command():
    return bool(os.getenv("PORTRAIT_MATTE_CMD") or workspace.command("matte"))


def mask_files(d, n):
    """The n masks a matte command wrote in d, in frame order. RuntimeError if they are not exactly n without gaps."""
    nums = sorted(int(m.group(1)) for f in os.listdir(d) if (m := re.fullmatch(r"m_(\d{5})\.png", f)))
    if len(nums) != n:
        raise RuntimeError(f"{len(nums)} masks for {n} frames")
    if nums and (nums[0] not in (0, 1) or nums != list(range(nums[0], nums[0] + n))):
        raise RuntimeError("the masks are not numbered from m_00000 or m_00001 without gaps")
    return [os.path.join(d, f"m_{k:05d}.png") for k in nums]


def first_mask_number(d):
    """0 or 1: where the numbering of the masks in d starts (the -start_number of ffmpeg)."""
    nums = sorted(int(m.group(1)) for f in os.listdir(d) if (m := re.fullmatch(r"m_(\d{5})\.png", f)))
    return nums[0] if nums else 1


def _by_command(frames, workdir):
    import numpy as np
    from PIL import Image
    with tempfile.TemporaryDirectory(dir=workdir) as d:
        for i, img in enumerate(frames, 1):
            Image.fromarray(img).save(os.path.join(d, f"f_{i:05d}.png"))
        clip = os.path.join(d, "frames.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(d, "f_%05d.png"), "-c:v", "libx264",
                        "-crf", "4", "-pix_fmt", "yuv420p", clip], check=True)
        masks = os.path.join(d, "m")
        os.makedirs(masks)
        subprocess.run(workspace.matte_args(clip, masks), check=True)
        alphas = [np.asarray(Image.open(f).convert("L")) for f in mask_files(masks, len(frames))]
    if any(a.shape != img.shape[:2] for a, img in zip(alphas, frames)):
        raise RuntimeError("a mask has another size than its frame")
    return alphas


def _local(frames):
    import numpy as np
    from PIL import Image
    from rembg import new_session, remove
    session = new_session("birefnet-portrait")
    return [np.array(remove(Image.fromarray(img), session=session, post_process_mask=True))[:, :, 3] for img in frames]


def people(frames):
    """Probability (0 to 1) that each pixel of each RGB frame is a person, from MediaPipe's selfie segmentation on the
    CPU, a fraction of a second per frame. Coarse at the edges, but unlike the portrait model it marks no text, window
    or texture of a graphic."""
    import mediapipe as mp
    import numpy as np
    with mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=0) as seg:
        return [seg.process(np.ascontiguousarray(img)).segmentation_mask for img in frames]


def silhouettes(frames, workdir):
    """Alpha (0 to 255) of the person in each RGB frame, and the name of the engine that measured them.

    With a matte command, all the frames go in one run, as a 1 fps clip where mask n is frame n; if it fails, the
    portrait model (BiRefNet-portrait through rembg) runs on this computer's CPU, about 4 s per frame and 12 GB of memory.
    """
    if not frames:
        return [], "none"
    if matte_command():
        try:
            return _by_command(frames, workdir), "the workspace's matte command"
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
            print(f"portrait masks: the matte command failed ({e}); measuring with the portrait model on this computer",
                  file=sys.stderr)
    return _local(frames), "the portrait model on this computer"
