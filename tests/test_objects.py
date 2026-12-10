"""Phase 3: map objects (mines, barrels, crates), fire, crate draws and chain reactions."""

import math
import random

import pytest

from src.core import native
from src.core.constants import WORM_RADIUS
from src.core.crates import draw_content, kind_weights
from src.core.entities import CrateContent, MapObject, ObjectKind, Worm
from src.core.events import ChainReaction, CrateCollected, Explosion, MineDud
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, Team, TeamConfig
from src.core.rng import RngStreams
from src.core.scheme import GameScheme
from src.core.terrain import Terrain
from src.core.weapons import FireContext, all_weapons, get_behavior, get_weapon
from src.core.world import World

DT = 1 / 60
GROUND = 300
STAND_Y = GROUND - WORM_RADIUS - 1
OBJECT_Y = GROUND - 7.0


def flat_world(width: int = 1000) -> World:
    scheme = GameScheme()
    scheme.terrain.water_level = 380
    scheme.crates.chance = 0.0
    scheme.environment.wind_max = 0.0
    terrain = Terrain(width, 400)
    for x in range(width):
        terrain.fill_column(x, GROUND)
    return World(terrain, scheme)


def place(world: World, x: float, team: int = 0, hp: int = 100) -> Worm:
    worm = Worm(f"W{len(world.worms)}", team, hp=hp, x=x, y=STAND_Y, grounded=True)
    return world.add_worm(worm)


def add(world: World, kind: ObjectKind, x: float, **fields: object) -> MapObject:
    obj = MapObject(kind, x=x, y=OBJECT_Y, asleep=True, **fields)  # type: ignore[arg-type]
    return world.add_object(obj)


def run(target: World | Match, seconds: float) -> None:
    for _ in range(int(seconds / DT)):
        target.update(DT)


@pytest.fixture(params=["rust", "python"])
def backend(request: pytest.FixtureRequest):  # type: ignore[no-untyped-def]
    if request.param == "rust" and not native.available():
        pytest.skip("Rust-Kernel nicht gebaut")
    if request.param == "python":
        with native.disabled():
            yield request.param
    else:
        yield request.param


# -------------------------------------------------------------------- chains
def chain_run() -> tuple[list[tuple[float, float]], list[int], bool]:
    world = flat_world()
    first = add(world, ObjectKind.BARREL, 200)
    mine = add(world, ObjectKind.MINE, 240)
    last = add(world, ObjectKind.BARREL, 260)
    world.detonate(first)
    blasts = [(round(e.x, 6), round(e.y, 6)) for e in world.bus.of_type(Explosion)]
    chains = [e.count for e in world.bus.of_type(ChainReaction)]
    return blasts, chains, not (first.alive or mine.alive or last.alive)


def test_chain_barrel_mine_barrel_is_deterministic(backend: str) -> None:
    blasts, chains, all_gone = chain_run()
    assert all_gone
    assert [x for x, _ in blasts] == [200, 240, 260]  # fixed order: Fass -> Mine -> Fass
    assert chains == [3]
    assert chain_run() == (blasts, chains, all_gone)


def test_chain_results_identical_in_both_backends() -> None:
    if not native.available():
        pytest.skip("Rust-Kernel nicht gebaut")
    fast = chain_run()
    with native.disabled():
        slow = chain_run()
    assert fast == slow


def test_match_counts_longest_chain() -> None:
    world = flat_world()
    place(world, 600)
    place(world, 900, 1)
    teams = [Team(f"T{i}", (0, 0, 0), False, [world.worms[i]]) for i in range(2)]
    match = Match(world, teams, RngStreams(1))
    first = add(world, ObjectKind.BARREL, 200)
    add(world, ObjectKind.MINE, 240)
    add(world, ObjectKind.BARREL, 260)
    world.detonate(first)
    assert match.stats.longest_chain == 3 and match.stats.chains == 1


