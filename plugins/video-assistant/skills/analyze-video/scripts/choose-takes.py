#!/usr/bin/env python3
"""Page for the user to choose the best take of each sentence.

Usage: choose-takes.py <recording_dir> <analysis_dir> <output_dir> [title]
- Reads <analysis_dir>/takes.json (from takes.sh).
- If <output_dir>/sentences.json does not exist, writes a draft from what each take says, never from file names, how
  many files there are or their order: with the piece's script.md (two folders above <recording_dir>), one row per row
  of its "For recording" table that some take says, each take in the row whose sentence it matches best, from
  whatever file, and a row recorded in pieces split into 07a, 07b...; without it, one row per sentence said, grouping
  the takes that say the same. It prints the map file -> rows, the rows no take says or says only in part, the pieces
  of rows that also have whole takes and the takes that match no row. Review it: split takes that hold two
  sentences, set the decided sentence and remove discarded takes; a list [4, 5] in "takes" joins consecutive takes
  (a sentence split in two with its pause). Run again.
- Leaves a light proxy per take (<clip>-t<n>.mp4, with its index at the start: +faststart), its first frame as a WebP
  poster (<clip>-t<n>.webp) and choose-takes.html in <output_dir>. The page loads each poster when its card comes into
  view and a video only when it is played, unloading the previous one: with a hundred takes, loading every video at
  once queues them behind the browser's six connections per server and the take clicked waits for all the others.
- If the row has "cuts" (from cuts.py), each proxy uses that exact cut; otherwise, fixed margins around the voice.
  Once a row has cuts, every one of them must have passed audit-cuts.py ("audit": "OK"): otherwise it stops and lists
  them, so a cut is never shown before it is audited.
- A take from another clip than the row's "file" takes its file from "take_file": {"N": file}.
- If the row has "favorite" and "reason" (from score-takes.py), marks it with a label and leaves it selected;
  "chosen", when it already exists, takes precedence over the favorite. "discarded" ({"Take N": reason}) is listed
  under the row, so the user can ask for a take back.
- Every string of the page comes from the template (../assets/choose-takes.html): the labels of each row are its
  <meta name="label-..."> tags, read through labels.py. A take keeps its key "Take N" as the value saved in
  sentences.json and is shown with the template's word for "Take". The page inlines ../assets/preview-base.css, the
  styles it shares with the sounds and b-roll pages.
"""
import difflib, html, json, os, re, subprocess, sys, unicodedata
import video_context as workspace

if len(sys.argv) < 4: sys.exit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from labels import label, take_name
NO_VOICE = "(no voice or noise)"                       # written by takes.sh
rec, analysis_dir, out = sys.argv[1:4]
title = sys.argv[4] if len(sys.argv) > 4 else os.path.basename(os.path.abspath(os.path.join(out, "../..")))
os.makedirs(out, exist_ok=True)
takes = json.load(open(os.path.join(analysis_dir, workspace.name("takes.json")), encoding="utf-8"))
T = {(x["file"], x["take"]): x for x in takes}
def take_file(row, k):
    """File of take k of a row: the row's own, or the one "take_file" gives for that take (the takes of one sentence can
    come from several clips)."""
    return row.get("take_file", {}).get(str(k), row["file"])
def plural(name, n):
    """Label <name>-one or <name>-many with {count} filled in."""
    return label(f"{name}-{'one' if n == 1 else 'many'}", count=n)
MATCH, SHARE, WHOLE = 0.5, 0.6, 0.75   # least similarity of a take to its sentence, or least share of the take's words
                                       # found in it; least share of a row a take covers to say it whole
