#!/usr/bin/env python3
"""Page for the user to listen to and approve a piece's sounds and music before the visual test.

Usage: python3 choose-sounds.py <candidates_dir> ["<title>"] [--voice <file> --from <s> [--seconds S] [--under DB]]
                                [--without-voice]
Reads <candidates_dir>/sounds.json: a list with one row per moment of the layer map, like this:
  {"clip": "03", "time": "1.9 s", "moment": "Price appears", "on_screen": "what happens on screen at that instant",
   "spoken": "the sentence or word the creator says at that instant", "purpose": "what the sound has to convey",
   "favorite": "sfx/till-drawer.wav", "reason": "why it is the pick", "signature": false,
   "options": [{"file": "sfx/till-drawer.wav", "note": "Till drawer with bell, from the library, CC0"}]}
"clip" is a string and unique (the page and the server match rows by it). "on_screen", "spoken" and "purpose" are
required: with them the user judges whether the sound fits. "file" and "favorite" are paths relative to
<candidates_dir>: effects in sfx/, music beds in music/ (a row for the music has "music/<file>" options). Rows with
"signature": true are fixed brand sounds: they are shown to be heard in context, with a single option, and the page
filters the moments into all, to choose and signature. An effect row starts with its favorite selected; a music row
shows its favorite marked but selects nothing until the user picks one.

The music is heard in two passes: first every candidate alone, without the voice, and then every candidate over the
voice, where the choice is made. The second pass plays the fragment that follows the hook (--voice: the cut master or
the take, from the second --from where the hook ends, --seconds long) with the candidate under it at the level of the
mix (--under dB under the voice, by integrated loudness), mixed with ffmpeg into music/over-voice/. A music row needs
--voice and --from, or --without-voice for a piece without voice.

The page's own texts are the LABELS below, in English. To show the page in the user's language, write
<candidates_dir>/labels.json with the keys to replace (any subset of LABELS, plus "lang" for the page language).
Placeholders in braces ({clip}, {count}...) are filled in by the page.

Writes <candidates_dir>/choose-sounds.html, which inlines analyze-video's assets/preview-base.css (the styles it shares
with the takes and b-roll pages), so the analyze-video skill must be installed next to this one. Serve it with
  python3 <skills>/analyze-video/scripts/serve-choice-page.py <candidates_dir> 8767 sounds.json choose-sounds.html
and every choice is saved automatically as "chosen" in sounds.json. Opened as a file, the page shows the choice in a
box with a "Copy choice" button, for the user to paste in the chat.
The default title is the name of the piece folder (two levels above <candidates_dir>).
"""
import argparse, html, json, os, re, subprocess, sys
from urllib.parse import quote
from pathlib import Path

BED_UNDER_VOICE = 17     # dB the music bed sits under the voice in the mix (edit-short-video's visual-system/sound.md)

