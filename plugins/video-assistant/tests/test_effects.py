"""Offline tests of the effects. Run from the plugin:
uv run -q --with numpy --with pillow --with uharfbuzz --with fonttools --with brotli --with scipy --with skia-pathops python -m unittest tests/test_effects.py
Without those packages only the records and the components are tested."""
import contextlib
import io
import json
import os
import re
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

PAGE = """<!doctype html><html><head><style>:root{--accent:#E07A1F;--text:var(--light);--light:#FFF8EC}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="20" data-width="1080" data-height="1920" data-fps="30">
  <div id="cam"><video id="a-roll" src="clip.mp4" data-start="0" data-duration="20" data-has-audio="true"></video></div>
  <video id="cut-01" src="cut.webm" data-start="2" data-duration="6"></video>
  <div id="sub">Text with a > sign</div>
</div>
<script>window.__timelines = {}; if (1 < 2) window.__timelines["main"] = 1;</script>
</body></html>"""


BANNED = r"Math\.random|\bDate\b|performance\.now|requestAnimationFrame|setTimeout|setInterval|\bfetch\(|getBoundingClientRect"


class Letters:
    """A font in which every letter is half as wide as its size, for what does not depend on the brand's."""
    weight, cap = 700, 0.7

    def ink(self, text):
        return 0, 0.7, 0.5 * len(text), 0.2

    def top(self, base, size):
        return base - size

    def letters(self, text, size, left, baseline, scale=1):
        return [(c, np.ones((4, 4), bool)) for c in text]


class Library(unittest.TestCase):
    def test_every_effect_is_complete_and_generic(self):
        folders = [p for p in LIBRARY.iterdir() if p.is_dir() and p.name[0] != "."]
        self.assertGreaterEqual(len(folders), 21)
        table = lambda script, name: (SKILL / "scripts" / script).read_text().split(f"\n{name} = ")[1].split("}")[0]
        plan, frames = table("effects.py", "PLAN"), table("effect_frames.py", "FRAMES")
        shared = (LIBRARY / "gl.js").read_text()
        self.assertNotRegex(shared, BANNED)
        for folder in folders:
            with self.subTest(folder.name):
                record = json.loads((folder / "effect.json").read_text())
                self.assertEqual(record["id"], folder.name)
                for key in ("what", "moments", "use", "avoid", "layouts", "values", "limits", "sound", "alternatives"):
                    self.assertTrue(record[key], key)
                self.assertIn(record["layer"], ("behind", "front", "around"))
                self.assertGreaterEqual(record["limits"]["perVideo"], 1)
                self.assertIn(f'"{folder.name}"', frames if "covers" in record else plan)
                if "covers" in record:                          # it takes the whole frame: it needs no speaker, and one is enough in a video
                    self.assertEqual((record["covers"], record["layer"], record["limits"]["perVideo"]), ("frame", "front", 1))
                    self.assertFalse({"camera", "cutout"} & set(record["needs"]))
                    self.assertFalse({"split", "full-camera", "around", "cutout"} & set(record["layouts"]))
                code, style = (folder / "component.js").read_text(), (folder / "component.css").read_text()
                self.assertIn(f'["{folder.name}"] = function', code)
                if folder.name != "marker":                     # it writes no text: check-effect.py looks for its stroke
                    self.assertRegex(code, r"dataset\.(read|drawn)\b")
                self.assertEqual("webgl" in record["needs"], "effectsGL(" in code)
                moves = lambda first, last: set(re.findall(rf"fromTo\(([\w.]+), \{{[^{{}}]*autoAlpha: {first}[^{{}}]*\}}, \{{[^{{}}]*autoAlpha: {last}\b", code))
                self.assertLessEqual(moves(1, 0), moves(0, 1), "what only leaves with autoAlpha is lost when the render rehearses the timeline: use opacity")
                self.assertNotRegex(code, BANNED)
                self.assertNotRegex(style, r"animation|transition|@import")
                self.assertIn(f".fx-{folder.name}{{font-variant-ligatures:none;", style, "a joined fi has no i of its own")
                self.assertIn('font-variation-settings:"opsz" 72;', style, "the script measures the letters at that optical size")
                for color in re.findall(r"#[0-9a-fA-F]{3,8}\b", code + style):
                    self.assertIn(color, ("#fff", "#000"), "colors come from the brand tokens")
                self.assertNotRegex(code + style, r"font-family\s*:\s*[^v;]|fontFamily")
                for rule in re.findall(r"(?m)^([^{}/]+)\{", style):
                    self.assertTrue(rule.startswith(f".fx-{folder.name}"), rule)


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
