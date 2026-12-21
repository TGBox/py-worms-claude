"""AI use of tools and turn modifiers (plan 2, B.2.1-B.2.4: REPOSITION and MODIFIER).

A turn of the AI is a sequence: move -> at most one tool or modifier -> shot. `plan_tools`
decides the middle step from the best shot found so far; `ToolRunner` carries it out through
the normal (recorded) match commands, so replays and turn files stay valid.

Repositions are rated by the best (coarse) shot from where the worm ends up, simulated with
the real movement code inside `world.look_ahead`. Tools that end the turn (teleport, girder,
digging) are a last resort when no shot is worth anything.
"""

import math
from collections.abc import Generator
from dataclasses import dataclass, replace

from src.core import tools
from src.core.constants import AIM_MAX, AIM_MIN, AIM_SPEED, SIM_DT, WORM_RADIUS
from src.core.entities import ObjectKind, Worm
from src.core.match import Match, Phase
from src.core.weapons import AIKind, FireContext, all_weapons, get_weapon
from src.core.weapons.behaviors import girder_fits

TOOL_MIN_GAIN = 15.0  # a reposition must beat the best shot from here by this much
MODIFIER_MIN_GAIN = 25.0  # plan B.2.3
TOOL_COST = 8.0  # using up a limited tool is worth something
LAST_RESORT = 6.0  # score of turn-ending tools when nothing else is possible
TELEPORT_OFFSETS = (-300.0, -160.0, 160.0, 300.0)
TELEPORT_SHARE = 0.6  # the teleport ends the turn: the new spot pays off next turn
CRATE_BONUS = 25.0
ROPE_AIMS = (0.85, 1.1, 1.3, 1.45)
ROPE_CLIMBS = (0.0, 1.2)  # s of reeling in (climbing up the rope) before swinging
ROPE_SWINGS = (0.6, 1.2)
LANDING_TIME = 5.0  # s simulated until a worm lands after a tool
LEDGE_RANGE = 220.0  # px walked to find a ledge for parachute / bungee / girder
JETPACK_MIN_DISTANCE = 250.0
MIN_TURN_TIME = 8.0  # s: no tool when the turn is about to end


@dataclass
class ToolPlan:
    """The step before the shot (UseTool or Modifier of plan B.2.1)."""

    weapon_key: str
    action: str  # modifier | select | teleport | rope | descend | jetpack | girder | dig
    score: float = 0.0
    target_x: float = 0.0
    target_y: float = 0.0
    facing: int = 1
    aim: float = 0.0
    duration: float = 0.0  # rope: seconds of swinging before letting go
    climb: float = 0.0  # rope: seconds of reeling in first
    switches: int = 0  # select: how often to switch to the next worm
    rotation: int = 0  # girder rotation step
    then: str = "shot"  # shot (plan it again) | shoot (keep the plan) | move | end


NO_TOOL = ToolPlan("", "none")  # plan_tools found nothing worth doing


