#!/usr/bin/env bash
# Verifies the HyperFrames CLI before the first composition of a session, when it is not the version the recipes were
# verified with (assets/hyperframes-verified.txt). The recipes run the CLI of HYPERFRAMES_CLI, by default
# `npx --yes hyperframes@<verified version>`; set it to a CLI whose version moves (a global install, a plugin that updates
# itself) and this script checks each new version: it takes the same frames of the base template (assets/visual-video/)
# with the verified version and with the new one and compares them, runs `check`, renders the first 4 s and checks that
# render with check-render.sh. If everything passes, it records the new version.
#
# Usage: verify-hyperframes.sh [--accept]
#   --accept repeats the verification after the user looked at the frame differences and approved them: they no longer stop
#            it, and the new version is recorded only if its check and its render pass.
# Exit codes: 0 verified or recorded; 1 the new version fails (keep working with the verified one: unset HYPERFRAMES_CLI);
#   2 everything passes but frames differ beyond the threshold (show the side-by-side images to the user); 3 wrong arguments.
# Needs npx, uv, curl, ffmpeg and ffprobe.
set -euo pipefail
accept=0
case "${1:-}" in
  "") ;;
  --accept) accept=1 ;;
  -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown argument: $1 (see --help)" >&2; exit 3 ;;
esac
skill=$(cd "$(dirname "$0")/.." && pwd)
state="$skill/assets/hyperframes-verified.txt"
old=$(awk 'NR==1{print $1}' "$state")
context="$(dirname "$0")/../../analyze-video/scripts/video_context.py"
hf=()
if [ -f "$context" ] && command -v python3 >/dev/null; then
  args=$(python3 "$context" hyperframes) || exit 1
  if [ -n "$args" ]; then
    while IFS= read -r arg; do hf+=("$arg"); done <<< "$args"
  fi
elif [ -n "${HYPERFRAMES_CLI:-}" ]; then
  read -r -a hf <<< "$HYPERFRAMES_CLI"
fi
if [ "${#hf[@]}" -eq 0 ]; then echo "HyperFrames $old: the verified version (npx); nothing to check"; exit 0; fi
new=$("${hf[@]}" --version 2>/dev/null | tail -n1) || { echo "FAIL: '${hf[*]} --version' does not run. Unset HYPERFRAMES_CLI to use $old."; exit 1; }
if [ "$new" = "$old" ]; then echo "HyperFrames $new: verified"; exit 0; fi
for tool in npx uv curl ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "Cannot check HyperFrames $new: $tool is missing on this machine. Unset HYPERFRAMES_CLI to use $old."; exit 1; }
done

work=$(mktemp -d "${TMPDIR:-/tmp}/hf-verify.XXXXXX")
echo "HyperFrames changed from $old to $new: checking the recipes in $work"
# The template's fonts are declared with local system faces, so the test needs no network and both versions render the
# same fallback; a family used without @font-face is a check error.
# GSAP is downloaded once for both copies: a browser that cannot reach its CDN draws the scenes without animation, and the
# comparison would blame the version.
gsap=$(sed -n 's/.*<script src="\(https:[^"]*gsap[^"]*\)".*/\1/p' "$skill/assets/visual-video/index.html")
curl -q -fsSL --max-time 60 -o "$work/gsap.min.js" "$gsap" \
  || { echo "Could not download GSAP ($gsap); the comparison was not made."; exit 1; }
families=$(sed -n 's/.*--font-\(display\|text\):"\([^"]*\)".*/\2/p' "$skill/assets/visual-video/assets/brand.css")
for v in old new; do
  cp -R "$skill/assets/visual-video" "$work/$v"
  mkdir -p "$work/$v/assets/fonts"
  cp "$work/gsap.min.js" "$work/$v/assets/"
  python3 -I - "$work/$v/index.html" "$gsap" <<'PY'
import pathlib, sys
page = pathlib.Path(sys.argv[1])
page.write_text(page.read_text(encoding="utf-8").replace(sys.argv[2], "assets/gsap.min.js"), encoding="utf-8")
PY
  while IFS= read -r f; do
    [ -n "$f" ] && printf '@font-face{font-family:"%s";font-weight:100 900;src:local("DejaVu Sans"),local("Helvetica"),local("Arial")}\n' "$f"
  done <<< "$families" > "$work/$v/assets/fonts/fonts.css"
