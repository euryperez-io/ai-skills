"""Publishing against a fake Buffer on this machine: nothing here reaches the real one."""
import base64
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
BUFFER = SKILLS / "buffer-api/scripts/buffer.mjs"
SCHEDULE = SKILLS / "schedule-social-piece/scripts/schedule.mjs"
AUDIO_TEST = SKILLS / "edit-short-video/scripts/compressed-audio-test.py"
CHANNELS = ("instagram", "tiktok", "youtube")


class FakeBuffer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/uploads":
            status, data = self.upload(body)
            reply = json.dumps(data).encode()
        else:
            body = json.loads(body)
            self.server.sent.append(body["query"])
            status, data = self.answer(body["query"], body["variables"].get("i") or {})
            reply = data if isinstance(data, bytes) else json.dumps({"data": data}).encode()
        self.send_response(status)
        if status == 429:
            self.send_header("Retry-After", "42")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def upload(self, body):
        """The upload service, with the answers of Buffer's guide to hosting media."""
        buffer = self.server
        if buffer.upload_answer:
            return buffer.upload_answer
        metadata = {k: base64.b64decode(v).decode() for k, v in (pair.split(" ") for pair in self.headers["Upload-Metadata"].split(","))}
        buffer.uploads.append({**metadata, "bytes": body, **{h: self.headers[h] for h in (
            "Authorization", "Tus-Resumable", "Content-Type", "Upload-Length")}})
        return 201, {"id": f"asset{len(buffer.uploads)}", "type": "video", "status": "ready", "size": len(body),
                     "source": "https://media.example/file"}

    def answer(self, query, given):
        buffer = self.server
        if "dailyPostingLimits" in query:
            return 200, {"dailyPostingLimits": []}
        if "createPost" in query:
            if len(buffer.created) == buffer.creates_until_limit:
                return 429, None
            post = {"id": f"new{len(buffer.created) + 1}", "status": "scheduled", "dueAt": given.get("dueAt"),
                    "channel": given["channelId"], "mode": given["mode"], "schedulingType": "automatic", "draft": given.get("saveToDraft", False),
                    "assets": [next(iter(a.values())) for a in given["assets"]]}
            buffer.created.append(post)
            buffer.read[post["id"]] = self.as_read(given["assets"])
            return 200, {"createPost": {"__typename": "PostActionSuccess", "post": post}}
        if "deletePost" in query:
            buffer.deleted.append(given["id"])
            return 200, {"deletePost": {"__typename": "DeletePostSuccess", "id": given["id"]}}
        if "editPost" in query:
            buffer.edited.append(given["id"])
            buffer.kept = given["assets"]
            buffer.read[given["id"]] = self.as_read(given["assets"])
            return 200, {"editPost": {"__typename": "PostActionSuccess", "post": {"id": given["id"], "status": "scheduled"}}}
        if "createIdea" in query:
            buffer.ideas.append(given["content"]["title"])
            return 200, {"createIdea": {"__typename": "Idea", "id": "idea"}}
        if "posts(" in query:
            buffer.refused_queues -= 1
            wanted = given["filter"]
            found = [{"node": p} for p in buffer.posts if p["channelService"] in wanted.get("channelIds", CHANNELS)
                     and p["status"] in wanted.get("status", [p["status"]])]
            return (429, None) if buffer.refused_queues >= 0 else (200, {"posts": {"edges": found, "pageInfo": {"hasNextPage": False}}})
        if "post(" in query and given["id"] in buffer.broken:
            return buffer.broken[given["id"]]
        if "post(" in query and given["id"] in buffer.missing:
            return 200, {"post": None}
        if "post(" in query:
            sent = buffer.read.get(given["id"], [])
            assets = sent if given["id"] in buffer.edited else buffer.attached or sent
            return 200, {"post": {"id": given["id"], "status": buffer.status.get(given["id"], "sent"), "text": "",
                                  "channelService": "instagram", "schedulingType": "notification" if given["id"] in buffer.notified else "automatic",
                                  "externalLink": None if given["id"] in buffer.notified else "https://example.com/p",
                                  "dueAt": "2026-01-02T12:00:00Z", "sentAt": buffer.sent_at, "assets": assets}}
        if "channels(" in query:
            return 200, {"channels": [{"id": s, "name": f"my {s}", "service": s, "hasActiveMemberDevice": True} for s in buffer.services]}
        return 200, {"account": {"id": "a", "timezone": "UTC", "organizations": [{"id": "o", "name": "o"}]}}


    def as_read(self, assets):
        """Media as Buffer gives it back, without the alternative texts the test says it loses."""
        read = []
        for asset in assets:
            (kind, given), = asset.items()
            meta = given.get("metadata", {})
            own = {"altText": "" if meta.get("altText") in self.server.loses else meta.get("altText", ""), "userTags": meta.get("userTags")}
            read.append({"__typename": "ImageAsset" if kind == "image" else "VideoAsset", "id": given.get("id"), "source": given.get("url"),
                         **({"image": own} if kind == "image" else {"video": meta})})
        return read


