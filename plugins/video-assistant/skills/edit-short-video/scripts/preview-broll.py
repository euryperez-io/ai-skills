#!/usr/bin/env python3
"""Page to review a piece's b-roll renders, clean and with the camera guide, on a phone or a computer.

Usage: python3 preview-broll.py <dir> ["<title>"] [--manifest broll.json] [--output preview-broll.html]

Two modes:
1. Manifest: reads <dir>/broll.json (or --manifest), in one of these shapes:
   - one piece:   {"title": "...", "subtitle": "...", "beats": [...]}
   - several:     {"title": "...", "pieces": [{"id": "...", "title": "...", "subtitle": "...", "beats": [...]}]}
   - a bare list of beats: [...]
   Each beat: {"id": "hook", "part": "Hook", "title": "...", "time": "0-3 s", "sentence": "what is said over it",
   "note": "what to check", "renders": {"clean": "hook-clean.mp4", "guide": "hook-guide.mp4"}}. "renders" can also be
   a list [{"type": "clean", "label": "...", "file": "..."}], and a beat with a single render can give "file" instead.
   Paths are relative to <dir> and stay inside it: the server only serves that folder.
2. Discovery, when there is no manifest: every .mp4, .mov and .webm under <dir> (folders starting with "." are
   skipped), grouped by piece (one subfolder each) and by beat, pairing the clean and guide renders of a beat by the
   file's last word or its folder: guide, camera, standin, stand-in, ref, reference, overlay, framing or with-guide mark
   the version with the camera guide; clean, no-guide, raw, broll or graphics the clean one. Files starting with a
   number (01-hook-clean.mp4) keep that order; otherwise hook and intro go first and payoff, close, cta and full last.

Leaves a WebP poster per render in <dir>/.broll-posters/ (cached in .broll-posters.json, redone when a render
changes), measures size, frame rate and duration with ffprobe, and writes <dir>/preview-broll.html, which inlines
analyze-video's assets/preview-base.css (the styles it shares with the takes and sounds pages), so the analyze-video
skill must be installed next to this one. The page shows each beat clean, with the guide or both side by side (the
guide muted, so the audio is heard once), loads a video only when it is played and unloads the others.

Serve it read only (nothing is saved) with
  python3 <skills>/analyze-video/scripts/serve-choice-page.py <dir> 8768 - preview-broll.html
or open the HTML file directly.

The page's own texts are the LABELS below, in English. To show it in the user's language, write <dir>/labels.json
with the keys to replace (any subset of LABELS, plus "lang" for the page language). Placeholders in braces ({count},
{label}...) are filled in by the script or the page.
"""
import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote

from edit_workspace import workspace

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES = os.path.join(HERE, "../../analyze-video/assets/preview-base.css")
VIDEO_EXTS = {".mp4", ".mov", ".webm"}

LABELS = {
    "lang": "en",
    "heading": "B-roll preview",
    "pieces": "{count} pieces",
    "beats_one": "{count} beat",
    "beats_many": "{count} beats",
    "renders_one": "{count} render",
    "renders_many": "{count} renders",
    "version": "Render version",
    "clean": "Clean",
    "guide": "With guide",
    "compare": "Compare",
    "side_by_side": "Side by side",
    "speed": "Speed",
    "beats": "Beats",
    "beat_nav": "Beat navigation",
    "pieces_nav": "Pieces",
    "jump": "Jump to a beat",
    "beat_version": "Version of the beat",
    "play": "Play {label}",
    "play_both": "Play both",
    "pause_both": "Pause both",
    "loop": "Loop",
    "enlarge": "Enlarge",
    "mp4": "MP4",
    "enlarged": "Enlarged view",
    "close": "Close",
    "change_version": "Change version",
    "open_mp4": "Open MP4",
    "quote": "“{sentence}”",
    "empty": "This piece has no b-roll renders yet.",
    "block": "Block {part}",
    "beat": "Beat {n}",
    "piece": "Piece {n}",
}

GUIDE_TOKENS = {"guide", "camera", "cam", "standin", "stand-in", "ref", "reference", "overlay", "framing", "with-guide"}
CLEAN_TOKENS = {"clean", "no-guide", "raw", "broll", "b-roll", "graphics"}
BEAT_ORDER = {"hook": 10, "intro": 20, "opening": 20, "payoff": 800, "close": 850, "closing": 850, "cta": 900,
              "full": 950, "review": 960}
TYPE_ORDER = {"clean": 0, "guide": 1}


