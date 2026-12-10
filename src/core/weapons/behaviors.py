"""Behavior building blocks. A weapon = definition data + one behavior from this registry."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.core import dmath
from src.core.constants import GIRDER_REACH, MAX_SHOT_SPEED, TOOL_ANGLES, WORM_RADIUS
from src.core.entities import ClusterSpec, MapObject, ObjectKind, Projectile, Worm, WormState
from src.core.events import MeleeHit, Teleported, Tracer, WormDied
from src.core.weapons.definitions import WeaponDef
from src.core.weapons.registry import register_behavior

if TYPE_CHECKING:
    from src.core.world import World


@dataclass
class FireContext:
    world: "World"
    shooter: Worm
    weapon: WeaponDef
    facing: int
    aim: float
    power: float = 1.0  # charge 0..1 for CHARGED weapons
    target_x: float | None = None
    strength: float = 1.0  # damage multiplier from the scheme
    target_y: float | None = None
    fuse: float | None = None  # chosen fuse (s) for weapons with an adjustable fuse
    bounce_low: bool = False  # chosen low bounce for weapons with an adjustable fuse
    rotation: int = 0  # girder rotation step (0 .. TOOL_ANGLES - 1)

    @classmethod
    def for_worm(
        cls,
        world: "World",
        worm: Worm,
        weapon: WeaponDef,
        power: float = 1.0,
        target_x: float | None = None,
        strength: float = 1.0,
        **options: object,
    ) -> "FireContext":
        return cls(world, worm, weapon, worm.facing, worm.aim, power, target_x, strength, **options)  # type: ignore[arg-type]

    def direction(self) -> tuple[float, float]:
        return (dmath.cos(self.aim) * self.facing, -dmath.sin(self.aim))

    def damage(self, base: float) -> int:
        return max(0, round(base * self.strength))


class Behavior:
    def fire(self, ctx: FireContext) -> bool:
        """Use the weapon; False means it could not be used (invalid target): no turn spent."""
        raise NotImplementedError

    def preview(self, ctx: FireContext) -> list[Projectile]:
        """Projectiles `fire` would launch, without adding them (used by the AI)."""
        return []


@register_behavior("ballistic")
class Ballistic(Behavior):
    """A single projectile thrown along the aim line; impact or fuse detonation."""

    def preview(self, ctx: FireContext) -> list[Projectile]:
        w = ctx.weapon
        dx, dy = ctx.direction()
        speed = max(0.05, min(1.0, ctx.power)) * MAX_SHOT_SPEED
        offset = WORM_RADIUS + 4
        fuse, bounce = w.param("fuse"), w.param("bounce")
        if w.param("adjustable") and fuse is not None:
            fuse = ctx.fuse if ctx.fuse is not None else fuse
            if ctx.bounce_low and bounce is not None:
                bounce = round(bounce * LOW_BOUNCE, 3)
        return [
            Projectile(
                w.key,
                x=ctx.shooter.x + dx * offset,
                y=ctx.shooter.y + dy * offset,
                vx=dx * speed,
                vy=dy * speed,
                explosion_radius=w.param("radius", 40),
                damage=ctx.damage(w.param("damage", 50)),
                wind_factor=w.param("wind", 0.0),
                fuse=fuse,
                bounce=bounce,
                owner=ctx.shooter,
                cluster=_cluster_spec(ctx),
            )
        ]

    def fire(self, ctx: FireContext) -> bool:
        for projectile in self.preview(ctx):
            ctx.world.add_projectile(projectile)
        return True


LOW_BOUNCE = 0.4  # factor on the bounce of adjustable weapons when "-" was chosen


def _cluster_spec(ctx: FireContext) -> ClusterSpec | None:
    w = ctx.weapon
    count = w.param("children", 0)
    if not count:
        return None
    return ClusterSpec(
        count=count,
        radius=w.param("child_radius", 20),
        damage=ctx.damage(w.param("child_damage", 20)),
        speed=w.param("child_speed", 220),
        fuse=w.param("child_fuse"),
        bounce=w.param("child_bounce"),
        spread=w.param("child_spread", 1.3),
    )


@register_behavior("cluster")
class Cluster(Ballistic):
    """Ballistic projectile that releases child bomblets when it detonates."""


@register_behavior("homing")
class Homing(Ballistic):
    """Ballistic launch, then the missile steers towards the chosen target point."""

    def preview(self, ctx: FireContext) -> list[Projectile]:
        projectiles = super().preview(ctx)
        if ctx.target_x is not None and ctx.target_y is not None:
            for projectile in projectiles:
                projectile.homing_target = (ctx.target_x, ctx.target_y)
        return projectiles


@register_behavior("hitscan")
class Hitscan(Behavior):
    """Instant shot along the aim line with a small explosion at the hit point."""

    def fire(self, ctx: FireContext) -> None:
        w = ctx.weapon
        dx, dy = ctx.direction()
        start = (ctx.shooter.x + dx * (WORM_RADIUS + 2), ctx.shooter.y + dy * (WORM_RADIUS + 2))
        x, y, hit = ctx.world.trace_line(start, (dx, dy), w.param("range", 700), ctx.shooter)
        ctx.world.bus.emit(Tracer(start[0], start[1], x, y))
        if hit:
            ctx.world.explode(
                x,
                y,
                w.param("radius", 14),
                ctx.damage(w.param("damage", 25)),
                source=w.key,
                attacker=ctx.shooter,
            )
        return True


@register_behavior("airstrike")
class Airstrike(Behavior):
    """A row of missiles dropped from above onto a chosen x position."""

    def preview(self, ctx: FireContext) -> list[Projectile]:
        w = ctx.weapon
        target_x = ctx.target_x if ctx.target_x is not None else ctx.shooter.x
        direction = 1 if target_x >= ctx.shooter.x else -1
        count = w.param("missiles", 5)
        spacing = w.param("spacing", 26)
        missiles = []
        for i in range(count):
            offset = (i - (count - 1) / 2) * spacing
            missiles.append(
                Projectile(
                    w.key,
                    x=target_x + offset - direction * 60,
                    y=-60 - i * 18,
                    vx=direction * 90,
                    vy=220,
                    explosion_radius=w.param("radius", 30),
                    damage=ctx.damage(w.param("damage", 30)),
                    wind_factor=w.param("wind", 0.0),
                    owner=ctx.shooter,
                )
            )
        return missiles

    def fire(self, ctx: FireContext) -> bool:
        for projectile in self.preview(ctx):
            ctx.world.add_projectile(projectile)
        return True


@register_behavior("multi_shot")
class MultiShot(Behavior):
    """A burst of bullets (Uzi): small blasts with little knockback, fanned slightly."""

    def fire(self, ctx: FireContext) -> bool:
        w = ctx.weapon
        world = ctx.world
        bullets = w.param("bullets", 10)
        spread = w.param("spread", 0.12)
        for i in range(bullets):
            offset = (((i * 5) % bullets) / max(1, bullets - 1) - 0.5) * spread
            angle = ctx.aim + offset
            dx, dy = dmath.cos(angle) * ctx.facing, -dmath.sin(angle)
            start = (ctx.shooter.x + dx * (WORM_RADIUS + 2), ctx.shooter.y + dy * (WORM_RADIUS + 2))
            x, y, hit = world.trace_line(start, (dx, dy), w.param("range", 600), ctx.shooter)
            world.bus.emit(Tracer(start[0], start[1], x, y))
            if hit:
                world.explode(
                    x,
                    y,
                    w.param("radius", 5),
                    ctx.damage(w.param("damage", 5)),
                    knockback=w.param("knockback", 0.12),
                    source=w.key,
                    attacker=ctx.shooter,
                )
        return True


def _melee_targets(ctx: FireContext, reach: float) -> list[Worm | MapObject]:
    """Worms and objects in a half-disc of `reach` in front of the shooter."""
    shooter = ctx.shooter
    found: list[Worm | MapObject] = []
    for body in [*ctx.world.worms, *ctx.world.objects]:
        if body is shooter or not body.alive:
            continue
        dx, dy = body.x - shooter.x, body.y - shooter.y
        if dx * ctx.facing < -2 or dx * dx + dy * dy > reach * reach:
            continue
        found.append(body)
    return found


@register_behavior("melee")
class Melee(Behavior):
    """Fire punch / baseball bat: hits everything right in front of the worm with an impulse.

    params: reach, damage, impulse, angle (fixed launch angle; None = the aim angle),
    lift (upward speed of the shooter, fire punch).
    """

    def fire(self, ctx: FireContext) -> bool:
        w = ctx.weapon
        world = ctx.world
        angle = w.param("angle")
        angle = ctx.aim if angle is None else angle
        impulse = w.param("impulse", 400)
        hits = _melee_targets(ctx, w.param("reach", 22))
        for body in hits:
            body.wake()
            body.vx = dmath.cos(angle) * ctx.facing * impulse / body.mass
            body.vy = -dmath.sin(angle) * impulse / body.mass
            if isinstance(body, Worm):
                world.damage_worm(body, ctx.damage(w.param("damage", 30)), w.key, ctx.shooter)
                body.grounded = False
                body.set_state(WormState.FALL)
            elif body.kind == ObjectKind.BARREL:
                body.hp -= 1  # bats move barrels, they do not set them off
        lift = w.param("lift", 0.0)
        if lift:
            shooter = ctx.shooter
            shooter.vy = -lift
            shooter.vx = 0.0
            shooter.grounded = False
            shooter.set_state(WormState.HIGH_JUMP)
        px = ctx.shooter.x + ctx.facing * 12
        world.bus.emit(MeleeHit(px, ctx.shooter.y, len(hits)))
        return True


@register_behavior("placed")
class Placed(Behavior):
    """Dropped in front of the worm: dynamite (fuse projectile) or a mine (map object)."""

    def preview(self, ctx: FireContext) -> list[Projectile]:
        w = ctx.weapon
        if w.param("object") == "mine":
            return []
        return [
            Projectile(
                w.key,
                x=ctx.shooter.x + ctx.facing * 6,
                y=ctx.shooter.y,
                vx=ctx.facing * 35.0,
                vy=-40.0,
                explosion_radius=w.param("radius", 70),
                damage=ctx.damage(w.param("damage", 75)),
                fuse=w.param("fuse", 5.0),
                bounce=w.param("bounce", 0.1),
                owner=ctx.shooter,
            )
        ]

    def fire(self, ctx: FireContext) -> bool:
        if ctx.weapon.param("object") == "mine":
            mine = ctx.world.lay_mine(ctx.shooter.x + ctx.facing * 6, ctx.shooter.y, ctx.shooter)
            mine.vx, mine.vy = ctx.facing * 35.0, -40.0
            return True
        for projectile in self.preview(ctx):
            ctx.world.add_projectile(projectile)
        return True


@register_behavior("teleport")
class Teleport(Behavior):
    """Move the worm to a free spot of the map."""

    def fire(self, ctx: FireContext) -> bool:
        x, y = ctx.target_x, ctx.target_y
        if x is None or y is None or not ctx.world.can_stand(x, y):
            return False
        worm = ctx.shooter
        ctx.world.bus.emit(Teleported(worm, worm.x, worm.y, x, y))
        worm.x, worm.y = x, y
        worm.vx = worm.vy = 0.0
        worm.grounded = False
        worm.set_state(WormState.FALL)
        return True


def girder_segment(
    x: float, y: float, rotation: int, length: float
) -> tuple[float, float, float, float]:
    angle = dmath.PI * (rotation % TOOL_ANGLES) / TOOL_ANGLES
    hx, hy = dmath.cos(angle) * length / 2, dmath.sin(angle) * length / 2
    return (x - hx, y - hy, x + hx, y + hy)


def girder_fits(ctx: FireContext) -> bool:
    x, y = ctx.target_x, ctx.target_y
    if x is None or y is None:
        return False
    shooter = ctx.shooter
    if (x - shooter.x) ** 2 + (y - shooter.y) ** 2 > GIRDER_REACH * GIRDER_REACH:
        return False
    w = ctx.weapon
    thickness = w.param("thickness", 7)
    x0, y0, x1, y1 = girder_segment(x, y, ctx.rotation, w.param("length", 70))
    world = ctx.world
    if not (0 <= min(x0, x1) and max(x0, x1) < world.terrain.width and max(y0, y1) > 0):
        return False
    for worm in world.worms:
        if not worm.alive:
            continue
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((worm.x - x0) * dx + (worm.y - y0) * dy) / (dx * dx + dy * dy)))
        ex, ey = worm.x - (x0 + t * dx), worm.y - (y0 + t * dy)
        if ex * ex + ey * ey < (worm.radius + thickness / 2 + 1) ** 2:
            return False
    return world.terrain.segment_is_free(x0, y0, x1, y1, thickness)


@register_behavior("girder")
class Girder(Behavior):
    """Build an indestructible beam at the target point (rotatable)."""

    def fire(self, ctx: FireContext) -> bool:
        if not girder_fits(ctx):
            return False
        assert ctx.target_x is not None and ctx.target_y is not None
        w = ctx.weapon
        x0, y0, x1, y1 = girder_segment(
            ctx.target_x, ctx.target_y, ctx.rotation, w.param("length", 70)
        )
        ctx.world.terrain.fill_segment(x0, y0, x1, y1, w.param("thickness", 7))
        return True


@register_behavior("parachute")
class Parachute(Behavior):
    """Open (or arm) a parachute: slow descent, drifts with the wind, no fall damage."""

    def fire(self, ctx: FireContext) -> bool:
        ctx.shooter.parachute = True
        return True


@register_behavior("rope")
class NinjaRope(Behavior):
    """Shoot the rope along the aim; it sticks to solid ground (can be fired again in the air)."""

    def fire(self, ctx: FireContext) -> bool:
        from src.core import tools

        return tools.shoot_rope(ctx.world, ctx.shooter, ctx.aim, ctx.facing)


@register_behavior("bungee")
class Bungee(Behavior):
    """Arm the bungee: the next time the worm leaves the ground, an elastic cord catches it."""

    def fire(self, ctx: FireContext) -> bool:
        ctx.shooter.bungee = True
        return True


@register_behavior("jetpack")
class Jetpack(Behavior):
    """Switch the jetpack on (fuel for a few seconds of thrust) or off again."""

    def fire(self, ctx: FireContext) -> bool:
        from src.core import tools

        worm = ctx.shooter
        if worm.jetpack > 0:
            worm.jetpack = 0.0  # switching off costs nothing
            return False
        worm.jetpack = tools.JETPACK_FUEL
        if worm.grounded:
            worm.grounded = False
            worm.vy = -90.0
            worm.set_state(WormState.FALL)
        return True


@register_behavior("dig")
class DigTool(Behavior):
    """Blowtorch, drill, jackhammer: the worm tunnels through the ground for a few seconds."""

    def fire(self, ctx: FireContext) -> bool:
        from src.core import tools

        if not ctx.shooter.grounded and ctx.weapon.param("tool") != "bohrer":
            return False
        tools.start_dig(ctx.shooter, ctx.weapon.param("tool"), ctx.aim, ctx.facing)
        return True


@register_behavior("modifier")
class TurnModifier(Behavior):
    """Turn modifiers are applied by the match (they change rules, not the world)."""

    def fire(self, ctx: FireContext) -> bool:
        return True


# ------------------------------------------------------------- Phase 7 actors
@register_behavior("actor")
class SpawnActor(Behavior):
    """Launch an actor from the worm (walkers, fliers, mole, bees, balloon, gravity, piano).

    params["actor"] holds the actor kind and its settings; "count" > 1 spawns a swarm.
    """

    def preview(self, ctx: FireContext) -> list[Projectile]:
        """AI stand-ins: straight fliers as a fast shell, the piano as a falling bomb."""
        w = ctx.weapon
        spec = w.param("actor", {})
        if spec.get("kind") == "piano" and ctx.target_x is not None:
            return [
                Projectile(
                    w.key,
                    x=ctx.target_x,
                    y=-60.0,
                    vy=spec.get("speed", 420),
                    explosion_radius=spec.get("blast", 30),
                    damage=ctx.damage(spec.get("damage", 30)),
                    owner=ctx.shooter,
                )
            ]
        return []

    def fire(self, ctx: FireContext) -> bool:
        from src.core.actors import Actor

        w = ctx.weapon
        spec = dict(w.param("actor", {}))
        kind = spec.pop("kind")
        count = spec.pop("count", 1)
        shooter = ctx.shooter
        dx, dy = ctx.direction()
        base_angle = dmath.atan2(dy, dx)
        offset = WORM_RADIUS + 4
        fields = {k: spec.pop(k) for k in ("radius", "blast", "life") if k in spec}
        damage = ctx.damage(spec.pop("damage", 0))
        for i in range(count):
            x, y = shooter.x + dx * offset, shooter.y + dy * offset
            if kind == "walker" or kind == "mole":
                x, y = shooter.x + ctx.facing * offset, shooter.y - 2
            elif kind == "piano":
                if ctx.target_x is None:
                    return False
                x, y = ctx.target_x, -40.0
            elif kind in ("balloon", "gravity"):
                x, y = shooter.x, shooter.y - 14
            angle = base_angle + (i - (count - 1) / 2) * spec.get("spread", 0.0)
            data = dict(spec)
            data["phase"] = i * 1.7
            if kind == "balloon":
                data["height"] = shooter.y - spec.get("rise", 140)
            ctx.world.add_actor(
                Actor(
                    kind,
                    x,
                    y,
                    owner=shooter,
                    weapon_key=w.key,
                    damage=damage,
                    facing=ctx.facing,
                    angle=angle,
                    fuel=spec.get("fuel", 0.0),
                    controllable=bool(spec.get("controllable", False)),
                    steerable=bool(spec.get("steerable", False)),
                    data=data,
                    **fields,
                )
            )
        if kind == "kamikaze":  # the worm becomes the missile
            shooter.hp = 0
            shooter.alive = False
            shooter.set_state(WormState.DEAD)
            ctx.world.bus.emit(WormDied(shooter, shooter.x, shooter.y, w.key, shooter))
        return True


@register_behavior("wand")
class TransformWand(Behavior):
    """Verwandlungsstab: the first worm along the aim turns into a frog for its next turn."""

    def fire(self, ctx: FireContext) -> bool:
        w = ctx.weapon
        dx, dy = ctx.direction()
        start = (ctx.shooter.x + dx * (WORM_RADIUS + 2), ctx.shooter.y + dy * (WORM_RADIUS + 2))
        x, y, hit = ctx.world.trace_line(start, (dx, dy), w.param("range", 300), ctx.shooter)
        ctx.world.bus.emit(Tracer(start[0], start[1], x, y))
        if hit:
            for worm in ctx.world.worms:
                if worm.alive and (worm.x - x) ** 2 + (worm.y - y) ** 2 <= (WORM_RADIUS + 4) ** 2:
                    worm.frog = True
                    break
        return True
