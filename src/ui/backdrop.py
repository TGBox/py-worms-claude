"""Background of the menus: a dark, blurred snapshot of the main menu's AI battle (C.3.6).

The main menu hands its last picture over when another screen opens (`capture`). Without one
(start straight into a sub menu, tests) a calm gradient is used instead.
"""

import pygame

from src.ui.theme import PANEL

BLUR = 10  # downscale factor: larger = softer
DARKEN = 120  # 0..255

_snapshot: pygame.Surface | None = None
_gradient: pygame.Surface | None = None


def capture(surface: pygame.Surface) -> None:
    global _snapshot
    width, height = surface.get_size()
    middle = (max(1, width // 4), max(1, height // 4))
    small = pygame.transform.smoothscale(surface, middle)
    small = pygame.transform.smoothscale(small, (max(1, width // BLUR), max(1, height // BLUR)))
    soft = pygame.transform.smoothscale(small, middle)  # two steps up: soft, not blocky
    soft = pygame.transform.smoothscale(soft, (width, height))
    shade = pygame.Surface((width, height), pygame.SRCALPHA)
    shade.fill((6, 8, 14, DARKEN))
    soft.blit(shade, (0, 0))
    _snapshot = soft


def clear() -> None:
    global _snapshot
    _snapshot = None


def available() -> bool:
    return _snapshot is not None


def _fallback(size: tuple[int, int]) -> pygame.Surface:
    global _gradient
    if _gradient is None or _gradient.get_size() != size:
        width, height = size
        _gradient = pygame.Surface(size)
        top, bottom = (24, 30, 50), PANEL
        for y in range(height):
            t = y / max(1, height - 1)
            color = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
            pygame.draw.line(_gradient, color, (0, y), (width, y))
    return _gradient


def draw(canvas: pygame.Surface) -> None:
    if _snapshot is not None and _snapshot.get_size() == canvas.get_size():
        canvas.blit(_snapshot, (0, 0))
    else:
        canvas.blit(_fallback(canvas.get_size()), (0, 0))
