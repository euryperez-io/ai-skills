#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "pillow==13.0.0",
#   "pillow-heif==1.9.0",
#   "ssimulacra2==0.3.0",
#   "numpy==2.2.6",
#   "scipy==1.15.3",
#   "mozjpeg-lossless-optimization==1.3.3",
# ]
# ///
"""Measure, correct and compress images for the web, screenshots and social networks.

  optimize_images.py measure  FILE...            numbers and a proposal, writes nothing
  optimize_images.py optimize FILE... --out DIR  crop, correct, compress, verify, report
  optimize_images.py verify   FILE...            fail if a file still carries metadata

The originals are only read. See SKILL.md for the options and references/ for the margins.
"""

from __future__ import annotations

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")  # the images run in parallel, not the math inside each one

import argparse
import concurrent.futures as futures
import io
import json
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np
import pillow_heif
from PIL import Image, ImageCms, ImageOps

import light

pillow_heif.register_heif_opener()

READS = {"HEIF", "JPEG", "MPO", "PNG", "WEBP", "AVIF", "TIFF"}
EXTENSION = {"avif": "avif", "webp": "webp", "jpeg": "jpg", "png": "png"}
SUPPORT = {"avif": 0, "webp": 1, "png": 2, "jpeg": 2}  # how widely each format opens

# floor: lowest SSIMULACRA2 score allowed. From 80 the loss is not noticed side by side at
# full size; from 90, not even flipping between both images.
PROFILES = {
    "web": {"formats": ("avif", "webp", "jpeg"), "widths": (480, 960, 1600), "floor": 80, "light": "fix"},
    "screenshot": {"formats": ("avif", "webp", "png"), "widths": None, "floor": 90, "light": "off"},
    "social": {"formats": ("jpeg",), "widths": (1080,), "floor": 90, "light": "fix", "max_bytes": 8_000_000},
}
SIZES = {"feed": (1080, 1350), "square": (1080, 1080), "story": (1080, 1920), "link": (1200, 627)}
QUALITY = {"avif": (30, 95), "webp": (40, 98), "jpeg": (50, 96)}
COLOR_LIMITS = {"avif": 82, "webp": 95, "jpeg": 90}  # from this quality, halving the color may not pay off
TILE = 256


class ImageError(Exception):
    pass


# ---------------------------------------------------------------- opening


def open_upright(path: Path) -> tuple[Image.Image, dict]:
    """8-bit sRGB pixels, straightened and with nothing else attached."""
    try:
        source = Image.open(path)
        source.load()  # a file cut short opens well and only fails here
    except Exception as error:
        raise ImageError(f"cannot read it ({error})") from None
    if source.format not in READS:
        raise ImageError(f"{source.format} is not supported")
    if source.format != "MPO" and getattr(source, "n_frames", 1) > 1:
        raise ImageError("it is animated; this tool only handles still images")
    info = {"format": source.format, "bytes": path.stat().st_size, "icc": bool(source.info.get("icc_profile"))}
    exif = source.getexif()
    info["turned"] = exif.get(0x0112, 1) not in (0, 1)
    info["mode"] = source.mode
    credit = [str(exif.get(tag) or "").strip(" \0") for tag in (0x013B, 0x8298)]  # artist and copyright
    info["credit"] = ", ".join(dict.fromkeys(c for c in credit if c))
    profile = source.info.get("icc_profile")
    image = ImageOps.exif_transpose(source)
    if image.mode.startswith("I;16") or image.mode == "I":
        image = Image.fromarray((np.asarray(image).astype(np.float32) / 257).clip(0, 255).astype(np.uint8))
    transparent = "A" in image.getbands() or "transparency" in image.info
    alpha = image.convert("RGBA").getchannel("A") if transparent else None
    if profile:
        try:
            base = image if image.mode in ("RGB", "CMYK", "L") else image.convert("RGB")
            srgb = ImageCms.createProfile("sRGB")
            image = ImageCms.profileToProfile(
                base, ImageCms.ImageCmsProfile(io.BytesIO(profile)), srgb, outputMode="RGB"
            )
        except (ImageCms.PyCMSError, OSError):
            info["icc_error"] = True
    image = image.convert("RGB")
    if alpha is not None and alpha.getextrema()[0] < 255:
        image.putalpha(alpha)
    info["size"] = image.size
    return Image.fromarray(np.asarray(image)), info  # a fresh image: no EXIF, XMP or profile travels with it


