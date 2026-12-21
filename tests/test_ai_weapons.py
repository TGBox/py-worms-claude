"""Phase 2.5: the AI uses the wave-1 weapons (hints, close range, placing and retreating)."""

import collections

import pytest

from src.core import native
from src.core.ai import AIController, plan_turn
from src.core.constants import WORM_RADIUS
from src.core.entities import Worm
from src.core.events import WeaponFired
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, Team, TeamConfig
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.weapons import all_weapons

DT = 1 / 60
GROUND = 300
STAND_Y = GROUND - WORM_RADIUS - 1


def flat_match(positions: list[tuple[float, int]], width: int = 1000) -> Match:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(width, 400)
    for x in range(width):
        terrain.fill_column(x, GROUND)
    from src.core.world import World

    world = World(terrain, scheme)
    for i, (x, team) in enumerate(positions):
        world.add_worm(Worm(f"W{i}", team, x=x, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), t == 0, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(3))
    match.round_number = 10  # every delay has passed
    return match


def finish(planner):  # type: ignore[no-untyped-def]
    try:
        while True:
            next(planner)
    except StopIteration as stop:
        return stop.value


def only_weapons(match: Match, keys: set[str]) -> None:
    for team in match.teams:
        for weapon in all_weapons():
            team.ammo[weapon.key] = -1 if weapon.key in keys else 0


def test_every_wave_one_weapon_except_tools_has_a_hint() -> None:
    # Plan 2, phase 12: every weapon has an AI hint except giving up and skipping the turn;
    # special hints name a registered scorer.
    from src.core.ai_scorers import scorer_keys
    from src.core.weapons import AIKind

    for weapon in all_weapons():
        assert (weapon.ai is None) == (weapon.key in ("skipgo", "surrender")), weapon.key
        if weapon.ai is not None and weapon.ai.kind == AIKind.SPECIAL:
            assert weapon.ai.scorer in scorer_keys(), weapon.key


def test_ai_punches_adjacent_enemy() -> None:
    match = flat_match([(300, 0), (300 + 2 * WORM_RADIUS + 1, 1)])
    only_weapons(match, {"firepunch", "baseball"})
    plan = finish(plan_turn(match))
    assert plan.weapon_key in ("firepunch", "baseball") and plan.facing == 1 and plan.score > 30


def test_ai_uses_uzi_with_line_of_sight() -> None:
    match = flat_match([(200, 0), (450, 1)])
    only_weapons(match, {"uzi"})
    plan = finish(plan_turn(match))
    assert plan.weapon_key == "uzi" and plan.score > 20


def test_ai_homing_plan_hits_enemy_behind_a_wall() -> None:
    match = flat_match([(200, 0), (600, 1)])
    terrain = match.world.terrain
    for x in range(380, 400):
        terrain.fill_column(x, 150)  # a high wall between the worms
    only_weapons(match, {"homing"})
    plan = finish(plan_turn(match))
    assert plan.weapon_key == "homing" and plan.target_x == 600 and plan.score > 30


def test_ai_drops_dynamite_and_retreats() -> None:
    match = flat_match([(300, 0), (300 + 2 * WORM_RADIUS + 2, 1)])
    only_weapons(match, {"dynamite"})
    ai = AIController(match, noise=0.0, use_movement=False)
    ai.think_steps = 100_000
    shooter, victim = match.teams[0].worms[0], match.teams[1].worms[0]
    for _ in range(int(12 / DT)):
        ai.update(DT)
        match.update(DT)
        if match.turn_number > 1 or match.phase == Phase.GAME_OVER:
            break
    assert victim.hp < 50
    assert shooter.hp == 100 and abs(shooter.x - 300) > 72


def test_ai_fires_both_shotgun_shots() -> None:
    match = flat_match([(200, 0), (450, 1)])
    only_weapons(match, {"shotgun"})
    ai = AIController(match, noise=0.0, use_movement=False)
    ai.think_steps = 100_000
    fired: list[str] = []
    match.world.bus.subscribe(WeaponFired, lambda e: fired.append(e.weapon_key))
    for _ in range(int(10 / DT)):
        ai.update(DT)
        match.update(DT)
        if match.turn_number > 1:
            break
    assert fired == ["shotgun", "shotgun"]


def ai_match_weapons(seed: int, turns: int = 5) -> list[str]:
    scheme = GameScheme()
    scheme.worms.count = 2
    configs = [TeamConfig("A", (255, 0, 0), True), TeamConfig("B", (0, 0, 255), True)]
    match = Match.create(configs, generate_terrain(2000, 1000, 930, seed), seed, scheme)
    ai = AIController(match)
    ai.think_steps = 100_000
    used: list[str] = []
    match.world.bus.subscribe(WeaponFired, lambda e: used.append(e.weapon_key))
    for _ in range(int(45 / DT) * turns):
        ai.update(DT)
        match.update(DT)
        if match.phase == Phase.GAME_OVER or match.turn_number > turns:
            break
    return used


# Both backends are bit-identical (test_native.py), so the slow Python run adds nothing here.
@pytest.mark.skipif(not native.available(), reason="Rust-Kernel nicht gebaut (zu langsam)")
def test_ai_uses_at_least_six_weapons_in_twenty_matches() -> None:
    counts: collections.Counter[str] = collections.Counter()
    for seed in range(20):
        counts.update(ai_match_weapons(seed))
    assert len(counts) >= 6, counts


def test_hit_chance_favours_instant_and_close_shots() -> None:
    """Plan 2, B.2.5: far ballistic shots are worth less than their ideal impact."""
    from src.core import ai_profiles
    from src.core.ai import hit_chance
    from src.core.weapons import AIKind

    match = flat_match([(300.0, 0), (500.0, 1)])
    world = match.world
    world.wind = 1.0
    level = ai_profiles.profile("schwer")
    far = hit_chance(world, level, AIKind.SIMULATE, 600, 40)
    near = hit_chance(world, level, AIKind.SIMULATE, 100, 40)
    instant = hit_chance(world, level, AIKind.DIRECT, 600, 40)
    assert far < near <= 1.0
    assert far < instant
    assert hit_chance(world, level, AIKind.DIRECT, 600, 10, spread=0.12) > hit_chance(
        world, level, AIKind.DIRECT, 600, 10
    )
    assert hit_chance(world, None, AIKind.SIMULATE, 600, 40) == 1.0
    assert hit_chance(world, level, AIKind.MELEE, 600, 40) == 1.0


def test_bat_knocks_an_enemy_into_the_water() -> None:
    """The AI rates the knockback of melee weapons (B.2.5) and prefers it at the edge."""
    match = flat_match([(960.0, 0), (980.0, 1)], width=1000)
    only_weapons(match, {"bazooka", "baseball"})
    plan = finish(plan_turn(match))
    assert plan.weapon_key == "baseball"
    assert plan.facing == 1
    assert plan.score > 100
