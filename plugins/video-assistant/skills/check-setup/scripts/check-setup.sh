#!/usr/bin/env bash
# Checks what the skills of the video-assistant plugin need on this computer: ffmpeg and its encoders, Python and the
# packages some scripts import, uv, Chrome, Node.js, HyperFrames, the Codex CLI, the keys the skills read from
# environment variables (only whether they are set: values are never printed) and the Openverse application the
# workspace names, if any (it asks Openverse for a token and says whether the application is verified). Run it inside the
# workspace (it finds video-assistant.json up to the repository root) or set WORKSPACE_ROOT. Prints one line per item, with the command that installs what is missing, and
# then, per installed skill, whether it is ready.
#
# Usage: check-setup.sh [--hyperframes]
#   --hyperframes  also runs the HyperFrames CLI that edit-short-video uses ($HYPERFRAMES_CLI, or npx at the version in
#                  edit-short-video/assets/hyperframes-verified.txt); the first run downloads it.
# A skill that requires something this run did not check is UNCHECKED, never ready.
# Exit codes: 0 nothing a skill requires is missing (its UNCHECKED lines say what was not looked at); 1 something a skill
#   requires is missing; 2 wrong arguments.
set -u
run_hf=0
case "${1:-}" in
  "") ;;
  --hyperframes) run_hf=1 ;;
  -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown argument: $1 (see --help)" >&2; exit 2 ;;
esac

skills_dir=$(cd "$(dirname "$0")/../.." && pwd)
os=$(uname -s)
arch=$(uname -m)
have() { command -v "$1" >/dev/null 2>&1; }
pkg() { # pkg <brew formula> <apt package>
  if [ "$os" = Darwin ]; then echo "brew install $1"; else echo "sudo apt install $2 (or your distribution's package)"; fi
}

# Each check stores its status (ok, missing or skipped) as st_<key> and prints its line.
report() { # report <key> <status> <label> <detail>
  printf -v "st_$1" '%s' "$2"; printf -v "lb_$1" '%s' "$3"
  case "$2" in ok) mark="ok     " ;; missing) mark="MISSING" ;; *) mark="skipped" ;; esac
  if [ -n "$4" ]; then printf '  %s  %-28s %s\n' "$mark" "$3" "$4"; else printf '  %s  %s\n' "$mark" "$3"; fi
}

echo "video-assistant setup check ($os $arch)"
echo
echo "Tools and keys"

# ffmpeg, its encoders and ffprobe
if have ffmpeg && have ffprobe; then
  report ffmpeg ok "ffmpeg and ffprobe" "$(ffmpeg -hide_banner -version 2>/dev/null | awk 'NR==1{print $1, $2, $3}')"
  encoders=$(ffmpeg -hide_banner -encoders 2>/dev/null)
  enc() { printf '%s\n' "$encoders" | grep -qE "[[:space:]]$1[[:space:]]"; }
  if enc libx264 && enc aac; then report x264 ok "libx264 and aac encoders" ""
  else report x264 missing "libx264 and aac encoders" "install an ffmpeg build with them: $(pkg ffmpeg ffmpeg)"; fi
  if enc libvpx-vp9; then report vp9 ok "libvpx-vp9 encoder" ""
  else report vp9 missing "libvpx-vp9 encoder" "install an ffmpeg build with libvpx: $(pkg ffmpeg ffmpeg)"; fi
  if enc libfdk_aac; then report heaac ok "HE-AAC encoder" "ffmpeg libfdk_aac"
  elif enc aac_at; then report heaac ok "HE-AAC encoder" "ffmpeg aac_at"
  elif have fdkaac; then report heaac ok "HE-AAC encoder" "fdkaac command"
  elif [ "$os" = Darwin ]; then report heaac missing "HE-AAC encoder" "brew install ffmpeg (Homebrew's build has aac_at)"
  else report heaac missing "HE-AAC encoder" "sudo apt install fdkaac, or an ffmpeg built with libfdk_aac"; fi
else
  report ffmpeg missing "ffmpeg and ffprobe" "$(pkg ffmpeg ffmpeg)"
  report x264 missing "libx264 and aac encoders" "come with ffmpeg"
  report vp9 missing "libvpx-vp9 encoder" "comes with ffmpeg"
  if have fdkaac; then report heaac ok "HE-AAC encoder" "fdkaac command"
  else report heaac missing "HE-AAC encoder" "comes with ffmpeg on macOS; elsewhere sudo apt install fdkaac"; fi
fi

# Python 3.11+, numpy and Pillow for the python3 on the PATH
if have python3; then
  pyv=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)
  if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    report python ok "python3 3.11 or later" "Python $pyv"
  else
    report python missing "python3 3.11 or later" "Python $pyv is too old: $(pkg python python3)"
  fi
  if python3 -c 'import numpy' 2>/dev/null; then report numpy ok "numpy (python3)" ""
  else report numpy missing "numpy (python3)" "python3 -m pip install --user numpy"; fi
  if python3 -c 'import PIL' 2>/dev/null; then report pillow ok "Pillow (python3)" ""
  else report pillow missing "Pillow (python3)" "python3 -m pip install --user Pillow"; fi
