"""Purely cosmetic visual effects driven by world events."""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from src.core.constants import GRAVITY
from src.core.events import (
    ChainReaction,
    ChunkLanded,
    ChunkLoosened,
    Confetti,
    CrateCollected,
    Damage,
    Event,
    Explosion,
    FrogSkipped,
    Lightning,
    MeleeHit,
    MineDud,
    MineTriggered,
    PartyRuleStarted,
    Splash,
    SuddenDeathStarted,
    Teleported,
    Tracer,
    WormDied,
    WormDrowned,
    WormSelected,
)
from src.core.terrain import Terrain
from src.render import fonts
from src.render.camera import Camera
from src.render.cosmetics import draw_gravestone
from src.settings import COLOR_SOIL, COLOR_TEXT


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    size: float
    gravity: float = 1.0
    solid: bool = False  # stops on terrain (clods of earth)
    ring: bool = False  # drawn as a ring (air bubbles)


@dataclass
class TimedEffect:
    kind: str  # flash | tracer | number
    x: float
    y: float
    life: float
    max_life: float
    radius: float = 0.0
    x2: float = 0.0
    y2: float = 0.0
    value: int = 0
    text: str = ""
    color: tuple[int, int, int] = COLOR_TEXT


@dataclass
class Gravestone:
    x: float
    y: float
    style: str = "stein"
    color: tuple[int, int, int] = (150, 150, 160)
    drop: float = 0.0  # px above its place; it falls down with a plop after the death puff


SINK_TIME = 2.0  # s a drowning worm struggles and sinks
BUBBLE_RATE = 14.0  # bubbles per second while sinking
GRAVESTONE_DROP = 26.0  # px the gravestone falls after the death puff
GRAVESTONE_SPEED = 260.0  # px/s
DUST = (176, 150, 112)

SHAKE_MAX = 6.0  # px
SHAKE_PER_DAMAGE = 0.12
HIT_STOP = 0.05  # s, from HIT_STOP_DAMAGE damage on
HIT_STOP_DAMAGE = 30


@dataclass
class Wave:
    x: float
    age: float
    strength: float