def same_file_clean(path: Path, info: dict, image: Image.Image) -> dict | None:
    """The original without its metadata, when it can be delivered as it is.

    Only if it still shows the same pixels once its orientation, profile and notes are gone.
    """
    form = {"JPEG": "jpeg", "WEBP": "webp", "PNG": "png", "AVIF": "avif"}.get(info["format"])
    if not form or info["mode"] not in ("RGB", "RGBA", "L", "LA", "P", "1"):
        return None
    try:
        data = without_metadata(path.read_bytes())
        shown = Image.open(io.BytesIO(data)).convert(image.mode)
    except Exception:
        return None
    if leftovers(data) or shown.size != image.size:
        return None
    if np.abs(np.asarray(shown).astype(np.int16) - np.asarray(image)).max() > 2:
        return None
    return {"form": form, "data": data, "width": image.width, "height": image.height}


def is_graphic(image: Image.Image) -> bool:
    """Screenshots and drawings repeat the exact same pixel next to itself; photos seldom do.

    A photo that was already compressed hard reaches two thirds of repeated pixels, so the
    line is above that. --profile settles the images near it.
    """
    pixels = np.asarray(image.convert("RGB"))
    return float((pixels[:, 1:] == pixels[:, :-1]).all(-1).mean()) > 0.68


def crop_box(size, aspect=None, focus=(0.5, 0.5), place=(0.5, 0.4), zoom=1.0, center=False):
    """Largest box of that aspect that holds the focus, in pixels of the upright image."""
    w, h = size
    ratio = aspect or w / h
    fx, fy = focus[0] * w, focus[1] * h
    cw = min(w, h * ratio)
    if center:
        cw = min(cw, 2 * min(fx, w - fx))
    cw = cw / max(zoom, 1.0)
    ch = cw / ratio
    left = min(max(fx - place[0] * cw, 0), w - cw)
    top = min(max(fy - place[1] * ch, 0), h - ch)
    box = (round(left), round(top), min(w, round(left + cw)), min(h, round(top + ch)))
    if box[2] - box[0] < 16 or box[3] - box[1] < 16:
        raise ImageError("the crop is empty: the focus is on the very edge")
    return box


