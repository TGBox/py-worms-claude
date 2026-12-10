"""Main-menu artwork: the logo built from the game's own terrain and the aiming reticle."""

import math
import random

import pygame

from src.render import fonts

SOIL = (122, 84, 52)
SOIL_DARK = (74, 50, 32)
GRASS = (132, 201, 79)
OUTLINE = (16, 20, 32)
RETICLE = (255, 77, 77)


def _layer(text: str, size: int, color: tuple[int, int, int]) -> pygame.Surface:
    return fonts.face("logo", size).render(text, True, color)


def build_logo(text: str = "py-worms", size: int = 96, seed: int = 7) -> pygame.Surface:
    """Letters as a piece of island: soil with specks, a grass top and a crater bitten out."""
    soil = _layer(text, size, SOIL)
    grass = _layer(text, size, GRASS)
    dark = _layer(text, size, OUTLINE)
    width, height = soil.get_size()
    pad = 8
    # The crater sits in the top of the "o" (or the middle when the text has none).
    index = text.find("o")
    prefix = fonts.face("logo", size).size(text[:index] if index >= 0 else text[: len(text) // 2])[
        0
    ]
    letter = fonts.face("logo", size).size(text[index] if index >= 0 else "m")[0]
    crater = (prefix + letter // 2 + 6, height // 3 - 2)
    radius = max(6, size // 7)
    rng = random.Random(seed)
    for _ in range(width * height // 90):  # soil specks, only on the letters
        x, y = rng.randrange(width), rng.randrange(height)
        if soil.get_at((x, y))[3] > 200:
            shade = SOIL_DARK if rng.random() < 0.7 else (150, 108, 70)
            pygame.draw.circle(soil, shade, (x, y), rng.choice((1, 1, 2)))
    for layer in (soil, grass, dark):
        pygame.draw.circle(layer, (0, 0, 0, 0), crater, radius)
    logo = pygame.Surface((width + pad * 2, height + pad * 2), pygame.SRCALPHA)
    for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 4), (-2, -2), (2, -2), (-2, 3), (2, 3)):
        logo.blit(dark, (pad + dx, pad + dy - 6))
    for dx, dy in ((-3, 0), (3, 0), (0, 4), (-2, 3), (2, 3)):
        logo.blit(dark, (pad + dx, pad + dy))
    logo.blit(grass, (pad, pad - 6))  # shows as a grass band above the soil
    logo.blit(soil, (pad, pad))
    for angle in range(200, 340, 28):  # charred rim of the crater
        a = math.radians(angle)
        x = pad + crater[0] + math.cos(a) * (radius + 2)
        y = pad + crater[1] + math.sin(a) * (radius + 2)
        if logo.get_at((int(x), int(y)))[3] > 200:
            pygame.draw.circle(logo, (40, 30, 24), (int(x), int(y)), 2)
    return logo


def draw_reticle(canvas: pygame.Surface, center: tuple[float, float], radius: int = 12) -> None:
    """The red aiming cross from the match, used as the menu cursor."""
    cx, cy = round(center[0]), round(center[1])
    for color, width in ((OUTLINE, 5), (RETICLE, 3)):
        pygame.draw.circle(canvas, color, (cx, cy), radius, width)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            inner = (cx + dx * (radius - 5), cy + dy * (radius - 5))
            outer = (cx + dx * (radius + 6), cy + dy * (radius + 6))
            pygame.draw.line(canvas, color, inner, outer, width)
    pygame.draw.circle(canvas, RETICLE, (cx, cy), 2)


def side_shade(
    size: tuple[int, int], solid: int, fade: int, color: tuple[int, int, int] = (14, 19, 33)
) -> pygame.Surface:
    """Dark panel on the left that fades out, so the live battle stays visible on the right."""
    _, height = size
    shade = pygame.Surface((solid + fade, height), pygame.SRCALPHA)
    for x in range(solid + fade):
        t = 0.0 if x < solid else (x - solid) / fade
        alpha = round(232 * (1 - t) ** 1.6)
        pygame.draw.line(shade, (*color, alpha), (x, 0), (x, height))
    return shade