done
(cd "$work/old" && npx --yes "hyperframes@$old" snapshot --frames 6 --no-end --output "$work/frames-old" >/dev/null 2>&1) \
  || { echo "Could not take frames with the verified version $old; the comparison was not made."; exit 1; }
(cd "$work/new" && "${hf[@]}" snapshot --frames 6 --no-end --output "$work/frames-new" >/dev/null 2>&1) \
  || { echo "FAIL: HyperFrames $new does not take the template's frames. Unset HYPERFRAMES_CLI to use $old."; exit 1; }

# Frames: mean difference per channel and share of pixels that change more than 16 levels. Antialiasing between
# versions stays far below both thresholds; a moved, missing or restyled element does not.
compared=0
uv run -q --with pillow --with numpy python - "$work" <<'PY' || compared=$?
import glob, os, sys
import numpy as np
from PIL import Image
work = sys.argv[1]
old = sorted(glob.glob(os.path.join(work, "frames-old", "*.png")))
if not old:
    print("  no frames from the verified version"); sys.exit(1)
bad = []
for a in old:
    b = a.replace("frames-old", "frames-new")
    x = np.asarray(Image.open(a).convert("RGB")).astype(int)
    y = np.asarray(Image.open(b).convert("RGB")).astype(int) if os.path.exists(b) else None
    if y is None or x.shape != y.shape:
        bad.append((os.path.basename(a), "missing or a different size")); continue
    d = np.abs(x - y).max(axis=2)
    mean, changed = d.mean(), (d > 16).mean() * 100
    print(f"  {os.path.basename(a)}: mean difference {mean:.2f}, changed pixels {changed:.2f} %")
    if mean > 1.5 or changed > 2:
        Image.fromarray(np.hstack([x, np.full((x.shape[0], 20, 3), (255, 0, 255)), y]).astype("uint8")).save(
            os.path.join(work, "difference-" + os.path.basename(a)))
        bad.append((os.path.basename(a), f"{changed:.1f} % of pixels changed"))
for name, why in bad:
    print(f"  different: {name} ({why})")
sys.exit(4 if bad else 0)
PY
case "$compared" in
  0|4) ;;
  *) echo "The frames of $old and $new could not be compared. Unset HYPERFRAMES_CLI to use $old."; exit 1 ;;
esac

(cd "$work/new" && "${hf[@]}" check --json > "$work/check.json" 2>/dev/null) || true
errors=$(python3 -I - "$work/check.json" <<'PY'
import json, sys
t = open(sys.argv[1]).read()
d = json.loads(t[t.index("{"):]) if "{" in t else {}
print(sum((d.get(k) or {}).get("errorCount") or 0 for k in ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio")) if d else "no result")
PY
)
if [ "$errors" != "0" ]; then
  echo "FAIL: the check of HyperFrames $new gives $errors error(s) on the template (detail in $work/check.json)."
  echo "Adjust the recipes or unset HYPERFRAMES_CLI to use $old."
  exit 1
fi

(cd "$work/new" && "${hf[@]}" render --quiet --fps 30 -q draft --start 0 --end 4 --output "$work/test.mp4" >/dev/null 2>&1) \
  || { echo "FAIL: HyperFrames $new does not render the template. Unset HYPERFRAMES_CLI to use $old."; exit 1; }
duration=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$work/test.mp4")
awk -v d="$duration" 'BEGIN { exit !(d > 3.5 && d < 4.5) }' \
  || { echo "FAIL: the test render lasts $duration s instead of 4 s ($work/test.mp4)."; exit 1; }
"$skill/scripts/check-render.sh" "$work/test.mp4" --only-strips >/dev/null \
  || { echo "FAIL: the test render has defective frames ($work/test.mp4)."; exit 1; }

if [ "$compared" -eq 4 ] && [ "$accept" -eq 0 ]; then
  echo "REVIEW: $new passes its check and its render, but the template does not look the same as with $old. Comparisons (before | after) in $work/difference-*.png."
  echo "If the user approves them: verify-hyperframes.sh --accept. Otherwise unset HYPERFRAMES_CLI to use $old."
  exit 2
fi
printf '%s %s\n' "$new" "$(date +%F)" > "$state"
echo "HyperFrames $new verified and recorded in $state."
rm -rf "$work"