def test_bazooka_hits_barrel_directly(backend: str) -> None:
    world = flat_world()
    shooter = place(world, 100)
    shooter.aim = 0.0
    shooter.y -= 3  # shoot flat over the ground
    barrel = add(world, ObjectKind.BARREL, 300)
    barrel.y = shooter.y
    weapon = get_weapon("bazooka")
    get_behavior("ballistic").fire(FireContext.for_worm(world, shooter, weapon, 1.0))
    run(world, 0.5)
    assert not barrel.alive
    assert len(world.bus.of_type(Explosion)) == 2


# ---------------------------------------------------------------- mines & fire
def test_mine_dud_never_explodes(backend: str) -> None:
    world = flat_world()
    world.scheme.objects.mine_dud_chance = 1.0
    mine = add(world, ObjectKind.MINE, 300)
    victim = place(world, 315)
    run(world, 3.5)
    assert mine.alive and mine.dud and victim.hp == 100
    assert world.bus.of_type(MineDud)
    assert world.is_settled()


def test_triggered_mine_keeps_world_unsettled_until_it_blows(backend: str) -> None:
    world = flat_world()
    world.scheme.objects.mine_dud_chance = 0.0
    mine = add(world, ObjectKind.MINE, 300)
    victim = place(world, 315)
    world.update(DT)
    assert mine.fuse is not None and not world.is_settled()
    run(world, world.scheme.objects.mine_fuse + 0.2)
    assert not mine.alive and victim.hp < 100


def test_barrel_leaves_fire_that_hurts_and_burns_out(backend: str) -> None:
    world = flat_world()
    barrel = add(world, ObjectKind.BARREL, 300)
    world.detonate(barrel)
    assert len(world.fires) == 6
    victim = place(world, 300)  # walks into the flames afterwards
    run(world, 2.0)
    assert all(f.grounded for f in world.fires)
    assert victim.hp < 100
    assert not world.is_settled()
    run(world, 4.0)
    assert not world.fires and world.is_settled()


def test_objects_fall_when_ground_is_removed(backend: str) -> None:
    world = flat_world()
    mine = add(world, ObjectKind.MINE, 300, dud=True)
    world.terrain.carve_circle(300, GROUND + 10, 30)
    run(world, 1.0)
    assert mine.asleep and mine.y > OBJECT_Y + 20


# ------------------------------------------------------------------- crates
def test_crate_weights_are_statistically_correct() -> None:
    scheme = GameScheme()
    scheme.crates.trap_chance = 0.0
    rng = random.Random(42)
    draws = 10_000
    counts = {"waffe": 0, "gesundheit": 0, "werkzeug": 0}
    for _ in range(draws):
        counts[draw_content(rng, scheme).kind] += 1
    weights = kind_weights(scheme)
    total = sum(weights.values())
    for kind, weight in weights.items():
        assert abs(counts[kind] / draws - weight / total) <= 0.02, kind


def test_crate_weapon_weights_follow_the_scheme() -> None:
    scheme = GameScheme()
    scheme.crates.trap_chance = 0.0
    scheme.crates.weight_health = scheme.crates.weight_tool = 0
    for key in ("mortar", "uzi", "banana"):
        scheme.weapon(key).crate_weight = 0
    scheme.weapon("mortar").crate_weight = 3
    scheme.weapon("uzi").crate_weight = 1
    for weapon in all_weapons():
        if weapon.key not in ("mortar", "uzi"):
            scheme.weapon(weapon.key).crate_weight = 0
    rng = random.Random(7)
    draws = [draw_content(rng, scheme).weapon_key for _ in range(10_000)]
    assert set(draws) == {"mortar", "uzi"}
    assert abs(draws.count("mortar") / len(draws) - 0.75) <= 0.02


def test_trap_chance() -> None:
    scheme = GameScheme()
    scheme.crates.trap_chance = 0.25
    rng = random.Random(3)
    traps = sum(draw_content(rng, scheme).kind == "falle" for _ in range(10_000))
    assert abs(traps / 10_000 - 0.25) <= 0.02


