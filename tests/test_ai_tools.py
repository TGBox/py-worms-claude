"""Plan 2, phase 12: the AI uses tools, turn modifiers and the special weapons."""

import math

from src.core import ai_profiles, ai_scorers
from src.core.ai import AIController, Brain, plan_turn
from src.core.ai_tools import NO_TOOL, plan_tools, simulate_rope
from src.core.constants import WORM_RADIUS
from src.core.entities import MapObject, ObjectKind, Worm
from src.core.events import WeaponFired
from src.core.match import Match, Phase, Team
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.weapons import all_weapons
from src.core.world import World
from tests.test_ai_weapons import GROUND, STAND_Y, finish, flat_match, only_weapons

DT = 1 / 60
PIT_BOTTOM = GROUND + 90


def brain(level: str = "experte") -> Brain:
    return Brain(ai_profiles.profile(level), ai_profiles.personality("ausgewogen"))


def play_turn(match: Match, ai: AIController, seconds: float = 30.0) -> list[str]:
    """Run the first team's turn and return the keys of the weapons it fired."""
    fired: list[str] = []
    match.world.bus.subscribe(WeaponFired, lambda event: fired.append(event.weapon_key))
    start = match.turn_number
    for _ in range(int(seconds / DT)):
        ai.update(DT)
        match.update(DT)
        if match.turn_number != start or match.phase == Phase.GAME_OVER:
            break
    return fired


def ai_turn(match: Match, level: str = "experte", **options: object) -> list[str]:
    for team in match.teams:
        team.is_ai = True
        team.difficulty = level
    ai = AIController(match, **options)  # type: ignore[arg-type]
    ai.think_steps = 100_000
    return play_turn(match, ai)


def test_double_damage_comes_before_a_good_shot() -> None:
    match = flat_match([(300.0, 0), (500.0, 1)])
    only_weapons(match, {"bazooka", "doubledamage"})
    fired = ai_turn(match, use_movement=False)
    assert fired[:2] == ["doubledamage", "bazooka"]


def test_medium_level_never_buys_modifiers() -> None:
    match = flat_match([(300.0, 0), (500.0, 1)])
    only_weapons(match, {"bazooka", "doubledamage"})
    fired = ai_turn(match, level="mittel", use_movement=False)
    assert "doubledamage" not in fired and "bazooka" in fired


def test_laser_sight_only_for_instant_weapons() -> None:
    match = flat_match([(300.0, 0), (700.0, 1)])
    only_weapons(match, {"uzi", "lasersight"})
    plan = finish(plan_turn(match, brain=brain("schwer")))
    lab = brain("schwer")
    tool = finish(plan_tools(match, lab, plan.score, plan.weapon_key, force="lasersight"))
    assert tool.weapon_key == "lasersight" and tool.then == "shoot"
    only_weapons(match, {"bazooka", "lasersight"})
    plan = finish(plan_turn(match, brain=lab))
    tool = finish(plan_tools(match, lab, plan.score, plan.weapon_key, force="lasersight"))
    assert tool is NO_TOOL  # a laser does not help ballistic shots


def pit_world() -> World:
    """A pit the worm sits in, under a ceiling slab to hang the rope on; the enemy is far."""
    scheme = GameScheme()
    scheme.terrain.water_level = 480
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(1200, 500)
    for x in range(1200):
        terrain.fill_column(x, GROUND)
    for x in range(250, 310):  # the pit
        for y in range(GROUND, PIT_BOTTOM):
            terrain.data[y * 1200 + x] = 0
    for y in range(80, 100):  # ceiling slab
        terrain.data[y * 1200 + 150 : y * 1200 + 1000] = b"\x01" * 850
    return World(terrain, scheme)


def pit_match(keys: set[str]) -> Match:
    world = pit_world()
    world.add_worm(Worm("A", 0, x=280, y=PIT_BOTTOM - WORM_RADIUS - 1, grounded=True))
    world.add_worm(Worm("B", 1, x=750, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), True, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(5))
    match.round_number = 10
    only_weapons(match, keys)
    return match


def test_rope_gets_the_worm_out_of_a_shaft() -> None:
    match = pit_match({"bazooka", "rope"})
    worm = match.teams[0].worms[0]
    assert simulate_rope(match, 1, 1.1, 1.0) is not None
    fired = ai_turn(match, use_movement=False)
    assert "rope" in fired
    assert worm.y < PIT_BOTTOM - 40  # out of the pit


def test_teleport_ends_the_turn_on_a_crate() -> None:
    match = pit_match({"teleport"})
    crate = MapObject(ObjectKind.CRATE, x=700, y=GROUND - 9, radius=8.0)
    match.world.add_object(crate)
    worm = match.teams[0].worms[0]
    fired = ai_turn(match, level="mittel", use_movement=False)
    assert fired == ["teleport"]
    assert abs(worm.x - 700) < 30


def test_forced_tool_is_used_by_the_balance_lab() -> None:
    def fired(force: str | None) -> list[str]:
        match = flat_match([(300.0, 0), (700.0, 1)])
        only_weapons(match, {"uzi", "lasersight"})
        return ai_turn(match, level="schwer", use_movement=False, force=force)

    assert fired(None) == ["uzi"]  # a laser adds too little to buy it on its own
    assert fired("lasersight") == ["lasersight", "uzi"]


def test_forced_weapon_wins_when_it_has_a_plan() -> None:
    match = flat_match([(300.0, 0), (500.0, 1)])
    only_weapons(match, {"bazooka", "grenade", "uzi"})
    fired = ai_turn(match, use_movement=False, force="uzi")
    assert fired == ["uzi"]


