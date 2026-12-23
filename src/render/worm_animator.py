"""Procedural worm animation: segmented body, crawl wave, faces and held weapons.

The core only knows movement states (`WormState`); poses like aiming, hurt or victory are
derived here from the match. All animation data lives in this module and is purely cosmetic:
nothing here feeds back into the simulation (plan 3, phase 18).

Per worm a small `WormAnim` keeps what a pose needs over time: a spring for squash and stretch
(take-off, landing, hits), the previous spine for a short cross-fade between poses, the drawn
weapon and its recoil, a fright timer for long falls and the stars after fall damage.
"""

import math
import random
from dataclasses import dataclass, field

import pygame

from src.core.entities import Worm, WormState
from src.core.events import Damage, Event, WeaponFired
from src.core.match import Match, Phase
from src.core.weapons import AimMode, Category, get_weapon
from src.render.camera import Camera
from src.render.cosmetics import draw_hat
from src.render.weapon_icons import draw_weapon, icon_surface

SKIN = (255, 168, 176)
SKIN_SHADE = (214, 120, 132)
OUTLINE = (120, 52, 66)
EYE_WHITE = (255, 255, 255)
PUPIL = (20, 20, 24)
FLASH = (255, 255, 255)
STAR = (255, 222, 90)
SHADES = (24, 26, 34)

# Spine in local coordinates (facing right, worm centre at 0,0), from tail to head.
IDLE_SPINE = ((-8.0, 5.0), (-5.0, 5.5), (-2.0, 4.5), (0.5, 2.0), (2.0, -1.5), (3.0, -5.5))
STRETCH_SPINE = ((-3.0, 6.0), (-2.0, 3.5), (-1.0, 1.0), (0.0, -1.5), (1.0, -4.0), (2.0, -7.0))
RADII = (3.2, 3.8, 4.4, 5.0, 5.6, 6.2)
ARCH = (0.0, 0.6, 1.0, 0.6, 0.2, 0.0)  # how much each segment lifts during the crawl wave
GROUND_Y = 6.0  # local y of the belly: squash keeps it on the ground
CRAWL_WAVELENGTH = 9.0  # px walked per crawl cycle
BACKFLIP_TIME = 1.0  # one full turn over most of the (higher) flight
HURT_TIME = 0.45
FLASH_TIME = 0.06  # white flash at the start of a hit
BLEND_TIME = 0.1  # cross-fade between two poses
SPRING_K = 520.0  # squash spring stiffness
SPRING_D = 16.0  # damping
SQUASH_LIMIT = 0.45
FRIGHT_AFTER = 0.4  # s of falling before the worm panics
STARS_TIME = 1.2
BORED_AFTER = 8.0  # s without any input before the active worm gets bored
SHADES_AFTER = 4.0  # s of boredom until the sunglasses come out
DRAW_TIME = 0.15  # drawing or holstering the weapon
RECOIL_TIME = 0.12
FLASH_MUZZLE = 0.05
HELD_SIZE = 26  # world px of a held gun or launcher
HELD_SMALL = 15  # world px of anything else held up (grenades, animals, tools)
ANGLE_STEPS = 64  # cached rotations per weapon

POSES = (
    "idle",
    "walk",
    "jump",
    "high_jump",
    "backflip",
    "fall",
    "aim",
    "hurt",
    "victory",
    "bored",
)

# Tilt (degrees, upwards) the painted icons are drawn with (scripts/make_icons.py); held weapons
# are turned back by this angle so that the barrel points where the worm aims. Icons without a
# tilt (grenades, animals, tools like the jetpack) are held upright.
ICON_TILT = {
    "bazooka": 28,
    "homing": 35,
    "mortar": 50,
    "shotgun": 22,
    "uzi": 12,
    "baseball": 40,
    "girder": 22,
    "blowtorch": 20,
    "drill": 25,
    "minigun": 15,
    "sniper": 18,
}


