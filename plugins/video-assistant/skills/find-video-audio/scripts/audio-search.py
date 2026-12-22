"""Search local effects first, then Openverse for audio and images under CC0 or CC BY.

Usage:
  audio-search.py sfx|music|image "words" [--online] [--page N] [--max-sec N] [--length shortest|short|medium|long]
                                          [--aspect tall|wide|square]
  audio-search.py sfx|music|image <id> [<id> ...] --download <folder>
  audio-search.py credentials

A download reads the original page and compares its license with the one Openverse gives: "matches"; "unreadable", which
the user checks by hand on the page it prints; or "different", and the file is not saved.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlencode, urlsplit
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analyze-video/scripts"))
try:
    from video_context import CONFIG, FILE, ROOT  # the workspace, found as every script finds it
except ImportError:
    ROOT = Path(os.getenv("WORKSPACE_ROOT") or ".").resolve()
    FILE = ROOT / "video-assistant.json"
    CONFIG = json.loads(FILE.read_text()) if FILE.exists() else {}
API = "https://api.openverse.org/v1/"
SOURCES = {"sfx": ("freesound", ("cc0", "by")), "music": ("jamendo", ("by",)), "image": (None, ("cc0", "by"))}
FORMATS = {"audio": ("mp3", "wav", "flac", "ogg", "m4a", "aac", "aiff", "opus"), "images": ("jpg", "jpeg", "png", "webp", "tif", "tiff")}


def local(query):
    folder = CONFIG.get("paths", {}).get("sfxPool")
    if not folder:
        return []
    pool = (ROOT / Path(folder).expanduser()).resolve()
    found = []
    for row in json.loads((pool / "index.json").read_text()):
        path = (pool / row["file"]).resolve()
        fields = " ".join([path.stem, row.get("name", ""), *row["tags"], row["license"]]).casefold()
        if (row["license"] and path.is_relative_to(pool) and path.is_file()
                and all(term in fields for term in query.casefold().split())):
            found.append({**row, "file": str(path)})
    return found


def failure(endpoint, status, text):
    try:
        detail = json.loads(text)
        detail = detail.get("detail") or detail.get("error") or ""
    except (ValueError, AttributeError):
        detail = ""
    said = f" Openverse says: {str(detail)[:200]}" if detail else ""
    if status == 429:
        return ("Openverse quota exhausted (HTTP 429): wait for it to reset before more requests. "
                "An application whose email is not verified has the anonymous quota." + said)
    if endpoint == "auth_tokens/token/" and status in (400, 401):
        return (f"Openverse rejected the credentials (HTTP {status}): check client_id and client_secret "
                "in the file or variable the workspace configuration names." + said)
    if status == 401:
        return "Openverse rejected the access token (HTTP 401): run the command again." + said
    return f"Openverse request failed (HTTP {status})." + said


def request(endpoint, data=None, token=None):
    args = ["curl", "-q", "-sS", "--max-time", "40", "-A", "video-assistant/1.4", "-w", "\n%{http_code}"]
    body = None
    if data:
        args += ["--data-binary", "@-"]
        body = urlencode(data)
    if token:
        args += ["-K", "-"]
        body = 'header = "Authorization: Bearer ' + token + '"\n'
    result = subprocess.run(args + [API + endpoint], input=body, text=True, stdout=subprocess.PIPE)
    text, _, status = result.stdout.rpartition("\n")
    if result.returncode or not status.isdigit():
        print("Could not reach Openverse", file=sys.stderr)
        raise SystemExit(3)
    if status != "200":
        raise SystemExit(failure(endpoint, int(status), text))
    return json.loads(text)


def credentials():
    """The configured credentials as JSON text and where they came from, or (None, None)."""
    settings = CONFIG.get("audio", {})
    name = settings.get("openverseEnv")
    if name and os.getenv(name):
        return os.environ[name], f"variable {name}"
    if settings.get("openverseFile"):
        path = (ROOT / Path(settings["openverseFile"]).expanduser()).resolve()
        if path.is_relative_to(ROOT):
            raise SystemExit("Keep Openverse credentials outside the workspace")
        if path.is_file():
            return path.read_text(), str(path)
        print(f"Openverse credentials file not found: {path}", file=sys.stderr)
    return None, None


def authenticate(quiet=False):
    raw, origin = credentials()
    if not raw:
        if not quiet:
            print("Anonymous Openverse quota: 20 requests/minute, 200/day", file=sys.stderr)
        return None
    try:
        creds = json.loads(raw)
        data = {"grant_type": "client_credentials",
                "client_id": creds["client_id"], "client_secret": creds["client_secret"]}
    except (ValueError, KeyError, TypeError):
        raise SystemExit(f"Openverse credentials in {origin} must be JSON with client_id and client_secret")
    return request("auth_tokens/token/", data)["access_token"]


def key_state():
    """Print anonymous, unverified or verified for the configured credentials."""
    token = authenticate(quiet=True)
    if not token:
        print("anonymous")
        return
    # Cloudflare caches /v1/rate_limit/ regardless of the token: a unique query string skips the cache.
    info = request(f"rate_limit/?nocache={time.time_ns()}", token=token)
    print("verified" if info.get("verified") else "unverified", info.get("rate_limit_model", ""))


def source_check(row):
    """Whether the original page shows the license Openverse gives."""
    page = subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "40", "-A", "video-assistant/1.4", "--",
                           row["foreign_landing_url"]], capture_output=True)
    found = {("cc0" if code.lower() == "zero" else code.lower(), version) for code, version in re.findall(
        r"creativecommons\.org/(?:licenses|publicdomain)/([a-z+-]+)/(\d\.\d)", page.stdout.decode("utf-8", "ignore"), re.I)}
    if page.returncode or not found:
        return "unreadable"
    return "matches" if (row["license"], row["license_version"]) in found else "different"


def download(row, folder, media="audio"):
    url = row["url"]
    ext = row.get("filetype") or Path(urlsplit(url).path).suffix.lstrip(".")
    if ext.lower().startswith("mp3"):
        ext = "mp3"
    if ext.lower() not in FORMATS[media]:
        raise SystemExit(f"Unknown format: {ext or 'none'}")
    check = source_check(row)
    if check == "different":
        raise SystemExit(f"Not downloaded: the original page shows another license, {row['foreign_landing_url']}")
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f'{UUID(row["id"])}.{ext}'
    receipt = file.with_suffix(".license.json")
    if file.exists() or receipt.exists():
        raise SystemExit("Candidate already exists")
    credit = ""
    if row["license"] == "by":
        if not row.get("creator"):
            raise SystemExit("Missing creator for CC BY")
        credit = (f'{row["title"]} by {row["creator"]} ({row["foreign_landing_url"]}), '
                  f'CC BY {row["license_version"]} ({row["license_url"]}){", edited" if media == "audio" else ""}')
    temp = file.with_suffix(".part")
    try:
        subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120",
                        "-o", str(temp), "--", url], check=True)
        codec = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0" if media == "audio" else "v:0",
                                         "-show_entries", "stream=codec_name", "-of", "csv=p=0", temp])
        if not codec.strip():
            raise SystemExit("No audio stream" if media == "audio" else "Not an image")
        receipt.write_text(json.dumps({**row, "credit": credit, "source_check": check, "downloaded": datetime.now(timezone.utc).isoformat()},
                                      indent=2))
        temp.rename(file)
    finally:
        temp.unlink(missing_ok=True)
    print(file, credit)
    print(f"license on the original page: {check}" + (f", check it by hand: {row['foreign_landing_url']}" if check == "unreadable" else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=[*SOURCES, "credentials"],
                        help="credentials prints anonymous, unverified or verified")
    parser.add_argument("query", nargs="*", help="Search words, or Openverse ids with --download")
    parser.add_argument("--download", type=Path, metavar="FOLDER")
    parser.add_argument("--online", action="store_true", help="Continue after reviewing local results")
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--max-sec", type=float, help="Longest duration, for audio")
    parser.add_argument("--length", choices=["shortest", "short", "medium", "long"], help="For audio")
    parser.add_argument("--aspect", choices=["tall", "wide", "square"], help="For images")
    args = parser.parse_args()
    if args.kind == "credentials":
        key_state()
        return
    if not args.query:
        parser.error("the query is required")
    words = " ".join(args.query)
    media = "images" if args.kind == "image" else "audio"
    if args.kind == "sfx" and not args.download and not args.online:
        hits = local(words)
        if hits:
            print(json.dumps(hits, indent=2))
            return
    source, licenses = SOURCES[args.kind]
    token = authenticate()

    def approved(row):
        return ((not source or row.get("source") == source) and row.get("license") in licenses and
                all(row.get(k) for k in ("license_version", "license_url", "foreign_landing_url")))

    if args.download:
        failed = 0
        for item in args.query:
            try:
                row = request(f"{media}/{UUID(item)}/", token=token)
                if not approved(row):
                    raise SystemExit("Unapproved source or incomplete license")
                download(row, args.download, media)
            except (SystemExit, ValueError, OSError, subprocess.CalledProcessError) as error:
                if getattr(error, "code", None) == 3:    # no connection: the rest would fail too
                    raise
                failed += 1
                print(f"{item}: {error}", file=sys.stderr)
        if failed:
            raise SystemExit(f"{failed} of {len(args.query)} not downloaded")
        return
    params = dict(q=words, source=source, license=",".join(licenses), page_size=20, page=args.page,
                  length=args.length if media == "audio" else None, aspect_ratio=args.aspect if media == "images" else None)
    rows = request(f"{media}/?" + urlencode({k: v for k, v in params.items() if v}), token=token)["results"]
    if args.max_sec and media == "audio":
        rows = [r for r in rows if r.get("duration") and r["duration"] <= args.max_sec * 1000]
    for row in filter(approved, rows):
        size = row.get("duration") if media == "audio" else f'{row.get("width")}x{row.get("height")}'
        print(*(row.get(k) for k in ("id", "title", "creator", "license", "license_version")), size,
              row["foreign_landing_url"], sep=" | ")


if __name__ == "__main__":
    main()