def plan_tools(
    match: Match,
    brain: object,
    best_score: float,
    best_weapon: str | None,
    jitter: dict[str, float] | None = None,
    force: str | None = None,
) -> Generator[None, None, ToolPlan]:
    """Choose a tool or modifier for this turn (NO_TOOL: none). Yields between expensive steps."""
    from src.core import ai

    level = brain.profile  # type: ignore[attr-defined]
    world = match.world
    worm = match.active_worm
    if match.turn_timer < MIN_TURN_TIME or not worm.grounded:
        return NO_TOOL
    usable = [
        w
        for w in all_weapons()
        if w.ai is not None
        and w.ai.kind in (AIKind.REPOSITION, AIKind.MODIFIER)
        and match.is_available(w)
        and level.knows(w)
        and (force is None or w.key == force)
    ]
    keys = {w.key for w in usable}
    if not keys:
        return NO_TOOL
    enemies = [w for w in world.worms if w.alive and w.team_index != worm.team_index]
    if not enemies:
        return NO_TOOL
    nearest = min(enemies, key=lambda e: math.hypot(e.x - worm.x, e.y - worm.y))
    base = max(0.0, best_score)
    weak = best_score < ai.RESERVE_THRESHOLD or force is not None
    candidates: list[ToolPlan] = []

    def estimate(x: float, y: float) -> Generator[None, None, float]:
        stand_in = replace(worm, x=x, y=y)
        plan = yield from ai.plan_turn(
            match,
            ai.COARSE_AIMS,
            ai.COARSE_POWERS,
            charged_only=True,
            shooter=stand_in,
            brain=brain,
        )
        return max(0.0, plan.score)

    # ---------------------------------------------------------- modifiers
    if best_score > 0 and best_weapon is not None:
        if "doubledamage" in keys:
            candidates.append(ToolPlan("doubledamage", "modifier", best_score, then="shoot"))
        weapon = get_weapon(best_weapon)
        if "lasersight" in keys and weapon.ai is not None and weapon.ai.kind == AIKind.DIRECT:
            distance = math.hypot(nearest.x - worm.x, nearest.y - worm.y)
            radius, _ = ai.weapon_value(weapon, 1.0)
            spread = weapon.param("spread", 0.0)
            chance = ai.hit_chance(world, level, AIKind.DIRECT, distance, radius, spread)
            gain = best_score * (1.0 / chance - 1.0)
            candidates.append(ToolPlan("lasersight", "modifier", gain, then="shoot"))
    if weak and "lowgravity" in keys:
        saved = world.gravity
        world.gravity = world.base_gravity * 0.5
        try:
            low = yield from ai.plan_turn(
                match, ai.COARSE_AIMS, ai.COARSE_POWERS, charged_only=True, brain=brain
            )
        finally:
            world.gravity = saved
        candidates.append(ToolPlan("lowgravity", "modifier", low.score - base, then="shot"))
    if weak and "selectworm" in keys and not match.acted:
        team = match.active_team
        alive = [w for w in team.worms if w.alive]
        if len(alive) > 1 and match.scheme.turn.worm_select != "frei":
            start = alive.index(worm) if worm in alive else 0
            for switches in range(1, len(alive)):
                other = alive[(start + switches) % len(alive)]
                value = yield from estimate(other.x, other.y)
                gain = value - base
                candidates.append(
                    ToolPlan("selectworm", "select", gain, switches=switches, then="move")
                )
    if weak and "fastwalk" in keys and level.movement != "nein":
        direction = 1 if nearest.x > worm.x else -1
        x = worm.x + direction * 2 * ai.MOVE_RANGE
        top = world.terrain.surface_y(x)
        if top is not None and world.can_stand(x, top - WORM_RADIUS - 1):
            value = yield from estimate(x, top - WORM_RADIUS - 1)
            gain = value - base - ai.MOVE_COST * 2 * ai.MOVE_RANGE
            candidates.append(ToolPlan("fastwalk", "modifier", gain, then="move"))

    # -------------------------------------------------------- repositions
    if weak:
        for direction in sorted({1 if e.x > worm.x else -1 for e in enemies}):
            ledge = find_ledge(match, direction)
            yield None
            if ledge is None:
                continue
            for key in ("parachute", "bungee"):
                if key not in keys:
                    continue
                landing = simulate_descent(match, direction, key)
                if landing is None:
                    continue
                x, y, damage = landing
                value = yield from estimate(x, y)
                gain = value - base - TOOL_COST - 1.5 * damage
                candidates.append(ToolPlan(key, "descend", gain, x, y, facing=direction))
                break  # the parachute is the better choice when both exist
            if best_score <= 0 and "girder" in keys:
                plan = _bridge(match, ledge, direction)
                if plan is not None:
                    candidates.append(plan)
        if "rope" in keys:
            for direction in sorted({1 if e.x > worm.x else -1 for e in enemies}):
                for aim in ROPE_AIMS:
                    for climb in ROPE_CLIMBS:
                        for swing in ROPE_SWINGS:
                            yield None
                            landing = simulate_rope(match, direction, aim, swing, climb)
                            if landing is None:
                                continue
                            x, y, damage = landing
                            if math.hypot(x - worm.x, y - worm.y) < 40:
                                continue
                            value = yield from estimate(x, y)
                            gain = value - base - TOOL_COST - 1.5 * damage
                            plan = ToolPlan("rope", "rope", gain, x, y, direction, aim, swing)
                            plan.climb = climb
                            candidates.append(plan)
        if "teleport" in keys:
            spots = _teleport_spots(match, enemies)
            for x, y, crate in spots:
                value = yield from estimate(x, y)
                gain = TELEPORT_SHARE * value + (CRATE_BONUS if crate else 0.0) - base - TOOL_COST
                if best_score > 0:
                    gain -= best_score  # the teleport costs the shot of this turn
                candidates.append(ToolPlan("teleport", "teleport", gain, x, y, then="end"))
        far = abs(nearest.x - worm.x) >= JETPACK_MIN_DISTANCE
        if best_score <= 0 and "jetpack" in keys and far:
            facing = 1 if nearest.x > worm.x else -1
            candidates.append(ToolPlan("jetpack", "jetpack", TOOL_MIN_GAIN, facing=facing))
        if best_score <= 0:
            candidates += _dig_plans(match, nearest, keys)

    traits = brain.traits  # type: ignore[attr-defined]
    for plan in candidates:
        if plan.score <= 0:
            continue
        if jitter:
            plan.score *= jitter.get(plan.weapon_key, 1.0)
        if plan.action not in ("modifier", "select"):
            plan.score *= traits.tool_bonus  # the coward likes to get away
    accepted = [plan for plan in candidates if plan.score >= _threshold(plan, force)]
    if not accepted:
        return NO_TOOL
    return max(accepted, key=lambda plan: plan.score)


