"""Offline tests of the effects. Run from the plugin:
uv run -q --with numpy --with pillow --with uharfbuzz --with fonttools --with brotli --with scipy --with skia-pathops python -m unittest tests/test_effects.py
Without those packages only the records and the components are tested."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parents[1] / "skills/edit-short-video"
LIBRARY = SKILL / "assets/effects"
sys.path.insert(0, str(SKILL / "scripts"))
try:
    import numpy as np
    import effect_frames
    import effects
    import text_sizes
    from effect_scene import H, W, Problem, Project, Tree, head, silhouette, splits
except ImportError:
    effects = None
_spec = spec_from_file_location("check_effect_files", SKILL.parent / "add-video-effect/scripts/check-effect-files.py")
files = module_from_spec(_spec)
_spec.loader.exec_module(files)

PAGE = """<!doctype html><html><head><style>:root{--accent:#E07A1F;--text:var(--light);--light:#FFF8EC}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="20" data-width="1080" data-height="1920" data-fps="30">
  <div id="cam"><video id="a-roll" src="clip.mp4" data-start="0" data-duration="20" data-has-audio="true"></video></div>
  <video id="cut-01" src="cut.webm" data-start="2" data-duration="6"></video>
  <div id="sub">Text with a > sign</div>
</div>
<script>window.__timelines = {}; if (1 < 2) window.__timelines["main"] = 1;</script>
</body></html>"""


def own_effect(library):
    """A small effect of a workspace, with the function that places it."""
    folder = library / "side-note"
    folder.mkdir(parents=True)
    (folder / "effect.json").write_text('''{"id": "side-note", "version": 1, "name": "Side note", "what": "A word on a plate", "moments": ["term"], "use": "A term",
"avoid": "A sentence", "layer": "front", "needs": [], "layouts": ["full-camera"], "values": {"text": {"type": "text", "min": 2, "max": 20, "required": true}},
"limits": {"seconds": [1, 6], "size": [48, 80], "perVideo": 2}, "sound": "none", "alternatives": ["tag"], "origin": {"seen": "a talk", "code": "own"}}''')
    (folder / "component.js").write_text('''(window.effects = window.effects || {})["side-note"] = function (id, p, tl) {
  const el = document.createElement("div");
  el.style.fontSize = `${p.size}px`;
  el.dataset.read = "text";
  document.getElementById(id).append(el);
};
''')
    (folder / "component.css").write_text('''.fx-side-note{font-variant-ligatures:none;font-variation-settings:"opsz" 72;font-family:var(--font-display)}
.fx-side-note .plate{background:var(--accent);color:var(--on-accent)}
''')
    (folder / "place.py").write_text('''import effects
from effect_scene import Problem


def place(project, entry, record, v, shot):
    if len(v["text"].split()) > 1:
        raise Problem("two words are a sentence")
    size = effects.steps(record["limits"]["size"][1], record["limits"]["size"][0], 4)[0]
    return {"size": size, "leave": entry["end"], "texts": [], "read": {}}, f\'{v["text"]} in letters of {size} px\'
''')
    return folder


class Letters:
    """A font in which every letter is half as wide as its size, for what does not depend on the brand's."""
    weight, cap = 700, 0.7

    def ink(self, text):
        return 0, 0.7, 0.5 * len(text), 0.2

    def top(self, base, size):
        return base - size

    def missing(self, text):
        return []

    def letters(self, text, size, left, baseline, scale=1):
        return [(c, np.ones((4, 4), bool)) for c in text]


class Library(unittest.TestCase):
    def test_every_effect_is_complete_and_generic(self):
        folders = [p for p in LIBRARY.iterdir() if p.is_dir() and p.name[0] != "."]
        self.assertGreaterEqual(len(folders), 24)
        table = lambda script, name: (SKILL / "scripts" / script).read_text().split(f"\n{name} = ")[1].split("}")[0]
        plan, frames = table("effects.py", "PLAN"), table("effect_frames.py", "FRAMES")
        self.assertNotRegex((LIBRARY / "gl.js").read_text(), files.BANNED)
        for folder in folders:
            with self.subTest(folder.name):
                self.assertEqual(files.flaws(folder), [])
                self.assertIn(f'"{folder.name}"', frames if "covers" in json.loads((folder / "effect.json").read_text()) else plan)

    def test_the_files_of_a_new_effect_say_what_would_break_it(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = own_effect(Path(temp) / "brand-guide/effects")
            self.assertEqual(files.flaws(folder), [])
            good = {name: (folder / name).read_text() for name in ("effect.json", "component.js", "component.css", "place.py")}
            origin = '"origin": {"seen": "a talk", "code": "own"}'
            for name, old, new, reason in (
                    ("effect.json", '"id": "side-note"', '"id": "other"', "name of the folder"),
                    ("effect.json", '"avoid": "A sentence"', '"avoid": ""', '"avoid" is missing'),
                    ("effect.json", '"perVideo": 2', '"perVideo": 0', "how many times"),
                    ("effect.json", '"needs": []', '"needs": [], "covers": "frame"', "once per video"),
                    ("effect.json", ", " + origin, "", '"origin" is missing'),
                    ("effect.json", origin, '"origin": {"seen": "a repository", "code": "GPL-3.0"}', "is not taken"),
                    ("effect.json", origin, '"origin": {"seen": "a repository", "code": "MIT"}', "no file carries its notice"),
                    ("component.js", "p.size", "p.size * Math.random()", "would not give the same frame"),
                    ("component.js", "dataset.read", "dataset.what", "nobody would know"),
                    ("component.css", "var(--accent)", "#ff0044", "a color or a font of its own (#ff0044)"),
                    ("component.css", "font-family:var(--font-display)", "font-family:Arial", "a font of its own"),
                    ("component.css", ".fx-side-note .plate", ".plate", "is not under .fx-side-note"),
                    ("component.css", "color:var(--on-accent)", "transition:all 1s", "has an animation"),
                    ("place.py", "def place(", "def put(", "does not define place"),
                    ("place.py", "import effects", "import effects, subprocess\nimport socket", "takes nothing from")):
                self.assertIn(old, good[name])
                (folder / name).write_text(good[name].replace(old, new, 1))
                self.assertTrue(any(reason in flaw for flaw in files.flaws(folder)), (reason, files.flaws(folder)))
                (folder / name).write_text(good[name])
            (folder / "place.py").unlink()
            self.assertIn("place.py is missing", files.flaws(folder)[0])

    @unittest.skipIf(effects is None, "needs numpy, pillow, uharfbuzz and fonttools")
    def test_the_workspace_has_effects_of_its_own_and_its_own_win(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "video-assistant.json").write_text(json.dumps({"paths": {"effects": "kit/effects"}}))
            own_effect(root / "kit/effects")
            mine = root / "kit/effects/stamp"
            shutil.copytree(LIBRARY / "stamp", mine)
            (mine / "component.css").write_text((mine / "component.css").read_text() + "\n")
            project = root / "project"
            (project / "assets").mkdir(parents=True)
            (project / "index.html").write_text(PAGE)
            entry = {"id": "note", "effect": "side-note", "start": 1.0, "end": 3.0, "values": {"text": "Biga"}}
            (project / "effects.json").write_text(json.dumps({"effects": [entry, {**entry, "id": "long", "values": {"text": "Biga overnight"}}]}))
            code = """
import sys
from unittest import mock
import effects, effect_scene
font = type("Letters", (), {"missing": lambda self, texts: []})()
measured = type("Shot", (), {"camera": None, "cutout": None})()
with mock.patch.object(effect_scene.Project, "font", lambda *_: font), mock.patch.object(effect_scene.Project, "shoot", lambda *_: {}), \\
        mock.patch.object(effects, "Shot", lambda *_: measured), mock.patch.object(effects, "Faces", lambda: None), \\
        mock.patch.object(effect_scene.Project, "layers", lambda *_: (None, None)):
    print(effects.place(sys.argv[1], 1))
print(effect_scene.homes()["stamp"], effect_scene.own_code("stamp"), effect_scene.own_code("tag"))
"""
            done = subprocess.run([sys.executable, "-c", code, project], cwd=SKILL / "scripts", env={**os.environ, "WORKSPACE_ROOT": temp}, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("ok   note (side-note): Biga in letters of 80 px", done.stdout)
            self.assertIn("FAIL long (side-note): two words are a sentence", done.stdout)
            self.assertIn(f"{mine.resolve()} None None", done.stdout.replace(str(mine), str(mine.resolve())))
            page = (project / "index.html").read_text()
            self.assertIn('effects["side-note"]("note"', page)
            self.assertEqual((project / "assets/effects/side-note.js").read_text(), (root / "kit/effects/side-note/component.js").read_text())
            self.assertFalse(list((root / "kit").rglob("__pycache__")))

    @unittest.skipIf(effects is None or not shutil.which("ffmpeg"), "needs ffmpeg, numpy, pillow, uharfbuzz and fonttools")
    def test_the_cases_of_an_effect_go_one_after_another_on_each_clip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            fonts = root / "brand-guide/assets/fonts"
            fonts.mkdir(parents=True)
            (fonts / "fonts.css").write_text("@font-face{}")
            (root / "brand-guide/assets/brand.css").write_text('@import "fonts/fonts.css";\n:root{--bg:#102030}')
            (root / "video-assistant.json").write_text(json.dumps({"paths": {"tokens": "brand-guide/assets/brand.css"}}))
            clips = root / "media/effect-clips"
            clips.mkdir(parents=True)
            for name, codec in (("close.mp4", "libx264"), ("close.webm", "libvpx-vp9"), ("dark.mp4", "libx264")):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:d=1.5:r=30", "-c:v", codec, str(clips / name)], check=True)
            cases = {"effect": "live-checklist", "seconds": 4, "cases": {
                "two": {"values": {"items": [{"text": "Weigh", "at": 1}, {"text": "Fold", "at": 2.5}]}},
                "too-long": {"values": {"items": [{"text": "Weigh", "at": 1}]}, "seconds": 2, "refused": True}}}
            (root / "cases.json").write_text(json.dumps(cases))
            tool = SKILL.parent / "add-video-effect/scripts/try-effect.py"
            run = lambda *args: subprocess.run([sys.executable, tool, "cases.json", "--out", "out", "--build", *args], cwd=root, env={**os.environ, "WORKSPACE_ROOT": temp}, capture_output=True, text=True)
            done = run()
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(sorted(p.name for p in (root / "out").iterdir()), ["close", "dark"])
            entries = json.loads((root / "out/close/effects.json").read_text())["effects"]
            self.assertEqual([(e["id"], e["start"], e["end"]) for e in entries], [("two", 0.1, 3.9), ("too-long", 4.1, 5.9)])
            self.assertEqual([[i["at"] for i in e["values"]["items"]] for e in entries], [[1, 2.5], [5]])
            page = (root / "out/close/index.html").read_text()
            self.assertEqual((page.count('src="assets/clip.mp4"'), page.count('src="assets/cutout.webm"')), (2, 2))
            self.assertNotIn("cutout.webm", (root / "out/dark/index.html").read_text())
            lasts = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(root / "out/close/assets/clip.mp4")], capture_output=True, text=True)
            self.assertGreaterEqual(float(lasts.stdout), 4, "a clip shorter than its case goes around again")
            self.assertNotIn("@import", (root / "out/close/assets/brand.css").read_text())
            shutil.rmtree(clips)
            self.assertIn("there are no clips in", run().stderr)

    @unittest.skipIf(effects is None, "needs numpy, pillow, uharfbuzz and fonttools")
    def test_the_list_says_which_ones_are_not_offered_like_the_others(self):
        self.assertEqual({k: r["offer"] for k, r in effects.records().items() if "offer" in r},
                         {"same-word": "only when the user asks for it", "tier-list": "only when the script sorts things into levels",
                          "neon-sign": "only when the brand's motion guide does not rule out neon or glow"})
        self.assertIn("the brand guide always wins", effects.records()["neon-sign"]["avoid"])
        out = io.StringIO()
        with mock.patch("sys.argv", ["effects.py", "list"]), contextlib.redirect_stdout(out):
            effects.main()
        shown = {block.split(":")[0]: block for block in re.split(r"\n(?=\S)", out.getvalue())}
        self.assertEqual(set(shown), set(effects.records()))
        self.assertIn("offer: only when the user asks for it", shown["same-word"])
        self.assertIn("at most: 1 per video; it takes the whole frame, with no speaker", shown["eclipse"])
        self.assertRegex(shown["marker"], r"at most: 3 per video$")
        self.assertNotIn("offer:", shown["marker"] + shown["tag"] + shown["before-after"])

    @unittest.skipIf(effects is None, "needs numpy, pillow, uharfbuzz and fonttools")
    def test_no_text_goes_under_the_least_size_of_the_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            found = {}
            for name, config in (("none", {}), ("sixty", {"edit": {"minTextSize": 60}})):
                (Path(temp) / "video-assistant.json").write_text(json.dumps(config))
                done = subprocess.run([sys.executable, "-c", "import json, effect_scene; print(json.dumps({k: r['limits'] for k, r in effect_scene.records().items()}))"],
                                      cwd=SKILL / "scripts", env={**os.environ, "WORKSPACE_ROOT": temp}, capture_output=True, text=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                found[name] = json.loads(done.stdout)
        kept = {p.parent.name: json.loads(p.read_text())["limits"] for p in LIBRARY.glob("*/effect.json")}
        self.assertEqual(found["none"], kept)
        for name, limits in found["sixty"].items():
            for key in {"size", "name", "source", "card", "word"} & set(limits):
                self.assertGreaterEqual(limits[key][0], 60, (name, key))
                self.assertGreaterEqual(limits[key][0], kept[name][key][0], (name, key))
                self.assertGreaterEqual(limits[key][1], limits[key][0], (name, key))


@unittest.skipIf(effects is None, "needs numpy, pillow, uharfbuzz and fonttools")
class Placing(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        (self.dir / "index.html").write_text(PAGE)
        self.library = effects.records()

    def values(self, effect, **given):
        return effects.values_of(self.library[effect], given)

    def check(self):
        spec = spec_from_file_location("check_effect", SKILL / "scripts/check-effect.py")
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def refuses(self, reason, run, *args, **kwargs):
        with self.assertRaises(Problem) as caught:
            run(*args, **kwargs)
        self.assertIn(reason, str(caught.exception))

    def test_values_outside_the_record_are_refused(self):
        self.refuses("missing", self.values, "word-behind")
        self.refuses("takes from 2 to 26", self.values, "word-behind", text="x" * 27)
        self.refuses("no value called", self.values, "word-behind", text="STARTER", color="red")
        self.refuses("one of light, accent", self.values, "word-behind", text="STARTER", tone="dark")
        bars = [{"label": "June", "value": 41}, {"label": "July", "value": 58}]
        self.refuses('"source" is missing', self.values, "real-chart", title="Loaves", bars=bars)
        self.refuses("from zero up", self.values, "real-chart", title="Loaves", source="Sales", bars=[bars[0], {"label": "July", "value": -1}])
        self.refuses("from 2 to 5 columns", self.values, "real-chart", title="Loaves", source="Sales", bars=bars[:1])

    def test_steps_logos_and_boxes_are_checked(self):
        steps = [{"text": "Weigh the flour", "at": 2.0}, {"text": "Feed the starter", "at": 3.0}]
        self.assertEqual(self.values("live-checklist", items=steps)["items"], steps)
        self.refuses("from 2 to 5", self.values, "live-checklist", items=steps[:1])
        self.refuses("second of the video", self.values, "live-checklist", items=[steps[0], {"text": "Bake"}])
        self.refuses("go in order", self.values, "live-checklist", items=steps[::-1])
        self.assertIsNone(self.values("color-punch", text="BREAD")["lines"])
        self.assertEqual(self.values("color-punch", text="BREAD", lines=[{"text": "No rush"}])["lines"], [{"text": "No rush", "at": None}])
        logos = [{"name": "Crumb Theory", "src": "crumb.svg"}, {"name": "Mill", "src": "mill.svg", "base": "dark"}]
        self.assertEqual([x["base"] for x in self.values("logo-link", logos=logos)["logos"]], ["light", "dark"])
        self.refuses("each logo is", self.values, "logo-link", logos=[logos[0], {**logos[1], "base": "red"}])
        self.refuses("pixels of the canvas", self.values, "stamp", text="NO", on=[900, 100, 400, 200])
        self.assertEqual(effects.texts_of(self.library["logo-link"], self.values("logo-link", logos=logos)), "Crumb TheoryMill")

    def test_headlines_clips_and_ranked_things_are_checked(self):
        news = [{"text": f"Sourdough is back in town {n}", "source": f"Outlet {n}", "date": "3 May 2026"} for n in range(4)]
        self.assertEqual(self.values("same-word", word="Sourdough", headlines=news)["headlines"][0]["at"], None)
        self.refuses("from 4 to 6 headlines", self.values, "same-word", word="Sourdough", headlines=news[:3])
        self.refuses("each headline is", self.values, "same-word", word="Sourdough", headlines=[{"text": "Sourdough is back", "source": "Outlet"}, *news[1:]])
        clip = {"src": "assets/old.mp4", "label": "Old oven"}
        given = {"before": clip, "after": {**clip, "label": "New oven", "from": 2, "crop": [0, 0, 640, 480]}, "source": "Clips: Crumb Theory"}
        self.assertEqual(self.values("before-after", **given)["before"]["from"], 0)
        self.refuses('"source" is missing', self.values, "before-after", before=clip, after=clip)
        self.refuses('"after" is', self.values, "before-after", **{**given, "after": {**clip, "crop": [0, 0, 0, 480]}})
        items = [{"text": t, "level": "A", "at": n} for n, t in enumerate(("Rye", "Spelt", "Corn"))]
        board = self.values("tier-list", title="For a weekday loaf", opinion="Opinion", items=items)
        self.assertEqual(board["levels"], ["S", "A", "B", "C"])
        self.assertEqual(effects.texts_of(self.library["tier-list"], board), "For a weekday loafOpinionSABCRyeSpeltCorn")
        self.refuses('"opinion" is missing', self.values, "tier-list", title="For a weekday loaf", items=items)
        self.refuses("go in order", self.values, "tier-list", title="For a weekday loaf", opinion="Opinion", items=items[::-1])
        self.refuses("same name twice", self.values, "tier-list", title="For a weekday loaf", opinion="Opinion", items=items, levels=["S", "s", "B"])

    def test_text_keeps_its_accents_as_single_letters(self):
        self.assertEqual(self.values("word-behind", text="  CAN\u0303O\u0301N ")["text"], "CA\u00d1\u00d3N")

    def test_a_figure_never_reads_as_another_number(self):
        form = {"prefix": "", "suffix": " %", "decimals": 1, "thousands": ".", "decimal": ","}
        self.assertEqual(effects.figure(1234.5, form), "1.234,5 %")
        self.assertEqual(effects.figure(175000, {**form, "decimals": 0, "suffix": " M"}), "175.000 M")
        self.refuses("does not fit in 0 decimals", effects.figure, 12.5, {**form, "decimals": 0})

    def test_the_layer_behind_goes_between_the_camera_and_the_cutout(self):
        project = Project(self.dir)
        camera, cutout = project.layers({"start": 3, "end": 5})
        self.assertEqual((camera.attrs["id"], cutout.attrs["id"]), ("a-roll", "cut-01"))
        under, over = project.around(camera, cutout)
        self.assertTrue(project.clean[under:].startswith('<video id="cut-01"'))
        self.assertTrue(project.clean[under:over].endswith("</video>"))
        self.assertIsNone(project.layers({"start": 9, "end": 12})[1])
        self.assertTrue(project.clean[project.root.close:].startswith("</div>\n<script>"))
        self.assertEqual(project.color("--text"), (255, 248, 236))
        self.refuses("does not define", project.token, "--mid")

    def test_entries_that_cannot_be_placed_say_why(self):
        project = Project(self.dir)
        entry = {"id": "word", "effect": "word-behind", "start": 9, "end": 12, "values": {"text": "STARTER"}}
        self.refuses("no cutout", effects.check_entry, project, dict(entry), self.library, [])
        self.refuses("already used", effects.check_entry, project, {**entry, "id": "sub"}, self.library, [])
        self.refuses("there is no effect", effects.check_entry, project, {**entry, "effect": "sparkles"}, self.library, [])
        self.refuses("takes from", effects.check_entry, project, {**entry, "end": 9.5}, self.library, [])
        self.refuses("the composition at", effects.check_entry, project, {**entry, "start": 18, "end": 21}, self.library, [])

    def test_an_effect_that_ends_with_the_piece_stays_to_the_last_frame(self):
        project = Project(self.dir)
        self.assertEqual(effects.leaving(project, {"end": project.end}, 0.34), project.end)
        self.assertEqual(effects.leaving(project, {"end": 9.0, "cut": True}, 0.34), 9.0)
        self.assertAlmostEqual(effects.leaving(project, {"end": project.end - 1}, 0.34), project.end - 1.34)

    def test_writing_and_clearing_leave_the_page_as_it_was(self):
        project = Project(self.dir)
        entry = {"id": "word", "effect": "word-behind", "start": 3.0, "end": 6.0, "asked": "x"}
        shot = type("Shot", (), dict(zip(("camera", "cutout"), project.layers(entry))))
        params = {"start": 3.0, "end": 6.0, "lines": [{"text": "</script>"}]}
        effects.write(project, [(entry, self.library["word-behind"], params, shot)])
        page = (self.dir / "index.html").read_text()
        self.assertLess(page.index('id="a-roll"'), page.index('data-effect="word-behind"'))
        self.assertLess(page.index('data-effect="word-behind"'), page.index('id="cut-01"'))
        self.assertGreater(page.index('id="word-values"'), page.index('__timelines["main"] = 1'))
        self.assertNotIn('"</script>"', page)
        self.assertTrue((self.dir / "assets/effects/word-behind.js").is_file())
        self.assertEqual(Project(self.dir).clean, PAGE)
        effects.write(Project(self.dir), [])
        self.assertEqual((self.dir / "index.html").read_text(), PAGE)

    def test_an_effect_on_both_sides_of_the_speaker_has_two_layers(self):
        project = Project(self.dir)
        entry = {"id": "pair", "effect": "logo-link", "start": 3.0, "end": 6.0, "asked": "x", "z": [2, 3]}
        shot = type("Shot", (), dict(zip(("camera", "cutout"), project.layers(entry))))
        effects.write(project, [(entry, self.library["logo-link"], {"start": 3.0, "end": 6.0, "files": ["a&b.svg"]}, shot)])
        page = (self.dir / "index.html").read_text()
        order = [page.index(x) for x in ('id="a-roll"', 'id="pair" ', 'id="cut-01"', 'id="pair-front"', 'id="sub"')]
        self.assertEqual(order, sorted(order))
        self.assertIn('data-part="pair"', page)
        self.assertIn('style="z-index:3"><img src="a&amp;b.svg" alt=""></div>', page)
        self.assertEqual(Project(self.dir).clean, PAGE)

    def test_the_clips_of_an_effect_go_in_its_layer(self):
        project = Project(self.dir)
        entry = {"id": "ovens", "effect": "before-after", "start": 3.0, "end": 6.0, "asked": "x"}
        shot = type("Shot", (), dict(zip(("camera", "cutout"), project.layers(entry))))
        effects.write(project, [(entry, self.library["before-after"], {"start": 3.0, "end": 6.0, "clips": [{"src": "old.mp4", "from": 0}, {"src": "new.mp4", "from": 2.5}]}, shot)])
        page = (self.dir / "index.html").read_text()
        self.assertIn('<video id="ovens-clip-1" class="clip" src="new.mp4" muted playsinline data-start="3" data-duration="3" data-media-start="2.5"', page)
        self.assertEqual(self.check().placed(Project(self.dir))["ovens"][0], "before-after")
        self.assertEqual(Project(self.dir).clean, PAGE)

    def test_headlines_have_the_word_and_an_outlet_each(self):
        project, record, entry = Project(self.dir), self.library["same-word"], {"start": 3.0, "end": 6.0}
        news = [{"text": f"Sourdough is back in town {n}", "source": f"Outlet {n}", "date": "3 May 2026"} for n in range(4)]
        run = lambda items, word="Sourdough": effects.same_word(project, entry, record, self.values("same-word", word=word, headlines=items), None)
        self.refuses("from the same outlet", run, [*news[:3], {**news[3], "source": "outlet 0"}])
        self.refuses('does not have the word "Sour"', run, news, "Sour")
        project.font = lambda *_: Letters()
        room = {"below the chin": (60, 1000, 1020, 1680)}
        with mock.patch.object(effects, "free_zones", lambda *_: room), mock.patch.object(effects, "least_sizes", lambda: text_sizes.Least(60, 60, "the test")):
            cards = run(news)[0]["cards"]
        self.assertEqual([(len(c["before"]), {l["size"] for l in c["head"]}) for c in cards], [(0, {60})] * 4)

    def test_a_board_only_takes_its_levels_and_is_seen_finished(self):
        project, record, entry = Project(self.dir), self.library["tier-list"], {"start": 3.0, "end": 8.0}
        def run(*items):
            items = [{"text": t, "level": l, "at": at} for t, l, at in items]
            return effects.tier_list(project, entry, record, self.values("tier-list", title="For a weekday loaf", opinion="Opinion", items=items), None)
        self.refuses("the board has S, A, B, C", run, ("Rye", "S", 4), ("Spelt", "E", 5), ("Corn", "A", 6))
        self.refuses("before the board is there", run, ("Rye", "S", 3.2), ("Spelt", "B", 5), ("Corn", "A", 6))
        self.refuses("to land", run, ("Rye", "S", 4), ("Spelt", "B", 4.2), ("Corn", "A", 6))
        self.refuses("the finished board has to be seen", run, ("Rye", "S", 4), ("Spelt", "B", 5), ("Corn", "A", 7.5))
        project.font = lambda *_: Letters()
        read = run(("Rye", "S", 4), ("Spelt", "C", 5), ("Corn", "B", 6))[0]["read"]
        self.assertEqual([round(read[f"item-{n}"]["from"], 2) for n in range(3)], [4.45, 6.45, 6.45], "Corn flies over Spelt, not over Rye")

    def test_the_light_reaches_each_stop_when_it_is_said(self):
        project, record, entry = Project(self.dir), self.library["progress-line"], {"start": 3.0, "end": 9.0}
        def run(*stops, **given):
            stops = [dict(zip(("text", "at", "note"), s)) for s in stops]
            return effects.progress_line(project, entry, record, self.values("progress-line", stops=stops, **{"place": "full", **given}), type("Shot", (), {"head": None}))[0]
        self.refuses("go in order", run, ("Bake", 6), ("Weigh", 5))
        self.refuses("before the line can be seen", run, ("Weigh", 3.2), ("Bake", 6))
        self.refuses("the light needs", run, ("Weigh", 4), ("Bake", 4.2))
        self.refuses("the finished line has to be seen", run, ("Weigh", 4), ("Bake", 8.5))
        project.font = lambda *_: Letters()
        self.refuses("there is no speaker", run, ("Weigh", 4), ("Bake", 6), place="auto")
        full = run(("Weigh", 4, "8:00"), ("Fold", 5, "9:30"), ("Bake", 6))
        self.assertEqual((full["axis"], full["covers"], [s["at"] for s in full["stops"]]), ("y", "frame", [4, 5, 6]))
        middle = full["box"]["y"] + full["box"]["h"] / 2
        self.assertTrue(780 < middle < 860, f"a block on the whole frame is at its center, not at {middle}")
        beside = run(("Weigh", 4, "8:00"), ("Fold", 5, "9:30"), ("Bake", 6), box=[60, 300, 960, 360], place="auto")
        self.assertEqual((beside["axis"], beside["covers"]), ("x", "part"))
        self.assertEqual([t["text"] for t in beside["texts"]], ["8:00", "Weigh", "9:30", "Fold", "Bake"], "in the order they are in the page")
        long = run(("Weigh the flour and water", 4), ("Fold it four times over", 5), ("Bake it with some steam", 6), box=[60, 300, 960, 1000], place="auto")
        self.assertEqual((long["axis"], long["covers"]), ("y", "part"))
        for p in (beside, long):
            first, last = (p["stops"][n]["c"] + p["box"]["x" if p["axis"] == "x" else "y"] for n in (0, -1))
            self.assertLess(first, last)
            self.assertLess(p["box"]["x"] + p["box"]["w"], 1021)
        # The check looks at where the light ends when each stop is said.
        check, frames = self.check(), {"bars": {}}
        x, y = beside["box"]["x"], beside["box"]["y"] + beside["rail"]["cross"]
        for stop, reach in zip(beside["stops"], (0, 0, 1)):
            shot = np.zeros((H, W, 3), np.uint8)
            shot[int(y) - 8:int(y) + 8, int(x) + 40:int(x + stop["c"])] = (0, 255, 0)
            frames["bars"][project.frame(stop["at"] + 0.04)] = shot
        problems = []
        check.check_line(project, beside, frames, problems)
        self.assertEqual(problems, [])
        shot[:, int(x + beside["stops"][1]["c"]):] = 0
        check.check_line(project, beside, frames, problems)
        self.assertIn("when stop 3 is said, the light is", problems[0])

    def test_the_total_of_a_receipt_is_the_sum_of_its_lines(self):
        project, record, entry = Project(self.dir), self.library["receipt"], {"start": 3.0, "end": 10.0}
        money = {"prefix": "$", "decimals": 2, "thousands": ",", "decimal": "."}
        def run(*items, **given):
            items = [dict(zip(("text", "amount", "at"), i)) for i in items]
            values = {"title": "A loaf at home", "source": "Prices of May 2026", "format": money, "place": "full", **given}
            return effects.receipt(project, entry, record, self.values("receipt", items=items, **values), None)
        self.refuses("from 2 to 5 amounts", run, ("Flour", 0.9))
        self.refuses("each one of", run, ("Flour", 0.9), ("Salt", 0))
        self.refuses("have no unit", run, ("Flour", 0.9), ("Oven", 0.35), format={"decimals": 2})
        self.refuses("before the paper can be seen", run, ("Flour", 0.9, 3.2), ("Oven", 0.35))
        self.refuses("each line needs", run, ("Flour", 0.9, 4), ("Oven", 0.35, 4.2))
        self.refuses("the last line needs", run, ("Flour", 0.9, 4), ("Oven", 0.35, 5), totalAt=5.2)
        self.refuses("has to be seen", run, ("Flour", 0.9, 4), ("Oven", 0.35, 5), totalAt=9.5)
        project.font = lambda *_: Letters()
        self.refuses("does not fit in 2 decimals", run, ("Flour", 0.905), ("Oven", 0.35))
        self.refuses("above zero", run, ("Flour", 0.9), ("Discount", -0.9))
        p, said = run(("Flour", 0.9, 4), ("Oven", 0.35, 5), ("Discount", -0.15, 6))
        self.assertEqual([t["text"] for t in p["texts"] if t["group"] == "total"], ["Total", "$1.10"])
        self.assertEqual([i["amount"]["text"] for i in p["items"]], ["$0.90", "$0.35", "\u2212$0.15"])
        self.assertIn("add up to $1.10", said)
        for dots in (i["dots"] for i in p["items"]):
            self.assertEqual((dots["x"] % 16, dots["w"] % 16), (0, 0), "no dot is cut, and they line up")
        self.assertEqual([r["h"] for r in p["rolls"]], sorted(r["h"] for r in p["rolls"]), "the paper only opens")
        self.assertEqual({t["group"] for t in p["texts"]}, {"title", "source", "item-0", "item-1", "item-2", "total"})

    def test_a_profile_shows_each_published_cover_once(self):
        from PIL import Image
        project, record, entry = Project(self.dir), self.library["profile-grid"], {"start": 3.0, "end": 6.0}
        noise = np.random.default_rng(4)
        names = [f"cover-{n}.png" for n in range(11)]
        for name in names:
            Image.fromarray(noise.integers(0, 255, (12, 9, 3), np.uint8)).resize((720, 960), Image.NEAREST).save(self.dir / name)
        Image.new("RGB", (1280, 720)).save(self.dir / "wide.png")
        Image.new("RGB", (240, 320)).save(self.dir / "small.png")
        (self.dir / "copy.png").write_bytes((self.dir / names[0]).read_bytes())
        def run(covers, room=None, **given):
            with mock.patch.object(effects, "free_zones", lambda *_: room):
                return effects.profile_grid(project, entry, record, self.values("profile-grid", covers=covers, text="Follow", **given), None)[0]
        self.refuses("needs 6 or more", run, names[:5])
        self.refuses("is not in the project", run, [*names[:6], "../secret.png"])
        self.refuses("shows them upright", run, [*names[:6], "wide.png"])
        self.refuses("would be enlarged", run, [*names[:6], "small.png"])
        self.refuses("the same picture", run, [*names[:6], "copy.png"])
        self.refuses("before the covers can be seen", run, names, at=3.4)
        self.refuses("has to be read", run, names, at=5.5)
        project.font = lambda *_: Letters()
        full = run(names)
        self.assertEqual((len(full["wall"]), full["whole"], full["covers"], full["files"]), (9, 6, "frame", names[:9]), "complete rows of three")
        row = run(names, {"below 60": (60, 760, 1020, 1390)}, place="below")
        self.assertEqual((len(row["wall"]), row["whole"], row["covers"], row["files"]), (3, 3, "part", names[:3]))
        self.refuses("clear of the face", run, names, {"below 60": (60, 1200, 1020, 1390)}, place="below")
        # The check compares what is in each place with the picture that was given for it.
        shot = np.zeros((H, W, 3), np.uint8)
        for r, name in zip(full["wall"], names[:6]):
            x, y, w, h = (round(r[k]) for k in "xywh")
            shot[y:y + h, x:x + w] = np.asarray(Image.open(self.dir / name).resize((w, h)))
        def found(real):
            problems = []
            self.check().check_covers(project, full, names, {"read": [5.0]}, {"real": {5.0: real}}, problems)
            return problems
        self.assertEqual(found(shot), [])
        lost = shot.copy()
        lost[236:644, 387:693] = 30
        self.assertEqual(found(lost), ["cover: cover-1.png is not what is seen in its place: it did not load, or something is over it"])

    def test_a_tilt_to_either_side_gives_the_same_room(self):
        font = Letters()
        lean = lambda tilt: [l["lean"] for l in self.check().letters("tag", {"texts": [{"group": "tag", "text": "Ñu", "size": 100, "baseline": 500, "tilt": tilt}]}, (font, font))]
        self.assertEqual(lean(-3), lean(3))
        self.assertGreater(min(lean(-3)), 0)

    def test_a_before_and_after_needs_two_states(self):
        project, record, entry = Project(self.dir), self.library["before-after"], {"start": 3.0, "end": 6.0}
        old, new = {"src": "old.mp4", "label": "Old oven"}, {"src": "new.mp4", "label": "New oven"}
        run = lambda a, b: effects.before_after(project, entry, record, self.values("before-after", before=a, after=b, source="Clips: Crumb Theory"), None)
        self.refuses("the same clip at the same second", run, old, {**old, "label": "New oven"})
        self.refuses("the same name", run, old, {**new, "label": "old oven"})
        self.refuses("is not in the project", effects.clip_info, project, {**old, "from": 0, "crop": None}, 3)

    def test_the_marker_never_goes_on_a_person_nor_over_what_it_marks(self):
        project, record, entry = Project(self.dir), self.library["marker"], {"start": 3.0, "end": 6.0}
        shot = type("Shot", (), {"head": (380, 600, 700, 1000)})
        self.refuses("never on a person", effects.marker, project, entry, record, self.values("marker", on=[400, 700, 200, 80]), shot)
        check, plain = self.check(), np.full((H, W, 3), 240, np.uint8)
        loop = [[x, y, 14] for x, y in [(x, 280) for x in range(180, 520, 20)] + [(x, 400) for x in range(180, 520, 20)]]
        p = {"marks": {"on": [200, 300, 300, 70], "from": 1.0}, "leave": 2.0, "strokes": [{"points": loop}]}

        def found(real):
            problems = []
            check.check_stroke(p, {"all": [1.5]}, {"plain": {1.5: plain}, "real": {1.5: real}}, problems)
            return " ".join(problems)
        drawn = plain.copy()
        drawn[272:288, 170:510] = drawn[392:408, 170:510] = (224, 122, 31)
        self.assertEqual(found(drawn), "")
        self.assertIn("only 0% of the mark", found(plain))
        drawn[320:350, 200:500] = (224, 122, 31)
        self.assertIn("hides", found(drawn))

    def test_a_stamp_needs_one_thing_to_judge(self):
        project, record = Project(self.dir), self.library["stamp"]
        entry = {"start": 3.0, "end": 6.0}
        for given in ({}, {"on": [100, 300, 800, 300], "subject": "Bread needs sugar"}):
            values = self.values("stamp", text="FALSE", **given)
            project.font = lambda *a: None
            self.refuses('give either "on"', effects.ink_stamp, project, entry, record, values, None)

    def test_ticks_need_time_to_be_seen(self):
        project, record = Project(self.dir), self.library["live-checklist"]
        entry, late = {"start": 3.0, "end": 8.0}, {"text": "Bake", "at": 7.9}
        items = [{"text": "Weigh", "at": 4.0}, late]
        self.refuses("before it can be seen", effects.live_checklist, project, entry, record, {"items": [{"text": "Weigh", "at": 3.1}, late]}, None)
        self.refuses("the finished list has to be seen", effects.live_checklist, project, entry, record, {"items": items}, None)
        self.refuses("each tick needs", effects.live_checklist, project, entry, record, {"items": [items[0], {"text": "Bake", "at": 4.2}]}, None)

    def test_screenshots_and_areas_are_checked(self):
        shots = [{"src": "a.png", "click": [100, 200], "at": 4.0}, {"src": "b.png"}]
        self.assertEqual(self.values("cursor-walk", screens=shots, focus=[0, 0, 300, 200])["screens"], shots)
        self.refuses("from 2 to 6 screenshots", self.values, "cursor-walk", screens=shots[:1])
        self.refuses("each screenshot is", self.values, "cursor-walk", screens=[{"src": "a.png", "click": [100]}, shots[1]])
        self.refuses("in pixels of the screenshot", self.values, "cursor-walk", screens=shots, focus=[0, 0, 0, 200])
        self.assertNotIn("label", self.values("word-window", word="BREAD", clip={"src": "oven.mp4"})["clip"])
        self.refuses('"clip" is', self.values, "word-window", word="BREAD", clip={"src": "oven.mp4", "label": "Oven"})

    def test_an_effect_on_the_whole_frame_needs_no_speaker(self):
        project = Project(self.dir)
        entry = {"id": "sold", "effect": "full-figure", "start": 9.0, "end": 12.0, "values": {"value": 62, "label": "of the bread was sold before noon", "source": "Crumb Theory's sales, 2026"}}
        self.assertIsNone(project.layers(entry)[1])
        effects.check_entry(project, dict(entry), self.library, [])

    def test_the_seconds_of_an_effect_stay_where_they_can_be_seen(self):
        moment = effect_frames.moment
        self.assertEqual(moment("at", None, 2.0, 3.0, 5.0, "why"), 3.0)
        self.assertEqual(moment("at", None, 9.0, 3.0, 5.0, "why"), 5.0)
        self.assertEqual(moment("at", 4.2, 9.0, 3.0, 5.0, "why"), 4.2)
        self.refuses('"at" is 2.00 s and has to be between 3.00 and 5.00 s', moment, "at", 2.0, 4.0, 3.0, 5.0, "why")
        self.refuses("it is 1.0 s too short", moment, "at", None, 4.0, 5.0, 4.0, "why")

    def test_the_disc_covers_the_share_of_the_frame_that_the_figure_says(self):
        rows, cols = np.mgrid[0:H, 0:W] + 0.5
        for percent, y in ((30, 810), (62, 810), (99, 960)):
            disc = effect_frames.disc_of(percent, y)
            covered = ((cols - disc["x"]) ** 2 + (rows - disc["y"]) ** 2 <= disc["r"] ** 2).mean()
            self.assertAlmostEqual(covered * 100, percent, delta=0.1)
        project, record, entry = Project(self.dir), self.library["full-figure"], {"start": 9.0, "end": 12.0}
        self.refuses("from 30 to 99", effect_frames.full_figure, project, entry, record, self.values("full-figure", value=12, label="of the bread was sold", source="Crumb Theory"), None)

    def test_what_is_shared_out_adds_up(self):
        parts = [{"label": "Ana", "value": 23.5}, {"label": "Leo", "value": 41.25}, {"label": "Sam", "value": 0.25}]
        form = {"prefix": "", "suffix": " €", "decimals": 2, "thousands": ".", "decimal": ","}
        self.assertEqual(effect_frames.total_of({"parts": parts, "format": form})[:2], (65, "65"))
        self.assertEqual(effect_frames.total_of({"parts": parts[:2], "format": form})[:2], (64.75, "64,75"))
        tenths = [{"label": "Ana", "value": 0.1}, {"label": "Leo", "value": 0.2}]
        self.assertEqual(effect_frames.total_of({"parts": tenths, "format": form})[:2], (0.3, "0,30"))
        project, record, entry = Project(self.dir), self.library["share-out"], {"start": 9.0, "end": 13.0}
        self.refuses("a part with nothing", effect_frames.share_out, project, entry, record, self.values("share-out", title="The bill", parts=[parts[0], {"label": "Leo", "value": 0}]), None)

    def test_an_object_passes_to_the_next_effect_only_when_it_is_the_same(self):
        plain = {"prefix": "", "suffix": "", "decimals": 0, "thousands": ".", "decimal": ","}
        sold = ("full-figure", {"value": 62, "format": plain})
        bill = lambda *amounts, **form: ("share-out", {"parts": [{"label": "x", "value": n} for n in amounts], "format": {**plain, "suffix": " €", **form}})
        self.assertEqual(effect_frames.join(("eclipse", {}), sold), {"ring": True})
        self.assertEqual(effect_frames.join(sold, bill(20, 42)), {"suffix": " €"})
        self.assertIsNone(effect_frames.join(sold, bill(20, 43)))
        self.assertIsNone(effect_frames.join(sold, bill(20, 42, prefix="$", suffix="")))
        self.assertIsNone(effect_frames.join(sold, ("eclipse", {})))

    def test_what_webgl_draws_travels_with_its_helper(self):
        project = Project(self.dir)
        entry = {"id": "cold", "effect": "eclipse", "start": 9.0, "end": 12.0, "asked": "x"}
        effects.write(project, [(entry, self.library["eclipse"], {"start": 9.0, "end": 12.0}, False)])
        page = (self.dir / "index.html").read_text()
        self.assertLess(page.index("assets/effects/gl.js"), page.index("assets/effects/eclipse.js"))
        self.assertTrue((self.dir / "assets/effects/gl.js").is_file())
        self.assertEqual(Project(self.dir).clean, PAGE)

    def test_the_page_shows_the_next_screenshot_after_each_click(self):
        from PIL import Image
        check, project = self.check(), Project(self.dir)
        shots = [np.full((1400, 980, 3), 245, np.uint8) for _ in range(3)]
        for n, shot in enumerate(shots):
            shot[200:260, 100:100 + 260 * (n + 1)] = (17, 45, 91)       # a bar that grows with each click
            Image.fromarray(shot).save(self.dir / f"{n}.png")
        p = {"box": {"x": 50, "y": 250, "w": 980, "h": 1492}, "bar": 92, "scale": 1.0, "clicks": [{"at": 4.0}, {"at": 5.0}], "path": [{"scroll1": 0}, {"scroll1": 0}]}

        def seen(*order):
            real = {}
            for click, n in zip(p["clicks"], order):
                real[project.frame(click["at"] + 0.1)] = frame = np.zeros((H, W, 3), np.uint8)
                frame[342:1742, 50:1030] = shots[n]
            problems = []
            check.check_page(project, p, ["0.png", "1.png", "2.png"], {"real": real}, problems)
            return " ".join(problems)
        self.assertEqual(seen(1, 2), "")
        self.assertIn("does not show 1.png", seen(0, 2))
        self.assertIn("does not show 2.png", seen(1, 1))

    def test_changing_the_parameters_by_hand_shows(self):
        params = {"size": 200, "lines": [{"text": "STARTER"}]}
        sealed = {**params, "stamp": effects.stamp(params)}
        self.assertEqual(effects.stamp(sealed), sealed["stamp"])
        self.assertNotEqual(effects.stamp({**sealed, "size": 210}), sealed["stamp"])

    def test_free_rows_and_head(self):
        busy = np.zeros((H, W), bool)
        busy[400:460, 200:900] = True
        self.assertEqual(effects.clear_rows(busy, 60, 1020, 210, 700), (460, 700))
        shot = np.zeros((H, W, 3), np.uint8)
        shot[...] = (0, 255, 0)
        shot[500:1920, 340:740] = (120, 90, 70)
        body = silhouette(shot)
        self.assertEqual(int(body.sum()), 1420 * 400)
        self.assertEqual(head((400, 700, 680, 980), body)[1], 500)

    def test_lines_are_cut_between_words(self):
        self.assertEqual(splits("one two three", 2), [["one two three"], ["one", "two three"], ["one two", "three"]])
        self.assertEqual(len(Tree(PAGE).nodes), 10)

    def test_the_soft_edge_of_a_letter_is_not_taken_for_a_dot(self):
        check = self.check()
        coded, letter = np.full((H, W), -1, np.int16), {"baseline": 600, "size": 56, "code": 5}
        coded[560, 200:260] = 5                                 # an edge, one pixel high and longer than the dot is large
        coded[592:599, 500:507] = 5
        self.assertEqual(check.find(coded, letter)[:4], (592, 599, 500, 507))
        coded[592:599, 500:507] = -1
        self.assertEqual(check.find(coded, letter)[:4], (560, 561, 200, 260))

    def test_a_shadow_on_the_face_is_not_covering_it(self):
        check = self.check()

        class Seen:
            def boxes(self, shot):
                return [(400, 700, 680, 980)]

            def people(self, shot):
                return np.ones((H, W), bool)
        plain = np.full((H, W, 3), (200, 150, 120), np.uint8)
        shaded, covered = (plain * 0.7).astype(np.uint8), plain.copy()
        covered[700:800, 400:680] = (17, 45, 91)

        def found(real):
            problems = []
            check.check_face({}, False, {"all": [1.0]}, {"plain": {1.0: plain}, "real": {1.0: real}}, Seen(), problems)
            return problems
        self.assertEqual(found(plain), [])
        self.assertEqual(found(shaded), [])
        self.assertIn("face: at 1.00 s it covers", found(covered)[0])

        def punched(real):
            problems = []
            check.check_face({"speaker": "gray", "contrast": 1.12, "start": 0.0, "leave": 2.0}, True, {"all": [1.0]}, {"plain": {1.0: plain}, "real": {1.0: real}}, Seen(), problems)
            return problems
        self.assertEqual(punched(check.gray(plain, 1.12)), [])
        self.assertIn("black and white and is not", punched(plain)[0])


if __name__ == "__main__":
    unittest.main()