else
  report python missing "python3 3.11 or later" "$(pkg python python3)"
  report numpy missing "numpy (python3)" "needs python3"
  report pillow missing "Pillow (python3)" "needs python3"
fi

if have curl; then report curl ok "curl" ""; else report curl missing "curl" "$(pkg curl curl)"; fi

if have uv; then report uv ok "uv" "$(uv --version 2>/dev/null)"
else report uv missing "uv" "curl -LsSf https://astral.sh/uv/install.sh | sh (or brew install uv)"; fi

# Chrome or Chromium, found the way the skills' scripts find it
context="$(dirname "$0")/../../analyze-video/scripts/video_context.py"
if [ -f "$context" ] && command -v python3 >/dev/null; then
  CHROME_BIN="${CHROME_BIN:-$(python3 "$context" chrome)}"
fi
chrome=""
if [ -n "${CHROME_BIN:-}" ]; then chrome="$CHROME_BIN"
elif [ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]; then
  chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
else
  for c in google-chrome google-chrome-stable chromium chromium-browser; do
    if have "$c"; then chrome=$(command -v "$c"); break; fi
  done
fi
if [ -n "$chrome" ] && { [ -x "$chrome" ] || have "$chrome"; }; then report chrome ok "Google Chrome or Chromium" "$chrome"
else report chrome missing "Google Chrome or Chromium" "install Google Chrome or Chromium, or export CHROME_BIN=<path to the browser>"; fi

# Node.js: 18 or later for Buffer, 22 or later with npx for HyperFrames
node_major=0
if have node; then node_major=$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null); fi
case "$node_major" in ''|*[!0-9]*) node_major=0 ;; esac
node_hint=$(if [ "$os" = Darwin ]; then echo "brew install node"; else echo "install Node.js 22 LTS from https://nodejs.org"; fi)
if [ "$node_major" -ge 18 ]; then report node18 ok "Node.js 18 or later" "Node.js $(node -v)"
else report node18 missing "Node.js 18 or later" "$node_hint"; fi
if [ "$node_major" -ge 22 ] && have npx; then report node22 ok "Node.js 22 or later with npx" ""
else report node22 missing "Node.js 22 or later with npx" "$node_hint"; fi

# HyperFrames, at the version the edit recipes were verified with
verified="$skills_dir/edit-short-video/assets/hyperframes-verified.txt"
if [ ! -f "$verified" ]; then
  report hyperframes skipped "HyperFrames" "edit-short-video is not installed"
elif [ "$run_hf" -eq 0 ]; then
  report hyperframes skipped "HyperFrames" "not run: pass --hyperframes to download and run it"
else
  hf_version=$(awk 'NR==1{print $1}' "$verified")
  hf=()
  if [ -f "$context" ] && command -v python3 >/dev/null; then
    args=$(python3 "$context" hyperframes) || exit 2
    if [ -n "$args" ]; then
      while IFS= read -r arg; do hf+=("$arg"); done <<< "$args"
    fi
  elif [ -n "${HYPERFRAMES_CLI:-}" ]; then
    read -r -a hf <<< "$HYPERFRAMES_CLI"
  fi
  if [ "${#hf[@]}" -eq 0 ]; then hf=(npx --yes "hyperframes@$hf_version"); fi
  if out=$("${hf[@]}" --version 2>/dev/null | tail -n1) && [ -n "$out" ]; then
    report hyperframes ok "HyperFrames" "$out${HYPERFRAMES_CLI:+ (HYPERFRAMES_CLI)}"
  else
    report hyperframes missing "HyperFrames" "'${hf[*]} --version' failed: check Node.js 22 and the network"
  fi
fi

# Codex CLI, signed in, for image generation
if have codex; then
  if codex login status >/dev/null 2>&1; then report codex ok "Codex CLI, signed in" "uses your OpenAI account"
  else report codex missing "Codex CLI, signed in" "run codex login (an OpenAI account)"; fi
else
  report codex missing "Codex CLI, signed in" "npm install -g @openai/codex, then codex login (an OpenAI account)"
fi

if have cwebp; then report cwebp ok "cwebp" ""; else report cwebp missing "cwebp" "$(pkg webp webp)"; fi

# The sounds, b-roll and script pages take their styles from analyze-video and are served by its server
if [ -f "$skills_dir/analyze-video/assets/preview-base.css" ]; then report pages ok "analyze-video (page styles)" ""
else report pages missing "analyze-video (page styles)" "install the analyze-video skill next to the other skills"; fi