LABELS = {
    "lang": "en",
    "heading": "Choose sounds",
    "summary": "{moments} moments · {choose} to choose · {signature} signature",
    "intro_title": "How to approve the sounds",
    "intro": "Each moment says what is on screen, what is said and what the sound is for, so you can judge whether it "
             "fits. My pick comes preselected. Listen and change any you are not convinced by; from the local link "
             "every selection saves itself, and the page says \"Saved\" only once the server confirms it is on disk. "
             "The ones marked as signature are the brand's fixed sounds: they are here for you to hear, there is no "
             "need to choose them. The music is heard first alone and then over the voice, in the stretch that "
             "follows the hook and at the level it will have in the mix: choose it there. The final level of the "
             "effects is set in the mix and you will hear it in the review render.",
    "music_alone": "1 · Each track alone, without the voice",
    "music_voice": "2 · Each track over the voice",
    "music_voice_note": "The {seconds} s after the hook, with the music at the level of the mix. Choose here.",
    "moments": "Moments",
    "jump": "Jump to a moment",
    "filter": "Filter moments",
    "filter_all": "All",
    "filter_choose": "To choose",
    "filter_signature": "Signature",
    "pick": "My pick",
    "signature": "Brand signature",
    "on_screen": "On screen",
    "spoken": "Spoken",
    "purpose": "Purpose",
    "play": "Play {file}",
    "pause": "Pause",
    "replay": "Play {file} again",
    "tap_to_hear": "Tap to hear",
    "play_error": "Could not play",
    "load_error": "Could not load",
    "copy": "Copy choice",
    "copied": "Copied ✓",
    "summary_toggle": "Summary",
    "hide": "Hide",
    "your_choice": "Your choice",
    "connecting": "Connecting…",
    "autosave": "Your choice saves itself when you select",
    "restored": "Autosave on ({count} restored)",
    "saving": "Saving…",
    "saving_clip": "Saving {clip}…",
    "saved": "Saved",
    "saved_clip": "Saved · {clip}: {choice}",
    "not_saved": "Could not save",
    "error_clip": "Could not save {clip}: {reason}",
    "error_pending": "Could not save {clip} ({reason})",
    "network_error": "Network error",
    "no_server": "no connection with the server",
    "retry": "Retry",
    "retry_saving": "Retry saving",
    "banner": "A selection could not be saved on the server.",
    "not_saved_copy": "Could not read the saved choices · use the copy button",
    "offline": "Local file · use \"Copy choice\"",
}

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("candidates")
parser.add_argument("title", nargs="?")
parser.add_argument("--voice", help="the cut master or the take, with the voice")
parser.add_argument("--from", dest="start", type=float, help="second of --voice where the hook ends")
parser.add_argument("--seconds", type=float, default=15, help="length of the fragment over the voice (default 15)")
parser.add_argument("--under", type=float, default=BED_UNDER_VOICE,
                    help=f"dB the music sits under the voice (default {BED_UNDER_VOICE}, the mix level)")
parser.add_argument("--without-voice", action="store_true", help="a piece without voice: the music is heard alone")
args = parser.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
cdir = args.candidates
title = args.title or os.path.basename(os.path.abspath(os.path.join(cdir, "../..")))
STYLES = os.path.join(HERE, "../../analyze-video/assets/preview-base.css")
if not os.path.isfile(STYLES):
    sys.exit("The page's styles are analyze-video's assets/preview-base.css: install the analyze-video skill of the "
             "video-assistant plugin next to this one")

shared = Path(__file__).resolve().parents[2] / "analyze-video/scripts"
if not (shared / "video_context.py").is_file():
    sys.exit("Missing video_context.py: install the analyze-video skill next to this one")
sys.path.insert(0, str(shared))
import video_context as workspace

def load(name, required):
    path = os.path.join(cdir, name)
    if not os.path.exists(path):
        if required: sys.exit(f"Missing {path}")
        return None
    try: return json.load(open(path, encoding="utf-8"))
    except ValueError as e: sys.exit(f"{path} is not valid JSON: {e}")

rows = load(workspace.name("sounds.json"), True)
if not isinstance(rows, list) or not rows: sys.exit("sounds.json has no rows: it must be a list with one row per moment")
workspace.check_choices(rows, "sounds")
labels = dict(LABELS)
custom = load(workspace.name("labels.json"), False)
if custom is not None:
    unknown = sorted(set(custom) - set(LABELS)) if isinstance(custom, dict) else ["(not an object)"]
    if unknown: sys.exit(f"labels.json: unknown keys {', '.join(unknown)}. Valid keys: {', '.join(LABELS)}")
    labels.update({k: str(v) for k, v in custom.items()})
esc = {k: html.escape(v) for k, v in labels.items()}
def fill(key, **values):
    text = labels[key]
    for k, v in values.items(): text = text.replace("{" + k + "}", str(v))
    return html.escape(text)

def loudness(path, start=0.0, seconds=None):
    """Integrated loudness (LUFS) of an audio stretch, measured with ffmpeg's ebur128."""
    cut = ["-ss", str(start)] + (["-t", str(seconds)] if seconds else [])
    err = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", *cut, "-i", path, "-vn", "-af", "ebur128=framelog=quiet",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    found = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", err)
    if not found or found[-1] == "-inf":
        sys.exit(f"Could not measure the loudness of {path}: {err.strip()[-300:]}")
    return float(found[-1])


