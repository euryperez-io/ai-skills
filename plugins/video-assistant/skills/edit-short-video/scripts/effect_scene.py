"""What effects.py, effect_frames.py and check-effect.py share: the composition of a project, frames of it as the person will see them,
where the speaker is in those frames, and the brand's fonts and colors measured from the project's own files."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from edit_workspace import workspace
from text_sizes import raised

SCRIPTS = Path(__file__).resolve().parent
LIBRARY = SCRIPTS.parent / "assets/effects"
W, H = 1080, 1920
SAFE = (60, 210, 1020, 1400)          # x0, y0, x1, y1 where text can be read: the app covers what is outside
BUTTONS = (945, 1095, 1080, 1850)     # the column of the app's buttons
READ = 0.3                            # seconds a person needs to read a word
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Problem(Exception):
    """A reason the person can act on: what is wrong and what to do instead."""


def homes():
    """{id: folder} of every effect: the plugin's catalog and the workspace's own (paths.effects; by default, effects/ in its
    brand guide), which wins when both have the same id."""
    root = Path(workspace.ROOT)
    brand = Path(os.getenv("BRAND_DIR") or root / workspace.resource("brand", "brand-guide")).resolve()
    return {p.parent.name: p.parent for library in (LIBRARY, root / workspace.resource("effects", brand / "effects"))
            for p in sorted(library.glob("*/effect.json"))}


def own_code(name):
    """The place.py of an effect of the workspace, or None: the plugin's are placed by effects.py."""
    path = homes()[name] / "place.py"
    if not path.is_file() or path.is_relative_to(LIBRARY):
        return None
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("effect_" + re.sub(r"\W", "_", name), path)
    module, sys.dont_write_bytecode = module_from_spec(spec), True          # nothing is left in the brand's folder
    spec.loader.exec_module(module)
    return module


def records():
    """The two catalogs, with no text of an effect under the least size of the workspace."""
    found = {}
    for name, folder in homes().items():
        try:
            found[name] = json.loads((folder / "effect.json").read_text())
        except ValueError as e:
            raise Problem(f"{folder / 'effect.json'} is not valid JSON: {e}") from None
    try:
        for record in found.values():
            limits = record["limits"]
            limits.update({key: raised(limits[key]) for key in ("size", "name", "source", "card", "word") if key in limits})
    except ValueError as e:
        raise Problem(e)
    return found


def hyperframes():
    import shlex
    cli = os.getenv("HYPERFRAMES_CLI") or workspace.command("hyperframes")
    if cli:
        return shlex.split(cli)
    version = (SCRIPTS.parent / "assets/hyperframes-verified.txt").read_text().split()[0]
    return ["npx", "--yes", f"hyperframes@{version}"]


# ---------------------------------------------------------------- the composition

class Node:
    def __init__(self, tag, attrs, start, opened, parent):
        self.tag, self.attrs, self.start, self.opened, self.parent = tag, attrs, start, opened, parent
        self.close = opened

    def path(self):
        node, out = self, []
        while node:
            out.append(node)
            node = node.parent
        return out[::-1]