# Keys and accounts, read from environment variables
if [ -n "${BUFFER_API_KEY:-}" ]; then report buffer ok "BUFFER_API_KEY" "set"
else report buffer missing "BUFFER_API_KEY" "a Buffer account; create a key at https://publish.buffer.com/settings/api and export it"; fi
zone="${BUFFER_TIMEZONE:-}"
if [ -z "$zone" ] && [ -f "$context" ] && have python3; then zone=$(python3 "$context" get schedule.timeZone); fi
if [ -n "$zone" ]; then report tz ok "time zone" "$zone"
else report tz missing "time zone" "set schedule.timeZone in video-assistant.json, or write '- Time zone:' in each piece.md"; fi
if [ -n "${BUFFER_R2_BUCKET:-}" ] && [ -n "${BUFFER_R2_PUBLIC_URL:-}" ] && have curl &&
    { { [ -n "${CLOUDFLARE_ACCOUNT_ID:-}" ] && [ -n "${CLOUDFLARE_API_TOKEN:-}" ]; } || have wrangler; }; then
  report media ok "media store for Buffer" "Cloudflare R2"
elif [ -n "${BLOB_READ_WRITE_TOKEN:-}" ] && have curl && have vercel; then
  report media ok "media store for Buffer" "Vercel Blob (vercel CLI)"
else
  report media ok "media store for Buffer" "Buffer itself: up to 100 MB per file, with a key that has the assets:write permission (a store of your own is optional: Cloudflare R2 or Vercel Blob)"
fi

# Openverse credentials for find-video-audio: a token and key_info, read past Cloudflare's cache, say whether Openverse
# verified the application. Without a verified application the searches get the anonymous quota.
search="$skills_dir/find-video-audio/scripts/audio-search.py"
guide="see Credentials in find-video-audio's references/sources-and-licenses.md"
if [ ! -f "$search" ]; then
  report openverse skipped "Openverse credentials" "find-video-audio is not installed"
elif ! have python3 || ! have curl; then
  report openverse skipped "Openverse credentials" "needs python3 and curl"
else
  ov=$(python3 "$search" credentials 2>&1); ov_rc=$?
  ov_state=$(printf '%s\n' "$ov" | tail -n1)
  ov_note=$(printf '%s\n' "$ov" | sed '$d' | paste -sd ' ' -)
  case "$ov_rc:$ov_state" in
    0:verified*) report openverse ok "Openverse credentials" "verified application (${ov_state#verified } rate limit)" ;;
    0:unverified*) report openverse missing "Openverse credentials" "unverified: anonymous quota until the link in Openverse's email is opened; it cannot be resent, so register another application if it is lost" ;;
    0:anonymous) report openverse missing "Openverse credentials" "${ov_note:-none in video-assistant.json}, so the anonymous quota (20/minute, 200/day); to register or point to them, $guide" ;;
    3:*) report openverse skipped "Openverse credentials" "could not reach Openverse" ;;
    *) report openverse missing "Openverse credentials" "$ov_state" ;;
  esac
fi

# What each skill requires and what it can do without. The Prerequisites section of each SKILL.md is the full list.
rules="add-video-effect|ffmpeg python uv node22 hyperframes|
analyze-video|ffmpeg x264 python uv chrome|
buffer-api|node18 buffer|ffmpeg tz media
design-reel-cover|ffmpeg python chrome|uv cwebp
edit-short-video|ffmpeg x264 vp9 heaac python uv node22 hyperframes|cwebp pages
find-video-audio|ffmpeg python numpy curl pages|uv openverse
generate-ai-images|codex python pillow|uv ffmpeg
recommend-video-hook||
research-content-topic||
schedule-social-piece|node18 buffer media ffmpeg x264|uv heaac tz
write-caption||
write-short-video-script||python pages"

echo
echo "Skills"
status=0
while IFS='|' read -r skill required optional; do
  [ -d "$skills_dir/$skill" ] || continue
  miss=""; opt=""; unseen=""
  for k in $required; do
    v="st_$k"; l="lb_$k"
    case "${!v}" in missing) miss="$miss, ${!l}" ;; skipped) unseen="$unseen, ${!l}" ;; esac
  done
  for k in $optional; do
    v="st_$k"
    l="lb_$k"; [ "${!v}" = missing ] && opt="$opt, ${!l}"
  done
  if [ -n "$miss" ]; then
    status=1
    printf '  %-10s %-26s missing: %s%s\n' "NOT READY" "$skill" "${miss#, }" "${unseen:+; not checked: ${unseen#, }}"
  elif [ -n "$unseen" ]; then
    printf '  %-10s %-26s not checked: %s%s\n' "UNCHECKED" "$skill" "${unseen#, }" "${opt:+; works without: ${opt#, }}"
  else
    if [ -n "$opt" ]; then printf '  %-10s %-26s works without: %s\n' "ready" "$skill" "${opt#, }"
    else printf '  %-10s %s\n' "ready" "$skill"; fi
  fi
done <<< "$rules"
exit $status
