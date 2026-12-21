"""Computer opponent: searches shots using the weapons' AI hints and the real physics."""

import math
import random
from collections.abc import Generator
from dataclasses import dataclass, replace

from src.core import ai_profiles, ai_tools, dmath, native
from src.core.actors import Actor, simulate_walker
from src.core.constants import AIM_MAX, AIM_MIN, AIM_SPEED, CHARGE_TIME, SIM_DT, WORM_RADIUS
from src.core.entities import JumpKind, ObjectKind, Projectile, Worm, WormState
from src.core.match import Match, Phase
from src.core.weapons import (
    AIKind,
    AimMode,
    FireContext,
    WeaponDef,
    all_weapons,
    get_behavior,
    get_weapon,
)
from src.core.world import World, steer_projectile, step_projectile

SIM_MAX_TIME = 5.0
AIM_STEPS = [round(AIM_MIN + 0.1 * i, 2) for i in range(int((AIM_MAX - AIM_MIN) / 0.1) + 1)]
POWER_STEPS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
ALLY_PENALTY = 1.5
KILL_BONUS = 40.0
RESERVE_THRESHOLD = 40.0  # reserve weapons only when nothing else scores this well
DEFAULT_THINK_STEPS = 40  # candidate evaluations per frame (deterministic, unlike a time budget)

# Movement planning (walk/jump to a better firing position before shooting)
MOVE_RANGE = 160  # px explored to each side
MOVE_SAMPLE = 16  # px between candidate positions
MOVE_MIN_GAIN = 12.0  # required score improvement to bother moving
MOVE_COST = 0.03  # score penalty per px travelled
MOVE_MIN_TURN_TIME = 15.0  # do not start moving with less turn time left
MOVE_MAX_SIM_STEPS = 420  # enough for MOVE_RANGE at crawling speed
COARSE_AIMS = AIM_STEPS[::2]
COARSE_POWERS = [0.45, 0.65, 0.85, 1.0]

HOMING_AIMS = [0.5, 0.9, 1.3]
HOMING_POWERS = [0.55, 0.8]
MELEE_BONUS = 1.25  # knockback is worth more than its damage
BARREL_VALUE = 0.7  # share of a barrel explosion's value credited to the shot that sets it off
WEAPON_JITTER = 0.12  # per-turn random preference per weapon (variety, deterministic stream)
GOAL_SCORE = 60.0  # bonus for hitting a mission target (Phase 9)
RETREAT_DANGER = 120.0  # px: the AI walks away from fused explosives closer than this
ESCAPE_JUMPS = (("forward", False), ("backflip", True), ("high", False))
# Hit chance (plan 2, B.2.5): planned shots are rated as if they landed exactly, but aim noise
# and misjudged wind make far ballistic shots miss more often than instant ones.
TYPICAL_SPEED = 320.0  # px/s: average projectile speed for flight-time estimates
MIN_HIT_CHANCE = 0.35
MELEE_AIMS = (0.25, 0.55, 0.85)  # launch angles tried for bats (fixed-angle melee uses its own)
FLING_TIME = 3.0  # s simulated after a melee hit (water, fall damage)
STEER_TOLERANCE = 0.05  # rad: a steered flier keeps its course within this angle
COLLAPSE_PROBES = ((-100.0, 16.0), (-60.0, 16.0), (60.0, 16.0), (100.0, 16.0), (0.0, 44.0))
COLLAPSE_PROBE_RADIUS = 30
COLLAPSE_BONUS = 25.0  # an enemy whose ground falls away (experte only)
CHEAP_SCORERS = ("wand", "mole", "balloon", "kamikaze")  # geometric: fine for move planning


@dataclass
class Brain:
    """How one AI team thinks: difficulty level, personality and its revenge target."""

    profile: ai_profiles.AIProfile
    traits: ai_profiles.Personality
    revenge: Worm | None = None


@dataclass
class ShotPlan:
    weapon_key: str
    facing: int
    aim: float
    power: float = 1.0
    target_x: float | None = None
    score: float = -math.inf
    target_y: float | None = None


def simulate_projectiles(world: World, projectiles: list[Projectile]) -> list[tuple[float, float]]:
    """Dry-run projectiles and return their detonation points (lost ones are skipped)."""
    live = world.hit_targets()
    kernel = native.kernel
    homing = any(p.homing_target is not None for p in projectiles)
    if kernel is not None and projectiles and not homing:
        return _simulate_native(kernel, world, live, projectiles)
    impacts = []
    for projectile in projectiles:
        elapsed = 0.0
        while elapsed < SIM_MAX_TIME:
            if projectile.homing_target is not None:
                steer_projectile(projectile, world, SIM_DT)
            result = step_projectile(projectile, world, live, SIM_DT)
            if result == "explode":
                impacts.append((projectile.x, projectile.y))
                break
            if result == "gone":
                break
            elapsed += SIM_DT
    return impacts


def _simulate_native(
    kernel: object, world: World, live: list, projectiles: list[Projectile]
) -> list[tuple[float, float]]:
    """Same as the Python loop above, in a single kernel call."""
    terrain = world.terrain
    owners = {id(w): i for i, w in enumerate(live)}
    flat: list[float] = []
    for projectile in projectiles:
        flat += native.pack_projectile(projectile, owners.get(id(projectile.owner), -1))
    states = native.scratch.fill("simulate", flat)
    worms = native.scratch.fill("simulate_worms", [v for w in live for v in (w.x, w.y)])
    out = native.scratch.get("simulate_out", 3 * len(projectiles))
    kernel.wk_simulate(  # type: ignore[attr-defined]
        terrain.address,
        terrain.width,
        terrain.height,
        states,
        len(projectiles),
        world.wind,
        world.wind_acceleration,
        world.gravity,
        SIM_DT,
        world.water_level,
        worms,
        len(live),
        SIM_MAX_TIME,
        out,
    )
    impacts = []
    for slot, projectile in enumerate(projectiles):
        native.unpack_projectile(projectile, states, slot * native.P_LEN)
        if out[slot * 3] == 1.0:
            impacts.append((out[slot * 3 + 1], out[slot * 3 + 2]))
    return impacts