def over_voice(track):
    """The candidate under the fragment after the hook, at the level of the mix; its path relative to cdir."""
    rel = "music/over-voice/" + track.removeprefix("music/").replace("/", "__") + ".m4a"   # one mix per candidate file
    out = os.path.join(cdir, rel)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    gain = VOICE_LUFS - args.under - loudness(os.path.join(cdir, track), 0, args.seconds)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(args.start), "-t", str(args.seconds), "-i", args.voice,
                    "-t", str(args.seconds), "-i", os.path.join(cdir, track), "-filter_complex",
                    "[0:a]aresample=48000,aformat=channel_layouts=stereo[v];"
                    f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain:.2f}dB[m];"
                    "[v][m]amix=inputs=2:normalize=0:duration=first,afade=t=out:st=%.2f:d=0.5[o]" % max(0, args.seconds - 0.5),
                    "-map", "[o]", "-c:a", "aac", "-b:a", "192k", out], check=True)
    return rel


def player(a, label):
    return (f'<div class="sfx-player"><audio src="{html.escape(quote(a, safe="/-_.~"))}" preload="none"></audio>'
            f'<button type="button" class="sfx-btn sfx-btn--play" aria-label="{fill("play", file=label)}">{PLAY}</button>'
            f'<div class="sfx-track"><div class="sfx-bar" role="presentation"><div class="sfx-fill"></div></div>'
            f'<div class="sfx-meta"><span class="sfx-cur">0.0 s</span><span class="sfx-dur">{esc["tap_to_hear"]}</span></div></div>'
            f'<button type="button" class="sfx-btn sfx-btn--replay" aria-label="{fill("replay", file=label)}" title="{fill("replay", file=label)}">{REPLAY}</button>'
            f'</div>')


is_music = lambda f: any(str(o.get("file", "")).startswith("music/") for o in f.get("options") or [] if isinstance(o, dict))
if any(isinstance(f, dict) and is_music(f) for f in rows) and not args.without_voice:
    if not args.voice or args.start is None:
        sys.exit("The music is chosen over the voice: pass --voice <cut master or take> and --from <second where the hook "
                 "ends> (or --without-voice for a piece without voice)")
    if not os.path.isfile(args.voice):
        sys.exit(f"Missing {args.voice}")
    VOICE_LUFS = loudness(args.voice, args.start, args.seconds)

PLAY = '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4"/></svg>'
REPLAY = ('<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" '
          'stroke-linejoin="round" aria-hidden="true"><polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/></svg>')
