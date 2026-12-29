"""Offline tests of optimize-images. The photos come inside scikit-image's package. Run from the plugin:
uv run -q --python 3.11 --with-requirements tests/optimize-images.txt python -m unittest tests/test_optimize_images.py
Add -k Light., -k Compress., -k Files. or -k Originals. to run one group; the four run well at the same time."""
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/optimize-images"
sys.path.insert(0, str(SKILL / "scripts"))
import light
import numpy as np
import optimize_images as tool
import skimage
from PIL import Image, ImageCms, ImageDraw, ImageFont, PngImagePlugin
from scipy import ndimage

DATA = Path(skimage.__file__).parent / "data"
GOOD = ("astronaut.png", "coffee.png", "chelsea.png", "rocket.jpg", "motorcycle_left.png")


def photo(name):
    return np.asarray(Image.open(DATA / name).convert("RGB"))


def stops(rgb, value, channels=(1, 1, 1)):
    """The same photo as the camera would have taken it with other light."""
    return light.to_srgb(np.minimum(light.to_linear(rgb) * 2.0**value * np.array(channels, np.float32), 1))


def noisy(rgb, sigma):
    return np.clip(rgb + np.random.default_rng(1).normal(0, sigma, rgb.shape), 0, 255).astype(np.uint8)


def soft(rgb, sigma):
    return ndimage.gaussian_filter(rgb.astype(float), (sigma, sigma, 0)).astype(np.uint8)


def stage(color=(1.0, 1.0, 1.0)):
    """A dark room with a lit screen, a speaker under a spotlight and colored light on the wall."""
    ys, xs = np.mgrid[0:600, 0:960] / np.array([600, 960]).reshape(2, 1, 1)
    room = 0.012 + 0.10 * np.exp(-(((xs - 0.3) / 0.35) ** 2 + ((ys - 0.2) / 0.5) ** 2))
    linear = room[..., None] * np.array(color, np.float32)
    linear[60:260, 520:900] = (0.80, 0.86, 0.95)
    linear[110:130, 560:820] = (0.05, 0.06, 0.10)
    body = ((xs - 0.32) / 0.05) ** 2 + ((ys - 0.62) / 0.2) ** 2 < 1
    head = ((xs - 0.32) / 0.03) ** 2 + ((ys - 0.36) / 0.065) ** 2 < 1
    linear[body] = (0.05, 0.05, 0.07)
    linear[head] = (0.42, 0.27, 0.19)
    texture = np.random.default_rng(3).normal(1, 0.02, linear.shape[:2])[..., None]
    return light.to_srgb((linear * texture).astype(np.float32))


def backlit(face=(0.055, 0.034, 0.024)):
    """A person in shadow in front of a bright screen."""
    ys, xs = np.mgrid[0:600, 0:960] / np.array([600, 960]).reshape(2, 1, 1)
    linear = np.full((600, 960, 3), 0.42, np.float32)
    linear[40:260, 80:600] = (0.93, 0.95, 0.97)
    linear[((xs - 0.7) / 0.11) ** 2 + ((ys - 0.95) / 0.4) ** 2 < 1] = (0.012, 0.012, 0.016)
    linear[((xs - 0.7) / 0.05) ** 2 + ((ys - 0.42) / 0.11) ** 2 < 1] = face
    texture = np.random.default_rng(4).normal(1, 0.02, linear.shape[:2])[..., None]
    return light.to_srgb((linear * texture).astype(np.float32)), (0.655, 0.33, 0.09, 0.18)