def on_the_grid(box, size):
    """The same crop moved to the blocks of the JPEG it comes from, at most 8 pixels away.

    Compressing again over the same blocks adds almost no new loss, so the file comes out much lighter.
    """
    x, y = (
        min(round(start / 16) * 16, (whole - (end - start)) // 16 * 16)
        for start, end, whole in ((box[0], box[2], size[0]), (box[1], box[3], size[1]))
    )
    return (x, y, x + box[2] - box[0], y + box[3] - box[1])


def to_box(subject, size, box):
    """A subject given over the whole image, in fractions of the crop. None if it fell out."""
    x0, y0 = subject[0] * size[0] - box[0], subject[1] * size[1] - box[1]
    x1, y1 = x0 + subject[2] * size[0], y0 + subject[3] * size[1]
    w, h = box[2] - box[0], box[3] - box[1]
    x0, y0, x1, y1 = max(0, x0) / w, max(0, y0) / h, min(w, x1) / w, min(h, y1) / h
    return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None


def fit(image: Image.Image, width: int, height=None) -> Image.Image:
    height = height or round(image.height * width / image.width)
    return image if (width, height) == image.size else image.resize((width, height), Image.LANCZOS)


# ---------------------------------------------------------------- compressing


def encode(image: Image.Image, form: str, quality: int, full_color=False) -> bytes:
    out = io.BytesIO()
    if form == "avif":
        image.save(out, "AVIF", quality=quality, speed=4, subsampling="4:4:4" if full_color else "4:2:0")
    elif form == "webp":
        # WebP always halves the color; sharp_yuv keeps colored edges cleaner.
        image.save(out, "WEBP", quality=quality, method=6, alpha_quality=100, use_sharp_yuv=full_color)
    else:
        import mozjpeg_lossless_optimization as mozjpeg

        image.save(out, "JPEG", quality=quality, optimize=True, progressive=True, subsampling=0 if full_color else 2)
        return mozjpeg.optimize(out.getvalue())
    return out.getvalue()


def lossless(image: Image.Image, form: str) -> bytes:
    out = io.BytesIO()
    if form == "webp":
        image.save(out, "WEBP", lossless=True, quality=100, method=6, exact=False)
        return out.getvalue()
    small = image
    colors = image.getcolors(256) if image.mode == "RGB" else None
    if colors:
        small = image.quantize(len(colors), dither=Image.Dither.NONE)
        if not np.array_equal(np.asarray(small.convert("RGB")), np.asarray(image)):
            small = image
    small.save(out, "PNG", optimize=True)
    return out.getvalue()


def _flat(image, shade):
    if image.mode != "RGBA":
        return image.convert("RGB")
    base = Image.new("RGB", image.size, (shade,) * 3)
    base.paste(image, mask=image.getchannel("A"))
    return base


def _score(a: Image.Image, b: Image.Image) -> float:
    from ssimulacra2 import compute_ssimulacra2

    files = []
    for image in (a, b):
        out = io.BytesIO()
        image.save(out, "BMP")
        out.seek(0)
        files.append(out)
    return float(compute_ssimulacra2(*files))


def score(reference: Image.Image, data: bytes, tiles=False) -> float:
    """SSIMULACRA2 of the result; with tiles, that of its worst detailed corner."""
    result = Image.open(io.BytesIO(data))
    result.load()
    shades = (255, 0) if reference.mode == "RGBA" else (255,)
    worst = 100.0
    for shade in shades:
        a, b = _flat(reference, shade), _flat(result, shade)
        if min(a.size) < 16:
            worst = min(worst, 100.0 if np.array_equal(np.asarray(a), np.asarray(b)) else 0.0)
            continue
        worst = min(worst, _score(a, b))
        if tiles and min(a.size) >= TILE:
            gray = np.asarray(a.convert("L")).astype(np.float32)
            boxes = [
                (x, y, x + TILE, y + TILE)
                for y in range(0, a.height - TILE + 1, TILE)
                for x in range(0, a.width - TILE + 1, TILE)
            ]
            detail = lambda t: float(np.abs(np.diff(gray[t[1] : t[3], t[0] : t[2]], axis=1)).mean())
            for box in sorted(boxes, key=detail, reverse=True)[:6]:
                worst = min(worst, _score(a.crop(box), b.crop(box)))
    return worst


def smallest(image: Image.Image, form: str, floor: float, strict=False) -> dict:
    """Smallest file of a format whose loss stays under the visible limit."""
    if form == "png":
        return {"data": lossless(image, "png"), "quality": "lossless", "score": 100.0}
    if form == "jpeg":
        image = _flat(image, 255)
    best = None
    for full_color in (True,) if strict else (False, True):
        low, high = QUALITY[form]
        tried = {}

        def attempt(quality):
            data = encode(image, form, quality, full_color)
            tried[quality] = (score(image, data, tiles=strict), data)
            return tried[quality][0]

        top = attempt(high)
        if top < floor:
            continue  # halving the color costs too much here; try again with all of it
        good, bad = high, low - 1
        guess = {"avif": 72, "webp": 90, "jpeg": 84}[form] if floor < 85 else (high + low) // 2 + 12
        while good - bad > 1:
            quality = min(max(guess, bad + 1), good - 1)
            if attempt(quality) >= floor:
                good = quality
            else:
                bad = quality
            # Aim with the two nearest results, never leaving the open interval.
            if bad in tried and good - bad > 1:
                a, b = tried[bad][0], tried[good][0]
                guess = bad + max(1, min(good - bad - 1, round((floor - a) / max(b - a, 0.1) * (good - bad))))
            else:
                guess = (good + bad) // 2
        data = tried[good][1]
        if best is None or len(data) < len(best["data"]):
            best = {"data": data, "quality": good, "score": tried[good][0], "color": "full" if full_color else "half"}
        if good < COLOR_LIMITS[form]:
            break
        # The rest of the quality only makes up for the lost color: keeping it whole may weigh less.
    if form == "webp" and (strict or best is None):
        whole = lossless(image, "webp")
        if best is None or len(whole) <= len(best["data"]):
            return {"data": whole, "quality": "lossless", "score": 100.0}
    if best is None:
        data = encode(image, form, QUALITY[form][1], True)
        best = {"data": data, "quality": QUALITY[form][1], "score": score(image, data, tiles=strict), "color": "full"}
        best["below_floor"] = True
    return best


# ---------------------------------------------------------------- metadata


def without_metadata(data: bytes) -> bytes:
    """The same compressed pixels without EXIF, GPS, XMP, comments or profile."""
    if data[:2] == b"\xff\xd8":
        import mozjpeg_lossless_optimization as mozjpeg

        return mozjpeg.optimize(data)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kept, at = b"", 12
        while at + 8 <= len(data):
            name, size = data[at : at + 4], struct.unpack("<I", data[at + 4 : at + 8])[0]
            chunk = data[at : at + 8 + size + size % 2]
            if name == b"VP8X":
                chunk = chunk[:8] + bytes([chunk[8] & ~0b00101100]) + chunk[9:]  # no profile, EXIF or XMP
            if name in (b"VP8 ", b"VP8L", b"VP8X", b"ALPH"):
                kept += chunk
            at += len(chunk)
        return b"RIFF" + struct.pack("<I", len(kept) + 4) + b"WEBP" + kept
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        kept, at = data[:8], 8
        while at + 8 <= len(data):
            size, name = struct.unpack(">I", data[at : at + 4])[0], data[at + 4 : at + 8]
            if name in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
                kept += data[at : at + 12 + size]
            at += 12 + size
        return kept
    return data  # an AVIF is only kept when it carried nothing


def leftovers(data: bytes) -> list[str]:
    """Metadata blocks found by walking the file itself, not by asking the library that wrote it."""
    found = []
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 4 <= len(data) and data[at] == 0xFF:
            marker, size = data[at + 1], struct.unpack(">H", data[at + 2 : at + 4])[0]
            if marker == 0xDA:
                break
            if marker == 0xFE or (0xE1 <= marker <= 0xEF and marker != 0xEE):
                found.append(f"{'COM' if marker == 0xFE else f'APP{marker - 0xE0}'} {data[at + 4 : at + 14]!r}")
            at += 2 + size
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        at = 12
        while at + 8 <= len(data):
            name, size = data[at : at + 4], struct.unpack("<I", data[at + 4 : at + 8])[0]
            if name in (b"EXIF", b"XMP ", b"ICCP"):
                found.append(name.decode().strip())
            at += 8 + size + size % 2
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        at = 8
        while at + 8 <= len(data):
            size, name = struct.unpack(">I", data[at : at + 4])[0], data[at + 4 : at + 8]
            if name in (b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"iCCP", b"tIME"):
                found.append(name.decode())
            at += 12 + size
    elif data[4:8] == b"ftyp":
        at = 0
        while at + 8 <= len(data):
            size, name = struct.unpack(">I4s", data[at : at + 8])
            if size == 1:
                size = struct.unpack(">Q", data[at + 8 : at + 16])[0]
            size = size or len(data) - at
            if name == b"meta":
                meta = data[at : at + size]
                found += [label for mark, label in ((b"Exif", "Exif"), (b"rdf+xml", "XMP"), (b"colrprof", "ICC")) if mark in meta]
            at += max(size, 8)
    else:
        found.append("unknown file type")
    try:
        exif = Image.open(io.BytesIO(data)).getexif()
        if exif.get_ifd(0x8825):
            found.append("GPS")
        elif len(exif):
            found.append("EXIF tags")
    except Exception as error:
        found.append(f"unreadable ({error})")
    return found


# ---------------------------------------------------------------- one image


def _formats(usual, image):
    """JPEG has no transparency: PNG takes its place, except where JPEG is all that is accepted."""
    if image.mode != "RGBA" or usual == ("jpeg",):
        return usual
    return tuple("png" if f == "jpeg" else f for f in usual)


def prepare(job: dict) -> dict:
    """Crop, scale to the largest width, measure and correct."""
    path = Path(job["src"])
    image, info = open_upright(path)
    graphic = {"web": False, "screenshot": True}.get(job["profile"], is_graphic(image))
    profile = job["profile"] or ("screenshot" if graphic else "web")
    base = PROFILES[profile]
    size = SIZES[job["size"]] if job["size"] else None
    aspect = size[0] / size[1] if size else job["aspect"]
    box = (0, 0, *image.size)
    if aspect or job["zoom"] > 1:
        focus = job["focus"]
        if not focus and job["subject"]:
            x, y, w, h = job["subject"]
            focus = (x + w / 2, y + h / 2)
        box = crop_box(image.size, aspect, focus or (0.5, 0.5), job["place"], job["zoom"], job["center"])
    asked = (size[0],) if size else job["widths"] or base["widths"] or (box[2] - box[0],)
    if info["format"] in ("JPEG", "MPO") and not info["turned"] and box[2] - box[0] <= max(asked):
        box = on_the_grid(box, image.size)
    subject = to_box(job["subject"], image.size, box) if job["subject"] else None
    cut = image.crop(box)
    if job["min_width"] and cut.width < job["min_width"]:
        raise ImageError(f"the crop is {cut.width} px wide, under the {job['min_width']} asked for")
    widths = sorted({w for w in asked if w <= cut.width} | ({cut.width} if max(asked) > cut.width else set()))
    if job["no_width"] and len(widths) > 1:
        raise ImageError("--no-width needs a single width")
    height = lambda w: size[1] if size and w == size[0] else (round(w / aspect) if aspect else None)
    master = fit(cut, widths[-1], height(widths[-1]))
    mode = job["light"] or ("off" if graphic and not job["by_hand"] else base["light"])
    report, plain = None, master
    if mode != "off":
        rgb = np.asarray(master.convert("RGB"))
        if mode == "fix":
            fixed, report = light.correct(rgb, subject, job["by_hand"], job["lit"])
        else:
            m = light.measure(rgb, subject, job["lit"])
            report = {"before": m, "after": m, "proposed": light.propose(m), "applied": {}, "dropped": {}}
            report["notes"], fixed = light.notes(m), rgb
        if fixed is not rgb:
            master = Image.fromarray(fixed)
            if plain.mode == "RGBA":
                master.putalpha(plain.getchannel("A"))
    # An image nobody changed may already be lighter than anything made from it.
    original = None
    if master is plain and cut.size == image.size:
        # At its own size, or larger than the widths of the page when those were not chosen by hand.
        if master.size == image.size or (profile == "web" and not job["widths"]):
            original = same_file_clean(path, info, image)
    if original:
        original["free"] = not job["formats"] and profile != "social"
    out = {
        "name": job["name"] or path.stem.replace(" ", "-").lower(),
        "src": str(path),
        "info": info,
        "profile": profile,
        "graphic": graphic,
        "box": box,
        "light": report,
        "mode": mode,
        "floor": job["floor"] or base["floor"],
        "formats": job["formats"] or _formats(base["formats"], master),
        "max_bytes": job["max_bytes"] or base.get("max_bytes"),
        "no_width": job["no_width"],
        "versions": {w: fit(master, w, height(w)) for w in widths},
        "plain": plain,
        "original": original,
    }
    return out


def takes_the_place(original, form):
    """The original stands for its own format or, with no formats chosen by hand, for the one that opens everywhere."""
    if not original:
        return False
    return original["form"] == form or (original["free"] and SUPPORT[original["form"]] == SUPPORT[form] == 2)


def compress(task: dict) -> dict:
    image, form = task["image"], task["form"]
    result = smallest(image, form, task["floor"], task["strict"]) | {"form": form, "width": image.width, "height": image.height}
    result["asked"] = form
    original = task["original"]
    if takes_the_place(original, form) and len(original["data"]) <= len(result["data"]):
        kept = {k: original[k] for k in ("data", "form", "width", "height")}
        result = kept | {"asked": form, "quality": "original", "score": 100.0}
        form = result["form"]
    limit = task["max_bytes"]
    if limit and len(result["data"]) > limit:
        raise ImageError(f"{form} at {image.width} px weighs {len(result['data'])} bytes, over the {limit} allowed")
    left = leftovers(result["data"])
    if left:
        raise ImageError(f"{form} still carries metadata: {', '.join(left)}")
    return result


# ---------------------------------------------------------------- command line


def _numbers(text, count, kind=float):
    values = tuple(kind(v) for v in str(text).split(",")) if not isinstance(text, (list, tuple)) else tuple(text)
    if count and len(values) != count:
        raise argparse.ArgumentTypeError(f"expected {count} values separated by commas, got {text!r}")
    return values


def _aspect(text):
    if isinstance(text, (int, float)):
        return float(text)
    a, _, b = text.replace("x", ":").partition(":")
    return float(a) / float(b or 1)


def _by_hand(items):
    pairs = items.items() if isinstance(items, dict) else (i.split("=", 1) for i in items)
    out = {}
    for name, value in pairs:
        name = name.replace("-", "_")
        if name not in light.STEPS:
            raise argparse.ArgumentTypeError(f"{name} is not one of {', '.join(light.STEPS)}")
        out[name] = float(value)
    return out


FULL = (1_000_000,)  # wider than any image, so it ends in all the width there is

CONVERT = {
    "widths": lambda v: FULL if v == "full" else _numbers(v, 0, int),
    "formats": lambda v: tuple(v.replace("jpg", "jpeg").split(",")) if isinstance(v, str) else tuple(v),
    "aspect": _aspect,
    "focus": lambda v: _numbers(v, 2),
    "place": lambda v: _numbers(v, 2),
    "subject": lambda v: _numbers(v, 4),
    "by_hand": _by_hand,
}


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = p.add_subparsers(dest="command", required=True)
    for name, text in (
        ("measure", "numbers and a proposal, writes nothing"),
        ("optimize", "crop, correct, compress, verify, report"),
        ("verify", "fail if a file still carries metadata"),
        ("margins", "print the margins and limits as JSON"),
    ):
        c = commands.add_parser(name, help=text)
        if name == "margins":
            continue
        c.add_argument("files", nargs="*", type=Path)
        if name == "verify":
            continue
        c.add_argument("--jobs", type=Path, help="JSON list of {src, name, ...options}; the options here are its defaults")
        c.add_argument("--profile", choices=PROFILES, help="web for photos and screenshot for graphics when omitted")
        c.add_argument("--size", choices=SIZES, help="exact size of a network: " + ", ".join(f"{k} {w}x{h}" for k, (w, h) in SIZES.items()))
        c.add_argument("--widths", type=CONVERT["widths"], help="480,960,1600, or full. Never larger than the crop")
        c.add_argument("--no-width", action="store_true", help="name.jpg instead of name-1080.jpg; for a single width")
        c.add_argument("--aspect", type=_aspect, help="16:10")
        c.add_argument("--focus", type=CONVERT["focus"], help="X,Y of what matters, 0 to 1 over the upright image")
        c.add_argument("--place", type=CONVERT["place"], default=(0.5, 0.4), help="where the focus falls in the crop (0.5,0.4)")
        c.add_argument("--center", action="store_true", help="tighten the crop until the focus is in the middle of its width")
        c.add_argument("--zoom", type=float, default=1.0, help="2 crops to half the size")
        c.add_argument("--min-width", type=int, help="fail when the crop has fewer real pixels")
        c.add_argument("--subject", type=CONVERT["subject"], help="X,Y,W,H of the face or main object, 0 to 1")
        c.add_argument("--lit", type=float, help="lightness of that same face or object in a photo where it is well lit, from measure")
        c.add_argument("--light", choices=("fix", "measure", "off"), help="fix for photos and off for graphics when omitted")
        c.add_argument("--set", dest="by_hand", action="append", default=[], metavar="STEP=VALUE", help="a correction by hand; 0 turns it off")
        c.add_argument("--formats", type=CONVERT["formats"], help="avif,webp,jpeg,png")
        c.add_argument("--floor", type=float, help="lowest SSIMULACRA2 score allowed")
        c.add_argument("--max-bytes", type=int)
        c.add_argument("--json", type=Path, help="also write the report here")
        c.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) // 2)))
        if name == "optimize":
            c.add_argument("--out", type=Path, required=True)
            c.add_argument("--name", help="base name of the files, for a single image")
            c.add_argument("--compare", type=Path, help="folder for before and after pictures of each photo")
            c.add_argument("--force", action="store_true", help="replace files of an earlier run")
    return p


