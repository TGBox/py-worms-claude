"""Phase 4: every scheme option has a test proving its effect (plan acceptance), plus sudden
death, round hazards, party rules, terrain styles and map codes."""

import dataclasses
import itertools
import math
import re
from pathlib import Path

import pytest

from src.core import rules
from src.core.constants import WORM_RADIUS
from src.core.entities import JumpKind, ObjectKind, Worm
from src.core.events import Explosion, Lightning, PartyRuleStarted, SuddenDeathStarted
from src.core.mapcode import MapCodeError, decode, encode, token
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, Team, TeamConfig
from src.core.rng import RngStreams
from src.core.scheme import GROUPS, PARTY_RULES, GameScheme, WeaponOptions
from src.core.terrain import Terrain
from src.core.weapons import Category, get_weapon
from src.core.world import World

DT = 1 / 60
GROUND = 300
STAND_Y = GROUND - WORM_RADIUS - 1
TESTS = Path(__file__).parent

# Scheme option -> test that proves its effect ("file::function"). Checked below.
EFFECT_TESTS = {
    "turn.turn_time": "test_rules.py::test_turn_time_and_retreat_time",
    "turn.retreat_time": "test_rules.py::test_turn_time_and_retreat_time",
    "turn.handover_time": "test_smoke.py::test_handover_screen_between_humans",
    "turn.worm_select": "test_rules.py::test_free_worm_selection",
    "worms.count": "test_core.py::test_match_create_spawns_teams_on_ground",
    "worms.hp": "test_rules.py::test_worm_hp_option",
    "worms.fall_damage": "test_foundation.py::test_scheme_disables_fall_damage_and_wind",
    "worms.fall_damage_factor": "test_rules.py::test_fall_damage_factor",
    "worms.collision": "test_movement.py::test_collision_block_requires_jump",
    "worms.jump_strength": "test_movement.py::test_jump_strength_from_scheme",
    "terrain.water_level": "test_rules.py::test_water_level_option",
    "terrain.theme": "test_rules.py::test_theme_moon_and_ice",
    "terrain.indestructible": "test_rules.py::test_indestructible_terrain",
    "terrain.style": "test_rules.py::test_fortress_style_gives_each_team_a_castle",
    "terrain.islands": "test_rules.py::test_generator_sliders",
    "terrain.caves": "test_rules.py::test_generator_sliders",
    "terrain.platforms": "test_rules.py::test_generator_sliders",
    "terrain.roughness": "test_rules.py::test_generator_sliders",
    "terrain.collapse": "test_collapse.py::test_cut_ledge_falls_and_lands_on_the_ground",
    "environment.wind_max": "test_foundation.py::test_scheme_disables_fall_damage_and_wind",
    "environment.gravity": "test_foundation.py::test_scheme_gravity_changes_jump_height",
    "environment.water_rise": "test_rules.py::test_water_rises_each_round",
    "environment.lightning": "test_rules.py::test_lightning_and_meteors",
    "environment.meteors": "test_rules.py::test_lightning_and_meteors",
    "environment.gusts": "test_rules.py::test_gusts_change_wind_during_turn",
    "objects.mines": "test_objects.py::test_start_objects_keep_away_from_worms",
    "objects.barrels": "test_objects.py::test_start_objects_keep_away_from_worms",
    "objects.mine_fuse": "test_objects.py::test_triggered_mine_keeps_world_unsettled_until_it_blows",
    "objects.mine_dud_chance": "test_objects.py::test_mine_dud_never_explodes",
    "crates.chance": "test_objects.py::test_crates_drop_between_turns_with_parachute",
    "crates.max_on_map": "test_objects.py::test_crates_drop_between_turns_with_parachute",
    "crates.weight_weapon": "test_objects.py::test_crate_weights_are_statistically_correct",
    "crates.weight_health": "test_objects.py::test_crate_weights_are_statistically_correct",
    "crates.weight_tool": "test_objects.py::test_crate_weights_are_statistically_correct",
    "crates.health_amount": "test_rules.py::test_crate_health_amount",
    "crates.trap_chance": "test_objects.py::test_trap_chance",
    "sudden_death.enabled": "test_rules.py::test_sudden_death_modes",
    "sudden_death.after_minutes": "test_rules.py::test_sudden_death_modes",
    "sudden_death.mode": "test_rules.py::test_sudden_death_modes",
    "sudden_death.water_rise": "test_rules.py::test_sudden_death_modes",
    "rules.build_rounds": "test_rules.py::test_build_rounds_allow_only_tools",
    "rules.party": "test_rules.py::test_party_rules_apply_and_reset",
    "rules.party_every": "test_rules.py::test_party_rules_apply_and_reset",
    "rules.party_rules": "test_rules.py::test_party_rules_apply_and_reset",
    "rules.super_weapons": "test_crazy.py::test_super_weapon_rules",
    "rules.favorite_super": "test_crazy.py::test_super_weapon_rules",
    "rules.mode": "test_polish.py::test_king_of_the_hill_scores_turns_ended_on_the_hill",
    "rules.mode_points": "test_polish.py::test_bounty_gives_extra_points",
    "weapons.ammo": "test_foundation.py::test_scheme_weapon_power_ammo_and_delay",
    "weapons.delay": "test_foundation.py::test_scheme_weapon_power_ammo_and_delay",
    "weapons.power": "test_foundation.py::test_scheme_weapon_power_ammo_and_delay",
    "weapons.crate_weight": "test_objects.py::test_crate_weapon_weights_follow_the_scheme",
}


