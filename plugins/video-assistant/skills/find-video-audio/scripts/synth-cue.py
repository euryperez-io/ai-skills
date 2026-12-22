"""Render a short cue without samples.

  cut     dry low hit for a shot cut
  whip    low hit with a touch of air, for a shot cut
  card    rising tone for an entrance
  tap     thud of a card that lands; three pitches tell three cards apart
  pop     soft pop for a label
  creak   dry wood about to give way
  rise    air that rises and lands on a low hit, 0.6 s in
  tumble  low hit and six cards that fall after it
"""
import argparse
import math
import random
import struct
import wave

RATE = 48000
PITCH = {"cut": 95, "whip": 95, "card": 420, "tap": 200, "pop": 400, "creak": None, "rise": 55, "tumble": 60}

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("kind", choices=PITCH)
parser.add_argument("output")
parser.add_argument("--hz", type=float, help="Base pitch in Hz: " + ", ".join(f"{kind} {hz}" for kind, hz in PITCH.items() if hz))
args = parser.parse_args()
if args.hz is not None and args.kind == "creak":
    parser.error("creak has no pitch: leave --hz out")
if args.hz is not None and not 20 <= args.hz <= 5000:
    parser.error("--hz takes a pitch from 20 to 5000")
hz = args.hz or PITCH[args.kind]
noise = random.Random(0)


def simple(card):
    duration = .26 if card else .11
    signal = []
    for i in range(round(RATE * duration)):
        t = i / RATE
        x = t / duration
        phase = hz * (t + .45 * t * x if card else t + .012 * (1 - math.exp(-100 * t)))
        sample = .65 * math.sin(math.tau * phase) + .25 * noise.uniform(-1, 1) * math.exp(-80 * t)
        signal.append(sample * (min(1, t * 1000) * (1 - x) ** (2 if card else 4)))
    return signal


def tone(seconds, pitch, decay):
    """A sine that follows pitch(t) and dies away."""
    phase, signal = 0, []
    for i in range(round(RATE * seconds)):
        t = i / RATE
        phase += pitch(t) / RATE
        signal.append(math.sin(math.tau * phase) * math.exp(-decay * t) * min(1, t / .002))
    return signal


def air(seconds, start, end, shape):
    """Noise in a band that moves from start to end Hz, with an rms of 1 before shape(t)."""
    count = round(RATE * seconds)
    signal = [noise.gauss(0, 1) for _ in range(count)]
    for _ in range(2):
        low = band = 0
        for i, sample in enumerate(signal):
            g = math.tan(math.pi * start * (end / start) ** (i / count) / RATE)
            signal[i] = now = (band + g * (sample - low)) / (1 + g * (g + 1.5))
            low += 2 * g * now
            band = 2 * now - band
    level = math.sqrt(sum(sample * sample for sample in signal) / count)
    return [sample / level * shape(i / RATE) for i, sample in enumerate(signal)]


def mix(seconds, *layers, cutoff=None):
    """Layers of (second, level, signal), softened above cutoff Hz, with a peak of 0.7 and a clean end."""
    signal = [0] * round(RATE * seconds)
    for at, level, layer in layers:
        for i, sample in enumerate(layer, round(RATE * at)):
            signal[i] += level * sample
    if cutoff:
        keep, last = math.exp(-math.tau * cutoff / RATE), 0
        for i, sample in enumerate(signal):
            signal[i] = last = keep * last + (1 - keep) * sample
    peak = max(map(abs, signal))
    return [.7 * sample / peak * min(1, (len(signal) - i) / (.005 * RATE)) for i, sample in enumerate(signal)]


def fade(decay):
    return lambda t: math.exp(-decay * t)


def render(kind):
    if kind in ("cut", "card"):
        return simple(kind == "card")
    if kind == "whip":
        return mix(.24, (0, 1, tone(.24, lambda t: hz * 2.5 ** (1 - min(1, t / .08)), 22)),
                   (0, .08, air(.24, 2200, 600, fade(30))), cutoff=1800)
    if kind == "tap":
        return mix(.16, (0, 1, tone(.16, lambda t: hz, 35)), (0, .17, air(.16, 3000, 1200, fade(80))), cutoff=3000)
    if kind == "pop":
        return mix(.1, (0, 1, tone(.1, lambda t: hz * (2.25 - 1.25 * min(1, t / .03)), 60)))
    if kind == "creak":
        return mix(.45, *((noise.uniform(0, .42), noise.uniform(.3, 1), [noise.gauss(0, 1) * math.exp(-400 * i / RATE) for i in range(1200)])
                          for _ in range(14)), cutoff=4500)
    if kind == "rise":
        return mix(1.5, (0, .17, air(.6, 300, 2800, lambda t: (t / .6) ** 2)),
                   (.6, 1, tone(.9, lambda t: hz * (1 + .7 * math.exp(-20 * t)), 5)))
    cards = []
    for i, at in enumerate((.05, .18, .34, .52, .74, .98)):
        pitch = hz * (13 - i) / 3
        cards += [(at, .8 - .07 * i, tone(.14, lambda t: pitch, 40)), (at, .185 * (.8 - .07 * i), air(.14, 2600, 1000, fade(60)))]
    return mix(1.6, (0, .9, tone(1, lambda t: hz * (1 + .5 * math.exp(-16 * t)), 6)), *cards, cutoff=3500)


samples = b"".join(struct.pack("<h", round(32767 * sample)) for sample in render(args.kind))
with wave.open(args.output, "wb") as stream:
    stream.setparams((1, 2, RATE, 0, "NONE", "NONE"))
    stream.writeframes(samples)