OPTIONS = "profile size widths aspect focus place center zoom min_width subject lit light by_hand formats floor max_bytes no_width".split()


def read_jobs(args) -> list[dict]:
    base = {k: getattr(args, k) for k in OPTIONS}
    base["by_hand"] = _by_hand(base["by_hand"])
    jobs = [base | {"src": str(f), "name": getattr(args, "name", None)} for f in args.files]
    if args.jobs:
        for entry in json.loads(args.jobs.read_text()):
            own = {("by_hand" if k == "set" else k.replace("-", "_")): v for k, v in entry.items()}
            unknown = set(own) - set(OPTIONS) - {"src", "name"}
            if unknown or "src" not in own:
                raise SystemExit(f"{args.jobs}: {'unknown ' + ', '.join(sorted(unknown)) if unknown else 'src is missing'}")
            own = {k: CONVERT[k](v) if k in CONVERT else v for k, v in own.items()}
            src = Path(own["src"])
            own["src"] = str(src if src.is_absolute() else args.jobs.parent / src)
            jobs.append(base | {"name": None} | own)
    if not jobs:
        raise SystemExit("no images: give files or --jobs")
    if len(jobs) > 1 and getattr(args, "name", None):
        raise SystemExit("--name is for a single image; use --jobs to name several")
    return jobs