def simulate_shot(
    world: World,
    shooter: Worm,
    weapon: WeaponDef,
    facing: int,
    aim: float,
    power: float,
    target_x: float | None = None,
    **options: object,
) -> tuple[float, float] | None:
    """Detonation point of the first projectile a shot would launch (None if lost)."""
    context = FireContext(world, shooter, weapon, facing, aim, power, target_x, **options)  # type: ignore[arg-type]
    impacts = simulate_projectiles(world, get_behavior(weapon.behavior).preview(context))
    return impacts[0] if impacts else None


def score_explosion(
    world: World,
    team_index: int,
    x: float,
    y: float,
    radius: float,
    damage: float,
    moved: tuple[Worm, float, float] | None = None,
    chain: bool = True,
    ignore: Worm | None = None,
    ally_factor: float = 1.0,
    kill_factor: float = 1.0,
    self_worm: Worm | None = None,
    self_factor: float = 1.0,
) -> float:
    """Expected value of an explosion for the given team (enemy damage minus own damage).

    `moved` evaluates as if one worm (the shooter) stood somewhere else; `ignore` leaves one
    worm out (a shooter that walks away from its dynamite). Barrels the blast sets off count
    with a share of their own explosion's value.
    """
    score = 0.0
    nearest_enemy = math.inf
    reach = radius + WORM_RADIUS
    for worm in world.worms:
        if not worm.alive or worm is ignore:
            continue
        wx, wy = (moved[1], moved[2]) if moved and moved[0] is worm else (worm.x, worm.y)
        distance = math.hypot(wx - x, wy - y)
        enemy = worm.team_index != team_index
        if enemy:
            nearest_enemy = min(nearest_enemy, distance)
        if distance >= reach:
            continue
        dealt = damage * min(1.0, (reach - distance) / radius)
        value = dealt + (KILL_BONUS * kill_factor if dealt >= worm.hp else 0.0)
        own = self_factor if worm is self_worm else 1.0
        score += value if enemy else -ALLY_PENALTY * ally_factor * own * value
    if chain:
        for obj in world.objects:
            if not obj.alive or obj.kind != ObjectKind.BARREL:
                continue
            if math.hypot(obj.x - x, obj.y - y) < radius * 0.5 + obj.radius:
                score += BARREL_VALUE * score_explosion(
                    world,
                    team_index,
                    obj.x,
                    obj.y,
                    52.0,
                    40.0,
                    moved,
                    chain=False,
                    ally_factor=ally_factor,
                    kill_factor=kill_factor,
                    self_worm=self_worm,
                    self_factor=self_factor,
                )
    # Tie-breaker: prefer shots that land close to an enemy.
    return score - min(nearest_enemy, 2000) * 0.01


def has_line_of_sight(
    world: World, x0: float, y0: float, x1: float, y1: float, clearance: float = 0.0
) -> bool:
    """Free straight line; `clearance` > 0 also checks both sides (flying bodies have a size)."""
    distance = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(distance / 3))
    nx, ny = (-(y1 - y0) / distance, (x1 - x0) / distance) if distance else (0.0, 0.0)
    offsets = (0.0, clearance, -clearance) if clearance else (0.0,)
    for i in range(1, steps):
        t = i / steps
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        for offset in offsets:
            if world.terrain.is_solid(x + nx * offset, y + ny * offset):
                return False
    return True


def hit_chance(
    world: World,
    level: "ai_profiles.AIProfile | None",
    kind: AIKind,
    distance: float,
    radius: float,
    spread: float = 0.0,
) -> float:
    """Share of the planned value a shot is expected to bring (1.0 = always lands as planned).

    Instant shots (DIRECT) only suffer from aim noise; ballistic ones also from power noise and
    the wind the AI misjudges. `spread`: cone of multi-shot weapons (rad), which forgives aim
    errors. Melee, placed, homing and walking weapons count as certain.
    """
    if level is None:
        return 1.0
    if kind == AIKind.DIRECT:
        error = distance * level.noise
    elif kind in (AIKind.SIMULATE, AIKind.TARGET_POINT):
        flight = distance / TYPICAL_SPEED
        drift = 0.5 * abs(world.wind) * world.wind_acceleration * flight * flight
        error = distance * 2.0 * level.noise + drift * (1.0 - level.wind_knowledge)
    else:
        return 1.0
    target = radius + WORM_RADIUS + spread * distance * 0.25  # a cone forgives a little
    return max(MIN_HIT_CHANCE, min(1.0, target / (target + error)))


def fling_outcome(
    world: World, worm: Worm, weapon: WeaponDef, facing: int, aim: float
) -> tuple[bool, int]:
    """(drowned, fall damage) of a worm hit by a melee weapon, simulated without side effects."""
    angle = weapon.param("angle")
    angle = aim if angle is None else angle
    impulse = weapon.param("impulse", 400)
    with world.look_ahead(worm):
        worm.vx = dmath.cos(angle) * facing * impulse / worm.mass
        worm.vy = -dmath.sin(angle) * impulse / worm.mass
        worm.grounded = False
        worm.set_state(WormState.FALL)
        for step in range(int(FLING_TIME / SIM_DT)):
            world._update_worm(worm, SIM_DT)
            if not worm.alive or (worm.grounded and step > 2):
                break
        return not worm.alive, world.dry_damage


