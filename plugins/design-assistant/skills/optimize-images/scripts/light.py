"""Measure the light of a photo and correct only what falls outside its margins.

Works on 8-bit sRGB arrays (height, width, 3). Every correction is a tone or color
adjustment of the pixels already there: nothing is generated, moved or reshaped.
The margins below are the ones references/light-margins.md explains, and the tests
check that both say the same.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

# Outside these margins a photo is corrected; inside them it comes out untouched.
MARGINS = {
    "white_point_min": 0.72,  # brightest 1 % of the pixels, 0 to 1: below, the photo is underexposed
    "median_max": 80.0,  # median lightness, L* 0 to 100: above, with burnt areas, it is overexposed
    "burnt_max": 3.0,  # % of the pixels in pure white; on its own it is only reported
    "burnt_lost": 25.0,  # % in pure white from which darkening only turns the rest gray
    "crushed_max": 5.0,  # % of the pixels in pure black; only reported
    "subject_light_min": 40.0,  # lit part of the subject, L* 0 to 100, when nothing else is known of it
    "subject_below_lit": 12.0,  # how much darker it may be than in a photo where it is well lit
    "subject_gap": 30.0,  # how much brighter its surroundings must be to call it backlit
    "subject_gap_lit": 12.0,  # the same, when it is known how light it is when well lit
    "contrast_min": 52.0,  # L* between the darkest and the brightest 1 %
    "cast_max": 8.0,  # distance from neutral gray, a*b* units
    "cast_colored_light": 26.0,  # from here it is the color of the place's light, not an error
    "cast_agreement": 1.0,  # spread of the estimates over the cast: above, they do not see one light
    "neutral_max": 3.5,  # % of truly gray pixels: above, the light is already neutral
    "reference_min": 0.82,  # white point needed to read the color of the light from something bright
    "dark_scene": 35.0,  # median lightness under which the color, strong or weak, belongs to the place
    "saturation_min": 14.0,  # chroma of the most colorful 1 %, C*: a gray room with one red chair is not dull
    "monochrome": 4.0,  # below this the photo is black and white on purpose
    "color_noise_max": 1.2,  # color grain in flat areas, a*b* units
    "grain_max": 1.8,  # luminance grain in flat areas, L* units
    "blur_max": 0.45,  # 0 sharp, 1 blurred
}

# The most a correction may do, however far the value is.
LIMITS = {
    "denoise": 1.0,  # strength, 0 to 1
    "exposure": 1.0,  # stops
    "darken": 0.5,  # added to the exponent of the lightness curve
    "white_balance": 0.25,  # gain of a channel, up or down
    "subject": 0.8,  # stops, only in the subject's tones
    "contrast": 10.0,  # L* added at each end of the range
    "saturation": 0.18,  # share of the chroma
    "sharpen": 0.7,  # strength, 0 to 1
}

# What a correction may cost elsewhere before it is halved and then dropped.
COSTS = {"burnt": 0.4, "crushed": 0.5, "color_noise": 0.5, "grain": 0.7}

STEPS = ("denoise", "exposure", "white_balance", "subject", "contrast", "saturation", "sharpen")

LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
_TO_XYZ = np.array(
    [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]],
    np.float32,
)
_WHITE = _TO_XYZ.sum(axis=1)
_LINEAR = np.where(
    np.arange(256) / 255 <= 0.04045, np.arange(256) / 255 / 12.92, ((np.arange(256) / 255 + 0.055) / 1.055) ** 2.4
).astype(np.float32)


def to_linear(rgb: np.ndarray) -> np.ndarray:
    return _LINEAR[rgb]


def to_srgb(linear: np.ndarray) -> np.ndarray:
    v = np.clip(linear, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    return np.round(v * 255).astype(np.uint8)


def _f(t):
    return np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)


def lab(linear: np.ndarray) -> np.ndarray:
    f = _f(np.maximum(linear @ _TO_XYZ.T / _WHITE, 0)).astype(np.float32)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lightness(luminance: np.ndarray) -> np.ndarray:
    return 116 * _f(np.maximum(luminance, 0)) - 16


def luminance_of(l_star):
    f = (np.asarray(l_star, np.float32) + 16) / 116
    return np.where(f > 0.206893, f**3, (f - 16 / 116) / 7.787)


def _scale(linear, ratio):
    """Multiply the three channels by the same amount, so hue and skin tone stay."""
    out = linear * ratio[..., None]
    peak = out.max(-1)
    return np.where(peak[..., None] > 1, out / np.maximum(peak, 1e-6)[..., None], out)


# ---------------------------------------------------------------- measuring


def _cast(linear, lab_):
    """Color of the light from three estimates that fail in different photos."""
    keep = (linear.max(-1) < 0.97) & (linear.max(-1) > 0.01)
    if keep.sum() < 500:
        return 0.0, 0.0, 99.0, np.ones(3, np.float32)
    small = ndimage.gaussian_filter(linear, (1.5, 1.5, 0))
    px = small[keep]
    grays = [np.power(np.mean(np.power(px, 5), axis=0), 1 / 5)]  # shades of gray
    edges = np.sqrt(ndimage.sobel(small, 0) ** 2 + ndimage.sobel(small, 1) ** 2)[keep]
    grays.append(np.power(np.mean(np.power(edges, 5), axis=0), 1 / 5))  # gray edge
    chroma = np.hypot(lab_[..., 1], lab_[..., 2])
    near = keep & (chroma < np.percentile(chroma[keep], 30) + 1e-3) & (lab_[..., 0] > 25)  # the most neutral part
    grays.append(small[near].mean(0) if near.sum() > 500 else px.mean(0))
    points = []
    for g in grays:
        g = g / max(float(g @ LUMA), 1e-6)
        points.append(lab((g * 0.4)[None, None, :].astype(np.float32))[0, 0, 1:])
    points = np.array(points)
    spread = float(max(np.hypot(*(a - b)) for a in points for b in points))
    center = np.median(points, axis=0)
    gray = np.median([g / max(float(g @ LUMA), 1e-6) for g in grays], axis=0)
    return float(center[0]), float(center[1]), spread, gray.astype(np.float32)


def _noise(plane, block=16):
    """Grain in the flattest tenth of the photo, where detail does not pass for noise."""
    kernel = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32) / 6
    residual = ndimage.convolve(plane, kernel, mode="reflect")
    h, w = (s // block * block for s in plane.shape)
    if not h or not w:
        return 0.0
    cut = lambda a: a[:h, :w].reshape(h // block, block, w // block, block).swapaxes(1, 2).reshape(-1, block * block)
    blocks, res = cut(plane), cut(residual)
    means = blocks.mean(1)
    lit = (means > np.percentile(means, 5)) & (blocks.std(1) > 1e-3)
    if lit.sum() < 10:
        return 0.0
    sigma = res[lit].std(1)
    return float(np.median(np.sort(sigma)[: max(5, len(sigma) // 10)]))


def _blur(plane):
    """Crete's perceptual blur: how little the photo changes when it is blurred again."""
    values = []
    for axis in (0, 1):
        again = ndimage.uniform_filter1d(plane, 11, axis=axis)
        sharp = np.abs(ndimage.sobel(plane, axis))
        lost = np.maximum(0, sharp - np.abs(ndimage.sobel(again, axis)))
        values.append(1 - float(lost.sum()) / max(float(sharp.sum()), 1e-6))
    return max(values)