def size_text(count):
    return f"{count / 1_000_000:.1f} MB" if count >= 1_000_000 else f"{count / 1000:.0f} KB"


def _guarded(call, item):
    try:
        return call(item), None
    except ImageError as error:
        return None, str(error)
    except Exception as error:  # one bad image never stops the others
        return None, f"{type(error).__name__}: {error}"


def light_table(items):
    rows = ["| Image | White point | Burnt | Crushed | Median | Contrast | Cast | Color | Grain | Blur | Subject | Around |", "|---|" + "---:|" * 11]
    for item in items:
        if not item["light"]:
            continue
        a, b = item["light"]["before"], item["light"]["after"]

        def cell(key, form="{:.0f}", scale=1):
            if key not in a:
                return ""
            x, y = form.format(a[key] * scale), form.format(b[key] * scale)
            return x if x == y else f"{x} → {y}"

        cells = [cell("white_point", "{:.0f} %", 100), cell("burnt", "{:.1f} %"), cell("crushed", "{:.1f} %"), cell("median")]
        cells += [cell("contrast"), cell("cast", "{:.1f}"), cell("saturation"), cell("grain", "{:.2f}")]
        rows.append(f"| {item['name']} | " + " | ".join(cells + [cell("blur", "{:.2f}"), cell("subject_light"), cell("around_light")]) + " |")
    return "\n".join(rows) if len(rows) > 2 else ""