def screenshot(size=(900, 560)):
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, size[0], 44), fill=(28, 36, 52))
    for line in range(18):
        color = ((30, 30, 30), (190, 40, 40), (30, 90, 200))[line % 3]
        draw.text((24, 60 + line * 27), f"{line:02} const total = items.reduce((a, b) => a + b, 0)", fill=color,
                  font=ImageFont.load_default(15))
    return image


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = tool.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Light(unittest.TestCase):
    def fixes(self, rgb, step, value, better, **options):
        """The step is applied within its limit and the value it corrects improves without a cost."""
        out, report = light.correct(rgb, **options)
        self.assertIn(step, report["applied"], report)
        limit = light.LIMITS["darken" if value == "median" else step]
        if step != "white_balance":  # its limit is the gain of a channel, checked on its own
            self.assertLessEqual(abs(report["applied"][step]), limit + 1e-6)
        before, after = report["before"], report["after"]
        self.assertTrue(better(before[value], after[value]), f"{value}: {before[value]} to {after[value]}")
        self.assertLessEqual(after["burnt"], before["burnt"] + light.COSTS["burnt"] * len(report["applied"]))
        return out, report

    def test_good_photos_come_out_the_same(self):
        for name in GOOD:
            with self.subTest(name):
                rgb = photo(name)
                out, report = light.correct(rgb)
                self.assertIs(out, rgb, report["applied"])
                self.assertIn("nothing to correct", light.sentence(report))

    def test_dark(self):
        for name in GOOD:
            with self.subTest(name):
                self.fixes(stops(photo(name), -1.5), "exposure", "white_point", lambda a, b: b > a + 0.1)

    def test_overexposed(self):
        out, _ = self.fixes(stops(photo("chelsea.png"), 2), "exposure", "median", lambda a, b: b < a - 3)
        self.assertGreater(int(out.max()), 250)  # white stays white

    def test_a_mostly_burnt_photo_is_only_reported(self):
        rgb = stops(photo("motorcycle_left.png"), 3)
        out, report = light.correct(rgb)
        self.assertNotIn("exposure", report["applied"])
        self.assertIn("no detail to recover", light.sentence(report))

    def test_cast(self):
        for name, color in (("astronaut.png", (1.25, 1, 0.6)), ("motorcycle_left.png", (1.25, 1, 0.6)),
                            ("astronaut.png", (0.85, 1.1, 0.8)), ("motorcycle_left.png", (0.85, 1.1, 0.8))):
            with self.subTest(name, color=color):
                self.fixes(stops(photo(name), 0, color), "white_balance", "cast", lambda a, b: b < a - 2)

    def test_white_balance_never_moves_a_channel_past_its_limit(self):
        gray = stops(np.full((200, 200, 3), 150, np.uint8), 0, (1.25, 1, 0.6))
        before = light.to_linear(gray)[0, 0]
        after = light.to_linear(light.apply_step(gray, "white_balance", 1.0))[0, 0]
        gains = after / before
        most = (1 + light.LIMITS["white_balance"]) / (1 - light.LIMITS["white_balance"])
        self.assertLessEqual(float(gains.max() / gains.min()), most * 1.03)

    def test_flat_noisy_soft_and_dull(self):
        flat = (photo("astronaut.png") * 0.42 + 80).astype(np.uint8)
        self.fixes(flat, "contrast", "contrast", lambda a, b: b > a + 8)
        for name in ("astronaut.png", "coffee.png"):
            self.fixes(noisy(photo(name), 14), "denoise", "color_noise", lambda a, b: b < a / 3)
        self.fixes(soft(photo("coffee.png"), 1.6), "sharpen", "blur", lambda a, b: b < a - 0.02)
        gray = photo("coffee.png").mean(-1, keepdims=True)
        dull = (gray + (photo("coffee.png") - gray) * 0.2).astype(np.uint8)
        self.fixes(dull, "saturation", "saturation", lambda a, b: b > a)

    def test_a_black_and_white_photo_stays_so(self):
        gray = np.repeat(photo("astronaut.png").mean(-1, keepdims=True).astype(np.uint8), 3, -1)
        self.assertIs(light.correct(gray)[0], gray)

    def test_the_light_of_a_stage_is_not_an_error(self):
        for color in ((1, 1, 1), (0.25, 0.4, 2.2), (2.2, 0.4, 1.6), (2.2, 1.0, 0.3)):
            with self.subTest(color=color):
                rgb = stage(color)
                out, report = light.correct(rgb, subject=(0.29, 0.295, 0.06, 0.13))
                self.assertIs(out, rgb, report["applied"])

    def test_a_backlit_face_is_lifted_and_the_screen_stays(self):
        rgb, face = backlit()
        out, report = self.fixes(rgb, "subject", "subject_light", lambda a, b: b > a + 5, subject=face)
        screen = (slice(60, 240), slice(100, 580))
        self.assertLessEqual(int(np.abs(out[screen].astype(int) - rgb[screen]).max()), 2)
        area = (slice(215, 290), slice(650, 695))
        hue = lambda a: np.degrees(np.arctan2(*light.lab(light.to_linear(a[area])).mean((0, 1))[[2, 1]]))
        self.assertLess(abs(float(hue(out) - hue(rgb))), 3)  # the same skin, with more light

    def test_a_dark_skin_in_good_light_is_left_alone(self):
        rgb, face = backlit(face=(0.17, 0.10, 0.07))
        self.assertIs(light.correct(rgb, subject=face)[0], rgb)
        measured = light.measure(rgb, face)["subject_light"]
        self.assertIs(light.correct(rgb, subject=face, lit=measured)[0], rgb)

    def test_a_known_face_in_shadow_is_lifted_towards_its_own_light(self):
        rgb, face = backlit(face=(0.17, 0.10, 0.07))
        _, report = light.correct(rgb, subject=face, lit=69)
        self.assertIn("subject", report["applied"])
        self.assertLess(report["after"]["subject_light"], 69)

    def test_by_hand(self):
        rgb = stops(photo("astronaut.png"), -1.5)
        self.assertIs(light.correct(rgb, by_hand={"exposure": 0})[0], rgb)
        _, report = light.correct(photo("astronaut.png"), by_hand={"exposure": 0.3})
        self.assertEqual(report["applied"], {"exposure": 0.3})

    def test_a_correction_that_makes_it_worse_is_dropped(self):
        real, light.apply_step = light.apply_step, lambda rgb, *_: np.full_like(rgb, 255)
        try:
            rgb = stops(photo("astronaut.png"), -1.5)
            out, report = light.correct(rgb)
        finally:
            light.apply_step = real
        self.assertIs(out, rgb)
        self.assertIn("burnt", report["dropped"]["exposure"])

    def test_the_reference_says_the_same_margins(self):
        text = (SKILL / "references/light-margins.md").read_text()
        cost = {f"{name} (cost)": value for name, value in light.COSTS.items()}
        for values in (light.MARGINS, light.LIMITS, cost):
            for name, value in values.items():
                found = re.search(rf"\| `{re.escape(name)}` \| ([\d.]+)", text)
                self.assertIsNotNone(found, f"{name} is not in light-margins.md")
                self.assertEqual(float(found.group(1)), value, name)


