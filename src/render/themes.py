"""Colour palettes of the terrain themes (scheme option terrain.theme)."""

from dataclasses import dataclass

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Theme:
    soil: Color
    soil_dark: Color
    grass: Color
    sky_top: Color
    sky_bottom: Color
    water: Color
    water_line: Color
    mountains: tuple[Color, Color]


THEMES = {
    "erde": Theme(
        (122, 82, 48),
        (92, 60, 34),
        (88, 170, 64),
        (30, 41, 82),
        (125, 160, 214),
        (30, 90, 160),
        (150, 200, 255),
        ((70, 90, 140), (52, 70, 116)),
    ),
    "eis": Theme(
        (170, 205, 230),
        (110, 150, 190),
        (240, 250, 255),
        (40, 70, 120),
        (180, 215, 240),
        (40, 110, 170),
        (210, 240, 255),
        ((120, 150, 190), (90, 120, 165)),
    ),
    "mond": Theme(
        (150, 150, 158),
        (96, 96, 104),
        (200, 200, 210),
        (6, 8, 20),
        (30, 32, 60),
        (40, 50, 90),
        (120, 130, 180),
        ((50, 52, 70), (36, 38, 54)),
    ),
    "lava": Theme(
        (80, 56, 48),
        (48, 30, 26),
        (40, 34, 30),
        (60, 16, 12),
        (170, 70, 40),
        (210, 70, 20),
        (255, 190, 80),
        ((90, 40, 30), (64, 28, 22)),
    ),
    "suess": Theme(
        (236, 150, 190),
        (196, 100, 150),
        (120, 220, 200),
        (120, 70, 150),
        (250, 190, 220),
        (120, 70, 40),
        (220, 160, 110),
        ((200, 130, 200), (170, 100, 180)),
    ),
}


def theme(name: str) -> Theme:
    return THEMES.get(name, THEMES["erde"])