def weight_table(items):
    rows = ["| Image | Original | Format | Size | Quality | Score | Weight | Saved |", "|---|---|---|---|---:|---:|---:|---:|"]
    for item in items:
        first = f"{item['info']['format']} {item['info']['size'][0]}×{item['info']['size'][1]}, {size_text(item['info']['bytes'])}"
        for f in item["files"]:
            saved = 1 - f["bytes"] / item["info"]["bytes"]
            mark = " (under the floor)" if f.get("below_floor") else ""
            rows.append(
                f"| {item['name']} | {first} | {f['form'].upper()} | {f['width']}×{f['height']} | {f['quality']} "
                f"| {f['score']:.1f}{mark} | {size_text(f['bytes'])} | {saved * 100:.0f} % |"
            )
            first = ""
    return "\n".join(rows)


def save(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(handle, "wb") as file:
        file.write(data)
    os.chmod(temporary, 0o666 & ~_umask())
    os.replace(temporary, path)


def _umask():
    value = os.umask(0)
    os.umask(value)
    return value


def file_ids(paths) -> set:
    """What the disk calls each file: IMG.JPG and img.jpg are one where case does not count."""
    found = set()
    for path in paths:
        try:
            status = os.stat(path)
        except OSError:
            continue  # it could not be read either, and that is already reported
        found.add((status.st_dev, status.st_ino))
    return found


def check_free(path: Path, originals: set, force: bool):
    if file_ids([path]) & originals:
        raise SystemExit(f"{path} is one of the originals; choose another --out")
    if path.exists() and not force:
        raise SystemExit(f"{path} already exists; use --force to replace it")


def not_worth_serving(files: list[dict], original_bytes: int) -> set:
    """Formats that a more widely opened one makes useless.

    Because that one weighs the same or less, or because it stays under the original and this one does not.
    """
    weights = {}
    for f in files:
        weights.setdefault(f["asked"], {})[f["width"]] = len(f["data"])
    out = set()
    for form, mine in weights.items():
        for other, theirs in weights.items():
            covers = len(theirs) >= len(mine) and max(theirs) >= max(mine)
            if SUPPORT[other] <= SUPPORT[form] or not covers:
                continue
            largest_first = zip(sorted(mine, reverse=True), sorted(theirs, reverse=True))
            extra = sum(mine[a] - theirs[b] for a, b in largest_first)
            if extra >= 0 or max(mine.values()) > original_bytes >= max(theirs.values()):
                out.add(form)
    return out


def side_by_side(item, path: Path):
    """The crop before correcting beside the lightest file of the largest width that came out."""
    width = max(f["width"] for f in item["files"])
    best = min((f for f in item["files"] if f["width"] == width), key=lambda f: f["bytes"])
    before, after = _flat(item["plain"], 255), _flat(Image.open(best["path"]), 255)
    width = min(before.width, after.width)
    before, after = fit(before, width), fit(after, width)
    pair = Image.new("RGB", (width * 2 + 24, max(before.height, after.height)), "white")
    pair.paste(before, (0, 0))
    pair.paste(after, (width + 24, 0))
    out = io.BytesIO()
    pair.save(out, "JPEG", quality=92, subsampling=0)
    save(path, out.getvalue())


def run(args) -> int:
    jobs = read_jobs(args)
    failed = []
    with futures.ProcessPoolExecutor(args.workers) as pool:
        ready = []
        for job, (item, error) in zip(jobs, pool.map(_guarded, [prepare] * len(jobs), jobs)):
            failed.append(f"{job['src']}: {error}") if error else ready.append(item)
        names = [i["name"].casefold() for i in ready]
        for item in ready:
            if names.count(item["name"].casefold()) > 1:
                raise SystemExit(f"two images would be called {item['name']}: give each a name in --jobs")
        if args.command == "optimize":
            originals = file_ids(j["src"] for j in jobs)
            place = lambda item, width, form: (
                args.out / f"{item['name']}{'' if item['no_width'] else f'-{width}'}.{EXTENSION[form]}"
            )
            compared = lambda item: args.compare / f"{item['name']}-before-after.jpg"
            tasks = []
            for index, item in enumerate(ready):
                for width, image in item["versions"].items():
                    for form in item["formats"]:
                        check_free(place(item, width, form), originals, args.force)
                        original = item["original"] if width == max(item["versions"]) else None
                        if takes_the_place(original, form):
                            check_free(place(item, original["width"], original["form"]), originals, args.force)
                        tasks.append(
                            {
                                "index": index,
                                "image": image,
                                "form": form,
                                "floor": item["floor"],
                                "strict": item["graphic"],
                                "max_bytes": item["max_bytes"],
                                "original": original,
                            }
                        )
                if args.compare:
                    check_free(compared(item), originals, True)
            order = sorted(range(len(tasks)), key=lambda i: -tasks[i]["image"].width)  # long ones first
            done = {}
            for i, (result, error) in zip(order, pool.map(_guarded, [compress] * len(tasks), [tasks[i] for i in order])):
                failed.append(f"{ready[tasks[i]['index']]['src']}: {error}") if error else done.__setitem__(i, result)
            for index, item in enumerate(ready):
                mine = [r for i, r in sorted(done.items()) if tasks[i]["index"] == index]
                left_out = not_worth_serving(mine, item["info"]["bytes"])
                item["left_out"] = [f for f in SUPPORT if f in left_out]
                item["files"] = []
                for result in mine:
                    if result.pop("asked") in left_out:
                        continue
                    path = place(item, result["width"], result["form"])
                    data = result.pop("data")
                    save(path, data)
                    left = leftovers(path.read_bytes())
                    if left:
                        path.unlink()
                        failed.append(f"{path}: still carries metadata ({', '.join(left)}); deleted")
                        continue
                    item["files"].append(result | {"path": str(path), "bytes": len(data)})
                if args.compare and item["files"]:
                    side_by_side(item, compared(item))
    table = light_table(ready)
    if table:
        print(table + "\n")
    for item in ready:
        if item["graphic"]:
            print(f"- {item['name']}: treated as a graphic (--profile web if it is a photo).")
        if item["info"].get("icc_error"):
            print(f"- {item['name']}: WARNING, its color profile cannot be used, so its colors were read as sRGB. Compare them with the original.")
        if item["info"]["credit"]:
            print(f"- {item['name']}: the original credits {item['info']['credit']}. The credit goes with the metadata, so give it in the text.")
        if item["light"]:
            would = item["mode"] == "measure" or args.command == "measure"
            text = light.sentence(item["light"], applied=not would)
            print(f"- {item['name']}: {'would correct. ' if would and item['light']['proposed'] else ''}{text}")
        for form in item.get("left_out", []):
            print(f"- {item['name']}: {form.upper()} left out: a format that opens in more places weighs less, or this one weighed more than the original.")
        kept = [f for f in item.get("files", []) if f["quality"] == "original"]
        for f in kept:
            print(f"- {item['name']}: the original {f['form'].upper()} was already lighter, so it is kept as it was, at {f['width']} px and without its metadata.")
        heavy = [f for f in item.get("files", []) if f["bytes"] > item["info"]["bytes"]]
        if heavy:
            sizes = ", ".join(f"{f['form'].upper()} at {f['width']} px" for f in heavy)
            print(f"- {item['name']}: {sizes} weighs more than the original, which was already compressed hard. It stays because nothing lighter opens everywhere.")
    if args.command == "optimize":
        print("\n" + weight_table(ready))
        count = sum(len(i["files"]) for i in ready)
        print(f"\n{count} files in {args.out}, checked: no EXIF, GPS, XMP or profile in any of them.")
    if args.json:
        rest = [{k: v for k, v in i.items() if k not in ("versions", "plain", "original")} for i in ready]
        save(args.json, json.dumps(rest, indent=1, default=float).encode())
    for line in failed:
        print(f"ERROR {line}", file=sys.stderr)
    return 1 if failed else 0


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    if args.command == "margins":
        print(json.dumps({"margins": light.MARGINS, "limits": light.LIMITS, "costs": light.COSTS}, indent=1))
        return 0
    if args.command == "verify":
        bad = 0
        for path in args.files:
            try:
                left = leftovers(path.read_bytes())
            except OSError as error:
                left = [f"cannot read it ({error})"]
            bad += bool(left)
            print(f"{'METADATA ' + ', '.join(left) if left else 'clean'}  {path}")
        return 1 if bad else 0
    if args.command == "measure":
        args.light = "measure"
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
