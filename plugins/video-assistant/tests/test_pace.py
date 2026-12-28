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

    def test_what_comes_in_little_by_little_is_not_still(self):
        written = self.video(4)
        for t in range(14, 32):
            written[t:, 90:108, 6 * (t - 14):6 * (t - 13)] = 230          # a line that is written for 1.8 s
        self.assertEqual(self.stretches(written), [])
        self.assertEqual(pace.quiet([0] * 10 + [.02] * 3 + [0] * 4), 1)
        self.assertEqual(pace.quiet([0] * 10 + [.02] * 2 + [0] * 4), 1.6)       # a subtitle that changes does not count

    def test_the_middle_is_marked_also_with_text_to_read(self):
        text = "one two three four five six seven eight".split()
        kind, why = pace.judge(4, 6.8, False, [], text)
        self.assertEqual(kind, "STILL")
        self.assertIn("one part at a time", why)
        self.assertEqual(pace.judge(4, 6.8, False, text, text), ("STILL", "nothing to look at but what was already there"))

    def test_the_closing_can_stay_to_be_read_but_not_forever(self):
        call = "Save it for your next loaf".split()
        self.assertEqual(pace.judge(40, 43.1, True, [], call)[0], "read")
        self.assertEqual(pace.judge(40, 43, True, call, call)[0], "read")
        self.assertEqual(pace.judge(40, 43.5, True, call, call)[0], "LONG")
        self.assertEqual(pace.judge(40, 44.2, True, [], call * 5)[0], "LONG")
        self.assertEqual(pace.judge(40, 42.5, True, [], [])[0], "LONG")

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
        with tempfile.TemporaryDirectory() as temp:
            holds = Path(temp) / "holds.json"
            holds.write_text(json.dumps([{"start": 1, "end": 3, "reason": " "}]))
            self.assertIn("its reason", run("missing.mp4", "--no-opening", "--holds", str(holds)).stderr)


if __name__ == "__main__":
    unittest.main()