class Publishing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.buffer = ThreadingHTTPServer(("127.0.0.1", 0), FakeBuffer)
        self.buffer.created, self.buffer.deleted, self.buffer.status = [], [], {}
        self.buffer.edited, self.buffer.ideas, self.buffer.sent = [], [], []
        self.buffer.refused_queues, self.buffer.creates_until_limit = 0, None
        self.buffer.uploads, self.buffer.upload_answer, self.buffer.attached = [], None, []
        self.buffer.posts, self.buffer.missing, self.buffer.services = [], [], CHANNELS
        self.buffer.read, self.buffer.loses = {}, []
        self.buffer.sent_at = "2026-01-02T12:00:00Z"
        self.buffer.broken, self.buffer.notified = {}, []
        threading.Thread(target=self.buffer.serve_forever, daemon=True).start()
        self.addCleanup(self.buffer.server_close)
        self.addCleanup(self.buffer.shutdown)
        # The upload, its check and the conversion to JPEG are stand-ins that only touch the test's folder.
        self.stand_in("vercel", """echo "$2 $(basename "$3")" >> uploads.log
[ "$2" = put ] && wc -c < "$3" | tr -d ' ' > "size-$(basename "$3")" && echo "https://x.public.blob.vercel-storage.com/$(basename "$3")"
exit 0""")
        self.stand_in("curl", 'for url; do :; done; printf "200:%s" "$(cat "size-$(basename "$url")")"')
        self.stand_in("uv", 'while [ $# -gt 2 ]; do shift; done; cp "$1" "$2"')
        self.stand_in("sips", 'while [ $# -gt 3 ]; do shift; done; cp "$1" "$3"')
        own = re.compile("BUFFER_|CLOUDFLARE_|BLOB_|BASH_ENV$|.*_proxy$", re.IGNORECASE)
        self.env = {k: v for k, v in os.environ.items() if not own.match(k)}
        self.env.update(WORKSPACE_ROOT=temp.name, PATH=f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}",
                        BUFFER_API_KEY="test", BLOB_READ_WRITE_TOKEN="test", BUFFER_STATE_DIR=".state",
                        BUFFER_API_URL=f"http://127.0.0.1:{self.buffer.server_port}",
                        BUFFER_UPLOADS_URL=f"http://127.0.0.1:{self.buffer.server_port}")

    def stand_in(self, name, script):
        file = self.root / "bin" / name
        file.parent.mkdir(exist_ok=True)
        file.write_text(f"#!/bin/sh\n{script}\n")
        file.chmod(0o700)

    def run_cli(self, cli, *args):
        return subprocess.run(["node", cli, *args], cwd=self.root, env=self.env, capture_output=True, text=True)

    def schedule(self, *args):
        return self.run_cli(SCHEDULE, *args)

    def piece(self, *channels, slides=(), when="2030-01-02 12:00 (UTC)"):
        """An approved piece without a cover: a carousel with these slides and their alternative texts or, without them, a video."""
        folder = self.root / "social/item"
        for name in ("export", "slides", "edit"):
            (folder / name).mkdir(parents=True, exist_ok=True)
        for old in (folder / "slides").iterdir():
            old.unlink()
        for name in slides:
            (folder / "slides" / name).write_text(name)
        if not slides:
            self.video(folder, "item.mp4")
        record = "# Item\n\n- AI: no\n\n## Progress\n\n- [-] 13 Cover: none\n"
        for name, heading in zip(CHANNELS, ("Instagram", "TikTok", "YouTube")):
            if name in channels:
                record += (f"\n## {heading}\n\n- Status: approved\n- Schedule: {when}\n- Title: Item\n- Category: 22\n"
                           + ("- Alt text:\n" + "".join(f"  {n}. Slide {n}\n" for n, _ in enumerate(slides, 1)) if slides else "") + "\n"
                           "Caption:\n\n```\nHi\n```\n")
        (folder / "piece.md").write_text(record)
        return folder

    def video(self, folder, name):
        self.export(folder / "export" / name)
        (folder / "edit/compressed-audio.json").write_text(json.dumps({
            "export": f"export/{name}", "listened": "2030-01-01",
            "sha1": hashlib.sha1((folder / "export" / name).read_bytes()).hexdigest()}))

    def export(self, file, color="gray"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=90x160:r=5:d=6", "-f", "lavfi",
                        "-i", "sine=d=6", file], check=True)

    def test_a_switch_obeys_its_value(self):
        self.piece("instagram", slides=["01.jpg"])
        post = ("post", "create", "--channel", "instagram", "--url", "https://example.com/a.jpg", "--text", "Hi",
                "--at", "2030-01-02 12:00", "--tz", "UTC")
        for off in (["--yes=false"], ["--yes", "false"], ["--yes=no"], ["--yes=0"], []):
            done = self.run_cli(BUFFER, *post, *off)
            self.assertIn("rehearsal", done.stderr, off)
            self.assertEqual(self.schedule("run", "item", *off).returncode, 2, off)
            self.run_cli(BUFFER, "post", "delete", "old", *off)
        unclear = self.run_cli(BUFFER, *post, "--yes=maybe")
        self.assertEqual((unclear.returncode, self.schedule("run", "item", "--yes=maybe").returncode), (2, 2))
        self.assertIn("--yes takes no value", unclear.stderr)
        self.assertEqual((self.buffer.created, self.buffer.deleted), ([], []))

        self.run_cli(BUFFER, *post, "--yes=true")
        self.run_cli(BUFFER, "post", "delete", "--yes", "old")
        self.assertEqual((len(self.buffer.created), self.buffer.deleted), (1, ["old"]))
        self.assertEqual(self.schedule("run", "item", "--now=false", "--yes").returncode, 0)
        self.assertEqual(self.buffer.created[1]["mode"], "customScheduled")
        self.schedule("run", "item", "--force=false", "--yes")
        self.assertEqual(len(self.buffer.created), 2)

    def test_each_video_keeps_its_listening(self):
        # The piece starts with the listening of item.mp4 in the form that holds a single test.
        folder = self.piece("instagram", "tiktok")
        self.stand_in("fdkaac", 'while [ $# -gt 2 ]; do shift; done; ffmpeg -v error -y -i "$2" -c:a aac "$1"')
        own, state = folder / "export/item-tiktok.mp4", folder / "edit/compressed-audio.json"

        def listen(file, *mode):
            return subprocess.run([sys.executable, AUDIO_TEST, "social/item", "--export", file, *mode], cwd=self.root,
                                  env=self.env, capture_output=True, text=True)

        def blocked():
            plan = self.schedule("plan", "item")
            found = {r["channel"]: " ".join(r["problems"]) for r in json.loads(plan.stdout).get("problems", [])}
            self.assertEqual(plan.returncode, 2 if found else 0, plan.stderr)
            return found

        self.export(own, "red")
        self.assertNotEqual(listen(own, "--check").returncode, 0)
        self.assertEqual(set(blocked()), {"tiktok"})
        self.assertEqual(listen(own).returncode, 0)
        self.assertIn("has not listened", listen(own, "--check").stderr)
        self.assertRegex(blocked()["tiktok"], "not listened and approved")
        tests = json.loads(state.read_text())
        for measured in (True, {"date": "2026-01-02"}, {"measures": {"words": 8}}, {"date": "2026-01-02", "measures": {"words": 8}}):
            tests["exports"]["export/item-tiktok.mp4"]["measured"] = measured
            state.write_text(json.dumps(tests))
            self.assertEqual(set(blocked()), set() if measured is not True and len(measured) == 2 else {"tiktok"})
        self.assertIn("accepted by measurements on 2026-01-02: nobody has listened", self.schedule("plan", "item").stdout)
        self.assertEqual(listen(own, "--listened").returncode, 0)
        self.assertEqual([listen(f, "--check").returncode for f in (folder / "export/item.mp4", own)], [0, 0])
        self.assertEqual(blocked(), {})
        self.assertEqual(set(json.loads(state.read_text())["exports"]), {"export/item.mp4", "export/item-tiktok.mp4"})

        self.export(folder / "export/item.mp4", "blue")
        self.assertIn("changed after the test", listen(folder / "export/item.mp4", "--check").stderr)
        self.assertEqual(listen(own, "--check").returncode, 0)
        self.assertEqual(set(blocked()), {"instagram"})
        self.assertRegex(blocked()["instagram"], "changed after its compressed-audio test")

    def test_a_word_left_over_stops_the_command(self):
        """The value of a switch that is neither on nor off arrives as one more word, and ignoring it would publish."""
        folder = self.piece("instagram", slides=["01.jpg"])
        registry = self.root / ".state/media.json"
        registry.parent.mkdir()
        registry.write_text(json.dumps({"blobs": [{"url": f"https://x/{name}", "store": "vercel", "postIds": [],
                                                   "uploadedAt": "2026-01-01T00:00:00Z"} for name in ("one", "two")]}))
        self.buffer.status = {"old": "scheduled"}
        record = (folder / "piece.md").read_text()
        def changes():
            log = self.root / "uploads.log"
            return (len(self.buffer.created), self.buffer.edited, self.buffer.deleted, self.buffer.ideas,
                    log.read_text().split() if log.exists() else [], (folder / "piece.md").read_text() != record)
        create = ("post", "create", "--channel", "instagram", "--url", "https://example.com/a.jpg", "--text", "Hi",
                  "--at", "2030-01-02 12:00", "--tz", "UTC")
        delete = ("raw", "mutation($i:DeletePostInput!){deletePost(input:$i){__typename}}", "--vars", '{"i":{"id":"raw"}}')
        writes = [(BUFFER, create), (BUFFER, ("post", "edit", "old", "--text", "New")), (BUFFER, ("post", "delete", "old")),
                  (BUFFER, ("ideas", "create", "--title", "Idea")), (BUFFER, ("media", "del", "https://x/one")),
                  (BUFFER, ("media", "cleanup")), (BUFFER, delete), (SCHEDULE, ("run", "item"))]
        wrong = [(cli, (*write, *words)) for cli, write in writes
                 for words in (["--yes", "maybe"], ["--yes", "falso", "--yes"], ["extra", "--yes"], ["--yes", ""])]
        wrong += [(BUFFER, ("post", "delete", "--yes", "maybe", "old")), (BUFFER, (*create, "--draft", "maybe", "--yes")),
                  (BUFFER, (*create, "--check", "maybe")), (SCHEDULE, ("run", "--yes", "maybe", "item")),
                  (SCHEDULE, ("run", "item", "--now", "maybe", "--yes")), (SCHEDULE, ("sync", "item", "--write", "maybe"))]
        for cli, args in wrong:
            with self.subTest(args=args):
                done = self.run_cli(cli, *args)
                self.assertEqual((done.returncode, changes()), (2, (0, [], [], [], [], False)))
                self.assertIn("unexpected", done.stderr)

        # The same orders without that word, with the switch before the id or the piece too.
        for cli, args in ((BUFFER, (*create, "--yes")), (BUFFER, ("post", "edit", "--yes", "old", "--text", "New")),
                          (BUFFER, ("post", "delete", "--yes", "old")), (BUFFER, ("ideas", "create", "--yes", "--title", "Idea")),
                          (BUFFER, ("media", "del", "--yes", "https://x/one")), (BUFFER, ("media", "cleanup", "--yes")),
                          (BUFFER, ("raw", "--yes", *delete[1:])), (SCHEDULE, ("run", "--yes", "item"))):
            with self.subTest(args=args):
                done = self.run_cli(cli, *args)
                self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(changes()[:4], (2, ["old"], ["old", "raw"], ["Idea"]))
        self.assertEqual([word for word in changes()[4] if word in ("one", "two")], ["one", "two"])
        self.assertTrue(changes()[5])

    def test_an_unknown_option_stops_the_command(self):
        """Ignored, "--dry-run --yes" would publish or delete. It stops before anything reaches Buffer."""
        folder = self.piece("instagram", slides=["01.jpg"])
        record = (folder / "piece.md").read_text()
        create = ("post", "create", "--channel", "instagram", "--url", "https://example.com/a.jpg", "--text", "Hi",
                  "--at", "2030-01-02 12:00", "--tz", "UTC")
        writes = [(BUFFER, create), (BUFFER, ("post", "edit", "old", "--text", "New")), (BUFFER, ("post", "delete", "old")),
                  (BUFFER, ("ideas", "create", "--title", "Idea")), (BUFFER, ("media", "put", "a.jpg")), (BUFFER, ("media", "del", "https://x/one")),
                  (BUFFER, ("media", "cleanup")), (BUFFER, ("raw", "mutation{archive{id}}")), (SCHEDULE, ("run", "item"))]
        wrong = [(cli, (*write, *options), "--dry-run") for cli, write in writes
                 for options in (["--dry-run", "--yes"], ["--dry-run", "--yes=true"], ["--dry-run=true", "--yes"], ["--dry-run"])]
        # Before the id, it takes the id as its value; an option of another command is unknown in this one too.
        wrong += [(BUFFER, ("post", "delete", "--dry-run", "old", "--yes"), "--dry-run"), (BUFFER, ("post", "--dry-run", "delete", "old", "--yes"), "--dry-run"),
                  (BUFFER, ("post", "edit", "old", "--text", "New", "--title", "New", "--yes"), "--title"), (BUFFER, ("queue", "--chanel", "tiktok"), "--chanel"),
                  (SCHEDULE, ("run", "item", "--channel", "tiktok", "--yes"), "--channel"), (SCHEDULE, ("plan", "item", "--yes"), "--yes"),
                  (SCHEDULE, ("sync", "item", "--write", "--dry-run"), "--dry-run")]
        for cli, args, option in wrong:
            with self.subTest(args=args):
                done = self.run_cli(cli, *args)
                self.assertEqual((done.returncode, self.buffer.sent), (2, []))
                self.assertIn(f"unknown option {option}", done.stderr)
        for cli, write in writes:
            with self.subTest(help=write):
                done = self.run_cli(cli, *write, "--help", "--yes")
                self.assertEqual((done.returncode, self.buffer.sent), (0, []))
        self.assertFalse((self.root / "uploads.log").exists())
        self.assertEqual((folder / "piece.md").read_text(), record)

    def test_check_rules_over_yes(self):
        """Written together, in any order, they validate or rehearse: nothing is published, edited or deleted."""
        folder = self.piece("instagram", slides=["01.jpg"])
        registry = self.root / ".state/media.json"
        registry.parent.mkdir()
        blobs = json.dumps({"blobs": [{"url": "https://x/one", "store": "vercel", "postIds": ["old"], "uploadedAt": "2026-01-01T00:00:00Z"},
                                      {"url": "https://x/two", "store": "vercel", "postIds": [], "uploadedAt": "2026-01-01T00:00:00Z"}]})
        registry.write_text(blobs)
        self.buffer.status = {"old": "scheduled"}
        record = (folder / "piece.md").read_text()
        create = ("post", "create", "--channel", "instagram", "--url", "https://example.com/a.jpg", "--text", "Hi",
                  "--at", "2030-01-02 12:00", "--tz", "UTC")
        for cli, args in ((BUFFER, create), (BUFFER, ("post", "edit", "old", "--text", "New")), (BUFFER, ("post", "delete", "old")),
                          (BUFFER, ("ideas", "create", "--title", "Idea")), (BUFFER, ("media", "del", "https://x/two")),
                          (BUFFER, ("media", "cleanup")), (BUFFER, ("raw", "mutation{archive{id}}")), (SCHEDULE, ("run", "item"))):
            for flags in (("--check", "--yes"), ("--yes", "--check")):
                with self.subTest(args=(*args, *flags)):
                    done = self.run_cli(cli, *args, *flags)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    # Only the temporary drafts are created, and each one is deleted.
                    self.assertEqual([p["id"] for p in self.buffer.created if p["draft"]], self.buffer.deleted)
                    self.assertEqual([p["id"] for p in self.buffer.created if not p["draft"]], [])
                    self.assertEqual((self.buffer.edited, self.buffer.ideas), ([], []))
                    self.assertNotIn("mutation{archive{id}}", self.buffer.sent)
                    self.assertLessEqual({"https://x/one", "https://x/two"}, {b["url"] for b in json.loads(registry.read_text())["blobs"]})
                    self.assertEqual((folder / "piece.md").read_text(), record)
        self.assertEqual(len(self.buffer.deleted), 4)

        # sync has no --yes: its --write gives way to --check too.
        sent = record.replace("Status: approved", "Status: scheduled (2026-01-02 12:00, UTC).\n- Buffer: gone")
        (folder / "piece.md").write_text(sent)
        self.assertEqual(self.schedule("sync", "item", "--write", "--check").returncode, 0)
        self.assertEqual((folder / "piece.md").read_text(), sent)

    def test_raw_sends_only_certain_reads_without_yes(self):
        """Whatever is not certainly a read-only query stops: the server would run it."""
        bom, write, read = "\ufeff", "mutation{archive{id}}", "{account{id}}"
        deep = 'query A($i:X={a:"}",b:[1,-2.5e3]},$s:String="mutation")@live(if:true){note(input:$i,text:"\\"}{ # no")@skip(if:false){...F id}}'
        reads = [read, f"query{read}", f"  \n\t,, query {read}", f"{bom}{read}", f"# mutation\r\n{read}", f"query mutation{read}",
                 f"{read}#{write}", 'fragment F on Post{id} query B{posts{...F}}', f"query A{read} query B{read}", deep,
                 f"{deep} fragment F on Post @live{{id mutation}}", '{note(text:"""a \\""" } mutation{b} "quoted" """){id}}', '{note(text:"" t:"\\u00e9"){id}}']
        stops = [write, f"# note\n{write}", f"#\r{write}", f"\n\t ,,{write}", f"{bom}{write}", f"{bom} # a\n,{bom}{write}", f"query A{read}{write}",
                 f"{read},{write}", f"{read}# end\n{write}", f"fragment F on Post{{id}} {write}", f"fragment F on Post{{id}}#\n,mutation M{{archive{{...F}}}}",
                 f"query A{read} mutation B{{archive{{id}}}} query C{read}", f'{{note(text:"\\"){{id}}}}{write}', f'{{note(text:""){{id}}}}{write}',
                 f'{{note(text:"""a \\"""){{id}}}} """){{id}}}}{write}', f'{{note(text:"{{"){{id}}}}{write}', f'"""query"""{write}',
                 "subscription{posts{id}}", f"MUTATION{read}", f"Query{read}", f"# a\u2028{write}\n{read}", f"\u00a0{read}", f"\u2028{write}",
                 f"query A mutation{read}", f"query A B{read}", f"query 1{read}", "query", "{account{id}", "{account{id}}}", "{account(a:[1){id}}", '{note(text:"a){id}}',
                 '{note(text:"""a){id}}', "fragment F on Post{id}", f"fragment on on Post{{id}} {read}", "type A{id:ID}", f"extend{read}", "#", ",", f"{read}\0",
                 f"{read};{write}", f"{read}\u200b{write}"]
        file = self.root / "document.graphql"
        for document in [*reads, *stops]:
            # A NUL cannot travel as an argument.
            for given in (["--file", file], [document])[:1 if "\0" in document else 2]:
                with self.subTest(document=document, given=given[0]):
                    file.write_bytes(document.encode())
                    self.buffer.sent.clear()
                    done = self.run_cli(BUFFER, "raw", *given)
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(self.buffer.sent, [document] if document in reads else [])
                    self.assertEqual("rehearsal" in done.stderr, document not in reads)
        self.buffer.sent.clear()
        for given in (["--yes", "--file", file], [f"# note\n{write}", "--yes"]):
            file.write_text(write)
            self.assertEqual(self.run_cli(BUFFER, "raw", *given).returncode, 0)
        self.assertEqual(self.buffer.sent, [write, f"# note\n{write}"])

    def test_a_repeated_channel_is_scheduled_once(self):
        folder = self.piece("instagram", slides=["01.jpg"])
        done = self.schedule("run", "item", "--channels", "instagram, Instagram", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(self.buffer.created), 1)
        self.assertIn("- Buffer: new1\n", (folder / "piece.md").read_text())

    def test_the_sync_of_a_piece_cleans_only_its_files(self):
        old = "2026-01-01T00:00:00Z"
        files = {"own": ["mine"], "shared": ["mine", "waiting"], "other-sent": ["theirs"], "unused": []}
        def reset():
            (self.root / ".state").mkdir(exist_ok=True)
            (self.root / ".state/media.json").write_text(json.dumps({"blobs": [
                {"url": f"https://x/{name}", "store": "vercel", "uploadedAt": old, "postIds": posts} for name, posts in files.items()]}))
            for name, post in (("item", "mine"), ("second", "waiting")):
                (self.root / "social" / name).mkdir(parents=True, exist_ok=True)
                (self.root / "social" / name / "piece.md").write_text(
                    f"# {name}\n## Instagram\n- Status: scheduled (2026-01-02 12:00, UTC).\n- Buffer: {post}\n")
        def left():
            return {b["url"].split("/")[-1] for b in json.loads((self.root / ".state/media.json").read_text())["blobs"]}
        self.buffer.status = {"waiting": "scheduled"}
        reset()
        self.assertEqual(self.schedule("sync", "item", "--write=false").returncode, 0)
        self.assertEqual(left(), set(files))
        done = self.schedule("sync", "item", "--write")
        self.assertIn('{"deleted":1}', done.stderr)
        self.assertEqual(left(), {"shared", "other-sent", "unused"})
        reset()
        self.schedule("sync", "--write")
        self.assertEqual(left(), {"shared"})
        self.assertEqual(self.run_cli(BUFFER, "media", "cleanup", "--posts", "--yes").returncode, 2)

    def scheduled(self, **copies):
        """A piece of two scheduled channels, posts "one" and "two", and the copies in R2 with the posts that use each."""
        self.env.update(CLOUDFLARE_ACCOUNT_ID="account", CLOUDFLARE_API_TOKEN="r2-secret")
        (self.root / ".state").mkdir()
        (self.root / ".state/media.json").write_text(json.dumps({"blobs": [
            {"url": f"https://media.example/buffer/{name}.mp4", "store": "r2", "bucket": "media", "key": f"buffer/{name}.mp4",
             "uploadedAt": "2026-01-01T00:00:00Z", "postIds": posts} for name, posts in copies.items()]}))
        record = self.root / "social/item/piece.md"
        record.parent.mkdir(parents=True)
        record.write_text("# Item\n\n- Time zone: Europe/Madrid\n" + "".join(
            f"\n## {name}\n\n- Status: scheduled (2026-01-02 13:00, Europe/Madrid).\n- Schedule: 2026-01-02 13:00\n- Buffer: {post}\n- Link:\n"
            for name, post in (("Instagram", "one"), ("TikTok", "two"))))
        return record

    def copies(self):
        return {b["key"] for b in json.loads((self.root / ".state/media.json").read_text())["blobs"]}

    def test_a_copy_that_cannot_be_deleted_says_why_and_is_tried_again(self):
        record = self.scheduled(refused=["one", "two"], other=["two"])
        self.stand_in("curl", """case "$*" in *refused*) printf 403;; *) printf 200;; esac""")
        done = self.schedule("sync", "item", "--write")
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("copy not deleted: https://media.example/buffer/refused.mp4: R2 DELETE of media/buffer/refused.mp4 failed (HTTP 403): "
                      "the token in CLOUDFLARE_API_TOKEN may not write there", done.stderr)
        # It does not stop the other copies, and the record is up to date all the same.
        self.assertEqual(self.copies(), {"buffer/refused.mp4"})
        self.assertEqual(record.read_text().count("- Status: published (2026-01-02)."), 2)
        # With nothing left to mark, for the piece or for all of them, the copy is still tried and its reason said.
        for args in (("item",), ()):
            again = self.schedule("sync", *args, "--write")
            self.assertEqual(again.returncode, 1, again.stderr)
            self.assertIn("(HTTP 403)", again.stderr)
        self.stand_in("curl", "printf 200")
        done = self.schedule("sync", "item", "--write")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('{"deleted":1}', done.stderr)
        self.assertEqual(self.copies(), set())
        # Nothing is asked or said once no copy is left.
        self.buffer.sent.clear()
        self.assertNotIn("copy", self.schedule("sync", "item", "--write").stderr)
        self.assertEqual(self.buffer.sent, [])

    def test_a_copy_that_stays_says_what_it_waits_for(self):
        self.scheduled(shared=["one", "two"])
        self.stand_in("curl", "printf 200")
        for status, why in (("scheduled", "keep (pending publication), its posts are sent, scheduled"),
                            ("error", "keep (post with an error, can be retried), its posts are sent, error")):
            with self.subTest(status=status):
                self.buffer.status = {"two": status}
                done = self.schedule("sync", "item", "--write")
                self.assertIn(f"copy kept: https://media.example/buffer/shared.mp4: {why}", done.stderr)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(self.copies(), {"buffer/shared.mp4"})

    def test_a_post_that_only_notified_the_phone_keeps_its_copy(self):
        record = self.scheduled(shared=["one", "two"])
        self.stand_in("curl", "printf 200")
        self.buffer.notified = ["two"]
        # In the same run as the other channel, and in the next one, with the other already published.
        for turn in ("same", "next"):
            with self.subTest(turn=turn):
                done = self.schedule("sync", "item", "--write")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn("copy kept: https://media.example/buffer/shared.mp4: keep (the phone was only notified: a person publishes it)", done.stderr)
                self.assertEqual(self.copies(), {"buffer/shared.mp4"})
        self.assertIn('"deleted": 0', self.run_cli(BUFFER, "media", "cleanup", "--yes").stdout)
        # Once the person marks it, it goes.
        record.write_text(record.read_text().replace("- Status: scheduled (2026-01-02 13:00, Europe/Madrid).", "- Status: published (2026-01-02)."))
        done = self.schedule("sync", "item", "--write")
        self.assertIn('{"deleted":1}', done.stderr)
        self.assertEqual(self.copies(), set())

    def test_only_buffer_says_that_a_post_is_gone(self):
        self.scheduled(shared=["one", "two"], own=["two"])
        self.stand_in("curl", "printf 200")
        error = lambda *all: json.dumps({"errors": [{"message": m, "extensions": {"code": c}} for m, c in all]}).encode()
        post, channel = ("Post not found", "NOT_FOUND"), ("Channel not found", "NOT_FOUND")
        for status, answer in ((404, b"<h1>Not Found</h1>"), (401, b""), (429, b""), (500, b"<h1>Not Found</h1>"), (503, error(post)),
                               (200, error(channel)), (200, error(("boom", "INTERNAL_SERVER_ERROR"), post))):
            with self.subTest(status=status, answer=answer):
                self.buffer.broken = {"two": (status, answer)}
                done = self.schedule("sync", "item", "--write")
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertIn("1 not checked: Buffer did not answer", done.stderr)
                self.assertIn("copy kept: https://media.example/buffer/shared.mp4: keep (Buffer did not say where a post is)", done.stderr)
                self.assertIn("copy kept: https://media.example/buffer/own.mp4: ", done.stderr)
                self.assertEqual(self.copies(), {"buffer/shared.mp4", "buffer/own.mp4"})
        self.buffer.broken = {"two": (200, error(post))}
        done = self.schedule("sync", "item", "--write")
        self.assertEqual(done.returncode, 0, done.stderr)
        # Its record still gives it as scheduled, so its copies stay, also the one shared with a post that is out.
        self.assertIn("copy kept: https://media.example/buffer/shared.mp4: keep (Buffer no longer has a post that its record gives as scheduled)", done.stderr)
        self.assertIn("copy kept: https://media.example/buffer/own.mp4: Buffer no longer has its post", done.stderr)
        self.assertEqual(self.copies(), {"buffer/shared.mp4", "buffer/own.mp4"})
        self.assertIn('"deleted": 2', self.run_cli(BUFFER, "media", "cleanup", "--yes").stdout)

    def test_a_copy_whose_posts_all_failed_is_named(self):
        self.scheduled(shared=["one", "two"])
        self.buffer.status = {"one": "error", "two": "error"}
        for turn in ("first", "next"):
            with self.subTest(turn=turn):
                done = self.schedule("sync", "item", "--write")
                self.assertIn("copy kept: https://media.example/buffer/shared.mp4: its record says that its post failed in Buffer", done.stderr)
                self.assertEqual((done.returncode, self.copies()), (0, {"buffer/shared.mp4"}))

    def test_what_failed_is_the_last_line(self):
        self.scheduled(refused=["one"], other=["two"])
        self.buffer.notified = ["two"]
        self.stand_in("curl", "printf 403")
        done = self.schedule("sync", "item", "--write")
        self.assertEqual(done.returncode, 1)
        self.assertIn("copy not deleted: https://media.example/buffer/refused.mp4", done.stderr.strip().splitlines()[-1])
        self.stand_in("curl", "printf 200")
        self.buffer.broken = {"two": (500, b"")}
        done = self.schedule("sync", "item", "--write")
        self.assertEqual(done.returncode, 1)
        self.assertIn('{"deleted":1}', done.stderr)
        self.assertIn("1 not checked: Buffer did not answer", done.stderr.strip().splitlines()[-1])

    def test_a_copy_of_another_registry_is_said(self):
        self.scheduled()
        done = self.schedule("sync", "item", "--write")
        self.assertIn("no copy of post one in .state/media.json", done.stderr)
        (self.root / ".state/media.json").write_text("{")
        (self.root / "social/item/piece.md").write_text("# Item\n## Instagram\n- Status: scheduled (2026-01-02 12:00, UTC).\n- Buffer: one\n")
        done = self.schedule("sync", "item", "--write")
        self.assertIn("no copy was deleted: the registry of uploaded media cannot be read", done.stderr)
        self.assertEqual(done.returncode, 1)

    def test_the_record_has_the_hour_it_went_out(self):
        record = self.scheduled()
        self.buffer.sent_at = "2026-01-02T12:23:05Z"
        row = json.loads(self.schedule("sync", "item", "--write").stdout)[0]
        self.assertEqual(row["published_at"], "2026-01-02 13:23 (Europe/Madrid)")
        self.assertIn("- Status: published (2026-01-02).\n- Published at: 2026-01-02 13:23 (Europe/Madrid)\n- Schedule: 2026-01-02 13:00\n", record.read_text())
        # Without Buffer's own hour, the one of the plan is not given as real.
        record.write_text("# Item\n## Instagram\n- Status: scheduled (2026-01-02 12:00, UTC).\n- Buffer: one\n")
        self.buffer.sent_at = None
        self.schedule("sync", "item", "--write")
        self.assertIn("- Status: published (2026-01-02).\n- Link:", record.read_text())

    def test_a_carousel_goes_whole(self):
        self.piece("instagram", slides=["01.png", "02.jpg", "03.png"])
        done = self.schedule("run", "item", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        sent = [re.sub(r"buffer-(\d+)-.*", r"\1", asset["url"].split("/")[-1]) for asset in self.buffer.created[0]["assets"]]
        self.assertEqual(sent, ["01", "02", "03"])
        for slides, message in ((["01.png", "03.png"], "goes up to 03 and has no 02"), (["02.jpg"], "has no 01"),
                                (["01.png", "02.jpg", "02.png"], "slide 02 is repeated in slides/ (02.jpg, 02.png)")):
            self.piece("instagram", slides=slides)
            done = self.schedule("run", "item", "--yes")
            self.assertEqual(done.returncode, 2)
            self.assertIn(message, done.stdout)
        self.assertEqual(len(self.buffer.created), 1)

    def test_each_slide_goes_with_its_alternative_text(self):
        folder = self.piece("instagram", slides=["01.jpg", "02.jpg", "03.jpg"])
        record, written = folder / "piece.md", (folder / "piece.md").read_text()
        self.env["TMPDIR"] = str(self.root)
        listed = "- Alt text:\n  1. Slide 1\n  2. Slide 2\n  3. Slide 3\n"
        self.assertIn(listed, written)

        def run(alt, *args):
            record.write_text(written.replace(listed, alt))
            done = self.schedule(*(args or ("run", "item", "--yes")))
            self.assertFalse(list(self.root.glob("schedule-*")))
            return done

        def alts():
            return [a.get("metadata", {}).get("altText") for a in self.buffer.created[-1]["assets"]]

        # One missing, or none, stops the piece before anything is sent.
        for alt, count in (("", 0), ("- Alt text:\n  1. One\n  2. Two\n", 2), ("- Alt text: only one\n", 1), ("- Alt text:\n- Privacy: public\n", 0)):
            done = run(alt)
            self.assertEqual(done.returncode, 2, alt)
            self.assertIn(f"{count} alternative texts for 3 slides", done.stdout)
        self.assertEqual(self.buffer.created, [])
        self.assertEqual(run(listed, "plan", "item").returncode, 0)

        # In a list, numbered or not, with a text that goes on in the next line.
        for alt in ("- Alt text:\n  1. One: «a, b»\n  2. Two\n     goes on\n  3. Three\n", "- Alt text:\n\n  - One: «a, b»\n  - Two goes on\n  - Three\n",
                    "Alt text:\n\n- One: «a, b»\n- Two goes on\n- Three\n"):
            done = run(alt)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertEqual(alts(), ["One: «a, b»", "Two goes on", "Three"])
        done = run("- Alt text: none\n")
        self.assertEqual((done.returncode, alts()), (0, [None] * 3), done.stderr)

        # Buffer has to give every one back. The test draft is deleted all the same, and the post of the real run is in the record.
        self.buffer.loses = ["Slide 2"]
        done = run(listed, "plan", "item", "--check")
        self.assertEqual(done.returncode, 1)
        self.assertIn("did not keep the alternative text of image(s) 2", done.stdout)
        self.assertEqual(self.buffer.deleted, [self.buffer.created[-1]["id"]])
        done = run(listed)
        self.assertEqual(done.returncode, 1)
        self.assertIn(f"post edit {self.buffer.created[-1]['id']} --alt-text-file", done.stdout)
        self.assertIn(f"- Buffer: {self.buffer.created[-1]['id']}", record.read_text())

    def alt_text(self, slides, alt):
        """What `run --yes` answers and the alternative texts Buffer gets with this instead of the list of the record."""
        record = self.piece("instagram", slides=[f"{n:02d}.jpg" for n in range(1, slides + 1)]) / "piece.md"
        written = record.read_text()
        listed = "- Alt text:\n" + "".join(f"  {n}. Slide {n}\n" for n in range(1, slides + 1))
        self.assertIn(listed, written)
        record.write_text(written.replace(listed, alt))
        self.buffer.created.clear()
        done = self.schedule("run", "item", "--yes")
        return done, [a.get("metadata", {}).get("altText") for p in self.buffer.created for a in p["assets"]]

    def alt_line(self, text):
        return next(n for n, line in enumerate((self.root / "social/item/piece.md").read_text().split("\n"), 1) if line == text)

    def test_the_list_of_alternative_texts_wins(self):
        for slides in (3, 1):
            texts = [f"Slide {n}" for n in range(1, slides + 1)]
            below = "".join(f"  {n}. {t}\n" for n, t in enumerate(texts, 1))
            for behind in ("one per slide, in their order...", "(uno por slide)", "A cup", "one per slide,\n  in their order"):
                for gap in ("", "\n"):
                    done, sent = self.alt_text(slides, f"- Alt text: {behind}\n{gap}{below}")
                    self.assertEqual((done.returncode, sent), (0, texts), (behind, done.stdout + done.stderr))
        # The next field is not one more text of the list.
        self.assertEqual(self.alt_text(1, "Alt text:\n- A cup\n- Privacy: public\n")[1], ["A cup"])
        # A list under "none" says two things.
        done, sent = self.alt_text(1, "- Alt text: none\n  1. A cup\n")
        self.assertEqual((done.returncode, sent), (2, []))
        self.assertIn("leave only one", done.stdout)

    def test_a_note_is_not_an_alternative_text(self):
        # Neither in a carousel nor in a single image, and the plan says which line to correct.
        notes = ("one per slide, in their order", "One line per slide.", "Un texto por cada lámina", "(see the list)", "[pending]", "What the slides show:",
                 "The text of the poster...", "ninguno", "No", "N/A", "—", "...", "por definir", "to be defined", "pendiente", "Pendiente de escribir", "pending approval",
                 "falta", "No lleva", "sin texto alternativo", "[DATO PENDIENTE]", "TODO: the poster")
        for slides, some in ((1, notes), (3, notes[::5])):
            for note in some:
                done, sent = self.alt_text(slides, f"- Alt text: {note}\n")
                self.assertEqual((done.returncode, sent), (2, []), (slides, note))
                self.assertIn(f'line {self.alt_line(f"- Alt text: {note}")} of piece.md, \\"- Alt text: {note}\\", looks like a note', done.stdout)
        # "none" is only the word of the plugin: where the workspace uses another, it is a note too.
        self.assertEqual(self.alt_text(1, "- Alt text: none\n")[1], [None])
        (self.root / "video-assistant.json").write_text(json.dumps({"fields": {"none": "ninguna"}}))
        self.assertEqual(self.alt_text(1, "- Alt text: ninguna\n")[1], [None])
        done, sent = self.alt_text(1, "- Alt text: none\n")
        self.assertEqual((done.returncode, sent), (2, []))
        self.assertIn('or \\"- Alt text: ninguna\\"', done.stdout)

    def test_a_text_of_the_list_that_is_not_written_is_not_sent(self):
        for slides in (3, 1):
            for blank in ("…", "...", "—", "<what slide 1 shows>", "[what it shows].", "pendiente", "Pendiente de escribir", "TBD", "TODO", "N/A", "falta", "por definir", "none", ""):
                rest = "".join(f"  {n}. Slide {n}\n" for n in range(2, slides + 1))
                done, sent = self.alt_text(slides, f"- Alt text:\n  1. {blank}".rstrip(" ") + f"\n{rest}")
                self.assertEqual((done.returncode, sent), (2, []), (slides, blank))
                self.assertIn(f'line {self.alt_line(f"  1. {blank}".rstrip())} (\\"{blank}\\")', done.stdout)
        # Every one that is missing is named at once.
        done = self.alt_text(3, "- Alt text:\n  1. Slide 1\n  2. …\n  3. pending\n")[0]
        line = self.alt_line("  2. …")
        self.assertIn(f'line {line} (\\"…\\"), line {line + 1} (\\"pending\\")', done.stdout)

    def test_a_description_is_sent_whole(self):
        # On the line itself, for a single image.
        for alt, text in (("- Alt text: A cup on a table\n", "A cup on a table"), ("- Alt text: A cup on a table,\n  next to a window\n", "A cup on a table, next to a window"),
                          ("Alt text: Una taza y, debajo, «una por persona»\n- Privacy: public\n", "Una taza y, debajo, «una por persona»"),
                          *((f"- Alt text: {t}\n", t) for t in ("Todo el equipo en el escenario", "No hay nadie en la sala", "Falta una silla en la fila", "Nobody in the room", "机の上のカップ"))):
            done, sent = self.alt_text(1, alt)
            self.assertEqual((done.returncode, sent), (0, [text]), done.stdout + done.stderr)
        # In the list goes also what on the line would look like a note.
        for text in ("Pendiente de oro sobre terciopelo", "Pendiente de oro", "(Una taza)", "Una taza por imagen", "The words of the poster: «Open»...", "机の上のカップ", "Slide 1,\n     with a cup"):
            done, sent = self.alt_text(1, f"- Alt text:\n  1. {text}\n")
            self.assertEqual((done.returncode, sent), (0, [" ".join(text.split())]), done.stdout + done.stderr)

    def test_a_status_in_the_words_of_the_plugin_is_said(self):
        (self.root / "video-assistant.json").write_text(json.dumps({"fields": {
            "approved": "aprobado", "scheduled": "programado", "published": "publicado", "discarded": "descartado"}}))
        record = self.piece("instagram") / "piece.md"
        written = record.read_text().replace("- Status: approved", "- Status: {}\n- Buffer: p1")
        said = '"{}" is written "{}" in this workspace'

        def run(status, *args):
            # A post in Buffer says by itself where the piece is, so `cleanup` only needs the record without one.
            record.write_text(written.replace("{}", status).replace("\n- Buffer: p1", "" if args[0] == "cleanup" else "\n- Buffer: p1"))
            done = self.schedule(*args)
            return done.returncode, done.stdout.replace('\\"', '"')

        for key, own in (("approved", "aprobado"), ("scheduled", "programado"), ("Published", "publicado"), ("discarded", "descartado")):
            for command in ("plan", "sync", "review", "cleanup"):
                code, out = run(f"{key} (2030-01-02)", command, "item")
                self.assertIn(said.format(key.lower(), own), out, command)
                self.assertEqual(code, {"plan": 2, "sync": 1}.get(command, code), command)
        # Any other word is not one of the states either: the post it has would never be marked as published.
        code, out = run("programmed (2030-01-02)", "sync", "item", "--write")
        self.assertEqual(code, 1)
        self.assertIn('none of the states of this workspace (draft, aprobado, programado, publicado, error in Buffer, descartado)', out)
        self.assertIn("- Status: programmed (2030-01-02)", record.read_text())
        # The words of the workspace are read as always, and a state that waits for nothing in Buffer is not a problem.
        for status, rows in (("programado (2030-01-02 12:00, UTC).", 1), ("Aprobado", 0), ("publicado (2026-01-02)", 0)):
            code, out = run(status, "sync", "item")
            self.assertEqual((code, len(json.loads(out))), (0, rows), status)

    def test_the_ai_label_is_never_lost_in_how_it_is_written(self):
        record = self.piece("instagram", slides=["01.jpg"]) / "piece.md"
        text = record.read_text().replace("# Item\n\n- AI: no\n", "# Item\n")
        missing = 'no "- AI:" line in the header, before the first "## ", or in this section: write "- AI: yes" or "- AI: no"'

        def label(line, where="header"):
            """(marked as AI, or None when it is blocked; what the plan says) with this line in the record."""
            at = ("# Item\n", f"# Item\n\n{line}\n") if where == "header" else ("- Status: approved\n", f"- Status: approved\n{line}\n")
            record.write_text(text.replace(*at))
            done = self.schedule("plan", "item")
            out = json.loads(done.stdout)
            self.assertEqual(done.returncode, 2 if "problems" in out else 0, line)
            return out["results"][0]["plan"]["ai_generated"] if "results" in out else None, done.stdout.replace('\\"', '"')

        def plan(record_text):
            """Marked as AI or not, or what the plan says when this record is blocked."""
            record.write_text(record_text)
            done = self.schedule("plan", "item")
            out = json.loads(done.stdout)
            return out["results"][0]["plan"]["ai_generated"] if "results" in out else done.stdout.replace('\\"', '"')

        plugin = (("yes", True), ("Yes, a synthetic voice", True), ("true", True), ("no", False), ("No. It is an illustration.", False),
                  ("no (the voice is cloned)", None), ("no; only the voice", None), ("false", False), ("maybe", None), ("", None), ("yesterday", None), ("no idea yet", None),
                  ("no, only the voice", None), ("sí", None))
        for value, marked in plugin:
            for where in ("header", "section"):
                got, out = label(f"- AI: {value}", where)
                self.assertIs(got, marked, (value, where))
                if marked is None:
                    self.assertIn(f'"{f"- AI: {value}".strip()}", is neither a yes nor a plain no', out)
                    self.assertIn('write "- AI: yes" or "- AI: no"', out)
        self.assertIn("line 3 of piece.md", label("- AI: maybe")[1])
        self.assertNotIn(missing, label("- AI: maybe")[1])
        self.assertIsNone(label("- Source: `script.md`")[0])
        self.assertIn(missing, label("- Source: `script.md`")[1])
        # A yes in either place wins.
        self.assertIs(label("- AI: no\n- AI: yes")[0], True)

        # However the line is written, it is read or it blocks.
        for line in ("- **AI:** yes", "- **AI**: yes", "- **AI: yes**", "* AI: yes", "+ AI: yes", "  - AI: yes", "-  AI: yes", "- AI : yes", "AI: yes",
                     "- `AI`: yes", "- [x] AI: yes", "- AI = yes", "- ai: YES", "- AI: yes\r"):
            for where in ("header", "section"):
                self.assertIs(label(line, where)[0], True, (line, where))
        for line in ("- AI yes", "- AI label: yes", "- Made with AI: yes, the voice", "- AI — yes", "- AI, yes", "- AI label yes", '- AI label: "yes"',
                     "- AI label: \u2705 yes", "| AI | yes |"):
            for where in ("header", "section"):
                got, out = label(line, where)
                self.assertIsNone(got, (line, where))
                self.assertIn('not as the label that is read: write "- AI: yes"', out)
        self.assertIs(label("- AI: yes\n- Voice made with AI: yes")[0], True)
        for line in ("- Title: Three ways to use AI: are you in the right one?", "- Title: With AI yes means yes"):
            got, out = label(line)
            self.assertIsNone(got, line)
            self.assertIn(missing, out)
            self.assertIs(label(f"- AI: no\n{line}")[0], False, line)
        # A plain no settles a title that talks about AI, not a line that names the label.
        self.assertIsNone(label("- Title: Using AI: yes or no")[0])
        self.assertIs(label("- AI: no\n- Title: Using AI: yes or no")[0], False)
        self.assertIsNone(label("- AI: no\n- AI label: yes")[0])
        # What a line looks like settles nothing: a yes in a list, a quote, a table or a heading is not lost behind the no.
        for line in ("1. AI: yes", "1) **AI**: yes", "1. AI label: yes, the voice is cloned", "> AI: yes", "> - AI: yes", "> Made with AI: yes, the voice",
                     "| AI | yes |", "| Voice, made with AI | yes |", "| Instagram | AI: yes |", "# AI: yes", "### AI: yes"):
            for where in ("header", "section"):
                got, out = label(f"- AI: no\n{line}", where)
                self.assertIsNone(got, (line, where))
                self.assertIn('there is also a "- AI: no"', out)
            self.assertIn("where nothing reads it", plan(text.replace("# Item\n", "# Item\n\n- AI: no\n").rstrip("\n") + f"\n\n## Decisions\n{line}\n"), line)
        # Its place does: the title of the record and the alternative texts of a channel only talk about AI.
        titled = text.replace("# Item\n", "# Using AI: yes or no\n")
        self.assertIn('in the header, before the first "## "', plan(titled))
        self.assertIs(plan(titled.replace("or no\n", "or no\n\n- AI: no\n")), False)
        self.assertIn("check that it only talks about it", self.schedule("plan", "item").stdout)
        self.assertIs(plan(titled.replace("or no\n", "or no\n\n- AI: no\n").replace("- Status: approved\n", "- Status: approved\n- AI: yes\n")), True)
        self.assertNotIn("check that it only talks about it", self.schedule("plan", "item").stdout)
        for shown in ('1. Cover with the title "AI: yes, but with judgment"', '- Cover with the title "AI: yes, but with judgment"',
                      '1. Two robots under a title\n     that says "Made with AI? Yes"'):
            described = text.replace("  1. Slide 1", f"  {shown}")
            self.assertIn("not as the label that is read", plan(described), shown)
            self.assertIs(plan(described.replace("- Status: approved\n", "- Status: approved\n- AI: no\n")), False, shown)
            self.assertIn("check that it only talks about it", self.schedule("plan", "item").stdout, shown)
        for lost in ("  1. AI: yes", "  1. One\n- AI label: yes", "  1. One\n     AI label: yes", "  1. One\n\n1. Made with AI: yes"):
            self.assertIn('there is also a "- AI: no"', plan(text.replace("- Alt text:\n  1. Slide 1", f"- AI: no\n- Alt text:\n{lost}")), lost)
        self.assertIs(plan(text.replace("# Item\n", "# Item\n\n- AI: no\n")), False)
        self.assertNotIn("about AI", self.schedule("plan", "item").stdout)
        # With --ai the piece goes out marked, so nothing is missing.
        self.assertIn(missing, plan(text))
        self.assertIs(json.loads(self.schedule("plan", "item", "--ai").stdout)["results"][0]["plan"]["ai_generated"], True)

        # A caption may talk about AI. A block closed with an indent, or a "## " line inside one, hides nothing.
        self.assertIn(missing, plan(text.replace("```\nHi\n```", "```\nHi\n- AI: what it can do\n```")))
        debate = text.replace("```\nHi\n```", "```\nHi\nAI: yes, with care\n```")
        self.assertIn("where nothing reads it", plan(debate))
        self.assertIs(plan(debate.replace("# Item\n", "# Item\n\n- AI: no\n")), False)
        for note in ("```\nnote\n  ```\n- AI: yes\n", "````\n```\n````\n- AI: yes\n"):
            self.assertIs(plan(text.replace("- Status: approved\n", f"- Status: approved\n{note}", 1)), True, note)
        self.assertIs(plan(text.rstrip("\n") + "\n\n```\n## Not a section\n```\n- AI: yes\n"), True)
        # A yes where nothing reads it blocks, unless the piece already has its label.
        for lost in ("\n## Publishing\n- AI: yes\n", "\n## Decisions\n- AI label: yes\n", "\n## Notes\n```\n- AI: yes\n```\n"):
            self.assertIn("where nothing reads it", plan(text.rstrip("\n") + "\n" + lost), lost)
            self.assertIs(plan(text.replace("# Item\n", "# Item\n\n- AI: yes\n").rstrip("\n") + "\n" + lost), True, lost)
        self.assertIn(missing, plan(text.rstrip("\n") + "\n\n## LinkedIn\n- AI: yes\n"))

        # In the words of the workspace, and still in the plugin's.
        (self.root / "video-assistant.json").write_text(json.dumps({"fields": {"AI": "IA", "yes": "sí"}}))
        for line, marked in (("- IA: sí", True), ("- IA: si", True), ("- IA: yes", True), ("- AI: yes", True), ("- AI: sí", True),
                             ("- IA: no", False), ("- AI: no", False), ("- IA: no. Si la voz es clonada, pasa a sí", False), ("- IA: quizá", None),
                             ("- AI: quizá", None), ("- Etiqueta de IA: sí", None), ("- IA sí", None), ("- Etiqueta de IA: sí con la voz clonada", None),
                             ("- Nota de IA: si la voz es clonada, cambia", None), ("- Título: La IA sí puede hacerlo", None),
                             ("- Título: La IA que te enseña a decir que sí", None), ("- La IA ayuda a escribir mucho más rápido, eso sí.", None)):
            got, out = label(line)
            self.assertIs(got, marked, line)
            if marked is None:
                self.assertIn('write "- IA: sí"', out)
        # A sentence that only talks about AI is no line, and beside a no it changes nothing.
        for line in ("- Nota de IA: si la voz es clonada, cambia", "- Título: La IA sí puede hacerlo", "- La IA ayuda a escribir mucho más rápido, eso sí."):
            self.assertIn('in this section: write "- IA: sí" or "- IA: no"', label(line)[1], line)
            self.assertIs(label(f"- IA: no\n{line}")[0], False, line)
        # A tool with its version, or a list of networks, may come between the name and the yes: it blocks, also beside a no.
        for line in ("- IA (Veo 3): sí", "- Voz hecha con IA (ElevenLabs v3): sí", "- Imágenes con IA (Nano Banana 2): sí",
                     "- IA en Instagram, TikTok y YouTube: sí", "| Voz hecha con IA (ElevenLabs v3) | sí |",
                     "- Voz con IA (ElevenLabs v3): si hace falta. IA: sí"):
            for beside, says in (("", 'not as the label that is read: write "- IA: sí"'), ("- IA: no\n", 'there is also a "- IA: no"')):
                got, out = label(beside + line)
                self.assertIsNone(got, beside + line)
                self.assertIn(says, out)
        self.assertEqual(self.buffer.created, [])

    def test_no_channel_goes_out_without_saying_whether_it_is_ai(self):
        record = self.piece("instagram", "tiktok", "youtube") / "piece.md"
        said = record.read_text()
        unsaid = said.replace("# Item\n\n- AI: no\n", "# Item\n")

        def blocked(text, *args):
            record.write_text(text)
            done = self.schedule(*args)
            found = json.loads(done.stdout).get("problems", [])
            self.assertEqual(done.returncode, 2 if found else 0, done.stderr)
            return {row["channel"]: row["problems"] for row in found}

        missing = ['no "- AI:" line in the header, before the first "## ", or in this section: write "- AI: yes" or "- AI: no"']
        for args in (("plan", "item"), ("run", "item", "--yes"), ("run", "item", "--now", "--yes")):
            self.assertEqual(blocked(unsaid, *args), dict.fromkeys(("instagram", "tiktok", "youtube"), missing), args)
        self.assertEqual((self.buffer.created, record.read_text()), ([], unsaid))
        # Said in the section of a channel, it is said for that channel.
        self.assertEqual(blocked(unsaid.replace("## TikTok\n\n", "## TikTok\n\n- AI: no\n"), "plan", "item"), dict.fromkeys(("instagram", "youtube"), missing))
        self.assertEqual(blocked(said, "plan", "item"), {})
        self.assertEqual(blocked(unsaid, "plan", "item", "--ai"), {})
        # Commented out, or where nothing reads it, it is not said.
        for lost in (said.replace("- AI: no\n", "<!--\n- AI: no\n-->\n"), said.replace("- AI: no\n\n## Progress\n", "## Progress\n\n- AI: no\n")):
            self.assertEqual(blocked(lost, "plan", "item"), dict.fromkeys(("instagram", "tiktok", "youtube"), missing), lost)
        self.assertIn("where nothing reads it", blocked(said.replace("- AI: no\n", "<!--\n- AI: yes\n-->\n"), "plan", "item")["tiktok"][0])

    def test_publishing_now_records_the_time_with_its_zone(self):
        self.env["TZ"] = "UTC"
        record = self.piece("instagram", slides=["01.jpg"]) / "piece.md"
        text = record.read_text()
        for when, header, zone in (("2030-01-02 12:00 (Asia/Tokyo)", "", "Asia/Tokyo"), ("2030-01-02 12:00", "- Time zone: Asia/Tokyo\n", "Asia/Tokyo"),
                                   ("2030-01-02 12:00", "", "UTC")):
            record.write_text(text.replace("2030-01-02 12:00 (UTC)", when).replace("- AI: no\n", f"- AI: no\n{header}"))
            done = self.schedule("run", "item", "--now", "--yes")
            self.assertEqual(done.returncode, 0, done.stderr)
            written = re.search(r"^- Schedule: (.*)$", record.read_text(), re.MULTILINE)[1]
            self.assertRegex(written, rf"^\d{{4}}-\d\d-\d\d \d\d:\d\d \({zone}\)$")
            self.assertIn(f"- Status: scheduled ({written[:16]}, {zone}).", record.read_text())

    def test_an_edit_keeps_the_alternative_texts(self):
        tags = [{"handle": "someone", "x": 0.5, "y": 0.5}]
        self.buffer.attached = [{"__typename": "ImageAsset", "id": "a1", "source": "https://media.example/1.jpg", "image": {"altText": "One", "userTags": tags}},
                                {"__typename": "ImageAsset", "id": None, "source": "https://media.example/2.jpg", "image": {"altText": "Two", "userTags": None}}]
        ids = iter(range(100))

        def edit(*args):
            post = f"p{next(ids)}"
            self.buffer.status[post] = "scheduled"
            return self.run_cli(BUFFER, "post", "edit", post, *args, "--yes")

        for change in (("--at", "2030-01-02 12:00", "--tz", "UTC"), ("--text", "New")):
            done = edit(*change)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(self.buffer.kept, [{"image": {"id": "a1", "metadata": {"altText": "One", "userTags": tags}}},
                                                {"image": {"url": "https://media.example/2.jpg", "metadata": {"altText": "Two"}}}])
        texts = self.root / "alt.txt"
        texts.write_text("Uno\nDos\n")
        self.assertEqual(edit("--alt-text-file", texts).returncode, 0)
        self.assertEqual([a["image"]["metadata"]["altText"] for a in self.buffer.kept], ["Uno", "Dos"])
        edits = len(self.buffer.edited)
        for args, message in ((("--alt-text", "One for both"), "1 alternative text(s) for 2 image(s)"), (("--alt-text",), "--alt-text needs a value"),
                              (("--alt-text", "a", "--alt-text-file", texts), "give one of them")):
            done = edit(*args)
            self.assertEqual(done.returncode, 2)
            self.assertIn(message, done.stderr)
        self.assertEqual(len(self.buffer.edited), edits)
        self.buffer.loses = ["Two"]
        done = edit("--text", "New")
        self.assertEqual(done.returncode, 1)
        self.assertIn("did not keep the alternative text of image(s) 2", done.stderr)

    def test_a_carousel_beside_a_video(self):
        folder = self.piece("instagram", slides=["01.jpg", "02.jpg"])
        plan = lambda: self.schedule("plan", "item")
        for name in ("draft.mp4", "item-archive.mp4"):
            self.video(folder, name)    # listened, and the piece needs no cover: only the doubt can stop it
            done = plan()
            self.assertEqual(done.returncode, 2)
            self.assertIn(f"without the name of the piece ({name})", done.stdout)
            (folder / "export" / name).unlink()
        self.video(folder, "item-tiktok.mp4")
        self.assertIn("2 in social/item/slides", json.loads(plan().stdout)["results"][0]["slides"])
        self.video(folder, "item-instagram.mp4")
        result = json.loads(plan().stdout)["results"][0]
        self.assertTrue(result["video"].endswith("item-instagram.mp4"))
        self.assertIn("also has a carousel", " ".join(result["warnings"]))

    def test_without_a_store_the_media_goes_to_buffer(self):
        """One request with the whole file and the same key; the posts attach it by its id."""
        del self.env["BLOB_READ_WRITE_TOKEN"]
        self.env["BUFFER_API_KEY"] = "own-key"
        self.piece(*CHANNELS)
        video, registry = self.root / "social/item/export/item.mp4", self.root / ".state/media.json"
        done = self.schedule("run", "item", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.buffer.uploads, [{
            "filename": "item.mp4", "organizationId": "o", "bytes": video.read_bytes(), "Authorization": "Bearer own-key",
            "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(video.stat().st_size)}])
        self.assertEqual([[(a.get("id"), a.get("url")) for a in p["assets"]] for p in self.buffer.created], [[("asset1", None)]] * 3)
        self.assertNotIn("own-key", done.stdout + done.stderr + registry.read_text())
        self.assertFalse((self.root / "uploads.log").exists())

        # Editing a post keeps its media by id, or by its address when Buffer gives no id.
        self.buffer.attached = [{"__typename": "VideoAsset", "id": "asset1", "source": "https://media.example/file"},
                                {"__typename": "ImageAsset", "id": None, "source": "https://media.example/old.jpg"}]
        self.buffer.status = {"new1": "scheduled"}
        self.assertEqual(self.run_cli(BUFFER, "post", "edit", "new1", "--text", "New", "--yes").returncode, 0)
        self.assertEqual(self.buffer.kept, [{"video": {"id": "asset1", "metadata": {}}}, {"image": {"url": "https://media.example/old.jpg"}}])

        # Buffer deletes by itself what no post uses: after 6 days it is uploaded again, and "del" only forgets it.
        put = lambda: json.loads(self.run_cli(BUFFER, "media", "put", video).stdout)["url"]
        blobs = json.loads(registry.read_text())["blobs"]
        self.assertEqual((put(), len(self.buffer.uploads)), ("buffer:asset1", 1))
        registry.write_text(json.dumps({"blobs": [{**b, "postIds": [], "uploadedAt": "2026-01-01T00:00:00Z"} for b in blobs]}))
        self.assertEqual(put(), "buffer:asset2")
        self.assertEqual(self.run_cli(BUFFER, "media", "del", "buffer:asset2", "--yes").returncode, 0)
        self.assertEqual([b["url"] for b in json.loads(registry.read_text())["blobs"]], ["buffer:asset1"])
        self.assertFalse((self.root / "uploads.log").exists())

    def test_an_upload_buffer_does_not_take(self):
        self.env.update(BUFFER_MEDIA="buffer", BUFFER_API_KEY="own-key")
        (self.root / "a.jpg").write_bytes(b"image")
        for status, answer, code, message in (
                (401, {"error": "unauthorized"}, 3, "rejected the upload"),
                (403, {"error": "insufficient_scope", "requiredScopes": ["assets:write"]}, 3, "lacks the assets:write permission"),
                (413, {"error": "own-key is over the limit"}, 1, r"\[BUFFER_API_KEY\] is over the limit"), (415, {}, 1, "did not take a.jpg"),
                (429, {}, 4, "wait 42 s"), (201, {"id": "x", "status": "processing"}, 1, "does not confirm"),
                (201, {"id": "x", "status": "ready", "size": 2}, 1, "does not confirm")):
            with self.subTest(status=status, answer=answer):
                self.buffer.upload_answer = (status, answer)
                done = self.run_cli(BUFFER, "media", "put", "a.jpg")
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertRegex(done.stderr, message)
                self.assertNotIn("own-key", done.stdout + done.stderr)
        self.buffer.upload_answer = None
        # What does not fit in one request stops in the plan, before anything leaves the machine.
        for name, size, message in (("big.mp4", 100 * 2**20 + 1, "takes up to 100 MB"), ("big.jpg", 40 * 2**20 + 1, "takes up to 40 MB"),
                                    ("a.mkv", 5, "does not take that format"), ("empty.jpg", 0, "is empty")):
            with self.subTest(name=name):
                with open(self.root / name, "wb") as file:
                    file.truncate(size)
                plan = self.run_cli(BUFFER, "post", "create", "--channel", "instagram", "--file", name, "--text", "Hi", "--yes")
                self.assertEqual(plan.returncode, 2)
                self.assertIn(message, plan.stdout)
                self.assertEqual(self.run_cli(BUFFER, "media", "put", name).returncode, 2)
        self.assertEqual((self.buffer.uploads, self.buffer.created), ([], []))
        self.assertFalse((self.root / ".state/media.json").exists())

    def test_times_that_do_not_exist(self):
        probe = f"import {{ wallToUtc }} from {json.dumps(BUFFER.as_uri())}; " + """
          console.log(JSON.stringify(JSON.parse(process.argv[1]).map(args => {
            try { return wallToUtc(...args).toISOString().slice(0, 16); } catch (e) { return e.message; } })));"""
        cases = [
            (["2027-03-14 02:30", "America/New_York"], "does not exist in America/New_York"),
            (["2027-03-28 02:30", "Europe/Madrid"], "does not exist in Europe/Madrid"),
            (["2027-10-31 02:30", "Europe/Madrid"], "happens twice in Europe/Madrid: the clock goes back that day. "
                                                    "Give it in UTC: 2027-10-31 00:30 or 2027-10-31 01:30"),
            (["2027-02-30 10:00", "Europe/Madrid"], "not a real date"),
            (["2027-02-30T10:00Z", "Europe/Madrid"], "not a real date"),
            (["2027-13-05 10:00", "Europe/Madrid"], "not a real date"),
            (["2027-01-10 25:70", "Europe/Madrid"], "not a real time"),
            (["2027-03-14 02:30", "America/Santo_Domingo"], "2027-03-14T06:30"),
            (["2027-03-28 01:59", "Europe/Madrid"], "2027-03-28T00:59"),
            (["2027-03-28 03:00", "Europe/Madrid"], "2027-03-28T01:00"),
            (["2027-10-31 03:00", "Europe/Madrid"], "2027-10-31T02:00"),
            (["2028-02-29 19:00", "Asia/Kolkata"], "2028-02-29T13:30"),
            # Havana moves its clock at midnight, where a range of days starts
            (["2027-03-14 00:00", "America/Havana", False], "2027-03-14T05:00"),
        ]
        done = subprocess.run(["node", "--input-type=module", "-e", probe, json.dumps([args for args, _ in cases])],
                              cwd=self.root, env=self.env, capture_output=True, text=True, check=True)
        for (args, expected), answer in zip(cases, json.loads(done.stdout)):
            self.assertIn(expected, answer, args)
        # A piece says it before anything is scheduled on any channel.
        folder = self.piece("instagram", "tiktok")
        record = folder / "piece.md"
        head, tiktok = record.read_text().split("## TikTok")
        record.write_text(head + "## TikTok" + tiktok.replace("2030-01-02 12:00 (UTC)", "2030-02-30 12:00 (UTC)"))
        done = self.schedule("run", "item", "--yes")
        self.assertEqual((done.returncode, self.buffer.created), (2, []))
        self.assertIn("not a real date", done.stdout)

    def test_the_record_names_the_video_and_the_cover(self):
        folder = self.piece("instagram", "tiktok")
        (folder / "art").mkdir()
        self.export(folder / "art/final cut.mp4", "red")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", folder / "art/final cut.mp4", "-frames:v", "1", folder / "art/front.png"], check=True)
        (folder / "edit/compressed-audio.json").write_text(json.dumps({"exports": {
            name: {"listened": "2030-01-01", "sha1": hashlib.sha1((folder / name).read_bytes()).hexdigest()}
            for name in ("export/item.mp4", "art/final cut.mp4")}}))
        record = folder / "piece.md"
        head, tiktok = record.read_text().split("## TikTok")

        def plan(instagram="", other="", *args):
            record.write_text(head.replace("- Title", f"{instagram}\n- Title") + "## TikTok" + tiktok.replace("- Title", f"{other}\n- Title"))
            done = self.schedule("plan", "item", *args)
            return done, {r["channel"]: r for r in json.loads(done.stdout).get("results", [])}

        # Each channel takes its own lines, before the names it would look for.
        done, found = plan("- Cover: `art/front.png` · source in `cover-src/`", "- File: `art/final cut.mp4`, 6 s")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(found["instagram"]["cover"], "social/item/art/front.png")
        self.assertEqual((found["tiktok"]["video"], found["tiktok"]["cover"]), ("social/item/art/final cut.mp4", None))
        # Another cover makes the copy again, also when its image is older than the copy.
        frame = folder / "edit/tests/buffer-instagram-frame0.jpg"
        first = frame.read_bytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=90x160", "-frames:v", "1", folder / "art/old.png"], check=True)
        os.utime(folder / "art/old.png", (0, 0))
        plan("- Cover: `art/old.png`")
        self.assertNotEqual(frame.read_bytes(), first)
        self.assertEqual(self.schedule("cover", "item", "--channel", "instagram").returncode, 0)
        # Without backticks the whole line is the path, and an empty line counts as none.
        done, found = plan("- File:\n- Cover:", "- File: art/final cut.mp4")
        self.assertEqual([found[c]["video"] for c in ("instagram", "tiktok")], ["social/item/export/item.mp4", "social/item/art/final cut.mp4"])
        # The file it names is the one to publish or none: it never falls back to another.
        for line, message in (("- File: `art/gone.mp4`", "no file there"), ("- File: `art/front.png`", "is not a video"),
                              ("- Cover: `art/gone.png`", "no file there"), ("- Cover: `art/final cut.mp4`", "is not an image"),
                              ("- File: `export/item-instagram-buffer.mp4`", "already has a cover")):
            with self.subTest(line=line):
                done, _ = plan(line)
                self.assertEqual(done.returncode, 2)
                self.assertIn(message, done.stdout)
        self.assertEqual(self.schedule("cover", "item", "--channel", "instagram").returncode, 2)
        # Beside a carousel, the named video is the one approved.
        (folder / "slides/01.jpg").write_text("slide")
        done, found = plan("- File: `art/final cut.mp4`", "", "--channels", "instagram")
        self.assertEqual(found["instagram"]["video"], "social/item/art/final cut.mp4", done.stdout)
        # The label is the workspace's.
        (self.root / "video-assistant.json").write_text(json.dumps({"fields": {"File": "Deliverable"}}))
        done, found = plan("", "- Deliverable: `art/final cut.mp4`", "--channels", "tiktok")
        self.assertEqual(found["tiktok"]["video"], "social/item/art/final cut.mp4", done.stdout)

    def test_slides_named_slide_nn(self):
        self.piece("instagram", slides=["slide-01.png", "02.jpg", "slide-03.png"])
        done = self.schedule("run", "item", "--yes")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        sent = [re.sub(r"buffer-(?:slide-)?(\d+)-.*", r"\1", asset["url"].split("/")[-1]) for asset in self.buffer.created[0]["assets"]]
        self.assertEqual(sent, ["01", "02", "03"])
        for slides, message in ((["slide-01.png", "slide-03.png"], "goes up to 03 and has no 02"),
                                (["01.png", "slide-01.png"], "slide 01 is repeated in slides/ (01.png, slide-01.png)")):
            self.piece("instagram", slides=slides)
            done = self.schedule("run", "item", "--yes")
            self.assertEqual(done.returncode, 2)
            self.assertIn(message, done.stdout)
        self.assertEqual(len(self.buffer.created), 1)

    def test_an_acceptance_by_measurements_needs_a_measure(self):
        folder = self.piece("instagram")
        state = folder / "edit/compressed-audio.json"
        test = {**json.loads(state.read_text()), "listened": None}
        for measures in ({}, {"words": None, "files": []}):
            state.write_text(json.dumps({**test, "measured": {"date": "2026-01-02", "measures": measures}}))
            done = self.schedule("run", "item", "--yes")
            self.assertEqual((done.returncode, self.buffer.created), (2, []), measures)
            self.assertIn("without a single measure", done.stdout)
        # The user's own listening is enough by itself.
        state.write_text(json.dumps({**test, "listened": "2026-01-02", "measured": {"date": "2026-01-02", "measures": {}}}))
        self.assertEqual(self.schedule("plan", "item").returncode, 0)

    def test_a_story_does_not_take_slides(self):
        folder = self.piece("instagram", slides=["01.png", "02.png"])
        for kind in ("story", "Story"):
            done = self.schedule("run", "item", "--type", kind, "--yes")
            self.assertEqual((done.returncode, self.buffer.created), (2, []))
            self.assertIn("a Story takes a video, not slides", done.stdout)
        self.assertEqual(list((folder / "export").iterdir()), [])

    def test_a_time_zone_is_read_whole_or_blocks(self):
        self.env["BUFFER_TIMEZONE"] = "Europe/Madrid"
        for zone, problem in (("(UTC-4)", "UTC-4"), ("UTC-4", "UTC-4"), ("(RD)", "RD"), ("(AST)", "AST"), ("h", "h"),
                              ("(Europe/London) or later", "(Europe/London) or later")):
            with self.subTest(zone=zone):
                self.piece("instagram", slides=["01.jpg"], when=f"2030-01-02 12:00 {zone}")
                done = self.schedule("run", "item", "--yes")
                self.assertEqual((done.returncode, self.buffer.created), (2, []))
                self.assertIn(f"unknown time zone: {problem}", done.stdout)
        for zone, utc in (("", "11:00"), ("(UTC)", "12:00"), ("UTC", "12:00"), ("(Asia/Kolkata)", "06:30"), ("(Etc/GMT+4)", "16:00"),
                          ("America/Argentina/Buenos_Aires", "15:00")):
            with self.subTest(zone=zone):
                self.buffer.created.clear()
                self.piece("instagram", slides=["01.jpg"], when=f"2030-01-02 12:00 {zone}")
                done = self.schedule("run", "item", "--yes")
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertIn(f"2030-01-02T{utc}", self.buffer.created[0]["dueAt"])
        # A zone from the configuration follows the same rule.
        self.env["BUFFER_TIMEZONE"] = "AST"
        self.piece("instagram", slides=["01.jpg"], when="2030-01-02 12:00")
        self.assertIn("unknown time zone: AST", self.schedule("plan", "item").stdout)
        # What is already scheduled is still followed, in the piece's zone.
        del self.env["BUFFER_TIMEZONE"]
        folder = self.piece("instagram", slides=["01.jpg"], when="2030-01-02 12:00 (RD)")
        record = (folder / "piece.md").read_text().replace("# Item\n", "# Item\n\n- Time zone: Asia/Kolkata\n")
        (folder / "piece.md").write_text(record.replace("- Status: approved", "- Status: scheduled\n- Buffer: old"))
        self.buffer.status = {"old": "scheduled"}
        done = self.schedule("sync", "item")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)[0]["time"], "2026-01-02 17:30")

    def plan(self, *args):
        """The plan of the test's piece: (exit code, what it says of each channel, joined)."""
        done = self.schedule("plan", "item", *args)
        out = json.loads(done.stdout)
        said = {r["channel"]: " ".join(r["warnings"]) for r in out.get("results", [])}
        said.update({r["channel"]: " ".join(r["problems"]) for r in out.get("problems", [])})
        said.update({r["channel"]: "skipped: " + r["reason"] for r in out["skipped"]})
        return done.returncode, said

    def test_only_a_whole_approval_schedules(self):
        record = self.piece("instagram") / "piece.md"
        text = record.read_text()
        for status, passes in (("approved", True), ("Approved.", True), ("approved (2026-12-23)", True), ("approved 2026-12-23.", True),
                               ("approved only the text", False), ("approved, pending: caption", False),
                               ("approved without cover", False), ("approvedish", False), ("draft", False)):
            record.write_text(text.replace("Status: approved", f"Status: {status}"))
            code, said = self.plan()
            self.assertEqual(code, 0 if passes else 2, status)
            self.assertEqual("skipped" in said["instagram"], not passes, status)
        # The workspace's own word, with its own label.
        (self.root / "video-assistant.json").write_text(json.dumps({"fields": {"approved": "aprobado"}}))
        for status, code in (("aprobado (2026-12-23)", 0), ("aprobado solo el texto", 2), ("aprobadox", 2)):
            record.write_text(text.replace("Status: approved", f"Status: {status}"))
            self.assertEqual(self.plan()[0], code, status)

    def test_the_video_of_another_network_is_not_taken(self):
        folder = self.piece("instagram", "tiktok")
        video = folder / "export/item.mp4"

        def named(*names):
            for old in (folder / "export").glob("*.mp4"):
                old.rename(video)
            for name in names[1:]:
                (folder / "export" / name).write_bytes(video.read_bytes())
            video.rename(folder / "export" / names[0])
            return self.plan()

        # The only video, with a name of its own, still goes to every channel.
        self.assertEqual(named("final-cut.mp4")[0], 0)
        for name in ("item-instagram.mp4", "item-ig-v2.mp4", "Instagram.mp4"):
            code, said = named(name)
            self.assertEqual((code, list(said)), (2, ["tiktok"]), name)
            self.assertIn("another network", said["tiktok"])
        self.assertEqual(set(named("item-linkedin.mp4")[1]), {"instagram", "tiktok"})
        # The archive copy only when there is no other video, and never another network's.
        code, said = named("item-archive.mp4")
        self.assertEqual(code, 0)
        self.assertIn("archive copy", said["tiktok"])
        self.assertIn("another network", named("item-instagram-archive.mp4")[1]["tiktok"])
        for old in list((folder / "export").glob("*.mp4"))[1:]:
            old.unlink()
        self.assertIn("several videos", named("one.mp4", "two.mp4", "item-archive.mp4")[1]["tiktok"])

    def test_a_channel_goes_without_cover_or_caption_by_itself(self):
        record = self.piece("instagram", "tiktok") / "piece.md"
        whole = record.read_text()
        bare = whole.replace("- [-] 13 Cover: none\n", "")
        first = "## Instagram\n"

        def tiktok(text, *lines, caption=True):
            head, tail = text.split("## TikTok\n\n")
            if not caption:
                tail = tail.split("Caption:")[0]
            return head + "## TikTok\n\n" + "".join(f"{line}\n" for line in lines) + tail

        # The whole piece without a cover, as the progress says; then neither channel, and only one.
        self.assertEqual(self.plan()[0], 0)
        record.write_text(bare)
        self.assertEqual(set(self.plan()[1]), {"instagram", "tiktok"})
        record.write_text(tiktok(bare, "- Cover: none"))
        code, said = self.plan()
        self.assertEqual((code, list(said)), (2, ["instagram"]))
        self.assertIn("missing cover-instagram", said["instagram"])

        # A progress line that names a channel excuses nobody: the channel says it in its section.
        for step in ("- [-] 14 Caption: TikTok only", "- [-] 14 Caption: none"):
            text = whole.replace(f"\n{first}", f"{step}\n\n{first}")
            head, tail = text.split(first)
            record.write_text(head + first + tail.split("Caption:")[0] + "\n## TikTok" + tail.split("## TikTok")[1])
            code, said = self.plan()
            self.assertEqual(code, 2 if "TikTok" in step else 0, step)
            self.assertIn("missing caption" if "TikTok" in step else "without text", said["instagram"])
        record.write_text(tiktok(whole, "- Caption: none", caption=False))
        code, said = self.plan()
        self.assertEqual(code, 0)
        self.assertIn("without text", said["tiktok"])
        self.assertNotIn("without text", said["instagram"])
        record.write_text(tiktok(whole, "- Caption: none"))
        self.assertIn("leave only one", self.plan()[1]["tiktok"])

    def test_the_slides_are_the_ones_the_record_says(self):
        nine = [f"{n:02}.jpg" for n in range(1, 10)]
        for slides, line, code, word in ((nine, "- Slides: 9, all on cream", 0, ""), (nine[:8], "- Slides: 9, all on cream", 2, "says 9 slides"),
                                         (nine, "- Slides: 8", 2, "has 9"), (nine[:8], "", 0, "does not say how many")):
            record = self.piece("instagram", slides=slides) / "piece.md"
            record.write_text(record.read_text().replace("## Progress", f"## Graphics\n\n{line}\n\n## Progress"))
            found, said = self.plan()
            self.assertEqual(found, code, line)
            self.assertIn(word, said["instagram"])

    def test_a_broken_installation_does_not_skip_the_audio_test(self):
        folder = self.piece("instagram")
        skills = self.root / "skills"
        for name in ("buffer-api", "schedule-social-piece"):
            shutil.copytree(SKILLS / name, skills / name)
        state = folder / "edit/compressed-audio.json"
        heard = state.read_text()

        def plan():
            done = self.run_cli(skills / "schedule-social-piece/scripts/schedule.mjs", "plan", "item")
            return done.returncode, done.stdout

        # Only the publishing skills: what the record says counts, and without it the plan warns.
        self.assertEqual(plan()[0], 0)
        state.write_text(heard.replace('"2030-01-01"', "null"))
        self.assertEqual(plan()[0], 2)
        state.unlink()
        code, said = plan()
        self.assertEqual(code, 0)
        self.assertIn("no compressed-audio test available", said)
        # The skill of the test without the test.
        (skills / "edit-short-video/scripts").mkdir(parents=True)
        code, said = plan()
        self.assertEqual(code, 2)
        self.assertIn("install the skill again", said)

    def test_the_review_says_where_each_channel_is(self):
        """What a calendar counts as pending is looked for in Buffer first."""
        social = self.root / "social"
        day = lambda n: (datetime.now(timezone.utc) + timedelta(days=n)).strftime("%Y-%m-%d")

        def record(folder, body):
            (social / folder).mkdir(parents=True, exist_ok=True)
            (social / folder / "piece.md").write_text(f"# {folder}\n\n- Time zone: UTC\n\n{body}")

        def channel(status, *lines, caption="", heading="Instagram"):
            text = f"## {heading}\n\n- Status: {status}\n" + "".join(f"{line}\n" for line in lines)
            return text + (f"\nCaption:\n\n```\n{caption}\n```\n" if caption else "") + "\n"

        def post(name, status, when, text, **more):
            return {"id": name, "status": status, "channelService": "instagram", "schedulingType": "automatic", "text": text,
                    "dueAt": f"{when}T12:00:00Z", "sentAt": None, "externalLink": None, "assets": [], **more}

        def review(*args):
            done = self.schedule("review", *args)
            return done.returncode, {(r["piece"][11:], r.get("channel")): r for r in json.loads(done.stdout)}, done.stderr

        # Everything where its record says: one waiting in Buffer and one published with its results.
        record("2026-01-01-waiting", channel(f"scheduled ({day(3)} 12:00, UTC).", "- Buffer: w1", caption="Waiting"))
        record("2026-01-02-learned", channel(f"published ({day(-9)}).", "- Metrics (day 8): 900 views, 12 saves", "- Decision: repeat the format"))
        self.buffer.posts = [post("w1", "scheduled", day(3), "Waiting")]
        code, rows, said = review()
        self.assertEqual((code, {k[0]: r["state"] for k, r in rows.items()}), (0, {"waiting": "scheduled"}))

        # Published through Buffer, or by hand from the app, and records that do not say so.
        long = "The same words start the caption here and there, " * 3
        record("2026-01-03-sent", channel(f"scheduled ({day(-5)} 12:00, UTC).", "- Buffer: s1", caption="Sent"))
        record("2026-01-04-by-hand", channel("approved", caption=long + "and the record ends its own way"))
        record("2026-01-05-linked", channel("draft", "- Link: https://example.com/linked/"))
        # Its time passed and nothing shows it; it failed; it is nowhere; Buffer no longer has it.
        record("2026-01-06-late", channel("approved", f"- Schedule: {day(-2)} 10:00", caption="Late"))
        record("2026-01-07-failed", channel("scheduled", "- Buffer: f1", caption="Failed"))
        record("2026-01-08-idea", channel("draft", caption="Idea") + channel("approved", heading="LinkedIn"))
        record("2026-01-09-gone", channel("scheduled", f"- Schedule: {day(4)} 10:00", "- Buffer: gone", caption="Gone"))
        # Published a week ago without its results, only yesterday, and long ago.
        record("2026-01-10-unlearned", channel(f"published ({day(-8)}).", "- Metrics: pending"))
        record("2026-01-11-recent", channel(f"published ({day(-1)})."))
        record("2026-01-12-old", channel(f"published ({day(-90)})."))
        (social / "2026-01-13-loose").mkdir()
        self.buffer.missing = ["gone"]
        self.buffer.posts += [post("s1", "sent", day(-5), "Sent", externalLink="https://example.com/s1"),
                              post("x9", "sent", day(-4), long + "and the app another", externalLink="https://example.com/x9"),
                              # The caption of the idea, from before the piece existed: it is another post.
                              post("x0", "sent", "2025-06-01", "Idea", externalLink="https://example.com/x0"),
                              post("f1", "error", day(-1), "Failed", error={"message": "daily limit"})]
        code, rows, said = review()
        self.assertEqual(code, 1)
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {
            ("waiting", "instagram"): "scheduled", ("sent", "instagram"): "published", ("by-hand", "instagram"): "published",
            ("linked", "instagram"): "published", ("late", "instagram"): "past its time", ("failed", "instagram"): "error",
            ("idea", "instagram"): "not in Buffer", ("idea", "linkedin"): "not in Buffer", ("gone", "instagram"): "not in Buffer",
            ("unlearned", "instagram"): "results due", ("loose", None): "no record"})
        self.assertEqual(rows["by-hand", "instagram"]["link"], "https://example.com/x9")
        self.assertIn('"- Metrics:" and "- Decision:"', rows["unlearned", "instagram"]["note"])
        self.assertIn("published: 3", said)
        # It only reads, also for one piece, and says nothing when Buffer does not answer.
        self.assertEqual({k[0] for k in review("2026-01-03-sent")[1]}, {"sent"})
        self.assertFalse(any("mutation" in q for q in self.buffer.sent))
        self.buffer.refused_queues = 1
        refused = self.schedule("review")
        self.assertEqual((refused.returncode, refused.stdout), (4, ""))

    def test_nothing_is_scheduled_without_the_queue(self):
        folder = self.piece(*CHANNELS)
        self.buffer.refused_queues = len(CHANNELS)    # the ones asked before scheduling; the next would answer
        done = self.schedule("run", "item", "--yes")
        self.assertEqual((done.returncode, self.buffer.created), (4, []))
        self.assertIn("did not give the instagram queue", done.stderr)
        self.assertFalse((self.root / "uploads.log").exists())
        # A limit halfway keeps the first channel, recorded, and a second run goes on with the others.
        self.buffer.refused_queues, self.buffer.creates_until_limit = 0, 1
        done = self.schedule("run", "item", "--yes")
        self.assertEqual((done.returncode, len(self.buffer.created)), (4, 1))
        self.assertIn("already scheduled and recorded", done.stderr)
        self.buffer.creates_until_limit = None
        done = self.schedule("run", "item", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([p["channel"] for p in self.buffer.created], list(CHANNELS))
        self.assertEqual((folder / "piece.md").read_text().count("- Status: scheduled"), 3)


    def finished(self, folder, *channels, hours=72, files=(), header="", **config):
        """A piece of a repository that went out those hours ago, with the files of its work, its tests and its cover."""
        when = datetime.now(timezone.utc) - timedelta(hours=hours)
        social = self.root / "social" / folder
        body = f"# {folder}\n\n- Time zone: UTC\n{header}\n## Cover\n\n- File: `cover-instagram.png`\n"
        for name, heading in zip(CHANNELS, ("Instagram", "TikTok", "YouTube")):
            if name in channels:
                body += f"\n## {heading}\n\n- Status: scheduled ({when:%Y-%m-%d %H:%M}, UTC).\n- Buffer: {folder}-{name}\n"
                self.buffer.posts.append({"id": f"{folder}-{name}", "status": "sent", "channelService": name, "schedulingType": "automatic",
                                          "text": "Hi", "dueAt": f"{when:%Y-%m-%dT%H:%M:%SZ}", "sentAt": f"{when:%Y-%m-%dT%H:%M:%SZ}",
                                          "externalLink": "https://example.com/p", "assets": []})
        for name in ("script.md", "cover-instagram.png", "source/recording/take.mp4", "source/broll/map.png", "edit/proposal.md",
                     "edit/tests/frame.png", "edit/candidates/hit.wav", "edit/candidates/hit.license.json", "edit/analysis/sheet.jpg",
                     "edit/analysis/words.json", "edit/project/index.html", "edit/project/renders/v1.mp4", "slides/tests/a-b.png", "export/final.mp4",
                     "export/final-instagram-buffer.mp4", *files):
            (social / name).parent.mkdir(parents=True, exist_ok=True)
            (social / name).write_text(name)
            os.utime(social / name, (when.timestamp(),) * 2)
        (social / "piece.md").write_text(body)
        config = {"materialAfterHours": 48, **config}
        (self.root / "video-assistant.json").write_text(json.dumps(
            {"flow": {"schedule": True}, "paths": {"workMedia": "media-work"}, "cleanup": {k: v for k, v in config.items() if v is not None}}))
        return social

    def committed(self):
        """What a repository keeps of its pieces: their text."""
        (self.root / ".gitignore").write_text("*.mp4\n*.png\n*.jpg\n*.wav\nsource/\nexport/\ntests/\ncandidates/\nproject/\n.state/\nbin/\n")
        for order in (["init", "-q", "-b", "main"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "x"]):
            subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *order], cwd=self.root, env=self.env, check=True, capture_output=True)

    def cleanup(self, *args):
        done = self.schedule("cleanup", *args)
        self.assertEqual(done.returncode, 0, done.stderr)
        rows = json.loads(done.stdout)
        self.aside = [r for r in rows if "piece" not in r]  # what it did not look at or did not touch
        return {r["piece"]: r for r in rows if "piece" in r}, done.stderr

    def left(self, folder):
        return {str(f.relative_to(folder)) for f in folder.rglob("*") if not f.is_dir()}

    def test_a_finished_piece_keeps_its_text_and_its_cover(self):
        folder = "2026-01-01-done"
        piece = self.finished(folder, *CHANNELS)
        self.committed()
        scratch = self.root / "media-work" / folder
        for name in ("source/take-2.mp4", "scenes/room.exr", "serve.py"):
            (scratch / name).parent.mkdir(parents=True, exist_ok=True)
            (scratch / name).write_text(name)
            os.utime(scratch / name, (0, 0))
        os.symlink(scratch / "source", piece / "source/linked")
        os.utime(piece / "source/linked", (0, 0), follow_symlinks=False)
        # Another checkout of the repository, where the piece was made.
        other = self.root.parent / f"{self.root.name}-other"
        self.addCleanup(shutil.rmtree, other, True)
        subprocess.run(["git", "worktree", "add", "-q", other], cwd=self.root, check=True, capture_output=True)
        for name in ("edit/tests/old.png", "export/old.mp4"):
            (other / "social" / folder / name).parent.mkdir(parents=True, exist_ok=True)
            (other / "social" / folder / name).write_text(name)
            os.utime(other / "social" / folder / name, (0, 0))

        before = self.left(self.root)
        rows, said = self.cleanup()
        self.assertEqual((rows[folder]["state"], rows[folder]["tests"]["files"], rows[folder]["material"]["files"]), ("to clean", 7, 9))
        self.assertIn("nothing was deleted", said)
        self.assertEqual(self.left(self.root), before)
        self.assertEqual(self.cleanup("--yes", "--check")[0], rows)
        self.assertEqual(self.left(self.root), before)

        self.assertEqual(self.cleanup("--yes")[0][folder]["state"], "cleaned")
        text = {"piece.md", "script.md", "edit/proposal.md", "edit/analysis/words.json", "edit/candidates/hit.license.json"}
        self.assertEqual(self.left(piece), text | {"cover-instagram.png"})
        self.assertEqual(self.left(other / "social" / folder), text - {"edit/candidates/hit.license.json"})
        self.assertEqual(self.left(scratch), {"cover-instagram.png"})
        self.assertEqual(self.cleanup("--yes")[0], {})
        self.assertEqual([(r["state"], r["pieces"]) for r in self.aside], [("nothing left", [folder])])

    def test_what_is_not_out_everywhere_is_not_cleaned(self):
        waiting = self.finished("2026-01-01-waiting", "instagram", "tiktok")
        self.buffer.posts[1].update(status="scheduled", sentAt=None, externalLink=None)
        recent = self.finished("2026-01-02-recent", "instagram", hours=5)
        kept = self.finished("2026-01-03-kept", "instagram", header="- Keep: yes\n")
        by_hand = self.finished("2026-01-04-by-hand", "instagram")
        (by_hand / "piece.md").write_text("## Instagram\n\n- Status: published (2026-01-04).\n- Link: https://example.com/p\n")
        network = self.finished("2026-01-05-network", "instagram")
        (network / "piece.md").write_text((network / "piece.md").read_text() + "\n## LinkedIn\n\n- Status: approved\n")
        phone = self.finished("2026-01-06-phone", "instagram")
        self.buffer.posts[-1].update(schedulingType="notification", externalLink=None)
        self.committed()
        whole = {f: self.left(f) for f in (waiting, recent, kept, by_hand, network, phone)}

        rows, _ = self.cleanup("--yes")
        self.assertEqual({k[11:]: r["state"] for k, r in rows.items()}, {
            "waiting": "waiting", "recent": "cleaned", "kept": "kept", "by-hand": "waiting", "network": "waiting", "phone": "waiting"})
        for folder in (waiting, kept, by_hand, network, phone):
            self.assertEqual(self.left(folder), whole[folder], folder)
        self.assertIn("Buffer does not show it", rows["2026-01-04-by-hand"]["note"])
        # Out for 5 hours: the tests go, the recordings and the final video wait.
        self.assertIn("from ", rows["2026-01-02-recent"]["material"]["waits"])
        self.assertTrue({"source/recording/take.mp4", "edit/project/index.html", "export/final.mp4"} <= self.left(recent))
        self.assertFalse({"edit/tests/frame.png", "slides/tests/a-b.png", "edit/analysis/sheet.jpg", "export/final-instagram-buffer.mp4"} & self.left(recent))

        # Seen by the user in the account, for that piece alone.
        self.cleanup("2026-01-04-by-hand", "--by-record", "--yes")
        self.assertNotIn("source/recording/take.mp4", self.left(by_hand))

    def test_files_in_use_and_doubts_stop_the_cleanup(self):
        used = self.finished("2026-01-01-used", "instagram", files=("source/broll/site.png", "source/broll/next.png", "source/broll/linked.png"))
        whole = self.finished("2026-01-02-whole", "instagram")
        touched = self.finished("2026-01-03-touched", "instagram")
        os.utime(touched / "source/recording/take.mp4")
        bare = self.finished("2026-01-04-bare", "instagram")
        (bare / "cover-instagram.png").unlink()
        (self.root / "site").mkdir()
        (self.root / "site/page.html").write_text('<img src="../social/2026-01-01-used/source/broll/site.png">')
        (self.root / "site/build.py").write_text('SRC = "../social/2026-01-02-whole"')
        (self.root / "site/notes.md").write_text("See social/2026-01-03-touched.")
        following = self.root / "social/2026-01-05-next"
        following.mkdir()
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n- Source: ../2026-01-01-used/source/broll/next.png\n")
        os.symlink(used / "source/broll/linked.png", following / "photo.png")
        self.committed()

        rows, _ = self.cleanup("--yes")
        self.assertEqual({f for f in self.left(used) if f.startswith("source")}, {f"source/broll/{n}.png" for n in ("site", "next", "linked")})
        self.assertEqual(sum(rows["2026-01-01-used"]["in_use"].values()), 3)
        self.assertEqual(rows["2026-01-01-used"]["waits_for"], ["2026-01-05-next"])
        # With only those files left, the piece still waits for the other one.
        rows, _ = self.cleanup("--yes")
        self.assertEqual((rows["2026-01-01-used"]["state"], rows["2026-01-01-used"]["waits_for"]), ("waiting", ["2026-01-05-next"]))
        self.assertNotIn("2026-01-01-used", [p for r in self.aside for p in r.get("pieces", [])])
        self.assertIn("edit/tests/frame.png", self.left(whole))
        self.assertIn("somebody may be using them", rows["2026-01-03-touched"]["material"]["waits"])
        self.assertIn("no cover was found", rows["2026-01-04-bare"]["material"]["waits"])
        for folder in (whole, touched, bare):
            self.assertIn("source/recording/take.mp4", self.left(folder))

    def worktree(self):
        """Another checkout of the repository, with nothing of its own yet."""
        other = self.root.parent / f"{self.root.name}-other"
        self.addCleanup(shutil.rmtree, other, True)
        subprocess.run(["git", "worktree", "add", "-q", other], cwd=self.root, check=True, capture_output=True)
        return other.resolve()

    def test_the_records_of_every_checkout_count(self):
        self.finished("2026-01-01-elsewhere", "instagram")
        self.finished("2026-01-02-kept", "instagram")
        self.finished("2026-01-03-pending", "instagram")
        self.finished("2026-01-04-done-there", "instagram")
        moved = [self.root / "social" / name for name in ("2026-01-01-elsewhere", "2026-01-04-done-there")]
        self.committed()
        other = self.worktree()
        # One is only there; the others say something there that this checkout does not know yet.
        shutil.copytree(moved[0], other / "social" / moved[0].name, dirs_exist_ok=True)
        shutil.rmtree(moved[0])
        kept, pending, done = (other / "social" / name / "piece.md" for name in ("2026-01-02-kept", "2026-01-03-pending", "2026-01-04-done-there"))
        kept.write_text(kept.read_text().replace("- Time zone: UTC", "- Time zone: UTC\n- Keep: yes"))
        pending.write_text(pending.read_text() + "\n## TikTok\n\n- Status: approved\n")
        here = moved[1] / "piece.md"
        done.write_text(done.read_text() + "\n## LinkedIn\n\n- Status: published (2026-01-05).\n- Link: https://example.com/in\n")
        here.write_text(here.read_text() + "\n## LinkedIn\n\n- Status: approved\n")
        for name in ("2026-01-05-none/take.mp4", "shared/hit.wav"):
            (self.root / "media-work" / name).parent.mkdir(parents=True)
            (self.root / "media-work" / name).write_text(name)

        rows, _ = self.cleanup("--yes")
        self.assertEqual({k[11:]: r["state"] for k, r in rows.items()}, {
            "elsewhere": "cleaned", "kept": "kept", "pending": "waiting", "done-there": "cleaned", "none": "waiting"})
        self.assertEqual(rows["2026-01-01-elsewhere"]["record"], str(other / "social/2026-01-01-elsewhere"))
        self.assertEqual(self.left(other / "social/2026-01-01-elsewhere"), {"piece.md", "script.md", "edit/proposal.md", "edit/analysis/words.json", "edit/candidates/hit.license.json", "cover-instagram.png"})
        self.assertIn(str(kept), rows["2026-01-02-kept"]["note"])
        self.assertEqual(rows["2026-01-03-pending"]["note"], f"tiktok: approved ({pending})")
        self.assertIn("edit/tests/frame.png", self.left(self.root / "social/2026-01-03-pending"))
        self.assertEqual(self.left(self.root / "media-work/2026-01-05-none"), {"take.mp4"})
        self.assertNotEqual(self.schedule("cleanup", "2026-01-09-missing").returncode, 0)

    def test_what_the_cleanup_does_not_see_is_said(self):
        today = f"{datetime.now(timezone.utc):%Y-%m-%d}"
        self.finished("2026-01-01-old", "instagram", since=today)
        self.committed()
        for name in ("media-work/2026-01-02-none/take.mp4", "media-work/talk-photos/only.jpg"):
            (self.root / name).parent.mkdir(parents=True)
            (self.root / name).write_text(name)
        other = self.worktree()
        shutil.rmtree(other)
        rows, said = self.cleanup("--yes")
        # Also a folder from before the first day of the cleanup.
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {"2026-01-02-none": "waiting"})
        self.assertEqual([(r["state"], r.get("folder"), r.get("pieces") or r.get("names")) for r in self.aside], [
            ("not touched", None, ["2026-01-01-old"]), ("not seen", str(other), None),
            ("not seen", str((self.root / "media-work").resolve()), ["talk-photos"])])
        self.assertIn("not touched: 1 · not seen: 2", said)
        self.assertTrue((self.root / "media-work/talk-photos/only.jpg").exists())

        # A worktree that is there and cannot be read may have a record that says to keep the piece.
        other.mkdir()
        other.chmod(0)
        self.addCleanup(other.chmod, 0o700)
        done = self.schedule("cleanup", "2026-01-01-old", "--yes")
        self.assertIn(f"{other} cannot be read", done.stderr)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("edit/tests/frame.png", self.left(self.root / "social/2026-01-01-old"))

    def test_the_hours_count_from_the_hour_of_buffer(self):
        self.buffer.services = (*CHANNELS, "linkedin")
        now = datetime.now(timezone.utc)
        day = f"{now - timedelta(hours=40):%Y-%m-%d}"
        network = f"\n## LinkedIn\n\n- Status: published ({day}).\n- Link: https://example.com/in\n\nCaption:\n```\n%s\n```\n"
        # Without an id, its caption finds the post, and its hour is Buffer's.
        for name, caption in (("2026-01-01-by-buffer", "The post of LinkedIn"), ("2026-01-02-by-day", "Published by hand"), ("2026-01-03-queued", "Still in the queue")):
            record = self.finished(name, "instagram", hours=90) / "piece.md"
            record.write_text(record.read_text().replace("Time zone: UTC", "Time zone: Pacific/Honolulu") + network % caption)
        for name, status, caption, hours in (("a", "sent", "The post of LinkedIn", 40), ("b", "scheduled", "Still in the queue", -9)):
            when = f"{now - timedelta(hours=hours):%Y-%m-%dT%H:%M:%SZ}"
            self.buffer.posts.append({"id": name, "status": status, "channelService": "linkedin", "schedulingType": "automatic", "text": caption, "dueAt": when,
                                      "sentAt": when if status == "sent" else None, "externalLink": None, "assets": []})
        self.committed()
        rows, _ = self.cleanup("--yes")
        said = lambda when: f"from {when - timedelta(hours=10):%Y-%m-%d %H:%M}"  # Honolulu's clock
        self.assertEqual(rows["2026-01-01-by-buffer"]["material"]["waits"], said(now + timedelta(hours=8)))
        # The record only has the day: it counts until it ends where the piece is published.
        self.assertEqual(rows["2026-01-02-by-day"]["material"]["waits"], f"from {datetime.fromisoformat(day) + timedelta(days=2):%Y-%m-%d} 23:59")
        self.assertIn("scheduled in Buffer", rows["2026-01-03-queued"]["note"])
        self.assertIn("edit/tests/frame.png", self.left(self.root / "social/2026-01-03-queued"))

    def test_the_loose_folders_of_the_repository(self):
        folder = "2026-01-01-bread"
        outside = self.root.parent / f"{self.root.name}-scratch"
        self.addCleanup(shutil.rmtree, outside, True)
        self.finished(folder, "instagram", folders=["deliveries", str(outside)])
        self.finished("2026-01-02-twice", "instagram", folders=["deliveries", str(outside)])
        (self.root / "social/2026-01-03-twice").mkdir()
        (self.root / "site").mkdir()
        (self.root / "site/page.html").write_text(f'<img src="/{outside.name}/bread/site.png"><a href="deliveries/bread-old/x.png">')
        self.committed()
        other = self.worktree()
        loose = {self.root / "deliveries": ("bread/sheet.png", "bread/notes.txt", "crust/sheet.png", "loose.png"), other / "deliveries": ("bread/sheet.png",),
                 outside: (f"{folder}/take.mp4", "bread/site.png", "bread/take.mp4", "bread/clone/.git/HEAD", "bread/clone/only-here.py", "twice/a.mp4", "bread-old/a.mp4")}
        for where, names in loose.items():
            for name in names:
                (where / name).parent.mkdir(parents=True, exist_ok=True)
                (where / name).write_text(name)
                os.utime(where / name, (0, 0))

        rows, _ = self.cleanup("--yes")
        self.assertEqual(self.left(self.root / "deliveries"), {"crust/sheet.png", "loose.png"})
        self.assertFalse((self.root / "deliveries/bread").exists())
        self.assertEqual(self.left(other / "deliveries"), set())
        self.assertEqual({r["folder"]: r["names"] for r in self.aside if "names" in r}, {str((self.root / "deliveries").resolve()): ["crust"], str(outside.resolve()): ["bread-old"]})
        self.assertEqual(self.left(outside), {"bread/site.png", "bread/clone/.git/HEAD", "bread/clone/only-here.py", "twice/a.mp4", "bread-old/a.mp4"})
        self.assertEqual(rows[folder]["in_use"], {"site/page.html": 1, f"{outside.resolve() / 'bread/clone'} is a git repository": 2})
        self.assertIn(f"{outside.resolve() / 'twice'} may be of 2026-01-02-twice or 2026-01-03-twice", rows["2026-01-02-twice"]["in_use"])

        # Never the folder of the pieces themselves, however it is written.
        self.finished("2026-01-04-next", "instagram", folders=["./social"])
        whole = self.left(self.root / "social")
        done = self.schedule("cleanup", "--yes")
        self.assertIn("folders outside social/", done.stderr)
        self.assertEqual((done.returncode, self.left(self.root / "social")), (1, whole))

    def test_a_page_that_only_names_a_folder_does_not_use_it(self):
        # What the next piece has, with {} for the folder of a finished one, and whether it takes files from it.
        uses = {
            "page.html": ("""<!doctype html><title>After {}</title>
<!-- The same background as social/{}). --><!-- {} --!>
<style>/* from {} */ p { color: red }</style>
<p title="a > b">Like {}, with more air.</p>""", False),
            "system.css": ('/* The "palette" of {} */ p { background: url(../a/*.png) } /* {} */', False),
            "icon.svg": ('<?xml version="1.0"?><svg><!-- {} --><text>{}</text></svg>', False),
            "link.html": ('<a href="../../../{}/">The other one</a>', True),
            "case.html": ("<IMG DATA-FROM={}>", True),
            "dot.html": ('<img data-from="../../../{}/./">', True),
            "script.html": ("<script>const FROM = '../../../{}'; document.images[0].src = `${FROM}/cover-instagram.png`</script>", True),
            "open.html": ("<script>const FROM = '../../../{}'", True),
            "option.html": ("<select><option>{}</option></select>", True),
            "style.html": ("<style>:root { --from: '{}' }</style>", True),
            "element.html": ("<style-card data-from='{}'></style-card><style>p { color: red }</style>", True),
            "comment.html": ("<!--><img data-from='{}'><!-- the end -->", True),
            "unclosed.html": ("<p>The end</p><!-- {}", True),
            "loop.html": ("{% for file in files('{}') %}<img src='{{ file }}'>{% endfor %}", True),
            "matter.html": ("---\nphotos: {}\n---\n<p>Photos</p>", True),
            "server.html": ("<?php foreach (glob('{}/*') as $file) echo $file ?>", True),
            "toml.html": ("+++\nphotos = {}\n+++\n<p>Photos</p>", True),
            "entity.svg": ('<!DOCTYPE svg [<!ENTITY base "../{}">]><svg><image href="&base;/cover-instagram.png"/></svg>', True),
            "title.html": ("<title>The <!-- sign</title><img data-from='{}'><!-- the end -->", True),
            "quoted.css": ('@source "../img/*"; :root { --from: "{}" } /* the end */', True),
            "values.css": (":root { --from: '{}' }", True),
            "hidden.html": ('<!-- <img src="{}"> -->', True),
            "knockout.html": ("<!-- ko foreach: photos('{}') --><img><!-- /ko -->", True),
            "empty.svg": ('<svg><title/><g data-from="../{}"><title>a</title></g></svg>', True),
            "blocks.html": ("@for (p of photos('../{}'); track p) { <img [src]=\"p\"> }", True),
            "call.html": ("<ul>#foreach($f in $files.list({}))<img src='$f'>#end</ul>", True),
            "broken.html": ("<a title='The map's page'>Map</a><script>el.innerHTML = '<b>' + list(\"{}\")</script>", True),
            "loop.css": ("/* {% for f in {} %} */ .a { background: url({{ f }}) } /* {% endfor %} */", True)}
        pieces = {}
        social = self.root / "social/2026-02-09-next"
        for n, (name, (text, _)) in enumerate(uses.items(), 1):
            folder = f"2026-01-{n:02d}-{name.replace('.', '-')}"
            pieces[name] = self.finished(folder, "instagram")
            (social / "slides/src").mkdir(parents=True, exist_ok=True)
            (social / "slides/src" / name).write_text(text.replace("{}", folder))
        (social / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        self.committed()
        rows, _ = self.cleanup("--yes")
        for name, (_, taken) in uses.items():
            row = rows[pieces[name].name]
            self.assertEqual((row["state"], row.get("waits_for")), ("waiting", ["2026-02-09-next"]) if taken else ("cleaned", None), name)
            self.assertEqual("source/recording/take.mp4" in self.left(pieces[name]), taken, name)

    def test_a_path_it_cannot_read_keeps_the_files(self):
        # How a piece still open names files of a finished one ({}), and what stays of its broll: some of them, all or none.
        photo, one, two, plus = "my photo.png", "shot-1.png", "shot-2.png", "a+b.png"
        every = {"map.png", photo, one, two, plus}
        uses = {
            "space": ("The photo is ../{}/source/broll/my photo.png, as it is.", {photo}),
            "encoded": ("![The photo](../{}/source/broll/my%20photo.png)", {photo}),
            "sign": ("`../{}/source/broll/a+b.png`", {plus}),
            "version": ("![One](../{}/source/broll/shot-1.png?v=2)", {one}),
            "moment": ("![One](../{}/source/broll/shot-1.png#t=2)", {one}),
            "capitals": ("`../{}/Source/broll/SHOT-1.PNG`", {one}),
            "emphasis": ("It is _../{}/source/broll/shot-1.png_.", {one}),
            "star": ("`../{}/source/broll/shot-*.png`", {one, two}),
            "mark": ("`../{}/source/broll/shot-?.png`", {one, two}),
            "class": ("`../{}/source/broll/shot-[12].png`", {one, two}),
            "braces": ("`../{}/source/broll/{shot-1,map}.png`", every),
            "folders": ("`../{}/*/broll/shot-1.png`", every),
            "all": ("`../{}/**`", every),
            "slashes": ("`..%2F{}%2Fsource%2Fbroll%2Fshot-1.png`", {one}),
            "escaped": (r'{"from": "..\/{}\/source\/broll\/shot-1.png"}', {one}),
            "above": ("`../{}/slides/../source/broll/shot-1.png`", {one}),
            "above-unread": ("`../{}/my%20slides/../source/broll/shot-1.png`", every),
            "double": ("`../{}//source/.//broll//shot-1.png`", {one}),
            "backslashes": (r"`..\{}\source\broll\shot-1.png`", every),
            "twice-encoded": ("`..%252F{}%252Fsource%252Fbroll%252Fshot-1.png`", every),
            "dots": ("`../{}/.../shot-1.png`", every),
            "range": ("`../{}/source/broll/shot-1...2.png`", {one, two}),
            "ellipsis": ("`../{}/source/broll/shot-1…2.png`", {one, two}),
            "number": ("`../{}/source/broll/shot-NN.png`", {one, two}),
            "other-writing": ("../{}/source/broll/shot-1.pngを見る", {one}),
            "sentence-dots": ("It is ../{}/source/broll/shot-1.png...", {one}),
            "sentence-above": ("Read ../{}/source/broll/shot-1.png and ../../../brand/voice.md", {one}),
            "spaced-list": ("`../{}/source/broll/{shot-1, shot-2}.png`", every),
            "list": ("../first/a.png:../{}/source/broll/shot-1.png:../last/b.png", {one}),
            "joined": ("../2026-01-01-space+../{}/source/broll/shot-1.png+../2026-01-02-encoded", {one}),
            "name-star": ("`../<>*/source/broll/shot-1.png`", {one}),
            "name-list": ("`social/{first,{},last}/source/broll/shot-1.png`", {one}),
            "name-spaced": ("`social/{first, {}, last}/source/broll/shot-1.png`", {one}),
            "name-stars": ("`social/*%D1%84%D0%BE%D1%82%D0%BE%D0%B3%D1%80%D0%B0%D1%84%D0%B8%D1%8F-2.png`", set()),
            "name-end": ("`social/*-name-end/source/broll/shot-1.png`", {one}),
            "any-name": ("`social/*/source/broll/shot-1.png`", set()),
            "any-day": ("`social/????-??-??-*/source/broll/shot-1.png`", set()),
            "any-digits": ("`social/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*/source/broll/shot-1.png`", set()),
            "fields": ("`social/{year}-{month}-{day}-{slug}/source/broll/shot-1.png`", set()),
            "a-field": ("`social/{piece}/source/broll/shot-1.png`", set()),
            "bare": ("It follows ../{}/. Its twin is `social/{}`, and *{}* too.", set()),
            "another": ("`../{}-two/source/broll/shot-1.png`", set())}
        pieces = {}
        following = self.root / "social/2026-03-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        for n, (name, (text, _)) in enumerate(uses.items()):
            pieces[name] = self.finished(f"2026-{n // 28 + 1:02d}-{n % 28 + 1:02d}-{name}", "instagram", files=[f"source/broll/{x}" for x in every])
            (following / f"{name}.md").write_text(text.replace("{}", pieces[name].name).replace("<>", pieces[name].name[:12]))
        self.committed()
        rows, _ = self.cleanup("--yes")
        for name, (_, stay) in uses.items():
            left = {Path(f).name for f in self.left(pieces[name]) if f.startswith("source/broll/")}
            self.assertEqual(left, stay, name)
            self.assertEqual(rows[pieces[name].name].get("waits_for"), ["2026-03-09-next"] if stay else None, name)

    def test_the_files_named_next_to_the_folder_stay(self):
        # A text that has the folder ({}) and, apart from it, its files; [] is the folder of another finished piece.
        a, b, c, d, e = "shot-1.png", "shot-2.png", "shot-3.png", "take one.png", "Ana’s cut.mov"
        uses = {
            "list": ("notes.md", "They are `../{}/source/broll/shot-1.png`, `shot-2.png` and `take one.png`.", {a, b, d}),
            "from": ("notes.md", "From `../{}/`: `source/broll/shot-1.png`", {a}),
            "command": ("notes.md", "    cd ../{} && cp source/broll/shot-1.png ../../out/", {a}),
            "wrapped": ("notes.md", "The good ones are `shot-1.png` and\n`shot-2.png`, which are in `../{}/`\nnext to `take one.png`.", {a, b, d}),
            "bullets": ("notes.md", "In `../{}/`:\n\n- shot-1.png\n- Shot-2.PNG\n\nThe new one is `clip.png`.", {a, b}),
            "before": ("notes.md", "- `shot-1.png`\n- It is in `../{}/`.\n\nSo is `shot-2.png`.", {a, b}),
            "sections": ("notes.md", "Of `../{}/`.\n\n## Shots\n\n### First\n\n- `shot-1.png`\n\n## Last\n\n`shot-2.png`", {a, b}),
            "commands": ("notes.txt", "cd ../{}\n\n# the good one\ncp source/broll/shot-1.png .\n", {a}),
            "folder": ("notes.md", "Of `../{}/`, all of `source/broll/` is in use.", "all"),
            "folder-name": ("notes.md", "Of `../{}/`, the whole `broll/`.", "all"),
            "no-extension": ("notes.md", "Of `../{}/`, shot-1 and shot-2.", {a, b}),
            "in-quotes": ("notes.md", "Of `../{}/`, the one called `take one`.", {d}),
            "other-quotes": ("notes.md", "Of ../{}/, the one called «take one» and “shot-1”.", {a, d}),
            "folder-quotes": ("notes.md", "Of ../{}/, the folder «broll».", "all"),
            "number-first": ("notes.md", "cd ../{}\n\ncp $B/NN-shot.png .", {a, b, c, d, "map.png"}),
            "format": ("notes.md", "cd ../{}\n\nffmpeg -i $B/%02d-shot.png out.mp4", {a, b, c, d, "map.png"}),
            "ending": ("notes.md", "Of `../{}/`:\n\n`*-1.png`", {a}),
            "field": ("notes.md", "Of `../{}/`:\n\nshot-<n>.png", {a, b, c}),
            "and-so-on": ("notes.md", "Of `../{}/`:\n\nshot-… and the rest", {a, b, c}),
            "curly": ("notes.md", "Of `../{}/`:\n\n- `Ana’s cut.mov`", {e}),
            "curly-plain": ("notes.md", "Of ../{}/:\n\n- Ana’s cut.mov", {e}),
            "tags": ("notes.md", "Of ../{}/:\n\n| map.png<br>shot-* |", {a, b, c, "map.png"}),
            "part-of-path": ("notes.md", "Of ../{}/: `broll/take one`", {d}),
            "folder-in-tags": ("notes.md", "Of ../{}/:\n\n<td>source/broll</td>", "all"),
            "folder-marked": ("notes.md", "Of ../{}/, watch source/broll!", "all"),
            "all-of-it": ("notes.txt", "P=../{}\ncp -r $P/* out/", "all"),
            "all-in-quotes": ("notes.txt", "P=../{}\ncp -r \"$P\"/* out/", "all"),
            "field-first": ("notes.md", "Of ../{}/:\n\n`<name>.mov`", {e}),
            "field-inside": ("notes.md", "Of ../{}/:\n\n`<name>-<n>.png` and take <n>", {a, b, c, d, "map.png"}),
            "field-before": ("notes.md", "Of ../{}/:\n\n`<name>-1.png`", {a}),
            "field-after-tag": ("notes.md", "Of ../{}/:\n\n| map.png<br>shot-<n>.png |", {a, b, c, "map.png"}),
            "path-after-tag": ("notes.md", "Of ../{}/:\n\n| map.png<br><folder>/shot-<n>.png |", {a, b, c, "map.png"}),
            "field-from-above": ("notes.md", "Of ../{}/:\n\n- `media/bread/shot-<n>.png`", {a, b, c}),
            "field-in-variable": ("notes.md", "Of ../{}/:\n\nF=broll/shot-<n>.png", {a, b, c}),
            "start-in-variable": ("notes.md", "Of ../{}/:\n\nF=shot-*.png", {a, b, c}),
            "kind-in-variable": ("notes.md", "Of ../{}/:\n\nF=*.mov", {e}),
            "start-in-italics": ("notes.md", "Of ../{}/, _shot-*.png_ and ~~*.mov~~.", {a, b, c, e}),
            "start-in-bold": ("notes.md", "Of ../{}/, **shot-***.", {a, b, c}),
            "start-in-question": ("notes.md", "Of ../{}/, ¿shot-<n>.png?", {a, b, c}),
            "kinds-and-stop": ("notes.md", "Of ../{}/, *.{mov,wav}.", {e}),
            "start-in-link": ("notes.md", "Takes: [shot-*.png](../{}/)", {a, b, c}),
            "start-in-link-text": ("notes.md", "Takes: [the `shot-*`](../{}/)", {a, b, c}),
            "start-in-function": ("notes.md", "cd ../{}\nmove() { cp shot-$n.png out/; }", {a, b, c}),
            "path-in-variable": ("notes.md", "cd ../{}\nF=source/broll/shot-$n.png", {a, b, c}),
            "path-in-italics": ("notes.md", "Of ../{}/, _broll/shot-*.png_.", {a, b, c}),
            "emphasis-and-emoji": ("notes.md", "Of ../{}/ ⚠️*careful*", set()),
            "part-in-backticks": ("notes.md", "Of ../{}/: `*shot*`", {a, b, c}),
            "part-in-block": ("notes.md", "```\ncd ../{}\ncp *shot* out/\n```", {a, b, c}),
            "dots-in-link": ("notes.md", "Takes: [shot-1...3.png](../{}/)", {a, b, c}),
            "quoted-start": ("notes.md", "cd ../{}\ncp \"$B/shot-\"* out/", {a, b, c}),
            "quoted-variable": ("notes.md", "cd ../{}\ncp shot-\"$n\".png out/", {a, b, c}),
            "folder-in-italics": ("notes.md", "Of ../{}/, _broll/_", "all"),
            "emphasis": ("notes.md", "Of ../{}/, *shot* and **a shot**, ***shot***<br>a cut<br>\n<b>map</b>", set()),
            "field-in-tags": ("notes.md", "Of ../{}/:\n\n<td>shot-<n></td>", {a, b, c}),
            "field-and-comma": ("notes.md", "Of ../{}/: <n>-1.png, and that is it", {a}),
            "kind-and-comma": ("notes.md", "Of ../{}/: *.mov, *.wav", {e}),
            "kind-in-command": ("notes.md", "Of ../{}/: `cp *.mov out/`", {e}),
            "ending-in-command": ("notes.md", "Of ../{}/: `cp *-1.png out/`", {a}),
            "all-in-loop": ("notes.txt", "P=../{}\nfor f in $P/*; do cp $f out/; done", "all"),
            "start-with-spaces": ("notes.md", "Of ../{}/:\n\n`take o*`", {d}),
            "empty-quotes": ("notes.md", "Of ../{}/, an empty `` and `/`.", set()),
            "start": ("notes.md", "cd ../{}\n\ncp source/broll/shot-* .", {a, b, c}),
            "number": ("notes.md", "Of `../{}/`:\n\n`shot-NN.png`", {a, b, c}),
            "variable": ("notes.md", "cd ../{}\n\ncp $B/shot-$n.png .", {a, b, c}),
            "kind": ("notes.md", "cd ../{}\n\ncp $B/*.png .", {a, b, c, d, "map.png"}),
            "dots": ("notes.md", "Of `../{}/`:\n\nall `source/broll/...`", "all"),
            "escaped": ("notes.md", "cd ../{}\n\ncp take\\ one.png .", {d}),
            "arrow": ("notes.md", "Of `../{}/`:\n\nshot-1.png→../[]/a.png", {a}),
            "words": ("notes.md", "It follows ../{}/. Is it a **shot**? About 50%... or so? See the [notes](a.md).", set()),
            "destination": ("notes.md", "## Of ../{}/\n\n- `shot-1.png` → `social/2026-03-09-next/source/broll/`\n- `shot-2.png` → `../[]/`", {a, b}),
            "row": ("notes.md", "| From | What | To |\n|---|---|---|\n| `../{}/` | shot-1.png | `social/2026-03-09-next/a.png` |\n| | shot-2.png | |", {a, b}),
            "rows": ("cut.csv", "piece,file\n{},source/broll/shot-1.png\n", {a}),
            "series": ("notes.md", "In `../{}/`, from `shot-1.png` to `shot-3.png`.", {a, b, c}),
            "wildcard": ("notes.md", "In `../{}/`, all the `shot-*.png`.", {a, b, c}),
            "of-another": ("notes.md", "It follows ../{}/ and uses ../[]/source/broll/shot-1.png", set()),
            "of-its-own": ("notes.md", "It follows ../{}/. The new ones go in `social/2026-03-09-next/source/broll/`.", set())}
        pieces = {}
        following = self.root / "social/2026-03-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        other = self.finished("2025-12-20-other", "instagram")
        for n, (name, (by, text, _)) in enumerate(uses.items(), 1):
            pieces[name] = self.finished(f"2026-{1 + n // 28:02d}-{1 + n % 28:02d}-{name}", "instagram", files=[f"source/broll/{x}" for x in (a, b, c, d, e, ".keep")])
            (following / name).mkdir()
            (following / name / by).write_text(text.replace("{}", pieces[name].name).replace("[]", other.name))
        self.committed()
        self.cleanup("--yes")
        for name, (_, _, stay) in uses.items():
            stay = {a, b, c, d, e, ".keep", "map.png"} if stay == "all" else stay
            self.assertEqual({Path(f).name for f in self.left(pieces[name]) if f.startswith("source/broll/")}, stay, name)

    def test_many_wildcards_do_not_stop_the_cleanup(self):
        piece = self.finished("2026-01-01-bread", "instagram", files=["source/broll/shot-1.png"])
        following = self.root / "social/2026-03-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        encoded = "%D1%84%D0%BE%D1%82%D0%BE%D0%B3%D1%80%D0%B0%D1%84%D0%B8%D1%8F"
        (following / "notes.md").write_text(f"![x](../{encoded}-2.png)\n`../{'?' * 40}-2.png`\n`../{'*a' * 30}`\n`../{'{a*,*a}' * 12}b`\n")
        self.committed()
        self.cleanup("--yes")
        self.assertNotIn("source/broll/shot-1.png", self.left(piece))

    def test_a_long_text_does_not_stop_the_cleanup(self):
        pieces = [self.finished(f"2026-01-{n:02d}-bread-{n}", "instagram", files=["source/broll/shot-1.png"]) for n in range(1, 6)]
        following = self.root / "social/2026-03-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        (following / "cut.csv").write_text("".join(f"{n},../{piece.name}/\n" for n in range(20000) for piece in pieces) + "[" * 200000)
        self.committed()
        began = time.monotonic()
        self.cleanup("--yes")
        self.assertLess(time.monotonic() - began, 60)
        for piece in pieces:
            self.assertNotIn("source/broll/shot-1.png", self.left(piece))

    def test_it_looks_in_the_media_folder_and_in_a_repository_inside_this_one(self):
        files = ["source/broll/shot-1.png", "source/broll/shot-2.png", "source/broll/shot-3.png"]
        piece = self.finished("2026-01-01-bread", "instagram", files=files)
        copy = "social/2026-01-01-bread/source/broll/"
        media = self.root / "media-work"
        (media / "common").mkdir(parents=True)
        (media / ".gitignore").write_text("*")
        (media / "common/edit.json").write_text('{"from": "../2026-01-01-bread/source/broll/shot-1.png"}')
        self.committed()
        inner = self.root / "tools/inner"
        (inner / "social/2026-01-01-bread").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(inner)], check=True)
        (inner / "cut.py").write_text(f'SHOT = "../../{copy}shot-2.png"')
        (inner / "social/2026-01-01-bread/notes.md").write_text(f"`../../{copy}shot-3.png`") # its own notes hold nothing
        self.cleanup("--yes")
        self.assertEqual({f for f in self.left(piece) if f.startswith("source/broll/")}, set(files[:2]))

    def test_the_link_a_path_in_use_goes_through_stays(self):
        piece = self.finished("2026-01-01-bread", "instagram")
        shot = self.root / "media-work" / piece.name / "source/broll/shot-1.png"
        shutil.rmtree(piece / "source")
        shot.parent.mkdir(parents=True)
        shot.write_text("shot")
        os.utime(shot, (0, 0))
        (piece / "source").symlink_to(shot.parent.parent)
        os.utime(piece / "source", (0, 0), follow_symlinks=False)
        following = self.root / "social/2026-03-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text(f"## Instagram\n\n- Status: draft\n\n`../{piece.name}/source/broll/shot-1.png`\n")
        self.committed()
        self.cleanup("--yes")
        self.assertTrue((piece / "source/broll/shot-1.png").exists())

    def test_a_link_git_does_not_have_yet_holds_its_file(self):
        piece = self.finished("2026-01-01-bread", "instagram", files=["source/broll/shot-1.png"])
        self.committed()
        (self.root / "site-photo").symlink_to(piece / "source/broll/shot-1.png")
        self.cleanup("--yes")
        self.assertEqual({f for f in self.left(piece) if f.startswith("source/")}, {"source/broll/shot-1.png"})

    def test_a_loose_folder_in_a_list_stays(self):
        # How a piece still open names several loose folders at once, with <> for the one in the middle.
        lists = {
            "colons": ("notes.md", "deliveries/first:deliveries/<>:deliveries/last", True),
            "signs": ("notes.md", "deliveries/first+deliveries/<>+deliveries/last", True),
            "braces": ("notes.md", "`deliveries/{first,<>,last}`", True),
            "braces-file": ("notes.md", "`deliveries/{first,<>,last}/01.png`", True),
            "sentence": ("notes.md", "They are in `deliveries/`: first, <> and last.", True),
            "bullets": ("notes.md", "They are in `deliveries/`:\n\n- first\n- `<>`\n- last\n", True),
            "before": ("notes.md", "First, <> and last are in `deliveries/`.", True),
            "starred": ("notes.md", "`deliveries/st*rr*d/01.png`", True),
            "values": ("cut.json", '{"from": "deliveries/",\n"folders": ["first", "<>", "last"]}', True),
            "script": ("cut.py", 'FROM = "deliveries/"\nfor name in ("first", "<>", "last"):\n    cut(FROM + name)', True),
            "elsewhere": ("notes.md", "The first one is in `deliveries/first`.\n\nThe <> of social/<> and assets/<>.", False),
            "beside": ("notes.md", "They are deliveries/first, social/<>/ and deliveries/<>-old.", False)}
        following = self.root / "social/2026-02-09-next"
        following.mkdir(parents=True)
        (following / "piece.md").write_text("## Instagram\n\n- Status: draft\n")
        for n, (name, (by, text, _)) in enumerate(lists.items(), 1):
            self.finished(f"2026-01-{n:02d}-{name}", "instagram", folders=["deliveries"])
            file = self.root / "deliveries" / name / "01.png"
            file.parent.mkdir(parents=True)
            file.write_text(name)
            os.utime(file, (0, 0))
            (following / name).mkdir()
            (following / name / by).write_text(text.replace("<>", name))
        self.committed()
        rows, _ = self.cleanup("--yes")
        for n, (name, (_, _, stays)) in enumerate(lists.items(), 1):
            self.assertEqual((self.root / "deliveries" / name / "01.png").exists(), stays, name)
            self.assertEqual(rows[f"2026-01-{n:02d}-{name}"].get("waits_for"), ["2026-02-09-next"] if stays else None, name)

    def test_the_images_the_record_names_in_any_way_stay(self):
        stay = {"my photo.png", "my cut.png", "last.png", "best-1.png", "best-2.png", "one.png", "two.png", "a+b.png"}
        go = {"photo-old.png", "bestial.png", "cut.png", "ne.png"}
        piece = self.finished("2026-01-01-named", "instagram", files=[f"edit/tests/{x}" for x in stay | go])
        with (piece / "piece.md").open("a") as record:
            record.write("\nThe good ones are edit/tests/my photo.png, ![the cut](edit/tests/my%20cut.png), ![the last](edit/tests/last.png?v=2), "
                         "`edit/tests/best-*.png`, edit/tests/one.png:edit/tests/two.png and `edit/tests/a+b.png`. The rest of *.png goes.\n")
        self.committed()
        self.cleanup("--yes")
        left = {Path(f).name for f in self.left(piece) if f.startswith("edit/tests/")}
        self.assertEqual((stay - left, go & left), (set(), set()))

    def test_a_loose_folder_of_several_pieces_stays(self):
        # The files of each loose folder, and the reason it stays: another piece named like it or like one of its files, or one that names it.
        loose = self.root / "deliveries"
        cases = {
            "lost-client": (("one/01.png", "two/01.png"), "lost-client-again"),
            "bread": (("01.png", "crust/01.png"), "crust"),
            "bun": (("reel-crust.mp4",), "crust"),
            "roll": (("Crust-Rye_01.png",), "crust-rye"),
            "oven": (("01.png",), "The slides are in `deliveries/oven`."),
            "tray": (("01.png", "02.png"), "The first one is `deliveries/tray/01.png`."),
            "rack": (("01.png", "02.png"), "They are `deliveries/rack/0*.png`."),
            "plate": (("01.png",), "<p>The slides are in deliveries/plate</p>"),
            "jar": (("01.png",), "The slides, in «deliveries/jar»."),
            "bowl": (("01.png",), "Are they in _deliveries/bowl_?"),
            "salt-pan": (("salt-pan-crust.png", "01.png"), None),
            "2026-01-10-dated": (("crust.png",), None),
            "alone": (("01.png",), None)}
        pieces = {}
        for n, (name, (files, _)) in enumerate(cases.items(), 1):
            pieces[name] = name if name[0] == "2" else f"2026-01-{n:02d}-{name}"
            self.finished(pieces[name], "instagram", folders=["deliveries"])
            for file in files:
                (loose / name / file).parent.mkdir(parents=True, exist_ok=True)
                (loose / name / file).write_text(file)
                os.utime(loose / name / file, (0, 0))
        said = [why for _, why in cases.values() if why and " " in why]
        for name, text in (("lost-client-again", ""), ("crust", "\n".join(x for x in said if x[0] != "<")), ("crust-rye", ""), ("dated-too", "")):
            (self.root / f"social/2026-02-01-{name}").mkdir()
            (self.root / f"social/2026-02-01-{name}/piece.md").write_text(f"{text}\n\n## Instagram\n\n- Status: draft\n")
        (self.root / "social/2026-02-01-crust/plan.html").write_text("\n".join(x for x in said if x[0] == "<"))
        self.committed()
        rows, _ = self.cleanup("--yes")
        for name, (files, why) in cases.items():
            row, folder = rows[pieces[name]], loose / name
            self.assertEqual(self.left(folder) if folder.exists() else set(), set(files) if why else set(), name)
            if why and " " in why:
                self.assertEqual(row["waits_for"], ["2026-02-01-crust"], name)
            else:
                self.assertEqual(row.get("in_use"), {f"{folder.resolve()} may be of {pieces[name]} or 2026-02-01-{why}": len(files)} if why else None, name)
            # Only the loose folder waits: what the piece has of its own goes.
            self.assertNotIn("source/recording/take.mp4", self.left(self.root / "social" / pieces[name]), name)

    def test_a_loose_folder_is_told_from_the_piece(self):
        # Its folder may be a link, or be called like the one of the pieces, and a piece finished long ago needs nothing.
        used, linked, old = "2026-01-01-used", "2026-01-02-linked", "2026-01-03-old"
        piece = self.finished(used, "instagram", folders=["scratch/social", "deliveries"], since="2026-01-05")
        for name in (linked, old):
            self.finished(name, "instagram", folders=["scratch/social", "deliveries"], since="2026-01-05")
        (self.root / "store/linked").mkdir(parents=True)
        (self.root / f"scratch/social/{used}").mkdir(parents=True)
        os.symlink("store", self.root / "deliveries")
        for file in ("store/linked/01.png", "store/old/01.png", f"scratch/social/{used}/01.png"):
            (self.root / file).parent.mkdir(exist_ok=True)
            (self.root / file).write_text(file)
            os.utime(self.root / file, (0, 0))
        for name, text in (("2026-02-01-open", f'<img src="/social/{used}/source/broll/map.png"><p>deliveries/linked</p>'),
                           ("2025-01-01-before", "<p>deliveries/old</p>")):
            (self.root / "social" / name).mkdir()
            (self.root / "social" / name / "page.html").write_text(text)
        (self.root / "social/2026-02-01-open/piece.md").write_text("## Instagram\n\n- Status: draft\n")
        (self.root / "social/2025-01-01-before/piece.md").write_text("## Instagram\n\n- Status: published (2025-01-02).\n- Link: https://example.com/p\n")
        self.committed()
        rows, _ = self.cleanup("--yes")
        self.assertEqual(self.aside[0]["pieces"], ["2025-01-01-before"])
        self.assertIn("source/broll/map.png", self.left(piece))
        self.assertNotIn("source/recording/take.mp4", self.left(piece))
        self.assertEqual(self.left(self.root / "store"), {"linked/01.png"})
        self.assertEqual(rows[linked]["waits_for"], ["2026-02-01-open"])

    def test_only_a_piece_still_open_holds_a_loose_folder(self):
        # Cleaned by name too: another one that is out in its record lets it go, and one that is kept never does.
        for name in ("2026-01-01-bread", "2026-01-02-roll"):
            self.finished(name, "instagram", folders=["deliveries"], since="2026-01-05")
            file = self.root / "deliveries" / name[11:] / "01.png"
            file.parent.mkdir(parents=True)
            file.write_text(name)
            os.utime(file, (0, 0))
        for name, text in (("2026-02-01-out", "In deliveries/bread.\n\n## Instagram\n\n- Status: published (2026-02-02).\n\n## LinkedIn\n\n- Status: discarded (2026-02-02)\n"),
                           ("2025-01-01-kept", "- Keep: yes\n\nIn deliveries/roll.\n\n## Instagram\n\n- Status: published (2025-01-02).\n")):
            (self.root / "social" / name).mkdir()
            (self.root / "social" / name / "piece.md").write_text(text)
        self.committed()
        self.assertEqual(self.cleanup("2026-01-01-bread", "--yes")[0]["2026-01-01-bread"]["state"], "cleaned")
        for order in (("2026-01-02-roll", "--yes"), ("--yes",)):
            self.assertEqual(self.cleanup(*order)[0]["2026-01-02-roll"]["waits_for"], ["2025-01-01-kept"])
        self.assertEqual(self.left(self.root / "deliveries"), {"roll/01.png"})

    def test_a_shared_loose_folder_still_counts_for_its_piece(self):
        # Its files are held, and they say as always what the piece uses, how recent its work is and whether it has a video.
        names = ("used", "linked", "touched", "film")
        pieces = {name: self.finished(f"2026-01-0{n}-{name}", "instagram", folders=["scratch"]) for n, name in enumerate(names, 1)}
        for name in (*(f"{name}-again" for name in names), "open", "open-again"):
            (self.root / f"social/2026-02-01-{name}").mkdir()
            (self.root / f"social/2026-02-01-{name}/piece.md").write_text("## Instagram\n\n- Status: draft\n")
        (self.root / ".gitignore").write_text("scratch/\n")
        scratch = self.root / "scratch"
        for file in ("open/plan.html", "touched/cut.mp4", "film/export/final.mp4", "linked/note.txt"):
            (scratch / file).parent.mkdir(parents=True, exist_ok=True)
            (scratch / file).write_text(f'<img src="/social/{pieces["used"].name}/source/broll/map.png">')
            if not file.startswith("touched"):
                os.utime(scratch / file, (0, 0))
        os.symlink(pieces["used"] / "source/recording/take.mp4", scratch / "open/take.mp4")
        os.symlink(pieces["linked"] / "source/broll/map.png", scratch / "linked/cover-final.png")
        # Without its cover and with slides, only the video of the loose folder asks for one.
        (pieces["film"] / "cover-instagram.png").unlink()
        (pieces["film"] / "piece.md").write_text((pieces["film"] / "piece.md").read_text().replace("- File: `cover-instagram.png`\n", ""))
        for file in ("export/final.mp4", "export/final-instagram-buffer.mp4"):
            (pieces["film"] / file).unlink()
        (pieces["film"] / "slides/01.png").write_text("1")
        self.committed()
        (self.root / ".gitignore").write_text((self.root / ".gitignore").read_text() + "scratch/\n")
        before = self.left(scratch)
        rows, _ = self.cleanup("--yes")
        self.assertEqual(self.left(scratch), before)
        self.assertLessEqual({"source/broll/map.png", "source/recording/take.mp4"}, self.left(pieces["used"]))
        self.assertEqual(rows[pieces["used"].name]["waits_for"], ["2026-02-01-open"])
        self.assertIn("source/broll/map.png", self.left(pieces["linked"]))
        for name, why in (("touched", "something changed on"), ("film", "no cover was found")):
            self.assertIn(why, rows[pieces[name].name]["material"]["waits"])
            self.assertIn("source/recording/take.mp4", self.left(pieces[name]))

    def test_what_git_ignores_also_uses_the_files(self):
        folder = "2026-01-01-used"
        used = self.finished(folder, "instagram", files=("source/broll/project.png", "source/broll/linked.png"))
        project = self.root / "social/2026-01-02-open/edit/project/index.html"
        project.parent.mkdir(parents=True)
        project.write_text(f'<img src="../../../{folder}/source/broll/project.png"><img src="../../../{folder}-two/a.png">')
        (self.root / "site").mkdir()
        os.symlink(f"../social/{folder}/source/broll/linked.png", self.root / "site/photo")
        self.committed()
        rows, _ = self.cleanup("--yes")
        self.assertEqual({f for f in self.left(used) if f.startswith("source")}, {"source/broll/project.png", "source/broll/linked.png"})
        self.assertEqual(sum(rows[folder]["in_use"].values()), 2)

    def test_the_cleanup_deletes_nothing_without_buffer(self):
        folder = self.finished("2026-01-01-done", "instagram")
        self.committed()
        whole = self.left(folder)
        self.buffer.refused_queues = 9
        self.assertNotEqual(self.schedule("cleanup", "--yes").returncode, 0)
        self.buffer.refused_queues = 0
        self.env.pop("BUFFER_API_KEY")
        self.assertEqual(self.schedule("cleanup", "--yes").returncode, 3)
        self.assertEqual(self.left(folder), whole)

    def test_the_material_stays_until_the_workspace_or_the_user_says(self):
        dropped = self.finished("2026-01-01-dropped")
        (dropped / "piece.md").write_text("## Instagram\n\n- Status: discarded (2026-01-09)\n")
        done = self.finished("2026-01-02-done", "instagram", materialAfterHours=None)
        self.committed()
        rows, _ = self.cleanup("--yes")
        for folder in (dropped, done):
            self.assertIn("source/recording/take.mp4", self.left(folder))
            self.assertNotIn("edit/tests/frame.png", self.left(folder))
            self.assertIn("until the user asks", rows[folder.name]["material"]["waits"])
        self.cleanup("2026-01-02-done", "--material", "--yes")
        self.assertNotIn("source/recording/take.mp4", self.left(done))

        # With a first day, what finished earlier is only touched by its name.
        old = self.finished("2026-01-03-old", "instagram", since=f"{datetime.now(timezone.utc):%Y-%m-%d}")
        rows, said = self.cleanup("--yes")
        self.assertEqual(rows, {})
        self.assertIn("not touched: 3", said)
        self.assertEqual(self.aside[0]["pieces"], ["2026-01-01-dropped", "2026-01-02-done", "2026-01-03-old"])
        self.assertIn("edit/tests/frame.png", self.left(old))
        self.assertEqual(self.cleanup("2026-01-03-old")[0]["2026-01-03-old"]["state"], "to clean")

    def test_a_section_it_cannot_read_counts_as_not_out(self):
        more = {
            "joined": "## TikTok, YouTube Shorts and LinkedIn\n\n- Link: https://example.com/p\n",
            "unknown": "## Newsletter\n\n- Status: approved\n",
            "deeper": "## Others\n\n### Bluesky\n\n- Status: published (2026-01-05).\n- Link: https://example.com/p\n",
            "twice": "## Instagram\n\n- Status: approved\n",
            "ignored": "## DM campaign\n\n- Status: active\n",
            "notes": "## Decisions\n\n- The first cut.\n"}
        pieces = {}
        for day, (name, text) in enumerate(more.items(), 1):
            pieces[name] = self.finished(f"2026-01-0{day}-{name}", "instagram", ignoreSections=["dm campaign"])
            with (pieces[name] / "piece.md").open("a") as record:
                record.write(f"\n{text}")
        self.committed()
        whole = {name: self.left(folder) for name, folder in pieces.items()}

        rows, _ = self.cleanup("--yes")
        said = {k[11:]: r for k, r in rows.items()}
        self.assertEqual({k: r["state"] for k, r in said.items()}, {
            "joined": "waiting", "unknown": "waiting", "deeper": "waiting", "twice": "waiting", "ignored": "cleaned", "notes": "cleaned"})
        for name, heading in (("joined", "TikTok, YouTube Shorts and LinkedIn"), ("unknown", "Newsletter"), ("deeper", "Bluesky"), ("twice", "Instagram")):
            self.assertEqual(self.left(pieces[name]), whole[name], name)
            self.assertIn(f'"{heading}"', said[name]["note"])
            self.assertIn("counts as not published", said[name]["note"])

    def test_the_approved_images_stay(self):
        folder = "2026-01-01-images"
        stay = {"post.png", "slides/a-final.png", "export/set.pdf", "slides/cover-tiktok.png", "export/story.jpg", "source/broll/named.png",
                "cover-src/cover-youtube.png", "edit/cover/reel.png", "edit/tests/chosen.png", "edit/tests/proof.png", "source/broll/called.png",
                "source/broll/shown.png"}
        go = {"cover-src/photo.png", "slides/generated/a.png", "slides/tests/a-final.png", "source/broll/other.png", "export/reel/draft.jpg", "edit/tests/cover-old.png"}
        outside = self.root / "deliveries/images"
        piece = self.finished(folder, "instagram", files=(*stay, *go), folders=["deliveries"])
        record = piece / "piece.md"
        record.write_text(record.read_text().replace("- File: `cover-instagram.png`", "- File: `cover-instagram.png`, and `edit/cover/reel.png` for the grid")
                          + "- Cover: `edit/tests/chosen.png`\n\n## Images\n\nThe map is source/broll/named.png, the photo is called.png, the proof is `edit/tests/proof.png` and ![the drawing](deliveries/images/drawing.png).\n")
        # An approved image that is a link, and another version of the cover in the media folder.
        os.symlink("../source/broll/shown.png", piece / "slides/shown.png")
        media = self.root / "media-work" / folder
        media.mkdir(parents=True)
        (media / "cover-instagram.png").write_text("another")
        for name in ("drawing.png", "sheet.png"):
            outside.mkdir(parents=True, exist_ok=True)
            (outside / name).write_text(name)
            os.utime(outside / name, (0, 0))
        self.committed()

        listed, _ = self.cleanup("--list")
        goes, stays = ({str(Path(f).relative_to(piece.resolve())) for f in listed[folder].get(key, ()) if Path(f).is_relative_to(piece.resolve())} for key in ("files", "stays"))
        self.assertEqual((stay & goes, go - goes), (set(), set()))
        self.assertEqual(stays, stay - {"source/broll/shown.png"} | {"cover-instagram.png", "slides/shown.png"})
        self.assertEqual(listed[folder]["not_copied"], [str(piece.resolve() / "cover-instagram.png")])
        self.cleanup("--yes")
        left = self.left(piece)
        self.assertEqual((stay - left, go & left), (set(), set()))
        self.assertEqual(self.left(outside), {"drawing.png"})
        # They may be only in a checkout that will be deleted: the media folder gets each one that is not there.
        self.assertEqual(self.left(media), stay - {"source/broll/shown.png"} | {"cover-instagram.png", "drawing.png", "slides/shown.png"})
        self.assertEqual(((media / "cover-instagram.png").read_text(), (media / "slides/shown.png").read_text()), ("another", "source/broll/shown.png"))

        # The source of a cover is not the cover, nor are the images of a video: without it the recordings wait.
        bare = self.finished("2026-01-02-bare", "instagram", files=("cover-src/cover-photo.png", "slides/a-final.png"))
        (bare / "cover-instagram.png").unlink()
        self.assertIn("no cover was found", self.cleanup("--yes")[0]["2026-01-02-bare"]["material"]["waits"])
        self.assertIn("source/recording/take.mp4", self.left(bare))
        # In any folder, the one that the record gives as its cover is.
        (bare / "piece.md").write_text((bare / "piece.md").read_text().replace("`cover-instagram.png`", "`cover-src/cover-photo.png`"))
        self.cleanup("--yes")
        self.assertNotIn("source/recording/take.mp4", self.left(bare))
        self.assertIn("cover-src/cover-photo.png", self.left(bare))

    def test_a_cover_that_git_has_counts(self):
        folder = self.finished("2026-01-01-kept-cover", "instagram")
        carousel = self.finished("2026-01-02-kept-slides", "instagram", files=("slides/a.png",))
        for name in ("cover-instagram.png", "export/final.mp4", "export/final-instagram-buffer.mp4"):
            (carousel / name).unlink()
        self.committed()
        for name in ("add", "-f", "social/2026-01-01-kept-cover/cover-instagram.png", "social/2026-01-02-kept-slides/slides/a.png"), ("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "y"):
            subprocess.run(["git", *name], cwd=self.root, env=self.env, check=True, capture_output=True)
        rows, _ = self.cleanup("--yes")
        for piece, image in ((folder, "cover-instagram.png"), (carousel, "slides/a.png")):
            self.assertEqual((rows[piece.name]["state"], rows[piece.name]["material"].get("waits")), ("cleaned", None))
            self.assertNotIn("source/recording/take.mp4", self.left(piece))
            self.assertIn(image, self.left(piece))
            # Git has it: the media folder needs no copy.
            self.assertFalse((self.root / "media-work" / piece.name).exists())

    def test_the_copies_of_a_record_agree_on_a_discard(self):
        for name in ("2026-01-01-here", "2026-01-02-there", "2026-01-03-both"):
            self.finished(name, "instagram")
        self.committed()
        other = self.worktree()
        dropped = "## Instagram\n\n- Status: discarded (2026-01-0%s)\n"
        for name, places in (("2026-01-01-here", {self.root: 8}), ("2026-01-02-there", {other: 8}), ("2026-01-03-both", {self.root: 8, other: 9})):
            for where, day in places.items():
                (where / "social" / name / "piece.md").write_text(dropped % day)
        whole = {name: self.left(self.root / "social" / name) for name in ("2026-01-01-here", "2026-01-02-there")}

        rows, _ = self.cleanup("--yes")
        self.assertEqual({k[11:]: r["state"] for k, r in rows.items()}, {"here": "waiting", "there": "waiting", "both": "cleaned"})
        for name, files in whole.items():
            self.assertEqual(self.left(self.root / "social" / name), files)
            for words in ("discarded (2026-01-08)", "scheduled (", str(self.root.resolve() / "social" / name / "piece.md"), str(other / "social" / name / "piece.md")):
                self.assertIn(words, rows[name]["note"])
        self.assertEqual(rows["2026-01-03-both"]["discarded"], "2026-01-09")
        # Nor when the user asks for that piece.
        self.assertEqual(self.cleanup("2026-01-01-here", "--material", "--yes")[0]["2026-01-01-here"]["state"], "waiting")


if __name__ == "__main__":
    unittest.main()
