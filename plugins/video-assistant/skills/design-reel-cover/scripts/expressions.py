"""Rank real frames by expression and crop the best candidates to a cover slot."""
import argparse
import json
import os
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np


def candidate(frame, mesh, options):
    h, w = frame.shape[:2]
    result = mesh.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    if not result.multi_face_landmarks:
        return None
    points = np.array([(p.x * w, p.y * h) for p in result.multi_face_landmarks[0].landmark])
    x, y = points.min(axis=0)
    fw, fh = points.max(axis=0) - (x, y)
    if min(x, y, w-x-fw, h-y-fh) < 0 or fw < 24:
        return None

    def distance(a, b):
        return np.linalg.norm(points[a] - points[b]) / fw

    eyes = min(distance(159, 145), distance(386, 374))
    if eyes < options.get("minEye", .018):
        return None
    mouth = distance(13, 14)
    smile = distance(61, 291)
    face = frame[int(y):int(y+fh), int(x):int(x+fw)]
    detail = cv2.Laplacian(cv2.cvtColor(face, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
    score = (eyes - abs(mouth - options.get("mouth", .06)) +
             options.get("smile", .25) * smile + .01 * np.log1p(detail))
    width, height = options.get("size", [1080, 1920])
    ratio = width / height
    ch = min(h, w / ratio, fh / options.get("faceHeight", .32))
    cw = ch * ratio
    if cw < fw or ch < fh:
        return None
    left = round(np.clip(x + fw/2 - cw/2, 0, w-cw))
    top = round(np.clip(y + fh/2 - ch * options.get("centerY", .38), 0, h-ch))
    if left > x or top > y or left+cw < x+fw or top+ch < y+fh:
        return None
    crop = frame[top:top+round(ch), left:left+round(cw)]
    return score, cv2.resize(crop, (width, height), interpolation=cv2.INTER_LANCZOS4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analyze-video/scripts"))
    try:
        from video_context import CONFIG  # the workspace, found as every script finds it
        options = CONFIG.get("cover", {})
    except ImportError:
        file = Path(os.getenv("WORKSPACE_ROOT") or ".") / "video-assistant.json"
        options = json.loads(file.read_text()).get("cover", {}) if file.exists() else {}
    video = cv2.VideoCapture(args.video)
    fps = video.get(cv2.CAP_PROP_FPS)
    if not fps:
        parser.error("Cannot read video frame rate")
    step = max(1, round(fps * options.get("interval", .5)))
    best = []
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True) as mesh:
        index = 0
        while video.grab():
            if index % step == 0:
                ok, frame = video.retrieve()
                match = candidate(frame, mesh, options) if ok else None
                if match:
                    best.append((match[0], index, match[1]))
                    best.sort(key=lambda item: item[0], reverse=True)
                    del best[options.get("count", 3):]
            index += 1
    video.release()
    if not best:
        parser.error("No suitable face found. Review the frame sheet.")
    args.folder.mkdir(parents=True, exist_ok=True)
    for rank, (score, index, image) in enumerate(best, 1):
        output = args.folder / f"{rank}-{index}.png"
        if not cv2.imwrite(str(output), image):
            raise OSError(output)
        print(f"{output} at {index/fps:.3f}s (score {score:.3f})")


if __name__ == "__main__":
    main()