def _threshold(plan: ToolPlan, force: str | None) -> float:
    if force is not None:
        return 1e-9  # the balance lab uses a forced tool whenever it gains anything
    if plan.action in ("modifier", "select"):
        return MODIFIER_MIN_GAIN
    if plan.action in ("girder", "dig", "jetpack"):
        return 0.0 + 1e-9  # last resorts carry their own small score
    return TOOL_MIN_GAIN


# ------------------------------------------------------------- simulations
def find_ledge(match: Match, direction: int) -> tuple[float, float] | None:
    """Where the active worm would walk off the ground in this direction (None: no ledge)."""
    world = match.world
    worm = match.active_worm
    with world.look_ahead(worm):
        start = worm.x
        for _ in range(int(8.0 / SIM_DT)):
            before = (worm.x, worm.y)
            world.walk(worm, direction, SIM_DT)
            world._update_worm(worm, SIM_DT)
            if not worm.grounded:
                return before
            blocked = worm.x == before[0] and worm.walk_progress == 0.0
            if abs(worm.x - start) >= LEDGE_RANGE or blocked:
                return None
    return None


def simulate_descent(match: Match, direction: int, key: str) -> tuple[float, float, int] | None:
    """Walk off the ledge with parachute or bungee armed: (x, y, damage) of the landing."""
    world = match.world
    worm = match.active_worm
    with world.look_ahead(worm):
        if key == "parachute":
            worm.parachute = True
        else:
            worm.bungee = True
        airborne = False
        for _ in range(int((LANDING_TIME + 8.0) / SIM_DT)):
            if not airborne:
                world.walk(worm, direction, SIM_DT)
            world._update_worm(worm, SIM_DT)
            if not worm.alive:
                return None
            if not worm.grounded:
                airborne = True
            elif airborne and worm.grounded:
                return worm.x, worm.y, world.dry_damage
    return None


def simulate_rope(
    match: Match, direction: int, aim: float, swing: float, climb: float = 0.0
) -> tuple[float, float, int] | None:
    """Shoot the rope, climb, swing towards `direction`, let go: (x, y, damage) of the landing.

    Mirrors ToolRunner._rope: the match command `aim` reels in by ROPE_REEL px per second.
    """
    world = match.world
    worm = match.active_worm
    with world.look_ahead(worm):
        worm.facing = direction
        worm.aim = aim
        if not tools.shoot_rope(world, worm, aim, direction):
            return None
        elapsed = 0.0
        while elapsed < climb:
            worm.tool_input_y = tools.ROPE_REEL * SIM_DT
            world._update_worm(worm, SIM_DT)
            elapsed += SIM_DT
            if not worm.alive or worm.rope is None:
                return None
        elapsed = 0.0
        while elapsed < swing:
            worm.tool_input_x = direction
            world._update_worm(worm, SIM_DT)
            elapsed += SIM_DT
            if not worm.alive or worm.rope is None:
                return None
        tools.release(worm)
        for _ in range(int(LANDING_TIME / SIM_DT)):
            world._update_worm(worm, SIM_DT)
            if not worm.alive:
                return None
            if worm.grounded:
                return worm.x, worm.y, world.dry_damage
    return None


