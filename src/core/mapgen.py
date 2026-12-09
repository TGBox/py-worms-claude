"""Procedural island generator based on layered 1D value noise."""

import random
from typing import Any

from src.core import dmath
from src.core.terrain import Terrain


def _value_noise(rng: random.Random, length: int, step: int) -> list[float]:
    """Smoothly interpolated random values in [-1, 1] for each x."""
    points = [rng.uniform(-1.0, 1.0) for _ in range(length // step + 2)]
    values = []
    for x in range(length):
        i, frac = divmod(x / step, 1.0)
        i = int(i)
        t = (1 - dmath.cos(frac * dmath.PI)) / 2
        values.append(points[i] * (1 - t) + points[i + 1] * t)
    return values


def surface_profile(
    width: int,
    height: int,
    water_level: int,
    seed: int,
    islands: int = 1,
    roughness: float = 1.0,
) -> list[int]:
    """Top surface row per column; edges (and gaps between islands) sink below the water."""
    rng = random.Random(seed)
    octaves = [(260, 1.0), (110, 0.45 * roughness), (40, 0.15 * roughness)]
    layers = [_value_noise(rng, width, step) for step, _ in octaves]
    total = 1.6  # fixed normalisation: roughness really changes the amplitude
    base = height * 0.55
    amplitude = height * 0.22
    gaps = [width * k / islands for k in range(1, islands)]
    profile = []
    for x in range(width):
        noise = sum(layer[x] * weight for layer, (_, weight) in zip(layers, octaves)) / total
        # Falloff towards both edges so the map reads as an island.
        edge = min(x, width - 1 - x) / (width * 0.12)
        falloff = min(1.0, edge)
        top = base + noise * amplitude
        top = top * falloff + (water_level + 40) * (1 - falloff)
        for gap in gaps:  # deep channels between islands
            channel = min(1.0, abs(x - gap) / (width * 0.05))
            top = top * channel + (water_level + 140) * (1 - channel)
        profile.append(int(top))
    return profile


def generate_terrain(
    width: int,
    height: int,
    water_level: int,
    seed: int,
    islands: int = 1,
    caves: int = -1,
    platforms: int = -1,
    roughness: float = 1.0,
    style: str = "insel",
) -> Terrain:
    """Build an island with caves and a few floating platforms (-1 = random count).

    `style="festung"` builds two castles on plateaus separated by water instead.
    """
    if style == "festung":
        return generate_fortress(width, height, water_level, seed)
    rng = random.Random(seed * 7919 + 13)
    terrain = Terrain(width, height)
    profile = surface_profile(width, height, water_level, seed, islands, roughness)
    for x, top in enumerate(profile):
        terrain.fill_column(x, top)

    # Floating islands above the main land mass.
    for _ in range(rng.randint(2, 4) if platforms < 0 else platforms):
        cx = rng.uniform(width * 0.2, width * 0.8)
        cy = rng.uniform(height * 0.18, height * 0.4)
        for _ in range(rng.randint(3, 6)):
            terrain.fill_circle(
                cx + rng.uniform(-60, 60), cy + rng.uniform(-10, 14), rng.uniform(18, 34)
            )

    # Caves: random walks of carved circles beneath the surface.
    for _ in range(rng.randint(3, 6) if caves < 0 else caves):
        x = rng.uniform(width * 0.15, width * 0.85)
        surface = terrain.surface_y(x) or water_level
        y = rng.uniform(surface + 60, max(surface + 61, water_level - 30))
        angle = rng.uniform(0, dmath.TWO_PI)
        for _ in range(rng.randint(10, 25)):
            terrain.carve_circle(x, y, rng.uniform(14, 26))
            angle += rng.uniform(-0.6, 0.6)
            x += dmath.cos(angle) * 14
            y = min(water_level - 20, y + dmath.sin(angle) * 8)
    terrain.carved.clear()
    return terrain


def generate_fortress(width: int, height: int, water_level: int, seed: int) -> Terrain:
    """Two plateaus with a castle each, separated by a water channel (scheme style "festung")."""
    rng = random.Random(seed * 104729 + 7)
    terrain = Terrain(width, height)
    ground = int(height * 0.62)
    noise = _value_noise(rng, width, 120)
    channel = (width * 0.44, width * 0.56)
    for x in range(width):
        edge = min(x, width - 1 - x) / (width * 0.06)
        middle = min(abs(x - channel[0]), abs(x - channel[1]))
        inside = channel[0] < x < channel[1]
        falloff = 0.0 if inside else min(1.0, edge, middle / (width * 0.03))
        top = ground + noise[x] * 18
        top = top * falloff + (water_level + 40) * (1 - falloff)
        terrain.fill_column(x, int(top))
    for centre in (width * 0.22, width * 0.78):
        _castle(terrain, rng, centre, ground)
    terrain.carved.clear()
    return terrain


def _castle(terrain: Terrain, rng: random.Random, centre: float, ground: int) -> None:
    half = 110
    wall_top = ground - 120
    left, right = int(centre - half), int(centre + half)
    for x in range(left, right):
        local = x - left
        tower = local < 34 or local >= 2 * half - 34
        top = wall_top - (50 if tower else 0)
        crenel = (local // 12) % 2 == 0
        terrain.fill_column(x, top - (10 if crenel else 0))
    # Hollow keep with two floors, so worms can stand inside.
    for floor in (ground - 18, ground - 78):
        for x in range(left + 40, right - 40, 10):
            terrain.carve_circle(x, floor, 22)
    for side in (left + 17, right - 17):  # tower rooms
        terrain.carve_circle(side, wall_top - 10, 12)
    terrain.carve_circle(centre + rng.uniform(-20, 20), wall_top - 2, 9)  # a window


def generate_for_options(width: int, height: int, options: Any, seed: int) -> Terrain:
    """Generated map for a scheme's terrain options (`GameScheme.terrain`)."""
    return generate_terrain(
        width,
        height,
        options.water_level,
        seed,
        islands=options.islands,
        caves=options.caves,
        platforms=options.platforms,
        roughness=options.roughness,
        style=options.style,
    )