def _box(shape, subject):
    x, y, w, h = subject
    top, left = int(max(0, y) * shape[0]), int(max(0, x) * shape[1])
    return slice(top, max(top + 2, int((y + h) * shape[0]))), slice(left, max(left + 2, int((x + w) * shape[1])))


def measure(rgb: np.ndarray, subject=None, lit=None) -> dict:
    """Numbers of a photo.

    subject is the box of its face or main object, in fractions. lit is the lightness of
    that same face or object in a photo where it is well lit, when there is one: it is what
    tells a dark skin in good light from a face in shadow.
    """
    linear = to_linear(rgb)
    lab_ = lab(linear)
    l_star = lab_[..., 0]
    top, low = rgb.max(-1), rgb.min(-1)
    p1, p5, p50, p95, p99 = (float(v) for v in np.percentile(l_star, (1, 5, 50, 95, 99)))
    chroma = np.hypot(lab_[..., 1], lab_[..., 2])
    a, b, spread, _ = _cast(linear, lab_)
    readable = (l_star > 25) & (l_star < 97) & (top < 248)
    out = {
        "white_point": float(np.percentile(top, 99)) / 255,
        "median": p50,
        "burnt": float((low >= 251).mean() * 100),
        "crushed": float((top <= 2).mean() * 100),
        "contrast": p99 - p1,
        "cast": float(np.hypot(a, b)),
        "cast_a": a,
        "cast_b": b,
        "cast_spread": spread,
        "neutral": float((chroma[readable] < 4).mean() * 100) if readable.any() else 100.0,
        "saturation": float(np.percentile(chroma, 99)),
        "color_noise": max(_noise(lab_[..., 1]), _noise(lab_[..., 2])),
        "grain": _noise(l_star),
        "blur": _blur(l_star),
    }
    if subject:
        area = _box(l_star.shape, subject)
        out["subject_light"] = float(np.percentile(l_star[area], 85))
        around = np.ones(l_star.shape, bool)
        around[area] = False
        out["around_light"] = float(np.percentile(l_star[around], 85))
        out["subject_min"] = float(lit - MARGINS["subject_below_lit"] if lit else MARGINS["subject_light_min"])
        out["subject_gap"] = MARGINS["subject_gap_lit" if lit else "subject_gap"]
    return out