sections, nav, seen, n_signature = [], [], set(), 0
for n, f in enumerate(rows, 1):
    clip = f.get("clip") if isinstance(f, dict) else None
    if not isinstance(clip, str) or not clip:
        sys.exit(f"Row {n}: \"clip\" must be a non-empty string (write \"03\", not 3): the server matches rows by it")
    if clip in seen: sys.exit(f"Row {clip}: \"clip\" is repeated")
    seen.add(clip)
    for k in ("time", "moment", "on_screen", "spoken", "purpose"):
        if not f.get(k): sys.exit(f"Row {clip}: missing \"{k}\" (when it plays, what is on screen, what is said and what the sound is for)")
    options = f.get("options") or []
    if not options: sys.exit(f"Row {clip}: no \"options\"")
    files = [o.get("file") for o in options]
    selected = f.get("chosen") or (None if is_music(f) else f.get("favorite"))   # the music waits for the user's own pick
    if f.get("favorite") and f["favorite"] not in files: sys.exit(f"Row {clip}: the favorite {f['favorite']} is not among its options")
    signature = bool(f.get("signature"))
    n_signature += signature
    c = html.escape(clip)
    cards, alone = [], []
    for o in options:
        a = o.get("file")
        if not a: sys.exit(f"Row {clip}: an option has no \"file\"")
        if os.path.isabs(a) or ".." in a.split("/") or not os.path.isfile(os.path.join(cdir, a)):
            sys.exit(f"Row {clip}: missing {a} (paths are relative to {cdir}: sfx/<file> or music/<file>)")
        checked = a == selected
        note = (f'<p class="sound-card__note">{html.escape(o["note"])}</p>' if o.get("note") else "")
        fav = (f'<span class="pv-badge pv-badge--fav">{esc["pick"]}</span>' if a == f.get("favorite") and not signature else "")
        voiced = is_music(f) and not args.without_voice
        if voiced:
            alone.append(f'<article class="pv-card sound-card sound-card--listen"><div class="pv-radio-row">'
                         f'<span class="sound-card__name">{html.escape(a)}</span>{fav}</div>{player(a, a)}{note}</article>')
        cards.append(
            f'<article class="pv-card sound-card{" is-selected" if checked else ""}"><div class="pv-radio-row">'
            f'<label class="pv-radio-label"><input type="radio" name="c{c}" value="{html.escape(a)}"{" checked" if checked else ""}>'
            f'<span class="sound-card__name">{html.escape(a)}</span></label>{fav}</div>'
            + player(over_voice(a) if voiced else a, a) + ("" if voiced else note) + '</article>')
    use = ('<dl class="sound-ctx">'
           + "".join(f'<div class="sound-ctx__item"><dt class="sound-ctx__k">{esc[k]}</dt><dd class="sound-ctx__v">{html.escape(f[k])}</dd></div>'
                     for k in ("on_screen", "spoken", "purpose"))
           + '</dl>')
    reason = (f'<div class="pv-callout"><div><strong>{esc["pick"]}:</strong> {html.escape(f["reason"])}</div></div>'
              if f.get("reason") else "")
    nav.append(f'<a class="pv-jump__item" href="#clip-{c}" data-jump="{c}"><span class="pv-jump__code">{html.escape(f["time"])}</span>'
               f'<span class="pv-jump__label">{html.escape(f["moment"])}</span><span class="pv-jump__dot" aria-hidden="true"></span></a>')
    sections.append(
        f'<section class="pv-section{" pv-section--signature" if signature else ""}" id="clip-{c}" data-clip="{c}" '
        f'data-signature="{"true" if signature else "false"}"><div class="pv-section__head"><div class="pv-section__title-wrap">'
        f'<div class="pv-section__meta"><span class="pv-badge--clip">{html.escape(f["time"])}</span>'
        + (f'<span class="pv-badge pv-badge--info">{esc["signature"]}</span>' if signature else "")
        + f'</div><h2 class="pv-section__h2">{html.escape(f["moment"])}</h2></div><span class="sec-save" aria-live="polite"></span></div>'
        f'{use}{reason}'
        + (f'<h3 class="sound-step">{esc["music_alone"]}</h3><div class="sound-grid">{"".join(alone)}</div>'
           f'<h3 class="sound-step">{esc["music_voice"]}</h3><p class="sound-step__note">'
           f'{fill("music_voice_note", seconds=f"{args.seconds:g}")}</p>' if alone else "")
        + f'<div class="sound-grid">{"".join(cards)}</div></section>')

page = open(os.path.join(HERE, "../assets/choose-sounds.html"), encoding="utf-8").read()
values = {"BASE_STYLES": open(STYLES, encoding="utf-8").read(), "TITLE": html.escape(title),
          "SUMMARY": fill("summary", moments=len(rows), choose=len(rows) - n_signature, signature=n_signature),
          "TOTAL": str(len(rows)), "TOTAL_CHOOSE": str(len(rows) - n_signature), "TOTAL_SIGNATURE": str(n_signature),
          "NAVIGATION": "\n".join(nav), "SECTIONS": "\n".join(sections),
          "LABELS_JSON": json.dumps(labels, ensure_ascii=False).replace("</", "<\\/")}
values.update({"L." + k: v for k, v in esc.items()})
PLACEHOLDER = re.compile(r"\{\{([A-Za-z_.]+)\}\}")
missing = sorted(set(PLACEHOLDER.findall(page)) - set(values))
if missing: sys.exit(f"assets/choose-sounds.html has placeholders with no value: {', '.join(missing)}")
page = PLACEHOLDER.sub(lambda m: values[m.group(1)], page)      # one pass: text inside a value is never replaced
out = os.path.join(cdir, workspace.name("choose-sounds.html"))
open(out, "w", encoding="utf-8").write(page)
print(out)
