"""Interface sounds from uisfx: synthesized, CC0, 78 cues in 12 styles.

Usage:
  uisfx.py styles
  uisfx.py list [--category C] [--style S] [--cue NAME] [--max-sec N]
  uisfx.py copy <style>/<cue> [<style>/<cue> ...] --dir social/<piece>/edit/candidates/sfx

The first run downloads the pinned npm package with curl, checks it against the registry's hash and unpacks the
sounds, their list and their license in ~/.cache/uisfx/. `copy` leaves a .license.json receipt next to each file.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

VERSION = "0.4.0"
URL = f"https://registry.npmjs.org/uisfx/-/uisfx-{VERSION}.tgz"
HASH = "W891N75C09cvpaNeChP+7BiP0Yp5VSbrIcRgZvzpFUT3o/2DxZqROmUcX50oxeyMnY4Hqxu4jEfjndVUpmheEQ=="
CACHE = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "uisfx" / VERSION
KEEP = ("manifest.json", "LICENSE-AUDIO", "sounds/")


def manifest():
    if not (CACHE / "manifest.json").is_file():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as folder:
            package, out = Path(folder) / "uisfx.tgz", Path(folder) / "files"
            if subprocess.run(["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120", "-o", str(package), URL]).returncode:
                raise SystemExit("uisfx: the package could not be downloaded")
            if base64.b64encode(hashlib.sha512(package.read_bytes()).digest()).decode() != HASH:
                raise SystemExit(f"uisfx {VERSION}: the package does not match the registry's hash; it is not used")
            with tarfile.open(package) as tar:
                for member in tar:
                    name = member.name.removeprefix("package/")
                    if member.isfile() and name.startswith(KEEP) and ".." not in name.split("/"):
                        (out / name).parent.mkdir(parents=True, exist_ok=True)
                        (out / name).write_bytes(tar.extractfile(member).read())
            shutil.rmtree(CACHE, ignore_errors=True)
            out.rename(CACHE)
    return json.loads((CACHE / "manifest.json").read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["styles", "list", "copy"])
    parser.add_argument("sounds", nargs="*")
    parser.add_argument("--category")
    parser.add_argument("--style")
    parser.add_argument("--cue")
    parser.add_argument("--max-sec", type=float)
    parser.add_argument("--dir", type=Path)
    args = parser.parse_args()
    if args.command == "copy" and not (args.sounds and args.dir):
        parser.error("copy needs <style>/<cue> and --dir")
    data = manifest()
    if args.command == "styles":
        for pack in data["packs"]:
            print(pack["name"], pack["description"], pack.get("bestFor", ""), sep=" | ")
        print("categories:", ", ".join(c["id"] for c in data["categories"]))
        return
    if args.command == "list":
        about = {c["name"]: c.get("description", "") for c in data["cues"]}
        for a in data["assets"]:
            if (args.category in (None, a["category"]) and args.style in (None, a["pack"]) and args.cue in (None, a["cue"])
                    and (args.max_sec is None or a["duration"] <= args.max_sec)):
                print(f'{a["pack"]}/{a["cue"]}', a["category"], f'{a["duration"]:.2f} s', about.get(a["cue"], ""), sep=" | ")
        return
    assets = {f'{a["pack"]}/{a["cue"]}': a for a in data["assets"]}
    missing = [key for key in args.sounds if key not in assets]
    if missing:
        raise SystemExit(f"uisfx: no sound called {', '.join(missing)}; see `uisfx.py list`")
    args.dir.mkdir(parents=True, exist_ok=True)
    for key in args.sounds:
        file = args.dir / f"uisfx-{key.replace('/', '-')}.mp3"
        shutil.copyfile(CACHE / assets[key]["files"]["mp3"]["path"], file)
        file.with_suffix(".license.json").write_text(json.dumps({
            "title": key, "creator": "uisfx", "source": f"uisfx {VERSION} (npm)", "foreign_landing_url": "https://uisfx.com",
            "license": "cc0", "license_version": "1.0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "credit": "", "downloaded": datetime.now(timezone.utc).isoformat()}, indent=2))
        print(file, "CC0", sep=" | ")


if __name__ == "__main__":
    main()
