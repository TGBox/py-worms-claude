"""Shared geometry tables (also handed to the Rust kernel so both backends agree bit for bit)."""

from src.core import dmath

CIRCLE_SAMPLES = 12
CIRCLE_OFFSETS = [
    (dmath.cos(2 * dmath.PI * i / CIRCLE_SAMPLES), dmath.sin(2 * dmath.PI * i / CIRCLE_SAMPLES))
    for i in range(CIRCLE_SAMPLES)
]
CIRCLE_POINTS = [(0.0, 0.0), *CIRCLE_OFFSETS]  # centre first, then the rim