@dataclass
class WormAnim:
    pose: str = "idle"
    blend: float = BLEND_TIME  # time since the last pose change
    from_points: list[tuple[float, float]] = field(default_factory=list)
    last_points: list[tuple[float, float]] = field(default_factory=list)
    squash: float = 0.0  # > 0 flattened, < 0 stretched
    squash_vel: float = 0.0
    grounded: bool = True
    last_vy: float = 0.0
    fall_time: float = 0.0
    stars: float = 0.0
    walk_mark: int = 0  # crawl cycles counted for dust puffs
    look_until: float = 0.0  # glance back (idle)
    next_look: float = 0.0
    weapon: str = ""  # weapon in the hand (drawn or being holstered)
    weapon_angle: float = 0.0
    draw: float = 0.0  # 0 = holstered, 1 = in the hand
    recoil: float = 0.0
    muzzle: float = 0.0


class WormAnimator:
    def __init__(self, match: Match, seed: int = 0) -> None:
        self.match = match
        self.time = 0.0
        self.rng = random.Random(seed)
        self._hurt: dict[int, float] = {}
        self._next_blink: dict[int, float] = {}
        self.anims: dict[int, WormAnim] = {}
        self.dust: list[tuple[float, float, int]] = []  # puffs for the effects (x, y, amount)
        self.drawn_poses: set[str] = set()  # for tests: which poses have been rendered
        self._activity: tuple[object, ...] = ()
        self._idle_since = 0.0
        self._rotated: dict[tuple[str, int, int], pygame.Surface | None] = {}

    def anim(self, worm: Worm) -> WormAnim:
        anim = self.anims.get(id(worm))
        if anim is None:
            anim = self.anims[id(worm)] = WormAnim(grounded=worm.grounded)
            anim.next_look = self.rng.uniform(3.0, 7.0)
        return anim

    # -------------------------------------------------------------- bookkeeping
    def on_event(self, event: Event) -> None:
        if isinstance(event, Damage):
            self._hurt[id(event.worm)] = HURT_TIME
            anim = self.anim(event.worm)
            anim.squash_vel += min(4.0, 1.0 + event.amount / 15)
            if event.source == "fall":
                anim.stars = STARS_TIME
        elif isinstance(event, WeaponFired):
            anim = self.anim(event.worm)
            anim.recoil = RECOIL_TIME
            try:
                if get_weapon(event.weapon_key).category == Category.RIFLE:
                    anim.muzzle = FLASH_MUZZLE
            except KeyError:
                pass

    def update(self, dt: float) -> None:
        self.time += dt
        for key in list(self._hurt):
            self._hurt[key] -= dt
            if self._hurt[key] <= 0:
                del self._hurt[key]
        self._track_activity()
        for worm in self.match.world.worms:
            if worm.alive:
                self._update_worm(worm, dt)

    def _track_activity(self) -> None:
        """When did anything last happen in this turn (for the bored worm)?"""
        match = self.match
        worm = match.active_worm
        activity = (
            match.turn_number,
            len(match.log),
            round(worm.x),
            round(worm.y),
            match.active_team.weapon_key,
            match.phase,
        )
        if activity != self._activity:
            self._activity = activity
            self._idle_since = self.time

    def _update_worm(self, worm: Worm, dt: float) -> None:
        anim = self.anim(worm)
        # Squash and stretch: take-off, landing and hits push a damped spring.
        if anim.grounded and not worm.grounded and worm.vy < -40:
            anim.squash_vel -= 3.0  # stretch on take-off
        if not anim.grounded and worm.grounded:
            impact = max(0.0, anim.last_vy)
            anim.squash_vel += min(6.0, impact / 70)
            if impact > 120:
                self.dust.append((worm.x, worm.y + 6, 4 + int(impact / 120)))
        anim.grounded = worm.grounded
        if not worm.grounded:
            anim.last_vy = worm.vy
        accel = -SPRING_K * anim.squash - SPRING_D * anim.squash_vel
        anim.squash_vel += accel * dt
        anim.squash = max(-SQUASH_LIMIT, min(SQUASH_LIMIT, anim.squash + anim.squash_vel * dt))
        anim.fall_time = anim.fall_time + dt if worm.state == WormState.FALL else 0.0
        anim.stars = max(0.0, anim.stars - dt)
        anim.recoil = max(0.0, anim.recoil - dt)
        anim.muzzle = max(0.0, anim.muzzle - dt)
        cycles = int(worm.walk_distance / (2 * CRAWL_WAVELENGTH))
        if cycles != anim.walk_mark:
            if worm.state == WormState.WALK and worm.grounded:
                self.dust.append((worm.x - 6 * worm.facing, worm.y + 6, 2))
            anim.walk_mark = cycles
        if self.time >= anim.next_look:  # idle worms glance around now and then
            anim.look_until = self.time + 1.0
            anim.next_look = self.time + self.rng.uniform(4.0, 8.0)
        pose = self.pose(worm)
        if pose != anim.pose:
            anim.from_points = list(anim.last_points)
            anim.blend = 0.0
            anim.pose = pose
        anim.blend = min(BLEND_TIME, anim.blend + dt)
        holding = pose == "aim"
        key = self.match.weapon.key if holding else anim.weapon
        if holding and key != anim.weapon:
            anim.weapon, anim.draw = key, 0.0  # a new weapon is drawn from the start
        step = dt / DRAW_TIME
        anim.draw = min(1.0, anim.draw + step) if holding else max(0.0, anim.draw - step)
        if holding:
            anim.weapon_angle = worm.aim

    def pose(self, worm: Worm) -> str:
        match = self.match
        if match.phase == Phase.GAME_OVER and match.winner is match.teams[worm.team_index]:
            return "victory"
        if id(worm) in self._hurt:
            return "hurt"
        state = worm.state
        if state == WormState.WALK:
            return "walk"
        if state in (
            WormState.JUMP,
            WormState.HIGH_JUMP,
            WormState.BACKFLIP,
            WormState.FALL,
            WormState.ROPE,
        ):
            return state.value
        active = worm is match.active_worm and match.phase == Phase.AIMING
        if active and self.bored_time() > 0:
            return "bored"
        if active and match.weapon.aim != AimMode.TARGET_POINT:
            return "aim"
        return "idle"

    def bored_time(self) -> float:
        """Seconds the active worm has been bored (0 = not bored)."""
        return max(0.0, self.time - self._idle_since - BORED_AFTER)

    def _dance(self, worm: Worm) -> str:
        profile = self.match.teams[worm.team_index].profile
        return profile.victory_dance if profile is not None else "huepfen"

    def angry(self, worm: Worm) -> bool:
        """Rache-Gedächtnis: the worm glares when the one who hurt it is on the move."""
        target = self.match.revenge_target(worm)
        return target is not None and target is self.match.active_worm

    def _blinking(self, worm: Worm) -> bool:
        key = id(worm)
        due = self._next_blink.get(key)
        if due is None or self.time > due + 0.14:
            self._next_blink[key] = self.time + self.rng.uniform(2.0, 5.0)
            return False
        return self.time >= due

    # ------------------------------------------------------------------ geometry
    def spine(self, worm: Worm, pose: str) -> tuple[list[tuple[float, float]], float]:
        """Local spine points (facing right) and the body rotation for the pose."""
        t = self.time
        rotation = 0.0
        if pose in ("jump", "high_jump", "backflip"):
            points = list(STRETCH_SPINE)
            if pose == "backflip":
                progress = min(1.0, worm.state_time / BACKFLIP_TIME)
                eased = progress * progress * (3 - 2 * progress)  # slow take-off and landing
                rotation = -2 * math.pi * eased
        elif pose == "walk":
            phase = worm.walk_distance / CRAWL_WAVELENGTH * 2 * math.pi
            s = (1 - math.cos(phase)) / 2  # 0 = stretched, 1 = bunched up (inchworm)
            points = []
            for i, (x, y) in enumerate(IDLE_SPINE):
                pull = 4.0 * s * (1 - i / 5)  # the tail is pulled towards the head
                points.append((x + pull, y - 3.0 * s * ARCH[i]))
            hx, hy = points[-1]
            points[-1] = (hx, hy + math.sin(phase) * 0.8)  # the head nods with the wave
        else:
            breathe = math.sin(t * 2.5 + worm.x * 0.1) * 0.6
            points = [(x, y + breathe * i / 5) for i, (x, y) in enumerate(IDLE_SPINE)]
            if pose == "fall":
                panic = 1.0 if self.anim(worm).fall_time > FRIGHT_AFTER else 0.6
                points = [
                    (x + math.sin(t * 18 + i) * 1.6 * panic * (1 - i / 5), y)
                    for i, (x, y) in enumerate(points)
                ]
            elif pose == "hurt":
                shake = math.sin(t * 60) * 1.2
                points = [(x + shake, y) for x, y in points]
            elif pose == "aim":
                dx, dy = math.cos(worm.aim), -math.sin(worm.aim)
                lean = 0.8 * self.anim(worm).draw
                points = [
                    (x + dx * lean * i / 5, y + dy * lean * i / 5)
                    for i, (x, y) in enumerate(points)
                ]
                hx, hy = points[-1]
                points[-1] = (hx + dx * 1.5, hy + dy * 1.5)
                recoil = self.anim(worm).recoil / RECOIL_TIME
                if recoil > 0:  # the shot pushes the upper body back
                    points = [(x - dx * 2.0 * recoil * i / 5, y) for i, (x, y) in enumerate(points)]
            elif pose == "bored":
                sway = math.sin(t * 1.3) * 0.8
                hx, hy = points[-1]
                points[-1] = (hx + sway, hy + 0.5)
            elif pose == "victory":
                dance = self._dance(worm)
                hop = -abs(math.sin(t * 6)) * 6
                points = [(x, y + hop) for x, y in points]
                if dance == "salto":  # one flip, then a short rest
                    rotation = -2 * math.pi * min(1.0, 2 * (t % 1.6) / 1.6)
                elif dance == "drehen" and int(t * 2.5) % 2:
                    points = [(-x, y) for x, y in points]
        return points, rotation

    def animated_spine(self, worm: Worm, pose: str) -> tuple[list[tuple[float, float]], float]:
        """The pose's spine with squash/stretch and the cross-fade from the previous pose."""
        points, rotation = self.spine(worm, pose)
        anim = self.anim(worm)
        squash = anim.squash
        if squash:
            sy, sx = 1.0 - squash, 1.0 + squash * 0.5
            points = [(x * sx, GROUND_Y + (y - GROUND_Y) * sy) for x, y in points]
        if anim.blend < BLEND_TIME and len(anim.from_points) == len(points):
            k = anim.blend / BLEND_TIME
            k = k * k * (3 - 2 * k)
            points = [
                (fx + (x - fx) * k, fy + (y - fy) * k)
                for (fx, fy), (x, y) in zip(anim.from_points, points, strict=True)
            ]
        anim.last_points = points
        return points, rotation

    def _to_screen(
        self, worm: Worm, camera: Camera, local: tuple[float, float], rotation: float
    ) -> tuple[float, float]:
        x, y = local[0] * worm.facing, local[1]
        if rotation:
            angle = rotation * worm.facing
            cos, sin = math.cos(angle), math.sin(angle)
            x, y = x * cos - y * sin, x * sin + y * cos
        sx, sy = camera.to_screen(worm.x, worm.y)
        return (sx + x, sy + y)

    # ---------------------------------------------------------------------- draw
    def draw(self, canvas: pygame.Surface, camera: Camera, worm: Worm) -> None:
        pose = self.pose(worm)
        self.drawn_poses.add(pose)
        anim = self.anim(worm)
        points, rotation = self.animated_spine(worm, pose)
        screen = [self._to_screen(worm, camera, p, rotation) for p in points]
        hurt = self._hurt.get(id(worm), 0.0)
        flashing = hurt > HURT_TIME - FLASH_TIME
        for (sx, sy), radius in zip(screen, RADII, strict=True):
            pygame.draw.circle(canvas, OUTLINE, (sx, sy), radius + 1)
        for i, ((sx, sy), radius) in enumerate(zip(screen, RADII, strict=True)):
            color = FLASH if flashing else (SKIN_SHADE if i < 2 else SKIN)
            pygame.draw.circle(canvas, color, (sx, sy), radius)
        # Team-coloured collar between body and head.
        team = self.match.teams[worm.team_index]
        collar = screen[3]
        pygame.draw.circle(canvas, team.color, (collar[0], collar[1]), 2)
        self._draw_face(canvas, camera, worm, pose, points[-1], rotation)
        if team.profile is not None:
            index = team.worms.index(worm) if worm in team.worms else 0
            hx, hy = points[-1]

            def at(dx: float, dy: float) -> tuple[float, float]:
                return self._to_screen(worm, camera, (hx + dx, hy + dy), rotation)

            draw_hat(canvas, team.profile.hat(index), at, team.color)
        if anim.draw > 0 and anim.weapon:
            hand = self._to_screen(worm, camera, (points[3][0] + 1.5, points[3][1]), rotation)
            self._draw_held(canvas, worm, anim, hand)
        if anim.stars > 0:
            self._draw_stars(canvas, camera, worm, points[-1], rotation, anim.stars)

    def _held_surface(self, key: str, angle: float, facing: int) -> pygame.Surface | None:
        """The painted icon turned to the aim (cached per 64 angle steps and side)."""
        step = round(angle / math.tau * ANGLE_STEPS) % ANGLE_STEPS if key in ICON_TILT else 0
        cache_key = (key, step, facing)
        if cache_key not in self._rotated:
            if len(self._rotated) > 4096:
                self._rotated.clear()
            size = HELD_SIZE if key in ICON_TILT else HELD_SMALL
            base = icon_surface(get_weapon(key).icon or key, size)
            surface = None
            if base is not None:
                surface = base
                if key in ICON_TILT:
                    degrees = step / ANGLE_STEPS * 360 - ICON_TILT[key]
                    surface = pygame.transform.rotate(base, degrees)
                if facing < 0:
                    surface = pygame.transform.flip(surface, True, False)
            self._rotated[cache_key] = surface
        return self._rotated[cache_key]

    def _draw_held(
        self, canvas: pygame.Surface, worm: Worm, anim: WormAnim, hand: tuple[float, float]
    ) -> None:
        dx, dy = math.cos(anim.weapon_angle) * worm.facing, -math.sin(anim.weapon_angle)
        grow = anim.draw * anim.draw * (3 - 2 * anim.draw)  # drawn out of the body
        back = 3.0 * anim.recoil / RECOIL_TIME
        reach = (4 if anim.weapon in ICON_TILT else 9) * grow - back
        center = (hand[0] + dx * reach, hand[1] + dy * reach)
        try:
            surface = self._held_surface(anim.weapon, anim.weapon_angle, worm.facing)
        except KeyError:  # weapon of a mod that is no longer active
            surface = None
        if surface is None:
            angle = math.atan2(dy, dx)
            draw_weapon(canvas, anim.weapon, (center[0] + dx * 2, center[1] + dy * 2), angle)
        else:
            if grow < 1:
                size = (
                    max(1, round(surface.get_width() * grow)),
                    max(1, round(surface.get_height() * grow)),
                )
                surface = pygame.transform.smoothscale(surface, size)
            canvas.blit(surface, surface.get_rect(center=(round(center[0]), round(center[1]))))
        if anim.muzzle > 0:  # muzzle flash at the end of the barrel
            tip = (center[0] + dx * 15, center[1] + dy * 15)
            size = 5 * anim.muzzle / FLASH_MUZZLE + 2
            star = [
                (
                    tip[0] + math.cos(a) * (size if i % 2 == 0 else size * 0.4),
                    tip[1] + math.sin(a) * (size if i % 2 == 0 else size * 0.4),
                )
                for i, a in enumerate(k * math.pi / 4 for k in range(8))
            ]
            pygame.draw.polygon(canvas, (255, 230, 120), star)

    def _draw_stars(
        self,
        canvas: pygame.Surface,
        camera: Camera,
        worm: Worm,
        head: tuple[float, float],
        rotation: float,
        left: float,
    ) -> None:
        """Dizzy stars circling the head after fall damage."""
        hx, hy = head
        for i in range(3):
            angle = self.time * 5 + i * math.tau / 3
            local = (hx + math.cos(angle) * 7, hy - 8 + math.sin(angle) * 2.5)
            sx, sy = self._to_screen(worm, camera, local, rotation)
            size = 2.2 * min(1.0, left / 0.3)
            pygame.draw.polygon(
                canvas,
                STAR,
                [
                    (
                        sx + math.cos(a) * (size if k % 2 == 0 else size * 0.45),
                        sy + math.sin(a) * (size if k % 2 == 0 else size * 0.45),
                    )
                    for k, a in enumerate(j * math.pi / 5 - math.pi / 2 for j in range(10))
                ],
            )

    def _draw_face(
        self,
        canvas: pygame.Surface,
        camera: Camera,
        worm: Worm,
        pose: str,
        head: tuple[float, float],
        rotation: float,
    ) -> None:
        hx, hy = head
        anim = self.anim(worm)

        def at(dx: float, dy: float) -> tuple[float, float]:
            return self._to_screen(worm, camera, (hx + dx, hy + dy), rotation)

        falling = pose == "fall" and anim.fall_time > FRIGHT_AFTER
        scared = falling or (pose not in ("victory", "hurt") and self.match.world.danger_near(worm))
        if pose == "aim":
            look = (math.cos(worm.aim), -math.sin(worm.aim))
        elif scared:
            look = (-0.6, -0.3)  # glance back at the danger
        elif pose == "idle" and self.time < anim.look_until:
            look = (-1.0, -0.1)  # idle: looking around
        else:
            look = (1.0, 0.0)
        eyes = ((-1.0, -2.6), (2.4, -2.2))
        if pose == "victory":
            for ex, ey in eyes:
                pygame.draw.lines(
                    canvas,
                    PUPIL,
                    False,
                    [at(ex - 1.5, ey + 0.8), at(ex, ey - 0.8), at(ex + 1.5, ey + 0.8)],
                )
            pygame.draw.lines(canvas, PUPIL, False, [at(-0.5, 1.5), at(1.5, 2.8), at(3.5, 1.5)])
            return
        if pose == "hurt":
            for ex, ey in eyes:
                pygame.draw.line(canvas, PUPIL, at(ex - 1.3, ey - 1.3), at(ex + 1.3, ey + 1.3))
                pygame.draw.line(canvas, PUPIL, at(ex - 1.3, ey + 1.3), at(ex + 1.3, ey - 1.3))
            pygame.draw.circle(canvas, PUPIL, at(1.5, 2.2), 1)
            return
        if pose == "bored":
            self._draw_bored_face(canvas, at, eyes)
            return
        if self._blinking(worm) and not scared:
            for ex, ey in eyes:
                pygame.draw.line(canvas, PUPIL, at(ex - 1.6, ey), at(ex + 1.6, ey))
        else:
            white = 2.9 if scared else 2.3
            pupil = 0.8 if scared else 1.1
            for ex, ey in eyes:
                pygame.draw.circle(canvas, EYE_WHITE, at(ex, ey), white)
                pygame.draw.circle(canvas, PUPIL, at(ex + look[0] * 1.0, ey + look[1] * 1.0), pupil)
        if self.angry(worm) and not scared:
            for ex, ey in eyes:  # frowning brows
                pygame.draw.line(canvas, OUTLINE, at(ex - 1.8, ey - 3.4), at(ex + 1.6, ey - 2.2), 1)
            self.drawn_poses.add("angry")
        if scared:
            mouth = 1.8 if falling else 1.3
            pygame.draw.circle(canvas, PUPIL, at(1.2, 2.4), mouth, 1)  # "o" mouth
        else:
            pygame.draw.line(canvas, OUTLINE, at(0.0, 2.0), at(2.6, 2.0))

    def _draw_bored_face(self, canvas: pygame.Surface, at, eyes) -> None:  # type: ignore[no-untyped-def]
        """Half-closed eyes and a yawn every few seconds; later the sunglasses come out."""
        bored = self.bored_time()
        if bored > SHADES_AFTER:
            pygame.draw.line(canvas, SHADES, at(-3.2, -2.8), at(4.6, -2.4), 1)
            for ex, ey in eyes:
                pygame.draw.ellipse(canvas, SHADES, pygame.Rect(*at(ex - 1.9, ey - 1.3), 4, 3))
        else:
            for ex, ey in eyes:
                pygame.draw.circle(canvas, EYE_WHITE, at(ex, ey + 0.4), 1.8)
                pygame.draw.line(canvas, OUTLINE, at(ex - 1.8, ey - 0.2), at(ex + 1.8, ey - 0.2), 2)
        yawning = (bored % 3.0) < 1.0
        if yawning:
            pygame.draw.ellipse(canvas, PUPIL, pygame.Rect(*at(0.4, 1.0), 3, 4))
        else:
            pygame.draw.line(canvas, OUTLINE, at(0.0, 2.0), at(2.6, 2.0))
