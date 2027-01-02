"""Offline smoke tests. Run python3 -m unittest discover -s tests from the plugin."""
import cmath
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

PLUGIN = Path(__file__).resolve().parents[1]
SKILLS = PLUGIN / "skills"
EDIT = SKILLS / "edit-short-video/scripts"


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(os.environ, WORKSPACE_ROOT=temp.name, BUFFER_API_KEY="test",
                        BUFFER_STATE_DIR=str(self.root / ".state"), BUFFER_API_URL="http://127.0.0.1:1")
        self.env.pop("BASH_ENV", None)    # it would bring back the variables a test removes

    def config(self, **groups):
        (self.root / "video-assistant.json").write_text(json.dumps(groups))

    def command(self, *args, cwd=None):
        result = subprocess.run(args, cwd=cwd or self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_brand_folder_and_environment(self):
        self.config(paths={"brand": "custom"})
        for brand in ("custom", "override"):
            folder = self.root / brand / "assets/fonts"
            folder.mkdir(parents=True)
            (folder / "fonts.css").touch()
            if brand == "override":
                self.env["BRAND_DIR"] = str(self.root / brand)
            else:
                self.env.pop("BRAND_DIR", None)
            self.command(sys.executable, "-c", """
import runpy, sys
sys.path.insert(0, sys.argv[1])
page = runpy.run_path(sys.argv[1] + '/serve-choice-page.py')
assert page['find_brand_fonts']('.') == sys.argv[2]
""", SKILLS / "analyze-video/scripts", folder)

    def fake_curl(self, source):
        curl = self.root / "curl"
        curl.write_text(f"#!{sys.executable}\nimport sys, os, json, pathlib\n" + source)
        curl.chmod(0o700)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]

    def test_found_from_a_subfolder(self):
        self.config(names={"cut.json": "corte.json"})
        (self.root / ".git").mkdir()
        inner = self.root / "social/piece/edit"
        inner.mkdir(parents=True)
        env = {k: v for k, v in self.env.items() if k != "WORKSPACE_ROOT"}
        run = lambda *args: subprocess.run(args, cwd=inner, env=env, capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(run(sys.executable, SKILLS / "analyze-video/scripts/video_context.py", "name", "cut.json"), "corte.json")
        found = run("node", "--input-type=module", "-e",
                    f"import {{ WORKSPACE }} from {json.dumps((SKILLS / 'buffer-api/scripts/buffer.mjs').as_uri())}; console.log(WORKSPACE)")
        self.assertEqual(Path(found).resolve(), self.root.resolve())
        # run from outside the workspace, a script finds it from the project it is given
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        probe = "import sys; sys.path.insert(0, sys.argv.pop(1)); import video_context; print(video_context.name('cut.json'))"
        other = Path(outside.name) / "other"
        other.mkdir()
        (other / "video-assistant.json").write_text(json.dumps({"names": {"cut.json": "other.json"}}))
        for args, name in (((), "cut.json"), ((inner, "--voice", other), "corte.json"), ((other / "x", "--voice", inner), "cut.json")):
            found = subprocess.run([sys.executable, "-c", probe, SKILLS / "analyze-video/scripts", *args],
                                   cwd=outside.name, env=env, capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(found, name, args)

    def test_public_upload(self):
        self.env.update(BUFFER_R2_BUCKET="test", BUFFER_R2_PUBLIC_URL="https://media.example/",
                        CLOUDFLARE_ACCOUNT_ID="account", CLOUDFLARE_API_TOKEN="test-secret", BUFFER_MEDIA="r2")
        self.fake_curl("""
assert 'test-secret' not in str(sys.argv)
if '-X' in sys.argv:
    assert 'test-secret' in sys.stdin.read() and 'Expect:' in sys.argv and '-K' in sys.argv
    method = sys.argv[sys.argv.index('-X') + 1]
    with open('calls', 'a') as log:
        print(method, file=log)
    print('200', end='')
else:
    print(os.environ['PUBLIC'], end='')
""")
        (self.root / "clip.mp4").write_bytes(b"abc")
        cli = SKILLS / "buffer-api/scripts/buffer.mjs"
        for public in ("403:3", "200:", "200:2", "200:3"):
            self.env["PUBLIC"] = public
            self.command("node", "--input-type=module", "-e", """
import assert from 'node:assert/strict';
const {blobPut} = await import(process.argv[1]);
if (process.env.PUBLIC === '200:3') assert.match(blobPut('clip.mp4'), /^https:/);
else assert.throws(() => blobPut('clip.mp4'), /failed verification/);
""", cli)
            registry = json.loads((self.root / ".state/media.json").read_text())
            self.assertEqual(len(registry["blobs"]), int(public == "200:3"))
        self.assertEqual((self.root / "calls").read_text().split(), ["PUT", "DELETE"] * 3 + ["PUT"])

    def test_audio(self):
        scripts = SKILLS / "find-video-audio/scripts"
        self.config(paths={"sfxPool": "."}, audio={"openverseEnv": "TEST_CREDS"})
        self.command(sys.executable, scripts / "synth-cue.py", "cut", "hit.wav")
        (self.root / "index.json").write_text(json.dumps([dict(file="hit.wav", tags=["dry"], license="CC0")]))
        search = (sys.executable, scripts / "audio-search.py")
        self.fake_curl("""
import shutil
def reply(body, status=200):
    assert sys.argv[sys.argv.index('-w') + 1] == '\\n%{http_code}'
    sys.stdout.write(json.dumps(body) + '\\n' + str(status))
url = sys.argv[-1]
if 'auth_tokens' in url:
    assert 'client_secret=private' in sys.stdin.read() and 'private' not in str(sys.argv)
    status = int(os.environ.get('TOKEN_STATUS', 200))
    reply({"access_token": "sample"} if status == 200 else {"error": "invalid_client"}, status)
elif 'rate_limit' in url:
    assert 'Bearer sample' in sys.stdin.read() and '?nocache=' in url
    reply(dict(requests_this_minute=1, requests_today=1, rate_limit_model='standard',
               verified=os.environ['VERIFIED'] == '1'))
elif 'api.openverse.org' in url:
    assert 'Bearer sample' in sys.stdin.read()
    if os.environ.get('SEARCH_STATUS') == '429':
        reply({"detail": "Request was throttled."}, 429)
    else:
        reply(dict(id=url.split('/')[-2], source='jamendo', title='Song',
              creator='Artist', license='by', license_version='3.0', filetype='mp32',
              license_url='https://creativecommons.org/licenses/by/3.0/',
              url='https://audio.example/song', foreign_landing_url='https://example.org/song'))
elif '-o' in sys.argv:
    shutil.copy('hit.wav', sys.argv[sys.argv.index('-o') + 1])
else:
    print(os.environ.get('PAGE', ''))
""")
        self.assertIn("hit.wav", self.command(*search, "sfx", "dry hit CC0"))
        self.assertEqual(self.command(*search, "credentials"), "anonymous\n")
        self.env["TEST_CREDS"] = '{"client_id":"test","client_secret":"private"}'
        for verified, state in (("0", "unverified standard\n"), ("1", "verified standard\n")):
            self.env["VERIFIED"] = verified
            self.assertEqual(self.command(*search, "credentials"), state)
        setup = subprocess.run([SKILLS / "check-setup/scripts/check-setup.sh"], cwd=self.root, env=self.env,
                               capture_output=True, text=True)
        self.assertRegex(setup.stdout, r"ok +Openverse credentials +verified application \(standard rate limit\)")
        self.env["TOKEN_STATUS"] = "401"
        rejected = subprocess.run([*search, "credentials"], cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn("rejected the credentials (HTTP 401)", rejected.stderr)
        self.assertIn("invalid_client", rejected.stderr)
        del self.env["TOKEN_STATUS"]
        self.env["SEARCH_STATUS"] = "429"
        throttled = subprocess.run([*search, "music", "calm"], cwd=self.root, env=self.env, capture_output=True,
                                   text=True)
        self.assertEqual(throttled.returncode, 1)
        self.assertIn("quota exhausted (HTTP 429)", throttled.stderr)
        self.assertNotIn("rejected", throttled.stderr)
        del self.env["SEARCH_STATUS"]
        uid = "00000000-0000-4000-8000-000000000001"
        self.command(*search, "music", uid, "--download", "tracks")
        receipt = json.loads((self.root / f"tracks/{uid}.license.json").read_text())
        self.assertIn("Artist", receipt["credit"])
        self.assertIn("CC BY 3.0", receipt["credit"])
        self.assertEqual(receipt["source_check"], "unreadable")
        self.assertTrue((self.root / f"tracks/{uid}.mp3").exists())
        self.env["PAGE"] = '<a href="https://creativecommons.org/licenses/by-nc/3.0/">license</a>'
        other = uid[:-1] + "2"
        refused = subprocess.run([*search, "music", other, "--download", "tracks"], cwd=self.root, env=self.env,
                                 capture_output=True, text=True)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("another license", refused.stderr)
        self.assertFalse((self.root / f"tracks/{other}.mp3").exists())
        self.env["PAGE"] = '<a href="https://creativecommons.org/licenses/by/3.0/">license</a>'
        self.assertIn("matches", self.command(*search, "music", other, "--download", "tracks"))
        third = uid[:-1] + "3"
        partial = self.refused(*search, "music", uid, third, "--download", "tracks")
        self.assertIn(f"{uid}: Candidate already exists", partial)
        self.assertIn("1 of 2 not downloaded", partial)
        self.assertTrue((self.root / f"tracks/{third}.mp3").exists())

    def test_examples(self):
        for doc in ["CONVENTIONS.md", "skills/edit-short-video/references/visual-video/json-builder.md"]:
            text = (PLUGIN / doc).read_text()
            json.loads(text.split("```json\n", 1)[1].split("```")[0])

    def test_pages(self):
        for custom in (False, True):
            if custom:
                self.config(names={"script.md": "draft.md", "edit": "post", "script": "draft",
                                   "script-state.json": "state.json"})
            script = self.root / ("draft.md" if custom else "script.md")
            script.write_text("# Test\n## For recording\n| Clip | Part | Speaker | Sentence | How |\n"
                              "|---|---|---|---|---|\n| 01 | Hook | Ann | Hello | Loud |\n"
                              "| 02 | B1 | Tom | Hello Ann | Quiet |\n")
            folder = self.root / ("post/draft" if custom else "edit/script")
            for page in ("review-script", "record-script"):
                self.command(sys.executable, SKILLS / f"write-short-video-script/scripts/{page}.py", self.root)
                html = (folder / f"{page}.html").read_text()
                self.assertIn("Hello Ann", html)
                self.assertIn("Tom", html)
                for js in re.findall(r"<script>(.*?)</script>", html, re.S):
                    (self.root / "page.js").write_text(js)
                    self.command("node", "--check", "page.js")
            self.assertIn("state.json" if custom else "script-state.json", html)
            script.unlink()

    def test_takes_draft_from_camera_files(self):
        piece = self.root / "social/piece"
        rec, analysis, takes = piece / "source/recording", piece / "edit/analysis", piece / "edit/takes"
        for folder in (rec, analysis):
            folder.mkdir(parents=True)
        (piece / "script.md").write_text("# T\n\n## For recording\n\n| Clip | Part | Sentence | How to say it |\n"
                                         "|---|---|---|---|\n| 01 | Hook | The cookie spreads in the oven. | closes |\n"
                                         "| 02 | B1 | Cold butter keeps it thick. | open |\n"
                                         "| 03 | CTA | Follow for more baking tests. | closes |\n"
                                         "| 04 | B2 | Chill the dough for an hour, then bake it hot. | closes |\n")
        files = ["DJI_0001_D.MP4", "DJI_0003_D.MP4", "DJI_0004_D.MP4"]
        for name in files:
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:d=2", "-f", "lavfi",
                            "-i", "anullsrc", "-t", "2", "-shortest", str(rec / name)], check=True)
        said = [(files[0], "Cold butter keeps it thick."), (files[0], "The cookie spreads in the oven."),
                (files[1], "Cold butter keeps it thick"), (files[1], "Oops, let me start again"),
                (files[2], "Chill the dough for an hour."), (files[2], "Chill the dough for an hour,"),
                (files[1], "Then bake it hot."), (files[2], "then bake it hot")]
        (analysis / "takes.json").write_text(json.dumps(
            [dict(file=f, take=n, start=0.2, end=1.5, text=t, words=[]) for n, (f, t) in enumerate(said, 1)]))
        out = self.command(sys.executable, SKILLS / "analyze-video/scripts/choose-takes.py", rec, analysis, takes)
        rows = json.loads((takes / "sentences.json").read_text())
        self.assertEqual([(r["clip"], r["takes"]) for r in rows],
                         [("01", [2]), ("02", [1, 3]), ("04a", [5, 6]), ("04b", [7, 8])])
        self.assertEqual(rows[1]["take_file"], {"3": files[1]})
        self.assertEqual(rows[1]["intonation"], "open")
        self.assertEqual([r["sentence"] for r in rows[2:]], ["Chill the dough for an hour,", "then bake it hot."])
        self.assertEqual(rows[2]["intonation"], "open")
        self.assertNotIn("intonation", rows[3])
        self.assertIn("No take says row 03", out)
        self.assertIn("Matches no row: DJI_0003_D.MP4 take 4", out)

    def test_takes_page(self):
        piece = self.root / "social/piece"
        rec, analysis, takes = piece / "source/recording", piece / "edit/analysis", piece / "edit/takes"
        for folder in (rec, analysis, takes):
            folder.mkdir(parents=True)
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:d=2", "-f", "lavfi", "-i", "anullsrc",
                     "-t", "2", "-shortest", rec / "a.mp4")
        (analysis / "takes.json").write_text(json.dumps(
            [dict(file="a.mp4", take=1, start=0.2, end=1.5, text="Hello </script>", words=[])]))
        run = [sys.executable, SKILLS / "analyze-video/scripts/choose-takes.py", rec, analysis, takes]
        self.command(*run)
        page = (takes / "choose-takes.html").read_text()
        self.assertIn('<html lang="en">', page)
        self.assertIn("How to choose the takes", page)
        self.assertNotIn("{{", page)
        self.assertNotIn("color-scheme: light", page)
        self.config(colors={"background": "#FFFFFF", "accent": "#112233"})
        (takes / "labels.json").write_text(json.dumps({"lang": "es", "take": "Toma", "heading": "Elige las tomas"}))
        self.command(*run)
        page = (takes / "choose-takes.html").read_text()
        for text in ('<html lang="es">', "<span>Toma 1</span>", 'value="Take 1"', "Elige las tomas", "--ds-bg: #FFFFFF",
                     "--ds-accent: #112233", "color-scheme: light", "fill='%23112233'"):
            self.assertIn(text, page)
        for js in re.findall(r"<script>(.*?)</script>", page, re.S):
            (self.root / "page.js").write_text(js)
            self.command("node", "--check", "page.js")
        (takes / "labels.json").write_text(json.dumps({"tkae": "Toma"}))
        result = subprocess.run(run, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown keys tkae", result.stderr)

    def test_settings(self):
        context = SKILLS / "analyze-video/scripts/video_context.py"
        read = """
import sys; sys.path.insert(0, sys.argv[1])
import video_context as w
print(w.language(), "|", w.vocabulary("Tahini"), "|", *w.pitch_range(), "|", w.color("accent"))"""
        for name in ("WHISPER_LANGUAGE", "WHISPER_VOCABULARY", "VOICE_PITCH_RANGE"):
            self.env.pop(name, None)
        read = [sys.executable, "-c", read, context.parent]
        self.assertEqual(self.command(*read).strip(), "auto | Tahini | 60.0 500.0 | #4F8CFF")
        self.config(transcription={"language": "es", "vocabulary": ["Crumb", "biga"], "pitchRange": [80, 300]},
                    colors={"accent": "#E76D34"}, schedule={"timeZone": "Europe/London"})
        self.assertEqual(self.command(*read).strip(), "es | Crumb, biga, Tahini | 80.0 300.0 | #E76D34")
        self.assertEqual(self.command(sys.executable, context, "get", "schedule.timeZone").strip(), "Europe/London")
        self.assertEqual(self.command(sys.executable, context, "get", "flow.reviewSkill").strip(), "")
        self.env.update(WHISPER_LANGUAGE="fr", WHISPER_VOCABULARY="One, Two", VOICE_PITCH_RANGE="70-200")
        self.assertEqual(self.command(*read).strip(), "fr | One, Two, Tahini | 70.0 200.0 | #E76D34")
        for bad in ({"colors": {"accent": "orange"}}, {"colors": {"acent": "#E76D34"}}):
            self.config(**bad)
            self.assertNotEqual(subprocess.run(read, cwd=self.root, env=self.env, capture_output=True).returncode, 0)

    def test_queue_and_zone(self):
        # A stub answers the few queries of a plan: one Instagram channel with two scheduled posts.
        mock = self.root / "mock.mjs"
        mock.write_text("""globalThis.fetch = async (url, options) => {
          const q = JSON.parse(options.body).query, post = id => ({node:{id, status:'scheduled', dueAt:'2027-01-02T12:00:00Z'}});
          return Response.json({data: /posts\\(/.test(q) ? {posts:{edges:[post('a'), post('b')], pageInfo:{hasNextPage:false}}}
            : /channels\\(/.test(q) ? {channels:[{id:'c1', name:'me', service:'instagram', type:'business', isQueuePaused:false}]}
            : /dailyPostingLimits/.test(q) ? {dailyPostingLimits:[]}
            : {account:{id:'1', email:'a@b.c', timezone:'UTC', organizations:[{id:'o1', name:'o'}]}}});};""")
        cli = ["node", "--import", mock, SKILLS / "buffer-api/scripts/buffer.mjs", "post", "create", "--channel", "instagram",
               "--text", "Hi", "--url", "https://example.com/a.jpg", "--at", "2030-01-02 12:00"]
        for name in ("BUFFER_TIMEZONE", "BUFFER_QUEUE_LIMIT"):
            self.env.pop(name, None)
        def run(**schedule):
            self.config(schedule=schedule)
            return subprocess.run(cli, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertIn("schedule.timeZone", run().stderr)
        free, full = run(timeZone="Europe/Madrid", queueLimit=3), run(timeZone="Europe/Madrid", queueLimit=2)
        self.assertNotIn("queue is full", free.stdout, free.stderr)
        self.assertIn("2030-01-02T11:00", free.stdout)
        self.assertIn("queue is full: 2 of 2", full.stdout)
        self.assertEqual(full.returncode, 2)

    def test_analysis_and_launchers(self):
        self.config(names={"takes.json": "attempts.json", "sentences.json": "lines.json",
                           "choose-takes.html": "pick.html", "sounds.json": "audio.json",
                           "choose-sounds.html": "listen.html"},
                    commands={"chrome": "scripts/chrome", "matte": "tool {video} --out {masks}",
                              "transcribe": "tool {audio}"})
        scripts = SKILLS / "analyze-video/scripts"
        (self.root / "attempts.json").write_text("[]")
        self.command(sys.executable, scripts / "choose-takes.py", ".", ".", ".")
        self.assertTrue((self.root / "pick.html").exists())
        self.assertEqual((self.root / "lines.json").read_text(), "[]")
        row = dict(clip="01", time="0", moment="One", on_screen="A", spoken="B",
                   purpose="C", options=[dict(file="cue.wav", note="D")])
        (self.root / "cue.wav").touch()
        (self.root / "audio.json").write_text(json.dumps([row]))
        self.command(sys.executable, SKILLS / "find-video-audio/scripts/choose-sounds.py", ".")
        self.assertTrue((self.root / "listen.html").exists())
        self.assertEqual(self.command(sys.executable, scripts / "video_context.py", "chrome").strip(),
                         str(self.root / "scripts/chrome"))
        self.env.pop("PORTRAIT_MATTE_CMD", None)
        self.command(sys.executable, "-c", """
import sys
sys.path.insert(0, sys.argv[1])
import video_context as w
assert w.matte_args('a b', 'c') == ['tool', 'a b', '--out', 'c']
assert w.command('transcribe') == 'tool {audio}'
""", scripts)

    def test_brand(self):
        self.config(paths={"fonts": "kit/type.css"}, tokens={"--font-text": "--font-body"})
        (self.root / "kit").mkdir()
        (self.root / "kit/type.css").write_text(":root{--font-body:serif}")
        self.env.pop("BRAND_DIR", None)
        self.command(sys.executable, "-c", """
import http.client, json, runpy, sys, threading
from functools import partial
from pathlib import Path
sys.path.insert(0, sys.argv[1])
page = runpy.run_path(sys.argv[1] + '/serve-choice-page.py')
state = Path('rows.json')
state.write_text('[{"clip":"01","takes":[1],"chosen":"Take 1"}]')
handler = partial(page['Handler'], directory='.', state_file=str(state),
                  fonts_dir=page['find_brand_fonts']('.'))
with page['ThreadingHTTPServer'](('127.0.0.1', 0), handler) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = http.client.HTTPConnection(*server.server_address, timeout=3)
    client.request('GET', '/_brand/fonts/fonts.css')
    css = client.getresponse().read()
    assert b'serif' in css and b'--font-text:var(--font-body)' in css
    client.request('GET', '/state')
    assert json.load(client.getresponse()) == {'01':'Take 1'}
    old = '[{"clip":"01","selection":"Pick 1"}]'
    state.write_text(old)
    client.request('POST', '/choose', '{"clip":"01","choice":"Take 2"}')
    assert client.getresponse().status >= 400 and state.read_text() == old
    server.shutdown()
""", SKILLS / "analyze-video/scripts")

    def test_review_page(self):
        review = self.root / "social/2026-01-01-x/edit/tests/review"
        review.mkdir(parents=True)
        picture = ("-f", "lavfi", "-i", "testsrc2=size=180x320:rate=30:duration=5")
        for name, hz in (("a.mp4", 200), ("b.mp4", 300)):
            self.command("ffmpeg", "-v", "error", *picture, "-f", "lavfi", "-i", f"sine=frequency={hz}:duration=5", "-pix_fmt", "yuv420p", "-c:a", "aac", review / name)
        page, levels, script = review / "review.html", review / ".levels", EDIT / "stream_levels.py"
        (review / "labels.json").write_text(json.dumps({"music": "Tune {letter}", "lang": "xx"}))
        self.command(sys.executable, EDIT / "review-page.py", review / "a.mp4", review / "b.mp4", "--title", "Bread </script> & salt")
        text = page.read_text()
        for expected in ("Bread &lt;/script&gt; &amp; salt", "Tune A", "Tune B", '<html lang="xx"', ".player/player.js?v="):
            self.assertIn(expected, text)
        self.assertNotIn("{{", text)
        infos = {info["video"]: (path.parent, info) for path in levels.glob("*/info.json") for info in [json.loads(path.read_text())]}
        self.assertEqual(set(infos), {"a.mp4", "b.mp4"})
        self.assertEqual(infos["a.mp4"][1]["image"], infos["b.mp4"][1]["image"])
        for folder, info in infos.values():
            self.assertEqual({level: (data["pieces"], data["width"], data["height"]) for level, data in info["levels"].items()},
                             {level: (3, 180, 320) for level in ("high", "medium", "light")})
            master = (folder / "master.m3u8").read_text()
            weights = [int(value) for value in re.findall(r",AVERAGE-BANDWIDTH=(\d+)", master)]
            self.assertEqual(weights, sorted(weights, reverse=True))
            self.assertEqual(len(re.findall(r'CODECS="avc1\.64[0-9a-f]{4},mp4a\.40\.2"', master)), 3)
        # The version with another sound has the image of the first one, and its own sound.
        folders = [infos[name][0] for name in ("a.mp4", "b.mp4")]
        for kind, same in (("v", True), ("a", False)):
            sums = {self.command("ffmpeg", "-v", "error", "-i", folder / "high/index.m3u8", "-map", f"0:{kind}", "-c", "copy", "-f", "md5", "-") for folder in folders}
            self.assertEqual(len(sums) == 1, same)

        self.command(sys.executable, "-c", """
import gzip, http.client, json, runpy, sys, threading
from functools import partial
sys.path[:0] = sys.argv[1:3]
import stream_levels
server_script = runpy.run_path(sys.argv[2] + '/serve-choice-page.py')
folder, levels = sys.argv[3:]
with server_script['ThreadingHTTPServer'](('127.0.0.1', 0), partial(server_script['Handler'], directory=folder, default_page='review.html')) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    client = http.client.HTTPConnection(*server.server_address, timeout=3)
    def ask(path, method='GET', body=None, **headers):
        client.request(method, path, body, headers)
        answer = client.getresponse()
        return answer, answer.read()
    page, body = ask('/review.html', **{'Accept-Encoding': 'gzip'})
    assert (page.version, page.headers['Cache-Control'], page.headers['Content-Encoding']) == (11, 'no-cache', 'gzip')
    assert b'<video' in gzip.decompress(body)
    assert ask('/review.html')[1] == gzip.decompress(body)
    for path, kind in (('master.m3u8', 'application/vnd.apple.mpegurl'), ('high/000.m4s', 'video/iso.segment')):
        piece, body = ask(f'/.levels/{levels}/{path}')
        assert piece.status == 200 and piece.headers['Content-Type'] == kind and 'immutable' in piece.headers['Cache-Control']
    part, body = ask('/a.mp4', Range='bytes=0-9')
    assert part.status == 206 and len(body) == 10 and part.headers['Cache-Control'] is None
    assert ask('/.levels/none/master.m3u8')[0].headers['Cache-Control'] is None
    assert ask('/times', 'POST', '{"start": 120}')[0].status == 200
    assert ask('/times', 'POST', '[1]')[0].status == 400
    stream_levels.check('http://%s:%d/' % server.server_address)
    server.shutdown()
""", EDIT, SKILLS / "analyze-video/scripts", review, folders[0].name)
        self.assertEqual([json.loads(line)["start"] for line in (review / "viewing-times.jsonl").read_text().splitlines()], [120])

        # The same render is not encoded again; the next one takes its place.
        made = (folders[0] / "info.json").stat().st_mtime_ns
        self.command(sys.executable, EDIT / "review-page.py", review / "a.mp4")
        self.assertEqual((folders[0] / "info.json").stat().st_mtime_ns, made)
        self.assertFalse(folders[1].exists())
        self.command("ffmpeg", "-v", "error", "-y", *picture, "-vf", "negate", "-pix_fmt", "yuv420p", review / "a.mp4")
        self.command(sys.executable, EDIT / "review-page.py", review / "a.mp4")
        self.assertFalse(folders[0].exists())
        self.assertNotIn("mp4a", next(levels.glob("*/master.m3u8")).read_text())

        # Only the levels go, and only of a review closed long enough ago.
        clean = lambda: self.command(sys.executable, script, "clean")
        clean()
        self.command(sys.executable, script, "close", review)
        clean()
        self.assertTrue(any(levels.glob("*/master.m3u8")))
        old = (levels / "closed").stat().st_mtime - 49 * 3600
        os.utime(levels / "closed", (old, old))
        self.assertIn(str(review), clean())
        self.assertFalse(levels.exists())
        self.assertTrue((review / "a.mp4").exists() and page.exists())
        (review / "labels.json").write_text('{"other": "x"}')
        self.assertIn("unknown keys other", self.refused(sys.executable, EDIT / "review-page.py", review / "a.mp4"))

    def test_visual(self):
        self.config(names={"cut.json": "timeline.json"}, paths={"tokens": "kit.css"},
                    tokens={"--font-text": "--font-body"})
        (self.root / "kit.css").write_text(":root{--font-body:serif}")
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=30", "music.wav")
        out = self.root / "project"
        spec = {"music": "music.wav", "scenes": [{"text": "A < B"}, {"text": "C", "transition": "side"}]}
        for voiced in (False, True):
            if voiced:
                (out / "voice.wav").touch()
                (out / "timeline.json").write_text(json.dumps({"master": "voice.wav", "duration": 5,
                    "segments": [{"words": [{"w": "A", "t0": 0}, {"w": "C", "t0": 3}]}]}))
                spec.update(voice=True, captions=[{"text": "*C*", "start": 3, "duration": 1}])
                for i, scene in enumerate(spec["scenes"]):
                    scene["word"] = i
            (self.root / "spec.json").write_text(json.dumps(spec))
            self.command(sys.executable, EDIT / "build-visual.py", "spec.json", out)
            self.command(sys.executable, EDIT / "verify-scenes.py", out)
            if voiced:
                self.assertIn("<em>C</em>", (out / "index.html").read_text())
            self.assertIn("A &lt; B", (out / "index.html").read_text())
            self.assertIn("var(--font-body)", (out / "assets/brand.css").read_text())

    def test_schedule(self):
        # Simulate a failed publication so sync writes the record without triggering media cleanup.
        mock = self.root / "mock.mjs"
        mock.write_text("""globalThis.fetch = async () => Response.json({data:{post:{
          id:"abc",status:"error",dueAt:"2026-01-02T12:00:00Z",error:{message:"$& offline"}
        }}});""")
        for custom in (False, True):
            if custom:
                self.config(names={"social": "posts", "piece.md": "record.md"},
                            fields={"Status": "State (channel)", "Buffer": "Id", "scheduled": "queued",
                                    "error in Buffer": "failed"})
            record = self.root / ("posts/x/record.md" if custom else "social/x/piece.md")
            record.parent.mkdir(parents=True)
            status = "State (channel): queued" if custom else "Status: scheduled"
            key = "Id" if custom else "Buffer"
            record.write_text(f"# Example\n## Instagram\n- {status} (2026-01-02 12:00, UTC).\n- {key}: abc\n")
            self.command("node", "--import", mock, SKILLS / "schedule-social-piece/scripts/schedule.mjs",
                         "sync", "x", "--write")
            text = record.read_text()
            self.assertIn("State (channel): failed" if custom else "Status: error in Buffer", text)
            self.assertIn("$& offline", text)

    def test_public_text(self):
        script, file = SKILLS / "write-caption/scripts/check-text.py", self.root / "caption.txt"
        kept = "Pan 👩\u200d🍳 ❤\ufe0f 🏴\U000e0067\U000e0062\U000e007f 10\u00a0% می\u200cخواهم"
        file.write_text(f"{kept}\n")
        self.assertEqual(self.command(sys.executable, script, file).strip(), "OK")
        file.write_text(f"{kept}\nhid\u200bden and\u2009thin\u00a0word — dash\n")
        run = lambda *flags: subprocess.run([sys.executable, script, *flags, file], capture_output=True, text=True)
        found = run()
        self.assertEqual((found.returncode, found.stdout.count("caption.txt")), (1, 3))
        self.assertEqual(run("--fix", "--dashes").returncode, 1)
        self.assertEqual(file.read_text(), f"{kept}\nhidden and thin word — dash\n")
        self.assertEqual(run().returncode, 0)

    def test_isolated_tools(self):
        import shutil
        for skill in ("edit-short-video", "design-reel-cover", "check-setup", "find-video-audio",
                      "write-short-video-script"):
            shutil.copytree(SKILLS / skill, self.root / skill, ignore=shutil.ignore_patterns("__pycache__"))
        for script in ("build-cut.py", "review-page.py", "stream_levels.py"):
            self.command(sys.executable, "edit-short-video/scripts/" + script, "--help")
        for script in ("find-video-audio/scripts/choose-sounds.py", "write-short-video-script/scripts/record-script.py",
                       "write-short-video-script/scripts/review-script.py"):
            self.command(sys.executable, script, "--help")
            result = subprocess.run([sys.executable, script, "."], cwd=self.root, env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("install the analyze-video skill", result.stderr)
        self.env["PORTRAIT_MATTE_CMD"] = "matte {video} --out {masks}"
        self.command(sys.executable, "-c", """
import sys
sys.path.insert(0, "edit-short-video/scripts")
from edit_workspace import workspace
assert workspace.matte_args("a b", "c") == ["matte", "a b", "--out", "c"]
""")
        self.env.pop("HYPERFRAMES_CLI", None)
        self.command("bash", "edit-short-video/scripts/verify-hyperframes.sh")
        tools = self.root / "tools"
        tools.mkdir()
        (tools / "sed").symlink_to(shutil.which("sed"))
        self.env["PATH"] = str(tools)
        for script in ("design-reel-cover/scripts/render.sh", "design-reel-cover/scripts/compare.sh",
                       "check-setup/scripts/check-setup.sh", "edit-short-video/scripts/verify-hyperframes.sh"):
            self.command("/bin/bash", script, "--help")

    def test_spaced_root(self):
        root = self.root / "two words"
        (root / "bin").mkdir(parents=True)
        self.env["WORKSPACE_ROOT"] = str(root)
        self.env.pop("HYPERFRAMES_CLI", None)
        version = (EDIT.parent / "assets/hyperframes-verified.txt").read_text().split()[0]
        tool = root / "bin/tool"
        tool.write_text(f'#!/bin/sh\n[ "$1" = "a b" ] && [ "$2" = "--version" ] && echo {version}\n')
        tool.chmod(0o700)
        (root / "video-assistant.json").write_text(json.dumps({"commands": {
            "chrome": "bin/tool", "hyperframes": 'bin/tool "a b"', "transcribe": "bin/tool {audio}"}}))
        scripts = SKILLS / "analyze-video/scripts"
        self.assertEqual(self.command(sys.executable, scripts / "video_context.py", "chrome").strip(), str(tool))
        self.assertIn("verified", self.command("bash", EDIT / "verify-hyperframes.sh"))
        self.command(sys.executable, "-c", """
import shlex, sys
sys.path.insert(0,sys.argv[1])
import video_context as w
assert shlex.split(w.command('transcribe')) == [sys.argv[2], '{audio}']
""", scripts, tool)

    def test_registry(self):
        self.env.pop("BUFFER_STATE_DIR", None)
        self.config(paths={"bufferRegistry": "operations/uploads.json"})
        cli = SKILLS / "buffer-api/scripts/buffer.mjs"
        self.assertEqual(json.loads(self.command("node", cli, "media", "list"))["registry"], "operations/uploads.json")
        self.env["BUFFER_STATE_DIR"] = "cache"
        self.assertEqual(json.loads(self.command("node", cli, "media", "list"))["registry"], "cache/media.json")

    def test_timing_and_fields(self):
        self.config(fields={"open": "Pending"})
        self.command(sys.executable, "-c", """
import runpy, sys
sys.path[:0] = sys.argv[1:]
from script_pages import is_open
assert is_open("PENDING") and is_open("pending")
timing = runpy.run_path(sys.argv[1] + "/build-visual.py")["timing"]
cut = {"segments": [{"words": [{"t0": 0}, {"t0": .1}]}], "duration": 1}
assert timing([{"word": 0}, {"word": 1}], cut) == [0, 0, 30]
try:
    timing([{"word": 0}, {"word": 2}], cut)
except ValueError:
    pass
else:
    raise AssertionError("Expected invalid word index to fail")
""", EDIT, SKILLS / "write-short-video-script/scripts")

    def test_custom_script(self):
        self.config(fields={"For recording": "Recording notes", "Speaker": "Presenter", "Date": "Day"})
        (self.root / "script.md").write_text("# Test\n- Day: 2026-10-10\n## Recording notes\n"
            "| Sentence | Clip | Part | How | Presenter |\n| Hello | 1 | Hook | Fast | Molly |\n| World | 2 | B1 |\n")
        self.command(sys.executable, SKILLS / "write-short-video-script/scripts/review-script.py", ".")
        page = (self.root / "edit/script/review-script.html").read_text()
        for word in ("Molly", "World", "2026-10-10"):
            self.assertIn(word, page)

    def test_kit_and_sound(self):
        self.config(paths={"tokens":"design/tokens.css", "fonts":"fonts/fonts.css"},
                    tokens={"--bg-rgb":[1, 2, 3], "--accent-rgb":[255, 0, 0]})
        for d in ("design", "fonts"):
            (self.root / d).mkdir()
        (self.root / "fonts/fonts.css").write_text(":root{--font-body:serif}")
        (self.root / "design/tokens.css").write_text('@import url("../fonts/fonts.css");')
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=30", "bed.wav")
        (self.root / "spec.json").write_text(json.dumps({"music":"bed.wav",
            "scenes":[{"text":"Blue sky", "emphasis":"sky"}],
            "sounds":[{"file":"bed.wav","scene":1,"duration":0.1,"offset":-1}]}))
        self.command(sys.executable, EDIT / "build-visual.py", "spec.json", "project")
        css = (self.root / "project/assets/brand.css").read_text()
        self.assertNotIn("../fonts", css)
        self.assertIn("--bg-rgb:1,2,3", css)
        page = (self.root / "project/index.html").read_text()
        self.assertNotIn('data-start="-', page)
        self.assertIn("<em>sky</em>", page)
        self.command(sys.executable, EDIT / "verify-scenes.py", "project")

    def test_schedule_inputs(self):
        # Exercise the actual CLI with a stub for its child processes. No network or uploads.
        self.config(names={"export":"delivery", "-archive.mp4":"-backup.mp4", "-light.mp4":"-small.mp4"},
                    fields={"Status":"State", "approved":"ready", "AI":"Synthetic", "yes":"confirmed"})
        folder = self.root / "social/item"
        (folder / "delivery").mkdir(parents=True)
        for suffix in ("backup", "small", "final"):
            (folder / "delivery" / f"item-{suffix}.mp4").touch()
        (folder / "edit").mkdir()
        (folder / "edit/compressed-audio.json").write_text(json.dumps({
            "sha1":"da39a3ee5e6b4b0d3255bfef95601890afd80709", "listened":True, "export":"delivery/item-final.mp4"}))
        (folder / "piece.md").write_text("# Test\n- Synthetic: confirmed.\n## Instagram\n- State: ready.\n- Schedule: 2030-01-02 12:00 (UTC)\n"
                                         "Caption:\n```\nTest\n```\n")
        mock = self.root / "mock.mjs"
        mock.write_text("""import cp from 'node:child_process';
import {syncBuiltinESMExports} from 'node:module';
cp.spawnSync = (cmd, args) => ({status:0, stderr:'', stdout:cmd === 'node' ?
  JSON.stringify(args.includes('queue') ? [{scheduled:process.env.TEST_QUEUE || '3', posts:[]}] : {plan:{ai:args.includes('--ai')}}) : JSON.stringify({format:{duration:2},streams:[{codec_type:'video',r_frame_rate:'30/1'}]})});
syncBuiltinESMExports();""")
        cli = SKILLS / "schedule-social-piece/scripts/schedule.mjs"
        plan = ("node", "--import", mock, cli, "plan", "item", "--now")
        self.assertIn("missing cover-instagram.png", self.refused(*plan))
        record = folder / "piece.md"
        approved = record.read_text()
        record.write_text(approved.replace("Test\n```", "\n```"))
        self.assertIn("missing caption", self.refused(*plan))
        self.assertIsNone(json.loads(self.command(*plan, "--type", "story"))["results"][0]["cover"])
        record.write_text(approved + "## Progress\n- [-] 13 Cover: the user wants none\n")
        result = json.loads(self.command(*plan))["results"][0]
        self.assertTrue(result["plan"]["ai"])
        self.assertTrue(result["video"].endswith("item-final.mp4"))
        self.env["TEST_QUEUE"] = "10/10"
        full = subprocess.run(["node", "--import", mock, cli, "run", "item", "--yes"], cwd=self.root, env=self.env,
                              capture_output=True, text=True)
        self.assertEqual(full.returncode, 2)
        self.assertIn("nothing was prepared or scheduled", full.stderr)

    def refused(self, *args):
        result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stdout + result.stderr

    def with_numpy(self, *args, packages=("numpy",)):
        """Runs a script that needs numpy, or other packages, as its usage line says."""
        if not shutil.which("uv"):
            self.skipTest("uv is not installed")
        self.env.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache/uv"))
        return ("uv", "run", "-q", "--python", "3.11", *(part for name in packages for part in ("--with", name)), "python", *args)

    def beat(self, name, seconds, then="anull", drums=1):
        """Music with a beat at 120 BPM: a kick and a hat, a note on each bar, and a soft chord 30 dB under them in the gaps.
        Without drums, only the chord."""
        kick = "0.8*sin(2*PI*55*t)*exp(-16*mod(t,0.5))*(1+0.5*lt(mod(t,2),0.5))"
        hat, note = "0.2*(2*random(0)-1)*exp(-50*mod(t+0.25,0.5))", "0.2*sin(2*PI*330*t)*exp(-7*mod(t,2))"
        chord = "0.012*(sin(2*PI*110*t)+sin(2*PI*277*t)+sin(2*PI*660*t)+sin(2*PI*1320*t)+sin(2*PI*2640*t))"
        self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='{drums}*({kick}+{hat}+{note})+{chord}':s=48000:d={seconds}", "-af", then,
                     "-ar", "48000", name)

    def clip(self, name, *filters, seconds=3, tone=440):
        self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=#14161c:size=540x960:rate=30:duration={seconds}",
                     "-f", "lavfi", "-i", f"sine=frequency={tone}:duration={seconds}", "-vf", ",".join(filters) or "null",
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", name)

    def test_reading_time(self):
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=30", "bed.wav")
        verify = [sys.executable, EDIT / "verify-scenes.py", "project"]
        for words, fits in ((12, True), (13, False)):
            (self.root / "spec.json").write_text(json.dumps({"music": "bed.wav", "scenes": [{"text": "One idea"}, {"text": " ".join(["word"] * words)}]}))
            self.command(sys.executable, EDIT / "build-visual.py", "spec.json", "project")
            if fits:
                self.command(*verify)
            else:
                self.assertIn("holds up to 12", self.refused(*verify))

    def test_scene_kinds(self):
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:size=800x600", "-frames:v", "1", "shot.png")
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=30", "bed.wav")
        scenes = [{"text": "Before", "kind": "strike", "label": "Three hours"},
                  {"text": "Now", "kind": "check", "items": ["Mix", "Rest"]},
                  {"text": "Water", "kind": "fill", "value": 0.7, "ends": ["Dry", "Wet"]},
                  {"text": "Look", "kind": "zoom", "image": "shot.png", "box": [10, 20, 30, 40]}]
        (self.root / "spec.json").write_text(json.dumps({"music": "bed.wav", "scenes": scenes}))
        self.command(sys.executable, EDIT / "build-visual.py", "spec.json", "project")
        page = (self.root / "project/index.html").read_text()
        for kind in ("strike", "check", "fill", "zoom"):
            self.assertIn(f'data-kind="{kind}"', page)
        self.command(sys.executable, EDIT / "verify-scenes.py", "project")
        for wrong in ({"kind": "fill", "value": 7}, {"kind": "zoom", "image": "shot.png", "box": [80, 0, 30, 40]}):
            (self.root / "spec.json").write_text(json.dumps({"music": "bed.wav", "scenes": [{"text": "Look", **wrong}]}))
            self.assertIn("Scene 1", self.refused(sys.executable, EDIT / "build-visual.py", "spec.json", "wrong"))

    def test_music_reaches_the_end(self):
        check = EDIT / "verify-music-end.py"
        fade = "afade=t=out:st=8:d=2"
        leveled = "loudnorm=I={}:TP=-3:LRA=11,asetnsamples=480"        # loudnorm ends with one block of 3 s, and volume acts on whole blocks
        for level in (-17, -31):                         # alone, and under a voice
            for change, why in ((fade, None), ("anull", "cut, not faded"), ("afade=t=out:st=9.7:d=0.3", "cut, not faded"),
                                ("afade=t=out:st=7.6:d=2", "silence at 9."), (f"volume=0:enable='between(t,8.8,9.1)',{fade}", "silence at 8."),
                                (f"volume=-15dB:enable='lt(t,9)',{fade}", "rises"), (f"volume=-18dB:enable='gte(t,8.8)',{fade}", "falls")):
                with self.subTest(level=level, change=change):
                    self.beat("bed.wav", 10, f"{leveled.format(level)},{change}")
                    run = self.with_numpy(check, "bed.wav")
                    self.assertIn(why, self.refused(*run)) if why else self.command(*run)
        # A last chord that dies away falls fast, but it is not a jump.
        self.beat("bed.wav", 10, f"{leveled.format(-17)},volume='exp(-2.2*max(0,t-8.4))':eval=frame,{fade}", drums=0)
        self.command(*self.with_numpy(check, "bed.wav"))
        # The brand's sound over the end of the music is not a jump; without music under it, what is left is silence.
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=700:duration=0.8", "-af", "afade=t=out:st=0.2:d=0.6", "logo.wav")
        self.config(closing={"sound": "logo.wav"})
        for under, why in ((fade, None), ("volume=0:enable='gte(t,8.7)'", "silence")):
            self.beat("music.wav", 10, f"{leveled.format(-31)},{under}")
            self.command("ffmpeg", "-v", "error", "-y", "-i", "music.wav", "-i", "logo.wav", "-filter_complex",
                         "[1:a]adelay=8700:all=1[l];[0:a][l]amix=inputs=2:duration=first:normalize=0", "closing.wav")
            run = self.with_numpy(check, "closing.wav")
            self.assertIn(why, self.refused(*run)) if why else self.command(*run)
        self.config()
        # The bed of a visual video dies on its last frame, and a track shorter than the piece is not repeated from its start.
        for track, fits in (("long", True), ("short", False)):
            self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=duration={30 if fits else 1}", f"{track}.wav")
            (self.root / "spec.json").write_text(json.dumps({"music": f"{track}.wav", "scenes": [{"text": "One idea"}, {"text": "Its close"}]}))
            build = (sys.executable, EDIT / "build-visual.py", "spec.json", "project")
            if fits:
                self.command(*build)
                self.command(*self.with_numpy(check, "project/assets/music/bed.wav"))
            else:
                self.assertIn("music-loop.py", self.refused(*build))

    def test_music_versions(self):
        # Two whole versions from one render: the image is the same one, copied, and only the music changes.
        tool = EDIT / "music-versions.py"
        page = '<div data-composition-id="main">\n  <audio id="s-cut-1" src="hit.wav" data-start="0"></audio>\n{}</div>\n'
        music = '  <audio id="music" src="assets/music/bed.wav" data-start="1" data-duration="3" data-volume="1"></audio>\n'
        project = self.root / "project"
        project.mkdir()
        (project / "index.html").write_text(page.format(music))
        for name, pitch, length in (("a", 300, 3), ("b", 900, 3), ("short", 900, 2)):
            self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine={pitch}:duration={length}", f"{name}.wav")
        self.command(sys.executable, tool, "strip", "project")
        self.assertEqual((project / "no-music.html").read_text(), page.format(""))
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=216x384:r=30:d=4", "-f", "lavfi", "-i", "sine=100:duration=4",
                     "-pix_fmt", "yuv420p", "-shortest", "render.mp4")
        mix = (sys.executable, tool, "mix", "project", "render.mp4", "review/piece.mp4", "--speed", "1.1")
        self.command(*mix, "--bed", "a.wav", "--bed", "b.wav")
        self.assertFalse((project / "no-music.html").exists())      # `check` fails with two compositions in the project
        versions = [f"review/piece-music-{letter}.mp4" for letter in "ab"]
        image, sound = ([self.command("ffmpeg", "-v", "error", "-i", path, "-map", stream, "-f", "md5", "-") for path in versions]
                        for stream in ("0:v", "0:a"))
        self.assertEqual(image[0], image[1])
        self.assertNotEqual(sound[0], sound[1])
        for path in versions:
            self.assertAlmostEqual(float(self.command("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path)), 4 / 1.1, delta=0.1)
        # Another bed needs no other render; one shorter than its place, or a composition that changed, does not pass.
        self.command(*mix, "--bed", "b.wav")
        self.assertIn("its place 3 s", self.refused(*mix, "--bed", "short.wav"))
        (project / "index.html").write_text(page.format(music).replace("hit.wav", "tap.wav"))
        self.assertIn("run strip and render it again", self.refused(*mix, "--bed", "a.wav"))
        self.command(sys.executable, tool, "strip", "project")
        os.utime(self.root / "render.mp4", (1, 1))
        self.assertIn("older than no-music.html", self.refused(*mix, "--bed", "a.wav"))

    def test_looped_music_fades_once(self):
        # The loop leaves the final fade to the mix: two fades one over the other would end before the piece.
        self.beat("song.wav", 9)
        loop = SKILLS / "find-video-audio/scripts/music-loop.py"
        report = json.loads(self.command(*self.with_numpy("-I", loop, "song.wav", "--bpm", "120", "--length", "14", "--out", "bed.wav",
                                                          packages=("librosa", "soundfile"))))
        self.assertGreater(report["repeats"], 0)
        check = EDIT / "verify-music-end.py"
        self.assertIn("cut, not faded", self.refused(*self.with_numpy(check, "bed.wav")))
        (self.root / "spec.json").write_text(json.dumps({"music": "bed.wav", "lufs": -31, "scenes": [{"text": "One idea"}, {"text": "Its close"}]}))
        self.command(sys.executable, EDIT / "build-visual.py", "spec.json", "project")
        self.command(*self.with_numpy(check, "project/assets/music/bed.wav"))

    def test_cutout_edge(self):
        # A white person on black who moves; an ear that shows in a single frame is the jump.
        person = "drawbox=x=250:y=200:w=200:h=760:color=white:t=fill"
        ear = "drawbox=x=450:y=300:w=30:h=40:color=white:t=fill:enable='eq(n,7)'"
        move = "crop=540:960:20+2*n:0"
        for name, drawn in (("steady", (person, move)), ("blinks", (person, ear, move))):
            self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:size=540x960:rate=30:duration=0.5", "-f", "lavfi",
                         "-i", "color=black:size=700x960:rate=30:duration=0.5", "-filter_complex",
                         f"[1:v]{','.join(drawn)},format=gray[m];[0:v][m]alphamerge", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", f"{name}.webm")
        check = EDIT / "check-cutout.py"
        self.command(*self.with_numpy(check, "steady.webm"))
        self.assertIn("frame 7", self.refused(*self.with_numpy(check, "blinks.webm")))
        self.assertIn("16 px or more", self.refused(*self.with_numpy(check, "steady.webm", "--box", "250,200,8,300")))
        # A matte command that loses half of the person in one frame: the cutout keeps its frames and does not blink.
        matte = self.root / "matte.py"
        matte.write_text("""import subprocess, sys
lost = "drawbox=x=iw/2:y=0:w=iw/2:h=ih:color=black:t=fill:enable='eq(n,3)'"
subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-vf", "format=gray," + lost, sys.argv[2] + "/m_%05d.png"], check=True)
""")
        self.env["PORTRAIT_MATTE_CMD"] = f"{sys.executable} {matte}"
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:size=700x960:rate=30:duration=0.4", "-vf", f"{person},{move}",
                     "-pix_fmt", "yuv420p", "take.mp4")
        self.command(sys.executable, EDIT / "cutout.py", "take.mp4", "cutout.webm", "--engine", "command")
        self.assertIn("12 frames", self.command(*self.with_numpy(check, "cutout.webm")))

    def test_compare_renders(self):
        box = "drawbox=x=100:y=300:w=200:h=100:color=white:t=fill"
        self.clip("review.mp4", box)
        self.clip("same.mp4", box)
        self.clip("moved.mp4", box.replace("y=300", "y=600") + ":enable='gte(t,1)'")
        compare = EDIT / "compare-renders.py"
        self.assertEqual(self.command(*self.with_numpy(compare, "review.mp4", "same.mp4")).strip(), "Equal")
        self.assertIn("picture", self.refused(*self.with_numpy(compare, "review.mp4", "moved.mp4")))
        # Another color of the same brightness and another sound at the same level are changes; a harder encode is not.
        red = box.replace("white", "red")
        self.clip("red.mp4", red)
        self.clip("hue.mp4", red, "hue=h=90")
        self.clip("other.mp4", red, tone=880)
        self.command("ffmpeg", "-v", "error", "-i", "red.mp4", "-c:v", "libx264", "-crf", "34", "-c:a", "aac", "-b:a", "64k", "small.mp4")
        self.assertEqual(self.command(*self.with_numpy(compare, "red.mp4", "small.mp4")).strip(), "Equal")
        hue = self.refused(*self.with_numpy(compare, "red.mp4", "hue.mp4"))
        self.assertRegex(hue, r"- (color|picture), 0\.0 to 3\.0 s")
        self.assertNotIn("audio", hue)
        other = self.refused(*self.with_numpy(compare, "red.mp4", "other.mp4"))
        self.assertRegex(other, r"- audio, 0\.0 to 3\.0 s: another sound")
        self.assertNotRegex(other, "color|picture")

    def test_new_hyperframes(self):
        # A HyperFrames that answers with a new version; only its frames, its check and its render change per case.
        if not shutil.which("uv"):
            self.skipTest("uv is not installed")
        self.env.setdefault("UV_CACHE_DIR", str(Path.home() / ".cache/uv"))
        shutil.copytree(EDIT.parent, self.root / "edit-short-video", ignore=shutil.ignore_patterns("__pycache__"))
        state = self.root / "edit-short-video/assets/hyperframes-verified.txt"
        verified, tools = state.read_text(), self.root / "bin"
        tools.mkdir()
        self.clip("render.mp4", "noise=alls=20:allf=t", seconds=4)
        for color in ("gray", "red"):
            self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={color}:size=90x160", "-frames:v", "1", f"{color}.png")
        for name, script in {
                "npx": 'shift 2; COLOR=gray; . "$ROOT/bin/hyperframes"',
                "curl": 'while [ "$1" != -o ]; do shift; done; : > "$2"',
                "hyperframes": """last() { for last; do :; done; }; last "$@"
case "$1" in
  --version) echo 99.0.0 ;;
  snapshot) mkdir -p "$last"; cp "$ROOT/${COLOR:-gray}.png" "$last/frame-1.png" ;;
  check) echo "{\\"lint\\":{\\"errorCount\\":${ERRORS:-0}}}" ;;
  render) [ -z "${NO_RENDER:-}" ] && cp "$ROOT/render.mp4" "$last" ;;
esac"""}.items():
            (tools / name).write_text(f"#!/bin/sh\n{script}\n")
            (tools / name).chmod(0o700)
        self.env.update(ROOT=str(self.root), PATH=f"{tools}{os.pathsep}{os.environ['PATH']}", HYPERFRAMES_CLI="hyperframes", TMPDIR=str(self.root))

        def verify(*args, **case):
            done = subprocess.run(["bash", "edit-short-video/scripts/verify-hyperframes.sh", *args], cwd=self.root,
                                  env={**self.env, **case}, capture_output=True, text=True)
            return done.returncode, done.stdout + done.stderr

        # Looking at the frames never records a version whose check or render fails.
        for case in ({"ERRORS": "3"}, {"NO_RENDER": "1"}):
            for args in (("--accept",), ()):
                code, said = verify(*args, COLOR="red", **case)
                self.assertEqual((code, state.read_text()), (1, verified), said)
                self.assertIn("FAIL", said)
        code, said = verify(COLOR="red")
        self.assertEqual((code, state.read_text()), (2, verified), said)
        self.assertIn("passes its check and its render", said)
        self.assertEqual(verify("--acept", COLOR="red")[0], 3)
        code, said = verify("--accept", COLOR="red")
        self.assertEqual((code, state.read_text().split()[0]), (0, "99.0.0"), said)
        state.write_text(verified)
        self.assertEqual((verify()[0], state.read_text().split()[0]), (0, "99.0.0"))

    def test_setup_says_what_it_did_not_check(self):
        # Every tool is there, so the only thing left is what the script did not run.
        tools = self.root / "bin"
        tools.mkdir()
        for name, script in {"uv": "echo uv", "codex": ":", "cwebp": ":", "fdkaac": ":", "chrome": ":", "npx": "echo 1.0.0",
                             "ffprobe": ":", "node": 'if [ "$1" = -p ]; then echo 22; else echo v22.0.0; fi',
                             "ffmpeg": 'echo " V libx264 x"; echo " A aac x"; echo " V libvpx-vp9 x"; echo " A libfdk_aac x"'}.items():
            (tools / name).write_text(f"#!/bin/sh\n{script}\n")
            (tools / name).chmod(0o700)
        self.env.update(PATH=f"{tools}{os.pathsep}{os.environ['PATH']}", CHROME_BIN=str(tools / "chrome"))
        self.env.pop("HYPERFRAMES_CLI", None)
        setup = lambda *args: subprocess.run([SKILLS / "check-setup/scripts/check-setup.sh", *args], cwd=self.root, env=self.env,
                                             capture_output=True, text=True).stdout
        self.assertRegex(setup(), r"UNCHECKED +edit-short-video +not checked: HyperFrames")
        self.assertRegex(setup("--hyperframes"), r"ready +edit-short-video")

    def test_closing(self):
        self.command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "logo.wav")
        self.clip("good.mp4", "drawbox=x=100:y=300:w=200:h=100:color=white:t=fill")
        self.clip("bad.mp4", "drawbox=x=100:y=340:w=200:h=100:color=white:t=fill", tone=900)
        verify = EDIT / "verify-closing.py"
        self.assertIn("nothing to check", self.command(*self.with_numpy(verify, "good.mp4")))
        self.config(closing={"box": [200, 600, 400, 200], "sound": "logo.wav"})
        self.assertEqual(self.command(*self.with_numpy(verify, "good.mp4")).count("ok  "), 2)
        self.assertEqual(self.refused(*self.with_numpy(verify, "bad.mp4")).count("FAIL"), 2)

    def test_audio_was_heard(self):
        test = [sys.executable, EDIT / "compressed-audio-test.py", "piece"]
        (self.root / "piece/export").mkdir(parents=True)
        (self.root / "piece/edit").mkdir()
        video, state = self.root / "piece/export/final.mp4", self.root / "piece/edit/compressed-audio.json"
        video.write_bytes(b"one")
        self.assertIn("run the test first", self.refused(*test, "--check"))
        state.write_text(json.dumps({"export": "export/final.mp4", "sha1": hashlib.sha1(b"one").hexdigest(), "listened": None}))
        self.assertIn("has not listened", self.refused(*test, "--check"))
        self.command(*test, "--listened")
        self.command(*test, "--check")
        video.write_bytes(b"two")
        self.assertIn("changed after the test", self.refused(*test, "--check"))

    def test_audio_accepted_by_measurements(self):
        """Without a listening the figures decide, and the record never says that somebody heard it."""
        def tone(name, *more):
            self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=size=90x160:rate=30:duration=4", "-f", "lavfi", "-i",
                         "sine=frequency=300:duration=4,volume=0.5", *more, "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", name)
        for folder in ("export", "edit/tests"):
            (self.root / "piece" / folder).mkdir(parents=True)
        tone("piece/export/final.mp4")
        said = self.root / "said.json"
        said.write_text(json.dumps({"segments": [{"text": "bread", "start": 0, "end": 2, "words": [
            {"word": w, "start": i / 4, "end": i / 4 + .2} for i, w in enumerate("bread rises slowly in a cold bowl overnight".split())]}]}))
        self.env["TRANSCRIBE_COMMAND"] = f"python3 -c 'print(open(\"{said}\").read())'"
        test, state = [sys.executable, EDIT / "compressed-audio-test.py", "piece"], self.root / "piece/edit/compressed-audio.json"
        sha = hashlib.sha1((self.root / "piece/export/final.mp4").read_bytes()).hexdigest()
        untested = json.dumps({"exports": {"export/final.mp4": {"sha1": sha, "files": ["edit/tests/low.mp4"], "listened": None}}})
        state.write_text(untested)

        tone("piece/edit/tests/low.mp4", "-af", "volume=enable='between(t,2,3)':volume=0.05")
        self.assertRegex(self.refused(*test, "--measured"), "not accepted: .*level changes at second 2")
        self.assertIn("has not listened", self.refused(*test, "--check"))

        for part in (True, {"date": "2026-01-02"}, {"measures": {"words": 8}}):
            state.write_text(json.dumps({"exports": {"export/final.mp4": {"sha1": sha, "listened": None, "measured": part}}}))
            self.assertIn("has not listened", self.refused(*test, "--check"))
        for measures in ({}, {"words": None, "files": []}, {"words": True}):
            state.write_text(json.dumps({"exports": {"export/final.mp4": {"sha1": sha, "listened": None, "measured": {"date": "2026-01-02", "measures": measures}}}}))
            self.assertIn("without a single measure", self.refused(*test, "--check"), measures)
        state.write_text(untested)

        tone("piece/edit/tests/low.mp4", "-b:a", "48k")
        self.assertIn("not by ear", self.command(*test, "--measured"))
        self.assertIn("nobody has listened", self.command(*test, "--check"))
        kept = json.loads(state.read_text())["exports"]["export/final.mp4"]
        self.assertIsNone(kept["listened"])
        self.assertEqual(set(kept["measured"]), {"date", "measures"})
        self.assertEqual((kept["measured"]["measures"]["words"], kept["measured"]["measures"]["files"][0]["words"]), (8, 1.0))

        # Without any sound there is nothing to measure.
        tone("piece/export/final.mp4", "-af", "volume=0")
        shutil.copy(self.root / "piece/export/final.mp4", self.root / "piece/edit/tests/low.mp4")
        state.write_text(untested.replace(sha, hashlib.sha1((self.root / "piece/export/final.mp4").read_bytes()).hexdigest()))
        self.assertIn("no sound", self.refused(*test, "--measured"))
        self.assertNotIn("measured", state.read_text())

    def test_double_image(self):
        """A clean cut between two screens passes; a fade shows both at once and has to be asked for by the piece."""
        check = EDIT / "check-screen-changes.py"
        screens = [f"color=#14161c:size=540x960:rate=30:duration=2,format=yuv420p,drawgrid=w={w}:h={h}:t=8:color={c}"
                   for w, h, c in ((90, 170, "white"), (130, 110, "orange"))]
        def video(name, join):
            self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", screens[0], "-f", "lavfi", "-i", screens[1],
                         "-filter_complex", join, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", name)
        video("cut.mp4", "[0][1]concat=n=2")
        video("fade.mp4", "[0][1]xfade=transition=fade:duration=0.4:offset=1.6")
        self.assertIn("no double image", self.command(*self.with_numpy(check, "cut.mp4")))
        self.assertIn("two screens at once", self.refused(*self.with_numpy(check, "fade.mp4")))
        # Mostly empty screens: only the drawing in the middle changes.
        screens[:] = [f"color=#14161c:size=540x960:rate=30:duration=0.03,format=yuv420p,geq=lum='if(between(Y,{top},{top}+130)*gt(sin(X/{x})*sin(Y/{y}),0.2),230,24)'"
                      ":cb=128:cr=128,loop=59:1" for top, x, y in ((380, 9, 12), (460, 17, 7))]
        video("small-cut.mp4", "[0][1]concat=n=2")
        video("small-fade.mp4", "[0][1]xfade=transition=fade:duration=0.4:offset=1.6")
        self.command(*self.with_numpy(check, "small-cut.mp4"))
        self.assertIn("two screens at once", self.refused(*self.with_numpy(check, "small-fade.mp4")))
        for reason in ("the series intro dissolves over the shot", "", None, False):
            (self.root / "overlaps.json").write_text(json.dumps([{"start": 1.5, "end": 2.1, "reason": reason}]))
            run = self.with_numpy(check, "fade.mp4", "--overlaps", "overlaps.json")
            self.assertIn("series intro", self.command(*run)) if reason else self.assertIn("needs start", self.refused(*run))

    def test_another_brand(self):
        """What a piece must not carry comes from what each workspace declares, and the brand a piece is about is expected."""
        def notes(name, tones, shape):
            at = lambda f, start: f"if(gte(t,{start}),exp(-4*(t-{start}))*({shape.format(f=f)}),0)"
            self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc='0.4*({at(tones[0], 0)}+{at(tones[1], 0.25)})':d=1.2:s=44100", name)
        rich = "sin(2*PI*{f}*t)+0.3*sin(4*PI*{f}*t)"
        for folder in ("other/sounds", "social/item/edit/project"):
            (self.root / folder).mkdir(parents=True)
        page, record = self.root / "social/item/edit/project/index.html", self.root / "social/item/piece.md"
        record.write_text("# Item\n- Status: draft\n")
        notes("other/sounds/sting.wav", (523, 784), rich)
        notes("social/item/edit/project/same.wav", (523, 784), "sin(2*PI*{f}*t)")
        notes("social/item/edit/project/own.wav", (440, 330), rich)
        (self.root / "other/video-assistant.json").write_text(json.dumps({"identity": {"name": "Rye & Co", "sounds": ["sounds"], "colors": ["#4285F4"]}}))
        check = self.with_numpy(EDIT / "check-brand.py", "social/item")
        page.write_text('<style>b{color:#4286F2}</style><audio src="same.wav"></audio>')
        self.assertIn("nothing to compare with", self.command(*check))

        self.config(identity={"name": "Crumb Theory", "colors": ["#E76D34"], "others": ["other", {"name": "Crumb Theory", "colors": ["#4285F4"]}]})
        said = self.refused(*check)
        self.assertRegex(said, "same.wav sounds like Rye & Co")
        self.assertRegex(said, "#4286F2 in .* is a color of Rye & Co")
        record.write_text("# Item\n- Status: draft\n- Brands: Rye & Co\n")
        self.assertIn("the piece is about Rye & Co", self.command(*check))
        for folder, here in (("social/item", "."), ("social/item/edit/project", "."), ("social/item/edit", "project")):
            self.assertIn("the piece is about Rye & Co", self.command(*check[:-1], here, cwd=self.root / folder))
        record.write_text("# Item\n")
        page.write_text('<style>b{color:#E76D34;background:#222}</style><audio src="own.wav"></audio>')
        self.assertIn("none of another brand", self.command(*check))
        # An icon as build-visual.py writes it, and what only looks like a color: a number of five digits and an entity.
        outline = "M10 10" + "".join(f"L{n * 7 % 90} {n * 13 % 90}" for n in range(20)) + "Z"
        for file in ("other/sounds/mark.svg", "social/item/edit/project/s1.svg"):
            (self.root / file).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 99 99"><path d="{outline}"/></svg>')
        (self.root / "other/video-assistant.json").write_text(json.dumps({"identity": {"name": "Rye & Co", "logos": ["sounds/mark.svg"], "colors": ["#4285F4", "#8217"]}}))
        page.write_text('<b>Order #88221, it&#8217;s ready</b>')
        self.assertIn("none of another brand", self.command(*check))
        page.write_text('<div style="mask-image:url(&quot;s1.svg&quot;)"></div>')
        self.assertIn("s1.svg is the logo of Rye & Co", self.refused(*check))
        self.config(identity={"name": "Crumb Theory", "others": ["missing"]})
        self.assertIn("UNREAD missing", self.refused(*check))

    def test_names_said_in_one_go(self):
        check = SKILLS / "analyze-video/scripts/check-names.py"
        (self.root / "words.json").write_text(json.dumps([{"word": w, "start": a, "end": b} for w, a, b in
                                                          (("Try", 0, .4), ("Crumb", .5, 1), ("Theory.", 1, 1.6), ("Now", 1.8, 2.4))]))
        for name, quiet in (("joined.wav", "between(t,1.65,1.75)"), ("paused.wav", "between(t,0.95,1.06)")):
            self.command("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=180:duration=2.5", "-af", f"volume=enable='{quiet}':volume=0", name)
        self.config(transcription={"vocabulary": ["Crumb Theory", "biga"]})
        self.assertIn("Crumb Theory", self.command(*self.with_numpy(check, "joined.wav", "words.json")))
        self.assertRegex(self.refused(*self.with_numpy(check, "paused.wav", "words.json")), r"Crumb Theory, a pause of 0\.\d+ s inside")
        self.assertIn("none of the names", self.refused(*self.with_numpy(check, "joined.wav", "words.json", "--names", "Sourdough")))
        # A name that starts with another one is checked whole, and the words can come from the cut of the voice.
        self.assertRegex(self.refused(*self.with_numpy(check, "paused.wav", "words.json", "--names", "Crumb, Crumb Theory")), "Crumb Theory, a pause")
        (self.root / "source/recording").mkdir(parents=True)
        shutil.copy(self.root / "paused.wav", self.root / "source/recording")
        (self.root / "cuts.json").write_text(json.dumps({"file": "paused.wav", "segments": [{"start": 0, "end": 2.5}]}))
        self.command(sys.executable, EDIT / "build-cut.py", "single", ".", "cuts.json", "--voice-only", "--words", "words.json")
        self.assertRegex(self.refused(*self.with_numpy(check, "edit/project/voice.wav", "edit/project/cut.json")), "Crumb Theory, a pause")

    def test_hook_list_and_presenter(self):
        (self.root / "script.md").write_text("# Test\n- Hook: B2 Direct promise: \"Bread in one bowl.\"\n## For recording\n"
            "| Sentence | Clip | Part | How | Presenter |\n|---|---|---|---|---|\n| Bread in one bowl. | 1 | Hook | Calm | Robin |\n")
        (self.root / "hooks.md").write_text("## Alternatives\n\n1. ★ **\"Bread in one bowl.\"** 15/16\n   - Template: B2 Direct promise\n"
            "   - First frame: the bowl\n   - On-screen text: One bowl\n   - Points: clear and specific\n\n"
            "2. **\"Stop kneading.\"** 13/16\n   - Template: C2 Common mistake\n   - First frame: hands\n")
        pages = SKILLS / "write-short-video-script/scripts"
        self.assertEqual(self.command(sys.executable, "-c", """
import sys; sys.path.insert(0, sys.argv[1])
from script_pages import listed_hooks
print([(h["id"], h["recommended"], h["score"], h["line"], h["template"]) for h in listed_hooks(open("hooks.md").read())])""", pages).strip(),
            "[('1', True, '15', 'Bread in one bowl.', 'B2 Direct promise'), ('2', False, '13', 'Stop kneading.', 'C2 Common mistake')]")
        self.command(sys.executable, pages / "review-script.py", ".")
        page = (self.root / "edit/script/review-script.html").read_text()
        for text in ("Robin", "Stop kneading.", "One bowl"):
            self.assertIn(text, page)
        # The table of recommend-video-hook, with its columns in any order and in the user's language, and the one of older files.
        for column, key in (("What they get", "gets"), ("The question it leaves", "question")):
            self.config(fields={"Type": "Tipo", "First frame": "Primer frame", column: "La columna", "Score": "Puntos"})
            (self.root / "hooks.md").write_text("- Status: chosen 2\n\n## Alternatives\n\n| # | Hook | Tipo | Primer frame | La columna | Puntos |\n|---|---|---|---|---|---|\n"
                "| 1 ★ | **\"Bread in one bowl.\"** / Ready in 1/2 hour | B2 Direct promise | the bowl | One bowl | 14/16 |\n"
                "| 2 | **\"Stop kneading.\"** | C2 Common mistake | hands | What then? | 13/16 |\n\n## 1. Bread in one bowl.\n\n- Why this one: it gives it whole\n")
            self.assertEqual(self.command(sys.executable, "-c", """
import sys; sys.path.insert(0, sys.argv[1])
from script_pages import LABELS, parse_hooks
chosen, rounds, hooks = parse_hooks("hooks.md", LABELS)
print(chosen, rounds[0]["count"], [[h.get(k, "") for k in ("id", "recommended", "line", "second", "template", "frame0", "%s", "score", "why")] for h in hooks])""" % key, pages).strip(),
                "2 2 [['1', True, 'Bread in one bowl.', 'Ready in 1/2 hour', 'B2 Direct promise', 'the bowl', 'One bowl', '14', 'it gives it whole'], "
                "['2', False, 'Stop kneading.', '', 'C2 Common mistake', 'hands', 'What then?', '13', '']]")

    def review_data(self):
        """What the review page of the piece in the root shows, after checking that its script parses."""
        self.command(sys.executable, SKILLS / "write-short-video-script/scripts/review-script.py", ".")
        page = (self.root / "edit/script/review-script.html").read_text()
        (self.root / "page.js").write_text(re.findall(r"<script>(.*?)</script>", page, re.S)[-1])
        self.command("node", "--check", "page.js")
        return json.JSONDecoder().raw_decode(page, page.index("const SCRIPT_DATA = ") + len("const SCRIPT_DATA = "))[0], page

    def test_script_blocks_and_publication(self):
        script = ("# Test\n## Hook\n- Hook: C3 Warning: \"Your loaf is raw\"\n- Second line: \"in the middle.\"\n## Unified script\n"
                  "**1. The warning**\n- On-screen text: Your loaf is raw / in the middle.\n- On screen: the loaf\n"
                  "**2. The recipe**\n- On-screen text: Copy this.\n- On screen: the card:\n\n  ```\n  ## Bake\n  Say: 40 minutes at <200>.\n\n  Do not open it.\n  ```\n")
        (self.root / "script.md").write_text(script)
        data, _ = self.review_data()
        self.assertEqual([b["blocks"] for b in data["beats"]], [[], ["## Bake\nSay: 40 minutes at <200>.\n\nDo not open it."]])
        self.assertEqual((data["beats"][1]["say"], data["hook_beat"]), ("", 0))
        self.assertEqual((data["captions"], data["youtube_title"], data["publication_date"], data["changes"]), ([], [], [], {}))
        # The record of the piece: each different caption once, with its channels, and the title.
        piece = ("# Test\n## Cover\n- Title: no\n## Instagram\n- Status: draft\n\nCaption (not approved):\n\n```\nOne.\n\n#bread\n```\n- Schedule: Friday 15:00\n"
                 "## TikTok\n- Schedule: Friday 15:00\n\nCaption:\n\n```\nOne.\n\n#bread\n```\n## YouTube\n- Schedule:\n- Title: Bake it through\n- Caption: the same\n")
        (self.root / "piece.md").write_text(piece)
        data, _ = self.review_data()
        self.assertEqual(data["captions"], [{"channels": "Instagram · TikTok", "parts": [{"block": True, "text": "One.\n\n#bread"}]}])
        self.assertEqual(data["youtube_title"], [{"block": False, "text": "Bake it through"}])
        self.assertEqual(data["publication_date"], [{"block": False, "text": "Friday 15:00"}])
        (self.root / "piece.md").write_text(piece.replace("- Schedule:\n", "- Schedule: Saturday\n"))
        self.assertEqual([p["text"] for p in self.review_data()[0]["publication_date"]], ["Instagram · TikTok: Friday 15:00", "YouTube: Saturday"])
        # What script.md says wins, with its headings in the user's language.
        self.config(fields={"Proposed caption": "Pie", "Changes": "Lo que cambia"})
        (self.root / "script.md").write_text(script + "## Pie\n```\nTwo.\n\nThree.\n```\n## YouTube title\nRaw inside\n## Date\nFriday\n\nThe first free day.\n"
            "## Lo que cambia\nThe rest is the same.\n\n| Where | Before | Now |\n|---|---|---|\n| Caption | One. | **Two.** |\n")
        data, _ = self.review_data()
        self.assertEqual(data["captions"], [{"channels": "", "parts": [{"block": True, "text": "Two.\n\nThree."}]}])
        self.assertEqual([[p["text"] for p in data[k]] for k in ("youtube_title", "publication_date")], [["Raw inside"], ["Friday", "The first free day."]])
        self.assertEqual(data["changes"], {"notes": [{"block": False, "text": "The rest is the same."}], "headers": ["Where", "Before", "Now"], "rows": [["Caption", "One.", "Two."]]})

    def test_recommended_is_not_chosen(self):
        (self.root / "script.md").write_text("# Test\n## Unified script\n**1. Hook (0 to 3 s)**\n- On-screen text: Bread in one bowl.\n")
        table = "## Alternatives\n\n| # | Hook | Type | Why |\n|---|---|---|---|\n| 1 ★ | **\"Bread in one bowl.\"** | B2 | clear |\n| 2 | **\"Stop kneading.\"** | C2 | short |\n"
        (self.root / "hooks.md").write_text(table)
        state = self.root / "edit/script/script-state.json"
        data, _ = self.review_data()
        self.assertEqual((data["original_id"], data["chosen_id"], data["hook_beat"], [h["why"] for h in data["hooks"]]), ("1", "", 0, ["clear", "short"]))
        row = json.loads(state.read_text())[0]
        self.assertNotIn("chosen", row)
        # A pick stays when the page is built again; the favorite of a file from before "decided" is not a pick.
        state.write_text(json.dumps([dict(row, chosen="1")]))
        self.assertEqual(self.review_data()[0]["chosen_id"], "1")
        state.write_text(json.dumps([{"clip": "hook", "favorite": "1", "chosen": "1", "hooks": row["hooks"]}]))
        self.assertEqual(self.review_data()[0]["chosen_id"], "")
        (self.root / "hooks.md").write_text("- Status: chosen 2\n\n" + table)
        self.assertEqual(self.review_data()[0]["chosen_id"], "2")

    def test_shared_script_labels(self):
        (self.root / "script.md").write_text("# Test\n")
        (self.root / "labels").mkdir()
        (self.root / "labels/script.json").write_text(json.dumps({"lang": "es", "review_heading": "Guion", "copy_choice": "Copiar"}))
        self.config(paths={"scriptLabels": "labels/script.json"})
        _, page = self.review_data()
        for text in ('lang="es"', "Guion", "Copiar"):
            self.assertIn(text, page)
        (self.root / "edit/script/labels.json").write_text(json.dumps({"review_heading": "Este guion"}))
        _, page = self.review_data()
        self.assertIn("Este guion", page)
        self.assertIn("Copiar", page)
        # A key the pages do not use is ignored with a warning, never an error.
        (self.root / "edit/script/labels.json").write_text(json.dumps({"review_heading": "Este guion", "old_key": "Texto"}))
        run = subprocess.run([sys.executable, SKILLS / "write-short-video-script/scripts/review-script.py", "."],
                             cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("old_key", run.stderr)

    def test_recording_page_marks_only_what_is_open(self):
        (self.root / "script.md").write_text("# T\n## For recording\n| Clip | Part | Sentence | How to say it |\n|---|---|---|---|\n"
            "| 01 | Hook | Cold butter. | Calm; closes. |\n| 02 | B1 | And then | open, slower |\n| 03 | B2 | It holds. | closes |\n")
        scripts = SKILLS / "write-short-video-script/scripts"
        self.command(sys.executable, scripts / "record-script.py", ".")
        page = self.root / "edit/script/record-script.html"
        self.assertNotIn('href="review-script.html"', page.read_text())
        self.command(sys.executable, scripts / "review-script.py", ".", "--record-link", "record-script.html")
        self.command(sys.executable, scripts / "record-script.py", ".")
        self.assertIn('href="review-script.html"', page.read_text())
        clips = json.loads(self.command(sys.executable, "-c", """
import json, sys; sys.path.insert(0, sys.argv[1])
from script_pages import parse_script
print(json.dumps([(c["how"], c["open"]) for c in parse_script("script.md")["clips"]]))""", scripts))
        self.assertEqual(clips, [["Calm", False], ["open, slower", True], ["", False]])

    def test_offer_and_list(self):
        check = [sys.executable, SKILLS / "write-short-video-script/scripts/check-script.py", "."]
        good = ("# T\n## Concept\n- Format: educational\n- Offer: \"Bread Card\": the times for each temperature\n"
                "- List: 1. \"Number one: cold butter\" / \"1. Cold butter\"; 2. \"Number two: a rested dough\" / \"2. Rested dough\"\n"
                "## Effectiveness review\n- New reader: 1 \"use it cold\" · 2 \"wait\" · offer \"a table of times\"\n"
                "## Unified script\n**Hook (0 to 3 s)**\n- Say: Two tricks for thick cookies.\n"
                "**B1**\n- Say: Number one: cold butter. It melts later. The Bread Card has the times.\n- On screen: \"1. Cold butter\" over the bowl\n"
                "**B2**\n- Say: Number two, a rested dough. One hour.\n- On-screen text: 2. Rested dough\n"
                "**CTA**\n- Say: Write CARD and I send you the Bread Card.\n")

        def failures(text):
            (self.root / "script.md").write_text(text)
            run = subprocess.run(check, cwd=self.root, env=self.env, capture_output=True, text=True)
            return run.stderr if run.returncode else ""

        self.assertEqual(failures(good), "")
        for old, new, expected in (
                (" The Bread Card has the times.", "", "no beat before"),
                ("Number one: cold butter. It melts later.", "Mine used to spread. Number one: cold butter.", "4 words before"),
                ("Number two, a rested dough.", "Then a rested dough.", 'no sentence opens with "Number two'),
                ("- On-screen text: 2. Rested dough", "- On-screen text: Rested dough", "is not in the on-screen text"),
                ('"Number one: cold butter" /', '"Cold butter" /', "without its number"),
                ("; 2. \"Number two", "; 3. \"Number two", "in order"),
                (' · offer "a table of times"', "", "New reader"),
                ("- Offer: \"Bread Card\": the times for each temperature\n", "", "no `- Offer:` line"),
                ("- Offer: \"Bread Card\": the times for each temperature\n", "- Offer:\n", "no `- Offer:` line, or nothing on it"),
                ("- List: 1. \"Number one: cold butter\" / \"1. Cold butter\"; 2. \"Number two: a rested dough\" / \"2. Rested dough\"\n", "- List:\n",
                 "no `- List:` line, or nothing on it")):
            self.assertEqual(good.count(old), 1, old)
            self.assertIn(expected, failures(good.replace(old, new)))
        # With neither, someone new still hears it once.
        plain = "# T\n## Concept\n- Offer: none\n- List: none\n## Effectiveness review\n- New reader: an agent, \"chill it first\"\n## Unified script\n**Hook**\n- Say: Hi.\n"
        self.assertEqual(failures(plain), "")
        self.assertIn("New reader", failures(plain.replace('- New reader: an agent, "chill it first"\n', "")))
        # The review page refuses what the script does not keep, and only warns when the lines are missing.
        page = [sys.executable, SKILLS / "write-short-video-script/scripts/review-script.py", "."]
        (self.root / "script.md").write_text(good.replace(" The Bread Card has the times.", ""))
        run = subprocess.run(page, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("no beat before", run.stderr)
        self.assertIn("give it only prompt.txt", self.command(*check[:2], ".", "--reader"))
        reader = self.root / "reader"            # the small model of the machine reads the prompt alone, in an empty folder
        reader.write_text(f"#!{sys.executable}\nimport os, sys\nassert not os.listdir('.')\nprint('Heard', 'Number one' in sys.stdin.read())\n")
        reader.chmod(0o755)
        self.config(commands={"localReader": str(reader)})
        self.assertEqual(self.command(*check[:2], ".", "--reader").strip(), "Heard True")
        (self.root / "script.md").write_text("# T\n## Concept\n- Format: educational\n## Unified script\n**Hook**\n- Say: Hi.\n")
        run = subprocess.run(page, cwd=self.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("offer or its list", run.stderr)
        # Without voice, the points are read on the screen.
        silent = re.sub(r"- Say: .*\n", "", good).replace("**Hook (0 to 3 s)**\n", "**Hook (0 to 3 s)**\n- On-screen text: Two tricks\n")
        silent = silent.replace('- On screen: "1. Cold butter" over the bowl', "- On-screen text: 1. Cold butter / The Bread Card has the times")
        silent = silent.replace('"Number one: cold butter" / ', "").replace('"Number two: a rested dough" / ', "").replace("**CTA**\n", "**CTA**\n- On-screen text: Write CARD\n")
        self.assertEqual(failures(silent), "")

    def test_check_hooks(self):
        script = SKILLS / "recommend-video-hook/scripts/check-hooks.py"
        types = re.findall(r"^\| ([A-F][1-6]) \|", (script.parent / "../references/hook-types.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual(types, [f"{group}{n}" for group, last in zip("ABCDEF", (6, 4, 4, 4, 3, 3)) for n in range(1, last + 1)])
        formulas = re.findall(r"^\| V(\d+) ", (script.parent / "../references/hook-types.md").read_text(encoding="utf-8"), re.M)
        self.assertEqual([int(n) for n in formulas], list(range(1, 24)))

        def git(*args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=self.root, env=self.env,
                                  check=True, capture_output=True, text=True).stdout.strip()

        references = self.root / "editorial/hook-references.md"
        references.parent.mkdir(parents=True, exist_ok=True)
        table = ("| Piece | What they wrote or chose | What they turned down | What they said |\n|---|---|---|---|\n"
                 "| Crust | **\"Your bread is raw inside / Give it ten more minutes\"** | \"Your oven is lying to you\" · \"The loaf nobody cut\" / \"Wait\""
                 " · \"Your bread is raw inside / Buy a thermometer\" · \"¿Estás pagando $5,000 de más?\" | \"Be direct\" |\n| Starter | — | \"Is your starter alive?\" | — |\n")
        rows = [("1 ★", "Ovenly launched Crust 2, an oven that bakes a loaf in nine minutes.", "B4 Fact or news"), ("2", "Your bread is gummy.", "D2 Pain"),
                ("3", "Stop baking loaves that come out flat.", "C2 Common mistake"), ("4", "Get your dough to rise.", "B2 Direct promise"),
                ("5", "Preheating the oven is useless.", "C1 Contrarian")]
        path, closest_line, hooks = "editorial/hook-references.md", 'Closest line of theirs: "Your bread is raw inside"', self.root / "hooks.md"

        def run(rows=rows, read="uncommitted", closest=closest_line, *options, hook='**"{}"** / More', file=hooks):
            read = f"Hook references read: {path} at {read}" if re.fullmatch(r"\w+", read) and read != "none" else read and f"Hook references read: {read}"
            file.write_text(f"{read}\n{closest}\n\n## Alternatives\n\n| # | Hook | Type | First frame |\n|---|---|---|---|\n"
                            + "".join(f"| {n} | {hook.format(line)} | {kind} | bread |\n" for n, line, kind in rows))
            done = subprocess.run([sys.executable, script, file, *options], cwd=self.root, env=self.env, capture_output=True, text=True)
            self.assertEqual(done.returncode == 0, not done.stderr, done.stderr)
            return done.stderr

        # Without references, or with the template just copied, there is no line of theirs to quote; nor is git needed.
        self.assertEqual(run(read="none", closest=""), "")
        self.assertIn("does not exist", run())
        references.write_text((script.parent / "../assets/hook-references-template.md").read_text(encoding="utf-8"))
        self.assertEqual(run(closest=""), "")
        references.write_text(table)
        self.assertEqual(run(), "")
        self.assertIn("exists: read it", run(read="none", closest=""))

        # The version is the hash of the file or of a commit, and has to be the one on the remote.
        remote = self.root / "remote.git"
        git("init", "-q", "--bare", "-b", "main", str(remote))
        git("init", "-q", "-b", "main")
        git("add", path)
        git("commit", "-qm", "references")
        commit, blob = git("rev-parse", "--short", "HEAD"), git("rev-parse", f"HEAD:{path}")
        for version in (commit, blob, blob[:7]):
            self.assertEqual(run(read=version), "")
        git("remote", "add", "origin", str(remote))
        self.assertEqual(run(read=blob), "")
        git("push", "-q", "origin", "main")
        self.assertEqual(run(read=blob), "")
        with tempfile.TemporaryDirectory() as elsewhere:
            self.assertEqual(run(read=blob, file=Path(elsewhere) / "hooks.md"), "")
        self.assertIn("read the user's own lines first", run(read=""))
        for read in ("yes, all of it", f"{path}, whole"):
            self.assertIn("the references are" if path not in read else "does not say the version", run(read=read))
        self.assertIn(f"the references are {path}", run(read=f"editorial/other.md at {commit}"))
        for read in ("uncommitted", "deadbeef"):
            self.assertIn("is not, or is no longer, the one of that version", run(read=read))

        # The line quoted is theirs, whole or only its first line, not one they rejected.
        for line in ("Your bread is raw inside / Give it ten more minutes", "Your bread is raw inside!"):
            self.assertEqual(run(read=blob, closest=f"Closest line of theirs: “{line}”"), "")
        for line in ("", "Closest line of theirs: ", "Closest line of theirs: —", 'Closest line of theirs: "Your oven is lying to you"',
                     'Closest line of theirs: "Your bread"'):
            self.assertIn("is not a line of", run(read=blob, closest=line))

        # Every option has its own type, and one is recommended.
        same_type = [(n, line, "B4 Fact or news") for n, line, _ in rows]
        self.assertIn("B4 is the type of 5 options", run(same_type, blob))
        self.assertEqual(run(same_type, blob, closest_line, "--one-type"), "")
        self.assertIn("fewer than 3 groups", run([(n, line, kind) for (n, line, _), kind in zip(rows, ("B1", "B2", "B3", "C1", "C2"))], blob))
        self.assertIn("fewer than 2 groups", run([(n, line, kind) for (n, line, _), kind in zip(rows, ("B1", "B2", "B3"))], blob))
        self.assertIn('"Z9 Riddle" is not a type', run([*rows[:4], ("5", "What?", "Z9 Riddle")], blob))
        self.assertIn("2: repeats the first line", run([rows[0], ("2", rows[0][1], "D2 Pain"), *rows[2:]], blob))
        self.assertIn("0 options are recommended", run([(n.strip(" ★"), line, kind) for n, line, kind in rows], blob))

        # A line they turned down does not come back, however it is written; a first line they kept can.
        for line in ("The loaf nobody cut", "the loaf nobody cut!", "Your oven is lying to you", "Is your starter alive?", "Estas pagando $5000 de mas"):
            for hook in ('**"{}"** / More', '**"{}" / More**', '"{}"/"More"', "'{}'<br>More", "{}"):
                self.assertIn("2: they already turned that line down", run([rows[0], ("2", line, "D2 Pain"), *rows[2:]], blob, hook=hook))
        raw = [rows[0], ("2", "Your bread is raw inside", "D2 Pain"), *rows[2:]]
        self.assertEqual(run(raw, blob, hook='**"{}"** / Give it ten more minutes'), "")
        self.assertIn("2: they already turned that line down", run(raw, blob, hook='**"{}"** / Buy a thermometer'))

        # What they decided just now is only in the copy here, and the newest decision, the upper row, wins.
        self.assertEqual(run([rows[0], ("2", "Your dough is dead", "D2 Pain"), *rows[2:]], blob), "")
        now = '| Dough | "Feed your starter twice a day" | "Your dough is dead" · "Your bread is raw inside" | "No" |\n| Crust'
        references.write_text(table.replace("| Crust", now))
        for line in ("Your dough is dead", "Your bread is raw inside"):
            self.assertIn("2: they already turned that line down", run([rows[0], ("2", line, "D2 Pain"), *rows[2:]], blob))
        self.assertEqual(run(read=blob, closest='Closest line of theirs: "Feed your starter twice a day"'), "")
        self.assertIn("is not a line of", run(read=blob))
        references.write_text(table.replace("| Crust", '| Dough | "Your oven is lying to you / Check it with a thermometer" | — | "This one" |\n| Crust'))
        self.assertEqual(run([rows[0], ("2", "Your oven is lying to you", "D2 Pain"), *rows[2:]], blob), "")

        # Labels in the user's language, a blank line inside the table, and a version that is no longer the current one.
        self.config(fields={"Hook references read": "Referentes leídos", "Closest line of theirs": "Su frase más cercana", "Type": "Tipo",
                            "What they wrote or chose": "Lo que eligió"})
        references.write_text(table.replace("What they wrote or chose", "Lo que eligió").replace("| Crust", "\n| Crust"))
        git("commit", "-qam", "translated")
        git("push", "-q", "origin", "main")
        self.assertIn("is no longer, the one of that version", run(read=blob))
        text = hooks.read_text().replace("Hook references read", "Referentes leídos").replace("Closest line of theirs", "Su frase más cercana")
        hooks.write_text(text.replace("| Type |", "| Tipo |").replace(blob, git("rev-parse", f"HEAD:{path}")))
        self.command(sys.executable, script, "hooks.md")

        # Without the columns nobody can tell their lines from the ones they turned down, and without the remote, if the copy is old.
        references.write_text('| Date | Verdict | Line | Their words |\n|---|---|---|---|\n| May 1 | Rejected | "Your bread is raw inside" | "1" |\n')
        git("commit", "-qam", "older")
        git("push", "-q", "origin", "main")
        blob = git("rev-parse", f"HEAD:{path}")
        self.assertIn("has no table with the columns", run(read=blob))
        references.write_text(table.replace("What they wrote or chose", "Lo que eligió"))
        self.assertEqual(run(read=blob), "")
        git("remote", "rename", "origin", "github")
        git("push", "-q", "github", "main:trunk")
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/trunk"], cwd=remote, check=True)
        self.assertEqual(run(read=blob), "")
        remote.rename(self.root / "gone.git")
        self.assertIn("could not be brought from the remote", run(read=blob))
        self.assertIn("could not be brought from the remote", run(read="none", closest=""))

    def test_process_pages(self):
        # The steps that open a web page are the ones whose skill has it, and the choice is on the page when it saves it.
        process = (PLUGIN / "PROCESS.md").read_text(encoding="utf-8")
        steps = {int(row[0]): row for line in process.splitlines() if re.match(r"\| \d+ \|", line)
                 for row in [[cell.strip() for cell in line.strip("| ").split(" | ")]]}
        self.assertEqual(list(steps), list(range(1, 17)))
        pages = {4: "write-short-video-script/assets/review-script.html", 6: "write-short-video-script/assets/record-script.html",
                 7: "analyze-video/assets/choose-takes.html", 9: "find-video-audio/assets/choose-sounds.html",
                 10: "edit-short-video/assets/preview-broll.html", 11: "edit-short-video/assets/review-page.html"}
        self.assertEqual({number for number, row in steps.items() if row[5] != "No"}, set(pages))
        self.assertEqual({str(path.relative_to(SKILLS)) for path in SKILLS.glob("*/assets/*.html") if "{{L." in path.read_text(encoding="utf-8")},
                         set(pages.values()))
        # A script of the same skill fills each template, so the agent writes no HTML.
        for number, page in pages.items():
            with self.subTest(number):
                skill, name = page.split("/")[0], page.split("/")[-1]
                self.assertTrue(any(name in path.read_text(encoding="utf-8") for path in (SKILLS / skill / "scripts").glob("*.py")))
                self.assertIn(page.split("/")[0], steps[number][6])
                self.assertEqual("on the page" in steps[number][5], 'fetch("choose"' in (SKILLS / page).read_text(encoding="utf-8"))
        guide = (PLUGIN / "README.md").read_text(encoding="utf-8").split("| Steps | You | Web page |")[1].split("\n\n")[0]
        cells = " ".join(line.split(" | ")[-1] for line in guide.splitlines()[2:])
        self.assertEqual({int(number) for number in re.findall(r"\b(\d+):", cells)}, set(pages))
        example = process.split("## Progress")[1].split("```")[0]
        for mark, number, name, page in re.findall(r"- \[(.)\] (\d+) ([^(:\n]+?)(?: \((page: )[^)]*\))?(?::.*)?$", example, re.M):
            self.assertEqual(name, steps[int(number)][1])
            self.assertEqual(bool(page), int(number) in pages)
        self.assertIn("In steps 5, 8 (its frames), 10 and 11 (when they open no page), 12 and 13 the images, the video or the audio are shown in the conversation itself", process)
        self.assertRegex(example, r"- Kind: camera only\n(?:.*\n)*\s*- \[-\] 5 Visual direction: camera only")
        # The example piece shows the whole list, so an agent that copies it takes the piece up at the step that is left.
        piece = (PLUGIN / "examples/crumb-theory/social/2026-11-16-soda-vs-powder/piece.md").read_text(encoding="utf-8")
        self.assertIn("\n## Progress\n", piece)
        progress = piece.split("## Progress\n")[1].split("\n## ")[0]
        self.assertIn("- Kind: to camera\n", progress)
        lines = re.findall(r"^- \[(.)\] (\d+) ([^(:\n]+?)(?: \(page: [^)]*\))?: \S.*$", progress, re.M)
        self.assertEqual([(int(number), name) for _, number, name in lines], [(number, row[1]) for number, row in steps.items()])
        self.assertEqual([int(number) for mark, number, _ in lines if mark == " "], [15, 16])

    def test_kinds_of_video(self):
        process = (PLUGIN / "PROCESS.md").read_text(encoding="utf-8")
        kinds = re.findall(r"^\| \*\*(.+?)\*\* \|", process.split("## The kind of video")[1].split("\n## ")[0], re.M)
        self.assertEqual(kinds, ["Camera only", "To camera", "Voice-over", "Visual only"])
        script = (SKILLS / "write-short-video-script/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("- Kind: " + " | ".join(kinds).lower() + "\n", script)
        for text in (script, (SKILLS / "recommend-video-hook/SKILL.md").read_text(encoding="utf-8"), (PLUGIN / "README.md").read_text(encoding="utf-8")):
            for kind in kinds:
                self.assertIn(kind.lower(), text)

    def test_synth_cue(self):
        script = SKILLS / "find-video-audio/scripts/synth-cue.py"

        def cue(kind, *options):
            self.command(sys.executable, script, kind, "cue.wav", *options)
            with wave.open(str(self.root / "cue.wav")) as stream:
                self.assertEqual(stream.getparams()[:3], (1, 2, 48000))
                data = stream.readframes(stream.getnframes())
            return [value / 32768 for value, in struct.iter_unpack("<h", data)]

        def loud(samples, start, end):
            part = samples[round(48000 * start):round(48000 * end)]
            return math.sqrt(sum(sample * sample for sample in part) / len(part))

        def pitch(samples):
            part = samples[2400:4800]  # After the attack, where only the tone is left.
            return max(range(100, 400, 10), key=lambda hz: abs(sum(sample * cmath.exp(-2j * math.pi * hz * i / 48000) for i, sample in enumerate(part))))

        seconds = {"cut": .11, "whip": .24, "card": .26, "tap": .16, "pop": .1, "creak": .45, "rise": 1.5, "tumble": 1.6}
        cues = {kind: cue(kind) for kind in seconds}
        for kind, samples in cues.items():
            with self.subTest(kind):
                self.assertAlmostEqual(len(samples) / 48000, seconds[kind], places=3)
                self.assertTrue(.65 < max(map(abs, samples)) < .9)
                self.assertLess(max(map(abs, samples[-10:])), .01)
                self.assertEqual(samples, cue(kind))
        for hz in (160, 200, 250):
            self.assertAlmostEqual(pitch(cue("tap", "--hz", str(hz))), hz, delta=10)
        rise = cues["rise"]
        self.assertTrue(loud(rise, 0, .2) < loud(rise, .2, .4) < loud(rise, .4, .6) < loud(rise, .6, .7))
        for at in (.18, .34, .52, .74, .98):
            self.assertGreater(loud(cues["tumble"], at, at + .03), 1.2 * loud(cues["tumble"], at - .03, at))
        self.assertIn("creak has no pitch", self.refused(sys.executable, script, "creak", "cue.wav", "--hz", "300"))
        self.assertIn("from 20 to 5000", self.refused(sys.executable, script, "cut", "cue.wav", "--hz", "0"))

    def test_interface_sounds(self):
        # A small package in the cache's place: nothing is downloaded.
        self.env["XDG_CACHE_HOME"] = str(self.root / "cache")
        script = SKILLS / "find-video-audio/scripts/uisfx.py"
        sounds = self.root / "package"
        (sounds / "sounds").mkdir(parents=True)
        (sounds / "sounds/ok.mp3").write_bytes(b"sound")
        (sounds / "manifest.json").write_text(json.dumps({"packs": [], "categories": [], "cues": [{"name": "ok"}], "assets": [
            {"pack": "soft", "cue": "ok", "category": "status", "duration": 0.3, "files": {"mp3": {"path": "sounds/ok.mp3"}}}]}))
        self.command("tar", "-czf", "uisfx.tgz", "package")
        self.fake_curl("out = sys.argv[sys.argv.index('-o') + 1]\npathlib.Path(out).write_bytes(pathlib.Path('uisfx.tgz').read_bytes())\n")
        self.assertIn("does not match the registry's hash", self.refused(sys.executable, script, "list"))
        version = re.search(r'^VERSION = "(.+)"', script.read_text(), re.M).group(1)
        shutil.copytree(sounds, self.root / "cache/uisfx" / version)
        self.assertIn("soft/ok | status | 0.30 s", self.command(sys.executable, script, "list"))
        self.command(sys.executable, script, "copy", "soft/ok", "--dir", "candidates")
        self.assertEqual(json.loads((self.root / "candidates/uisfx-soft-ok.license.json").read_text())["license"], "cc0")