def _teleport_spots(match: Match, enemies: list[Worm]) -> list[tuple[float, float, bool]]:
    """Standing spots near the nearest enemies and on crates: (x, y, has_crate)."""
    world = match.world
    worm = match.active_worm
    spots: list[tuple[float, float, bool]] = []
    crates = [o for o in world.objects if o.alive and o.kind == ObjectKind.CRATE]
    for crate in crates:
        if world.can_stand(crate.x, crate.y - 4):
            spots.append((crate.x, crate.y - 4, True))
    near = sorted(enemies, key=lambda e: math.hypot(e.x - worm.x, e.y - worm.y))[:2]
    for enemy in near:
        for offset in TELEPORT_OFFSETS:
            x = enemy.x + offset
            top = world.terrain.surface_y(x)
            if top is None:
                continue
            y = top - WORM_RADIUS - 1
            if y < world.water_level - 40 and world.can_stand(x, y):
                spots.append((x, y, False))
    return spots


def _bridge(match: Match, ledge: tuple[float, float], direction: int) -> ToolPlan | None:
    """A flat girder beyond the ledge, so the next turn can walk on (ends the turn)."""
    girder = get_weapon("girder")
    worm = match.active_worm
    length = girder.param("length", 70)
    x = ledge[0] + direction * (length / 2 + WORM_RADIUS)
    y = ledge[1] + WORM_RADIUS + girder.param("thickness", 7) / 2 + 1
    context = FireContext(match.world, worm, girder, direction, 0.0, target_x=x, target_y=y)
    if not girder_fits(context):
        return None
    return ToolPlan("girder", "girder", LAST_RESORT, x, y, direction, then="end")


def _dig_plans(match: Match, enemy: Worm, keys: set[str]) -> list[ToolPlan]:
    """Tunnel towards an enemy that cannot be hit from here (ends the turn)."""
    from src.core.ai import has_line_of_sight

    world = match.world
    worm = match.active_worm
    dx, dy = enemy.x - worm.x, enemy.y - worm.y
    facing = 1 if dx > 0 else -1
    plans = []
    if "jackhammer" in keys and abs(dx) < 25 and 20 < dy < 220:
        plans.append(ToolPlan("jackhammer", "dig", LAST_RESORT + 3, facing=facing, then="end"))
    blocked = not has_line_of_sight(world, worm.x, worm.y, enemy.x, enemy.y)
    if blocked and abs(dx) < 450:
        angle = max(AIM_MIN, min(AIM_MAX, math.atan2(-dy, abs(dx))))
        if "blowtorch" in keys and abs(dy) < 80:
            aim = max(-0.4, min(0.4, angle))
            plans.append(ToolPlan("blowtorch", "dig", LAST_RESORT, aim=aim, facing=facing))
        elif "drill" in keys and dy > 40:
            aim = max(-1.2, min(-0.3, angle))
            plans.append(ToolPlan("drill", "dig", LAST_RESORT, aim=aim, facing=facing))
    for plan in plans:
        plan.then = "end"
    return plans