def collapse_spots(world: World, enemies: list[Worm]) -> list[tuple[float, float]]:
    """Crater points that would cut the ground under an enemy loose (plan 2, 13.7).

    Tries a few points below and beside each enemy: carves temporarily (restoring the grid
    afterwards, nothing is logged) and asks `find_loose` whether the enemy's footing falls.
    """
    mode = world.collapse_override or world.scheme.terrain.collapse
    if mode == "aus" or world.scheme.terrain.indestructible:
        return []
    from src.core.constants import COLLAPSE_MAX_PIXELS, COLLAPSE_SMALL

    limit = COLLAPSE_SMALL if mode == "klein" else COLLAPSE_MAX_PIXELS
    terrain = world.terrain
    width, height = terrain.width, terrain.height
    spots: list[tuple[float, float]] = []
    for enemy in enemies:
        foot_x, foot_y = int(enemy.x), int(enemy.y + WORM_RADIUS + 2)
        if (
            not (0 <= foot_x < width and 0 <= foot_y < height)
            or not terrain.data[foot_y * width + foot_x]
        ):
            continue
        for dx, dy in COLLAPSE_PROBES:
            cx, cy = enemy.x + dx, enemy.y + dy
            x0, x1 = max(0, int(cx) - COLLAPSE_PROBE_RADIUS - 1), min(width, int(cx) + 32)
            y0, y1 = max(0, int(cy) - COLLAPSE_PROBE_RADIUS - 1), min(height, int(cy) + 32)
            saved = [bytes(terrain.data[y * width + x0 : y * width + x1]) for y in range(y0, y1)]
            terrain._set_circle(cx, cy, COLLAPSE_PROBE_RADIUS, 0)
            try:
                ring = COLLAPSE_PROBE_RADIUS + 2
                seeds = [
                    (
                        int(cx + dmath.cos(a / 8 * dmath.TWO_PI) * ring),
                        int(cy + dmath.sin(a / 8 * dmath.TWO_PI) * ring),
                    )
                    for a in range(8)
                ]
                foot = foot_y * width + foot_x
                if any(foot in chunk for chunk in terrain.find_loose(seeds, limit)):
                    spots.append((cx, cy))
            finally:
                for row, line in zip(range(y0, y1), saved):
                    terrain.data[row * width + x0 : row * width + x1] = line
    return spots


def weapon_value(weapon: WeaponDef, strength: float) -> tuple[float, float]:
    """(radius, damage) the AI scores a weapon with (cluster weapons use their AI estimate)."""
    radius = weapon.param("ai_radius", weapon.param("radius", 30))
    damage = weapon.param("ai_damage", weapon.param("damage", 30)) * strength
    return radius, damage