def words(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return re.findall(r"\w+", "".join(c for c in s if not unicodedata.combining(c)))
def similarity(a, b):
    return difflib.SequenceMatcher(None, words(a), words(b), autojunk=False).ratio()
def placement(text, sentence):
    """How a take sits in a sentence: (words found, similarity, share of the take's words found, (first, end) word of
    the sentence they cover)."""
    a, b = words(text), words(sentence)
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    blocks = [x for x in m.get_matching_blocks() if x.size]
    n = sum(x.size for x in blocks)
    # a single word found far away ("de", "la") does not widen what the take covers
    runs = [x for x in blocks if x.size >= 2] or sorted(blocks, key=lambda x: -x.size)[:1]
    return n, m.ratio(), n / max(len(a), 1), (runs[0].b, runs[-1].b + runs[-1].size) if runs else (0, 0)
def span_text(sentence, span):
    """Words first..end-1 of the sentence as the script writes them, with the punctuation around them."""
    ws = list(re.finditer(r"\w+", sentence))
    if len(ws) != len(words(sentence)): return sentence
    a, b = ws[span[0]].start(), ws[span[1] - 1].end()
    return (re.search(r"[^\w\s]*$", sentence[:a]).group(0) + sentence[a:b] + re.match(r"[^\w\s]*", sentence[b:]).group(0))
def overlap(a, b):
    inter = min(a[1], b[1]) - max(a[0], b[0])
    return inter > 0 and inter >= 0.5 * min(a[1] - a[0], b[1] - b[0])
def split_by_parts(g, notes):
    """A row said in parts (the creator recorded it in pieces): one row per part, 07a, 07b..., in script order."""
    def cluster(parts):
        clusters = []
        for t in sorted(parts, key=lambda t: t["span"]):
            c = next((c for c in clusters if overlap(c["span"], t["span"])), None)
            if c: c["takes"].append(t); c["span"] = (min(c["span"][0], t["span"][0]), max(c["span"][1], t["span"][1]))
            else: clusters.append({"span": t["span"], "takes": [t]})
        return clusters
    size = len(words(g["sentence"]))
    whole = [t for t in g["takes"] if t["span"][1] - t["span"][0] >= WHOLE * size]
    parts = [t for t in g["takes"] if t not in whole]
    # a take that leaves out a part said on its own at least twice is a part too, not the whole row
    said = [c["span"] for c in cluster(parts) if len(c["takes"]) >= 2]
    whole, parts = ([t for t in whole if all(overlap(s, t["span"]) for s in said)],
                    parts + [t for t in whole if not all(overlap(s, t["span"]) for s in said)])
    if whole or not parts:
        notes += [f"Part of row {g['clip']}, which has whole takes: {t['file']} take {t['take']}: {t['text']}" for t in parts]
        return [dict(g, takes=whole)]
    clusters = cluster(parts)
    if len(clusters) == 1:
        notes.append(f"Row {g['clip']} is only said in part: {span_text(g['sentence'], clusters[0]['span'])}")
        return [dict(g, takes=clusters[0]["takes"], sentence=span_text(g["sentence"], clusters[0]["span"]))]
    # the parts share the row out: each one runs from where the previous one ends, so words Whisper got wrong stay in
    ends = [0]
    for c in clusters[:-1]:
        ends.append(min(max(c["span"][1], ends[-1] + 1), size - 1))
    ends.append(size)
    shares = list(zip(ends, ends[1:]))
    if any(b <= a for a, b in shares):                 # more pieces than words to share: keep what each one covers
        shares = [c["span"] for c in clusters]
    last, rows = len(clusters) - 1, []
    for i, c in enumerate(clusters):
        text = span_text(g["sentence"], shares[i])
        rows.append(dict(g, clip=g["clip"] + "abcdefghijklmnopqrstuvwxyz"[i], takes=c["takes"], sentence=text,
                         open=g.get("open") if i == last else not re.search(r"[.?!…][\"'»”)]*$", text)))
    return rows
def script_rows():
    """Rows of the "For recording" table of the piece's script.md, or [] without it."""
    path = os.path.join(rec, "..", "..", workspace.name("script.md"))
    pages = os.path.join(HERE, "../../write-short-video-script/scripts")
    if not os.path.isfile(path) or not os.path.isfile(os.path.join(pages, "script_pages.py")):
        return []
    sys.path.insert(0, pages)
    from script_pages import parse_script, plain
    return [dict(c, sentence=plain(c["sentence"])) for c in parse_script(path)["clips"]]
def draft_rows():
    """Rows from what each take says, whatever file holds it; prints the map file -> rows."""
    voiced, loose, notes = [x for x in takes if x["text"] != NO_VOICE], [], []
    groups = [dict(c, takes=[]) for c in script_rows()]
    if groups:
        for x in voiced:
            n, ratio, share, span, g = max((placement(x["text"], g["sentence"]) + (g,) for g in groups),
                                           key=lambda p: (p[0], p[1]))
            if ratio >= MATCH or (n >= 2 and share >= SHARE):
                g["takes"].append(dict(x, span=span))
            else:
                loose.append(x)
        groups = [r for g in groups for r in split_by_parts(g, notes)]
    else:
        for x in voiced:
            score, g = max(((max(similarity(x["text"], t["text"]) for t in g["takes"]), g) for g in groups),
                           key=lambda p: p[0], default=(0, None))
            if score >= MATCH: g["takes"].append(x)
            else: groups.append({"clip": f"{len(groups) + 1:02d}", "part": "", "sentence": "", "takes": [x]})
    draft = []
    for g in groups:
        ts = sorted(g["takes"], key=lambda t: t["take"])
        if not ts: continue
        nums, files, texts = [t["take"] for t in ts], [t["file"] for t in ts], [t["text"] for t in ts]
        if len(set(nums)) < len(nums):
            sys.exit(f"{workspace.name('takes.json')} numbers its takes per file: run takes.sh again, so every take of "
                     "the recording has its own number, before the draft is written")
        main = max(dict.fromkeys(files), key=files.count)
        row = {"clip": g["clip"], "part": g.get("part", ""), "sentence": g["sentence"] or max(texts, key=texts.count),
               "file": main, "takes": nums}
        if any(f != main for f in files): row["take_file"] = {str(t["take"]): t["file"] for t in ts if t["file"] != main}
        if g.get("open"): row["intonation"] = "open"
        if g.get("speaker"): row["speaker"] = g["speaker"]
        draft.append(row)
    print("Files -> rows:")
    for f in dict.fromkeys(x["file"] for x in takes):
        feeds = [f"{r['clip']} (take {', '.join(str(k) for k in r['takes'] if take_file(r, k) == f)})" for r in draft
                 if any(take_file(r, k) == f for k in r["takes"])]
        print(f"  {f}: {', '.join(feeds) or ('no row' if any(x['file'] == f for x in voiced) else 'no voice')}")
    for g in groups:
        if not g["takes"]: print(f"No take says row {g['clip']} {g.get('part', '')}: {g['sentence']}")
    for line in notes:
        print(line)
    for x in loose:
        print(f"Matches no row: {x['file']} take {x['take']}: {x['text']}")
    return draft
sj = os.path.join(out, workspace.name("sentences.json"))
if not os.path.exists(sj):
    draft = draft_rows()
    json.dump(draft, open(sj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Draft of sentences in {sj}: review clip, part, sentence and takes.")
rows = json.load(open(sj, encoding="utf-8"))
workspace.check_choices(rows, "takes")
template = open(os.path.join(HERE, "../assets/choose-takes.html"), encoding="utf-8").read()
styles = open(os.path.join(HERE, "../assets/preview-base.css"), encoding="utf-8").read()
FAVORITE, NOTE = html.escape(label("favorite")), html.escape(label("note"))
cj = os.path.join(out, ".proxies.json")                 # which cut each proxy has, to redo it if it changes
PROXY_VERSION = 2                                       # proxy format (faststart + WebP poster); a proxy in another format is redone
cache = json.load(open(cj, encoding="utf-8")) if os.path.exists(cj) else {}
# Gate: cuts are never shown to the user before audit-cuts.py has measured every one of them and found no problem
pending = [f"{f['clip']} {lab}: {f.get('audit', {}).get(lab, 'not audited')}" for f in rows
           for lab in f.get("cuts", {}) if f.get("audit", {}).get(lab) != "OK"]
if pending:
    sys.exit("Cuts not audited or with problems; run audit-cuts.py and fix them before building the page:\n  " + "\n  ".join(pending))
PLAY = '<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4"/></svg>'
ZOOM = ('<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        'stroke-linejoin="round" aria-hidden="true"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/>'
        '<line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>')
sections, nav, total_takes = [], [], 0
for f in rows:
    clip = html.escape(str(f["clip"]))
    cards = []
    for tk in f["takes"]:
        total_takes += 1
        ks = tk if isinstance(tk, list) else [tk]
        A = take_file(f, ks[0])
        x0, x1 = T[(A, ks[0])], T[(A, ks[-1])]
        lab = "Take " + "+".join(map(str, ks))
        name_shown = html.escape(take_name(lab))
        # Exact cut from cuts.py: the proxy shows the take as it enters the video
        t_in, t_out = f.get("cuts", {}).get(lab) or (max(0, x0["start"] - 0.25), x1["end"] + 0.35)
        name = f"{f['clip']}-t{'+'.join(map(str, ks))}.mp4"
        mp4, webp = os.path.join(out, name), os.path.join(out, name[:-4] + ".webp")
        prev = cache.get(name)
        if not (isinstance(prev, dict) and prev.get("cut") == [t_in, t_out] and prev.get("v") == PROXY_VERSION) \
                or not os.path.exists(mp4) or not os.path.exists(webp):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t_in:.2f}", "-to", f"{t_out:.2f}", "-i", os.path.join(rec, A),
                            "-vf", "scale=360:-2,fps=30", "-c:v", "libx264", "-crf", "26", "-preset", "veryfast",
                            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", mp4], check=True)
            # poster: the first frame of the proxy at its own size, so the card looks as it does with the video loaded
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-frames:v", "1", "-c:v", "libwebp", "-quality", "75", webp],
                           check=True)
            w, h = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                            "-of", "csv=p=0", mp4], text=True).strip().split(",")
            cache[name] = {"cut": [t_in, t_out], "v": PROXY_VERSION, "size": [int(w), int(h)]}
        w, h = cache[name]["size"]
        text = " / ".join(T[(A, k)]["text"] for k in ks)
        fav = lab == f.get("favorite")
        mark = f.get("chosen", f.get("favorite")) == lab
        dur = f"{t_out - t_in:.1f} s"
        src = html.escape(name)
        cards.append(
            f'<article class="pv-card take-card{" is-selected" if mark else ""}"><div class="take-vid">'
            f'<video data-src="{src}" data-poster="{src[:-4]}.webp" width="{w}" height="{h}" preload="none" playsinline></video>'
            f'<button type="button" class="take-play" aria-label="{html.escape(label("play", take=take_name(lab)))}">{PLAY}</button>'
            f'<button type="button" class="take-zoom" data-title="{clip} · {name_shown} ({dur})" '
            f'aria-label="{html.escape(label("enlarge", take=take_name(lab)))}">{ZOOM}</button>'
            f'<span class="take-dur">{dur}</span></div>'
            f'<div class="take-body"><div class="pv-radio-row"><label class="pv-radio-label">'
            f'<input type="radio" name="c{clip}" value="{html.escape(lab)}" data-label="{name_shown}"{" checked" if mark else ""}>'
            f'<span>{name_shown}</span></label><span class="pv-chip">{dur}</span></div>'
            + (f'<div class="take-badges"><span class="pv-badge pv-badge--fav">{FAVORITE}</span></div>' if fav else "")
            + f'<p class="take-text">{html.escape(text)}</p></div></article>')
    part = (f.get("part") or "").strip()
    nav.append(f'<a class="pv-jump__item" href="#clip-{clip}" data-jump="{clip}"><span class="pv-jump__code">{clip}</span>'
               f'<span class="pv-jump__label">{html.escape(part or f["sentence"][:24])}</span>'
               f'<span class="pv-jump__dot" aria-hidden="true"></span></a>')
    discarded = f.get("discarded") or {}
    discarded_html = ""
    if discarded:
        items = "".join(f"<li><strong>{html.escape(take_name(str(k)) if str(k).startswith('Take') else str(k))}:</strong> "
                        f"{html.escape(str(v))}</li>" for k, v in discarded.items())
        discarded_html = (f'<details class="take-discarded"><summary>{html.escape(plural("discarded", len(discarded)))}</summary>'
                          f'<ul>{items}</ul></details>')
    swipe = f'<span class="takes-swipe-hint">{html.escape(label("swipe", count=len(cards)))}</span>' if len(cards) > 1 else ""
    sections.append(
        f'<section class="pv-section" id="clip-{clip}" data-clip="{clip}"><div class="pv-section__head">'
        f'<div class="pv-section__title-wrap"><div class="pv-section__meta"><span class="pv-badge--clip">{clip}</span>'
        + (f'<span class="pv-chip">{html.escape(part)}</span>' if part else "") + swipe
        + f'</div><h2 class="pv-section__h2">{html.escape(f["sentence"])}</h2></div>'
        f'<span class="sec-save" aria-live="polite"></span></div>'
        + (f'<div class="pv-callout"><div><strong>{FAVORITE} · {html.escape(take_name(f["favorite"]))}:</strong> '
           f'{html.escape(f.get("reason", ""))}.</div></div>' if f.get("favorite") else "")
        + (f'<div class="pv-callout pv-callout--warn"><div><strong>{NOTE}:</strong> {html.escape(f["warning"])}.</div></div>'
           if f.get("warning") else "")
        + f'<div class="takes-row">{"".join(cards)}</div>{discarded_html}</section>')
json.dump(cache, open(cj, "w", encoding="utf-8"))
summary = f"{plural('sentences', len(rows))} · {plural('takes', total_takes)}"
values = {"BASE_STYLES": styles, "TITLE": html.escape(title), "SUMMARY": html.escape(summary),
          "TOTAL_SENTENCES": str(len(rows)), "NAVIGATION": "\n".join(nav), "SECTIONS": "\n".join(sections)}
# one pass: a sentence or title that happens to contain a placeholder is never replaced
page = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), template)
open(os.path.join(out, workspace.name("choose-takes.html")), "w", encoding="utf-8").write(page)
print(os.path.join(out, workspace.name("choose-takes.html")))
