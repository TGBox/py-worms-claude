"""Phase 6: tools with their own physics and turn modifiers."""

import math

import pytest

from src.core import native, tools
from src.core.constants import AIM_SPEED, WORM_RADIUS
from src.core.entities import Worm, WormState
from src.core.match import Match, Phase, Team
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.world import World

DT = 1 / 60
GROUND = 400
STAND_Y = GROUND - WORM_RADIUS - 1


@pytest.fixture(params=["rust", "python"])
def backend(request: pytest.FixtureRequest):  # type: ignore[no-untyped-def]
    if request.param == "rust" and not native.available():
        pytest.skip("Rust-Kernel nicht gebaut")
    if request.param == "python":
        with native.disabled():
            yield request.param
    else:
        yield request.param


def cave_world() -> World:
    """Flat ground with a ceiling slab above (something to hang the rope on)."""
    scheme = GameScheme()
    scheme.terrain.water_level = 480
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(1200, 500)
    for x in range(1200):
        terrain.fill_column(x, GROUND)
    for y in range(80, 100):
        terrain.data[y * 1200 + 200 : y * 1200 + 1000] = b"\x01" * 800
    return World(terrain, scheme)


def match_in(world: World, positions: tuple[float, ...] = (300, 800)) -> Match:
    for i, x in enumerate(positions):
        world.add_worm(Worm(f"W{i}", i % 2, x=x, y=STAND_Y, grounded=True))
    teams = [
        Team(f"T{t}", (0, 0, 0), False, [w for w in world.worms if w.team_index == t])
        for t in range(2)
    ]
    match = Match(world, teams, RngStreams(1), world.scheme)
    match.round_number = 5
    return match


def run(match: Match, seconds: float, every_tick=None) -> None:  # type: ignore[no-untyped-def]
    for _ in range(int(seconds / DT)):
        if every_tick is not None:
            every_tick()
        match.update(DT)


# -------------------------------------------------------------------------- rope
def rope_up(match: Match) -> Worm:
    worm = match.active_worm
    worm.aim = 1.2
    worm.facing = 1
    match.select_weapon_key("rope")
    match.fire_direct()
    assert worm.rope is not None and worm.state == WormState.ROPE
    return worm