def plan_turn(
    match: Match,
    aim_steps: list[float] = AIM_STEPS,
    power_steps: list[float] = POWER_STEPS,
    charged_only: bool = False,
    shooter: Worm | None = None,
    only: str | None = None,
    jitter: dict[str, float] | None = None,
    brain: "Brain | None" = None,
) -> Generator[None, None, ShotPlan]:
    """Search for the best shot; yields after each candidate so work spreads over frames.

    `charged_only` gives a cheap estimate used to compare positions (charged artillery with
    coarse steps plus the instant close-range weapons); `shooter` may be a stand-in copy of the
    active worm at another position; `only` restricts the search to one weapon (second shot);
    `jitter` multiplies weapon scores (per-turn preferences for variety); `brain` applies a
    difficulty level and a personality (None: full strength, neutral).
    """
    world = match.world
    real = match.active_worm
    shooter = shooter or real
    moved = (real, shooter.x, shooter.y) if shooter is not real else None
    team_index = shooter.team_index
    enemies = [w for w in world.worms if w.alive and w.team_index != team_index]
    goals = list(getattr(match, "ai_goals", {}).get(team_index, ()))  # mission targets
    level = brain.profile if brain else None
    traits = brain.traits if brain else ai_profiles.personality("ausgewogen")
    revenge = brain.revenge if brain else None
    if level is not None:
        if aim_steps is AIM_STEPS:
            aim_steps = list(level.aims)
        if power_steps is POWER_STEPS:
            power_steps = list(level.powers)
        if level.nearest_only and enemies:
            enemies = [min(enemies, key=lambda e: math.hypot(e.x - shooter.x, e.y - shooter.y))]
    expert = level is not None and level.key == "experte" and not charged_only
    spots = collapse_spots(world, enemies) if expert else []
    ally_factor = level.ally_penalty / 1.5 if level else 1.0
    kill_factor = level.kill_bonus if level else 1.0
    wind_factor = level.wind_knowledge if level else 1.0

    def sim(_world: World, projectiles: list[Projectile]) -> list[tuple[float, float]]:
        """Simulate with the wind the AI believes in (weaker levels misjudge it)."""
        wind = world.wind
        world.wind = wind * wind_factor
        try:
            return simulate_projectiles(world, projectiles)
        finally:
            world.wind = wind

    def rate(
        x: float,
        y: float,
        radius: float,
        damage: float,
        moved: tuple[Worm, float, float] | None = None,
        ignore: Worm | None = None,
    ) -> float:
        score = score_explosion(
            world,
            team_index,
            x,
            y,
            radius,
            damage,
            moved,
            ignore=ignore,
            ally_factor=ally_factor,
            kill_factor=kill_factor,
            self_worm=real,
            self_factor=traits.self_penalty,
        )
        for gx, gy in goals:  # a mission target (object to destroy) inside the blast
            if math.hypot(gx - x, gy - y) < radius + 6:
                score = max(score, 0.0) + GOAL_SCORE
        for sx, sy in spots:  # the blast cuts the ground under an enemy loose (13.7)
            if radius >= COLLAPSE_PROBE_RADIUS * 0.8 and math.hypot(sx - x, sy - y) < radius * 0.5:
                score = max(score, 0.0) + COLLAPSE_BONUS
                break
        if score <= 0:
            return score
        if traits.barrel_bonus != 1.0 and any(
            o.alive and o.kind != ObjectKind.CRATE and math.hypot(o.x - x, o.y - y) < radius + 20
            for o in world.objects
        ):
            score *= traits.barrel_bonus
        if traits.cluster_bonus != 1.0 and weapon.behavior == "cluster":
            score *= traits.cluster_bonus
        if traits.keep_distance and math.hypot(x - shooter.x, y - shooter.y) < traits.keep_distance:
            score *= 0.7
        near = revenge is not None and revenge.alive
        if near and math.hypot(revenge.x - x, revenge.y - y) < radius + WORM_RADIUS:  # type: ignore[union-attr]
            score *= traits.revenge_bonus
        if weapon.ai is not None and weapon.ai.kind in (AIKind.MELEE, AIKind.PLACED):
            score *= traits.close_bonus
        if weapon.key in ai_profiles.FIRE_WEAPONS:
            score *= traits.special_bonus
        if damage >= ai_profiles.HEAVY_DAMAGE:
            score *= traits.heavy_bonus
        return score

    fallback = next((w for w in all_weapons() if match.is_available(w)), all_weapons()[0])
    best = ShotPlan(fallback.key, shooter.facing, 0.6, 0.6)
    if not enemies and not goals:
        return best
    points = [(e.x, e.y) for e in enemies] + goals
    facings = sorted({1 if x >= shooter.x else -1 for x, _ in points}) or [shooter.facing]
    tool_kinds = (AIKind.REPOSITION, AIKind.MODIFIER)  # planned by ai_tools, not as shots
    usable = [
        w
        for w in all_weapons()
        if w.ai is not None and w.ai.kind not in tool_kinds and match.is_available(w)
    ]
    if level is not None:
        usable = [w for w in usable if level.knows(w)]
    if only is not None:
        usable = [w for w in usable if w.key == only]
    if charged_only and only is None:
        # Plain ballistic weapons stand in for all artillery (same flight paths, cheap).
        cheap = (AIKind.MELEE, AIKind.PLACED)
        usable = [
            w
            for w in usable
            if (
                w.aim == AimMode.CHARGED
                and w.behavior == "ballistic"
                and w.ai is not None
                and w.ai.kind == AIKind.SIMULATE
            )
            or (w.ai is not None and w.ai.kind in cheap)
        ]
    # Reserve weapons are considered last, once the normal options are known.
    usable.sort(key=lambda w: w.ai.reserve if w.ai else False)
    options = {"fuse": float(match.fuse), "bounce_low": match.bounce_low}
    flights: dict[tuple[object, ...], tuple[float, float] | None] = {}

    def consider(plan: ShotPlan) -> None:
        nonlocal best
        factor = jitter.get(plan.weapon_key, 1.0) if jitter else 1.0
        plan.score = plan.score * factor if plan.score > 0 else plan.score
        if plan.score > best.score:
            best = plan

    for weapon in usable:
        assert weapon.ai is not None
        kind = weapon.ai.kind
        strength = match.scheme.weapon(weapon.key).power
        if weapon.ai.reserve and best.score >= RESERVE_THRESHOLD:
            continue
        radius, damage = weapon_value(weapon, strength)

        if kind == AIKind.SIMULATE and weapon.aim == AimMode.CHARGED:
            behavior = get_behavior(weapon.behavior)
            for facing in facings:
                for aim in aim_steps:
                    for power in power_steps:
                        context = FireContext(
                            world,
                            shooter,
                            weapon,
                            facing,
                            aim,
                            power,
                            None,
                            strength,
                            **options,  # type: ignore[arg-type]
                        )
                        (first, *_) = behavior.preview(context)
                        # Weapons with the same flight (bazooka/mortar) share one simulation.
                        flight = (facing, aim, power, first.wind_factor, first.fuse, first.bounce)
                        if flight not in flights:
                            impacts = sim(world, [first])
                            flights[flight] = impacts[0] if impacts else None
                            yield None
                        impact = flights[flight]
                        if impact is None:
                            continue
                        score = rate(*impact, radius, damage, moved)
                        if score > 0:
                            far = math.hypot(impact[0] - shooter.x, impact[1] - shooter.y)
                            score *= hit_chance(world, level, kind, far, radius)
                        consider(ShotPlan(weapon.key, facing, aim, power, score=score))

        elif kind == AIKind.HOMING:
            for enemy in enemies:
                facing = 1 if enemy.x >= shooter.x else -1
                for aim in HOMING_AIMS:
                    for power in HOMING_POWERS:
                        context = FireContext(
                            world,
                            shooter,
                            weapon,
                            facing,
                            aim,
                            power,
                            enemy.x,
                            strength,
                            target_y=enemy.y,
                        )
                        projectiles = get_behavior(weapon.behavior).preview(context)
                        impacts = sim(world, projectiles)
                        yield None
                        if not impacts:
                            continue
                        score = rate(*impacts[0], radius, damage, moved)
                        plan = ShotPlan(weapon.key, facing, aim, power, enemy.x, score, enemy.y)
                        consider(plan)

        elif kind == AIKind.DIRECT:
            for enemy in enemies:
                dx, dy = enemy.x - shooter.x, enemy.y - shooter.y
                if math.hypot(dx, dy) > weapon.param("range", 700) * 0.9 or abs(dx) < 1:
                    continue
                facing = 1 if dx > 0 else -1
                aim = math.atan2(-dy, abs(dx))
                if not AIM_MIN <= aim <= AIM_MAX:
                    continue
                yield None
                # Fliers (rocket sheep, bees) have a body: they must not graze the ground.
                body = (
                    weapon.param("actor", {}).get("radius", 0) if weapon.behavior == "actor" else 0
                )
                clearance = body + 2 if body else 0.0
                if not has_line_of_sight(
                    world, shooter.x, shooter.y, enemy.x, enemy.y - clearance, clearance
                ):
                    continue
                shots = weapon.shots_per_turn
                score = shots * rate(enemy.x, enemy.y, radius, damage, moved)
                if score > 0:
                    spread = weapon.param("spread", 0.0)
                    score *= hit_chance(world, level, kind, math.hypot(dx, dy), radius, spread)
                consider(ShotPlan(weapon.key, facing, aim, score=score))

        elif kind == AIKind.MELEE:
            yield None
            reach = weapon.param("reach", 22) + 2
            aims = MELEE_AIMS if weapon.aim == AimMode.ANGLE else (shooter.aim,)
            for facing in facings:
                hits = [
                    w
                    for w in world.worms
                    if w.alive
                    and w is not real
                    and w is not shooter
                    and (w.x - shooter.x) * facing >= -2
                    and math.hypot(w.x - shooter.x, w.y - shooter.y) <= reach
                ]
                if not hits:
                    continue
                for aim in aims:
                    score = 0.0
                    for worm in hits:
                        # Knockback into the water or off a cliff is the real value of a bat.
                        drowned, fall = fling_outcome(world, worm, weapon, facing, aim)
                        dealt = damage + fall
                        killed = drowned or dealt >= worm.hp
                        kill = KILL_BONUS * kill_factor if killed else 0.0
                        value = (worm.hp if drowned else dealt) * MELEE_BONUS + kill
                        if worm is revenge:
                            value *= traits.revenge_bonus
                        if worm.team_index != team_index:
                            score += value
                        else:
                            score -= ALLY_PENALTY * ally_factor * value
                    score *= traits.close_bonus
                    consider(ShotPlan(weapon.key, facing, aim, score=score))

        elif kind == AIKind.PLACED:
            yield None
            mine = weapon.param("object") == "mine"
            reach = 34.0 if mine else radius
            near = [e for e in enemies if math.hypot(e.x - shooter.x, e.y - shooter.y) <= reach]
            if not near:
                continue
            score = rate(shooter.x, shooter.y, radius, damage, moved, ignore=real)
            if mine:
                score *= 0.7  # the enemy may walk away before it blows
            elif shooter is real:
                escape = escape_distance(match, real)
                if escape < radius * 0.9:
                    continue  # no way out before it blows
            else:
                score *= 0.8  # stand-in position: escape not checked yet
            consider(ShotPlan(weapon.key, shooter.facing, shooter.aim, score=score))

        elif kind == AIKind.WALKER:
            spec = weapon.param("actor", {})
            for facing in facings:
                yield None
                probe = Actor(
                    "walker",
                    shooter.x + facing * (WORM_RADIUS + 4),
                    shooter.y - 2,
                    radius=spec.get("radius", 6),
                    life=spec.get("life", 8.0),
                    facing=facing,
                    data=dict(spec),
                )
                point = simulate_walker(world, probe, enemies)
                if point is None:
                    continue
                score = rate(*point, radius, damage, moved)
                consider(ShotPlan(weapon.key, facing, shooter.aim, score=score))

        elif kind == AIKind.TARGET_POINT:
            for enemy in enemies:
                context = FireContext(
                    world, shooter, weapon, shooter.facing, shooter.aim, 1.0, enemy.x, strength
                )
                projectiles = get_behavior(weapon.behavior).preview(context)
                score = 0.0
                for x, y in sim(world, projectiles):
                    value = 0.5 * rate(x, y, radius, damage)
                    if value > 0:
                        value *= hit_chance(world, level, kind, max(0.0, y), radius)
                    score += value
                yield None
                consider(
                    ShotPlan(weapon.key, shooter.facing, shooter.aim, target_x=enemy.x, score=score)
                )
        elif kind == AIKind.SPECIAL:
            from src.core import ai_scorers

            yield None
            env = ai_scorers.ScoreEnv(
                match,
                world,
                shooter,
                real,
                team_index,
                enemies,
                facings,
                lambda x, y, r, d, moved=moved, ignore=None: rate(x, y, r, d, moved, ignore),
                sim,
                strength,
                options,
                KILL_BONUS * kill_factor,
                ally_factor,
                brain,
            )
            plans = yield from ai_scorers.get_scorer(weapon.ai.scorer)(env, weapon)
            for plan in plans:
                if plan.score > 0:
                    plan.score *= traits.special_bonus  # the pyromaniac loves odd weapons
                consider(plan)
    return best


