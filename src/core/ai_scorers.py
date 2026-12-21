"""Scoring of weapons with their own AI logic (plan 2, B.2.2/B.2.3: AIKind.SPECIAL).

Each scorer is a generator: it yields None between expensive steps (the AI spreads its search
over frames) and returns a list of ShotPlans. Scorers never change the world: they use the dry
runs of the physics (`world.look_ahead`) or simple geometric estimates.
"""

import math
from collections.abc import Callable, Generator
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from src.core.constants import SIM_DT, WORM_RADIUS
from src.core.entities import ObjectKind, Projectile, Worm, WormState
from src.core.weapons import AimMode, FireContext, WeaponDef, get_behavior

if TYPE_CHECKING:
    from src.core.ai import Brain, ShotPlan
    from src.core.match import Match
    from src.core.world import World

SPECIAL_AIMS = (-0.6, -0.3, -0.1, 0.0, 0.1, 0.3, 0.6, 1.0, 1.4)  # coarse aim steps
SPECIAL_POWERS = (0.45, 0.65, 0.85, 1.0)
FROG_VALUE = 18.0  # a frog skips its next turn
SWAP_SHARE = 0.5  # positional advantage counts half (it pays off next turn)
MAGNET_SHARE = 0.6  # pulled objects may miss
BALLOON_SHARE = 0.6  # the bomb drifts with the wind
GRAVITY_TIME = 4.0  # s simulated per worm for reversed gravity


@dataclass
class ScoreEnv:
    """What a scorer may use (prepared once per planning run by ai.plan_turn)."""

    match: "Match"
    world: "World"
    shooter: Worm  # the active worm or a stand-in at another position
    real: Worm  # the active worm
    team_index: int
    enemies: list[Worm]
    facings: list[int]
    rate: Callable[..., float]  # rate(x, y, radius, damage, moved=None, ignore=None)
    sim: Callable[["World", list[Projectile]], list[tuple[float, float]]]
    strength: float
    options: dict[str, object]
    kill_value: float  # kill bonus of the level
    ally_factor: float  # weight of own/ally damage of the level
    brain: "Brain | None"


Scorer = Callable[[ScoreEnv, WeaponDef], Generator[None, None, "list[ShotPlan]"]]
_SCORERS: dict[str, Scorer] = {}


def register_scorer(key: str) -> Callable[[Scorer], Scorer]:
    def wrap(function: Scorer) -> Scorer:
        _SCORERS[key] = function
        return function

    return wrap


def get_scorer(key: str) -> Scorer:
    return _SCORERS[key]


def scorer_keys() -> list[str]:
    return sorted(_SCORERS)


def _plan(weapon: WeaponDef, facing: int, aim: float, power: float = 1.0, score: float = 0.0):
    from src.core.ai import ShotPlan

    return ShotPlan(weapon.key, facing, aim, power, score=score)


def _context(env: ScoreEnv, weapon: WeaponDef, facing: int, aim: float, power: float = 1.0):
    return FireContext(
        env.world,
        env.shooter,
        weapon,
        facing,
        aim,
        power,
        None,
        env.strength,
        **env.options,  # type: ignore[arg-type]
    )


def _landings(
    env: ScoreEnv, weapon: WeaponDef
) -> Generator[None, None, list[tuple[int, float, float, tuple[float, float]]]]:
    """Where the weapon's projectile lands for coarse aims/powers: (facing, aim, power, point)."""
    behavior = get_behavior(weapon.behavior)
    found = []
    for facing in env.facings:
        for aim in SPECIAL_AIMS:
            for power in SPECIAL_POWERS:
                projectiles = behavior.preview(_context(env, weapon, facing, aim, power))
                if not projectiles:
                    continue
                impacts = env.sim(env.world, projectiles[:1])
                yield None
                if impacts:
                    found.append((facing, aim, power, impacts[0]))
    return found


def _worm_value(env: ScoreEnv, worm: Worm, dealt: float, killed: bool) -> float:
    """Signed value of damage to one worm (enemies count positive)."""
    value = dealt + (env.kill_value if killed else 0.0)
    if worm.team_index == env.team_index:
        return -1.5 * env.ally_factor * value
    return value


