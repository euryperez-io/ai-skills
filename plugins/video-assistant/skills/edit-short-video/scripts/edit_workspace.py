"""Use the shared reader when installed, otherwise retain standalone editing defaults."""
import os
from pathlib import Path
import shlex
import sys

shared = Path(__file__).resolve().parents[2] / "analyze-video/scripts"
if (shared / "video_context.py").is_file():
    sys.path.insert(0, str(shared))
    import video_context as workspace
else:
    class Defaults:
        ROOT = Path(os.getenv("WORKSPACE_ROOT") or ".").resolve()  # without analyze-video there are no overrides to find

        def name(self, key):
            return key

        def command(self, key):
            return ""

        def resource(self, key, default):
            return default

        def fonts(self):
            return Path(os.getenv("BRAND_DIR") or self.ROOT / "brand-guide") / "assets/fonts/fonts.css"

        def aliases(self):
            return ""

        def matte_args(self, video, masks):
            cmd = os.getenv("PORTRAIT_MATTE_CMD")
            if not cmd:
                return []
            args = shlex.split(cmd)
            if "{video}" not in args and "{masks}" not in args:
                return args + [video, masks]
            if "{video}" not in args or "{masks}" not in args:
                raise ValueError("matte needs both {video} and {masks}")
            return [{"{video}": video, "{masks}": masks}.get(arg, arg) for arg in args]

        def check_choices(self, rows, kind):
            if not isinstance(rows, list) or any(not isinstance(r, dict) or
                    not {"clip", "takes", "sentence"} <= r.keys() for r in rows):
                raise ValueError("Invalid take selections")

    workspace = Defaults()
