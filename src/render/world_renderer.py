"""Draws the game world (sky, terrain, worms, projectiles, water) onto the canvas."""

import math
import random

import pygame

from src.core.constants import WORM_RADIUS
from src.core.entities import MapObject, ObjectKind, Projectile, Worm
from src.core.match import Match, Phase
from src.core.weapons import AimMode
from src.render import fonts
from src.render.accessibility import draw_pattern
from src.render.actor_view import draw_actor
from src.render.camera import Camera
from src.render.effects import Effects
from src.render.terrain_view import TerrainView
from src.render.themes import theme
from src.render.trails import trail_of
from src.render.weapon_icons import draw_weapon
from src.render.worm_animator import WormAnimator
from src.settings import COLOR_TEXT

PARALLAX = 0.35
CROSS_DISTANCE = 64  # canvas px from the worm to the crosshair (plan 3, B.3.2)
CROSS_RADIUS = 11
CHARGE_RADIUS = 26
AIM_UP_LABELS = 0.6  # rad: aiming steeper than this moves the worm's labels below it
ANGLE_LABEL_TIME = 1.0  # seconds the angle stays visible after a change
AIM_OUTLINE = (16, 18, 26)


def charge_color(t: float) -> tuple[int, int, int]:
    """Green (0) over yellow (0.5) to red (1)."""
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        return (round(90 + 330 * t), 220, 80)
    return (255, round(220 - 300 * (t - 0.5)), round(80 - 60 * (t - 0.5)))


WORM_CULL_MARGIN = 60  # px around the view in which worms are still drawn (hats, labels)


def _vertical_gradient(
    size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]
) -> pygame.Surface:
    width, height = size
    surface = pygame.Surface(size)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
        surface.fill(color, (0, y, width, 1))
    return surface


