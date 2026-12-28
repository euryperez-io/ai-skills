#!/usr/bin/env python3
"""Serves the editing pages locally and saves each selection in their JSON file.

Usage: python3 serve-choice-page.py <dir> [port] [file.json|-] [page.html]
   (defaults 8766, sentences.json and choose-takes.html; run in the background)
- Takes (analyze-video):       serve-choice-page.py <takes_dir> 8766 sentences.json choose-takes.html
- Sounds (find-video-audio):   serve-choice-page.py <candidates_dir> 8767 sounds.json choose-sounds.html
- B-roll (edit-short-video):   serve-choice-page.py <broll_dir> 8768 - preview-broll.html   ("-": no choice is saved)
- Review (edit-short-video):   serve-choice-page.py <review_dir> 8770 - review.html
- Script (write-short-video-script): serve-choice-page.py <edit/script> 8769 script-state.json review-script.html
  (the same server shows record-script.html)
Open http://localhost:<port>/: "/" redirects to the page. It listens on 127.0.0.1; $CHOICE_PAGE_HOST sets another
address, for a user who opens the page from another device of a private network they trust (the server has no
authentication). The JSON file is a list of rows, each with "clip" as id.

Protocol of the choice pages:
- GET  /state   returns {clip: chosen} for the rows that already have "chosen", so the page restores the choice on load.
- POST /choose  with {"clip": ..., "choice": ...} saves "chosen" in that row ("take" is accepted as an alias of
  "choice"). The clip id is compared as text, so "2" and 2 name the same row. It answers {"ok": true, "clip", "choice"}
  only once the whole file is on disk (a temporary file in the same folder, fsync, rename over the real file and fsync
  of the folder, keeping the file's mode and writing through a symlink), and {"ok": false, "error"} with 400 for a bad
  request, 404 for an id that matches no row or a page served read only, and 500 when the disk fails. The pages show
  "Saved" only on that answer.
So the agent reads the choice without the user copying or pasting anything. Opened as a file (file://) the pages still
work with their "Copy choice" button.

- POST /times   adds what a visit took to load (how long until it played, stops, jumps, levels) as a line of
  <dir>/viewing-times.jsonl, with its time and its browser, only when that file is there: the review page makes it.

Files are served with byte ranges (206 Partial Content): Safari asks for video in ranges to play and seek it, and
without them every request downloads the whole file. The browser keeps for a day what has its content in its address (the
levels of a video in .levels/, and a file asked for with ?v=), asks again for the pages every time, and gets texts
compressed. /_brand/fonts/ serves the workspace's brand fonts: the
assets/fonts/ folder of $BRAND_DIR when it is set, otherwise of the first brand-guide/ found in the current folder or
from <dir> upwards. Without it, /_brand/fonts/fonts.css is empty and the pages use the system fonts.
"""
import gzip
import json
import mimetypes
import os
import re
import stat
import sys
import tempfile
import threading
import time
from functools import lru_cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from pathlib import Path
import video_context as workspace


def find_brand_fonts(served_dir):
    """assets/fonts/ of the brand folder: $BRAND_DIR, ./brand-guide or the first brand-guide/ above the served folder."""
    if workspace.FILE.exists():
        return str(workspace.fonts().resolve().parent) if workspace.fonts().is_file() else None
    env = os.environ.get("BRAND_DIR")
    if env:
        fonts = os.path.join(env, "assets", "fonts")
        return os.path.realpath(fonts) if os.path.isdir(fonts) else None
    candidates = [os.path.join(os.getcwd(), "brand-guide")]
    cur = served_dir
    while True:
        candidates.append(os.path.join(cur, "brand-guide"))
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    for brand in candidates:
        fonts = os.path.join(brand, "assets", "fonts")
        if os.path.isdir(fonts):
            return os.path.realpath(fonts)
    return None


def write_json_atomic(path, data):
    """Writes next to the real file (through a symlink) and replaces it whole, keeping its mode: mkstemp creates 0600,
    and another user or tool may read the file."""
    path = os.path.realpath(path)
    folder = os.path.dirname(path) or "."
    mode = stat.S_IMODE(os.stat(path).st_mode) if os.path.exists(path) else 0o644
    fd, tmp = tempfile.mkstemp(prefix=".state-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    dfd = os.open(folder, os.O_RDONLY)          # the rename is durable only once the folder is synced
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)