def load_labels(base_dir):
    labels = dict(LABELS)
    path = os.path.join(base_dir, workspace.name("labels.json"))
    if os.path.isfile(path):
        try:
            custom = json.load(open(path, encoding="utf-8"))
        except ValueError as e:
            sys.exit(f"{path} is not valid JSON: {e}")
        unknown = sorted(set(custom) - set(LABELS)) if isinstance(custom, dict) else ["(not an object)"]
        if unknown:
            sys.exit(f"labels.json: unknown keys {', '.join(unknown)}. Valid keys: {', '.join(LABELS)}")
        labels.update({k: str(v) for k, v in custom.items()})
    return labels


def fill(text, **values):
    for k, v in values.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def slug(text):
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return s or "item"


def unique(ident, seen):
    """Element ids of the page come from these slugs: two beats called alike get -2, -3..."""
    out, n = ident, 2
    while out in seen:
        out, n = f"{ident}-{n}", n + 1
    seen.add(out)
    return out


def humanize(text):
    t = re.sub(r"^(\d{1,2})[-_\s]+", "", text)
    t = re.sub(r"[-_]+", " ", t).strip()
    if not t:
        return text
    if re.fullmatch(r"b\d+[a-z]?", t, re.I) or t.lower() == "cta":
        return t.upper()
    return t[0].upper() + t[1:]


def fmt_duration(sec):
    if not sec or sec <= 0:
        return ""
    if sec < 60:
        return f"{sec:.1f} s"
    m, s = int(sec // 60), int(round(sec % 60))
    return f"{m}:{s:02d}"


def fmt_size(nbytes):
    if not nbytes:
        return ""
    mb = nbytes / (1024 * 1024)
    return f"{mb:.1f} MB" if mb >= 1 else f"{max(1, round(nbytes / 1024))} KB"


def type_label(kind, labels):
    return labels.get(kind) if kind in ("clean", "guide") else humanize(kind)


def detect_variant(stem, parent=""):
    """(beat stem, type) from the file name and its folder: a guide/clean folder or last word marks the version."""
    p = parent.lower().strip()
    if p in GUIDE_TOKENS:
        return stem, "guide"
    if p in CLEAN_TOKENS:
        return stem, "clean"
    m = re.match(r"^(.+?)[-_](with[-_]guide|no[-_]guide|stand[-_]in|b[-_]roll)$", stem, re.I)
    if m:
        tok = m.group(2).lower().replace("_", "-")
        return m.group(1), "guide" if tok in ("with-guide", "stand-in") else "clean"
    m = re.match(r"^(.+?)[-_]([^-_]+)$", stem)
    if m:
        tok = m.group(2).lower()
        if tok in GUIDE_TOKENS:
            return m.group(1), "guide"
        if tok in CLEAN_TOKENS:
            return m.group(1), "clean"
    return stem, "clean"


def part_and_title(beat_stem, labels):
    m = re.match(r"^(\d{1,2})[-_](.+)$", beat_stem)
    if m:
        return m.group(1), humanize(m.group(2))
    m = re.match(r"^(b\d+[a-z]?)(?:[-_](.+))?$", beat_stem, re.I)
    if m:
        part = m.group(1).upper()
        return part, humanize(m.group(2)) if m.group(2) else fill(labels["block"], part=part)
    low = beat_stem.lower()
    if low in ("hook", "intro", "payoff", "cta"):
        return humanize(low), humanize(beat_stem)
    return "", humanize(beat_stem)


def beat_sort_key(beat_stem):
    low = beat_stem.lower()
    m = re.match(r"^(\d+)", low)
    if m:
        return (0, int(m.group(1)), low)
    for k, weight in BEAT_ORDER.items():
        if low == k or low.startswith(k + "-") or low.startswith(k + "_"):
            return (1, weight, low)
    m = re.match(r"^b(\d+)([a-z]?)", low)
    if m:
        return (1, 100 + int(m.group(1)) * 10, m.group(2) + low)
    return (2, 500, low)


def probe_and_poster(base_dir, rel, posters_dir, cache):
    path = os.path.join(base_dir, rel)
    if not os.path.isfile(path):
        sys.exit(f"Missing render: {rel} (paths are relative to {base_dir})")
    st = os.stat(path)
    signature = f"{st.st_mtime_ns}:{st.st_size}"
    poster_name = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:12] + ".webp"
    poster_abs = os.path.join(posters_dir, poster_name)
    prev = cache.get(rel)
    if isinstance(prev, dict) and prev.get("signature") == signature and (not prev.get("poster") or os.path.isfile(poster_abs)):
        return prev

    width = height = 0
    duration, fps = 0.0, ""
    try:
        info = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate:format=duration", "-of", "json", path], text=True))
        streams = info.get("streams") or []
        if streams:
            width, height = int(streams[0].get("width") or 0), int(streams[0].get("height") or 0)
            num, _, den = streams[0].get("r_frame_rate", "").partition("/")
            if den and float(den) > 0:
                val = float(num) / float(den)
                fps = f"{round(val)}" if abs(val - round(val)) < 0.05 else f"{val:.1f}"
        duration = float((info.get("format") or {}).get("duration") or 0.0)
    except Exception:
        pass

    os.makedirs(posters_dir, exist_ok=True)
    at = min(2.0, duration * 0.25) if duration > 0.4 else 0.0
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.2f}", "-i", path, "-frames:v", "1",
                        "-vf", "scale='min(480,iw)':-2", "-c:v", "libwebp", "-quality", "78", poster_abs], check=True)
    except Exception:
        pass

    meta = {"signature": signature, "width": width, "height": height, "duration": round(duration, 2), "fps": fps,
            "size": st.st_size,
            "poster": f".broll-posters/{poster_name}" if os.path.isfile(poster_abs) else ""}
    cache[rel] = meta
    return meta


