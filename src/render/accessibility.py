"""Accessibility helpers (Phase 10.9): colour-blind team palettes and team patterns."""

from typing import Any

PALETTES: dict[str, list[tuple[int, int, int]]] = {
    "standard": [(244, 63, 94), (56, 189, 248), (250, 204, 21), (74, 222, 128)],
    # Okabe-Ito colours, distinguishable with red/green colour blindness
    "farbenblind-a": [(230, 159, 0), (0, 114, 178), (240, 228, 66), (204, 121, 167)],
    # for blue/yellow colour blindness: red, teal, white, pink
    "farbenblind-b": [(213, 94, 0), (0, 158, 115), (235, 235, 235), (204, 121, 167)],
}
PATTERNS = ("", "streifen", "punkte", "kreuz")


def team_color(palette: str, index: int, original: tuple[int, int, int]) -> tuple[int, int, int]:
    if palette == "standard" or palette not in PALETTES:
        return original
    colors = PALETTES[palette]
    return colors[index % len(colors)]


def draw_pattern(canvas: Any, rect: Any, index: int, color: tuple[int, int, int]) -> None:
    """A small per-team mark under name and health (team 1 plain, then stripes, dots, cross)."""
    import pygame

    pattern = PATTERNS[index % len(PATTERNS)]
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    if pattern == "streifen":
        for i in range(0, w, 6):
            pygame.draw.line(canvas, color, (x + i, y + h), (x + i + 4, y), 2)
    elif pattern == "punkte":
        for i in range(3, w, 7):
            pygame.draw.circle(canvas, color, (x + i, y + h // 2), 2)
    elif pattern == "kreuz":
        pygame.draw.line(canvas, color, (x, y), (x + w, y + h), 2)
        pygame.draw.line(canvas, color, (x, y + h), (x + w, y), 2)
    else:
        pygame.draw.line(canvas, color, (x, y + h // 2), (x + w, y + h // 2), 2)
