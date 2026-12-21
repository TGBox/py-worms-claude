"""Procedurally drawn weapon icons, held by worms and shown in the HUD."""

import math
from pathlib import Path

import pygame

from src.core.persistence import assets_dir

DARK = (30, 32, 40)


def _rotated(
    origin: tuple[float, float], angle: float, dx: float, dy: float
) -> tuple[float, float]:
    cos, sin = math.cos(angle), math.sin(angle)
    return (origin[0] + dx * cos - dy * sin, origin[1] + dx * sin + dy * cos)


def draw_weapon(
    canvas: pygame.Surface, key: str, pos: tuple[float, float], angle: float, scale: float = 1.0
) -> None:
    """Draw weapon `key` at pos, pointing along `angle` (screen radians, 0 = right)."""

    def at(dx: float, dy: float) -> tuple[float, float]:
        return _rotated(pos, angle, dx * scale, dy * scale)

    width = max(1, round(4 * scale))
    if key == "bazooka":
        pygame.draw.line(canvas, (70, 96, 60), at(-4, 0), at(10, 0), width)
        pygame.draw.line(canvas, DARK, at(9, 0), at(11, 0), width + 1)
        pygame.draw.line(canvas, (120, 140, 90), at(-2, 2), at(1, 4), max(1, round(2 * scale)))
    elif key == "grenade":
        center = at(5, 0)
        pygame.draw.circle(canvas, (60, 120, 50), center, max(2, round(3.5 * scale)))
        pygame.draw.circle(canvas, DARK, center, max(2, round(3.5 * scale)), 1)
        pygame.draw.line(canvas, (190, 190, 200), at(5, -3), at(7, -5), 1)
    elif key == "shotgun":
        for offset in (-1, 1):
            pygame.draw.line(canvas, (90, 90, 100), at(-3, offset), at(11, offset), 2)
        pygame.draw.line(canvas, (120, 80, 40), at(-5, 1), at(1, 2), max(1, round(3 * scale)))
    elif key == "airstrike":
        box = [at(-1, -3), at(6, -3), at(6, 3), at(-1, 3)]
        pygame.draw.polygon(canvas, (80, 84, 96), box)
        pygame.draw.line(canvas, (200, 60, 60), at(4, -3), at(7, -9), 1)
        pygame.draw.circle(canvas, (240, 220, 80), at(1.5, 0), max(1, round(1.2 * scale)))
    elif key == "homing":
        pygame.draw.line(canvas, (70, 80, 110), at(-4, 0), at(9, 0), width)
        pygame.draw.circle(canvas, (90, 170, 255), at(10, 0), max(1, round(2 * scale)))
        for side in (-1, 1):
            pygame.draw.line(canvas, (200, 60, 60), at(-4, 0), at(-6, 3 * side), 1)
    elif key == "mortar":
        pygame.draw.line(canvas, (60, 66, 60), at(-2, 0), at(7, 0), max(2, round(6 * scale)))
        pygame.draw.line(canvas, DARK, at(7, 0), at(8, 0), max(2, round(6 * scale)))
    elif key in ("cluster", "banana"):
        center = at(5, 0)
        radius = max(2, round(3.5 * scale))
        if key == "banana":
            pygame.draw.circle(canvas, (250, 214, 60), center, radius)
            pygame.draw.circle(canvas, (120, 90, 20), at(3, -2), max(1, round(1.2 * scale)))
        else:
            pygame.draw.circle(canvas, (170, 60, 50), center, radius)
            pygame.draw.line(canvas, DARK, at(2, 0), at(8, 0), 1)
            pygame.draw.line(canvas, DARK, at(5, -3), at(5, 3), 1)
        pygame.draw.circle(canvas, DARK, center, radius, 1)
    elif key == "uzi":
        pygame.draw.line(canvas, (60, 60, 70), at(-2, 0), at(8, 0), max(2, round(3 * scale)))
        pygame.draw.line(canvas, (40, 40, 48), at(2, 1), at(1, 5), max(1, round(2 * scale)))
    elif key == "firepunch":
        pygame.draw.circle(canvas, (255, 168, 176), at(5, 0), max(2, round(3 * scale)))
        for i, color in enumerate(((255, 200, 60), (255, 120, 40))):
            pygame.draw.line(canvas, color, at(2 - i, -3), at(-3 - i, -7), 1)
    elif key == "baseball":
        pygame.draw.line(canvas, (170, 120, 60), at(-3, 1), at(4, 0), max(1, round(2 * scale)))
        pygame.draw.line(canvas, (190, 140, 75), at(4, 0), at(11, -1), max(2, round(4 * scale)))
    elif key == "dynamite":
        pygame.draw.line(canvas, (200, 40, 40), at(2, 0), at(9, 0), max(2, round(4 * scale)))
        pygame.draw.line(canvas, (230, 220, 200), at(9, 0), at(11, -3), 1)
        pygame.draw.circle(canvas, (255, 220, 80), at(11, -3), max(1, round(scale)))
    elif key == "mine":
        pygame.draw.circle(canvas, (60, 64, 72), at(5, 0), max(2, round(4 * scale)))
        pygame.draw.circle(canvas, (255, 60, 60), at(5, -2), max(1, round(1.3 * scale)))
    elif key == "teleport":
        pygame.draw.circle(canvas, (170, 120, 255), at(5, 0), max(2, round(4 * scale)), 2)
        pygame.draw.circle(canvas, (230, 210, 255), at(5, 0), max(1, round(1.5 * scale)))
    elif key == "girder":
        pygame.draw.line(canvas, (150, 158, 170), at(-3, 0), at(12, 0), max(2, round(4 * scale)))
        for dx in (0, 4, 8):
            pygame.draw.line(canvas, (90, 96, 108), at(dx - 1, -1), at(dx + 1, 1), 1)
    elif key == "parachute":
        top = [at(-1, -1), at(1, -5), at(5, -7), at(9, -5), at(11, -1)]
        pygame.draw.polygon(canvas, (230, 90, 90), top)
        for end in (at(-1, -1), at(11, -1)):
            pygame.draw.line(canvas, (220, 220, 220), end, at(5, 4), 1)
    elif key == "rope":
        pygame.draw.arc(canvas, (200, 170, 110), (*at(-2, -6), 12 * scale, 12 * scale), 0, 5, 2)
        pygame.draw.line(canvas, (150, 150, 160), at(8, -4), at(12, -7), max(1, round(2 * scale)))
    elif key == "bungee":
        points = [at(-2 + i * 2.2, -3 if i % 2 else 3) for i in range(7)]
        pygame.draw.lines(canvas, (240, 120, 200), False, points, 2)
    elif key == "jetpack":
        pygame.draw.rect(canvas, (110, 120, 140), (*at(1, -5), 8 * scale, 9 * scale))
        pygame.draw.polygon(canvas, (255, 170, 50), [at(2, 4), at(8, 4), at(5, 10)])
    elif key == "blowtorch":
        pygame.draw.line(canvas, (90, 90, 100), at(-3, 0), at(6, 0), max(2, round(4 * scale)))
        pygame.draw.polygon(canvas, (255, 150, 40), [at(6, -3), at(14, 0), at(6, 3)])
    elif key == "jackhammer":
        pygame.draw.line(canvas, (200, 170, 40), at(5, -7), at(5, 3), max(2, round(5 * scale)))
        pygame.draw.line(canvas, (140, 140, 150), at(5, 3), at(5, 8), max(1, round(2 * scale)))
        pygame.draw.line(canvas, DARK, at(1, -7), at(9, -7), max(1, round(2 * scale)))
    elif key == "drill":
        pygame.draw.polygon(canvas, (150, 160, 175), [at(0, -4), at(13, 0), at(0, 4)])
        for dx in (3, 7):
            pygame.draw.line(canvas, DARK, at(dx, -3), at(dx + 2, 3), 1)
    elif key == "lowgravity":
        pygame.draw.circle(canvas, (220, 220, 200), at(5, 0), max(2, round(5 * scale)))
        pygame.draw.circle(canvas, (170, 170, 150), at(3, -1), max(1, round(1.5 * scale)))
    elif key == "doubledamage":
        for dx in (1, 8):
            pygame.draw.circle(canvas, (230, 60, 60), at(dx, 0), max(2, round(3.5 * scale)))
    elif key == "fastwalk":
        pygame.draw.polygon(
            canvas,
            (240, 200, 60),
            [at(0, -2), at(9, -2), at(9, -5), at(14, 0), at(9, 5), at(9, 2), at(0, 2)],
        )
    elif key == "lasersight":
        pygame.draw.line(canvas, (255, 40, 40), at(-3, 0), at(14, 0), 1)
        pygame.draw.circle(canvas, (255, 40, 40), at(5, 0), max(2, round(3 * scale)), 1)
    elif key == "selectworm":
        pygame.draw.circle(canvas, (255, 168, 176), at(5, 0), max(2, round(4 * scale)))
        pygame.draw.polygon(canvas, (255, 255, 255), [at(2, -9), at(8, -9), at(5, -5)])
    elif key == "skipgo":
        for dx in (2, 7):
            pygame.draw.line(
                canvas, (200, 200, 210), at(dx, -5), at(dx, 5), max(2, round(3 * scale))
            )
    elif key == "surrender":
        pygame.draw.line(canvas, (150, 110, 60), at(0, 6), at(0, -8), 1)
        pygame.draw.rect(canvas, (245, 245, 245), (*at(0, -8), 9 * scale, 6 * scale))
    elif key in SIMPLE_ICONS:
        for shape in SIMPLE_ICONS[key]:
            kind, color = shape[0], shape[1]
            if kind == "c":
                _, _, dx, dy, r = shape
                pygame.draw.circle(canvas, color, at(dx, dy), max(1, round(r * scale)))
            elif kind == "l":
                _, _, ax, ay, bx, by, w = shape
                pygame.draw.line(canvas, color, at(ax, ay), at(bx, by), max(1, round(w * scale)))
            else:  # polygon
                pygame.draw.polygon(canvas, color, [at(px, py) for px, py in shape[2]])
    else:
        pygame.draw.circle(canvas, (150, 150, 160), at(5, 0), max(2, round(3 * scale)))


