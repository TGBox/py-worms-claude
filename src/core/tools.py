"""Tools with their own physics (Phase 6): ninja rope, bungee, jetpack and digging tools.

All of it runs in Python on top of the (native or Python) terrain queries, so both physics
backends produce identical results. Player input arrives as per-tick intents on the worm
(`tool_input_x`, `tool_input_y`), set by the recorded match commands `move` and `aim`.
"""

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.core import dmath
from src.core.constants import WORM_RADIUS
from src.core.entities import Worm, WormState

if TYPE_CHECKING:
    from src.core.world import World

ROPE_MAX = 330.0  # px
ROPE_MIN = 18.0
ROPE_REEL = 150.0  # px / s when shortening or lengthening
ROPE_SWING = 420.0  # px / s^2 tangential push
ROPE_MAX_SPEED = 900.0
BUNGEE_REST = 40.0
BUNGEE_STIFFNESS = 80.0  # 1 / s^2
BUNGEE_DAMPING = 3.0
JETPACK_FUEL = 5.0  # seconds of thrust
JETPACK_UP = 950.0  # px / s^2 (gravity 600 included in the balance)
JETPACK_SIDE = 520.0
JETPACK_MAX_SPEED = 260.0


@dataclass
class Rope:
    anchor_x: float
    anchor_y: float
    length: float
    elastic: bool = False  # bungee: a spring instead of a rigid rope

    def distance(self, worm: Worm) -> float:
        dx, dy = worm.x - self.anchor_x, worm.y - self.anchor_y
        return math.sqrt(dx * dx + dy * dy)


@dataclass
class Dig:
    kind: str  # "loetlampe" | "bohrer" | "presslufthammer"
    time: float
    dx: float
    dy: float
    speed: float
    radius: float
    damage: int
    progress: float = 0.0
    hit: frozenset[int] = frozenset()  # ids of worms already hurt


# ------------------------------------------------------------------------- rope
def shoot_rope(world: "World", worm: Worm, angle: float, facing: int) -> bool:
    """Fire the rope along the aim; attach where it hits solid ground."""
    dx, dy = dmath.cos(angle) * facing, -dmath.sin(angle)
    x, y = worm.x, worm.y
    terrain = world.terrain
    for step in range(1, int(ROPE_MAX / 2)):
        px, py = x + dx * 2 * step, y + dy * 2 * step
        if terrain.is_solid(px, py):
            length = max(ROPE_MIN, math.sqrt((px - x) ** 2 + (py - y) ** 2))
            worm.rope = Rope(px, py, length)
            worm.grounded = False
            worm.set_state(WormState.ROPE)
            return True
    return False


def release(worm: Worm) -> None:
    if worm.rope is not None:
        worm.rope = None
        worm.set_state(WormState.FALL)
        worm.grounded = False


def _move_with_collision(world: "World", worm: Worm, nx: float, ny: float) -> bool:
    """Move towards (nx, ny) in small steps; False (and stopped) on contact."""
    dx, dy = nx - worm.x, ny - worm.y
    steps = max(1, math.ceil(max(abs(dx), abs(dy))))
    sx, sy = dx / steps, dy / steps
    for _ in range(steps):
        tx, ty = worm.x + sx, worm.y + sy
        if world.worm_collides(worm, tx, ty):
            return False
        worm.x, worm.y = tx, ty
    return True


def update_rope(world: "World", worm: Worm, dt: float) -> None:
    rope = worm.rope
    assert rope is not None
    if not rope.elastic and not world.terrain.is_solid(rope.anchor_x, rope.anchor_y):
        release(worm)  # the anchor was blown away
        return
    ox, oy = worm.x, worm.y
    worm.vy += world.gravity * dt
    ax, ay = worm.x - rope.anchor_x, worm.y - rope.anchor_y
    distance = math.sqrt(ax * ax + ay * ay) or 1.0
    if rope.elastic:
        stretch = distance - rope.length
        if stretch > 0:
            pull = BUNGEE_STIFFNESS * stretch
            worm.vx -= ax / distance * pull * dt
            worm.vy -= ay / distance * pull * dt
            worm.vx -= worm.vx * BUNGEE_DAMPING * dt
            worm.vy -= worm.vy * BUNGEE_DAMPING * dt
    else:
        tangent_x, tangent_y = -ay / distance, ax / distance
        if tangent_x < 0:  # "right" always pushes towards +x
            tangent_x, tangent_y = -tangent_x, -tangent_y
        if worm.tool_input_x:
            push = ROPE_SWING * worm.tool_input_x * dt
            worm.vx += tangent_x * push
            worm.vy += tangent_y * push
        if worm.tool_input_y:
            rope.length = max(ROPE_MIN, min(ROPE_MAX, rope.length - worm.tool_input_y))
    speed = math.sqrt(worm.vx * worm.vx + worm.vy * worm.vy)
    if speed > ROPE_MAX_SPEED:
        worm.vx *= ROPE_MAX_SPEED / speed
        worm.vy *= ROPE_MAX_SPEED / speed
    nx, ny = worm.x + worm.vx * dt, worm.y + worm.vy * dt
    if not rope.elastic:
        bx, by = nx - rope.anchor_x, ny - rope.anchor_y
        reach = math.sqrt(bx * bx + by * by) or 1.0
        if reach > rope.length:  # taut: project back onto the circle
            nx = rope.anchor_x + bx / reach * rope.length
            ny = rope.anchor_y + by / reach * rope.length
    if _move_with_collision(world, worm, nx, ny):
        worm.vx, worm.vy = (worm.x - ox) / dt, (worm.y - oy) / dt
    else:
        worm.vx *= -0.3
        worm.vy *= -0.3
    worm.tool_input_x = 0
    worm.tool_input_y = 0.0
    world._check_out_of_world(worm)


