"""Offline tests of the effects. Run from the plugin:
uv run -q --with numpy --with pillow --with uharfbuzz --with fonttools --with brotli --with scipy python -m unittest tests/test_effects.py
Without those packages only the records and the components are tested."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/edit-short-video"
LIBRARY = SKILL / "assets/effects"
sys.path.insert(0, str(SKILL / "scripts"))
try:
    import numpy as np
    import effects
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


class Library(unittest.TestCase):
    def test_every_effect_is_complete_and_generic(self):
        folders = [p for p in LIBRARY.iterdir() if p.is_dir()]
        self.assertGreaterEqual(len(folders), 8)
        plan = (SKILL / "scripts/effects.py").read_text().split("PLAN = ")[1].split("}")[0]
        for folder in folders:
            with self.subTest(folder.name):
                record = json.loads((folder / "effect.json").read_text())
                self.assertEqual(record["id"], folder.name)
                for key in ("what", "moments", "use", "avoid", "layouts", "values", "limits", "sound", "alternatives"):
                    self.assertTrue(record[key], key)
                self.assertIn(record["layer"], ("behind", "front", "around"))
                self.assertIn(f'"{folder.name}"', plan)
                code, style = (folder / "component.js").read_text(), (folder / "component.css").read_text()
                self.assertIn(f'["{folder.name}"] = function', code)
                self.assertIn("dataset.read", code)
                for banned in ("Math.random", "Date", "performance.now", "requestAnimationFrame", "setTimeout", "fetch(", "getBoundingClientRect"):
                    self.assertNotIn(banned, code)
                self.assertNotRegex(style, r"animation|transition|@import")
                self.assertIn(f".fx-{folder.name}{{font-variant-ligatures:none;", style, "a joined fi has no i of its own")
                for color in re.findall(r"#[0-9a-fA-F]{3,8}\b", code + style):
                    self.assertIn(color, ("#fff", "#000"), "colors come from the brand tokens")
                self.assertNotRegex(code + style, r"font-family\s*:\s*[^v;]|fontFamily")
                for rule in re.findall(r"(?m)^([^{}/]+)\{", style):
                    self.assertTrue(rule.startswith(f".fx-{folder.name}"), rule)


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
        from importlib.util import module_from_spec, spec_from_file_location
        spec = spec_from_file_location("check_effect", SKILL / "scripts/check-effect.py")
        check = module_from_spec(spec)
        spec.loader.exec_module(check)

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