@lru_cache(maxsize=8)
def compressed(path, changed):
    with open(path, "rb") as fh:
        return gzip.compress(fh.read(), 9)


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"                 # one connection for all the pieces of a video, not one for each
    timeout = 60                                  # seconds an idle connection is kept
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".m4s": "video/iso.segment",
                      ".m3u8": "application/vnd.apple.mpegurl"}

    def __init__(self, *args, state_file=None, default_page="choose-takes.html", fonts_dir=None, lock=None, **kwargs):
        self._state_file = state_file
        self._default_page = default_page
        self._fonts_dir = fonts_dir
        self._lock = lock or threading.Lock()
        super().__init__(*args, **kwargs)

    def log_message(self, *a):
        pass

    def send_response(self, code, message=None):
        self._code = code
        super().send_response(code, message)

    def end_headers(self):
        if not self._has_header("Accept-Ranges"):
            self.send_header("Accept-Ranges", "bytes")
        if self._code in (200, 206, 304) and not self._has_header("Cache-Control"):
            url = urlsplit(self.path)
            if "/.levels/" in url.path or re.search(r"(^|&)v=", url.query):
                self.send_header("Cache-Control", "private, max-age=86400, immutable")
            elif url.path.endswith(".html"):
                self.send_header("Cache-Control", "no-cache")
        if self.close_connection and not self._has_header("Connection"):
            self.send_header("Connection", "close")              # or the browser sends its next request to nobody
        super().end_headers()

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):          # the browser drops a file it no longer needs
            self.close_connection = True

    def _compressed(self):
        """A page or a script, compressed when the browser takes it; False falls back to the file as it is."""
        path = self.translate_path(self.path)
        if not path.endswith((".html", ".js", ".css")) or not os.path.isfile(path) \
                or "gzip" not in self.headers.get("Accept-Encoding", ""):
            return False
        body = compressed(path, os.stat(path).st_mtime_ns)
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path) + "; charset=utf-8")
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return True

    def _has_header(self, name):
        low = name.lower().encode("latin-1")
        return any(h.lower().startswith(low + b":") for h in getattr(self, "_headers_buffer", []))

    def _json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")             # Safari on a phone would show a cached choice
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _brand_font(self, url_path, head_only=False):
        rel = unquote(url_path[len("/_brand/fonts/"):]).lstrip("/")
        if not self._fonts_dir:
            if rel == "fonts.css":
                body = b"/* No brand fonts found for this workspace: the page uses the system fonts. */\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/css; charset=utf-8")
                self.send_header("Cache-Control", "public, max-age=3600")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if not head_only:
                    self.wfile.write(body)
                return
            self.send_error(404)
            return
        main_css = rel == "fonts.css"
        if main_css and workspace.FILE.exists():
            rel = workspace.fonts().resolve().name
        target = os.path.realpath(os.path.join(self._fonts_dir, rel))
        if os.path.commonpath([self._fonts_dir, target]) != self._fonts_dir or not os.path.isfile(target):
            self.send_error(404)
            return
        kind, _ = mimetypes.guess_type(target)
        if target.endswith(".woff2"):
            kind = "font/woff2"
        elif target.endswith(".woff"):
            kind = "font/woff"
        elif target.endswith(".css"):
            kind = "text/css; charset=utf-8"
        if Path(target).suffix.lower() not in {".css", ".woff2", ".woff", ".ttf", ".otf", ".eot"}:
            self.send_error(404)
            return
        extra = workspace.aliases().encode() if main_css else b""
        size = os.path.getsize(target) + len(extra)
        self.send_response(200)
        self.send_header("Content-Type", kind or "application/octet-stream")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("Content-Length", str(size))
        self.end_headers()
        if not head_only:
            with open(target, "rb") as fh:
                self.wfile.write(fh.read() + extra)

    def do_HEAD(self):
        path = urlsplit(self.path).path
        if path.startswith("/_brand/fonts/"):
            return self._brand_font(path, head_only=True)
        if self.headers.get("Range") and self._range(self.headers["Range"], head_only=True):
            return
        return super().do_HEAD()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith("/_brand/fonts/"):
            return self._brand_font(path)
        if path == "/state":
            if not self._state_file or not os.path.isfile(self._state_file):
                return self._json({"ok": False, "error": "no state file"}, 404)
            try:
                with self._lock:
                    with open(self._state_file, encoding="utf-8") as fh:
                        rows = json.load(fh)
                workspace.check_choices(rows)
                return self._json({str(r["clip"]): r["chosen"] for r in rows if r.get("chosen")})
            except Exception as exc:
                return self._json({"ok": False, "error": str(exc)}, 500)
        if path in ("/", "") and self._default_page and os.path.isfile(os.path.join(self.directory, self._default_page)):
            self.send_response(302)
            self.send_header("Location", "/" + self._default_page)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.headers.get("Range"):
            if self._range(self.headers["Range"]):
                return
        elif self._compressed():
            return
        return super().do_GET()

    def _range(self, header, head_only=False):
        """Answers 'Range: bytes=a-b' (also 'a-' and the suffix '-n') with 206; False falls back to the whole file."""
        path = self.translate_path(self.path)
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
        if not m or not any(m.groups()) or not os.path.isfile(path):
            return False
        size = os.path.getsize(path)
        if size == 0:
            return False
        a, b = m.groups()
        start, end = (max(0, size - int(b)), size - 1) if a == "" else (int(a), min(int(b) if b else size - 1, size - 1))
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return True
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        if head_only:
            return True
        with open(path, "rb") as fh:
            fh.seek(start)
            try:
                left = end - start + 1
                while left > 0:
                    block = fh.read(min(65536, left))
                    if not block:
                        break
                    self.wfile.write(block)
                    left -= len(block)
            except (BrokenPipeError, ConnectionResetError):       # the browser drops a range it no longer needs
                self.close_connection = True
        return True

    def _times(self):
        path = os.path.join(self.directory, "viewing-times.jsonl")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length)) if 0 < length <= 4096 else None
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return self._json({"ok": False, "error": "the request is not valid JSON"}, 400)
        if not os.path.isfile(path):
            return self._json({"ok": False, "error": "this page notes no times"}, 404)
        row = {"at": time.strftime("%Y-%m-%d %H:%M:%S %z"), "browser": self.headers.get("User-Agent", "")[:300], **data}
        with self._lock, open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return self._json({"ok": True})

    def do_POST(self):
        self.close_connection = True                       # a refused request may leave its body unread
        if urlsplit(self.path).path == "/times":
            return self._times()
        if urlsplit(self.path).path != "/choose":
            return self._json({"ok": False, "error": "unknown path"}, 404)
        if not self._state_file or not os.path.isfile(self._state_file):
            return self._json({"ok": False, "error": "this page is served read only"}, 404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads((self.rfile.read(length) if length > 0 else b"{}").decode("utf-8"))
        except Exception:
            return self._json({"ok": False, "error": "the request is not valid JSON"}, 400)
        clip = data.get("clip") if isinstance(data, dict) else None
        choice = data.get("choice", data.get("take")) if isinstance(data, dict) else None
        if clip in (None, "") or not isinstance(choice, str) or not choice:
            return self._json({"ok": False, "error": "clip or choice is missing"}, 400)
        clip, row = str(clip), None                            # the id may be a string or a number on either side
        try:
            with self._lock:
                with open(self._state_file, encoding="utf-8") as fh:
                    rows = json.load(fh)
                workspace.check_choices(rows)
                row = next((r for r in rows if str(r.get("clip")) == clip), None)
                if row is not None:
                    row["chosen"] = choice
                    write_json_atomic(self._state_file, rows)
        except OSError as exc:
            return self._json({"ok": False, "error": f"disk error: {exc.strerror or exc}"}, 500)
        except Exception as exc:
            return self._json({"ok": False, "error": str(exc)}, 500)
        if row is None:
            return self._json({"ok": False, "error": f"no row with clip {clip}"}, 404)
        print(f"{clip}: {choice}", flush=True)
        return self._json({"ok": True, "clip": clip, "choice": choice})


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    served = os.path.abspath(sys.argv[1])
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8766
    state = sys.argv[3] if len(sys.argv) > 3 else workspace.name("sentences.json")
    page = sys.argv[4] if len(sys.argv) > 4 else workspace.name("choose-takes.html")
    handler = partial(Handler, directory=served, state_file=None if state in ("-", "") else os.path.join(served, state),
                      default_page=page, fonts_dir=find_brand_fonts(served), lock=threading.Lock())
    host = os.environ.get("CHOICE_PAGE_HOST") or "127.0.0.1"
    print(f"http://{'localhost' if host in ('127.0.0.1', '0.0.0.0', '::') else host}:{port}/", flush=True)
    ThreadingHTTPServer((host, port), handler).serve_forever()


if __name__ == "__main__":
    main()