def shot_estimate(env: ScoreEnv, x: float, y: float) -> Generator[None, None, float]:
    """Coarse best shot score from another position (charged artillery and close weapons)."""
    from src.core import ai

    stand_in = replace(env.real, x=x, y=y)
    plan = yield from ai.plan_turn(
        env.match,
        ai.COARSE_AIMS,
        ai.COARSE_POWERS,
        charged_only=True,
        shooter=stand_in,
        brain=env.brain,
    )
    return max(0.0, plan.score)


# ------------------------------------------------------------------ scorers
@register_scorer("kamikaze")
def kamikaze(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """The worm flies straight and explodes: only worth it when it beats losing the worm."""
    team = env.match.teams[env.team_index]
    if sum(1 for w in team.worms if w.alive) < 2:
        return []  # never with the last own worm (plan 2, C.3.4)
    spec = weapon.param("actor", {})
    speed, life = spec.get("speed", 380), spec.get("life", 4.0)
    blast, damage = spec.get("blast", 55), spec.get("damage", 60) * env.strength
    # Losing the own worm on purpose: its health plus half a kill (a deliberate trade).
    sacrifice = env.real.hp + 0.5 * env.kill_value
    plans = []
    for facing in env.facings:
        for aim in SPECIAL_AIMS:
            yield None
            dx, dy = _context(env, weapon, facing, aim).direction()
            start = (env.shooter.x + dx * (WORM_RADIUS + 4), env.shooter.y + dy * (WORM_RADIUS + 4))
            x, y, _ = env.world.trace_line(start, (dx, dy), speed * life, env.real)
            if y > env.world.water_level:
                continue
            score = env.rate(x, y, blast, damage, ignore=env.real)
            passed = [
                w
                for w in env.enemies
                if _distance_to_segment(w.x, w.y, start, (x, y)) < WORM_RADIUS + 7
            ]
            score += sum(_worm_value(env, w, spec.get("pass_damage", 20), False) for w in passed)
            plans.append(_plan(weapon, facing, aim, score=score - sacrifice))
    return plans


@register_scorer("swap")
def swap(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """Swap places with an enemy when its spot offers a clearly better shot next turn."""
    reach = weapon.param("reach", 90)
    landings = yield from _landings(env, weapon)
    here = yield from shot_estimate(env, env.real.x, env.real.y)
    plans = []
    checked: dict[int, float] = {}
    for facing, aim, power, (x, y) in landings:
        near = [w for w in env.world.worms if w.alive and w is not env.real]
        near = [w for w in near if (w.x - x) ** 2 + (w.y - y) ** 2 <= reach * reach]
        if not near:
            continue
        other = min(near, key=lambda w: (w.x - x) ** 2 + (w.y - y) ** 2)
        if other.team_index == env.team_index:
            continue
        if id(other) not in checked:
            checked[id(other)] = yield from shot_estimate(env, other.x, other.y)
        gain = SWAP_SHARE * (checked[id(other)] - here)
        plans.append(_plan(weapon, facing, aim, power, score=gain))
    return plans


@register_scorer("magnet")
def magnet(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """Land the magnet next to an enemy so it pulls barrels and mines onto it."""
    spec = weapon.param("actor", {})
    reach = spec.get("reach", 240)
    pullable = [
        o
        for o in env.world.objects
        if o.alive and o.kind in (ObjectKind.BARREL, ObjectKind.MINE) and not o.dud
    ]
    if not pullable:
        return []
    landings = yield from _landings(env, weapon)
    plans = []
    for facing, aim, power, (x, y) in landings:
        pulled = [o for o in pullable if (o.x - x) ** 2 + (o.y - y) ** 2 <= reach * reach]
        if not pulled:
            continue
        score = 0.0
        for obj in pulled:
            radius, damage = (52.0, 40.0) if obj.kind == ObjectKind.BARREL else (40.0, 45.0)
            score += MAGNET_SHARE * env.rate(x, y, radius, damage)
        plans.append(_plan(weapon, facing, aim, power, score=score))
    return plans


@register_scorer("gravity")
def gravity(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """Reversed gravity: every worm floats up and falls back; count fall damage and drowning."""
    spec = weapon.param("actor", {})
    factor, life = spec.get("factor", 0.6), spec.get("life", 1.2)
    world = env.world
    score = 0.0
    for worm in [w for w in world.worms if w.alive]:
        yield None
        drowned, fall = _float_and_fall(world, worm, factor, life)
        killed = drowned or fall >= worm.hp
        score += _worm_value(env, worm, worm.hp if drowned else fall, killed)
    return [_plan(weapon, env.shooter.facing, env.shooter.aim, score=score)]


def _float_and_fall(world: "World", worm: Worm, factor: float, life: float) -> tuple[bool, int]:
    saved = world.gravity
    with world.look_ahead(worm):
        try:
            world.gravity = -abs(saved) * factor
            worm.grounded = False
            worm.set_state(WormState.FALL)
            elapsed = 0.0
            while elapsed < GRAVITY_TIME:
                if elapsed >= life:
                    world.gravity = saved
                world._update_worm(worm, SIM_DT)
                elapsed += SIM_DT
                if not worm.alive or (worm.grounded and elapsed > life):
                    break
        finally:
            world.gravity = saved
        return not worm.alive, world.dry_damage


@register_scorer("balloon")
def balloon(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """The balloon rises and drifts; the AI drops the bomb above an enemy it can reach."""
    yield None
    spec = weapon.param("actor", {})
    blast, damage = spec.get("blast", 48), spec.get("damage", 50) * env.strength
    life = spec.get("life", 5.0)
    plans = []
    for facing in env.facings:
        drift = facing * 30 + env.world.wind * 90  # px/s, as in actors._balloon
        reach = drift * life
        best = 0.0
        for enemy in env.enemies:
            dx = enemy.x - env.shooter.x
            if dx * drift > 0 and abs(dx) <= abs(reach):
                best = max(best, BALLOON_SHARE * env.rate(enemy.x, enemy.y, blast, damage))
        if best > 0:
            plans.append(_plan(weapon, facing, env.shooter.aim, score=best))
    return plans


@register_scorer("mole")
def mole(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """The mole digs diagonally down; worth it for enemies below along that line."""
    yield None
    spec = weapon.param("actor", {})
    speed, life = spec.get("speed", 55), spec.get("life", 6.0)
    blast, damage = spec.get("blast", 50), spec.get("damage", 55) * env.strength
    plans = []
    for facing in env.facings:
        best = 0.0
        for enemy in env.enemies:
            dx = (enemy.x - env.shooter.x) * facing
            if dx <= 0 or dx > speed * 0.6 * life:
                continue
            expected_y = env.shooter.y + dx * 0.8 / 0.6
            if abs(enemy.y - expected_y) < blast * 0.6:
                best = max(best, 0.8 * env.rate(enemy.x, enemy.y, blast, damage))
        if best > 0:
            plans.append(_plan(weapon, facing, env.shooter.aim, score=best))
    return plans


@register_scorer("wand")
def wand(env: ScoreEnv, weapon: WeaponDef) -> Generator[None, None, "list[ShotPlan]"]:
    """Turn an enemy into a frog (it skips its next turn): worth more against healthy worms."""
    from src.core.ai import has_line_of_sight

    reach = weapon.param("range", 300)
    plans = []
    for enemy in env.enemies:
        yield None
        dx, dy = enemy.x - env.shooter.x, enemy.y - env.shooter.y
        if math.hypot(dx, dy) > reach * 0.9 or abs(dx) < 1 or enemy.frog:
            continue
        aim = math.atan2(-dy, abs(dx))
        if weapon.aim == AimMode.ANGLE and not -1.2 <= aim <= 1.4:
            continue
        if not has_line_of_sight(env.world, env.shooter.x, env.shooter.y, enemy.x, enemy.y):
            continue
        plans.append(_plan(weapon, 1 if dx > 0 else -1, aim, score=FROG_VALUE + 0.1 * enemy.hp))
    return plans


def _distance_to_segment(
    px: float, py: float, a: tuple[float, float], b: tuple[float, float]
) -> float:
    ax, ay = a
    bx, by = b
    length = (bx - ax) ** 2 + (by - ay) ** 2
    if length == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / length))
    return math.hypot(px - (ax + t * (bx - ax)), py - (ay + t * (by - ay)))
