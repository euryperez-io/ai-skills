#!/usr/bin/env bash
# Checks a render before showing it to the user, all in one run:
#  - vertical white strip (HyperFrames capture defect with huge images), searched in every column of every frame;
#  - the size of its text, measured on the frames (check-text-size.py);
#  - its pace and its first 2 seconds (check-pace.py);
#  - with <layouts.json> and <out_dir>, the layout gate (check-layouts.py).
# Usage: check-render.sh <video.mp4> [<layouts.json> <out_dir>] --topic "word,other word" | --no-opening
#          [--cut <cut.json>|none] [--speed S] [--edit <folder>] [--gap S] [check-layouts options: --bg, --references]
#        check-render.sh <video.mp4> --only-strips
# --topic is what the video is about, as the viewer would say it; --no-opening is for a render that is not the whole video.
# --edit is the folder with small-text.json and holds.json, what the piece declares with its reason: by default, the one of
# <layouts.json>. --gap is the seconds without anything new that are marked: 2, or 5 with <layouts.json>, which means that
# there is a person on camera. The frames of what fails are left in <out_dir>, or in <folder>/tests/render.
# A strip is a column that is light and flat from 21 % to 73 % of the height and at least 60 levels lighter than the
# median column. Prints the frames with one (time and x): look at them, because a plain light vertical bar that belongs
# to the design reads the same. Exit code 0 if everything passes, 1 if something fails or the file cannot be read, 2 if
# something could not be measured (not a pass either). Everything is run and said, also after a failure.
set -euo pipefail
if [ $# -eq 0 ] || [ "$1" = "-h" ] || [ "$1" = "--help" ]; then sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//'; [ $# -eq 0 ] && exit 2 || exit 0; fi
wrong() { echo "check-render: $1" >&2; exit 2; }
v="$1"; shift
layouts="" out="" edit="" gap="" cut="" speed=1 strips_only=0 opening=() rest=()
if [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; then
  [ $# -ge 2 ] && [ "${2#--}" = "$2" ] || wrong "the layout gate needs <layouts.json> and <out_dir>"
  layouts="$1" out="$2" edit=$(dirname "$1"); shift 2
fi
while [ $# -gt 0 ]; do
  case "$1" in
    --only-strips) strips_only=1; shift; continue ;;
    --no-opening) opening=(--no-opening); shift; continue ;;
  esac
  [ $# -ge 2 ] || wrong "$1 needs a value"
  case "$1" in
    --topic) opening=(--topic "$2") ;;
    --edit) edit="$2" ;;
    --gap) gap="$2" ;;
    --cut) cut="$2"; rest+=("$1" "$2") ;;
    --speed) speed="$2"; rest+=("$1" "$2") ;;
    --bg|--references) [ -n "$layouts" ] || wrong "$1 goes with <layouts.json>"; rest+=("$1" "$2") ;;
    *) wrong "unknown option $1" ;;
  esac
  shift 2
done
[ "$strips_only" -eq 1 ] || [ ${#opening[@]} -gt 0 ] || wrong 'say what the video is about, --topic "word,other word", or --no-opening when it is not the whole video'
[ -z "$edit" ] || [ -d "$edit" ] || wrong "there is no folder $edit"
[ -f "$v" ] || { echo "check-render: file not found: $v" >&2; exit 1; }
info=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0 "$v") || { echo "check-render: cannot read $v" >&2; exit 1; }
[ -n "$info" ] || { echo "check-render: no video stream in $v" >&2; exit 1; }
failed=0 unmeasured=0
note() { case "$1" in 0) ;; 1) failed=1 ;; *) unmeasured=1 ;; esac; }
strips=0
ffmpeg -nostdin -v error -i "$v" -vf "format=gray" -f rawvideo - | uv run -q --python 3.11 --with numpy python -c '
import sys, numpy as np
w, h, rate = sys.argv[1].split(",")[:3]
w, h = int(w), int(h); num, den = rate.split("/"); fps = float(num) / float(den)
y0, y1 = round(h * 0.21), round(h * 0.73)       # the band between the top and bottom interface zones
frames, bad = 0, []
while True:
    buf = sys.stdin.buffer.read(w * h)
    if len(buf) < w * h:
        break
    a = np.frombuffer(buf, np.uint8).reshape(h, w)[y0:y1].astype(np.float32)
    mean, std = a.mean(axis=0), a.std(axis=0)
    hit = np.where((mean > 200) & (std < 35) & (mean - np.median(mean) > 60))[0]
    if len(hit):
        bad.append((frames, int(hit[0]), int(hit[-1])))
    frames += 1
if not frames:
    sys.exit("check-render: no frames could be decoded")
for n, x0, x1 in bad[:20]:
    print("STRIP at %.2f s (frame %d), x %d to %d" % (n / fps, n, x0, x1))
if len(bad) > 20:
    print("... and %d more frames" % (len(bad) - 20))
print("%d frames of %dx%d checked, frames with a strip: %d" % (frames, w, h, len(bad)))
sys.exit(1 if bad else 0)' "$info" || strips=1
note "$strips"
[ "$strips_only" -eq 0 ] || exit "$failed"
here=$(cd "$(dirname "$0")" && pwd)
[ -n "$out" ] || [ -z "$edit" ] || out="$edit/tests/render"
where=() small=() pace=(--gap "${gap:-$([ -n "$layouts" ] && echo 5 || echo 2)}")
[ -z "$out" ] || where=(--out "$out")
[ -z "$edit" ] || [ ! -f "$edit/small-text.json" ] || small=(--allow "$edit/small-text.json")
[ -z "$edit" ] || [ ! -f "$edit/holds.json" ] || pace+=(--holds "$edit/holds.json")
[ -z "$cut" ] || [ "$cut" = none ] || pace+=(--words "$cut")
eyes=(uv run -q --python 3.11 --with numpy --with rapidocr-onnxruntime python)
echo; code=0; "${eyes[@]}" "$here/check-text-size.py" "$v" --speed "$speed" ${where[@]+"${where[@]}"} ${small[@]+"${small[@]}"} || code=$?; note "$code"
echo; code=0; "${eyes[@]}" "$here/check-pace.py" "$v" --speed "$speed" "${opening[@]}" "${pace[@]}" ${where[@]+"${where[@]}"} || code=$?; note "$code"
if [ -n "$layouts" ]; then
  echo; code=0
  uv run -q --python 3.11 --with numpy --with pillow --with "rembg[cpu]" --with "mediapipe<0.10.22" \
    python "$here/check-layouts.py" "$layouts" "$out" --video "$v" ${rest[@]+"${rest[@]}"} || code=$?
  note "$code"
fi
[ "$unmeasured" -eq 0 ] || exit 2
exit "$failed"
