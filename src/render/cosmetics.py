"""Procedural hats, gravestones and flags for team personalisation (plan 5.2)."""

from collections.abc import Callable

import pygame

Point = tuple[float, float]
At = Callable[[float, float], Point]
DARK = (30, 32, 40)


def draw_hat(canvas: pygame.Surface, kind: str, at: At, team_color: tuple[int, int, int]) -> None:
    """`at(dx, dy)` maps head-local coordinates (x forward, y down, head centre 0,0) to screen."""
    if not kind:
        return
    if kind == "zylinder":
        pygame.draw.polygon(canvas, DARK, [at(-4, -4), at(4, -4), at(4, -13), at(-4, -13)])
        pygame.draw.line(canvas, DARK, at(-6, -4), at(6, -4), 2)
        pygame.draw.line(canvas, team_color, at(-4, -6), at(4, -6), 2)
    elif kind == "krone":
        points = [
            at(-5, -4),
            at(-5, -10),
            at(-2.5, -7),
            at(0, -11),
            at(2.5, -7),
            at(5, -10),
            at(5, -4),
        ]
        pygame.draw.polygon(canvas, (250, 204, 21), points)
        pygame.draw.circle(canvas, (220, 40, 40), at(0, -6), 1)
    elif kind == "muetze":
        pygame.draw.polygon(canvas, team_color, [at(-5, -3), at(5, -3), at(2, -10), at(-2, -10)])
        pygame.draw.circle(canvas, (240, 240, 240), at(0, -11), 2)
        pygame.draw.line(canvas, (240, 240, 240), at(-5, -3), at(5, -3), 2)
    elif kind == "helm":
        pygame.draw.polygon(
            canvas, (140, 146, 158), [at(-6, -2), at(-5, -8), at(0, -10), at(5, -8), at(6, -2)]
        )
        pygame.draw.line(canvas, (90, 96, 108), at(-6, -2), at(6, -2), 2)
    elif kind == "party":
        pygame.draw.polygon(canvas, team_color, [at(-4, -3), at(4, -3), at(1, -14)])
        pygame.draw.circle(canvas, (250, 204, 21), at(1, -14), 1.5)
    elif kind == "cowboy":
        pygame.draw.line(canvas, (120, 80, 40), at(-8, -4), at(8, -4), 2)
        pygame.draw.polygon(canvas, (140, 96, 50), [at(-4, -4), at(4, -4), at(3, -9), at(-3, -9)])
    elif kind == "pirat":
        pygame.draw.polygon(canvas, DARK, [at(-7, -3), at(7, -3), at(4, -9), at(-4, -9)])
        pygame.draw.circle(canvas, (240, 240, 240), at(0, -6), 1.3)
    elif kind == "wikinger":  # campaign rewards (Phase 9.4)
        pygame.draw.polygon(canvas, (150, 150, 160), [at(-6, -2), at(-4, -9), at(4, -9), at(6, -2)])
        pygame.draw.line(canvas, (240, 230, 200), at(-6, -6), at(-9, -12), 2)
        pygame.draw.line(canvas, (240, 230, 200), at(6, -6), at(9, -12), 2)
    elif kind == "zauberer":
        pygame.draw.polygon(canvas, (70, 60, 160), [at(-6, -3), at(6, -3), at(1, -17)])
        pygame.draw.circle(canvas, (250, 230, 90), at(0, -9), 1.5)
    elif kind == "astronaut":
        pygame.draw.circle(canvas, (210, 230, 250), at(0, -1), 9, 2)
        pygame.draw.line(canvas, (240, 240, 240), at(0, -10), at(0, -14), 1)
    elif kind == "feuerwehr":
        pygame.draw.polygon(canvas, (210, 40, 40), [at(-7, -3), at(7, -3), at(4, -10), at(-4, -10)])
        pygame.draw.circle(canvas, (250, 204, 21), at(0, -7), 2)


