"""Reads the text of a frame and measures its letters on the picture: check-text-size.py and check-pace.py use it.

The size of a line is the font size its letters have as seen, on a canvas 1080 wide, whatever the composition declares: the
height of its ink over the share of the font size those letters take (an "x" is half of it, an "H" 0.69, a "p" goes 0.21
under the line). The same declared size in a font with small letters measures less, because it reads smaller. On type of
known size it is within 10%. Needs numpy and rapidocr-onnxruntime (which brings opencv).
"""
import re
import subprocess
import unicodedata

import cv2
import numpy as np

SURE = 0.7                                   # under it, what was read may not be text
OVER = {**dict.fromkeys("bdfhkl()[]{}/|\\", .74), **dict.fromkeys("!?%&$€#", .69), "t": .62}
UNDER = {**dict.fromkeys("gjpqy", .21), **dict.fromkeys("()[]{}/|\\", .16), **dict.fromkeys(",;", .13)}
_engine = []


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def words_in(text):
    return re.findall(r"[^\W_]{2,}|\d", plain(text))


def share(text):
    """(over the line, under it): the part of the font size that these letters take."""
    return max([.5] + [.69 if c.isupper() or c.isdigit() else OVER.get(c, .5) for c in text]), max([0] + [UNDER.get(c, 0) for c in text])


def size_of(frame, box, text):
    """The font size, in px, of a line read inside a box of four corners."""
    p = np.array(box, np.float32)
    width = (np.linalg.norm(p[1] - p[0]) + np.linalg.norm(p[2] - p[3])) / 2
    height = (np.linalg.norm(p[3] - p[0]) + np.linalg.norm(p[2] - p[1])) / 2
    em, air = sum(share(text)), height / 4
    w, h = int(width + 2 * air), int(height + 2 * air)
    to = np.float32([[air, air], [air + width, air], [air + width, air + height], [air, air + height]])
    crop = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(p, to), (w, h), borderMode=cv2.BORDER_REPLICATE)
    colors = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    cv2.setRNGSeed(1)
    ink = cv2.kmeans(colors, 2, None, (3, 20, 1), 2, cv2.KMEANS_PP_CENTERS)[1].reshape(h, w)       # the letters and what is behind
    if np.concatenate([ink[0], ink[-1], ink[:, 0], ink[:, -1]]).mean() >= .5:
        ink = 1 - ink
    rows = ink[:, int(air):int(w - air)].sum(1) >= max(2, .004 * w)
    top = low = h // 2
    while top > 0 and rows[top - 1]:
        top -= 1
    while low < h - 1 and rows[low + 1]:
        low += 1
    seen, boxed = (low - top + .5) / em, height / em
    return seen if .55 < seen / boxed < 1.4 else boxed                          # over a busy picture, the box is what there is


def read(frame):
    """[(text, size in px, (x, y, w, h))] of a frame in BGR, on the canvas 1080 wide."""
    if not _engine:
        from rapidocr_onnxruntime import RapidOCR
        _engine.append(RapidOCR(intra_op_num_threads=4, inter_op_num_threads=1))       # more of them only heat the computer
    out = []
    for box, text, sure in _engine[0](frame)[0] or []:
        x, y = np.min(box, 0)
        w, h = np.max(box, 0) - (x, y)
        if float(sure) >= SURE and not (h > 1.5 * w and len(text) > 2):        # what stands on its side is not measured
            out.append((text, size_of(frame, box, text), (float(x), float(y), float(w), float(h))))
    return out


def frames_of(path, fps=None, at=None):
    """The frames of a video or an image, in BGR and 1080 wide: --fps of them a second, or the one at a second."""
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
                          capture_output=True, text=True).stdout.strip().split(",")
    if len(info) < 2:
        raise ValueError(f"{path} cannot be read")
    h = round(int(info[1]) * 1080 / int(info[0]) / 2) * 2
    order = ["ffmpeg", "-nostdin", "-v", "error", *(["-ss", f"{at:.2f}"] if at is not None else []), "-i", str(path), "-an"]
    order += ["-vf", (f"fps={fps}," if fps else "") + f"scale=1080:{h}", *([] if fps else ["-frames:v", "1"]), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    run = subprocess.Popen(order, stdout=subprocess.PIPE)
    while len(raw := run.stdout.read(1080 * h * 3)) == 1080 * h * 3:
        yield np.frombuffer(raw, np.uint8).reshape(h, 1080, 3)
    run.stdout.close()
    if run.wait():
        raise ValueError(f"{path} cannot be read to its end")
