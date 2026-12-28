"""Offline tests of the pace of a video. Run from the plugin: uv run -q --with numpy python -m unittest tests/test_pace.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/edit-short-video/scripts/check-pace.py"
try:
    import numpy as np
    spec = spec_from_file_location("check_pace", SCRIPT)
    pace = module_from_spec(spec)
    spec.loader.exec_module(pace)
except ImportError:
    pace = None


@unittest.skipIf(pace is None, "needs numpy")
class Pace(unittest.TestCase):
    def video(self, seconds):
        return np.full((seconds * pace.FPS, pace.H, pace.W, 3), 40, np.uint8)

    def stretches(self, frames, gap=2):
        return pace.stretches_of(pace.news_of(frames), gap)

    def test_a_still_video_is_one_stretch(self):
        self.assertEqual(self.stretches(self.video(6)), [(0, 6)])

    def test_a_new_screen_ends_the_stretch(self):
        frames = self.video(6)
        frames[25:] = 200
        self.assertEqual(self.stretches(frames), [(0, 2.5), (2.5, 6)])

    def test_what_was_there_a_moment_ago_is_not_new(self):
        blink = self.video(6)
        blink[1::4] = blink[3::4] = 200                                 # two screens in turns, as a loop
        self.assertEqual(len(self.stretches(blink)), 1)

    def test_a_small_change_does_not_count(self):
        frames = self.video(6)
        frames[30:, 96:108, 30:78] = 230                                # one line of subtitle: under 8% of the frame
        self.assertEqual(self.stretches(frames), [(0, 6)])
        frames[30:, 60:140] = 230
        self.assertEqual(self.stretches(frames), [(0, 3), (3, 6)])

    def test_a_pause_to_read_is_not_an_empty_stretch(self):
        text = "one two three four five six seven eight".split()
        self.assertEqual(pace.judge(4, 6.8, False, [], text)[0], "read")
        self.assertEqual(pace.judge(4, 6.8, False, text, text), ("EMPTY", "nothing new to read"))
        self.assertEqual(pace.judge(4, 6.8, False, [], text[:2])[0], "EMPTY")
        self.assertEqual(pace.judge(4, 6.8, False, ["one", "one"], ["one"])[1], "nothing new to read")

    def test_the_closing_can_stay_but_not_forever(self):
        call = "Save it for your next loaf".split()
        self.assertEqual(pace.judge(40, 43.5, True, call, call)[0], "read")
        self.assertEqual(pace.judge(40, 46, True, call, call)[0], "EMPTY")
        self.assertEqual(pace.judge(40, 43.5, True, [], [])[0], "EMPTY")

    def test_words_are_compared_without_accents_or_signs(self):
        self.assertEqual(pace.words_in(["¡Guárdalo!", "a 3 de 41"]), ["guardalo", "3", "de", "41"])

    def test_the_words_of_a_transcript_or_of_a_cut(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "words.json"
            words = [{"word": " Bread", "start": 1.1, "end": 1.4}]
            for data in (words, {"words": words}, {"segments": [{"words": words}]}):
                path.write_text(json.dumps(data))
                self.assertEqual(pace.spoken(path, 1.1), [("Bread", 1.0)])
            path.write_text("[]")
            self.assertRaises(ValueError, pace.spoken, path, 1)

    def test_it_fails_when_it_cannot_tell(self):
        run = lambda *args: subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
        without = run("missing.mp4")
        self.assertEqual(without.returncode, 2)
        self.assertIn("--topic", without.stderr)
        self.assertEqual(run("missing.mp4", "--no-opening").returncode, 2)


if __name__ == "__main__":
    unittest.main()