def escape_distance(match: Match, worm: Worm) -> float:
    """How far the worm gets by walking during the retreat time (best direction)."""
    world = match.world
    steps = int(match.scheme.turn.retreat_time / SIM_DT)
    best = 0.0
    for direction in (-1, 1):
        with world.look_ahead(worm):
            start_x = worm.x
            for _ in range(steps):
                world.walk(worm, direction, SIM_DT)
                world._update_worm(worm, SIM_DT)
                if not worm.alive:
                    break
            if worm.alive:
                best = max(best, math.hypot(worm.x - start_x, 0.0))
    return best


@dataclass
class Route:
    """Movement before shooting: ("walk", target_x) and ("jump", kind) steps."""

    steps: list[tuple[str, float | str]]
    x: float
    y: float
    distance: float


def explore_routes(match: Match, allow_jumps: bool = True) -> list[Route]:
    """Positions the active worm can reach by walking (and one jump over an obstacle).

    Runs the real movement code inside `world.look_ahead`, so nothing changes in the match.
    Synchronous on purpose: the look-ahead must never span a frame.
    """
    world = match.world
    worm = match.active_worm
    routes = [Route([], worm.x, worm.y, 0.0)]
    for direction in (-1, 1):
        with world.look_ahead(worm):
            steps: list[tuple[str, float | str]] = []
            start_x = last_sample = worm.x
            jumped = False
            for _ in range(MOVE_MAX_SIM_STEPS):
                if abs(worm.x - start_x) >= MOVE_RANGE * world.walk_factor:  # fast walk: 2x
                    break
                before = worm.x
                world.walk(worm, direction, SIM_DT)
                world._update_worm(worm, SIM_DT)
                if not worm.grounded:
                    break  # never walk off ledges
                blocked = worm.x == before and worm.walk_progress == 0.0
                if blocked:
                    jump = None if jumped or not allow_jumps else _jump_over(world, worm, direction)
                    if jump is None:
                        break
                    run_up_x, kind = jump
                    steps += [("walk", run_up_x), ("face", direction), ("jump", kind.value)]
                    jumped = True
                    last_sample = worm.x
                    routes.append(Route(list(steps), worm.x, worm.y, abs(worm.x - start_x)))
                elif abs(worm.x - last_sample) >= MOVE_SAMPLE:
                    last_sample = worm.x
                    route_steps = [*steps, ("walk", worm.x)]
                    routes.append(Route(route_steps, worm.x, worm.y, abs(worm.x - start_x)))
    return routes


