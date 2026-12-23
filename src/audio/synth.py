"""Sound synthesis without assets: noise bursts, chirps and thuds as 16-bit mono PCM.

Pure Python and deterministic (fixed seeds), so tests can check the samples.
"""

import math
import random
from array import array

RATE = 22050


def _envelope(t: float, attack: float, decay: float) -> float:
    if t < attack:
        return t / attack
    return math.exp(-(t - attack) / decay)


def _pcm(samples: list[float], gain: float = 0.9) -> bytes:
    peak = max(1e-9, max(abs(s) for s in samples))
    scale = 32767 * gain / peak
    return array("h", (int(s * scale) for s in samples)).tobytes()


def _lowpass(samples: list[float], amount: float) -> list[float]:
    out, last = [], 0.0
    for s in samples:
        last += (s - last) * amount
        out.append(last)
    return out


def explosion(size: float = 1.0, seed: int = 1) -> bytes:
    """Low rumble: filtered noise with a punchy start and a long tail."""
    rng = random.Random(seed)
    length = int(RATE * (0.5 + 0.5 * size))
    raw = [
        rng.uniform(-1, 1) * _envelope(i / RATE, 0.005, 0.12 + 0.2 * size) for i in range(length)
    ]
    body = _lowpass(raw, 0.08)
    thump = [
        math.sin(2 * math.pi * 55 * i / RATE) * math.exp(-i / (RATE * 0.12)) for i in range(length)
    ]
    return _pcm([b * 3 + t for b, t in zip(body, thump, strict=True)])


def throw(seed: int = 2) -> bytes:
    """Whoosh: noise whose filter opens and closes."""
    rng = random.Random(seed)
    length = int(RATE * 0.35)
    out, last = [], 0.0
    for i in range(length):
        t = i / length
        amount = 0.02 + 0.25 * math.sin(math.pi * t)
        last += (rng.uniform(-1, 1) - last) * amount
        out.append(last * math.sin(math.pi * t))
    return _pcm(out, 0.6)


def shot(seed: int = 3) -> bytes:
    """Short crack for rifles and melee."""
    rng = random.Random(seed)
    length = int(RATE * 0.12)
    return _pcm([rng.uniform(-1, 1) * math.exp(-i / (RATE * 0.02)) for i in range(length)], 0.7)


def splash(seed: int = 4) -> bytes:
    """Water: bright noise plus a few bubbly chirps."""
    rng = random.Random(seed)
    length = int(RATE * 0.6)
    noise = _lowpass(
        [rng.uniform(-1, 1) * _envelope(i / RATE, 0.01, 0.15) for i in range(length)], 0.3
    )
    bubbles = [0.0] * length
    for _ in range(5):
        start = rng.randrange(length // 3)
        freq = rng.uniform(400, 900)
        for i in range(start, min(length, start + RATE // 20)):
            k = (i - start) / RATE
            bubbles[i] += math.sin(2 * math.pi * freq * (1 + 6 * k) * k) * math.exp(-k * 60)
    return _pcm([n + 0.4 * b for n, b in zip(noise, bubbles, strict=True)], 0.7)


def squeak(pitch: float = 1.0) -> bytes:
    """Worm "ouch": a rising then falling chirp."""
    length = int(RATE * 0.22)
    out, phase = [], 0.0
    for i in range(length):
        t = i / length
        freq = pitch * (700 + 500 * math.sin(math.pi * t))
        phase += 2 * math.pi * freq / RATE
        out.append(math.sin(phase) * math.sin(math.pi * t))
    return _pcm(out, 0.5)


def thud() -> bytes:
    """Crate landing: a dull knock."""
    length = int(RATE * 0.18)
    return _pcm(
        [
            math.sin(2 * math.pi * 90 * i / RATE) * math.exp(-i / (RATE * 0.04))
            for i in range(length)
        ],
        0.8,
    )


def pickup() -> bytes:
    """Collecting a crate: two bright notes."""
    length = int(RATE * 0.2)
    half = length // 2
    out = []
    for i in range(length):
        freq = 880 if i < half else 1320
        out.append(math.sin(2 * math.pi * freq * i / RATE) * math.exp(-(i % half) / (RATE * 0.05)))
    return _pcm(out, 0.5)


def charge_tick(step: int) -> bytes:
    """Charging: a short beep that gets higher with every eighth of the power."""
    length = int(RATE * 0.05)
    freq = 330 * 2 ** (step / 8)
    return _pcm(
        [
            math.sin(2 * math.pi * freq * i / RATE) * math.sin(math.pi * i / length)
            for i in range(length)
        ],
        0.35,
    )


CHARGE_STEPS = 8

SOUNDS = {
    "explosion": lambda: explosion(1.0),
    "explosion_small": lambda: explosion(0.3, seed=5),
    "throw": throw,
    "shot": shot,
    "splash": splash,
    "squeak": squeak,
    "thud": thud,
    "pickup": pickup,
    **{f"charge_{step}": (lambda step=step: charge_tick(step)) for step in range(CHARGE_STEPS)},
}