class Compress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = Image.fromarray(photo("coffee.png")).resize((480, 320), Image.LANCZOS)

    def test_smallest_file_over_the_floor(self):
        for form in ("avif", "webp", "jpeg"):
            with self.subTest(form):
                best = tool.smallest(self.image, form, 80)
                self.assertGreaterEqual(best["score"], 80)
                self.assertAlmostEqual(tool.score(self.image, best["data"]), best["score"], places=3)
                one_less = tool.encode(self.image, form, best["quality"] - 1, best["color"] == "full")
                self.assertLess(tool.score(self.image, one_less), 80)

    def test_color_is_kept_whole_when_that_weighs_less(self):
        # Fine red and blue detail: with half the color, only a very high quality passes.
        grid = np.indices((200, 300)).sum(0) // 2 % 2
        pixels = np.asarray(self.image.resize((300, 200))).astype(float)
        pixels[..., 0] += np.where(grid, 26, -26)
        pixels[..., 2] -= np.where(grid, 26, -26)
        image = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
        for form in ("avif", "jpeg"):
            with self.subTest(form):
                best = tool.smallest(image, form, 80)
                self.assertEqual(best["color"], "full")
                self.assertGreaterEqual(best["score"], 80)
                halves = [tool.encode(image, form, q, False) for q in range(80, tool.QUALITY[form][1] + 1, 3)]
                passing = [len(d) for d in halves if tool.score(image, d) >= 80]
                self.assertLessEqual(len(best["data"]), min(passing, default=10**9))

    def test_text_keeps_its_edges(self):
        shot = screenshot()
        self.assertTrue(tool.is_graphic(shot))
        self.assertFalse(any(tool.is_graphic(Image.open(DATA / n)) for n in GOOD))
        for form in ("webp", "png"):
            data = tool.smallest(shot, form, 90, strict=True)
            self.assertEqual(data["quality"], "lossless")  # it also weighs less
            self.assertTrue(np.array_equal(np.asarray(Image.open(io.BytesIO(data["data"])).convert("RGB")), np.asarray(shot)))
        self.assertGreaterEqual(tool.smallest(shot, "avif", 90, strict=True)["score"], 90)

    def test_crop(self):
        for size in ((4284, 5712), (2048, 1365), (1000, 1000)):
            for focus in ((0.45, 0.4), (0.7, 0.9), (0.1, 0.05)):
                x0, y0, x1, y1 = tool.crop_box(size, 1.6, focus, center=True)
                self.assertTrue(0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1])
                self.assertAlmostEqual((x1 - x0) / (y1 - y0), 1.6, places=1)
                self.assertAlmostEqual((x0 + x1) / 2, focus[0] * size[0], delta=2)
                self.assertTrue(y0 <= focus[1] * size[1] <= y1)
        whole = tool.crop_box((1600, 1000), 1.6, (0.2, 0.2))
        self.assertEqual(whole, (0, 0, 1600, 1000))