def _jump_over(world: World, worm: Worm, direction: int) -> tuple[float, JumpKind] | None:
    """Find a run-up distance and jump that lands safely beyond the obstacle in front."""
    for run_up in (0, 12, 24):
        for kind in (JumpKind.FORWARD, JumpKind.HIGH):
            saved = dict(vars(worm))
            damage_before = world.dry_damage
            for _ in range(int(run_up / (55 * SIM_DT)) + 2):
                if abs(worm.x - saved["x"]) >= run_up:
                    break
                world.walk(worm, -direction, SIM_DT)
                world._update_worm(worm, SIM_DT)
            run_up_x = worm.x
            worm.facing = direction
            if worm.grounded:
                world.jump(worm, kind)
                for _ in range(int(3 / SIM_DT)):
                    world._update_worm(worm, SIM_DT)
                    if worm.grounded or not worm.alive:
                        break
            progressed = (worm.x - saved["x"]) * direction > 6
            safe = worm.alive and worm.grounded and world.dry_damage == damage_before
            if safe and progressed:
                return run_up_x, kind
            vars(worm).update(saved)
    return None


def plan_move(
    match: Match,
    allow_jumps: bool = True,
    jitter: dict[str, float] | None = None,
    brain: Brain | None = None,
    only: str | None = None,
) -> Generator[None, None, Route]:
    """Pick the reachable position with the best (coarse) shot, if it is worth the walk.

    `only`: rate the positions with this weapon alone (forced weapon of the balance lab).
    """
    worm = match.active_worm
    routes = explore_routes(match, allow_jumps)
    traits = brain.traits if brain else ai_profiles.personality("ausgewogen")
    crates = [o for o in match.world.objects if o.alive and o.kind == ObjectKind.CRATE]
    yield None
    best_route, best_score = routes[0], -math.inf
    for route in routes:
        stand_in = replace(worm, x=route.x, y=route.y)
        estimate = yield from plan_turn(
            match,
            COARSE_AIMS,
            COARSE_POWERS,
            charged_only=True,
            shooter=stand_in,
            only=only,
            jitter=jitter,
            brain=brain,
        )
        score = estimate.score - MOVE_COST * traits.move_cost * route.distance
        if traits.crate_value and any(
            math.hypot(c.x - route.x, c.y - route.y) < 30 for c in crates if c.asleep
        ):
            score += traits.crate_value
        if route.steps:
            score -= MOVE_MIN_GAIN
        if score > best_score:
            best_route, best_score = route, score
    return best_route