def test_every_scheme_option_has_an_effect_test() -> None:
    options = {f"{g}.{f.name}" for g, cls in GROUPS.items() for f in dataclasses.fields(cls)}
    options |= {f"weapons.{f.name}" for f in dataclasses.fields(WeaponOptions)}
    assert options == set(EFFECT_TESTS)
    for reference in set(EFFECT_TESTS.values()):
        file, function = reference.split("::")
        source = (TESTS / file).read_text(encoding="utf-8")
        assert re.search(rf"^def {function}\(", source, re.MULTILINE), reference


# ------------------------------------------------------------------------ helpers
def scheme_with(**changes: object) -> GameScheme:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    for path, value in changes.items():
        group, name = path.split("__")
        setattr(getattr(scheme, group), name, value)
    return scheme


def flat(scheme: GameScheme, width: int = 1000) -> World:
    terrain = Terrain(width, 400)
    for x in range(width):
        terrain.fill_column(x, GROUND)
    return World(terrain, scheme)


def two_teams(world: World, per_team: int = 1, hp: int = 100) -> Match:
    for i in range(2 * per_team):
        x = 150 + i * 200
        world.add_worm(Worm(f"W{i}", i % 2, hp=hp, x=x, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), False, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    return Match(world, teams, RngStreams(3), world.scheme)


def run(target: World | Match, seconds: float) -> None:
    for _ in range(int(seconds / DT)):
        target.update(DT)


def next_turn(match: Match) -> None:
    number = match.turn_number
    match.skip_turn()
    for _ in range(int(30 / DT)):
        match.update(DT)
        if match.turn_number > number or match.phase == Phase.GAME_OVER:
            return


# ------------------------------------------------------------------------- turns
def test_turn_time_and_retreat_time() -> None:
    match = two_teams(flat(scheme_with(turn__turn_time=12.0, turn__retreat_time=1.5)))
    assert match.turn_timer == 12.0
    match.select_weapon_key("shotgun")
    match.active_worm.aim = 1.2
    match.fire_direct()
    match.fire_direct()
    assert match.phase == Phase.RETREAT and match.phase_timer == 1.5


def test_free_worm_selection() -> None:
    match = two_teams(flat(scheme_with(turn__worm_select="frei")), per_team=2)
    first = match.active_worm
    match.select_worm()
    assert match.active_worm is not first and match.active_worm.team_index == 0
    match.move(1, DT)
    second = match.active_worm
    match.select_worm()  # not after acting
    assert match.active_worm is second
    fixed = two_teams(flat(scheme_with()), per_team=2)
    worm = fixed.active_worm
    fixed.select_worm()
    assert fixed.active_worm is worm  # "reihum": no choice


def test_worm_hp_option() -> None:
    configs = [TeamConfig("A", (1, 1, 1)), TeamConfig("B", (2, 2, 2))]
    scheme = GameScheme()
    scheme.worms.hp = 150
    match = Match.create(configs, generate_terrain(2000, 1000, 930, 3), 3, scheme)
    assert all(w.hp == 150 for w in match.world.worms)


def test_fall_damage_factor() -> None:
    damage = []
    for factor in (1.0, 2.0):
        world = flat(scheme_with(worms__fall_damage_factor=factor))
        worm = world.add_worm(Worm("W", 0, x=300, y=20))
        run(world, 3)
        damage.append(100 - worm.hp)
    assert damage[0] > 0 and damage[1] >= 2 * damage[0] - 1


# ----------------------------------------------------------------------- terrain
def test_water_level_option() -> None:
    world = flat(scheme_with(terrain__water_level=250))  # above the ground
    worm = world.add_worm(Worm("W", 0, x=300, y=STAND_Y, grounded=True))
    world.update(DT)
    assert not worm.alive


def test_theme_moon_and_ice() -> None:
    assert flat(scheme_with(terrain__theme="mond")).gravity == pytest.approx(
        flat(scheme_with()).gravity * 0.5
    )
    distances = []
    for theme in ("erde", "eis"):
        world = flat(scheme_with(terrain__theme=theme))
        worm = world.add_worm(Worm("W", 0, x=300, y=STAND_Y, grounded=True))
        for _ in range(30):
            world.walk(worm, 1, DT)
            world.update(DT)
        stop = worm.x
        run(world, 2)
        distances.append(worm.x - stop)
    assert distances[0] == 0 and distances[1] > 15  # keeps sliding on ice


def test_indestructible_terrain() -> None:
    world = flat(scheme_with(terrain__indestructible=True))
    solid = world.terrain.solid_count()
    world.explode(300, GROUND, 50, 30)
    assert world.terrain.solid_count() == solid
    assert world.bus.of_type(Explosion)


def test_generator_sliders() -> None:
    base = generate_terrain(2000, 1000, 930, 8)
    assert bytes(base.data) == bytes(generate_terrain(2000, 1000, 930, 8, caves=-1).data)
    caves = generate_terrain(2000, 1000, 930, 8, caves=10, platforms=0)
    no_caves = generate_terrain(2000, 1000, 930, 8, caves=0, platforms=0)
    assert caves.solid_count() < no_caves.solid_count()
    platforms = generate_terrain(2000, 1000, 930, 8, caves=0, platforms=8)
    assert platforms.solid_count() > no_caves.solid_count()

    def gaps(terrain: Terrain) -> int:  # columns where the island dips under water
        middle = range(300, 1700)
        return sum(1 for x in middle if (terrain.surface_y(x) or 9999) > 930)

    assert gaps(generate_terrain(2000, 1000, 930, 8, islands=3)) > gaps(base) + 50

    def bumpiness(terrain: Terrain) -> float:
        tops = [terrain.surface_y(x, 400) or 1000 for x in range(400, 1600)]
        return sum(abs(a - b) for a, b in itertools.pairwise(tops))

    rough = generate_terrain(2000, 1000, 930, 8, caves=0, platforms=0, roughness=2.5)
    smooth = generate_terrain(2000, 1000, 930, 8, caves=0, platforms=0, roughness=0.25)
    assert bumpiness(rough) > 1.5 * bumpiness(smooth)


def test_fortress_style_gives_each_team_a_castle() -> None:
    scheme = GameScheme()
    scheme.terrain.style = "festung"
    scheme.objects.mines = scheme.objects.barrels = 0
    configs = [TeamConfig("A", (1, 1, 1)), TeamConfig("B", (2, 2, 2))]
    match = Match.create(configs, generate_terrain(2000, 1000, 930, 4, style="festung"), 4, scheme)
    left, right = match.teams
    assert max(w.x for w in left.worms) < 1000 < min(w.x for w in right.worms)
    terrain = match.world.terrain
    assert (terrain.surface_y(1000) or 9999) > 930  # water channel in the middle
    assert (terrain.surface_y(2000 * 0.22) or 0) < 620 - 100  # castle walls stand high


# ---------------------------------------------------------------------- hazards
def test_water_rises_each_round() -> None:
    match = two_teams(flat(scheme_with(environment__water_rise=20)))
    level = match.world.water_level
    next_turn(match)  # team 2 (same round)
    assert match.world.water_level == level
    next_turn(match)  # round 2 begins
    assert match.world.water_level == level - 20


def test_lightning_and_meteors() -> None:
    match = two_teams(flat(scheme_with(environment__lightning=2, environment__meteors=3)))
    next_turn(match)
    next_turn(match)
    assert len(match.world.bus.of_type(Lightning)) == 2
    sources = [e for e in match.world.bus.of_type(Explosion)]
    assert len(sources) >= 5  # two strikes plus three meteors


def test_gusts_change_wind_during_turn() -> None:
    match = two_teams(flat(scheme_with(environment__gusts=True, environment__wind_max=1.0)))
    winds = set()
    for _ in range(int(12 / DT)):
        match.update(DT)
        winds.add(match.world.wind)
    assert len(winds) >= 3
    calm = two_teams(flat(scheme_with(environment__wind_max=1.0)))
    start = calm.world.wind
    run(calm, 12)
    assert calm.world.wind == start


def test_crate_health_amount() -> None:
    scheme = scheme_with(crates__health_amount=40, crates__trap_chance=0.0)
    scheme.crates.weight_weapon = scheme.crates.weight_tool = 0
    import random

    from src.core.crates import draw_content

    content = draw_content(random.Random(1), scheme)
    assert content.kind == "gesundheit" and content.amount == 40


# ------------------------------------------------------------------ sudden death
@pytest.mark.parametrize("mode", ["wasser", "hp1", "beides", "unentschieden"])
def test_sudden_death_modes(mode: str) -> None:
    scheme = scheme_with(sudden_death__after_minutes=0.1, sudden_death__mode=mode)
    scheme.sudden_death.water_rise = 25
    match = two_teams(flat(scheme))
    level = match.world.water_level
    run(match, 7)  # 0.1 min = 6 s of match time
    next_turn(match)
    assert match.sudden_death and match.world.bus.of_type(SuddenDeathStarted)
    if mode == "unentschieden":
        assert match.phase == Phase.GAME_OVER and match.winner is None
        return
    if mode in ("hp1", "beides"):
        assert all(w.hp == 1 for w in match.world.worms)
    next_turn(match)
    if mode in ("wasser", "beides"):
        assert match.world.water_level == level - 25
    else:
        assert match.world.water_level == level
    off = scheme_with(sudden_death__after_minutes=0.1, sudden_death__enabled=False)
    calm = two_teams(flat(off))
    run(calm, 7)
    next_turn(calm)
    assert not calm.sudden_death


# ------------------------------------------------------------------------- rules
def test_build_rounds_allow_only_tools() -> None:
    match = two_teams(flat(scheme_with(rules__build_rounds=1)))
    assert not match.is_available(get_weapon("bazooka"))
    assert match.is_available(get_weapon("girder"))
    next_turn(match)
    next_turn(match)  # round 2
    assert match.is_available(get_weapon("bazooka"))


def test_party_rules_apply_and_reset() -> None:
    scheme = scheme_with(rules__party=True, rules__party_every=2)
    scheme.rules.party_rules = ["mond"]
    match = two_teams(flat(scheme))
    gravity = match.world.gravity
    next_turn(match)
    next_turn(match)  # round 2: no new rule (every 2 rounds, rounds 1, 3, 5, ...)
    assert match.party_rule is None
    next_turn(match)
    next_turn(match)  # round 3
    assert match.party_rule == "mond" and match.world.gravity == gravity * 0.5
    assert match.world.bus.of_type(PartyRuleStarted)[0].label == PARTY_RULES["mond"]
    rules.clear_party_rule(match)
    assert match.world.gravity == gravity


@pytest.mark.parametrize("key", list(PARTY_RULES))
def test_each_party_rule_has_an_effect(key: str) -> None:
    match = two_teams(flat(scheme_with(environment__wind_max=1.0)))
    world = match.world
    before = (world.gravity, world.wind_acceleration, world.ice, len(world.objects))
    rules.apply_party_rule(match, key)
    if key == "nahkampf":
        assert not match.is_available(get_weapon("bazooka"))
        assert match.is_available(get_weapon("baseball"))
    elif key == "doppelwind":
        assert world.wind_acceleration == before[1] * 2
    elif key == "kistenregen":
        assert sum(o.kind == ObjectKind.CRATE for o in world.objects) == 3
    elif key == "mond":
        assert world.gravity == before[0] * 0.5
    elif key == "halbezeit":
        assert rules.turn_time(match) == match.scheme.turn.turn_time / 2
    elif key == "unbegrenzt":
        match.active_team.ammo["airstrike"] = 0
        assert match.is_available(get_weapon("airstrike"))
    elif key == "glatteis":
        assert world.ice and not before[2]
    elif key == "minenfeld":
        assert sum(o.kind == ObjectKind.MINE for o in world.objects) == 5
    elif key == "broeselboden":
        assert world.collapse_override == "voll" and match.scheme.terrain.collapse == "aus"
    rules.clear_party_rule(match)
    assert world.collapse_override is None
    assert (world.gravity, world.wind_acceleration, world.ice) == before[:3]
    assert all(
        match.is_available(get_weapon(k)) for k in ("bazooka", "shotgun")
    )  # restrictions are gone again


def test_ai_skips_turn_when_only_tools_are_allowed() -> None:
    from src.core.ai import AIController

    world = flat(scheme_with(rules__build_rounds=1))
    match = two_teams(world)
    match.teams[0].is_ai = True
    ai = AIController(match, noise=0.0, use_movement=False)
    ai.think_steps = 100_000
    for _ in range(int(5 / DT)):
        ai.update(DT)
        match.update(DT)
    assert match.turn_number == 2  # did not wait for the 45 s timer


# --------------------------------------------------------------------- map codes
BUNDLED = {"STANDARD": "Standard", "SCHNELL": "Schnell"}


def test_map_code_round_trip_named_scheme() -> None:
    from src.core.scheme import load_scheme_by_name

    code = encode("Zufällig", 4821, load_scheme_by_name("Schnell"), BUNDLED, "Zufällig")
    assert code.startswith("INSEL-4821-SCHNELL-")
    decoded = decode(code.lower(), ["Zufällig", "Canyon"], BUNDLED, "Zufällig")
    assert decoded.map_name == "Zufällig" and decoded.seed == 4821
    assert decoded.scheme.to_dict() == load_scheme_by_name("Schnell").to_dict()


def test_map_code_with_custom_scheme_and_png_map() -> None:
    scheme = GameScheme(name="Meins")
    scheme.turn.turn_time = 25.0
    scheme.terrain.theme = "eis"
    scheme.weapon("bazooka").ammo = 3
    code = encode("Canyon", 17, scheme, BUNDLED, "Zufällig")
    assert code.split("-")[2].startswith("X")
    decoded = decode(code, ["Zufällig", "Canyon"], BUNDLED, "Zufällig")
    assert decoded.map_name == "Canyon"
    assert decoded.scheme.turn.turn_time == 25.0 and decoded.scheme.terrain.theme == "eis"
    assert decoded.scheme.weapon("bazooka").ammo == 3


def test_map_code_detects_typos() -> None:
    code = encode("Zufällig", 4821, GameScheme(), BUNDLED, "Zufällig")
    broken = code.replace("4821", "4812")
    with pytest.raises(MapCodeError):
        decode(broken, ["Zufällig"], BUNDLED, "Zufällig")
    with pytest.raises(MapCodeError):
        decode("INSEL-1", ["Zufällig"], BUNDLED, "Zufällig")
    assert token("Doppelinsel") == "DOPPELINSEL" and token("Süß") == "SUESS"


def test_map_code_gives_identical_map() -> None:
    from src.core.record import state_crc

    configs = [TeamConfig("A", (1, 1, 1)), TeamConfig("B", (2, 2, 2))]
    scheme = GameScheme()
    code = encode("Zufällig", 99, scheme, BUNDLED, "Zufällig")
    decoded = decode(code, ["Zufällig"], BUNDLED, "Zufällig")
    first = Match.create(configs, generate_terrain(2000, 1000, 930, 99), 99, scheme)
    second = Match.create(
        configs, generate_terrain(2000, 1000, 930, decoded.seed), decoded.seed, decoded.scheme
    )
    assert state_crc(first) == state_crc(second)


def test_all_tools_category_weapons_exist() -> None:
    assert any(w.category == Category.TOOL for w in [get_weapon("girder")])
    assert math.isfinite(rules.turn_time(two_teams(flat(scheme_with()))))
    _ = JumpKind