def crate_match(content: CrateContent) -> tuple[Match, MapObject]:
    world = flat_world()
    place(world, 100)
    place(world, 900, 1)
    teams = [Team(f"T{i}", (0, 0, 0), False, [world.worms[i]]) for i in range(2)]
    match = Match(world, teams, RngStreams(1))
    crate = add(world, ObjectKind.CRATE, 160, content=content, radius=8.0)
    crate.y = GROUND - 9.0
    return match, crate


def test_weapon_crate_is_collected_by_touch() -> None:
    match, crate = crate_match(CrateContent("waffe", weapon_key="mortar"))
    before = match.teams[0].ammo["mortar"]
    for _ in range(120):
        match.move(1, DT)
        match.update(DT)
    assert not crate.alive
    assert match.teams[0].ammo["mortar"] == before + 1
    (event,) = match.world.bus.of_type(CrateCollected)
    assert event.label == "+1 Mörser"


def test_health_crate_heals_and_trap_crate_explodes() -> None:
    match, crate = crate_match(CrateContent("gesundheit", amount=25))
    worm = match.active_worm
    worm.x = crate.x - 10
    match.update(DT)
    assert worm.hp == 125 and not crate.alive

    match, crate = crate_match(CrateContent("falle"))
    worm = match.active_worm
    worm.x = crate.x - 10
    match.update(DT)
    assert worm.hp < 100 and not crate.alive
    assert match.world.bus.of_type(Explosion)


def test_crate_explodes_when_hit() -> None:
    world = flat_world()
    crate = add(world, ObjectKind.CRATE, 300, content=CrateContent("gesundheit", amount=25))
    world.explode(330, GROUND, 30, 20)
    assert not crate.alive
    assert len(world.bus.of_type(Explosion)) == 2


def test_crates_drop_between_turns_with_parachute() -> None:
    terrain = generate_terrain(2000, 1000, 930, 5)
    scheme = GameScheme()
    scheme.crates.chance = 1.0
    scheme.crates.max_on_map = 1
    configs = [TeamConfig("A", (255, 0, 0)), TeamConfig("B", (0, 0, 255))]
    match = Match.create(configs, terrain, 5, scheme)
    match.skip_turn()
    run(match, 1.0)
    crates = [o for o in match.world.objects if o.kind == ObjectKind.CRATE]
    assert len(crates) == 1 and crates[0].parachute and crates[0].content is not None
    assert match.phase == Phase.SETTLING  # the next turn waits for the crate
    run(match, 8.0)
    assert crates[0].asleep and not crates[0].parachute
    assert match.phase == Phase.AIMING and match.turn_number == 2
    match.skip_turn()
    run(match, 3.0)
    assert len([o for o in match.world.objects if o.kind == ObjectKind.CRATE]) <= 1  # max


# --------------------------------------------------------------- placement
@pytest.mark.parametrize("seed", range(12))
def test_start_objects_keep_away_from_worms(seed: int) -> None:
    scheme = GameScheme()
    scheme.objects.mines = 20
    scheme.objects.barrels = 8
    configs = [TeamConfig("A", (255, 0, 0)), TeamConfig("B", (0, 0, 255))]
    match = Match.create(configs, generate_terrain(2000, 1000, 930, seed), seed, scheme)
    world = match.world
    mines = [o for o in world.objects if o.kind == ObjectKind.MINE]
    barrels = [o for o in world.objects if o.kind == ObjectKind.BARREL]
    assert len(mines) >= 15 and len(barrels) >= 6
    for obj in world.objects:
        for worm in world.worms:
            assert math.hypot(obj.x - worm.x, obj.y - worm.y) >= 40
        assert not world.terrain.circle_collides(obj.x, obj.y, obj.radius)


def test_placement_is_deterministic() -> None:
    configs = [TeamConfig("A", (255, 0, 0)), TeamConfig("B", (0, 0, 255))]

    def positions() -> list[tuple[float, float]]:
        match = Match.create(configs, generate_terrain(2000, 1000, 930, 4), 4, GameScheme())
        return [(o.x, o.y) for o in match.world.objects]

    assert positions() == positions()