class Tree(HTMLParser):
    """The elements of a page with the offsets of their tags, so a block can be inserted without rewriting the rest."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.lines = [0]
        for line in html.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))
        self.nodes, self.open = [], []
        self.feed(html)

    def at(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        start = self.at()
        node = Node(tag, dict(attrs), start, start + len(self.get_starttag_text()), self.open[-1] if self.open else None)
        self.nodes.append(node)
        if tag not in VOID:
            self.open.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.open.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i].tag == tag:
                self.open[i].close = self.at()
                del self.open[i:]
                return


def window(node):
    """(start, end) of a timed element, or None."""
    try:
        start = float(node.attrs["data-start"])
        return start, start + float(node.attrs["data-duration"])
    except (KeyError, TypeError, ValueError):
        return None


class Project:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.index = self.dir / "index.html"
        if not self.index.is_file():
            raise Problem(f"{self.dir} has no index.html: pass the folder of the HyperFrames project")
        self.html = self.index.read_text()
        self.clean = re.sub(r"<!-- effect:[\w-]+ -->.*?<!-- /effect:[\w-]+ -->\n?", "", self.html, flags=re.S)
        self.tree = Tree(self.clean)
        self.root = next((n for n in self.tree.nodes if n.attrs.get("data-composition-id") == "main"), None)
        if not self.root:
            raise Problem('index.html has no root with data-composition-id="main"')
        size = self.root.attrs.get("data-width"), self.root.attrs.get("data-height")
        if size != (str(W), str(H)):
            raise Problem(f"the composition is {size[0]}x{size[1]} and the effects are made for {W}x{H}")
        self.fps = float(self.root.attrs.get("data-fps") or 30)
        self.end = window(self.root)[1] if window(self.root) else 0
        self.sheets = self._sheets()

    def by_id(self, name):
        return next((n for n in self.tree.nodes if n.attrs.get("id") == name.lstrip("#")), None)

    def videos(self, start, end):
        inside = [n for n in self.tree.nodes if n.tag == "video" and window(n)]
        return [n for n in inside if window(n)[0] < end - 0.01 and window(n)[1] > start + 0.01]

    def layers(self, entry):
        """(camera, cutout) on screen during an effect; the cutout is None when there is none."""
        here = self.videos(entry["start"], entry["end"])
        named = {k: self.by_id(entry[k]) for k in ("camera", "cutout") if entry.get(k)}
        for key, node in named.items():
            if node is None:
                raise Problem(f'there is no element "{entry[key]}" for "{key}"')
        cutout = named.get("cutout") or next((n for n in here if (n.attrs.get("id") or "").startswith("cut")), None)
        camera = named.get("camera") or next((n for n in here if n is not cutout and n.attrs.get("data-has-audio") == "true"), None) \
            or next((n for n in here if n is not cutout), None)
        return camera, cutout

    def around(self, camera, cutout):
        """Offsets where a layer goes to be painted over the camera and under the cutout, and right over the cutout."""
        a, b = camera.path(), cutout.path()
        n = next(i for i, (x, y) in enumerate(zip(a, b)) if x is not y)
        if a[n].start > b[n].start:
            raise Problem("the cutout comes before the camera in index.html: it has to be painted over it")
        return b[n].start, self.clean.index(">", b[n].close) + 1 if b[n].close > b[n].opened or b[n].tag == "video" else b[n].opened

    def css_files(self):
        for n in self.tree.nodes:
            href = n.attrs.get("href") or ""
            if n.tag == "link" and "stylesheet" in (n.attrs.get("rel") or "") and "://" not in href:
                path = (self.dir / href).resolve()
                if path.is_file():
                    yield path

    def _sheets(self):
        out = []

        def read(path):
            text = path.read_text()
            for name in re.findall(r"""@import\s+(?:url\()?["']?([^"')\s;]+)""", text):
                if "://" not in name and (path.parent / name).is_file():
                    read(path.parent / name)
            out.append((path.parent, text))
        for path in self.css_files():
            read(path)
        out += [(self.dir, self.clean[n.opened:n.close]) for n in self.tree.nodes if n.tag == "style"]
        return [(folder, re.sub(r"/\*.*?\*/", "", text, flags=re.S)) for folder, text in out]

    def token(self, name):
        """The value of a brand token, with the var() inside it resolved."""
        value = None
        for _, text in self.sheets:
            for found in re.findall(rf"(?<![\w-]){re.escape(name)}\s*:\s*([^;}}]+)", text):
                value = found.strip()
        if value is None:
            raise Problem(f"the project does not define the brand token {name} (assets/brand.css, "
                          "references/visual-system/brand-tokens.md)")
        return re.sub(r"var\((--[\w-]+)(?:,[^)]*)?\)", lambda m: self.token(m[1]), value)

    def color(self, name):
        value = self.token(name).lower()
        if re.fullmatch(r"#[0-9a-f]{3}", value):
            value = "#" + "".join(c * 2 for c in value[1:])
        if re.fullmatch(r"#[0-9a-f]{6}", value):
            return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
        raise Problem(f"{name} is {value}: write it as #rrggbb so its contrast can be measured")

    def font(self, token, weight):
        family = self.token(token).split(",")[0].strip().strip("\"'")
        faces = []
        for folder, text in self.sheets:
            for block in re.findall(r"@font-face\s*{(.*?)}", text, flags=re.S):
                name = re.search(r"font-family\s*:\s*[\"']?([^;\"']+)", block)
                source = re.search(r"url\([\"']?([^\"')]+)", block)
                if not name or not source or name[1].strip().lower() != family.lower():
                    continue
                span = [int(float(n)) for n in re.findall(r"\d+", (re.search(r"font-weight\s*:\s*([^;]+)", block) or ["", "400"])[1])] or [400]
                faces.append((folder / source[1], span[0], span[-1]))
        if not faces:
            raise Problem(f'the font "{family}" of {token} has no @font-face in the project: without its file the text cannot be '
                          "measured, and the render would use another font")
        path, low, high = min(faces, key=lambda f: 0 if f[1] <= weight <= f[2] else min(abs(weight - f[1]), abs(weight - f[2])))
        if not path.is_file():
            raise Problem(f"the font file {path} does not exist")
        return Font(path, max(low, min(high, weight)), low != high, family)

    # ------------------------------------------------------------ frames

    def frame(self, t):
        return round(round(t * self.fps) / self.fps, 4)

    def shoot(self, pages, jobs=2):
        """Frames of several versions of the page: {name: (html, times)} -> {name: {time: array}}."""
        def one(item):
            name, (html, times) = item
            times = sorted({self.frame(t) for t in times})
            page = self.dir / f"effects-{os.getpid()}-{name}.html"
            out = Path(tempfile.mkdtemp(prefix=f"effects-{name}-"))
            try:
                page.write_text(html)
                done = subprocess.run([*hyperframes(), "snapshot", str(page), "--at", ",".join(f"{t:g}" for t in times), "--no-end", "-o", str(out)],
                                      capture_output=True, text=True, cwd=self.dir)
                files = sorted(out.glob("frame-*.png"), key=lambda f: int(f.name.split("-")[1]))
                if done.returncode or len(files) != len(times):
                    raise Problem(f"hyperframes snapshot failed (exit code {done.returncode}, {len(files)} of {len(times)} frames): {(done.stderr or done.stdout).strip()[-600:]}")
                shots = {}
                for t, f in zip(times, files):
                    image = np.asarray(Image.open(f).convert("RGB"))
                    if image.shape != (H, W, 3):
                        raise Problem(f"the frame at {t} s is {image.shape[1]}x{image.shape[0]}, not {W}x{H}")
                    shots[t] = image
                return name, shots
            finally:
                page.unlink(missing_ok=True)
                shutil.rmtree(out, ignore_errors=True)
        with ThreadPoolExecutor(jobs) as pool:
            return dict(pool.map(one, pages.items()))


def inject(html, css="", js=""):
    """The page with a style that wins over its own and a script that runs after all of its scripts."""
    extra = f"<style>{css}</style>" + (f"<script>{js}</script>" if js else "")
    at = html.lower().rfind("</body>")
    return html[:at] + extra + html[at:] if at >= 0 else html + extra


def only(ids, after=False):
    """Script that leaves on screen the elements given and what holds them. after: hides only what is painted after them."""
    return f"""(() => {{
      const kept = new Set(), ids = {json.dumps(ids)}, root = document.querySelector('[data-composition-id="main"]');
      for (const id of ids) for (let n = document.getElementById(id); n; n = n.parentElement) kept.add(n);
      const last = document.getElementById(ids[ids.length - 1]);
      for (const n of root.querySelectorAll("*")) {{
        if (kept.has(n)) {{ if (!{json.dumps(after)}) n.classList.add("fx-path"); continue; }}
        if (!{json.dumps(after)} || last.compareDocumentPosition(n) & 4) n.classList.add("fx-hide");
      }}
      if (!{json.dumps(after)}) root.classList.add("fx-path");
    }})();"""


HIDE = ".fx-hide{opacity:0!important}.fx-path{background:transparent!important;box-shadow:none!important}"
GREEN = HIDE + "html,body{background:#0f0!important}"


def silhouette(shot):
    """Mask of the cutout from a frame of it alone on pure green."""
    c = shot.astype(np.int16)
    return c[..., 1] - np.maximum(c[..., 0], c[..., 2]) < 128


# ---------------------------------------------------------------- the speaker

class Faces:
    """Faces with MediaPipe, near and far."""

    def __init__(self):
        silence()
        import mediapipe as mp
        self.near = mp.solutions.face_detection.FaceDetection(model_selection=0, min_detection_confidence=0.5)
        self.far = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.5)
        self.fingers = mp.solutions.hands.Hands(static_image_mode=True, max_num_hands=2, min_detection_confidence=0.5)
        self.person = mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=0)

    def boxes(self, shot):
        """(x0, y0, x1, y1) of each face from the eyebrows to the chin; first the speaker's, large and sure: a fist can pass for a face."""
        found = [d for model in (self.near, self.far) for d in (model.process(shot).detections or [])]
        out, sure = [], {}
        for d in found:
            b = d.location_data.relative_bounding_box
            box = (int(b.xmin * W), int(b.ymin * H), int((b.xmin + b.width) * W), int((b.ymin + b.height) * H))
            if box[2] - box[0] >= 40 and not any(box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3] for o in out):
                out.append(box)
                sure[box] = d.score[0]
        return sorted(out, key=lambda b: (b[0] - b[2]) * (b[3] - b[1]) * sure[b])

    def hands(self, shot):
        """Mask with the boxes of the hands."""
        out = np.zeros((H, W), bool)
        for hand in self.fingers.process(shot).multi_hand_landmarks or []:
            xs, ys = [p.x * W for p in hand.landmark], [p.y * H for p in hand.landmark]
            out[max(0, int(min(ys)) - 20):max(0, int(max(ys)) + 20), max(0, int(min(xs)) - 20):max(0, int(max(xs)) + 20)] = True
        return out

    def people(self, shot):
        return self.person.process(shot).segmentation_mask > 0.6