def manifest_renders(raw, labels):
    out = []
    if isinstance(raw, dict):
        for k, v in raw.items():
            if not v:
                continue
            kind = str(k).lower()
            if isinstance(v, dict):
                out.append({"type": kind, "label": v.get("label") or type_label(kind, labels), "file": v["file"]})
            else:
                out.append({"type": kind, "label": type_label(kind, labels), "file": str(v)})
    elif isinstance(raw, list):
        for r in raw:
            kind = str(r.get("type") or "clean").lower()
            out.append({"type": kind, "label": r.get("label") or type_label(kind, labels), "file": r["file"]})
    out.sort(key=lambda x: (TYPE_ORDER.get(x["type"], 2), x["type"]))
    return out


def load_manifest(base_dir, manifest_path, cli_title, labels):
    try:
        raw = json.load(open(manifest_path, encoding="utf-8"))
    except ValueError as e:
        sys.exit(f"{manifest_path} is not valid JSON: {e}")
    default_title = humanize(os.path.basename(base_dir))
    if isinstance(raw, list):
        title = cli_title or default_title
        pieces_raw = [{"id": slug(title), "title": title, "beats": raw}]
    elif "pieces" in raw:
        title = cli_title or raw.get("title") or default_title
        pieces_raw = raw["pieces"]
    else:
        title = cli_title or raw.get("title") or default_title
        pieces_raw = [{"id": raw.get("id") or slug(title), "title": raw.get("title") or title,
                       "subtitle": raw.get("subtitle", ""), "beats": raw.get("beats", [])}]

    pieces, piece_ids = [], set()
    for i, p in enumerate(pieces_raw, 1):
        beats, beat_ids = [], set()
        for j, b in enumerate(p.get("beats", []), 1):
            renders = manifest_renders(b.get("renders", {}), labels)
            if not renders and b.get("file"):
                renders = [{"type": "clean", "label": labels["clean"], "file": b["file"]}]
            if not renders:
                continue
            beats.append({"id": unique(slug(str(b.get("id") or b.get("part") or f"b{j}")), beat_ids),
                          "part": str(b.get("part") or f"{j:02d}"),
                          "title": str(b.get("title") or humanize(str(b.get("id") or fill(labels["beat"], n=j)))),
                          "time": str(b.get("time") or ""), "sentence": str(b.get("sentence") or ""),
                          "note": str(b.get("note") or ""), "renders": renders})
        pid = unique(slug(str(p.get("id") or p.get("title") or f"piece-{i}")), piece_ids)
        pieces.append({"id": pid, "title": str(p.get("title") or fill(labels["piece"], n=i)),
                       "subtitle": str(p.get("subtitle") or ""), "beats": beats})
    return title, pieces


def discover(base_dir, cli_title, labels):
    found = []
    for root, dirs, files in os.walk(base_dir):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if not name.startswith(".") and os.path.splitext(name)[1].lower() in VIDEO_EXTS:
                found.append(os.path.relpath(os.path.join(root, name), base_dir).replace(os.sep, "/"))

    title = cli_title or humanize(os.path.basename(base_dir))
    if not found:
        return title, [{"id": slug(title), "title": title, "subtitle": "", "beats": []}]

    # Top-level folders are pieces, unless they are only clean/guide buckets of a single piece
    tops = {rel.split("/")[0] for rel in found if "/" in rel}
    only_variants = bool(tops) and all(d.lower() in (GUIDE_TOKENS | CLEAN_TOKENS) for d in tops)
    has_root = any("/" not in rel for rel in found)
    multi = bool(tops) and not only_variants and (len(tops) > 1 or not has_root)

    grouped = {}
    for rel in found:
        parts = rel.split("/")
        key, sub = (parts[0], parts[1:]) if multi and len(parts) > 1 else ("", parts)
        stem, kind = detect_variant(os.path.splitext(sub[-1])[0], sub[-2] if len(sub) >= 2 else "")
        grouped.setdefault(key, {}).setdefault(stem, []).append(
            {"type": kind, "label": type_label(kind, labels), "file": rel})

    pieces, piece_ids = [], set()
    for key in sorted(grouped):
        p_title = title if key == "" else humanize(key)
        beats, beat_ids = [], set()
        for stem in sorted(grouped[key], key=beat_sort_key):
            renders = sorted(grouped[key][stem], key=lambda x: (TYPE_ORDER.get(x["type"], 2), x["file"]))
            part, b_title = part_and_title(stem, labels)
            beats.append({"id": unique(slug(stem), beat_ids), "part": part or f"{len(beats) + 1:02d}", "title": b_title,
                          "time": "", "sentence": "", "note": "", "renders": renders})
        pieces.append({"id": unique(slug(p_title), piece_ids), "title": p_title, "subtitle": "", "beats": beats})
    return title, pieces


