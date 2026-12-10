"""Actors (Phase 7): weapons that act on their own after launch.

Walkers (Sprengschaf, Wanderkuchen, Hüpf-Häschen), steerable fliers (Raketen-Schaf, Kamikaze),
the Maulwurfbombe, the bee swarm and the crazy area effects (black hole, disco ball, gas cloud,
magnet, piano, balloon bomb, reversed gravity).

Pure Python on top of the terrain queries, deterministic (dmath, the world's RNG), the same for
both kernel backends. The world updates them after the projectiles; a match waits for them.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from src.core import dmath
from src.core.constants import WORM_RADIUS
from src.core.entities import Projectile, Worm, WormState
from src.core.events import Splash

if TYPE_CHECKING:
    from src.core.world import World

WALKER_STEP = 6  # px a walker climbs without jumping
WORM_CONTACT = WORM_RADIUS + 3


@dataclass(eq=False)
class Actor:
    kind: str
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    owner: Worm | None = None
    weapon_key: str = ""
    radius: float = 6.0
    blast: float = 0.0  # explosion radius at the end (0 = none)
    damage: int = 0
    life: float = 8.0  # seconds until it goes off by itself
    facing: int = 1
    controllable: bool = False  # fire key sets it off
    steerable: bool = False  # left/right steer it
    angle: float = 0.0
    fuel: float = 0.0
    age: float = 0.0
    alive: bool = True
    grounded: bool = False
    triggered: bool = False
    input_x: int = 0
    data: dict[str, Any] = field(default_factory=dict)

    def trigger(self) -> None:
        if self.controllable:
            self.triggered = True


# ------------------------------------------------------------------ helpers
def _blocked(world: "World", x: float, y: float, radius: float) -> bool:
    return world.terrain.circle_collides(x, y, radius)


def _gone(world: "World", actor: Actor) -> bool:
    """Water or out of the world: the actor sinks without exploding."""
    if actor.y - actor.radius > world.water_level:
        actor.alive = False
        world.bus.emit(Splash(actor.x, world.water_level))
        return True
    if actor.x < -80 or actor.x > world.terrain.width + 80 or actor.y > world.terrain.height + 80:
        actor.alive = False
        return True
    return False


def _go_off(world: "World", actor: Actor) -> None:
    actor.alive = False
    if actor.blast > 0:
        world.explode(
            actor.x,
            actor.y,
            actor.blast,
            actor.damage,
            source=actor.weapon_key,
            attacker=actor.owner,
        )


def _enemies(world: "World", actor: Actor) -> list[Worm]:
    team = actor.owner.team_index if actor.owner is not None else -1
    return [w for w in world.worms if w.alive and w.team_index != team]


def _touching_worm(
    world: "World", x: float, y: float, reach: float, skip: Worm | None = None
) -> Worm | None:
    for worm in world.worms:
        if worm is skip or not worm.alive:
            continue
        if (worm.x - x) ** 2 + (worm.y - y) ** 2 <= reach * reach:
            return worm
    return None


def _lift(worm: Worm) -> None:
    if worm.grounded:
        worm.grounded = False
        worm.set_state(WormState.FALL)


def _move_walker(world: "World", actor: Actor, dt: float) -> None:
    """Gravity, walking with small steps up, jumping over walls (pure: no world changes)."""
    r = actor.radius
    actor.vy += world.gravity * dt
    if actor.grounded:
        actor.vx = actor.facing * actor.data["speed"]
        if actor.data.get("hop"):
            actor.vy = -actor.data["jump"]
            actor.grounded = False
    # horizontal
    nx = actor.x + actor.vx * dt
    if _blocked(world, nx, actor.y, r):
        for step in range(1, WALKER_STEP + 1):
            if not _blocked(world, nx, actor.y - step, r):
                actor.x, actor.y = nx, actor.y - step
                break
        else:
            if actor.grounded:
                actor.vy = -actor.data["jump"]  # wall: jump over it
                actor.grounded = False
                actor.data["bumps"] = actor.data.get("bumps", 0) + 1
                if actor.data["bumps"] >= 4:  # stuck: turn around
                    actor.facing = -actor.facing
                    actor.data["bumps"] = 0
    else:
        actor.x = nx
    # vertical
    ny = actor.y + actor.vy * dt
    if _blocked(world, actor.x, ny, r):
        if actor.vy > 0:
            actor.grounded = True
            for _ in range(8):  # settle on the surface
                if not _blocked(world, actor.x, actor.y + 1, r):
                    actor.y += 1
                else:
                    break
        actor.vy = 0.0
    else:
        actor.y = ny
        if actor.vy > 0 and actor.grounded and not _blocked(world, actor.x, actor.y + 2, r):
            actor.grounded = False
    if actor.grounded and not _blocked(world, actor.x, actor.y + 2, r):
        actor.grounded = False  # walked off a ledge


# ------------------------------------------------------------------- kinds
def _walker(world: "World", actor: Actor, dt: float) -> None:
    _move_walker(world, actor, dt)
    if _gone(world, actor):
        return
    reach = actor.radius + WORM_CONTACT
    bumped = any(
        (w.x - actor.x) ** 2 + (w.y - actor.y) ** 2 <= reach * reach for w in _enemies(world, actor)
    )
    if bumped or actor.triggered or actor.age >= actor.life:  # walkers go off at enemies
        _go_off(world, actor)


def _flier(world: "World", actor: Actor, dt: float) -> None:
    """Raketen-Schaf: flies at constant speed while it has fuel, steered left/right."""
    if actor.fuel > 0:
        actor.fuel -= dt
        actor.angle += actor.input_x * actor.data["turn"] * dt
        speed = actor.data["speed"]
        actor.vx = dmath.cos(actor.angle) * speed
        actor.vy = dmath.sin(actor.angle) * speed
    else:
        actor.vy += world.gravity * dt
    actor.input_x = 0
    steps = max(1, math.ceil(math.sqrt(actor.vx**2 + actor.vy**2) * dt / 3))
    for _ in range(steps):
        actor.x += actor.vx * dt / steps
        actor.y += actor.vy * dt / steps
        own = actor.owner if actor.age < 0.6 else None  # do not hit the shooter at launch
        hit = _blocked(world, actor.x, actor.y, actor.radius) or _touching_worm(
            world, actor.x, actor.y, actor.radius + WORM_CONTACT, own
        )
        if hit:
            _go_off(world, actor)
            return
    if _gone(world, actor):
        return
    if actor.triggered or actor.age >= actor.life:
        _go_off(world, actor)


def _kamikaze(world: "World", actor: Actor, dt: float) -> None:
    """The worm itself flies straight along the aim; hurts worms it passes, explodes on impact."""
    speed = actor.data["speed"]
    vx, vy = dmath.cos(actor.angle) * speed, dmath.sin(actor.angle) * speed
    steps = max(1, math.ceil(speed * dt / 3))
    hit: set[int] = actor.data.setdefault("hit", set())
    for _ in range(steps):
        actor.x += vx * dt / steps
        actor.y += vy * dt / steps
        for worm in world.worms:
            reach = actor.radius + WORM_CONTACT
            near = (worm.x - actor.x) ** 2 + (worm.y - actor.y) ** 2 <= reach * reach
            if worm.alive and near and id(worm) not in hit:
                hit.add(id(worm))
                world.damage_worm(worm, actor.data["pass_damage"], actor.weapon_key, actor.owner)
                worm.vx, worm.vy = vx * 0.6, -200.0
                _lift(worm)
        if _blocked(world, actor.x, actor.y, actor.radius):
            _go_off(world, actor)
            return
    if not _gone(world, actor) and actor.age >= actor.life:
        _go_off(world, actor)


def _mole(world: "World", actor: Actor, dt: float) -> None:
    """Maulwurfbombe: falls, then digs diagonally down through the ground until it goes off."""
    r = actor.radius
    if not _blocked(world, actor.x, actor.y + r * 0.5, r):
        actor.vy += world.gravity * dt
        actor.y += actor.vy * dt
        actor.x += actor.facing * 20 * dt
    else:
        actor.vy = 0.0
        speed = actor.data["speed"]
        actor.x += actor.facing * speed * 0.6 * dt
        actor.y += speed * 0.8 * dt
        if not world.scheme.terrain.indestructible:
            world.terrain.carve_circle(actor.x, actor.y, r + 2)
    if _gone(world, actor):
        return
    if actor.triggered or actor.age >= actor.life:
        _go_off(world, actor)


def _bee(world: "World", actor: Actor, dt: float) -> None:
    """One bee: flies out along the aim, then hunts the nearest enemy with a wobble."""
    speed = actor.data["speed"]
    if actor.age > 0.4:
        enemies = _enemies(world, actor)
        if enemies:
            target = min(enemies, key=lambda w: (w.x - actor.x) ** 2 + (w.y - actor.y) ** 2)
            desired = dmath.atan2(target.y - actor.y, target.x - actor.x)
            desired += 0.5 * dmath.sin(actor.age * 9 + actor.data["phase"])
            turn = (desired - actor.angle + dmath.PI) % dmath.TWO_PI - dmath.PI
            limit = actor.data["turn"] * dt
            actor.angle += max(-limit, min(limit, turn))
    actor.vx, actor.vy = dmath.cos(actor.angle) * speed, dmath.sin(actor.angle) * speed
    actor.x += actor.vx * dt
    actor.y += actor.vy * dt
    if _blocked(world, actor.x, actor.y, actor.radius):
        actor.alive = False
        return
    for worm in _enemies(world, actor):
        if (worm.x - actor.x) ** 2 + (worm.y - actor.y) ** 2 <= WORM_CONTACT**2:
            world.damage_worm(worm, actor.damage, actor.weapon_key, actor.owner)
            worm.vx += actor.vx * 0.25
            actor.alive = False
            return
    if not _gone(world, actor) and actor.age >= actor.life:
        actor.alive = False


def _blackhole(world: "World", actor: Actor, dt: float) -> None:
    """Pulls worms and objects in, then collapses with a blast."""
    reach = actor.data["reach"]
    pull = actor.data["pull"]
    bodies: list[Any] = [w for w in world.worms if w.alive] + [o for o in world.objects if o.alive]
    for body in bodies:
        dx, dy = actor.x - body.x, actor.y - body.y
        distance = math.sqrt(dx * dx + dy * dy)
        if 4 < distance < reach:
            strength = pull * (1 - distance / reach) * dt
            body.vx += dx / distance * strength
            body.vy += dy / distance * strength - world.gravity * dt * 0.5
            if isinstance(body, Worm):
                if body.grounded:
                    body.vy = min(body.vy, -140.0)  # sucked off the ground
                _lift(body)
            elif body.asleep:
                body.asleep = False
                body.vy = min(body.vy, -100.0)
    if actor.age >= actor.life:
        _go_off(world, actor)


def _disco(world: "World", actor: Actor, dt: float) -> None:
    """Disco ball: every half second, light beams make visible worms dance (small damage)."""
    tick = actor.data.get("tick", 0.0) - dt
    if tick <= 0:
        tick = 0.5
        reach = actor.data["reach"]
        for worm in world.worms:
            if not worm.alive:
                continue
            dx, dy = worm.x - actor.x, worm.y - actor.y
            near = dx * dx + dy * dy <= reach * reach
            if near and world.terrain.segment_is_free(actor.x, actor.y, worm.x, worm.y, 1):
                world.damage_worm(worm, actor.data["beam_damage"], actor.weapon_key, actor.owner)
                worm.vy = -150.0
                worm.vx = 40.0 if worm.x > actor.x else -40.0
                _lift(worm)
    actor.data["tick"] = tick
    if actor.age >= actor.life:
        _go_off(world, actor)


def _gas(world: "World", actor: Actor, dt: float) -> None:
    """Poison cloud drifting with the wind: damage ticks for worms inside."""
    actor.x += world.wind * 15 * dt
    actor.y -= 3 * dt
    tick = actor.data.get("tick", 0.0) - dt
    if tick <= 0:
        tick = 0.5
        for worm in world.worms:
            if worm.alive and (worm.x - actor.x) ** 2 + (worm.y - actor.y) ** 2 <= actor.radius**2:
                world.damage_worm(worm, actor.data["tick_damage"], actor.weapon_key, actor.owner)
    actor.data["tick"] = tick
    if actor.age >= actor.life:
        actor.alive = False


def _magnet(world: "World", actor: Actor, dt: float) -> None:
    """Pulls mines, barrels and crates towards itself."""
    reach = actor.data["reach"]
    for obj in world.objects:
        if not obj.alive:
            continue
        dx, dy = actor.x - obj.x, actor.y - obj.y
        distance = math.sqrt(dx * dx + dy * dy)
        if 12 < distance < reach:
            if obj.asleep:
                obj.asleep = False
                obj.vy = min(obj.vy, -100.0)  # lifted off the ground
            obj.vx += dx / distance * actor.data["pull"] * dt
            obj.vy += dy / distance * actor.data["pull"] * dt - world.gravity * dt * 0.7
    if actor.age >= actor.life:
        actor.alive = False


def _piano(world: "World", actor: Actor, dt: float) -> None:
    """Falls from the sky and smashes through the ground with several blasts."""
    actor.y += actor.data["speed"] * dt
    hits = actor.data.get("hits", 0)
    cooling = actor.data.get("cool", 0.0) - dt
    actor.data["cool"] = cooling
    touching = _blocked(world, actor.x, actor.y, actor.radius) or _touching_worm(
        world, actor.x, actor.y, actor.radius + WORM_CONTACT
    )
    if touching and cooling <= 0:
        world.explode(
            actor.x,
            actor.y,
            actor.blast,
            actor.damage,
            source=actor.weapon_key,
            attacker=actor.owner,
        )
        actor.data["hits"] = hits = hits + 1
        actor.data["cool"] = 0.12
        if hits >= actor.data["blasts"]:
            actor.alive = False
            return
    _gone(world, actor)


def _balloon(world: "World", actor: Actor, dt: float) -> None:
    """Rises, drifts with the wind, then drops its bomb (or when the fire key is pressed)."""
    top = actor.data["height"]
    if actor.y > top:
        actor.y -= 90 * dt
    actor.x += (actor.facing * 30 + world.wind * 90) * dt
    if actor.triggered or actor.age >= actor.life:
        actor.alive = False
        world.add_projectile(
            Projectile(
                actor.weapon_key,
                x=actor.x,
                y=actor.y + 12,
                vx=0.0,
                vy=60.0,
                explosion_radius=actor.blast,
                damage=actor.damage,
                owner=actor.owner,
            )
        )


def _gravity(world: "World", actor: Actor, dt: float) -> None:
    """Reversed gravity for a moment: everything floats up, then falls back down."""
    if "saved" not in actor.data:
        actor.data["saved"] = world.gravity
        world.gravity = -abs(world.gravity) * actor.data["factor"]
        for worm in world.worms:
            if worm.alive:
                _lift(worm)
                worm.vy = -60.0
        for obj in world.objects:
            obj.asleep = False
    if actor.age >= actor.life:
        world.gravity = actor.data["saved"]
        actor.alive = False


UPDATERS: dict[str, Callable[["World", Actor, float], None]] = {
    "walker": _walker,
    "flier": _flier,
    "kamikaze": _kamikaze,
    "mole": _mole,
    "bee": _bee,
    "blackhole": _blackhole,
    "disco": _disco,
    "gas": _gas,
    "magnet": _magnet,
    "piano": _piano,
    "balloon": _balloon,
    "gravity": _gravity,
}


def update_actors(world: "World", dt: float) -> None:
    for actor in list(world.actors):
        if actor.alive:
            actor.age += dt
            UPDATERS[actor.kind](world, actor, dt)
    world.actors = [a for a in world.actors if a.alive]


# ----------------------------------------------------------- AI dry run
def simulate_walker(
    world: "World", actor: Actor, targets: list[Worm], dt: float = 1 / 30
) -> tuple[float, float] | None:
    """Where a walker first comes within reach of one of `targets` (no world changes)."""
    probe = Actor(
        actor.kind,
        actor.x,
        actor.y,
        radius=actor.radius,
        facing=actor.facing,
        data=dict(actor.data),
    )
    reach = probe.radius + WORM_CONTACT + 4
    t = 0.0
    while t < actor.life:
        _move_walker(world, probe, dt)
        t += dt
        if probe.y - probe.radius > world.water_level:
            return None
        for worm in targets:
            if (worm.x - probe.x) ** 2 + (worm.y - probe.y) ** 2 <= reach * reach:
                return probe.x, probe.y
    return probe.x, probe.y
