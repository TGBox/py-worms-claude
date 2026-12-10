"""Draws Phase 7 actors: walkers, fliers, the mole, bees and the crazy area effects."""

import math

import pygame

from src.core.actors import Actor
from src.render.camera import Camera

WOOL = (240, 240, 235)
DARK = (40, 40, 45)


def _sheep(canvas: pygame.Surface, x: float, y: float, facing: int, t: float) -> None:
    leg = 2 if int(t * 10) % 2 else 0
    for dx in (-3, 3):
        pygame.draw.line(canvas, DARK, (x + dx, y + 3), (x + dx + leg - 1, y + 7), 2)
    for dx, dy in ((-3, 0), (2, -1), (0, -3), (-1, 2)):
        pygame.draw.circle(canvas, WOOL, (x + dx, y + dy), 4)
    pygame.draw.circle(canvas, DARK, (x + 6 * facing, y - 2), 3)


def draw_actor(canvas: pygame.Surface, camera: Camera, actor: Actor, t: float) -> None:
    x, y = camera.to_screen(actor.x, actor.y)
    kind = actor.kind
    key = actor.weapon_key
    if kind == "walker":
        if key == "cake":
            pygame.draw.rect(canvas, (150, 90, 50), (x - 7, y - 4, 14, 10))
            pygame.draw.rect(canvas, (250, 230, 240), (x - 7, y - 6, 14, 3))
            pygame.draw.line(canvas, (240, 240, 120), (x, y - 6), (x, y - 11), 2)
            if int(t * 8) % 2:
                pygame.draw.circle(canvas, (255, 170, 40), (x, y - 12), 2)
        elif key == "bunny":
            pygame.draw.circle(canvas, WOOL, (x, y), 5)
            for dx in (-2, 2):
                pygame.draw.line(canvas, WOOL, (x + dx, y - 4), (x + dx + actor.facing, y - 11), 2)
            pygame.draw.circle(canvas, (230, 120, 140), (x + 4 * actor.facing, y - 1), 1)
        else:
            _sheep(canvas, x, y, actor.facing, t)
    elif kind == "flier":
        _sheep(canvas, x, y, 1 if actor.vx >= 0 else -1, t)
        if actor.fuel > 0:
            angle = math.atan2(actor.vy, actor.vx)
            tail = (x - math.cos(angle) * 9, y - math.sin(angle) * 9)
            pygame.draw.circle(canvas, (255, 160, 40), tail, 3 + int(t * 30) % 2)
    elif kind == "kamikaze":
        pygame.draw.circle(canvas, (255, 168, 176), (x, y), 7)
        pygame.draw.line(canvas, (220, 40, 40), (x - 7, y - 3), (x + 7, y - 3), 2)
    elif kind == "mole":
        pygame.draw.ellipse(canvas, (110, 80, 60), (x - 6, y - 4, 12, 8))
        pygame.draw.circle(canvas, (240, 150, 160), (x + 6 * actor.facing, y), 2)
    elif kind == "bee":
        pygame.draw.circle(canvas, (250, 210, 40), (x, y), 2)
        pygame.draw.line(canvas, DARK, (x - 1, y - 2), (x - 1, y + 2), 1)
        wing = 2 if int(t * 40 + actor.data.get("phase", 0)) % 2 else 1
        pygame.draw.circle(canvas, (220, 230, 255), (x, y - 3), wing)
    elif kind == "blackhole":
        reach = actor.data.get("reach", 160)
        for i in range(3):
            r = (reach * (1 - ((t * 0.8 + i / 3) % 1.0))) * 0.6
            if r > 4:
                pygame.draw.circle(canvas, (90, 50, 140), (x, y), int(r), 1)
        pygame.draw.circle(canvas, (10, 5, 20), (x, y), 9)
        pygame.draw.circle(canvas, (150, 90, 220), (x, y), 9, 1)
    elif kind == "disco":
        pygame.draw.circle(canvas, (200, 205, 215), (x, y), 7)
        colors = ((255, 80, 80), (80, 255, 120), (90, 140, 255), (255, 230, 60))
        for i, color in enumerate(colors):
            angle = t * 2.5 + i * math.pi / 2
            end = (x + math.cos(angle) * 60, y - abs(math.sin(angle)) * 60)
            pygame.draw.line(canvas, color, (x, y), end, 1)
    elif kind == "gas":
        surface = pygame.Surface((int(actor.radius * 2), int(actor.radius * 2)), pygame.SRCALPHA)
        r = int(actor.radius)
        pygame.draw.circle(surface, (120, 200, 80, 90), (r, r), r)
        canvas.blit(surface, (x - r, y - r))
    elif kind == "magnet":
        pygame.draw.arc(canvas, (220, 50, 50), (x - 7, y - 7, 14, 14), math.pi, 2 * math.pi, 4)
        for dx in (-6, 5):
            pygame.draw.rect(canvas, (200, 200, 210), (x + dx, y - 9, 2, 4))
    elif kind == "piano":
        pygame.draw.rect(canvas, (25, 20, 20), (x - 12, y - 9, 24, 16))
        for i in range(5):
            pygame.draw.rect(canvas, (240, 240, 240), (x - 11 + i * 5, y + 2, 4, 5))
    elif kind == "balloon":
        pygame.draw.line(canvas, (200, 200, 200), (x, y + 8), (x, y + 18), 1)
        pygame.draw.ellipse(canvas, (230, 60, 70), (x - 7, y - 10, 14, 18))
        pygame.draw.circle(canvas, DARK, (x, y + 20), 4)
    # "gravity" has no body: the world itself shows it