def main():
    parser = argparse.ArgumentParser(description="Builds the b-roll preview page (clean and with the camera guide).")
    parser.add_argument("dir", help="Folder with the b-roll renders (or one subfolder per piece)")
    parser.add_argument("title", nargs="?", default="", help="Title of the page (default: the folder's name)")
    parser.add_argument("--manifest", default="", help="Path to broll.json (default: <dir>/broll.json when it exists)")
    parser.add_argument("--output", default=workspace.name("preview-broll.html"), help="Name of the HTML written inside <dir>")
    args = parser.parse_args()

    base_dir = os.path.abspath(args.dir)
    if not os.path.isdir(base_dir):
        sys.exit(f"No such folder: {base_dir}")
    if os.path.basename(args.output) != args.output:
        sys.exit("--output is a file name: the page is written inside <dir>, the only folder the server serves")
    if not os.path.isfile(STYLES):
        sys.exit("The page's styles are analyze-video's assets/preview-base.css: install the analyze-video skill of the "
                 "video-assistant plugin next to this one")
    labels = load_labels(base_dir)

    manifest = args.manifest or os.path.join(base_dir, workspace.name("broll.json"))
    if os.path.isfile(manifest):
        title, pieces = load_manifest(base_dir, manifest, args.title, labels)
    elif args.manifest:
        sys.exit(f"Missing {manifest}")
    else:
        title, pieces = discover(base_dir, args.title, labels)

    posters_dir = os.path.join(base_dir, ".broll-posters")
    cache_path = os.path.join(base_dir, ".broll-posters.json")
    try:
        cache = json.load(open(cache_path, encoding="utf-8")) if os.path.isfile(cache_path) else {}
    except ValueError:
        cache = {}

    total_beats = total_renders = 0
    for p in pieces:
        p["total_renders"] = 0
        for b in p["beats"]:
            total_beats += 1
            for r in b["renders"]:
                rel = str(r["file"]).replace("\\", "/")
                if os.path.isabs(rel) or ".." in rel.split("/"):
                    sys.exit(f"{rel}: renders must be inside {base_dir}, the only folder the server serves")
                meta = probe_and_poster(base_dir, rel, posters_dir, cache)
                r.update({"file": quote(rel, safe="/-_.~"), "poster": quote(meta["poster"], safe="/-_.~"),
                          "width": meta["width"], "height": meta["height"], "duration": meta["duration"],
                          "duration_txt": fmt_duration(meta["duration"]), "fps": meta["fps"],
                          "size_txt": fmt_size(meta["size"])})
                p["total_renders"] += 1
                total_renders += 1
    if cache:
        json.dump(cache, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    plural = lambda name, n: fill(labels[f"{name}_{'one' if n == 1 else 'many'}"], count=n)
    summary = ([fill(labels["pieces"], count=len(pieces))] if len(pieces) > 1 else []) \
        + [plural("beats", total_beats), plural("renders", total_renders)]

    def script_json(data):
        # "</" escaped so a title or note can never close the page's <script>
        return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    page = open(os.path.join(HERE, "../assets/preview-broll.html"), encoding="utf-8").read()
    values = {**workspace.page_values(), "TITLE": html.escape(title),
              "SUMMARY": html.escape(" · ".join(summary)),
              "DATA_JSON": script_json({"title": title, "pieces": pieces}), "LABELS_JSON": script_json(labels)}
    values.update({"L." + k: html.escape(v) for k, v in labels.items()})
    placeholder = re.compile(r"\{\{([A-Za-z_.]+)\}\}")
    missing = sorted(set(placeholder.findall(page)) - set(values))
    if missing:
        sys.exit(f"assets/preview-broll.html has placeholders with no value: {', '.join(missing)}")
    page = placeholder.sub(lambda m: values[m.group(1)], page)      # one pass: text inside a value is never replaced
    out = os.path.join(base_dir, args.output)
    open(out, "w", encoding="utf-8").write(page)
    print(out)


if __name__ == "__main__":
    main()