# ------------------------------------------------------------- special scorers
def special_plan(match: Match, key: str):  # type: ignore[no-untyped-def]
    only_weapons(match, {key})
    return finish(plan_turn(match, only=key, brain=brain()))


def test_wand_targets_a_healthy_enemy_in_sight() -> None:
    match = flat_match([(300.0, 0), (450.0, 1)])
    plan = special_plan(match, "wand")
    assert plan.weapon_key == "wand" and plan.facing == 1 and plan.score > 20


def test_kamikaze_never_with_the_last_worm() -> None:
    match = flat_match([(300.0, 0), (420.0, 1)])
    assert special_plan(match, "kamikaze").score == -math.inf
    match = flat_match([(300.0, 0), (100.0, 0), (420.0, 1), (440.0, 1), (460.0, 1)])
    for worm in match.teams[1].worms:
        worm.hp = 20
    plan = special_plan(match, "kamikaze")
    assert plan.score > 0 and plan.facing == 1


def test_magnet_pulls_a_barrel_onto_an_enemy() -> None:
    match = flat_match([(300.0, 0), (600.0, 1)])
    barrel = MapObject(ObjectKind.BARREL, x=700, y=GROUND - 9, radius=9.0)
    match.world.add_object(barrel)
    assert special_plan(match, "magnet").score > 0
    barrel.alive = False
    assert special_plan(match, "magnet").score == -math.inf


def test_reversed_gravity_hurts_everyone_on_flat_ground() -> None:
    match = flat_match([(300.0, 0), (600.0, 1)])
    # Everyone floats up and falls back: equal fall damage, own damage weighs more.
    assert special_plan(match, "gravity").score < 0


def test_mole_digs_towards_an_enemy_below() -> None:
    world_match = flat_match([(300.0, 0), (360.0, 1)])
    enemy = world_match.teams[1].worms[0]
    enemy.y = STAND_Y + 78  # on the diagonal path down (stands in a cave)
    assert special_plan(world_match, "mole").score > 0


def test_balloon_drifts_with_the_wind() -> None:
    match = flat_match([(300.0, 0), (500.0, 1)])
    match.world.wind = 1.0
    plan = special_plan(match, "balloon")
    assert plan.score > 0 and plan.facing == 1


def test_swap_needs_a_better_spot() -> None:
    match = flat_match([(300.0, 0), (500.0, 1)])
    assert special_plan(match, "swap").score <= 0  # same ground: nothing to gain


def test_every_special_scorer_is_registered() -> None:
    keys = {w.ai.scorer for w in all_weapons() if w.ai is not None and w.ai.scorer}
    assert keys == set(ai_scorers.scorer_keys())
    assert WORM_RADIUS > 0


def test_turn_plans_are_deterministic() -> None:
    def run() -> list[str]:
        match = pit_match({"bazooka", "rope", "teleport", "doubledamage", "grenade"})
        return ai_turn(match, use_movement=True)

    assert run() == run()


# ----------------------------------------------------------- personalities (12.9)
def test_personalities_prefer_their_weapons() -> None:
    def score(personality: str, key: str) -> float:
        match = flat_match([(300.0, 0), (450.0, 1)])
        only_weapons(match, {key})
        traits = ai_profiles.personality(personality)
        return finish(
            plan_turn(match, only=key, brain=Brain(ai_profiles.profile("experte"), traits))
        ).score

    assert score("pyromane", "wand") > score("ausgewogen", "wand")
    assert score("raecher", "bazooka") > score("ausgewogen", "bazooka")  # 50 damage
    assert score("raecher", "uzi") == score("ausgewogen", "uzi")
    coward = ai_profiles.personality("feigling")
    assert coward.tool_bonus > 1.0


# --------------------------------------------------------------- balance lab (12.7)
def test_lab_scheme_hands_out_the_pool_only() -> None:
    from src import lab

    scheme = lab.lab_scheme("uzi")
    assert scheme.weapon("uzi").ammo == -1 and scheme.weapon("bazooka").ammo == -1
    assert scheme.weapon("shotgun").ammo == 0 and scheme.weapon("uzi").delay == 0
    assert scheme.crates.chance == 0
    assert "skipgo" not in lab.lab_weapons() and "rope" in lab.lab_weapons()


def test_lab_game_forces_the_tested_weapon_and_judges(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from src import lab

    game = lab.play_lab_game("mortar", seed=3, worms=2, turns=4)
    assert game.uses >= 1 and game.turns >= 1
    rows = lab.summarize(["mortar"], [game])
    assert rows[0].uses == game.uses and 0 < rows[0].coverage <= 1
    verdict = lab.judge_lab(rows)
    assert "mortar" in verdict["few_uses"]  # one short game is not enough
    lab.write_lab_markdown(tmp_path / "labor.md", rows, 1, 1.0)
    assert "Waffenlabor" in (tmp_path / "labor.md").read_text(encoding="utf-8")


def test_parachute_descent_lands_softly_below_the_ledge() -> None:
    from src.core.ai_tools import find_ledge, simulate_descent

    scheme = GameScheme()
    scheme.terrain.water_level = 480
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(1200, 500)
    for x in range(1200):
        terrain.fill_column(x, 120 if x < 500 else GROUND)  # plateau, then a deep drop
    world = World(terrain, scheme)
    world.add_worm(Worm("A", 0, x=440, y=120 - WORM_RADIUS - 1, grounded=True))
    world.add_worm(Worm("B", 1, x=900, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), True, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(5))
    assert find_ledge(match, 1) is not None
    assert find_ledge(match, -1) is None  # nothing but plateau to the left
    landing = simulate_descent(match, 1, "parachute")
    assert landing is not None
    x, y, damage = landing
    assert x > 500 and y > 250 and damage == 0
    assert match.teams[0].worms[0].x == 440  # dry run: nothing moved