def draw_gravestone(
    canvas: pygame.Surface, style: str, pos: Point, color: tuple[int, int, int]
) -> None:
    x, y = pos
    stone = (150, 150, 160)
    if style == "kreuz":
        pygame.draw.line(canvas, stone, (x, y - 8), (x, y + 8), 3)
        pygame.draw.line(canvas, stone, (x - 5, y - 3), (x + 5, y - 3), 3)
    elif style == "obelisk":
        pygame.draw.polygon(
            canvas,
            stone,
            [(x - 4, y + 8), (x + 4, y + 8), (x + 2, y - 10), (x, y - 13), (x - 2, y - 10)],
        )
    elif style == "herz":
        pygame.draw.circle(canvas, (220, 70, 90), (x - 3, y - 2), 4)
        pygame.draw.circle(canvas, (220, 70, 90), (x + 3, y - 2), 4)
        pygame.draw.polygon(canvas, (220, 70, 90), [(x - 7, y - 1), (x + 7, y - 1), (x, y + 8)])
    elif style == "pilz":
        pygame.draw.rect(canvas, (230, 220, 200), (x - 2, y - 2, 4, 10))
        pygame.draw.ellipse(canvas, (200, 50, 50), (x - 7, y - 8, 14, 8))
    elif style == "rakete":
        pygame.draw.rect(canvas, stone, (x - 3, y - 8, 6, 14), 0, 2)
        pygame.draw.polygon(canvas, (220, 60, 50), [(x - 3, y - 8), (x + 3, y - 8), (x, y - 13)])
        pygame.draw.polygon(canvas, (220, 60, 50), [(x - 3, y + 6), (x - 6, y + 8), (x - 3, y + 2)])
        pygame.draw.polygon(canvas, (220, 60, 50), [(x + 3, y + 6), (x + 6, y + 8), (x + 3, y + 2)])
    elif style == "blume":
        pygame.draw.line(canvas, (60, 150, 60), (x, y + 8), (x, y - 3), 2)
        for dx, dy in ((-3, -5), (3, -5), (0, -8), (0, -2)):
            pygame.draw.circle(canvas, color, (x + dx, y + dy), 2.5)
        pygame.draw.circle(canvas, (250, 204, 21), (x, y - 5), 2)
    elif style == "urne":
        pygame.draw.ellipse(canvas, (120, 100, 140), (x - 5, y - 6, 10, 12))
        pygame.draw.rect(canvas, (90, 70, 110), (x - 3, y - 9, 6, 3))
    elif style == "schneemann":
        pygame.draw.circle(canvas, (240, 245, 250), (x, y + 4), 5)
        pygame.draw.circle(canvas, (240, 245, 250), (x, y - 4), 4)
        pygame.draw.line(canvas, (240, 140, 40), (x, y - 4), (x + 4, y - 3), 2)
    elif style == "eiskristall":
        for dx, dy in ((0, 9), (8, 4), (8, -4)):
            pygame.draw.line(canvas, (170, 220, 255), (x - dx, y - dy), (x + dx, y + dy), 2)
    elif style == "ufo":
        pygame.draw.ellipse(canvas, (150, 160, 180), (x - 8, y - 2, 16, 6))
        pygame.draw.ellipse(canvas, (150, 230, 150), (x - 4, y - 7, 8, 7))
    elif style == "vulkan":
        pygame.draw.polygon(
            canvas, (90, 60, 50), [(x - 8, y + 8), (x + 8, y + 8), (x + 2, y - 6), (x - 2, y - 6)]
        )
        pygame.draw.circle(canvas, (255, 120, 40), (x, y - 8), 3)
    else:  # "stein"
        pygame.draw.rect(canvas, stone, (x - 5, y - 6, 10, 14), border_radius=4)
        pygame.draw.line(canvas, (90, 90, 100), (x, y - 3), (x, y + 4), 2)
        pygame.draw.line(canvas, (90, 90, 100), (x - 3, y - 1), (x + 3, y - 1), 2)
    pygame.draw.circle(canvas, color, (x, y + 9), 2)  # team marker


def draw_flag(
    canvas: pygame.Surface, style: str, rect: pygame.Rect, color: tuple[int, int, int]
) -> None:
    light = tuple(min(255, c + 90) for c in color)
    pygame.draw.rect(canvas, color, rect)
    if style == "streifen":
        for i in range(1, 3):
            y = rect.top + rect.height * i // 3
            pygame.draw.line(canvas, light, (rect.left, y), (rect.right - 1, y), 2)
    elif style == "kreuz":
        pygame.draw.line(
            canvas, light, (rect.centerx, rect.top), (rect.centerx, rect.bottom - 1), 2
        )
        pygame.draw.line(
            canvas, light, (rect.left, rect.centery), (rect.right - 1, rect.centery), 2
        )
    elif style == "stern":
        pygame.draw.circle(canvas, light, rect.center, max(2, rect.height // 3))
    elif style == "punkte":
        for dx in (0.25, 0.75):
            for dy in (0.3, 0.7):
                center = (rect.left + rect.width * dx, rect.top + rect.height * dy)
                pygame.draw.circle(canvas, light, center, 1.5)
    elif style == "diagonal":
        pygame.draw.line(canvas, light, rect.topleft, (rect.right - 1, rect.bottom - 1), 2)
    pygame.draw.rect(canvas, DARK, rect, 1)