class WorldRenderer:
    def __init__(self, match: Match, terrain_view: TerrainView, view_size: tuple[int, int]):
        self.match = match
        self.team_patterns = False  # options (Phase 10.9)
        self.aim_line = False
        self.terrain_view = terrain_view
        self.view_width, self.view_height = view_size
        self.palette = theme(match.scheme.terrain.theme)
        self.sky = _vertical_gradient(view_size, self.palette.sky_top, self.palette.sky_bottom)
        self.mountains = self._build_mountains()
        self.water = pygame.Surface((self.view_width, 1), pygame.SRCALPHA)
        self.water.fill((*self.palette.water, 210 if match.scheme.terrain.theme == "lava" else 190))
        self.time = 0.0
        self.animator = WormAnimator(match)
        self._chunk_pictures: dict[int, pygame.Surface] = {}  # falling chunks (phase 13)
        self._last_aim: float | None = None
        self._aim_changed = -10.0

    def _build_mountains(self) -> pygame.Surface:
        world_width = self.match.world.terrain.width
        width = int(world_width * PARALLAX + max(self.view_width, world_width)) + 4
        height = 420
        surface = pygame.Surface((width, height), pygame.SRCALPHA)
        rng = random.Random(4)
        for layer, rgb in enumerate(theme(self.match.scheme.terrain.theme).mountains):
            color = (*rgb, 255)
            points = [(0, height)]
            x = 0
            y = rng.uniform(120, 260) + layer * 60
            while x <= width:
                points.append((x, y))
                x += rng.uniform(40, 110)
                y = min(height - 40, max(60 + layer * 60, y + rng.uniform(-70, 70)))
            points.append((width, height))
            pygame.draw.polygon(surface, color, points)
        return surface

    # ----------------------------------------------------------------- draw
    def _sky_for(self, size: tuple[int, int]) -> pygame.Surface:
        """The sky gradient in the layer size (it changes with the zoom)."""
        if self.sky.get_size() != size:
            self.sky = _vertical_gradient(size, self.palette.sky_top, self.palette.sky_bottom)
        return self.sky

    def draw(
        self,
        canvas: pygame.Surface,
        camera: Camera,
        effects: Effects,
        dt: float,
        overlays: bool = True,
    ) -> None:
        """Draw the world into `canvas` (the world layer, see `Camera`).

        `overlays=False` leaves out names and health, which the match scene draws sharp on the
        final picture after scaling the layer (`draw_overlays`).
        """
        self.time += dt
        self.animator.update(dt)
        for x, y, amount in self.animator.dust:
            effects.dust(x, y, amount)
        self.animator.dust.clear()
        world = self.match.world
        self.view_width, self.view_height = canvas.get_size()
        canvas.blit(self._sky_for(canvas.get_size()), (0, 0))
        mountain_y = world.water_level - self.mountains.get_height() + 40
        canvas.blit(
            self.mountains, (round(-camera.x * PARALLAX), round((mountain_y - camera.y) * 0.9))
        )

        self.terrain_view.sync()
        for x, y, radius in effects.scorches:
            self.terrain_view.scorch(x, y, radius)
        effects.scorches.clear()
        canvas.blit(self.terrain_view.surface, (-round(camera.x), -round(camera.y)))
        self._draw_chunks(canvas, camera)

        for obj in world.objects:
            self._draw_object(canvas, camera, obj)
        for worm in world.worms:
            if worm.alive and not worm.grounded and worm.speed > 260 and effects.level > 0:
                effects.smoke_trail(worm.x, worm.y)  # flung through the air
            if worm.alive:
                if worm.parachute and not worm.grounded and worm.vy > 0:
                    self._draw_parachute(canvas, camera.to_screen(worm.x, worm.y - 4), 1.0)
                self._draw_tools(canvas, camera, effects, worm)
                if not camera.visible(worm.x, worm.y, WORM_CULL_MARGIN):
                    continue  # off screen: skip the body (64 worms cost ~3 ms per frame)
                self.animator.draw(canvas, camera, worm)
                if worm.frog:  # Verwandlungsstab: frog eyes on top
                    fx, fy = camera.to_screen(worm.x, worm.y - 9)
                    for dx in (-3, 3):
                        pygame.draw.circle(canvas, (90, 200, 80), (fx + dx, fy), 3)
                        pygame.draw.circle(canvas, (20, 20, 20), (fx + dx, fy), 1)
        speeds = {}
        for projectile in world.projectiles:
            self._watch_bounce(effects, projectile, speeds)
            self._draw_projectile(canvas, camera, effects, projectile)
        self._fall_speeds = speeds
        for actor in world.actors:
            draw_actor(canvas, camera, actor, self.time)
        self._draw_fires(canvas, camera)
        self._draw_target(canvas, camera)

        effects.draw(canvas, camera)
        self._draw_aim(canvas, camera)
        self._draw_water(canvas, camera, effects)
        if overlays:
            self.draw_overlays(canvas, camera)

    def draw_overlays(self, canvas: pygame.Surface, camera: Camera) -> None:
        """Names, health, the turn marker and the crosshair in canvas pixels (sharp at any
        zoom)."""
        for worm in self.match.world.worms:
            if worm.alive and camera.visible(worm.x, worm.y, WORM_CULL_MARGIN):
                self._draw_label(canvas, camera, worm)
        self._draw_aim_overlay(canvas, camera)

    def _watch_bounce(self, effects: Effects, p: Projectile, speeds: dict[int, float]) -> None:
        """A bouncing grenade kicks up dust where it turns from falling to rising (19.4)."""
        before = getattr(self, "_fall_speeds", {}).get(id(p))
        if p.bounce is not None and before is not None and before > 60 and p.vy < -10:
            effects.dust(p.x, p.y + 3, 3)
        speeds[id(p)] = p.vy

    def _draw_projectile(
        self, canvas: pygame.Surface, camera: Camera, effects: Effects, p: Projectile
    ) -> None:
        sx, sy = camera.to_screen(p.x, p.y)
        key = p.weapon_key
        if key == "meteor":
            pygame.draw.circle(canvas, (255, 150, 60), (sx, sy), 6)
            pygame.draw.circle(canvas, (120, 60, 30), (sx, sy), 4)
            effects.trail("fire", p.x, p.y - 6, p.vx, p.vy)
            return
        if key.endswith(":child"):
            color = (250, 214, 60) if key.startswith("banana") else (70, 70, 80)
            pygame.draw.circle(canvas, color, (sx, sy), 3)
            return
        if key in ("bow", "stickymine", "molotov", "napalm", "fridges", "balloon"):
            angle = math.atan2(p.vy, p.vx)
            if key == "bow":
                tail = (sx - math.cos(angle) * 10, sy - math.sin(angle) * 10)
                pygame.draw.line(canvas, (150, 110, 60), tail, (sx, sy), 2)
                pygame.draw.circle(canvas, (200, 200, 210), (sx, sy), 2)
            else:
                draw_weapon(canvas, key, (sx - 5, sy), 0.0, 1.0)
                effects.trail(trail_of(key), p.x, p.y - 4, p.vx, p.vy)
            return
        if p.fuse is not None:  # thrown or placed explosives with a visible countdown
            draw_weapon(canvas, key, (sx - 5, sy), 0.0, 1.0)
            effects.trail(trail_of(key), p.x + 3, p.y - 8, p.vx, p.vy)
            label = fonts.outlined(str(max(1, math.ceil(p.fuse))), 18, COLOR_TEXT)
            canvas.blit(label, label.get_rect(center=(sx, sy - 14)))
            return
        angle = math.atan2(p.vy, p.vx)
        tail = (sx - math.cos(angle) * 9, sy - math.sin(angle) * 9)
        body = (90, 100, 140) if key == "homing" else (60, 60, 70)
        pygame.draw.line(canvas, body, tail, (sx, sy), 6 if key == "mortar" else 5)
        tip = (90, 170, 255) if key == "homing" else (220, 60, 50)
        pygame.draw.circle(canvas, tip, (sx, sy), 3)
        effects.trail(trail_of(key), p.x - math.cos(angle) * 8, p.y, p.vx, p.vy)

    def _draw_object(self, canvas: pygame.Surface, camera: Camera, obj: MapObject) -> None:
        sx, sy = camera.to_screen(obj.x, obj.y)
        if obj.kind == ObjectKind.MINE:
            pygame.draw.ellipse(canvas, (56, 60, 68), (sx - 7, sy - 3, 14, 9))
            pygame.draw.ellipse(canvas, (20, 22, 28), (sx - 7, sy - 3, 14, 9), 1)
            blink = obj.fuse is not None and int(self.time * 8) % 2 == 0
            light = (255, 60, 60) if blink or (not obj.dud and obj.arm_time <= 0) else (90, 40, 40)
            if obj.dud:
                light = (110, 110, 110)
            pygame.draw.circle(canvas, light, (sx, sy - 3), 2)
            if obj.fuse is not None:
                label = fonts.outlined(str(max(1, math.ceil(obj.fuse))), 16, COLOR_TEXT)
                canvas.blit(label, label.get_rect(center=(sx, sy - 14)))
        elif obj.kind == ObjectKind.BARREL:
            rect = pygame.Rect(sx - 6, sy - 8, 12, 15)
            pygame.draw.rect(canvas, (176, 52, 40), rect, 0, 3)
            pygame.draw.rect(canvas, (90, 24, 20), rect, 1, 3)
            for y in (rect.top + 4, rect.bottom - 5):
                pygame.draw.line(canvas, (120, 34, 28), (rect.left, y), (rect.right - 1, y), 1)
            pygame.draw.circle(canvas, (250, 214, 60), (sx, sy), 2)
        else:  # crate
            if obj.parachute:
                self._draw_parachute(canvas, (sx, sy - 4), 1.3)
            rect = pygame.Rect(sx - 8, sy - 8, 16, 16)
            color = {"gesundheit": (226, 232, 240), "werkzeug": (90, 130, 200)}.get(
                obj.content.kind if obj.content else "", (176, 124, 64)
            )
            pygame.draw.rect(canvas, color, rect, 0, 2)
            pygame.draw.rect(canvas, (60, 40, 20), rect, 1, 2)
            if obj.content and obj.content.kind == "gesundheit":
                pygame.draw.line(canvas, (220, 40, 40), (sx, sy - 5), (sx, sy + 4), 3)
                pygame.draw.line(canvas, (220, 40, 40), (sx - 5, sy), (sx + 4, sy), 3)
            else:
                pygame.draw.line(canvas, (60, 40, 20), rect.topleft, rect.bottomright, 1)
                pygame.draw.line(canvas, (60, 40, 20), rect.topright, rect.bottomleft, 1)

    def _draw_parachute(
        self, canvas: pygame.Surface, anchor: tuple[float, float], scale: float
    ) -> None:
        x, y = anchor
        width, top = 14 * scale, y - 26 * scale
        canopy = [
            (x - width, top + 8 * scale),
            (x - width * 0.6, top),
            (x, top - 3 * scale),
            (x + width * 0.6, top),
            (x + width, top + 8 * scale),
        ]
        pygame.draw.polygon(canvas, (230, 90, 90), canopy)
        pygame.draw.lines(canvas, (120, 30, 30), False, canopy, 1)
        for end in (canopy[0], canopy[-1]):
            pygame.draw.line(canvas, (230, 230, 230), end, (x, y), 1)

    def _draw_fires(self, canvas: pygame.Surface, camera: Camera) -> None:
        for i, fire in enumerate(self.match.world.fires):
            sx, sy = camera.to_screen(fire.x, fire.y)
            flicker = math.sin(self.time * 18 + i * 1.7)
            height = 9 + 3 * flicker
            fade = min(1.0, fire.life)
            outer = [(sx - 5 * fade, sy), (sx, sy - height * fade), (sx + 5 * fade, sy)]
            inner = [(sx - 3 * fade, sy), (sx, sy - height * 0.6 * fade), (sx + 3 * fade, sy)]
            pygame.draw.polygon(canvas, (255, 120, 30), outer)
            pygame.draw.polygon(canvas, (255, 220, 90), inner)

    def _draw_target(self, canvas: pygame.Surface, camera: Camera) -> None:
        target = self.match.target
        if target is None or self.match.phase != Phase.AIMING:
            return
        sx, sy = camera.to_screen(*target)
        pulse = 10 + 3 * math.sin(self.time * 6)
        pygame.draw.circle(canvas, (90, 170, 255), (sx, sy), pulse, 2)
        pygame.draw.line(canvas, (90, 170, 255), (sx - 16, sy), (sx + 16, sy), 1)
        pygame.draw.line(canvas, (90, 170, 255), (sx, sy - 16), (sx, sy + 16), 1)

    def _draw_chunks(self, canvas: pygame.Surface, camera: Camera) -> None:
        chunks = self.match.world.chunks
        if not chunks and not self._chunk_pictures:
            return
        alive = {id(chunk) for chunk in chunks}
        for key in [k for k in self._chunk_pictures if k not in alive]:
            del self._chunk_pictures[key]
        for chunk in chunks:
            picture = self._chunk_pictures.get(id(chunk))
            if picture is None:
                picture = self.terrain_view.chunk_surface(
                    chunk.mask, chunk.width, chunk.height, chunk.origin_x, chunk.origin_y
                )
                self._chunk_pictures[id(chunk)] = picture
            canvas.blit(picture, camera.to_screen(chunk.x, chunk.y))

    def _draw_label(self, canvas: pygame.Surface, camera: Camera, worm: Worm) -> None:
        # Anchored at the top of the worm (canvas pixels), so the labels follow the zoom
        # without growing themselves.
        color = self.match.teams[worm.team_index].color
        hp = fonts.outlined(str(max(0, worm.hp)), 18, color)
        name = fonts.outlined(worm.name, 16, color)
        if self._aims_up(worm):  # the crosshair is above: labels go below the worm
            bx, by = camera.to_canvas(worm.x, worm.y)
            by += CHARGE_RADIUS + 4  # below the charge ring
            canvas.blit(name, name.get_rect(midtop=(bx, by)))
            canvas.blit(hp, hp.get_rect(midtop=(bx, by + 14)))
            return
        sx, sy = camera.to_canvas(worm.x, worm.y - WORM_RADIUS)
        canvas.blit(hp, hp.get_rect(midbottom=(sx, sy - 5)))
        canvas.blit(name, name.get_rect(midbottom=(sx, sy - 19)))
        if self.team_patterns:
            draw_pattern(canvas, pygame.Rect(sx - 12, sy - 4, 24, 5), worm.team_index, color)
        match = self.match
        if worm is match.active_worm and match.phase == Phase.AIMING:
            bob = math.sin(self.time * 6) * 3
            top = sy - 45 + bob
            pygame.draw.polygon(canvas, COLOR_TEXT, [(sx - 6, top), (sx + 6, top), (sx, top + 8)])

    def _draw_tools(
        self, canvas: pygame.Surface, camera: Camera, effects: Effects, worm: Worm
    ) -> None:
        """Rope / bungee cord, jetpack flame and digging sparks (Phase 6)."""
        sx, sy = camera.to_screen(worm.x, worm.y)
        rope = worm.rope
        if rope is not None:
            anchor = camera.to_screen(rope.anchor_x, rope.anchor_y)
            color = (240, 120, 200) if rope.elastic else (200, 170, 110)
            pygame.draw.line(canvas, color, anchor, (sx, sy - 2), 2)
            pygame.draw.circle(canvas, (90, 90, 100), anchor, 3)
        if worm.jetpack > 0:
            pack = (sx - 6 * worm.facing, sy - 2)
            pygame.draw.rect(canvas, (110, 120, 140), (pack[0] - 3, pack[1] - 5, 6, 9))
            if not worm.grounded:
                flicker = 4 + int(self.time * 40) % 4
                flame = [(pack[0] - 3, pack[1] + 4), (pack[0] + 3, pack[1] + 4)]
                flame.append((pack[0], pack[1] + 4 + flicker * 2))
                pygame.draw.polygon(canvas, (255, 170, 50), flame)
        if worm.digging is not None and effects.level > 0 and int(self.time * 30) % 2 == 0:
            effects.smoke_trail(worm.x + 8 * worm.facing, worm.y + 4)

    def _draw_laser(self, canvas: pygame.Surface, camera: Camera, worm: Worm) -> None:
        dx, dy = worm.aim_vector()
        terrain = self.match.world.terrain
        length = 900.0
        for step in range(8, 900, 4):
            if terrain.is_solid(worm.x + dx * step, worm.y + dy * step):
                length = float(step)
                break
        start = camera.to_screen(worm.x + dx * 10, worm.y + dy * 10)
        end = camera.to_screen(worm.x + dx * length, worm.y + dy * length)
        pygame.draw.line(canvas, (255, 40, 40), start, end, 1)

    def _aims_up(self, worm: Worm) -> bool:
        return (
            worm is self._aiming_worm()
            and self.match.weapon.aim not in (AimMode.TARGET_POINT, AimMode.NONE)
            and worm.aim > AIM_UP_LABELS
        )

    def _aiming_worm(self) -> Worm | None:
        match = self.match
        worm = match.active_worm
        if match.phase != Phase.AIMING or not worm.alive:
            return None
        return worm

    def _draw_aim(self, canvas: pygame.Surface, camera: Camera) -> None:
        """World layer part of aiming: the laser sight (it belongs to the world)."""
        worm = self._aiming_worm()
        if worm is not None and "lasersight" in getattr(self.match, "turn_mods", ()):
            self._draw_laser(canvas, camera, worm)

    def _draw_aim_overlay(self, canvas: pygame.Surface, camera: Camera) -> None:
        """Crosshair, angle, charge arc and fuse badge in canvas pixels (plan 3, B.3.2)."""
        match = self.match
        worm = self._aiming_worm()
        if worm is None or match.weapon.aim in (AimMode.TARGET_POINT, AimMode.NONE):
            self._last_aim = None
            return
        if self._last_aim != worm.aim:
            self._last_aim = worm.aim
            self._aim_changed = self.time
        color = self.match.teams[worm.team_index].color
        cx, cy = camera.to_canvas(worm.x, worm.y)
        dx, dy = worm.aim_vector()
        if self.aim_line:  # optional aiming aid: short, it does not give the flight away
            for i in range(CROSS_DISTANCE + 18, CROSS_DISTANCE + 100, 12):
                pygame.draw.circle(canvas, (255, 220, 220), (cx + dx * i, cy + dy * i), 2)
        if match.charging:
            self._draw_charge(canvas, (cx, cy), (dx, dy), match.power)
        cross = (round(cx + dx * CROSS_DISTANCE), round(cy + dy * CROSS_DISTANCE))
        for ring_color, width in ((AIM_OUTLINE, 5), (color, 3)):
            pygame.draw.circle(canvas, ring_color, cross, CROSS_RADIUS, width)
            for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                inner = (cross[0] + ox * (CROSS_RADIUS - 4), cross[1] + oy * (CROSS_RADIUS - 4))
                outer = (cross[0] + ox * (CROSS_RADIUS + 5), cross[1] + oy * (CROSS_RADIUS + 5))
                pygame.draw.line(canvas, ring_color, inner, outer, width - 2)
        pygame.draw.circle(canvas, color, cross, 2)
        side = 1 if dx >= 0 else -1
        if self.time - self._aim_changed < ANGLE_LABEL_TIME:
            label = fonts.outlined(f"{round(math.degrees(worm.aim))}°", 18, COLOR_TEXT)
            spot = (cross[0] + side * (CROSS_RADIUS + 8), cross[1] - CROSS_RADIUS - 4)
            rect = label.get_rect(midleft=spot) if side > 0 else label.get_rect(midright=spot)
            canvas.blit(label, rect)
        if match.weapon.param("adjustable"):
            bounce = "niedrig" if match.bounce_low else "hoch"
            badge = fonts.outlined(f"{match.fuse} s · {bounce}", 16, (255, 230, 140))
            canvas.blit(badge, badge.get_rect(midtop=(cross[0], cross[1] + CROSS_RADIUS + 6)))

    def _draw_charge(
        self,
        canvas: pygame.Surface,
        center: tuple[int, int],
        direction: tuple[float, float],
        power: float,
    ) -> None:
        """A ring around the worm that fills with the charge, green over yellow to red."""
        cx, cy = center
        rect = pygame.Rect(0, 0, CHARGE_RADIUS * 2, CHARGE_RADIUS * 2)
        rect.center = (cx, cy)
        pygame.draw.circle(canvas, AIM_OUTLINE, (cx, cy), CHARGE_RADIUS, 2)
        start = math.pi / 2  # from the top, clockwise
        steps = max(1, int(power * 40))
        for i in range(steps):
            t = i / 40
            color = charge_color(t)
            a0 = start - t * math.tau
            a1 = start - (i + 1) / 40 * math.tau
            pygame.draw.arc(canvas, color, rect, a1, a0 + 0.02, 5)
        dx, dy = direction
        tip = CHARGE_RADIUS + 4 + power * (CROSS_DISTANCE - CHARGE_RADIUS - 16)
        start_point = (cx + dx * (CHARGE_RADIUS + 4), cy + dy * (CHARGE_RADIUS + 4))
        end_point = (cx + dx * tip, cy + dy * tip)
        pygame.draw.line(canvas, AIM_OUTLINE, start_point, end_point, 7)
        pygame.draw.line(canvas, charge_color(power), start_point, end_point, 4)

    def _draw_water(self, canvas: pygame.Surface, camera: Camera, effects: Effects) -> None:
        water_y = self.match.world.water_level - camera.y
        if water_y >= self.view_height:
            return
        top = max(0, int(water_y))
        body = pygame.transform.scale(self.water, (self.view_width, self.view_height - top))
        canvas.blit(body, (0, top))
        points = []
        for x in range(0, self.view_width + 16, 16):
            wave = math.sin((x + camera.x) * 0.03 + self.time * 2.5) * 3
            wave += effects.wave_height(x + camera.x)
            points.append((x, water_y + wave))
        if len(points) > 1:
            pygame.draw.lines(canvas, self.palette.water_line, False, points, 2)