def silence():
    """MediaPipe writes its logs from C++, past sys.stderr and from its own threads: from here on only Python writes there."""
    sys.stderr.flush()
    sys.stderr = os.fdopen(os.dup(2), "w", buffering=1)
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 2)
    os.close(null)


def head(face, body):
    """(x0, top, x1, chin) of the head: the face plus the hair or the cap over it, read on the silhouette."""
    x0, y0, x1, y1 = face
    wide = x1 - x0
    rows = np.flatnonzero(body[:y1, max(0, x0 + wide // 5):max(1, x1 - wide // 5)].any(axis=1))
    top = min(y0, int(rows[0])) if len(rows) else y0 - (y1 - y0) // 2
    top = max(top, y0 - int((y1 - y0) * 1.4))
    return max(0, x0 - wide // 5), top, min(W, x1 + wide // 5), min(H, y1 + (y1 - y0) // 14)


# ---------------------------------------------------------------- text

class Font:
    """A font of the brand measured as the browser draws it: positions with HarfBuzz, shapes with Pillow."""

    def __init__(self, path, weight, variable, family):
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont
        self.hb, self.weight, self.family = hb, weight, family
        font = TTFont(path)
        font.flavor = None
        raw = BytesIO()
        font.save(raw)
        self.data = raw.getvalue()
        self.names = font.getBestCmap()
        self.face = hb.Face(self.data)
        self.font = hb.Font(self.face)
        self.axes = [a.axisTag for a in font["fvar"].axes] if "fvar" in font else []
        self.defaults = {a.axisTag: a.defaultValue for a in font["fvar"].axes} if self.axes else {}
        if "opsz" in self.defaults:                 # the css of the components asks for the same optical size: large letters whose thin strokes last on a phone
            self.defaults["opsz"] = min(72, next(a.maxValue for a in font["fvar"].axes if a.axisTag == "opsz"))
        if self.axes:
            self.font.set_variations({**self.defaults, **({"wght": weight} if "wght" in self.axes else {})})
        self.em = self.face.upem
        line = self.font.get_font_extents("ltr")
        self.ascent, self.descent = line.ascender / self.em, -line.descender / self.em
        self.inks = {}
        self.cap = self.ink("H")[1]

    def missing(self, text):
        return sorted({c for c in text if not c.isspace() and ord(c) not in self.names})

    def shape(self, text):
        """[(character, x, glyph)] and the total advance, in ems."""
        buffer = self.hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        self.hb.shape(self.font, buffer, {"kern": True, "liga": False, "clig": False, "calt": False})      # font-variant-ligatures: none in the components
        x, out = 0, []
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
            out.append((info.cluster, (x + pos.x_offset) / self.em, info.codepoint))
            x += pos.x_advance
        return out, x / self.em

    def ink(self, text):
        """(left, top over the baseline, right, bottom under the baseline) of what is drawn, in ems."""
        if text not in self.inks:
            self.inks[text] = self._ink(text)
        return self.inks[text]

    def _ink(self, text):
        glyphs, _ = self.shape(text)
        boxes = []
        for _, x, glyph in glyphs:
            e = self.font.get_glyph_extents(glyph)
            if e and e.width:
                boxes.append((x + e.x_bearing / self.em, e.y_bearing / self.em, x + (e.x_bearing + e.width) / self.em, -(e.y_bearing + e.height) / self.em))
        if not boxes:
            return 0, 0, 0, 0
        return min(b[0] for b in boxes), max(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)

    def _drawn(self, text, size, left, baseline):
        """The outline of a text as one shape: the letters of a variable font overlap their own strokes."""
        from fontTools.pens.transformPen import TransformPen
        import pathops
        path = pathops.Path()
        for _, x, glyph in self.shape(text)[0]:
            k = size / self.em
            self.font.draw_glyph_with_pen(glyph, TransformPen(path.getPen(), (k, 0, 0, -k, left + x * size, baseline)))
        path.simplify(fix_winding=True)
        return path

    def outline(self, text, size, left, baseline):
        """The same letters as the path of an SVG or a canvas, for what cannot be written as text."""
        from fontTools.pens.svgPathPen import SVGPathPen
        pen = SVGPathPen(None, ntos=lambda n: f"{n:.1f}".rstrip("0").rstrip("."))
        self._drawn(text, size, left, baseline).draw(pen)
        return pen.getCommands()

    def area(self, text):
        """What the letters cover, in square ems."""
        return abs(self._drawn(text, 1000, 0, 0).area) / 1e6

    def edge(self, text):
        """How long the outline of the letters is, in ems."""
        from fontTools.pens.perimeterPen import PerimeterPen
        pen = PerimeterPen(None)
        self._drawn(text, 1000, 0, 0).draw(pen)
        return pen.value / 1000

    def top(self, baseline, size):
        """CSS top of a line with line-height 1 whose baseline has to fall at that height."""
        up, down = round(self.ascent * size), round(self.descent * size)
        return round(baseline - (size - up - down) / 2 - up, 1)

    def letters(self, text, size, left, baseline, scale=4):
        """One mask per letter, in canvas pixels divided by scale."""
        font = ImageFont.truetype(BytesIO(self.data), max(1, round(size / scale)))
        if self.axes:
            font.set_variation_by_axes([self.weight if a == "wght" else self.defaults[a] for a in self.axes])
        out = []
        for cluster, x, _ in self.shape(text)[0]:
            if text[cluster].isspace():
                continue
            image = Image.new("L", (W // scale, H // scale))
            ImageDraw.Draw(image).text(((left + x * size) / scale, baseline / scale), text[cluster], font=font, fill=255, anchor="ls")
            out.append((text[cluster], np.asarray(image) > 127))
        return out


def splits(text, most):
    """The ways of writing a text in up to so many lines, cutting only between words."""
    words = text.split()
    out = [[" ".join(words)]]
    if most >= 2:
        out += [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]
    if most >= 3:
        out += [[" ".join(words[:i]), " ".join(words[i:j]), " ".join(words[j:])] for i in range(1, len(words)) for j in range(i + 1, len(words))]
    return out


# ---------------------------------------------------------------- color

def luminance(rgb):
    c = np.asarray(rgb, dtype=np.float64) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def contrast(a, b):
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    return (np.maximum(a, b) + 0.05) / (np.minimum(a, b) + 0.05)


# ---------------------------------------------------------------- values

def figure(value, form):
    """The number as it reads on screen; it fails when the format would show a different number."""
    text = f"{value:,.{form['decimals']}f}"
    if abs(float(text.replace(",", "")) - value) > 1e-9 * max(1, abs(value)):
        raise Problem(f'{value} does not fit in {form["decimals"]} decimals: it would read {text}')
    text = text.replace(",", "\0").replace(".", form["decimal"]).replace("\0", form["thousands"])
    return f"{form['prefix']}{text}{form['suffix']}"


def clip_info(project, clip, seconds):
    """(width, height) of a clip of the project that lasts what the effect needs."""
    path = project.dir / clip["src"]
    if not path.is_file():
        raise Problem(f'{clip["src"]} is not in the project: copy the clip into its assets/ first')
    done = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(path)], capture_output=True, text=True)
    try:
        read = json.loads(done.stdout)
        w, h, lasts = read["streams"][0]["width"], read["streams"][0]["height"], float(read["format"]["duration"])
    except (ValueError, KeyError, IndexError):
        raise Problem(f'{clip["src"]} is not a video that can be read') from None
    if clip["from"] + seconds > lasts + 0.02:
        raise Problem(f'{clip["src"]} lasts {lasts:.1f} s and it is needed from {clip["from"]:g} to {clip["from"] + seconds:.1f} s')
    x, y, cw, ch = clip["crop"] or (0, 0, w, h)
    if x + cw > w or y + ch > h:
        raise Problem(f'the "crop" of {clip["src"]} goes out of its picture, which is {w}x{h}')
    return w, h, (x, y, cw, ch)
