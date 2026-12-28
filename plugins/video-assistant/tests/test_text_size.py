"""Offline tests of the size of the text of a video. Run from the plugin:
uv run -q --python 3.11 --with numpy --with pillow --with rapidocr-onnxruntime python -m unittest tests/test_text_size.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/edit-short-video/scripts/check-text-size.py"
sys.path.insert(0, str(SCRIPT.parent))
try:
    import frame_text
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    spec = spec_from_file_location("check_text_size", SCRIPT)
    check = module_from_spec(spec)
    spec.loader.exec_module(check)
except ImportError:
    check = None


def screen(*lines):
    """A frame of 1080x1920 with [(text, font size, y)]."""
    image = Image.new("RGB", (1080, 1920), (24, 30, 42))
    for text, size, y in lines:
        ImageDraw.Draw(image).text((90, y), text, font=ImageFont.load_default(size), fill=(244, 238, 226))
    return image


@unittest.skipIf(check is None, "needs numpy, pillow and rapidocr-onnxruntime")
class TextSize(unittest.TestCase):
    def run_on(self, image, *more, allow=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "frame.png"
            image.save(path)
            if allow is not None:
                (Path(temp) / "small-text.json").write_text(json.dumps(allow))
                more += ("--allow", str(Path(temp) / "small-text.json"))
            done = subprocess.run([sys.executable, str(SCRIPT), str(path), *more], capture_output=True, text=True)
            return done.returncode, done.stdout + done.stderr

    def test_the_size_is_the_one_seen(self):
        for size in (36, 48, 60, 96):
            for text in ("Rises twice in the oven", "Save it for later", "BAKE IT TODAY"):
                [(_, seen, _)] = frame_text.read(np.array(screen((text, size, 700)))[:, :, ::-1].copy())
                self.assertLess(abs(seen / size - 1), .12, (text, size, seen))

    def test_a_frame_that_must_fail(self):
        code, said = self.run_on(screen(("It rises", 120, 500), ("The second rise is in the oven", 46, 700), ("Source: Crumb Lab", 36, 900)))
        self.assertEqual(code, 1)
        self.assertEqual(said.count("SMALL"), 2)
        self.assertIn("it needs 56", said)
        self.assertIn("it needs 48", said)

    def test_a_frame_that_must_pass(self):
        code, said = self.run_on(screen(("It rises", 120, 500), ("The second rise is in the oven", 58, 700), ("Source: Crumb Lab", 49, 900)))
        self.assertEqual(code, 0, said)
        self.assertIn("3 texts measured", said)

    def test_what_is_declared_passes_only_in_its_zone_and_with_a_reason(self):
        small = screen(("It rises", 120, 500), ("Settings", 30, 900))
        entry = {"start": 0, "end": 1, "box": [60, 860, 400, 120], "reason": "menu of the real screen"}
        self.assertEqual(self.run_on(small, allow=[entry])[0], 0)
        self.assertEqual(self.run_on(small, allow=[{**entry, "box": [60, 100, 400, 120]}])[0], 1)
        self.assertEqual(self.run_on(small, allow=[{**entry, "reason": ""}])[0], 2)

    def test_the_lines_of_a_text_are_measured_together(self):
        sizes = lambda *given: [round(s) for _, s, *_ in check.judged([(text, size, (90, y, 600, size)) for text, size, y in given])]
        self.assertEqual(sizes(("The second rise,", 51, 0), ("is in the oven", 55, 62)), [53, 53])
        self.assertEqual(sizes(("The second rise", 64, 0), ("is in the oven", 50, 70)), [64, 50])

    def test_what_counts_as_a_sentence(self):
        line = lambda text, y=0, x=90: (text, 50, (x, y, 600, 40))
        least = lambda *lines: [l for *_, l in check.judged(list(lines))]
        self.assertEqual(least(line("The second rise is in the oven")), [56])
        self.assertEqual(least(line("The second rise"), line("is in the oven", 60)), [56, 56])
        self.assertEqual(least(line("The second rise"), line("Tare the bowl", 200)), [48, 48])
        self.assertEqual(least(line("Source: Crumb Lab, the oven"), line("test of the second rise", 60)), [48, 48])
        self.assertEqual(least(line("The oven was off."), line("Source: Crumb Lab", 60)), [56, 48])
        for text in ("Second rise", "24 of 144 pieces", "Scooped from bag 158 g", "Source: Crumb Lab, the oven test", "crumb.example/guide for the oven", "@crumb on the second rise",
                     "Crumb Lab, the oven test, May 2026", "const rise = oven(dough, 20)", "$ npm run bake all the loaves"):
            self.assertEqual(least(line(text)), [48], text)

    def test_a_text_counts_at_the_size_it_keeps_while_it_is_read(self):
        at = lambda n, size: (n, "Second rise", size, (90, 500, size * 6, size), 48)
        self.assertAlmostEqual(check.settled([at(0, 20), at(1, 35), at(2, 60), at(3, 60), at(4, 60)])[0], 60)
        self.assertAlmostEqual(check.settled([at(0, 60), at(1, 40), at(2, 40), at(3, 40)])[0], 50)
        noisy = [at(n, 36) for n in range(6)]
        noisy[2:4] = [(n, "Second rise", 55, (90, 500, 216, 36), 48) for n in (2, 3)]              # a busy picture behind two of the frames
        self.assertAlmostEqual(check.settled(noisy)[0], 36)

    def test_it_follows_a_text_and_tells_two_apart(self):
        a, b = ("Second rise", 50, (90, 500, 300, 50), 48), ("First rise", 50, (90, 1500, 300, 50), 48)
        self.assertEqual([len(t) for t in check.follow([[a, b], [a], [a, b]])], [3, 2])

    def test_it_fails_when_it_cannot_tell(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "missing.mp4"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)


if __name__ == "__main__":
    unittest.main()