# ---------------------------------------------------------------- deciding


def _own_color(m: dict) -> bool:
    """The color comes from the scene or its lights, or there is nothing to tell a cast by."""
    g = MARGINS
    return (
        m["cast_spread"] > g["cast_agreement"] * m["cast"]
        or m["neutral"] > g["neutral_max"]
        or m["white_point"] < g["reference_min"]
        or m["median"] < g["dark_scene"]
    )


def propose(m: dict) -> dict:
    """What the margins ask for: {step: strength}. Empty when the photo is right."""
    g, limit, todo = MARGINS, LIMITS, {}
    noisy = max(m["color_noise"] / g["color_noise_max"], m["grain"] / g["grain_max"])
    if noisy > 1:
        todo["denoise"] = min(limit["denoise"], 0.4 + 0.3 * noisy)
    if g["cast_max"] < m["cast"] < g["cast_colored_light"] and not _own_color(m):
        todo["white_balance"] = 1 - 0.6 * g["cast_max"] / m["cast"]
    if m["white_point"] < g["white_point_min"]:
        want = to_linear(np.uint8(round(255 * (g["white_point_min"] + 0.13)))) / max(
            float(to_linear(np.uint8(round(255 * m["white_point"])))), 1e-3
        )
        todo["exposure"] = min(limit["exposure"], float(np.log2(want)))
    elif m["median"] > g["median_max"] and g["burnt_max"] < m["burnt"] < g["burnt_lost"]:
        need = np.log((g["median_max"] - 4) / 100) / np.log(min(m["median"], 98) / 100) - 1
        todo["exposure"] = -min(limit["darken"], float(need))
    if "subject_light" in m:
        light, around = m["subject_light"], m["around_light"]
        if light < m["subject_min"] and around - light > m["subject_gap"]:
            need = np.log2(luminance_of(m["subject_min"] + 2) / max(float(luminance_of(light)), 1e-4))
            todo["subject"] = min(limit["subject"], float(need))
    if m["contrast"] < g["contrast_min"]:
        todo["contrast"] = min(limit["contrast"], (g["contrast_min"] + 4 - m["contrast"]) / 2)
    if g["monochrome"] < m["saturation"] < g["saturation_min"] and m["median"] >= g["dark_scene"]:
        todo["saturation"] = min(limit["saturation"], g["saturation_min"] * 1.1 / m["saturation"] - 1)
    if m["blur"] > g["blur_max"]:
        todo["sharpen"] = min(limit["sharpen"], 0.3 + 4 * (m["blur"] - g["blur_max"]))
    return {step: round(float(todo[step]), 3) for step in STEPS if step in todo}


def notes(m: dict) -> list:
    """What is off and no correction can or should change."""
    g, out = MARGINS, []
    if m["burnt"] > g["burnt_max"]:
        out.append(f"{m['burnt']:.1f} % is pure white and holds no detail to recover")
    if m["crushed"] > g["crushed_max"]:
        out.append(f"{m['crushed']:.1f} % is pure black and holds no detail to recover")
    if m["cast"] >= g["cast_colored_light"]:
        out.append("the light of the place is colored; its color stays")
    elif m["cast"] > g["cast_max"] and _own_color(m):
        out.append("the color comes from the scene or its lights, not from one cast; it stays")
    return out


# ---------------------------------------------------------------- correcting


def _guided(guide, plane, radius, eps):
    mean = lambda v: ndimage.uniform_filter(v, 2 * radius + 1, mode="reflect")
    mg, mp = mean(guide), mean(plane)
    slope = (mean(guide * plane) - mg * mp) / (mean(guide * guide) - mg * mg + eps)
    return mean(slope) * guide + mean(mp - slope * mg)


def _from_lab(lab_):
    fy = (lab_[..., 0] + 16) / 116
    f = np.stack([fy + lab_[..., 1] / 500, fy, fy - lab_[..., 2] / 200], -1)
    xyz = np.where(f > 0.206893, f**3, (f - 16 / 116) / 7.787) * _WHITE
    return np.maximum(xyz @ np.linalg.inv(_TO_XYZ).T.astype(np.float32), 0).astype(np.float32)


