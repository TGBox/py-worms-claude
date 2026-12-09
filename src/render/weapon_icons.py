"""Procedurally drawn weapon icons, held by worms and shown in the HUD."""

import math

import pygame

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
    else:
        pygame.draw.circle(canvas, (150, 150, 160), at(5, 0), max(2, round(3 * scale)))


def draw_icon(canvas: pygame.Surface, key: str, center: tuple[float, float], size: float) -> None:
    """HUD variant: the weapon horizontally, scaled to roughly `size` pixels."""
    draw_weapon(canvas, key, (center[0] - size * 0.25, center[1]), 0.0, size / 16)