_ICON_CACHE: dict[tuple[str, int], pygame.Surface | None] = {}


def icon_surface(key: str, size: int) -> pygame.Surface | None:
    """The painted icon from assets/icons/<key>.png (made by scripts/make_icons.py), scaled
    once per size and cached; None if the file is missing."""
    cache_key = (key, size)
    if cache_key not in _ICON_CACHE:
        # Mod weapons name their PNG with a full path (checked to lie inside the mod folder).
        path = Path(key) if key.lower().endswith(".png") else assets_dir() / "icons" / f"{key}.png"
        surface = None
        if path.is_file():
            try:
                image = pygame.image.load(str(path))
                surface = pygame.transform.smoothscale(image, (size, size))
            except (pygame.error, ValueError):
                surface = None
        _ICON_CACHE[cache_key] = surface
    return _ICON_CACHE[cache_key]


def draw_icon(canvas: pygame.Surface, key: str, center: tuple[float, float], size: float) -> None:
    """Menu and HUD: the painted icon, or the simple vector drawing as a fallback."""
    surface = icon_surface(key, round(size))
    if surface is not None:
        canvas.blit(surface, surface.get_rect(center=(round(center[0]), round(center[1]))))
        return
    draw_weapon(canvas, key, (center[0] - size * 0.25, center[1]), 0.0, size / 26)