def _curve(linear, l_star, new):
    return _scale(linear, luminance_of(np.clip(new, 0, 100)) / np.maximum(linear @ LUMA, 1e-5))


def apply_step(rgb: np.ndarray, step: str, value: float, subject=None) -> np.ndarray:
    linear = to_linear(rgb)
    if step == "white_balance":
        *_, gray = _cast(linear, lab(linear))
        gains = np.clip(np.power(1 / gray, value), 1 - LIMITS["white_balance"], 1 + LIMITS["white_balance"])
        out = linear * (gains / float(gains @ LUMA))
        # Clipped white stays white instead of taking the opposite color.
        keep = np.clip((linear.min(-1) - 0.9) / 0.1, 0, 1)[..., None]
        out = out * (1 - keep) + linear * keep
    elif step == "exposure" and value >= 0:
        shoulder = lambda x: np.where(x < 0.6, x, 0.6 + 0.4 * (1 - np.exp(-(np.maximum(x, 0.6) - 0.6) / 0.4)))
        peak, gain = np.maximum(linear.max(-1), 1e-6), 2.0**value
        out = linear * (shoulder(peak * gain) / shoulder(np.float32(max(gain, 1.0))) / peak)[..., None]
    elif step == "exposure":
        l_star = lightness(linear @ LUMA)
        darker = 100 * np.power(np.clip(l_star, 0, 100) / 100, 1 - value)
        upper = np.clip((l_star - 15) / 45, 0, 1)  # shadows keep their depth
        out = _curve(linear, l_star, l_star + (darker - l_star) * upper)
    elif step == "subject":
        l_star = lightness(linear @ LUMA).astype(np.float32)
        area = _box(l_star.shape, subject)
        light = float(np.percentile(l_star[area], 85))
        base = _guided(l_star / 100, l_star / 100, max(4, max(l_star.shape) // 60), 0.004) * 100
        # Full strength in the subject's tones, none in what is already bright.
        fade = np.clip((light + 32 - base) / 24, 0, 1)
        tone = fade * fade * (3 - 2 * fade)
        x, y, w, h = subject
        ys, xs = np.ogrid[: l_star.shape[0], : l_star.shape[1]]
        ratio = l_star.shape[1] / l_star.shape[0]
        reach = 2.2 * max(w * ratio, h)
        far = (((xs / l_star.shape[1]) - x - w / 2) * ratio / reach) ** 2 + (
            ((ys / l_star.shape[0]) - y - h) / (1.6 * reach)
        ) ** 2
        near = 0.3 + 0.7 * np.exp(-far / 2)
        out = _scale(linear, np.power(2.0, value * tone * near).astype(np.float32))
    elif step == "contrast":
        l_star = lightness(linear @ LUMA)
        lo, hi = (float(v) for v in np.percentile(l_star, (1, 99)))
        lo2, hi2 = max(min(lo, 3), lo - value), min(max(hi, 97), hi + value)
        out = _curve(linear, l_star, lo2 + (l_star - lo) * (hi2 - lo2) / max(hi - lo, 1))
    elif step == "saturation":
        gray = (linear @ LUMA)[..., None]
        out = gray + (linear - gray) * (1 + value)
    elif step == "denoise":
        lab_ = lab(linear)
        light = ndimage.gaussian_filter(lab_[..., 0], 1.0)
        for i in (1, 2):
            lab_[..., i] += value * (_guided(light, lab_[..., i], 4, 30.0) - lab_[..., i])
        grain = _noise(lab_[..., 0])
        if grain > 0.6:
            soft = _guided(lab_[..., 0], lab_[..., 0], 2, (1.6 * grain) ** 2)
            lab_[..., 0] += 0.7 * value * (soft - lab_[..., 0])
        out = _from_lab(lab_)
    elif step == "sharpen":
        l_star = lightness(linear @ LUMA).astype(np.float32)
        new = l_star + 1.6 * value * (l_star - ndimage.gaussian_filter(l_star, 1.2))
        low = ndimage.minimum_filter(l_star, 3) - 2 * np.clip(l_star / 20, 0, 1)
        high = ndimage.maximum_filter(l_star, 3) + 2
        out = _curve(linear, l_star, np.clip(new, low, high))
    else:
        raise ValueError(f"unknown correction: {step}")
    return to_srgb(out)


def _excess(m: dict, step: str) -> float:
    """How far outside its margin the value a step corrects is; 0 inside."""
    g = MARGINS
    return {
        "denoise": lambda: max(m["color_noise"] / g["color_noise_max"], m["grain"] / g["grain_max"]) - 1,
        "white_balance": lambda: m["cast"] - g["cast_max"],
        "exposure": lambda: max(g["white_point_min"] - m["white_point"], (m["median"] - g["median_max"]) / 100),
        "subject": lambda: m.get("subject_min", 0) - m.get("subject_light", 100),
        "contrast": lambda: g["contrast_min"] - m["contrast"],
        "saturation": lambda: g["saturation_min"] - m["saturation"],
        "sharpen": lambda: m["blur"] - g["blur_max"],
    }[step]()


def correct(rgb: np.ndarray, subject=None, by_hand=None, lit=None):
    """Return (array, report). The array is the same object when nothing was needed.

    by_hand holds {step: value} that replace the measured ones; 0 turns a step off.
    """
    by_hand = dict(by_hand or {})
    before = now = measure(rgb, subject, lit)
    asked, done, dropped, out = propose(before), {}, {}, rgb
    for step in STEPS:
        if step in by_hand:
            if by_hand[step]:
                out = apply_step(out, step, by_hand[step], subject)
                now, done[step] = measure(out, subject, lit), by_hand[step]
            continue
        value = propose(now).get(step)  # an earlier step may have solved it, or uncovered it
        if not value:
            continue
        for strength in (value, value / 2):
            trial = apply_step(out, step, strength, subject)
            after = measure(trial, subject, lit)
            worse = [k for k in ("burnt", "crushed") if after[k] - now[k] > COSTS[k] and step != "denoise"]
            worse += [
                k for k in ("color_noise", "grain") if after[k] - now[k] > COSTS[k] and after[k] > MARGINS[f"{k}_max"]
            ]
            if not worse and _excess(after, step) < _excess(now, step) - 1e-6:
                out, now, done[step] = trial, after, round(strength, 3)
                break
        else:
            dropped[step] = "made worse: " + ", ".join(worse) if worse else "no improvement"
    return out, {
        "before": before,
        "after": now,
        "proposed": asked,
        "applied": done,
        "dropped": dropped,
        "notes": notes(before),
    }


# ---------------------------------------------------------------- explaining

_WRONG = {
    "denoise": lambda m: f"grain in the flat areas ({max(m['color_noise'], m['grain']):.1f})",
    "exposure": lambda m: (
        f"underexposed (its brightest 1 % reaches {m['white_point'] * 100:.0f} % of white)"
        if m["white_point"] < MARGINS["white_point_min"]
        else f"overexposed (median lightness {m['median']:.0f}, {m['burnt']:.0f} % burnt)"
    ),
    "white_balance": lambda m: f"a {_hue(m)} cast of {m['cast']:.0f} units",
    "subject": lambda m: f"the subject is in shadow (lightness {m['subject_light']:.0f} against {m['around_light']:.0f} around it)",
    "contrast": lambda m: f"flat (a range of {m['contrast']:.0f} out of 100)",
    "saturation": lambda m: f"dull color (its strongest reaches a chroma of {m['saturation']:.0f})",
    "sharpen": lambda m: f"soft (blur {m['blur']:.2f} out of 1)",
}


def _hue(m):
    a, b = m["cast_a"], m["cast_b"]
    if abs(b) >= abs(a):
        return "yellow" if b > 0 else "blue"
    return "magenta" if a > 0 else "green"


def amount(step: str, value: float) -> str:
    if step in ("exposure", "subject"):
        curve = step == "exposure" and value < 0
        return f"bright tones lowered by {-value:.2f}" if curve else f"{step} {value:+.2f} stops"
    if step == "contrast":
        return f"contrast +{value:.0f} at each end"
    if step == "saturation":
        return f"saturation {value * 100:+.0f} %"
    if step == "white_balance":
        return f"white balance, {value * 100:.0f} % of the cast"
    return f"{step} {value:.2f}"


def sentence(report: dict, applied=True) -> str:
    """What is off and what was, or would be, corrected."""
    m, steps = report["before"], report["applied" if applied else "proposed"]
    parts = []
    if steps:
        off = [_WRONG[s](m) for s in steps if s in report["proposed"]]
        did = ", ".join(amount(s, v) for s, v in steps.items())
        lead = ("; ".join(off) + ": " if off else "") + did
        parts.append(lead[0].upper() + lead[1:])
    elif not report["dropped"]:
        parts.append("Right as it is, nothing to correct")
    for step, why in report["dropped"].items():
        parts.append(f"Left {step} as it was ({why})")
    return ". ".join(parts + [n[0].upper() + n[1:] for n in report["notes"]]) + "."