class Workspace(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.out = self.dir / "out"

    def exif(self, orientation=6):
        exif = Image.Exif()
        exif[0x0112], exif[0x010F] = orientation, "Camera"
        exif.get_ifd(0x8825).update({1: "N", 2: (10.0, 20.0, 30.0), 3: "W", 4: (1.0, 2.0, 3.0)})
        return exif

    def original(self, name="photo.jpg", size=(400, 260), **options):
        image = Image.fromarray(photo("coffee.png")).resize(size, Image.LANCZOS)
        path = self.dir / name
        options = {"exif": self.exif()} | options
        image.save(path, **options)
        return path


class Files(Workspace):
    def test_every_format_comes_out_clean_and_upright(self):
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        text = PngImagePlugin.PngInfo()
        text.add_text("Comment", "home")
        sources = [
            self.original("a.jpg", icc_profile=profile, comment=b"home", xmp=b"<x:xmpmeta/>"),
            self.original("b.heic", quality=90),
            self.original("c.png", pnginfo=text),
            self.original("d.webp", icc_profile=profile, xmp=b"<x:xmpmeta/>"),
        ]
        hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in sources]
        for path in sources[:1] + sources[2:]:
            self.assertTrue(tool.leftovers(path.read_bytes()), path)  # the check does see it when it is there
        code, _, err = run("optimize", *sources, "--out", self.out, "--profile", "web", "--formats", "avif,webp,jpeg,png",
                           "--floor", 50, "--workers", 4)
        self.assertEqual((code, err), (0, ""))
        files = sorted(self.out.iterdir())
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            self.assertEqual(tool.leftovers(path.read_bytes()), [], path)
            with Image.open(path) as image:
                self.assertFalse(image.info.keys() & {"exif", "icc_profile", "xmp"}, path)
                self.assertFalse(len(image.getexif()), path)
                # A HEIC turns with its own container; its EXIF orientation is only a note.
                self.assertEqual(image.size, (400, 260) if path.name.startswith("b-") else (260, 400), path)
        self.assertEqual(run("verify", *files)[0], 0)
        self.assertEqual(run("verify", sources[0])[0], 1)
        self.assertEqual(hashes, [hashlib.sha256(p.read_bytes()).hexdigest() for p in sources])

    def test_the_author_is_named_before_the_credit_is_lost(self):
        exif = self.exif(1)
        exif[0x013B], exif[0x8298] = "Ana Ruiz", "Studio"
        path = self.original(exif=exif)
        _, text, _ = run("measure", path)
        self.assertIn("the original credits Ana Ruiz, Studio", text)

    def test_leftovers_sees_metadata_in_each_format(self):
        for form in ("JPEG", "WEBP", "PNG", "AVIF"):
            out = io.BytesIO()
            Image.fromarray(photo("coffee.png")).resize((64, 48)).save(out, form, exif=self.exif())
            with self.subTest(form):
                self.assertIn("GPS", tool.leftovers(out.getvalue()))
                self.assertGreater(len(tool.leftovers(out.getvalue())), 1)

    def test_a_wide_color_photo_is_converted(self):
        # A profile whose red and green are swapped: only a real conversion undoes it.
        lab = ImageCms.createProfile("sRGB")
        data = bytearray(ImageCms.ImageCmsProfile(lab).tobytes())
        table = {bytes(data[i : i + 4]): i for i in range(132, 132 + 12 * int.from_bytes(data[128:132], "big"), 12)}
        r, g = table[b"rXYZ"], table[b"gXYZ"]
        data[r + 4 : r + 12], data[g + 4 : g + 12] = data[g + 4 : g + 12], data[r + 4 : r + 12]
        path = self.dir / "swap.png"
        Image.new("RGB", (64, 64), (200, 40, 40)).save(path, icc_profile=bytes(data))
        pixel = tool.open_upright(path)[0].getpixel((5, 5))
        self.assertGreater(pixel[1], pixel[0])

    def test_never_larger_than_the_crop(self):
        path = self.original(size=(400, 250), exif=self.exif(1))
        run("optimize", path, "--out", self.out, "--widths", "200,900", "--formats", "jpeg", "--floor", 50)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["photo-200.jpg", "photo-400.jpg"])
        options = ("--formats", "png", "--profile", "web", "--no-width")
        run("optimize", path, "--out", self.dir / "full", "--widths", "full", *options)
        with Image.open(self.dir / "full/photo.png") as image:
            self.assertEqual(image.size, (400, 250))
        self.assertIn("single width", run("optimize", path, "--out", self.out, "--widths", "100,200", *options)[2])
        code, _, err = run("optimize", path, "--out", self.out, "--aspect", "1:1", "--min-width", 300, "--force")
        self.assertEqual(code, 1)
        self.assertIn("250 px wide", err)

    def test_social_sizes_are_exact_jpegs_under_the_limit(self):
        path = self.original(size=(1500, 1400), exif=self.exif(1))
        for size, expected in (("square", (1080, 1080)), ("feed", (1080, 1350)), ("link", (1200, 627))):
            options = ("--profile", "social", "--size", size, "--floor", 60, "--light", "off")
            self.assertEqual(run("optimize", path, "--out", self.out / size, *options)[0], 0)
            with Image.open(next((self.out / size).iterdir())) as image:
                self.assertEqual((image.format, image.size), ("JPEG", expected))
        code, _, err = run("optimize", path, "--out", self.out, "--profile", "social", "--widths", 300, "--max-bytes", 900,
                           "--floor", 60, "--force")
        self.assertEqual(code, 1)
        self.assertIn("over the 900 allowed", err)

    def test_nothing_is_overwritten(self):
        path = self.original("photo-200.jpg", exif=self.exif(1))
        before = path.read_bytes()
        with self.assertRaises(SystemExit) as stop:
            run("optimize", path, "--out", self.dir, "--name", "photo", "--widths", 200, "--formats", "jpeg", "--force")
        self.assertIn("one of the originals", str(stop.exception))
        self.assertEqual(path.read_bytes(), before)
        options = ("optimize", path, "--out", self.out, "--widths", 200, "--formats", "jpeg", "--floor", 50)
        self.assertEqual(run(*options)[0], 0)
        with self.assertRaises(SystemExit):
            run(*options)

    def test_a_file_cut_short_fails_alone(self):
        good, cut = self.original("good.jpg"), self.original("cut.jpg")
        cut.write_bytes(cut.read_bytes()[: cut.stat().st_size // 2])
        missing, broken = self.dir / "missing.jpg", self.dir / "broken.png"
        broken.write_bytes(b"\x89PNG\r\n\x1a\nnot really")
        options = ("--widths", 200, "--formats", "jpeg", "--floor", 50)
        code, text, err = run("optimize", cut, good, missing, broken, "--out", self.out, *options)
        self.assertEqual((code, [p.name for p in self.out.iterdir()]), (1, ["good-200.jpg"]))
        self.assertIn("| good |", text)
        self.assertEqual([line.split(":")[0] for line in err.splitlines()], [f"ERROR {p}" for p in (cut, missing, broken)])
        self.assertIn("truncated", err)
        code, text, _ = run("verify", missing, self.out / "good-200.jpg")
        self.assertEqual((code, text.count("cannot read it"), text.count("clean")), (1, 1, 1))

    def test_a_failure_of_any_kind_stays_in_its_image(self):
        self.assertEqual(tool._guarded(lambda _: 1 / 0, None), (None, "ZeroDivisionError: division by zero"))

    def test_a_color_profile_that_cannot_be_used_is_said(self):
        bad, good = self.original("bad.jpg", icc_profile=b"not a profile" * 20), self.original("good.jpg")
        for command in (("measure",), ("optimize", "--out", self.out, "--widths", 200, "--formats", "jpeg", "--floor", 50)):
            code, text, _ = run(command[0], bad, good, *command[1:])
            warned = [line for line in text.splitlines() if "WARNING" in line]
            self.assertEqual((code, len(warned)), (0, 1))
            self.assertTrue(warned[0].startswith("- bad: ") and "color profile" in warned[0])

    def test_the_report_comes_out_when_the_largest_width_is_over_the_limit(self):
        path = self.original(size=(900, 600), exif=self.exif(1))
        base = ("optimize", path, "--widths", "100,800", "--formats", "jpeg", "--floor", 50, "--light", "off")
        run(*base, "--out", self.dir / "free")
        small, large = ((self.dir / f"free/photo-{w}.jpg").stat().st_size for w in (100, 800))
        compare, report = self.dir / "compare", self.dir / "report.json"
        code, text, err = run(*base, "--out", self.out, "--max-bytes", (small + large) // 2, "--compare", compare, "--json", report)
        self.assertEqual((code, [p.name for p in self.out.iterdir()]), (1, ["photo-100.jpg"]))
        self.assertIn("jpeg at 800 px weighs", err)
        self.assertIn("| 100×67 |", text)
        self.assertEqual(len(json.loads(report.read_text())[0]["files"]), 1)
        with Image.open(compare / "photo-before-after.jpg") as image:
            self.assertEqual(image.size, (224, 67))
        code, text, _ = run(*base, "--out", self.dir / "none", "--max-bytes", 10, "--compare", self.dir / "nothing")
        self.assertEqual((code, (self.dir / "nothing").exists()), (1, False))
        self.assertIn("0 files", text)

    def test_an_original_with_another_name_is_not_overwritten(self):
        # On a disk that ignores case, IMG.JPG and img.jpg are one file, as these two links are.
        path = self.original("IMG.JPG", exif=self.exif(1))
        self.out.mkdir()
        os.link(path, self.out / "img.jpg")
        before = path.read_bytes()
        options = ("--widths", 200, "--formats", "jpeg", "--no-width", "--force", "--floor", 50)
        with self.assertRaises(SystemExit) as stop:
            run("optimize", path, "--out", self.out, *options)
        self.assertIn("one of the originals", str(stop.exception))
        os.link(path, self.dir / "other-before-after.jpg")
        with self.assertRaises(SystemExit):
            run("optimize", path, "--out", self.dir / "x", "--name", "other", "--compare", self.dir, *options)
        self.assertEqual(path.read_bytes(), before)
        self.original("img.png")
        with self.assertRaises(SystemExit) as stop:  # and two results may not be called the same there
            run("optimize", path, self.dir / "img.png", "--out", self.dir / "x", *options)
        self.assertIn("would be called img", str(stop.exception))

    def test_measure_writes_nothing_and_the_modes_differ(self):
        path = self.dir / "dark.png"
        Image.fromarray(stops(photo("coffee.png"), -1.5)).resize((300, 200)).save(path)
        code, text, _ = run("measure", path)
        self.assertEqual((code, [p.name for p in self.dir.iterdir()]), (0, ["dark.png"]))
        self.assertIn("would correct", text)
        mean = {}
        for mode in ("fix", "measure", "off"):
            run("optimize", path, "--out", self.dir / mode, "--light", mode, "--formats", "png", "--profile", "web")
            mean[mode] = float(np.asarray(Image.open(self.dir / mode / "dark-300.png").convert("RGB")).mean())
        self.assertGreater(mean["fix"], mean["off"] + 10)
        self.assertEqual(mean["measure"], mean["off"])

    def test_a_screenshot_is_not_corrected_and_keeps_its_transparency(self):
        shot = screenshot((500, 300)).convert("RGBA")
        shot.paste((0, 0, 0, 0), (0, 0, 60, 40))
        path = self.dir / "shot.png"
        shot.save(path)
        report = self.dir / "report.json"
        code, _, _ = run("optimize", path, "--out", self.out, "--json", report)
        item = json.loads(report.read_text())[0]
        self.assertEqual((code, item["profile"], item["light"]), (0, "screenshot", None))
        for file in item["files"]:
            with Image.open(file["path"]) as image:
                alpha = image.convert("RGBA").getchannel("A")
                self.assertLess(alpha.getpixel((5, 5)), 5, file["path"])
                self.assertEqual(alpha.getpixel((200, 200)), 255, file["path"])

    def test_a_web_image_with_transparency_falls_back_to_png(self):
        image = Image.fromarray(photo("coffee.png")).resize((300, 200)).convert("RGBA")
        image.paste((0, 0, 0, 0), (0, 0, 100, 100))
        path = self.dir / "cut.png"
        image.save(path)
        code, _, _ = run("optimize", path, "--out", self.out, "--profile", "web", "--floor", 50)
        self.assertEqual((code, {p.suffix for p in self.out.iterdir()}), (0, {".avif", ".webp", ".png"}))


class Originals(Workspace):
    def test_an_image_already_light_is_kept_without_its_metadata(self):
        light_photo = Image.fromarray(photo("coffee.png")).resize((600, 400), Image.LANCZOS)
        for name, options in (("a.jpg", {"quality": 12}), ("b.webp", {"quality": 5, "xmp": b"<x:xmpmeta/>"})):
            path = self.dir / name
            light_photo.save(path, exif=self.exif(1), **options)
            with self.subTest(name):
                out, form = self.out / name, path.suffix[1:]
                code, text, _ = run("optimize", path, "--out", out, "--widths", "300,600", "--light", "off", "--profile", "web")
                self.assertEqual(code, 0)
                kept = out / f"{path.stem}-600.{form}"
                self.assertLess(kept.stat().st_size, path.stat().st_size)
                self.assertEqual(tool.leftovers(kept.read_bytes()), [])
                self.assertTrue(np.array_equal(*(np.asarray(Image.open(p).convert("RGB")) for p in (kept, path))))
                self.assertIn(f"the original {'JPEG' if form == 'jpg' else 'WEBP'} was already lighter", text)
                self.assertFalse((out / f"{path.stem}-600.avif").exists())  # heavier, and it opens in fewer places
        code, text, _ = run("optimize", self.dir / "a.jpg", "--out", self.out / "crop", "--aspect", "1:1", "--light", "off",
                            "--profile", "web", "--formats", "jpeg")
        self.assertNotIn("was already lighter", text)  # another picture: the original cannot stand for it

    def test_a_light_original_wider_than_the_page_is_kept_whole(self):
        path = self.dir / "wide.jpg"
        Image.fromarray(photo("coffee.png")).resize((1800, 1200), Image.LANCZOS).save(path, quality=8)
        options = ("--profile", "web", "--light", "off", "--formats", "jpeg", "--floor", 90)
        run("optimize", path, "--out", self.out, *options)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["wide-1800.jpg", "wide-480.jpg", "wide-960.jpg"])
        run("optimize", path, "--out", self.dir / "asked", "--widths", 1600, *options)  # chosen by hand, so it is respected
        self.assertEqual([p.name for p in (self.dir / "asked").iterdir()], ["wide-1600.jpg"])

    def test_a_png_lighter_than_its_jpeg_is_kept(self):
        path, text = self.dir / "flat.png", PngImagePlugin.PngInfo()
        text.add_text("Comment", "home")
        screenshot((400, 260)).quantize(16).save(path, pnginfo=text)
        run("optimize", path, "--out", self.out, "--profile", "web", "--light", "off")
        self.assertFalse(list(self.out.glob("*.jpg")))
        self.assertEqual(tool.leftovers((self.out / "flat-400.png").read_bytes()), [])

    def test_a_format_heavier_than_the_original_is_not_served(self):
        def files(**weights):
            return [{"asked": f, "width": w, "data": bytes(n)} for f, sizes in weights.items() for w, n in sizes.items()]

        self.assertEqual(tool.not_worth_serving(files(avif={480: 9, 1600: 53}, webp={480: 12, 1600: 80}, jpeg={480: 20, 1600: 66}), 69), {"webp"})
        self.assertEqual(tool.not_worth_serving(files(avif={480: 9, 1600: 53}, webp={480: 12, 1600: 80}, jpeg={480: 20, 1600: 101}), 69), set())
        self.assertEqual(tool.not_worth_serving(files(avif={480: 9, 1600: 53}, jpeg={480: 3}), 900), set())  # one width is missing

    def test_a_crop_of_a_jpeg_follows_its_blocks(self):
        self.assertEqual(tool.on_the_grid((339, 67, 1919, 1055), (1919, 1080)), (336, 64, 1916, 1052))
        self.assertEqual(tool.on_the_grid((331, 90, 1919, 1080), (1919, 1080)), (320, 80, 1908, 1070))
        self.assertEqual(tool.on_the_grid((0, 0, 100, 80), (100, 80)), (0, 0, 100, 80))
        path = self.dir / "blocks.jpg"
        Image.fromarray(photo("coffee.png")).save(path, quality=40)
        image, report = tool.open_upright(path)[0], self.dir / "report.json"
        options = ("--aspect", "1:1", "--zoom", 1.3, "--focus", "0.52,0.5", "--profile", "web", "--formats", "jpeg", "--light", "off")
        run("optimize", path, "--out", self.out, "--json", report, *options)
        item = json.loads(report.read_text())[0]
        self.assertEqual([v % 16 for v in item["box"][:2]], [0, 0])
        x0, y0, x1, y1 = item["box"]
        beside = image.crop((x0 + 5, y0 + 5, x1 + 5, y1 + 5))
        self.assertLess(item["files"][0]["bytes"], len(tool.smallest(beside, "jpeg", 80)["data"]))


if __name__ == "__main__":
    unittest.main()