def test_rope_keeps_its_length_while_swinging(backend: str) -> None:
    match = match_in(cave_world())
    worm = rope_up(match)
    length = worm.rope.length
    distances = []
    for i in range(int(4 / DT)):
        match.move(1 if (i // 60) % 2 == 0 else -1, DT)  # pump the swing
        match.update(DT)
        distances.append(worm.rope.distance(worm))
    assert max(abs(d - length) for d in distances) <= 2.0
    assert max(abs(worm.x - 300) for _ in [0]) > 0
    assert match.phase == Phase.AIMING  # the rope does not end the turn


def test_rope_reels_in_and_releases(backend: str) -> None:
    match = match_in(cave_world())
    worm = rope_up(match)
    length = worm.rope.length
    for _ in range(30):
        match.aim(AIM_SPEED * DT)  # up: shorter
        match.update(DT)
    assert worm.rope.length < length - 40
    match.jump("forward")  # let go
    assert worm.rope is None
    run(match, 3)
    assert worm.grounded


def test_rope_falls_when_anchor_is_destroyed(backend: str) -> None:
    match = match_in(cave_world())
    worm = rope_up(match)
    anchor = (worm.rope.anchor_x, worm.rope.anchor_y)
    match.world.explode(*anchor, 30, 0)
    match.update(DT)
    assert worm.rope is None and worm.state == WormState.FALL


def test_rope_can_be_fired_again_and_used_with_weapons(backend: str) -> None:
    match = match_in(cave_world())
    worm = rope_up(match)
    first = worm.rope.anchor_x
    run(match, 0.5, lambda: match.move(1, DT))
    worm.aim = 1.45
    match.fire_direct()  # rope again from mid-air
    assert worm.rope.anchor_x != first
    match.select_weapon_key("shotgun")
    match.active_worm.aim = -1.2
    match.fire_direct()  # fire a weapon while hanging
    assert worm.rope is not None and match.shots_left == 1


def test_settling_releases_the_rope() -> None:
    match = match_in(cave_world())
    worm = rope_up(match)
    match.skip_turn()
    assert worm.rope is None
    run(match, 5)
    assert match.turn_number == 2


# ------------------------------------------------------------------ bungee, jetpack
def test_bungee_catches_a_fall(backend: str) -> None:
    world = cave_world()
    for x in range(560, 700):  # a deep pit next to the worm
        world.terrain.data[GROUND * 1200 + x :: 1200] = bytes(
            len(world.terrain.data[GROUND * 1200 + x :: 1200])
        )
    match = match_in(world, (550, 900))
    worm = match.active_worm
    match.select_weapon_key("bungee")
    match.fire_direct()
    assert worm.bungee
    run(match, 3, lambda: match.move(1, DT))
    assert worm.rope is not None and worm.rope.elastic
    assert worm.y < world.water_level - 20 and worm.alive  # hangs instead of drowning
    match.jump("forward")
    assert worm.rope is None


def test_jetpack_flies_and_runs_out_of_fuel(backend: str) -> None:
    match = match_in(cave_world())
    worm = match.active_worm
    match.select_weapon_key("jetpack")
    match.fire_direct()
    assert worm.jetpack == tools.JETPACK_FUEL and not worm.grounded
    start_y = worm.y
    run(match, 1.0, lambda: match.aim(AIM_SPEED * DT))
    assert worm.y < start_y - 60 and worm.jetpack < tools.JETPACK_FUEL
    run(match, 1.5, lambda: match.move(1, DT))
    assert worm.x > 330
    run(match, 6, lambda: match.aim(AIM_SPEED * DT))
    assert worm.jetpack == 0.0
    run(match, 3)
    assert worm.grounded and match.phase == Phase.AIMING


def test_jetpack_switches_off_for_free() -> None:
    match = match_in(cave_world())
    match.select_weapon_key("jetpack")
    match.fire_direct()
    ammo = match.active_team.ammo["jetpack"]
    match.fire_direct()
    assert match.active_worm.jetpack == 0 and match.active_team.ammo["jetpack"] == ammo


# ---------------------------------------------------------------------- digging
def test_blowtorch_tunnels_and_burns(backend: str) -> None:
    world = cave_world()
    for x in range(330, 600):  # a hill in the way
        world.terrain.fill_column(x, GROUND - 40)
    match = match_in(world, (300, 1100))
    match.active_worm.aim = 0.0
    match.select_weapon_key("blowtorch")
    match.fire_direct()
    assert match.active_worm.digging is not None
    run(match, 3.5)
    assert match.active_worm.x > 400 and not world.terrain.is_solid(380, STAND_Y)
    burn = match_in(cave_world(), (300, 330))
    burn.select_weapon_key("blowtorch")
    burn.active_worm.aim = 0.0
    burn.fire_direct()
    run(burn, 1.0)
    assert burn.teams[1].worms[0].damage_taken > 0


def test_jackhammer_digs_down_and_drill_follows_aim(backend: str) -> None:
    match = match_in(cave_world())
    worm = match.active_worm
    match.select_weapon_key("jackhammer")
    match.fire_direct()
    run(match, 3.5)
    assert worm.y > STAND_Y + 40
    match2 = match_in(cave_world())
    worm2 = match2.active_worm
    worm2.aim = -0.8
    match2.select_weapon_key("drill")
    match2.fire_direct()
    run(match2, 3.5)
    assert worm2.x > 330 and worm2.y > STAND_Y + 30


# --------------------------------------------------------------------- modifiers
def test_turn_modifiers() -> None:
    match = match_in(cave_world())
    world = match.world
    gravity = world.gravity
    match.select_weapon_key("lowgravity")
    match.fire_direct()
    assert world.gravity == gravity * 0.5 and match.phase == Phase.AIMING
    match.select_weapon_key("fastwalk")
    match.fire_direct()
    x = match.active_worm.x
    run(match, 1, lambda: match.move(1, DT))
    assert match.active_worm.x - x > 1.6 * 55
    match.select_weapon_key("lasersight")
    match.fire_direct()
    assert "lasersight" in match.turn_mods
    match.select_weapon_key("doubledamage")
    match.fire_direct()
    victim = match.teams[1].worms[0]
    match.active_worm.facing = 1
    match.active_worm.aim = math.atan2(
        -(victim.y - match.active_worm.y), victim.x - match.active_worm.x
    )
    match.select_weapon_key("shotgun")
    match.fire_direct()
    assert 100 - victim.hp >= 40  # 2 x 25 with falloff
    match.skip_turn()
    assert world.gravity == gravity and world.walk_factor == 1.0 and not match.turn_mods


def test_select_worm_skip_and_surrender() -> None:
    match = match_in(cave_world(), (300, 800, 500, 1000))
    first = match.active_worm
    match.select_worm()
    assert match.active_worm is first  # "reihum"
    match.select_weapon_key("selectworm")
    match.fire_direct()
    match.select_worm()
    assert match.active_worm is not first
    match.select_weapon_key("skipgo")
    match.fire_direct()
    assert match.phase == Phase.RETREAT
    run(match, 6)
    assert match.turn_number == 2
    match.select_weapon_key("surrender")
    match.fire_direct()
    run(match, 8)
    assert match.phase == Phase.GAME_OVER and match.winner is match.teams[0]


# ------------------------------------------------------------------- AI (6.4)
def ai_match(world: World, positions: tuple[float, ...]) -> Match:
    match = match_in(world, positions)
    match.teams[0].is_ai = True
    match.teams[0].difficulty = "experte"
    for team in match.teams:
        team.ammo = {key: 0 for key in team.ammo}
    return match


def test_expert_ai_teleports_to_a_crate() -> None:
    from src.core.ai import AIController
    from src.core.entities import CrateContent, MapObject, ObjectKind

    world = cave_world()
    match = ai_match(world, (100, 1150))
    match.teams[0].ammo["teleport"] = 1
    crate = MapObject(
        ObjectKind.CRATE,
        x=700,
        y=GROUND - 9,
        content=CrateContent("gesundheit", amount=25),
        radius=8.0,
    )
    world.add_object(crate)
    ai = AIController(match, use_movement=False)
    for _ in range(int(8 / DT)):
        ai.update(DT)
        match.update(DT)
        if match.turn_number > 1:
            break
    assert abs(match.teams[0].worms[0].x - 700) < 40


def test_expert_ai_flies_with_the_jetpack() -> None:
    from src.core.ai import AIController

    match = ai_match(cave_world(), (100, 1150))
    match.teams[0].ammo["jetpack"] = 1
    ai = AIController(match, use_movement=False)
    for _ in range(int(6 / DT)):
        ai.update(DT)
        match.update(DT)
    assert match.teams[0].worms[0].x > 250