# --------------------------------------------------------------- execution
class ToolRunner:
    """Carries out a ToolPlan frame by frame; `step` returns running | shot | shoot | move | end."""

    def __init__(self, match: Match, plan: ToolPlan) -> None:
        self.match = match
        self.plan = plan
        self.stage = "prepare"
        self.time = 0.0

    def _aim_towards(self, dt: float, aim: float, facing: int) -> bool:
        """Turn and aim; True once the worm points the planned way."""
        match = self.match
        worm = match.active_worm
        if worm.facing != facing:
            match.face(facing)
            return False
        difference = aim - worm.aim
        if abs(difference) > 1e-9:
            match.aim(math.copysign(min(abs(difference), AIM_SPEED * dt), difference))
            return False
        return True

    def step(self, dt: float) -> str:
        match = self.match
        plan = self.plan
        worm = match.active_worm
        self.time += dt
        if match.phase != Phase.AIMING or not worm.alive:
            return "end"
        if self.time > LANDING_TIME + 6.0 or match.turn_timer < 2.0:
            return "shot" if plan.then != "end" else "end"
        action = plan.action
        if action == "modifier":
            match.select_weapon_key(plan.weapon_key)
            match.fire_direct()
            return plan.then
        if action == "select":
            if self.stage == "prepare":
                match.select_weapon_key(plan.weapon_key)
                match.fire_direct()
                self.stage = "switch"
                return "running"
            for _ in range(plan.switches):
                match.select_worm()
            return plan.then
        if action == "teleport":
            match.select_weapon_key(plan.weapon_key)
            match.fire_at(plan.target_x, plan.target_y)
            return "end" if match.phase != Phase.AIMING else "shot"
        if action == "girder":
            match.select_weapon_key(plan.weapon_key)
            if match.tool_rotation != plan.rotation:
                match.rotate_tool(1)
                return "running"
            match.fire_at(plan.target_x, plan.target_y)
            return "end" if match.phase != Phase.AIMING else "shot"
        if action == "dig":
            if not self._aim_towards(dt, plan.aim, plan.facing):
                return "running"
            match.select_weapon_key(plan.weapon_key)
            match.fire_direct()
            return "end"
        if action == "jetpack":
            return self._jetpack(dt)
        if action == "rope":
            return self._rope(dt)
        if action == "descend":
            return self._descend(dt)
        return "shot"

    def _jetpack(self, dt: float) -> str:
        """Fly about two seconds towards the enemy, land, then plan the shot again."""
        match = self.match
        worm = match.active_worm
        if self.stage == "prepare":
            match.select_weapon_key("jetpack")
            match.fire_direct()
            self.stage, self.time = "fly", 0.0
            return "running" if worm.jetpack > 0 else "shot"
        if self.stage == "fly":
            if self.time < 2.0 and worm.jetpack > 0:
                if self.time < 0.7 or worm.vy > 40:
                    match.aim(AIM_SPEED * dt)  # climb / hold height
                match.move(self.plan.facing, dt)
                return "running"
            self.stage = "glide"
        if not worm.grounded:
            return "running"  # glide down (no thrust) until landing
        if worm.jetpack > 0:
            match.select_weapon_key("jetpack")
            match.fire_direct()  # switch off (free)
        return "shot"

    def _rope(self, dt: float) -> str:
        match = self.match
        plan = self.plan
        worm = match.active_worm
        if self.stage == "prepare":
            if not self._aim_towards(dt, plan.aim, plan.facing):
                return "running"
            match.select_weapon_key("rope")
            match.fire_direct()
            if worm.rope is None:
                return "shot"
            self.stage, self.time = "climb", 0.0
            return "running"
        if self.stage == "climb":
            if worm.rope is not None and self.time < plan.climb:
                match.aim(AIM_SPEED * dt)  # reel in
                return "running"
            self.stage, self.time = "swing", 0.0
        if self.stage == "swing":
            if worm.rope is not None and self.time < plan.duration:
                match.move(plan.facing, dt)
                return "running"
            if worm.rope is not None:
                match.jump()  # let go
            self.stage = "fall"
            return "running"
        return "shot" if worm.grounded else "running"

    def _descend(self, dt: float) -> str:
        match = self.match
        plan = self.plan
        worm = match.active_worm
        if self.stage == "prepare":
            match.select_weapon_key(plan.weapon_key)
            match.fire_direct()
            self.stage = "walk"
            return "running"
        if self.stage == "walk":
            if worm.grounded:
                match.move(plan.facing, dt)
                return "running"
            self.stage = "fall"
            return "running"
        if worm.rope is not None and self.time > LANDING_TIME:
            match.jump()  # hanging on the bungee for too long: let go
        return "shot" if worm.grounded else "running"