class AIController:
    """Drives the active worm of AI teams through the normal (recorded) match commands.

    Per turn: plan a move (optional) -> walk/jump there -> plan the shot -> aim and fire.
    """

    def __init__(
        self,
        match: Match,
        rng: random.Random | None = None,
        noise: float | None = None,
        use_movement: bool = True,
        use_jumps: bool = True,
        force: str | None = None,
    ) -> None:
        """`noise`, `use_movement`, `use_jumps` override the teams' difficulty levels.

        `force`: weapon key the AI must use whenever it finds a plan for it (balance lab, B.3).
        """
        self.match = match
        self.force = force
        self.rng = rng or match.rng.stream("ai")
        self.noise_override = noise
        self.use_movement = use_movement
        self.use_jumps = use_jumps
        self.think_steps: int | None = None  # None: from the difficulty level
        self.teams: set[int] | None = None  # None: every AI team; else exactly these teams
        self.thinking = False
        self._turn = -1
        self._planner: Generator[None, None, object] | None = None
        self._stage = "idle"  # think_move -> move -> think_shot -> shoot -> done
        self._route: list[tuple[str, float | str]] = []
        self._plan: ShotPlan | None = None
        self._delay = 0.0
        self._stuck = 0.0
        self._last_x = 0.0
        self._jitter: dict[str, float] = {}
        self._retreat_dir = 0
        self._retreat_jumps = 0
        self._tool_used = False
        self._pending: ShotPlan | None = None  # the shot waiting while a tool is planned
        self._runner: ai_tools.ToolRunner | None = None
        self._before_tool: tuple[str, float] | None = None  # (tool, shot score before it)
        self.tool_log: list[tuple[str, float]] = []  # (tool, gain) for the balance lab (B.3)
        self.brain = self.brain_for(match.active_team)

    def brain_for(self, team: object) -> Brain:
        match = self.match
        level = ai_profiles.profile(getattr(team, "difficulty", "mittel"))
        traits = ai_profiles.personality(getattr(team, "personality", "ausgewogen"))
        revenge = (
            match.revenge_target(match.active_worm) if hasattr(match, "revenge_target") else None
        )
        return Brain(level, traits, revenge)

    @property
    def noise(self) -> float:
        return self.brain.profile.noise if self.noise_override is None else self.noise_override

    def update(self, dt: float) -> None:
        match = self.match
        steered = match.active_team.is_ai if self.teams is None else match.team_index in self.teams
        if not steered:
            self.thinking = False
            return
        if match.phase == Phase.RETREAT:
            self.thinking = False
            self._retreat(dt)
            return
        if match.phase != Phase.AIMING:
            self.thinking = False
            return
        if self._turn != match.turn_number:
            self._start_turn()
        if self._stage == "done" and match.shots_left > 0:
            # Multi-shot weapon (shotgun): aim again with the same weapon.
            self._stage = "think_shot"
            self._planner = plan_turn(
                match, only=match.weapon.key, jitter=self._jitter, brain=self.brain
            )
            self.thinking = True
        if self._stage == "think_move":
            route = self._think()
            if route is not None:
                assert isinstance(route, Route)
                self._route = list(route.steps)
                self._stage = "move" if self._route else "think_shot"
                if self._stage == "think_shot":
                    self._planner = self._planned_shot()
                self._last_x, self._stuck = match.active_worm.x, 0.0
        elif self._stage == "move":
            self._move(dt)
        elif self._stage == "think_shot":
            plan = self._think()
            if plan is not None:
                assert isinstance(plan, ShotPlan)
                if self._before_tool is not None:  # shot planned again after a tool
                    key, before = self._before_tool
                    self.tool_log.append((key, max(0.0, plan.score) - max(0.0, before)))
                    self._before_tool = None
                if match.shots_left == 0 and not self._tool_used:
                    # Plan B.2.1: a tool or modifier may come before (or instead of) the shot.
                    self._tool_used = True
                    self._pending = plan
                    self._stage = "think_tool"
                    useful = plan.weapon_key if plan.score > 0 else None
                    self._planner = ai_tools.plan_tools(
                        match, self.brain, plan.score, useful, self._jitter, self._forced_tool()
                    )
                    self.thinking = True
                    return
                self._accept_shot(plan)
        elif self._stage == "think_tool":
            self.thinking = True
            tool = self._think()
            if tool is not None:
                assert isinstance(tool, ai_tools.ToolPlan)
                if tool.action == "none":
                    assert self._pending is not None
                    self._accept_shot(self._pending)
                else:
                    self._runner = ai_tools.ToolRunner(match, tool)
                    self._stage = "tool"
                    assert self._pending is not None
                    if tool.then in ("shot", "move"):
                        self._before_tool = (tool.weapon_key, self._pending.score)
                    else:  # the turn ends or the shot stays: log the expected gain
                        self.tool_log.append((tool.weapon_key, tool.score))
        elif self._stage == "tool":
            assert self._runner is not None
            self._after_tool(self._runner.step(dt))
        elif self._stage == "shoot":
            if self._delay > 0:
                self._delay -= dt
            else:
                self._execute(dt)

    def _start_turn(self) -> None:
        match = self.match
        self._turn = match.turn_number
        self._plan = None
        self._route = []
        self.thinking = True
        self._retreat_dir = 0
        self._retreat_jumps = 0
        self._tool_used = False
        self._pending = None
        self._runner = None
        self._before_tool = None
        if match.active_team.difficulty == "passiv":  # tutorial dummies just wait
            self._stage = "done"
            self.thinking = False
            match.skip_turn()
            return
        self._jitter = {
            w.key: 1.0 + self.rng.uniform(-WEAPON_JITTER, WEAPON_JITTER) for w in all_weapons()
        }
        self.brain = self.brain_for(match.active_team)
        self._plan_movement()

    def _plan_movement(self) -> None:
        """Walk/jump to a better spot first (if the level moves), else plan the shot."""
        match = self.match
        movement = self.brain.profile.movement
        walk = self.use_movement and movement != "nein"
        jumps = self.use_jumps and movement == "springen"
        self.thinking = True
        if walk and match.turn_timer >= MOVE_MIN_TURN_TIME:
            self._stage = "think_move"
            self._planner = plan_move(match, jumps, self._jitter, self.brain, self._forced_shot())
        else:
            self._stage = "think_shot"
            self._planner = self._planned_shot()

    def _planned_shot(self) -> Generator[None, None, ShotPlan]:
        """The shot search; a forced weapon (balance lab) wins whenever it has a plan."""
        match = self.match
        forced = get_weapon(self.force) if self.force else None
        tool_kinds = (AIKind.REPOSITION, AIKind.MODIFIER)
        if forced is not None and forced.ai is not None and forced.ai.kind not in tool_kinds:
            plan = yield from plan_turn(
                match, only=forced.key, jitter=self._jitter, brain=self.brain
            )
            if plan.score > 0:
                return plan
        return (yield from plan_turn(match, jitter=self._jitter, brain=self.brain))

    def _forced_shot(self) -> str | None:
        """The forced weapon if it is a shot the movement planner can rate cheaply."""
        forced = get_weapon(self.force) if self.force else None
        cheap = (AIKind.MELEE, AIKind.PLACED, AIKind.DIRECT, AIKind.SIMULATE)
        if forced is None or forced.ai is None:
            return None
        if forced.ai.kind not in cheap and forced.ai.scorer not in CHEAP_SCORERS:
            return None
        return forced.key if self.match.is_available(forced) else None

    def _forced_tool(self) -> str | None:
        forced = get_weapon(self.force) if self.force else None
        if forced is None or forced.ai is None:
            return None
        return forced.key if forced.ai.kind in (AIKind.REPOSITION, AIKind.MODIFIER) else None

    def _accept_shot(self, plan: ShotPlan) -> None:
        match = self.match
        if plan.score == -math.inf and match.shots_left == 0:
            match.skip_turn()  # nothing useful to do (e.g. only tools allowed)
            self._stage = "done"
            return
        weapon = get_weapon(plan.weapon_key)
        noise = self.noise
        laser = "lasersight" in match.turn_mods and weapon.ai is not None
        if laser and weapon.ai.kind == AIKind.DIRECT:  # type: ignore[union-attr]
            noise = 0.0  # the laser shows exactly where the shot goes
        plan.aim = max(AIM_MIN, min(AIM_MAX, plan.aim + self.rng.gauss(0, noise)))
        plan.power = max(0.1, min(1.0, plan.power + self.rng.gauss(0, noise)))
        self._plan = plan
        self._stage = "shoot"
        self._delay = 0.6
        self.thinking = False

    def _after_tool(self, result: str) -> None:
        """Continue after a tool step: keep the shot, plan it again, move again or stop."""
        if result == "running":
            return
        self._runner = None
        if result == "shoot" and self._pending is not None:
            self._accept_shot(self._pending)
        elif result == "shot":
            self._stage = "think_shot"
            self._planner = self._planned_shot()
            self.thinking = True
        elif result == "move":
            self._plan_movement()
        else:
            self._stage = "done"
            self.thinking = False

    def _think(self) -> object | None:
        assert self._planner is not None
        for _ in range(self.think_steps or self.brain.profile.think_steps):
            try:
                next(self._planner)
            except StopIteration as stop:
                self.thinking = self._stage == "think_move"
                return stop.value
        return None

    def _finish_move(self) -> None:
        self._route = []
        self._stage = "think_shot"
        self._planner = self._planned_shot()
        self.thinking = True

    def _move(self, dt: float) -> None:
        match = self.match
        worm = match.active_worm
        if not self._route or match.turn_timer < MOVE_MIN_TURN_TIME / 2:
            self._finish_move()
            return
        action, value = self._route[0]
        if action == "walk":
            target = float(value)
            if abs(worm.x - target) < 1.0:
                self._route.pop(0)
                return
            match.move(1 if target > worm.x else -1, dt)
            if abs(worm.x - self._last_x) < 1e-6:
                self._stuck += dt
                if self._stuck > 0.6:  # blocked unexpectedly: shoot from here
                    self._finish_move()
            else:
                self._stuck, self._last_x = 0.0, worm.x
        elif action == "face":
            match.face(int(value))
            self._route.pop(0)
        elif action == "jump":
            if worm.grounded and worm.state.value not in ("jump", "high_jump", "backflip"):
                if value == "_landed":
                    self._route.pop(0)
                    return
                match.jump(str(value))
                self._route[0] = ("jump", "_landed")
            elif not worm.alive:
                self._finish_move()

    def _execute(self, dt: float) -> None:
        match = self.match
        plan = self._plan
        assert plan is not None
        worm = match.active_worm
        match.select_weapon_key(plan.weapon_key)
        weapon = match.weapon
        if weapon.aim == AimMode.TARGET_POINT and plan.target_x is not None:
            match.fire_at(plan.target_x, plan.target_y)
            self._stage = "done"
            return
        if worm.facing != plan.facing:
            match.face(plan.facing)
            return
        if weapon.needs_target and match.target is None and plan.target_x is not None:
            match.set_target(plan.target_x, plan.target_y if plan.target_y is not None else 0.0)
        if weapon.aim == AimMode.NONE:
            match.fire_direct()
            self._stage = "done"
            return
        difference = plan.aim - worm.aim
        if abs(difference) > 1e-9:
            step = math.copysign(min(abs(difference), AIM_SPEED * dt), difference)
            match.aim(step)
            return
        if weapon.aim in (AimMode.ANGLE, AimMode.NONE):
            match.fire_direct()
            self._stage = "done"
        elif not match.charging:
            match.start_charge()
        elif match.power + 0.5 * SIM_DT / CHARGE_TIME >= plan.power:
            match.release_charge()  # the charge frame closest to the planned power
            self._stage = "done"

    def _steer(self, actor: Actor) -> None:
        """Turn a steerable flier towards the nearest enemy (it explodes on contact)."""
        match = self.match
        worm = match.active_worm
        enemies = [w for w in match.world.worms if w.alive and w.team_index != worm.team_index]
        if not enemies:
            return
        target = min(enemies, key=lambda e: math.hypot(e.x - actor.x, e.y - actor.y))
        if math.hypot(target.x - actor.x, target.y - actor.y) < actor.blast * 0.6:
            match.trigger()  # close enough: go off before circling past the target
            return
        wanted = math.atan2(target.y - actor.y, target.x - actor.x)
        difference = (wanted - actor.angle + math.pi) % (2 * math.pi) - math.pi
        if abs(difference) > STEER_TOLERANCE:
            match.move(1 if difference > 0 else -1, SIM_DT)

    def _retreat(self, dt: float) -> None:
        """After the shot: walk (and once jump) away from fused explosives nearby."""
        match = self.match
        world = match.world
        worm = match.active_worm
        if not worm.alive:
            return
        actor = match.controlled_actor
        if actor is not None and actor.steerable:
            self._steer(actor)  # rocket sheep: fly towards the nearest enemy
            return
        if actor is not None and not actor.steerable:
            reach = actor.radius + WORM_RADIUS + 6
            near = [w for w in world.worms if w.alive and w.team_index != worm.team_index]
            if any(math.hypot(w.x - actor.x, w.y - actor.y) <= reach for w in near):
                match.trigger()  # the sheep reached an enemy
            elif actor.kind == "balloon" and any(
                abs(w.x - actor.x) < actor.blast * 0.4 and w.y > actor.y for w in near
            ):
                match.trigger()  # the balloon floats above an enemy: drop the bomb
        dangers = [(p.x, p.y) for p in world.projectiles if p.fuse is not None]
        dangers += [(a.x, a.y) for a in world.actors if a.blast > 0]
        dangers += [
            (o.x, o.y) for o in world.objects if o.alive and o.kind == ObjectKind.MINE and not o.dud
        ]
        danger = RETREAT_DANGER * self.brain.traits.retreat
        close = [(x, y) for x, y in dangers if math.hypot(x - worm.x, y - worm.y) < danger]
        if not close:
            return
        if self._retreat_dir == 0:
            x, _ = min(close, key=lambda d: math.hypot(d[0] - worm.x, d[1] - worm.y))
            self._retreat_dir = 1 if worm.x >= x else -1
            self._last_x, self._stuck = worm.x, 0.0
        if not worm.grounded:
            return
        before = worm.x
        match.move(self._retreat_dir, dt)
        if abs(worm.x - before) < 1e-6:
            self._stuck += dt
            if self._stuck > 0.2 and self._retreat_jumps < len(ESCAPE_JUMPS):
                # Blocked: forward jump, then a backflip facing the danger (highest arc).
                kind, toward_danger = ESCAPE_JUMPS[self._retreat_jumps]
                self._retreat_jumps += 1
                match.face(-self._retreat_dir if toward_danger else self._retreat_dir)
                match.jump(kind)
                self._stuck = 0.0
        else:
            self._stuck = 0.0