class Effects:
    """Cosmetic effects. `level` (0..1) scales shake, hit stop and debris; 0 switches them off.

    Nothing here feeds back into the simulation (hit stop only delays the next simulation step).
    """

    def __init__(self, seed: int = 0, level: float = 1.0) -> None:
        self.rng = random.Random(seed)
        self.level = level
        self.particles: list[Particle] = []
        self.timed: list[TimedEffect] = []
        self.gravestones: list[Gravestone] = []
        self.banner: tuple[str, float] | None = None  # big announcement and its remaining time
        # Callback: worm -> (gravestone style, team colour); set by the match scene.
        self.gravestone_style: Callable[[Any], tuple[str, tuple[int, int, int]]] | None = None
        self.shake = 0.0
        self.hit_stop = 0.0
        self.waves: list[Wave] = []

    def shake_offset(self) -> tuple[float, float]:
        if self.shake < 0.2:
            return (0.0, 0.0)
        return (
            self.rng.uniform(-self.shake, self.shake),
            self.rng.uniform(-self.shake, self.shake),
        )

    def wave_height(self, x: float) -> float:
        """Vertical offset of the water surface at world x from recent splashes."""
        height = 0.0
        for wave in self.waves:
            spread = 30 + 260 * wave.age
            distance = x - wave.x
            if abs(distance) > spread:
                continue
            fade = math.exp(-2.2 * wave.age) * (1 - abs(distance) / spread)
            height += wave.strength * fade * math.sin(distance * 0.09 - wave.age * 9)
        return height

    def _rubble(self, event: "ChunkLoosened | ChunkLanded") -> None:
        """Crumbs when a chunk breaks off, a dust cloud and a rumble when it lands (phase 13)."""
        chunk = event.chunk
        rng = self.rng
        landed = isinstance(event, ChunkLanded)
        left = event.x if isinstance(event, ChunkLanded) else chunk.x
        bottom = (event.y if isinstance(event, ChunkLanded) else chunk.y) + chunk.height
        count = int(min(40, 6 + chunk.pixels / 120) * self.level)
        for _ in range(count):
            x = left + rng.uniform(0, chunk.width)
            if landed:  # dust rolls out sideways along the ground
                particle = Particle(
                    x,
                    bottom - 2,
                    rng.uniform(-90, 90),
                    rng.uniform(-60, -10),
                    1.2,
                    1.2,
                    (150, 130, 110),
                    rng.uniform(2, 5),
                    0.1,
                )
            else:
                particle = Particle(
                    x,
                    bottom,
                    rng.uniform(-30, 30),
                    rng.uniform(0, 60),
                    1.0,
                    1.0,
                    (110, 80, 50),
                    rng.uniform(1.5, 3),
                    1.0,
                    True,
                )
            self.particles.append(particle)
        if landed:
            self.shake = min(SHAKE_MAX * self.level, self.shake + chunk.pixels / 400)

    def spawn(self, event: Event) -> None:
        rng = self.rng
        if isinstance(event, Confetti):
            colors = ((255, 80, 80), (80, 220, 120), (90, 140, 255), (255, 220, 60), (230, 90, 230))
            for i in range(int(60 * max(0.3, self.level))):
                self.particles.append(
                    Particle(
                        event.x,
                        event.y,
                        rng.uniform(-220, 220),
                        rng.uniform(-320, -60),
                        2.0,
                        2.0,
                        colors[i % len(colors)],
                        rng.uniform(1.5, 3),
                        0.25,
                    )
                )
        elif isinstance(event, FrogSkipped):
            self._text(event.worm.x, event.worm.y - 30, "Quak! Zug verpasst", (120, 220, 90), 2.0)
        elif isinstance(event, ChunkLoosened | ChunkLanded) and self.level > 0:
            self._rubble(event)
        if isinstance(event, Explosion) and self.level > 0:
            self.shake = min(SHAKE_MAX * self.level, self.shake + event.damage * SHAKE_PER_DAMAGE)
            if event.radius >= 12:
                self.timed.append(
                    TimedEffect("glow", event.x, event.y, 0.9, 0.9, radius=event.radius)
                )
            for _ in range(int(event.radius / 6 * self.level)):  # chunky clods of earth
                angle = rng.uniform(math.pi * 1.1, math.pi * 1.9)
                speed = rng.uniform(120, 300)
                self.particles.append(
                    Particle(
                        event.x,
                        event.y,
                        math.cos(angle) * speed,
                        math.sin(angle) * speed,
                        life := rng.uniform(0.8, 1.4),
                        life,
                        rng.choice((COLOR_SOIL, (100, 66, 38))),
                        rng.uniform(3.0, 5.0),
                        solid=True,
                    )
                )
        if isinstance(event, Damage) and event.amount >= HIT_STOP_DAMAGE and self.level >= 1.0:
            self.hit_stop = HIT_STOP
        if isinstance(event, (Splash, WormDrowned)):
            self.waves.append(Wave(event.x, 0.0, 4.0 if isinstance(event, WormDrowned) else 2.5))
        if isinstance(event, Explosion):
            r = event.radius
            self.timed.append(TimedEffect("flash", event.x, event.y, 0.35, 0.35, radius=r))
            for _ in range(int(r * 1.2)):
                angle = rng.uniform(0, math.tau)
                speed = rng.uniform(60, 260) * (r / 40)
                color = rng.choice((COLOR_SOIL, (90, 60, 35), (150, 105, 60)))
                self.particles.append(
                    Particle(
                        event.x,
                        event.y,
                        math.cos(angle) * speed,
                        math.sin(angle) * speed - 80,
                        life := rng.uniform(0.5, 1.2),
                        life,
                        color,
                        rng.uniform(1.5, 3.5),
                    )
                )
            for _ in range(int(r / 3)):
                self.particles.append(
                    Particle(
                        event.x + rng.uniform(-r / 2, r / 2),
                        event.y + rng.uniform(-r / 2, r / 2),
                        rng.uniform(-20, 20),
                        rng.uniform(-60, -20),
                        life := rng.uniform(0.8, 1.6),
                        life,
                        (rng.randint(60, 90),) * 3,
                        rng.uniform(5, 10),
                        gravity=-0.05,
                    )
                )
        elif isinstance(event, Damage):
            self.timed.append(TimedEffect("number", event.x, event.y, 1.4, 1.4, value=event.amount))
        elif isinstance(event, Tracer):
            self.timed.append(
                TimedEffect("tracer", event.x, event.y, 0.25, 0.25, x2=event.x2, y2=event.y2)
            )
        elif isinstance(event, (Splash, WormDrowned)):
            if isinstance(event, WormDrowned):
                self.timed.append(TimedEffect("sink", event.x, event.y, SINK_TIME, SINK_TIME))
            for _ in range(24):
                self.particles.append(
                    Particle(
                        event.x,
                        event.y,
                        rng.uniform(-70, 70),
                        rng.uniform(-260, -90),
                        life := rng.uniform(0.4, 0.9),
                        life,
                        (120, 170, 230),
                        rng.uniform(1.5, 3),
                    )
                )
        elif isinstance(event, WormDied):
            style, color = (
                self.gravestone_style(event.worm)
                if self.gravestone_style
                else ("stein", (150, 150, 160))
            )
            self.gravestones.append(Gravestone(event.x, event.y, style, color, GRAVESTONE_DROP))
            self._puff(event.x, event.y)
        elif isinstance(event, Lightning):
            self.timed.append(TimedEffect("lightning", event.x, event.y, 0.45, 0.45))
            self.shake = min(SHAKE_MAX, self.shake + 4 * self.level)
        elif isinstance(event, SuddenDeathStarted):
            self.banner = ("Sudden Death!", 3.0)
        elif isinstance(event, PartyRuleStarted):
            self.banner = (f"Party-Regel: {event.label}", 3.0)
        elif isinstance(event, WormSelected):
            self._text(event.worm.x, event.worm.y - 40, event.worm.name, (250, 204, 21), 1.0)
        elif isinstance(event, ChainReaction):
            self.banner = (f"{event.count}er-Kette!", 2.0)
        elif isinstance(event, CrateCollected):
            self._text(event.x, event.y - 24, event.label, (250, 204, 21), 2.0)
        elif isinstance(event, MineDud):
            self._text(event.x, event.y - 18, "Blindgänger", (180, 180, 190), 1.6)
        elif isinstance(event, MineTriggered):
            self._text(event.x, event.y - 16, "!", (255, 90, 90), 0.8)
        elif isinstance(event, MeleeHit):
            self._text(
                event.x, event.y - 10, "POW!" if event.hits else "Wusch", (255, 170, 60), 0.7
            )
        elif isinstance(event, Teleported):
            for x, y in ((event.x, event.y), (event.x2, event.y2)):
                for _ in range(18):
                    angle = rng.uniform(0, math.tau)
                    speed = rng.uniform(30, 120)
                    self.particles.append(
                        Particle(
                            x,
                            y,
                            math.cos(angle) * speed,
                            math.sin(angle) * speed,
                            life := rng.uniform(0.4, 0.8),
                            life,
                            (190, 140, 255),
                            rng.uniform(1.5, 3),
                            gravity=0.0,
                        )
                    )

    def _text(
        self, x: float, y: float, text: str, color: tuple[int, int, int], life: float
    ) -> None:
        self.timed.append(TimedEffect("text", x, y, life, life, text=text, color=color))

    def _puff(self, x: float, y: float) -> None:
        """A worm vanishes in a puff of smoke before its gravestone drops in."""
        self.timed.append(TimedEffect("puff", x, y, 0.4, 0.4, radius=16))
        for _ in range(int(14 * max(0.4, self.level))):
            angle = self.rng.uniform(0, math.tau)
            speed = self.rng.uniform(30, 90)
            self.particles.append(
                Particle(
                    x,
                    y,
                    math.cos(angle) * speed,
                    math.sin(angle) * speed - 20,
                    life := self.rng.uniform(0.4, 0.8),
                    life,
                    (self.rng.randint(200, 235),) * 3,
                    self.rng.uniform(3, 5),
                    gravity=-0.05,
                )
            )

    def dust(self, x: float, y: float, amount: int = 2) -> None:
        """Small puffs of dust (crawling worms, hard landings)."""
        if self.level <= 0:
            return
        for _ in range(amount):
            self.particles.append(
                Particle(
                    x + self.rng.uniform(-3, 3),
                    y,
                    self.rng.uniform(-30, 30),
                    self.rng.uniform(-30, -8),
                    life := self.rng.uniform(0.25, 0.5),
                    life,
                    DUST,
                    self.rng.uniform(1.2, 2.4),
                    gravity=0.2,
                )
            )

    def smoke_trail(self, x: float, y: float) -> None:
        if self.rng.random() < 0.6:
            self.particles.append(
                Particle(x, y, 0, -10, 0.6, 0.6, (200, 200, 200), self.rng.uniform(2, 4), -0.02)
            )

    def update(self, dt: float, terrain: Terrain, water_level: float) -> None:
        self.shake *= math.exp(-10 * dt)
        for wave in self.waves:
            wave.age += dt
        self.waves = [w for w in self.waves if w.age < 2.0]
        for p in self.particles:
            p.vy += GRAVITY * p.gravity * dt
            nx, ny = p.x + p.vx * dt, p.y + p.vy * dt
            if p.solid and terrain.is_solid(nx, ny):
                p.vx *= 0.3
                p.vy = -p.vy * 0.2
            else:
                p.x, p.y = nx, ny
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0]
        for effect in self.timed:
            effect.life -= dt
            if effect.kind == "sink" and self.rng.random() < BUBBLE_RATE * dt:
                depth = (1 - effect.life / effect.max_life) * 40
                self.particles.append(
                    Particle(
                        effect.x + self.rng.uniform(-5, 5),
                        effect.y + depth - 4,
                        self.rng.uniform(-8, 8),
                        self.rng.uniform(-60, -35),
                        life := self.rng.uniform(0.4, 0.7),
                        life,
                        (200, 230, 255),
                        self.rng.uniform(1.5, 2.8),
                        gravity=0.0,
                        ring=True,
                    )
                )
            if effect.kind in ("number", "text"):
                effect.y -= 25 * dt
        if self.banner is not None:
            text, life = self.banner
            self.banner = (text, life - dt) if life > dt else None
        self.timed = [e for e in self.timed if e.life > 0]
        for stone in self.gravestones:  # let gravestones drop when the ground is blown away
            if stone.drop > 0:
                stone.drop = max(0.0, stone.drop - GRAVESTONE_SPEED * dt)
            elif not terrain.is_solid(stone.x, stone.y + 8) and stone.y < water_level + 20:
                stone.y += 120 * dt

    def draw(self, canvas: pygame.Surface, camera: Camera) -> None:
        for stone in self.gravestones:
            if stone.drop >= GRAVESTONE_DROP:
                continue  # still hidden behind the death puff
            position = camera.to_screen(stone.x, stone.y - stone.drop)
            draw_gravestone(canvas, stone.style, position, stone.color)
        for effect in self.timed:
            t = effect.life / effect.max_life
            sx, sy = camera.to_screen(effect.x, effect.y)
            if effect.kind == "lightning":  # zig-zag bolt from the top of the screen
                points = []
                bolt = random.Random(int(effect.x * 7))
                steps = 9
                for i in range(steps + 1):
                    y = sy * i / steps
                    points.append((sx + (bolt.uniform(-18, 18) if 0 < i < steps else 0), y))
                width = max(1, int(4 * t))
                pygame.draw.lines(canvas, (255, 255, 200), False, points, width)
                continue
            if effect.kind == "glow":  # cooling crater rim
                radius = int(effect.radius)
                glow = pygame.Surface((radius * 2 + 6, radius * 2 + 6), pygame.SRCALPHA)
                pygame.draw.circle(
                    glow, (255, 120, 40, int(160 * t)), (radius + 3, radius + 3), radius + 1, 3
                )
                canvas.blit(glow, (sx - radius - 3, sy - radius - 3))
            elif effect.kind == "flash":
                radius = int(effect.radius * (1.25 - 0.5 * t))
                glow = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
                pygame.draw.circle(glow, (255, 200, 80, int(200 * t)), (radius, radius), radius)
                pygame.draw.circle(
                    glow, (255, 255, 220, int(255 * t)), (radius, radius), max(1, radius // 2)
                )
                canvas.blit(glow, (sx - radius, sy - radius))
            elif effect.kind == "tracer":
                end = camera.to_screen(effect.x2, effect.y2)
                color = (255, int(200 + 55 * t), 120)
                pygame.draw.line(canvas, color, (sx, sy), end, max(1, int(3 * t)))
            elif effect.kind == "sink":  # a drowning worm struggles, sinks and fades out
                sink = pygame.Surface((28, 34), pygame.SRCALPHA)
                alpha = int(220 * t)
                struggle = t * t  # thrashes at first, then gives up
                bob = math.sin(effect.life * 11) * 3 * struggle
                for i, (ox, oy, r) in enumerate(((14, 25, 4), (14, 19, 5), (14, 12, 6))):
                    wobble = math.sin(effect.life * (8 + 10 * struggle) + i * 1.3) * (
                        2 + 3 * struggle
                    )
                    pygame.draw.circle(sink, (255, 168, 176, alpha), (ox + wobble, oy + bob), r)
                head = (
                    14 + math.sin(effect.life * (8 + 10 * struggle) + 2.6) * (2 + 3 * struggle),
                    12 + bob,
                )
                for dx in (-2, 2):  # wide, frightened eyes
                    pygame.draw.circle(sink, (255, 255, 255, alpha), (head[0] + dx, head[1] - 2), 2)
                    pygame.draw.circle(sink, (20, 20, 24, alpha), (head[0] + dx, head[1] - 2), 1)
                canvas.blit(sink, (sx - 14, sy - 17 + int((1 - t) * 40)))
            elif effect.kind == "puff":  # expanding smoke ring where a worm died
                radius = int(effect.radius * (1.6 - 0.6 * t))
                ring = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
                pygame.draw.circle(
                    ring, (235, 235, 235, int(200 * t)), (radius + 2, radius + 2), radius, 3
                )
                canvas.blit(ring, (sx - radius - 2, sy - radius - 2))
            elif effect.kind == "number":
                label = fonts.outlined(f"-{effect.value}", 24, COLOR_TEXT)
                canvas.blit(label, label.get_rect(center=(sx, sy)))
            elif effect.kind == "text":
                label = fonts.outlined(effect.text, 24, effect.color)
                canvas.blit(label, label.get_rect(center=(sx, sy)))
        for p in self.particles:
            sx, sy = camera.to_screen(p.x, p.y)
            if p.ring:
                pygame.draw.circle(canvas, p.color, (sx, sy), max(2, int(p.size)), 1)
            else:
                pygame.draw.circle(canvas, p.color, (sx, sy), max(1, int(p.size)))