# ---------------------------------------------------------------------- jetpack
def jetpack_thrust(world: "World", worm: Worm, dt: float) -> None:
    """Apply the jetpack before the normal airborne integration (fuel burns while thrusting)."""
    up = worm.tool_input_y > 0
    side = worm.tool_input_x
    if up or side:
        worm.jetpack -= dt
        if up:
            worm.vy -= JETPACK_UP * dt
        worm.vx += side * JETPACK_SIDE * dt
        worm.facing = side or worm.facing
        speed = math.sqrt(worm.vx * worm.vx + worm.vy * worm.vy)
        if speed > JETPACK_MAX_SPEED:
            worm.vx *= JETPACK_MAX_SPEED / speed
            worm.vy *= JETPACK_MAX_SPEED / speed
        if worm.jetpack <= 0:
            worm.jetpack = 0.0
    worm.tool_input_x = 0
    worm.tool_input_y = 0.0


# --------------------------------------------------------------------- digging
def start_dig(worm: Worm, kind: str, angle: float, facing: int) -> None:
    if kind == "presslufthammer":
        dig = Dig(kind, 3.0, 0.0, 1.0, 26.0, WORM_RADIUS + 3, 15)
    elif kind == "bohrer":
        dig = Dig(kind, 3.0, dmath.cos(angle) * facing, -dmath.sin(angle), 32.0, WORM_RADIUS + 2, 0)
    else:  # loetlampe: nearly horizontal, burns worms in the way
        slope = max(-0.5, min(0.5, angle))
        dig = Dig(
            kind, 3.0, dmath.cos(slope) * facing, -dmath.sin(slope), 45.0, WORM_RADIUS + 3, 15
        )
    worm.digging = dig
    worm.set_state(WormState.WALK)


def update_dig(world: "World", worm: Worm, dt: float) -> None:
    dig = worm.digging
    assert dig is not None
    dig.time -= dt
    dig.progress += dig.speed * dt
    while dig.progress >= 1.0 and dig.time > 0:
        dig.progress -= 1.0
        nx, ny = worm.x + dig.dx, worm.y + dig.dy
        world.terrain.carve_circle(nx + dig.dx * 2, ny + dig.dy * 2, dig.radius)
        if world.terrain.circle_collides(nx, ny, worm.radius):
            dig.time = 0.0  # hard material: the tool cannot get through
            break
        worm.x, worm.y = nx, ny
        _dig_hits(world, worm, dig)
    if dig.time <= 0 or not 0 < worm.x < world.terrain.width:
        worm.digging = None
        worm.grounded = False
        worm.set_state(WormState.FALL)
    world._check_out_of_world(worm)


def _dig_hits(world: "World", worm: Worm, dig: Dig) -> None:
    if not dig.damage:
        return
    reach = dig.radius + WORM_RADIUS + 2
    for other in world.worms:
        if other is worm or not other.alive or id(other) in dig.hit:
            continue
        if (other.x - worm.x) ** 2 + (other.y - worm.y) ** 2 <= reach * reach:
            dig.hit = dig.hit | {id(other)}
            world.damage_worm(other, dig.damage, dig.kind, worm)
            if dig.kind == "presslufthammer":  # shock wave throws neighbours up
                other.vy = -260.0
                other.vx = 140.0 if other.x > worm.x else -140.0
                other.grounded = False
                other.set_state(WormState.FALL)


def update_tools(world: "World", worm: Worm, dt: float) -> bool:
    """Tool physics for one worm; True when it replaced the normal worm update."""
    if worm.digging is not None:
        worm.state_time += dt
        update_dig(world, worm, dt)
        return True
    if worm.rope is not None:
        worm.state_time += dt
        update_rope(world, worm, dt)
        return True
    return False