WOOL = (240, 240, 235)
# Phase 7 icons from simple shapes: ("c", color, dx, dy, r), ("l", color, ax, ay, bx, by, w),
# ("p", color, [(x, y), ...]).
SIMPLE_ICONS: dict[str, list[tuple]] = {  # type: ignore[type-arg]
    "sheep": [("c", WOOL, 3, 0, 4), ("c", WOOL, 6, -1, 4), ("c", DARK, 10, -2, 2.5)],
    "cake": [
        ("p", (150, 90, 50), [(0, -2), (10, -2), (10, 4), (0, 4)]),
        ("l", (250, 230, 240), 0, -3, 10, -3, 2),
        ("l", (240, 240, 120), 5, -3, 5, -8, 1),
        ("c", (255, 170, 40), 5, -9, 1.5),
    ],
    "bunny": [
        ("c", WOOL, 5, 1, 4),
        ("l", WOOL, 4, -2, 3, -9, 2),
        ("l", WOOL, 7, -2, 8, -9, 2),
    ],
    "rocketsheep": [
        ("c", WOOL, 4, 0, 4),
        ("c", DARK, 8, -2, 2.5),
        ("p", (255, 160, 40), [(-1, -2), (-6, 0), (-1, 2)]),
    ],
    "mole": [("c", (110, 80, 60), 5, 0, 5), ("c", (240, 150, 160), 10, 0, 1.5)],
    "bees": [
        ("c", (250, 210, 40), 2, -3, 2),
        ("c", (250, 210, 40), 8, 0, 2),
        ("c", (250, 210, 40), 4, 4, 2),
        ("l", DARK, 8, -2, 8, 2, 1),
    ],
    "kamikaze": [("c", (255, 168, 176), 5, 0, 5), ("l", (220, 40, 40), 0, -2, 10, -2, 2)],
    "duck": [
        ("c", (250, 220, 50), 4, 1, 4),
        ("c", (250, 220, 50), 8, -3, 2.5),
        ("p", (240, 140, 40), [(10, -3), (13, -2), (10, -1)]),
    ],
    "blackhole": [("c", (150, 90, 220), 5, 0, 6), ("c", (10, 5, 20), 5, 0, 4)],
    "swap": [
        ("l", (90, 200, 255), 0, -2, 10, -2, 2),
        ("p", (90, 200, 255), [(10, -5), (13, -2), (10, 1)]),
        ("l", (255, 160, 90), 10, 3, 0, 3, 2),
        ("p", (255, 160, 90), [(0, 0), (-3, 3), (0, 6)]),
    ],
    "disco": [
        ("c", (200, 205, 215), 5, 0, 5),
        ("l", (255, 80, 80), 5, 0, -1, -6, 1),
        ("l", (80, 255, 120), 5, 0, 11, -6, 1),
    ],
    "gravity": [
        ("l", (160, 200, 255), 5, 6, 5, -6, 2),
        ("p", (160, 200, 255), [(1, -4), (5, -9), (9, -4)]),
    ],
    "balloon": [
        ("c", (230, 60, 70), 5, -4, 4),
        ("l", (200, 200, 200), 5, 0, 5, 5, 1),
        ("c", DARK, 5, 7, 2),
    ],
    "magnet": [
        ("l", (220, 50, 50), 1, -5, 1, 4, 3),
        ("l", (220, 50, 50), 9, -5, 9, 4, 3),
        ("l", (220, 50, 50), 1, 4, 9, 4, 3),
        ("l", (210, 210, 220), 1, -5, 1, -3, 3),
        ("l", (210, 210, 220), 9, -5, 9, -3, 3),
    ],
    "wand": [("l", (120, 80, 40), -2, 4, 9, -4, 2), ("c", (255, 240, 120), 10, -5, 2.5)],
    "confetti": [
        ("c", (230, 90, 230), 5, 0, 4),
        ("c", (255, 80, 80), 0, -5, 1),
        ("c", (80, 220, 120), 10, -5, 1),
        ("c", (255, 220, 60), 11, 2, 1),
    ],
    "molotov": [
        ("p", (90, 140, 70), [(1, -2), (9, -2), (9, 4), (1, 4)]),
        ("l", (230, 230, 220), 5, -2, 5, -6, 2),
        ("c", (255, 150, 40), 5, -8, 2),
    ],
    "gasgrenade": [("c", (120, 170, 60), 5, 0, 4), ("c", (170, 230, 120), 9, -5, 2.5)],
    "minigun": [
        ("l", (90, 90, 100), -3, -2, 12, -2, 2),
        ("l", (90, 90, 100), -3, 0, 12, 0, 2),
        ("l", (90, 90, 100), -3, 2, 12, 2, 2),
        ("l", DARK, -5, 0, -2, 0, 5),
    ],
    "sniper": [
        ("l", (70, 70, 80), -5, 0, 14, 0, 2),
        ("l", (120, 80, 40), -6, 1, -1, 2, 3),
        ("l", DARK, 2, -3, 7, -3, 2),
    ],
    "bow": [
        ("l", (150, 110, 60), 2, -7, 6, 0, 2),
        ("l", (150, 110, 60), 6, 0, 2, 7, 2),
        ("l", (220, 220, 220), 2, -7, 2, 7, 1),
        ("l", (200, 200, 210), 0, 0, 12, 0, 1),
    ],
    "stickymine": [("c", (80, 80, 90), 5, 0, 4), ("c", (120, 220, 90), 5, 4, 2)],
    "fridges": [
        ("p", (235, 240, 245), [(1, -6), (9, -6), (9, 6), (1, 6)]),
        ("l", (120, 130, 140), 1, -1, 9, -1, 1),
        ("l", (120, 130, 140), 7, -4, 7, -2, 1),
    ],
    "napalm": [
        ("p", (255, 150, 40), [(1, 4), (5, -7), (9, 4)]),
        ("p", (255, 220, 80), [(3, 4), (5, -2), (7, 4)]),
    ],
    "piano": [
        ("p", (25, 20, 20), [(-1, -5), (11, -5), (11, 4), (-1, 4)]),
        ("l", (240, 240, 240), 0, 3, 10, 3, 2),
    ],
}
