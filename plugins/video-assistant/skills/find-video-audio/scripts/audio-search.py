"""Search local effects first, then use Openverse for licensed audio."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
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
SOURCES = {"sfx": ("freesound", ("cc0", "by")), "music": ("jamendo", ("by",))}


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


def download(row, folder):
    url = row["url"]
    ext = row.get("filetype") or Path(urlsplit(url).path).suffix.lstrip(".")
    if ext.lower().startswith("mp3"):
        ext = "mp3"
    if ext.lower() not in ("mp3", "wav", "flac", "ogg", "m4a", "aac", "aiff", "opus"):
        raise SystemExit("Unknown audio format")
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
                  f'CC BY {row["license_version"]} ({row["license_url"]}), edited')
    temp = file.with_suffix(".part")
    try:
        subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120",
                        "-o", str(temp), "--", url], check=True)
        codec = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0",
                                         "-show_entries", "stream=codec_name", "-of", "csv=p=0", temp])
        if not codec.strip():
            raise SystemExit("No audio stream")
        receipt.write_text(json.dumps({**row, "credit": credit, "downloaded": datetime.now(timezone.utc).isoformat()},
                                      indent=2))
        temp.rename(file)
    finally:
        temp.unlink(missing_ok=True)
    print(file, credit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=[*SOURCES, "credentials"],
                        help="credentials prints anonymous, unverified or verified")
    parser.add_argument("query", nargs="?", help="Search words, or Openverse UUID with --download")
    parser.add_argument("--download", type=Path, metavar="FOLDER")
    parser.add_argument("--online", action="store_true", help="Continue after reviewing local results")
    args = parser.parse_args()
    if args.kind == "credentials":
        key_state()
        return
    if not args.query:
        parser.error("the query is required")
    if args.kind == "sfx" and not args.download and not args.online:
        hits = local(args.query)
        if hits:
            print(json.dumps(hits, indent=2))
            return
    source, licenses = SOURCES[args.kind]
    token = authenticate()
    if args.download:
        rows = [request(f"audio/{UUID(args.query)}/", token=token)]
    else:
        params = dict(q=args.query, source=source, license=",".join(licenses), page_size=20)
        rows = request("audio/?" + urlencode(params), token=token)["results"]
    for row in rows:
        if (row.get("source") != source or row.get("license") not in licenses or
                not all(row.get(k) for k in ("license_version", "license_url", "foreign_landing_url"))):
            if args.download:
                raise SystemExit("Unapproved source or incomplete license")
            continue
        if args.download:
            download(row, args.download)
        else:
            print(*(row.get(k) for k in ("id", "title", "creator", "license", "license_version",
                                        "duration", "foreign_landing_url")), sep=" | ")


if __name__ == "__main__":
    main()
